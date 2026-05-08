"""
REST API Endpoints

Three core endpoints as required:
1. POST /api/v1/video/upload     — Receive video feed
2. GET  /api/v1/video/stream/{id} — Serve processed video with ROI
3. GET  /api/v1/roi/{session_id}  — Serve ROI data
"""

import logging
import uuid
import asyncio
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, UploadFile, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session
import aiofiles

from app.config import settings
from app.database import get_db
from app.models import VideoSession
from app.schemas import (
    VideoUploadResponse,
    ROIDataResponse,
    ROIRecordResponse,
    SessionListResponse,
    SessionInfoResponse,
    HealthResponse,
)
from app.services.face_detection import FaceDetectionService
from app.services.image_processing import ImageProcessingService
from app.services.roi_service import ROIService
from app.services.video_processing import VideoProcessor

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["video"])

# Singleton face detector (reused across requests)
_face_detector: Optional[FaceDetectionService] = None


def get_face_detector() -> FaceDetectionService:
    """Lazy-init singleton face detector."""
    global _face_detector
    if _face_detector is None:
        _face_detector = FaceDetectionService(
            min_confidence=settings.CONFIDENCE_THRESHOLD
        )
    return _face_detector


# ─── Endpoint 1: Receive Video Feed ────────────────────────────────────────


@router.post(
    "/video/upload",
    response_model=VideoUploadResponse,
    status_code=201,
    summary="Upload a video file for face detection processing",
    responses={
        400: {"description": "Invalid file type"},
        413: {"description": "File too large"},
        500: {"description": "Internal server error"},
    },
)
async def upload_video(
    file: UploadFile = File(..., description="Video file (mp4, avi, mov, mkv, webm)"),
    db: Session = Depends(get_db),
):
    """
    Upload a video file for face detection processing.

    The video is stored on disk and metadata is saved to the database.
    Returns a session_id used to stream the processed video and retrieve ROI data.
    """
    # Validate file extension
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    ext = Path(file.filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {settings.ALLOWED_EXTENSIONS}",
        )

    # Read content and check size
    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB}MB",
        )

    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty file uploaded")

    # Generate unique session ID and save file
    session_id = f"sess_{uuid.uuid4().hex[:12]}"
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)

    safe_filename = f"{session_id}{ext}"
    file_path = upload_dir / safe_filename

    try:
        async with aiofiles.open(str(file_path), "wb") as f:
            await f.write(content)
    except OSError as e:
        logger.error("Failed to write file: %s", e)
        raise HTTPException(status_code=500, detail="Failed to save uploaded file")

    # Create database session record
    try:
        video_session = ROIService.create_session(
            db=db,
            session_id=session_id,
            filename=file.filename,
            file_path=str(file_path),
            file_size=len(content),
        )
    except Exception as e:
        # Clean up file if DB insert fails
        file_path.unlink(missing_ok=True)
        logger.error("Failed to create session: %s", e)
        raise HTTPException(status_code=500, detail="Failed to create video session")

    logger.info("Video uploaded: %s (%d bytes)", file.filename, len(content))

    return VideoUploadResponse(
        video_id=video_session.id,
        session_id=session_id,
        message="Video uploaded successfully. Use session_id to stream and get ROI data.",
        filename=file.filename,
    )


# ─── Endpoint 2: Serve Processed Video Feed ────────────────────────────────


