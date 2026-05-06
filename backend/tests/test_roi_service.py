"""
ROI Service Tests

Tests for ROI database operations and image processing.
"""

import numpy as np
import pytest

from app.services.roi_service import ROIService
from app.services.image_processing import ImageProcessingService


class TestROIService:
    """Tests for ROI database operations."""

    def test_create_session(self, db_session):
        """Can create a video session."""
        session = ROIService.create_session(
            db_session, "test_session_1", filename="test.mp4"
        )
        assert session.session_id == "test_session_1"
        assert session.filename == "test.mp4"
        assert session.status == "created"

    def test_get_session(self, db_session):
        """Can retrieve a session by session_id."""
        ROIService.create_session(db_session, "find_me")
        found = ROIService.get_session(db_session, "find_me")
        assert found is not None
        assert found.session_id == "find_me"

    def test_get_nonexistent_session(self, db_session):
        """Returns None for nonexistent session."""
        found = ROIService.get_session(db_session, "does_not_exist")
        assert found is None

    def test_save_roi_with_face(self, db_session):
        """Can save ROI data when face is detected."""
        ROIService.create_session(db_session, "roi_test")
        roi_data = {
            "x_min": 100,
            "y_min": 150,
            "x_max": 300,
            "y_max": 400,
            "confidence": 0.95,
        }
        record = ROIService.save_roi(
            db_session, "roi_test", frame_number=0, timestamp_ms=0.0, roi_data=roi_data
        )
        assert record.face_detected == 1
        assert record.x_min == 100
        assert record.confidence == 0.95

    def test_save_roi_without_face(self, db_session):
        """Can save ROI record when no face detected."""
        ROIService.create_session(db_session, "no_face_test")
        record = ROIService.save_roi(
            db_session, "no_face_test", frame_number=0, timestamp_ms=0.0, roi_data=None
        )
        assert record.face_detected == 0
        assert record.confidence == 0.0

    def test_get_roi_records(self, db_session):
        """Can retrieve ROI records for a session."""
        ROIService.create_session(db_session, "records_test")
        for i in range(5):
            ROIService.save_roi(
                db_session,
                "records_test",
                frame_number=i,
                timestamp_ms=i * 33.3,
                roi_data={"x_min": 10, "y_min": 20, "x_max": 30, "y_max": 40, "confidence": 0.9},
            )
        records = ROIService.get_roi_records(db_session, "records_test")
        assert len(records) == 5
        assert records[0].frame_number == 0
        assert records[4].frame_number == 4

    def test_update_session_status(self, db_session):
        """Can update session status."""
        ROIService.create_session(db_session, "status_test")
        updated = ROIService.update_session_status(
            db_session, "status_test", "processing", total_frames=100
        )
        assert updated.status == "processing"
        assert updated.total_frames == 100

    def test_list_sessions(self, db_session):
        """Can list sessions with pagination."""
        ROIService.create_session(db_session, "list_1")
        ROIService.create_session(db_session, "list_2")
        sessions, total = ROIService.list_sessions(db_session)
        assert total == 2
        assert len(sessions) == 2


class TestImageProcessingService:
    """Tests for PIL-based image processing."""

    def test_frame_to_pil_and_back(self):
        """Roundtrip conversion preserves shape."""
        frame = np.random.randint(0, 255, (100, 200, 3), dtype=np.uint8)
        pil_img = ImageProcessingService.frame_to_pil(frame)
        assert pil_img.size == (200, 100)  # PIL uses (width, height)

        back = ImageProcessingService.pil_to_frame(pil_img)
        assert back.shape == (100, 200, 3)

    def test_draw_roi(self):
        """Drawing ROI doesn't crash and preserves shape."""
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        roi = {"x_min": 100, "y_min": 100, "x_max": 300, "y_max": 300, "confidence": 0.9}
        result = ImageProcessingService.draw_roi(frame, roi)
        assert result.shape == frame.shape
        # Verify something was drawn (frame shouldn't be all black anymore)
        assert result.sum() > 0

    def test_encode_jpeg(self):
        """Can encode a frame to JPEG bytes."""
        frame = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        jpeg_bytes = ImageProcessingService.encode_jpeg(frame)
        assert isinstance(jpeg_bytes, bytes)
        assert len(jpeg_bytes) > 0
        # JPEG magic bytes
        assert jpeg_bytes[:2] == b'\xff\xd8'

    def test_decode_jpeg(self):
        """Can decode JPEG bytes back to a frame."""
        original = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        jpeg_bytes = ImageProcessingService.encode_jpeg(original)
        decoded = ImageProcessingService.decode_jpeg(jpeg_bytes)
        assert decoded is not None
        assert decoded.shape == (100, 100, 3)

    def test_decode_invalid_jpeg(self):
        """Returns None for invalid JPEG data."""
        result = ImageProcessingService.decode_jpeg(b"not a jpeg")
        assert result is None
