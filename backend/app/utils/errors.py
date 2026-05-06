"""
Custom Exception Classes

Structured exception hierarchy for the application.
These are caught by the global exception handler in main.py.
"""


class MegaAIError(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class VideoNotFoundError(MegaAIError):
    """Raised when a video session or file is not found."""

    def __init__(self, session_id: str):
        super().__init__(
            message=f"Video session '{session_id}' not found",
            status_code=404,
        )


class VideoProcessingError(MegaAIError):
    """Raised when video processing fails."""

    def __init__(self, detail: str):
        super().__init__(
            message=f"Video processing failed: {detail}",
            status_code=500,
        )


class FaceDetectionError(MegaAIError):
    """Raised when face detection encounters an error."""

    def __init__(self, detail: str):
        super().__init__(
            message=f"Face detection error: {detail}",
            status_code=500,
        )


class InvalidFileError(MegaAIError):
    """Raised when an uploaded file is invalid."""

    def __init__(self, detail: str):
        super().__init__(
            message=f"Invalid file: {detail}",
            status_code=400,
        )


class FileTooLargeError(MegaAIError):
    """Raised when file exceeds size limit."""

    def __init__(self, max_mb: int):
        super().__init__(
            message=f"File exceeds maximum size of {max_mb}MB",
            status_code=413,
        )
