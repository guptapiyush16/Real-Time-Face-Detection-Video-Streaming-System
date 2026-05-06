"""
Face Detection Service

Uses Google MediaPipe for face detection. This module intentionally
does NOT use OpenCV for any processing — only MediaPipe and NumPy.
"""

import logging
from typing import Optional, Dict, Any

import mediapipe as mp
import numpy as np

logger = logging.getLogger(__name__)


class FaceDetectionService:
    """
    Detects faces in image frames using MediaPipe Face Detection.
    Returns axis-aligned minimal bounding boxes (ROI).

    AI-assisted: Initial MediaPipe integration pattern suggested by AI,
    adapted and extended for production use with proper error handling.
    """

    def __init__(self, min_confidence: float = 0.5):
        """
        Initialize the face detection service.

        Args:
            min_confidence: Minimum detection confidence threshold (0.0-1.0).
        """
        self.min_confidence = min_confidence
        self._mp_face_detection = mp.solutions.face_detection
        self._detector = self._mp_face_detection.FaceDetection(
            model_selection=0,  # 0 = short-range (< 2m), 1 = full-range (< 5m)
            min_detection_confidence=min_confidence,
        )
        logger.info(
            "FaceDetectionService initialized (confidence=%.2f)", min_confidence
        )

    def detect(self, frame: np.ndarray) -> Optional[Dict[str, Any]]:
        """
        Detect a single face in the given frame.

        The task specifies "assume only one face will be present in the video",
        so we return only the highest-confidence detection.

        Args:
            frame: RGB image as numpy array, shape (H, W, 3), dtype uint8.

        Returns:
            Dict with bounding box and confidence if face found, None otherwise.
            Keys: x_min, y_min, x_max, y_max, confidence (all in pixels).
        """
        if frame is None or frame.size == 0:
            logger.warning("Empty frame received, skipping detection")
            return None

        # Validate frame shape
        if len(frame.shape) != 3 or frame.shape[2] != 3:
            logger.warning("Invalid frame shape: %s, expected (H, W, 3)", frame.shape)
            return None

        height, width = frame.shape[:2]

        # MediaPipe expects RGB uint8
        if frame.dtype != np.uint8:
            frame = (frame * 255).astype(np.uint8)

        try:
            results = self._detector.process(frame)
        except Exception as e:
            logger.error("MediaPipe detection failed: %s", e)
            return None

        if not results.detections:
            return None

        # Pick highest confidence detection (task assumes single face)
        best = max(results.detections, key=lambda d: d.score[0] if d.score else 0)
        bbox = best.location_data.relative_bounding_box
        confidence = float(best.score[0]) if best.score else 0.0

        if confidence < self.min_confidence:
            return None

        # Convert relative coordinates to absolute pixel values
        x_min = max(0, int(bbox.xmin * width))
        y_min = max(0, int(bbox.ymin * height))
        x_max = min(width, int((bbox.xmin + bbox.width) * width))
        y_max = min(height, int((bbox.ymin + bbox.height) * height))

        # Ensure valid bounding box
        if x_max <= x_min or y_max <= y_min:
            logger.warning("Invalid bounding box computed, skipping")
            return None

        return {
            "x_min": x_min,
            "y_min": y_min,
            "x_max": x_max,
            "y_max": y_max,
            "confidence": round(confidence, 4),
        }

    def close(self) -> None:
        """Release MediaPipe resources."""
        if self._detector:
            self._detector.close()
            logger.info("FaceDetectionService closed")
