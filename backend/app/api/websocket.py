"""
WebSocket Handler

Provides real-time video streaming via WebSocket.
Client sends base64-encoded JPEG frames from webcam,
server processes them and returns processed frames + ROI data.
"""

import base64
import json
import logging
import uuid
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.orm import Session

from app.database import get_db, SessionLocal
from app.services.face_detection import FaceDetectionService
from app.services.image_processing import ImageProcessingService
from app.services.roi_service import ROIService
from app.config import settings

logger = logging.getLogger(__name__)

ws_router = APIRouter(tags=["websocket"])

# Singleton services for WebSocket connections
_ws_detector = None


def _get_ws_detector() -> FaceDetectionService:
    global _ws_detector
    if _ws_detector is None:
        _ws_detector = FaceDetectionService(
            min_confidence=settings.CONFIDENCE_THRESHOLD
        )
    return _ws_detector


@ws_router.websocket("/ws/video/stream")
async def websocket_video_stream(websocket: WebSocket):
    """
    WebSocket endpoint for real-time video streaming.

    Protocol:
      Client sends: { "frame": "<base64_jpeg>", "session_id": "optional" }
      Server responds: {
        "frame": "<base64_processed_jpeg>",
        "roi": { "x_min", "y_min", "x_max", "y_max", "confidence" } | null,
        "frame_number": int,
        "session_id": str,
        "timestamp_ms": float
      }

    AI-assisted: WebSocket protocol design referenced from AI suggestions,
    adapted with proper error handling and session management.
    """
    await websocket.accept()

    # Create a database session for this connection
    db = SessionLocal()
    detector = _get_ws_detector()
    img_service = ImageProcessingService()

    session_id = None
    frame_count = 0

    try:
        while True:
            # Receive message from client
            raw_data = await websocket.receive_text()

            try:
                data = json.loads(raw_data)
            except json.JSONDecodeError:
                await websocket.send_json({"error": "Invalid JSON format"})
                continue

            # Extract frame data
            frame_b64 = data.get("frame")
            if not frame_b64:
                await websocket.send_json({"error": "Missing 'frame' field"})
                continue

            # Initialize session on first frame
            if session_id is None:
                session_id = data.get("session_id") or f"ws_{uuid.uuid4().hex[:12]}"
                try:
                    ROIService.create_session(db, session_id)
                    ROIService.update_session_status(db, session_id, "processing")
                except Exception as e:
                    logger.warning("Session creation warning: %s", e)

            # Decode base64 JPEG to numpy array
            try:
                frame_bytes = base64.b64decode(frame_b64)
                frame = img_service.decode_jpeg(frame_bytes)
                if frame is None:
                    await websocket.send_json({"error": "Failed to decode frame"})
                    continue
            except Exception as e:
                await websocket.send_json({"error": f"Frame decode error: {str(e)}"})
                continue

            timestamp_ms = time.time() * 1000

            # Detect face
            roi = detector.detect(frame)

            # Save ROI to database
            try:
                ROIService.save_roi(db, session_id, frame_count, timestamp_ms, roi)
            except Exception as e:
                logger.warning("ROI save warning (frame %d): %s", frame_count, e)

            # Draw ROI on frame
            if roi:
                frame = img_service.draw_roi(frame, roi)

            # Encode processed frame as JPEG
            processed_bytes = img_service.encode_jpeg(frame)
            processed_b64 = base64.b64encode(processed_bytes).decode("utf-8")

            # Build response
            response = {
                "frame": processed_b64,
                "roi": roi,
                "frame_number": frame_count,
                "session_id": session_id,
                "timestamp_ms": timestamp_ms,
            }

            await websocket.send_json(response)
            frame_count += 1

    except WebSocketDisconnect:
        logger.info(
            "WebSocket disconnected: session=%s, frames=%d", session_id, frame_count
        )
    except Exception as e:
        logger.error("WebSocket error: %s", e)
        try:
            await websocket.send_json({"error": "Internal server error"})
        except Exception:
            pass
    finally:
        # Update session status
        if session_id:
            try:
                ROIService.update_session_status(
                    db, session_id, "completed", total_frames=frame_count
                )
            except Exception:
                pass
        db.close()
