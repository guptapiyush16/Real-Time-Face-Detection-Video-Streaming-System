"""
ROI Service

Handles persistence of ROI (Region of Interest) data to the database.
Separates business logic from the API layer.
"""

import logging
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models import ROIRecord, VideoSession

logger = logging.getLogger(__name__)


class ROIService:
    """Database operations for ROI records and video sessions."""

    @staticmethod
    def create_session(
        db: Session,
        session_id: str,
        filename: Optional[str] = None,
        file_path: Optional[str] = None,
        file_size: Optional[int] = None,
    ) -> VideoSession:
        """Create a new video session record."""
        session = VideoSession(
            session_id=session_id,
            filename=filename,
            file_path=file_path,
            file_size=file_size,
            status="created",
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        logger.info("Created session: %s", session_id)
        return session

    @staticmethod
    def update_session_status(
        db: Session, session_id: str, status: str, **kwargs
    ) -> Optional[VideoSession]:
        """Update session status and optional metadata fields."""
        session = (
            db.query(VideoSession)
            .filter(VideoSession.session_id == session_id)
            .first()
        )
        if not session:
            return None

        session.status = status
        for key, value in kwargs.items():
            if hasattr(session, key):
                setattr(session, key, value)

        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def save_roi(
        db: Session,
        session_id: str,
        frame_number: int,
        timestamp_ms: float,
        roi_data: Optional[dict],
    ) -> ROIRecord:
        """
        Save a single ROI record to the database.

        Args:
            db: Database session.
            session_id: Session identifier.
            frame_number: Frame index in the video.
            timestamp_ms: Frame timestamp in milliseconds.
            roi_data: Dict with x_min, y_min, x_max, y_max, confidence.
                      None if no face was detected.
        """
        if roi_data:
            record = ROIRecord(
                session_id=session_id,
                frame_number=frame_number,
                timestamp_ms=timestamp_ms,
                x_min=roi_data["x_min"],
                y_min=roi_data["y_min"],
                x_max=roi_data["x_max"],
                y_max=roi_data["y_max"],
                confidence=roi_data["confidence"],
                face_detected=1,
            )
        else:
            # Store a record even when no face is detected
            record = ROIRecord(
                session_id=session_id,
                frame_number=frame_number,
                timestamp_ms=timestamp_ms,
                x_min=0,
                y_min=0,
                x_max=0,
                y_max=0,
                confidence=0.0,
                face_detected=0,
            )

        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_session(db: Session, session_id: str) -> Optional[VideoSession]:
        """Get a video session by session_id."""
        return (
            db.query(VideoSession)
            .filter(VideoSession.session_id == session_id)
            .first()
        )

    @staticmethod
    def get_session_by_id(db: Session, video_id: int) -> Optional[VideoSession]:
        """Get a video session by numeric ID."""
        return db.query(VideoSession).filter(VideoSession.id == video_id).first()

    @staticmethod
    def get_roi_records(
        db: Session, session_id: str, limit: int = 1000, offset: int = 0
    ) -> List[ROIRecord]:
        """Get ROI records for a session, ordered by frame number."""
        return (
            db.query(ROIRecord)
            .filter(ROIRecord.session_id == session_id)
            .order_by(ROIRecord.frame_number)
            .offset(offset)
            .limit(limit)
            .all()
        )

    @staticmethod
    def get_roi_count(db: Session, session_id: str) -> int:
        """Count total ROI records for a session."""
        return (
            db.query(ROIRecord)
            .filter(ROIRecord.session_id == session_id)
            .count()
        )

    @staticmethod
    def list_sessions(
        db: Session, limit: int = 20, offset: int = 0
    ) -> tuple[List[VideoSession], int]:
        """List all sessions with pagination."""
        total = db.query(VideoSession).count()
        sessions = (
            db.query(VideoSession)
            .order_by(VideoSession.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return sessions, total