@router.get(
    "/video/stream/{session_id}",
    summary="Stream processed video with face detection ROI drawn",
    responses={
        200: {"content": {"multipart/x-mixed-replace": {}}},
        404: {"description": "Session not found"},
    },
)
async def stream_video(
    session_id: str,
    db: Session = Depends(get_db),
):
    """
    Stream the uploaded video with face detection ROI rectangles drawn on each frame.

    Returns an MJPEG stream (multipart/x-mixed-replace) that can be displayed
    in an <img> tag or video player. Each frame has face bounding boxes drawn
    using PIL (no OpenCV).
    """
    session = ROIService.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    if not session.file_path or not Path(session.file_path).exists():
        raise HTTPException(status_code=404, detail="Video file not found on disk")

    async def generate_frames():
        detector = get_face_detector()
        img_service = ImageProcessingService()

        try:
            processor = VideoProcessor(session.file_path)

            # Update session with video metadata
            ROIService.update_session_status(
                db, session_id, "processing",
                width=processor.width,
                height=processor.height,
                fps=processor.fps,
                total_frames=processor.total_frames,
                duration_seconds=processor.duration_seconds,
            )

            # Cap stream at 15 fps to avoid overwhelming browser + backend
            source_fps = processor.fps if processor.fps > 0 else 30.0
            STREAM_FPS = min(15.0, source_fps)
            frame_delay = 1.0 / STREAM_FPS

            # Skip ratio: run face detection only on 1 in N frames for speed
            # At 30fps source → skip=2 means detect at 15fps
            skip = max(1, int(round(source_fps / STREAM_FPS)))

            last_roi = None  # Carry last known ROI to non-detected frames

            for rgb_frame, frame_num, timestamp_ms in processor.frames():
                # Skip frames to match target fps
                if frame_num % skip != 0:
                    continue

                # Detect face (reuse last roi on skip — already skipped above)
                roi = detector.detect(rgb_frame)
                if roi is not None:
                    last_roi = roi

                # Save ROI to database
                try:
                    ROIService.save_roi(db, session_id, frame_num, timestamp_ms, roi)
                except Exception as e:
                    logger.warning("Failed to save ROI frame %d: %s", frame_num, e)

                # Draw ROI rectangle on frame if we have a detection
                draw_roi = roi or last_roi
                if draw_roi:
                    rgb_frame = img_service.draw_roi(rgb_frame, draw_roi)

                # Encode frame as JPEG (lower quality = faster streaming)
                jpeg_bytes = img_service.encode_jpeg(rgb_frame, quality=70)

                # Yield as MJPEG boundary
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Content-Length: " + str(len(jpeg_bytes)).encode() + b"\r\n\r\n"
                    + jpeg_bytes + b"\r\n"
                )

                # Yield control back to event loop
                await asyncio.sleep(frame_delay)

            # Mark session as completed
            ROIService.update_session_status(db, session_id, "completed")
            processor.close()

        except Exception as e:
            logger.error("Stream error for session %s: %s", session_id, e)
            ROIService.update_session_status(db, session_id, "failed")
            raise

    return StreamingResponse(
        generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# ─── Endpoint 3: Serve ROI Data ────────────────────────────────────────────


@router.get(
    "/roi/{session_id}",
    response_model=ROIDataResponse,
    summary="Get face detection ROI data for a video session",
    responses={404: {"description": "Session not found"}},
)
async def get_roi_data(
    session_id: str,
    limit: int = Query(default=1000, ge=1, le=10000, description="Max records to return"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
    db: Session = Depends(get_db),
):
    """
    Retrieve all stored ROI (Region of Interest) data for a given session.

    Returns per-frame bounding box coordinates, confidence scores, and timestamps.
    """
    session = ROIService.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    records = ROIService.get_roi_records(db, session_id, limit=limit, offset=offset)

    roi_responses = [
        ROIRecordResponse(
            id=r.id,
            frame_number=r.frame_number,
            timestamp_ms=r.timestamp_ms,
            x_min=r.x_min,
            y_min=r.y_min,
            x_max=r.x_max,
            y_max=r.y_max,
            width=r.x_max - r.x_min,
            height=r.y_max - r.y_min,
            confidence=r.confidence,
            face_detected=bool(r.face_detected),
        )
        for r in records
    ]

    return ROIDataResponse(
        session_id=session_id,
        total_records=len(roi_responses),
        roi_records=roi_responses,
    )


# ─── Session Management ────────────────────────────────────────────────────


@router.get(
    "/sessions",
    response_model=SessionListResponse,
    summary="List all video sessions",
)
async def list_sessions(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """List all video sessions with pagination."""
    sessions, total = ROIService.list_sessions(db, limit=limit, offset=offset)

    session_list = [
        SessionInfoResponse(
            id=s.id,
            session_id=s.session_id,
            filename=s.filename,
            status=s.status,
            total_frames=s.total_frames,
            width=s.width,
            height=s.height,
            fps=s.fps,
            duration_seconds=s.duration_seconds,
            created_at=s.created_at,
            roi_count=ROIService.get_roi_count(db, s.session_id),
        )
        for s in sessions
    ]

    return SessionListResponse(total=total, sessions=session_list)


# ─── Health Check ───────────────────────────────────────────────────────────


@router.get("/health", response_model=HealthResponse, summary="Health check")
async def health_check(db: Session = Depends(get_db)):
    """Check backend and database health."""
    db_status = "disconnected"
    try:
        db.execute("SELECT 1" if hasattr(db, 'execute') else None)
        db_status = "connected"
    except Exception:
        try:
            from sqlalchemy import text
            db.execute(text("SELECT 1"))
            db_status = "connected"
        except Exception:
            db_status = "disconnected"

    return HealthResponse(
        status="healthy" if db_status == "connected" else "degraded",
        database=db_status,
        version=settings.API_VERSION,
    )
