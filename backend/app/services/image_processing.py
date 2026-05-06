"""
Image Processing Service

Handles all image manipulation using PIL/Pillow.
This module intentionally does NOT use OpenCV — all drawing and
encoding is done via Pillow.
"""

import io
import logging
from typing import Tuple, Optional, Dict, Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

# ROI rectangle styling
ROI_COLOR = (0, 255, 100)       # Green
ROI_THICKNESS = 3
LABEL_BG_COLOR = (0, 255, 100)  # Green background
LABEL_TEXT_COLOR = (0, 0, 0)    # Black text


class ImageProcessingService:
    """
    Provides image manipulation utilities using PIL/Pillow only.
    No OpenCV is used anywhere in this service.

    AI-assisted: PIL drawing patterns referenced from AI suggestions,
    customized with label rendering and JPEG encoding.
    """

    @staticmethod
    def frame_to_pil(frame: np.ndarray) -> Image.Image:
        """
        Convert a numpy RGB frame to a PIL Image.

        Args:
            frame: RGB image as numpy array (H, W, 3), uint8.

        Returns:
            PIL Image in RGB mode.
        """
        if frame.dtype != np.uint8:
            frame = np.clip(frame * 255, 0, 255).astype(np.uint8)
        return Image.fromarray(frame, mode="RGB")

    @staticmethod
    def pil_to_frame(image: Image.Image) -> np.ndarray:
        """
        Convert a PIL Image back to a numpy RGB array.

        Args:
            image: PIL Image.

        Returns:
            Numpy array (H, W, 3), uint8.
        """
        return np.array(image.convert("RGB"), dtype=np.uint8)

    @staticmethod
    def draw_roi(
        frame: np.ndarray,
        roi: Dict[str, Any],
        color: Tuple[int, int, int] = ROI_COLOR,
        thickness: int = ROI_THICKNESS,
    ) -> np.ndarray:
        """
        Draw an axis-aligned bounding box (ROI) on the frame using PIL.

        Args:
            frame: RGB numpy array (H, W, 3).
            roi: Dict with keys x_min, y_min, x_max, y_max, confidence.
            color: RGB tuple for the rectangle outline.
            thickness: Line width in pixels.

        Returns:
            New numpy array with the ROI rectangle drawn.
        """
        pil_image = ImageProcessingService.frame_to_pil(frame)
        draw = ImageDraw.Draw(pil_image)

        x_min = roi["x_min"]
        y_min = roi["y_min"]
        x_max = roi["x_max"]
        y_max = roi["y_max"]
        confidence = roi.get("confidence", 0.0)

        # Draw bounding box rectangle
        draw.rectangle(
            [x_min, y_min, x_max, y_max],
            outline=color,
            width=thickness,
        )

        # Draw confidence label above the box
        label = f"Face {confidence:.0%}"
        try:
            font = ImageFont.truetype("arial.ttf", 14)
        except (IOError, OSError):
            font = ImageFont.load_default()

        # Measure text for background
        text_bbox = draw.textbbox((0, 0), label, font=font)
        text_w = text_bbox[2] - text_bbox[0]
        text_h = text_bbox[3] - text_bbox[1]

        # Position label above the bounding box (or inside if at top edge)
        label_y = max(0, y_min - text_h - 6)
        label_x = x_min

        # Draw label background
        draw.rectangle(
            [label_x, label_y, label_x + text_w + 8, label_y + text_h + 4],
            fill=LABEL_BG_COLOR,
        )
        # Draw label text
        draw.text(
            (label_x + 4, label_y + 2),
            label,
            fill=LABEL_TEXT_COLOR,
            font=font,
        )

        return ImageProcessingService.pil_to_frame(pil_image)

    @staticmethod
    def encode_jpeg(frame: np.ndarray, quality: int = 85) -> bytes:
        """
        Encode a numpy RGB frame as JPEG bytes using PIL.

        Args:
            frame: RGB numpy array (H, W, 3).
            quality: JPEG quality (1-95).

        Returns:
            JPEG-encoded bytes.
        """
        pil_image = ImageProcessingService.frame_to_pil(frame)
        buffer = io.BytesIO()
        pil_image.save(buffer, format="JPEG", quality=quality, optimize=True)
        return buffer.getvalue()

    @staticmethod
    def decode_jpeg(data: bytes) -> Optional[np.ndarray]:
        """
        Decode JPEG bytes to a numpy RGB frame using PIL.

        Args:
            data: JPEG bytes.

        Returns:
            RGB numpy array or None on failure.
        """
        try:
            image = Image.open(io.BytesIO(data))
            return np.array(image.convert("RGB"), dtype=np.uint8)
        except Exception as e:
            logger.error("Failed to decode JPEG: %s", e)
            return None
