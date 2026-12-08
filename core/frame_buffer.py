"""Thread-safe latest-frame storage."""

from threading import Lock
from time import monotonic
import numpy as np


class LatestFrameBuffer:

    def __init__(self) -> None:
        self._lock = Lock()
        self._frame: np.ndarray | None = None
        self._sequence: int = 0
        self._timestamp: float | None = None


    def publish(self, frame: np.ndarray) -> int:
        if not isinstance(frame, np.ndarray):
            raise TypeError("Frame should be a NumPy array")

        if frame.size == 0:
            raise ValueError("Frame should not be empty")

        if frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("Frame should contain three color channels")

        if frame.dtype != np.uint8:
            raise TypeError("Frame dtype should be uint8")

        frame_copy = frame.copy()

        with self._lock:
            self._frame = frame_copy
            self._sequence += 1
            self._timestamp = monotonic()
            return self._sequence


    def get_latest(self) -> tuple[np.ndarray | None, int, float | None]:
        with self._lock:
            frame = self._frame
            sequence = self._sequence
            timestamp = self._timestamp

        return (
            frame.copy() if frame is not None else None,
            sequence,
            timestamp
        )


    def get_if_new(self, last_sequence: int) -> tuple[np.ndarray | None, int, float | None]:
        if type(last_sequence) is not int:
            raise TypeError("Sequence should be an integer")

        if last_sequence < 0:
            raise ValueError("Sequence should not be negative")

        with self._lock:
            sequence = self._sequence
            timestamp = self._timestamp
            frame = self._frame

            if sequence <= last_sequence or frame is None:
                return None, sequence, timestamp

        return frame.copy(), sequence, timestamp


    def has_frame(self) -> bool:
        with self._lock:
            return self._frame is not None


    def get_sequence(self) -> int:
        with self._lock:
            return self._sequence


    def clear(self) -> None:
        with self._lock:
            self._frame = None
            self._timestamp = None