"""
Pydantic Schemas

Request/response validation models for the API.
Separates API contracts from database models.
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
from datetime import datetime


# ─── ROI Schemas ────────────────────────────────────────────────────────────

class ROIBoundingBox(BaseModel):
    """Axis-aligned minimal bounding box for a detected face."""
    x_min: int = Field(..., ge=0, description="Left edge in pixels")
    y_min: int = Field(..., ge=0, description="Top edge in pixels")
    x_max: int = Field(..., ge=0, description="Right edge in pixels")
    y_max: int = Field(..., ge=0, description="Bottom edge in pixels")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence")
    face_detected: bool = Field(True, description="Whether a face was found in this frame")


class ROIRecordResponse(BaseModel):
    """Single ROI record in API responses."""
    id: int
    frame_number: int
    timestamp_ms: float
    x_min: int
    y_min: int
    x_max: int
    y_max: int
    width: int
    height: int
    confidence: float
    face_detected: bool

    model_config = ConfigDict(from_attributes=True)


class ROIDataResponse(BaseModel):
    """Response for the ROI data endpoint."""
    session_id: str
    total_records: int
    roi_records: List[ROIRecordResponse]


# ─── Video Session Schemas ──────────────────────────────────────────────────

class VideoUploadResponse(BaseModel):
    """Response after successful video upload."""
    video_id: int
    session_id: str
    message: str
    filename: str


class SessionInfoResponse(BaseModel):
    """Video session metadata."""
    id: int
    session_id: str
    filename: Optional[str]
    status: str
    total_frames: Optional[int]
    width: Optional[int]
    height: Optional[int]
    fps: Optional[float]
    duration_seconds: Optional[float]
    created_at: datetime
    roi_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class SessionListResponse(BaseModel):
    """Paginated list of sessions."""
    total: int
    sessions: List[SessionInfoResponse]


# ─── WebSocket Schemas ──────────────────────────────────────────────────────

class WSFrameMessage(BaseModel):
    """Incoming WebSocket frame from client."""
    frame: str = Field(..., description="Base64-encoded JPEG frame data")
    session_id: Optional[str] = None
    timestamp: Optional[float] = None


class WSResponseMessage(BaseModel):
    """Outgoing WebSocket response to client."""
    frame: str = Field(..., description="Base64-encoded processed JPEG frame")
    roi: Optional[ROIBoundingBox] = None
    frame_number: int
    session_id: str
    timestamp_ms: float


# ─── Health Check ───────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    database: str
    version: str
