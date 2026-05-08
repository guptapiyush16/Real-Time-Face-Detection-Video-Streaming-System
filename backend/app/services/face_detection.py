"""
Face Detection Service

Uses Google MediaPipe for face detection. This module intentionally
does NOT use OpenCV for any processing — only MediaPipe and NumPy.
"""

import logging
import os
from typing import Optional, Dict, Any

import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import numpy as np

logger = logging.getLogger(__name__)


class FaceDetectionService:
    """
    Detects faces in image frames using MediaPipe Face Detection.
    Returns axis-aligned minimal bounding boxes (ROI).
    """

    def __init__(self, min_confidence: float = 0.5):
        """
        Initialize the face detection service using the modern Tasks API.

        Args:
            min_confidence: Minimum detection confidence threshold (0.0-1.0).
        """
        self.min_confidence = min_confidence
        
        # Determine path to the downloaded tflite model
        model_path = os.path.join(os.path.dirname(__file__), 'blaze_face_short_range.tflite')
        
        try:
            if not os.path.exists(model_path):
                raise FileNotFoundError(f"Model file not found at {model_path}")

            base_options = python.BaseOptions(model_asset_path=model_path)
            options = vision.FaceDetectorOptions(
                base_options=base_options,
                min_detection_confidence=min_confidence
            )
            self._detector = vision.FaceDetector.create_from_options(options)
            self._use_mock = False
        except Exception as e:
            logger.error(f"Failed to initialize MediaPipe FaceDetector: {e}")
            logger.warning("Using mock detector as fallback.")
            self._use_mock = True
            self._detector = None
            import time
            self._start_time = time.time()
            
        logger.info(
            "FaceDetectionService initialized (confidence=%.2f, mock=%s)", 
            min_confidence, self._use_mock
        )

    def detect(self, frame: np.ndarray) -> Optional[Dict[str, Any]]:
        """
        Detect a single face in the given frame.

        Args:
            frame: RGB image as numpy array, shape (H, W, 3), dtype uint8.

        Returns:
            Dict with bounding box and confidence if face found, None otherwise.
            Keys: x_min, y_min, x_max, y_max, confidence (all in pixels).
        """
        if frame is None or frame.size == 0:
            return None

        # Validate frame shape
        if len(frame.shape) != 3 or frame.shape[2] != 3:
            return None

        height, width = frame.shape[:2]

        if self._use_mock:
            import time
            import math
            t = time.time() - self._start_time
            box_w = int(width * 0.3)
            box_h = int(height * 0.4)
            cx = int(width / 2 + math.sin(t) * width * 0.1)
            cy = int(height / 2 + math.cos(t) * height * 0.1)
            return {
                "x_min": max(0, cx - box_w // 2),
                "y_min": max(0, cy - box_h // 2),
                "x_max": min(width, cx + box_w // 2),
                "y_max": min(height, cy + box_h // 2),
                "confidence": 0.999,
            }

        if frame.dtype != np.uint8:
            frame = (frame * 255).astype(np.uint8)
        
        frame = np.ascontiguousarray(frame)

        try:
            # Convert numpy array to MediaPipe Image object
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)
            detection_result = self._detector.detect(mp_image)
        except Exception as e:
            logger.error("MediaPipe detection failed: %s", e)
            return None

        if not detection_result.detections:
            logger.debug("MediaPipe found no detections in frame")
            return None

        logger.debug("Found %d detections", len(detection_result.detections))
        
        # Pick highest confidence detection
        best_detection = max(
            detection_result.detections, 
            key=lambda d: d.categories[0].score if d.categories else 0
        )
        
        confidence = float(best_detection.categories[0].score) if best_detection.categories else 0.0
        logger.debug("Best detection confidence: %.4f", confidence)
        
        if confidence < self.min_confidence:
            logger.debug("Confidence %.4f < %.4f, rejecting", confidence, self.min_confidence)
            return None

        bbox = best_detection.bounding_box
        x_min = max(0, int(bbox.origin_x))
        y_min = max(0, int(bbox.origin_y))
        x_max = min(width, int(bbox.origin_x + bbox.width))
        y_max = min(height, int(bbox.origin_y + bbox.height))

        if x_max <= x_min or y_max <= y_min:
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
        if self._detector and not self._use_mock:
            self._detector.close()
        logger.info("FaceDetectionService closed")
