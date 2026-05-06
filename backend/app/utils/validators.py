"""
Input Validators

Validation utilities for file uploads and API inputs.
"""

from pathlib import Path
from typing import List


def validate_file_extension(filename: str, allowed: List[str]) -> bool:
    """Check if a filename has an allowed extension."""
    ext = Path(filename).suffix.lower()
    return ext in allowed


def validate_roi_bounds(
    x_min: int, y_min: int, x_max: int, y_max: int,
    frame_width: int, frame_height: int,
) -> bool:
    """
    Validate that ROI coordinates are within frame bounds.

    Args:
        x_min, y_min: Top-left corner.
        x_max, y_max: Bottom-right corner.
        frame_width, frame_height: Frame dimensions.

    Returns:
        True if valid, raises ValueError otherwise.
    """
    if x_min < 0 or y_min < 0:
        raise ValueError(f"Negative coordinates: ({x_min}, {y_min})")
    if x_max <= x_min or y_max <= y_min:
        raise ValueError(f"Invalid box: ({x_min},{y_min})-({x_max},{y_max})")
    if x_max > frame_width or y_max > frame_height:
        raise ValueError(
            f"Out of bounds: ({x_max},{y_max}) exceeds ({frame_width},{frame_height})"
        )
    return True


def sanitize_filename(filename: str) -> str:
    """Remove potentially dangerous characters from a filename."""
    # Keep only safe characters
    safe = "".join(
        c for c in filename
        if c.isalnum() or c in ".-_ "
    )
    return safe.strip() or "unnamed"
