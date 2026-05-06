"""
Face Detection Service Tests

Unit tests for the face detection service.
Uses mock data to avoid requiring an actual camera/video.
"""

import numpy as np
import pytest

from app.services.face_detection import FaceDetectionService


class TestFaceDetectionService:
    """Tests for FaceDetectionService."""

    @pytest.fixture
    def detector(self):
        """Create a face detector instance."""
        return FaceDetectionService(min_confidence=0.5)

    def test_init(self, detector):
        """Service initializes without error."""
        assert detector is not None
        assert detector.min_confidence == 0.5

    def test_detect_none_frame(self, detector):
        """Returns None for None input."""
        result = detector.detect(None)
        assert result is None

    def test_detect_empty_frame(self, detector):
        """Returns None for empty array."""
        result = detector.detect(np.array([]))
        assert result is None

    def test_detect_invalid_shape(self, detector):
        """Returns None for frames with wrong shape."""
        # 2D array (no color channels)
        result = detector.detect(np.zeros((100, 100), dtype=np.uint8))
        assert result is None

    def test_detect_uniform_frame(self, detector):
        """Returns None for a solid color frame (no face)."""
        # Solid black frame — no face to detect
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        result = detector.detect(frame)
        assert result is None  # No face in solid black

    def test_detect_noise_frame(self, detector):
        """Handles random noise without crashing."""
        frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        # Should not raise, result may be None or a dict
        result = detector.detect(frame)
        if result is not None:
            assert "x_min" in result
            assert "y_min" in result
            assert "x_max" in result
            assert "y_max" in result
            assert "confidence" in result
            assert 0.0 <= result["confidence"] <= 1.0

    def test_detect_returns_valid_bounds(self, detector):
        """If detection occurs, bounds are valid."""
        # Create a frame that might trigger detection
        frame = np.random.randint(100, 200, (480, 640, 3), dtype=np.uint8)
        result = detector.detect(frame)
        if result:
            assert result["x_min"] >= 0
            assert result["y_min"] >= 0
            assert result["x_max"] > result["x_min"]
            assert result["y_max"] > result["y_min"]
            assert result["x_max"] <= 640
            assert result["y_max"] <= 480

    def test_close(self, detector):
        """Close releases resources without error."""
        detector.close()
