"""
Video Processing Service

Handles video file reading and frame extraction WITHOUT OpenCV.
Uses PyAV (FFmpeg bindings) for video I/O.
"""

import logging
from pathlib import Path
from typing import Generator, Tuple, Optional

import av
import numpy as np

logger = logging.getLogger(__name__)


class VideoProcessor:
    """
    Reads video files and yields RGB frames using PyAV.
    This replaces cv2.VideoCapture — no OpenCV needed.

    AI-assisted: PyAV frame iteration pattern referenced from AI,
    extended with metadata extraction and error handling.
    """

    def __init__(self, file_path: str):
        """
        Initialize video processor.

        Args:
            file_path: Path to the video file.

        Raises:
            FileNotFoundError: If the video file doesn't exist.
            ValueError: If the file cannot be opened as video.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Video file not found: {file_path}")

        self.file_path = str(path)
        self._container = None
        self._stream = None

        try:
            self._container = av.open(self.file_path)
            self._stream = self._container.streams.video[0]
        except Exception as e:
            raise ValueError(f"Cannot open video file: {e}")

    @property
    def width(self) -> int:
        return self._stream.codec_context.width

    @property
    def height(self) -> int:
        return self._stream.codec_context.height

    @property
    def fps(self) -> float:
        rate = self._stream.average_rate
        if rate:
            return float(rate)
        return 30.0  # Fallback

    @property
    def total_frames(self) -> Optional[int]:
        frames = self._stream.frames
        return frames if frames > 0 else None

    @property
    def duration_seconds(self) -> Optional[float]:
        if self._stream.duration and self._stream.time_base:
            return float(self._stream.duration * self._stream.time_base)
        if self._container.duration:
            return self._container.duration / av.time_base
        return None

    def frames(self) -> Generator[Tuple[np.ndarray, int, float], None, None]:
        """
        Yield video frames as (rgb_array, frame_number, timestamp_ms).

        Yields:
            Tuple of (frame as numpy RGB uint8 array, frame index, timestamp in ms).
        """
        container = av.open(self.file_path)
        stream = container.streams.video[0]

        # Decode in thread for better performance
        stream.thread_type = "AUTO"

        frame_number = 0
        for packet in container.demux(stream):
            for frame in packet.decode():
                # Convert to RGB numpy array
                rgb_frame = frame.to_ndarray(format="rgb24")
                timestamp_ms = float(frame.pts * stream.time_base * 1000) if frame.pts else 0.0

                yield rgb_frame, frame_number, timestamp_ms
                frame_number += 1

        container.close()

    def close(self) -> None:
        """Release video resources."""
        if self._container:
            self._container.close()
            self._container = None
