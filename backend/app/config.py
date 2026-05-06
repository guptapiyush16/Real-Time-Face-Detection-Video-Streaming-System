"""
Application Configuration

Loads settings from environment variables with sensible defaults.
Uses pydantic-settings for validation and type coercion.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    DATABASE_URL: str = Field(
        default="postgresql://megaai:megaai_secure@localhost:5432/megaai",
        description="PostgreSQL connection string",
    )

    # Application
    API_VERSION: str = "1.0.0"
    DEBUG: bool = False
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    # Face Detection
    CONFIDENCE_THRESHOLD: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Minimum face detection confidence"
    )

    # Upload
    MAX_UPLOAD_SIZE_MB: int = Field(default=100, ge=1, le=500)
    UPLOAD_DIR: str = "uploads"

    # Allowed video extensions
    ALLOWED_EXTENSIONS: List[str] = [".mp4", ".avi", ".mov", ".mkv", ".webm"]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
