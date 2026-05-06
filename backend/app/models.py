"""
Database Models

Defines the schema for video sessions and ROI records.
Designed for PostgreSQL with proper indexes and constraints.
"""

from sqlalchemy import (
    Column, Integer, String, Float, DateTime, ForeignKey, Index, Text,
    CheckConstraint
)
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database import Base


class VideoSession(Base):
    """
    Represents a video processing session.
    Each uploaded video or WebSocket stream creates one session.
    """
    __tablename__ = "video_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(255), unique=True, nullable=False, index=True)
    filename = Column(String(255), nullable=True)
    file_path = Column(String(500), nullable=True)
    file_size = Column(Integer, nullable=True)
    status = Column(
        String(50), nullable=False, default="created",
        comment="created | processing | completed | failed"
    )
    total_frames = Column(Integer, nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    fps = Column(Float, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    roi_records = relationship(
        "ROIRecord",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ROIRecord.frame_number",
    )

    __table_args__ = (
        CheckConstraint("status IN ('created','processing','completed','failed')", name="ck_session_status"),
    )

    def __repr__(self):
        return f"<VideoSession(session_id='{self.session_id}', status='{self.status}')>"


class ROIRecord(Base):
    """
    Stores face detection ROI (Region of Interest) data per frame.
    The bounding box is an axis-aligned minimal bounding box around the detected face.
    """
    __tablename__ = "roi_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(
        String(255),
        ForeignKey("video_sessions.session_id", ondelete="CASCADE"),
        nullable=False,
    )
    frame_number = Column(Integer, nullable=False)
    timestamp_ms = Column(Float, nullable=False, comment="Frame timestamp in milliseconds")

    # Axis-aligned bounding box coordinates (pixels)
    x_min = Column(Integer, nullable=False, comment="Left edge of bounding box")
    y_min = Column(Integer, nullable=False, comment="Top edge of bounding box")
    x_max = Column(Integer, nullable=False, comment="Right edge of bounding box")
    y_max = Column(Integer, nullable=False, comment="Bottom edge of bounding box")

    # Detection metadata
    confidence = Column(Float, nullable=False, comment="Detection confidence 0.0-1.0")
    face_detected = Column(Integer, nullable=False, default=1, comment="1 if face found, 0 if not")

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    session = relationship("VideoSession", back_populates="roi_records")

    __table_args__ = (
        Index("ix_roi_session_frame", "session_id", "frame_number", unique=True),
        Index("ix_roi_timestamp", "timestamp_ms"),
        CheckConstraint("x_min >= 0 AND y_min >= 0", name="ck_roi_positive_coords"),
        CheckConstraint("x_max >= x_min AND y_max >= y_min", name="ck_roi_valid_bounds"),
        CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="ck_roi_confidence"),
    )

    @property
    def width(self) -> int:
        return self.x_max - self.x_min

    @property
    def height(self) -> int:
        return self.y_max - self.y_min

    @property
    def area(self) -> int:
        return self.width * self.height

    def __repr__(self):
        return (
            f"<ROIRecord(session='{self.session_id}', frame={self.frame_number}, "
            f"box=({self.x_min},{self.y_min})-({self.x_max},{self.y_max}), "
            f"conf={self.confidence:.2f})>"
        )
