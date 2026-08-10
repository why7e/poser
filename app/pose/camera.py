"""Threaded webcam capture.

Reading frames on a background thread and always handing out the *latest* frame
using a buffer.

Usage::

    with CameraStream(config) as cam:
        frame = cam.read()   # newest BGR frame, or None until the first arrives
"""

from __future__ import annotations

import threading
from typing import Optional

import cv2
import numpy as np

from ..config import CameraConfig


class CameraError(RuntimeError):
    """Raised when the webcam cannot be opened."""


class CameraStream:
    def __init__(self, config: CameraConfig) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            config: Configuration controlling this operation (CameraConfig).

        Returns:
            None.

        """
        self._config = config
        self._capture: Optional[cv2.VideoCapture] = None
        self._frame: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._running = False

    def start(self) -> "CameraStream":
        """Open and configures the webcam, start its reader thread, and return this stream.

        Returns:
            CameraStream.

        """
        cap = cv2.VideoCapture(self._config.index)
        if not cap.isOpened():
            raise CameraError(
                f"Could not open webcam at index {self._config.index}. "
                "Check the device is connected and not in use by another app, "
                "and that camera permissions are granted."
            )
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._config.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._config.height)
        cap.set(cv2.CAP_PROP_FPS, self._config.fps)
        # Keep OpenCV's own buffer tiny so we stay close to real time.
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        self._capture = cap
        self._running = True
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()
        return self

    def _reader(self) -> None:
        """Continuously reads camera frames into the protected latest-frame buffer while the stream is running.

        Returns:
            None.

        """
        assert self._capture is not None
        while self._running:
            ok, frame = self._capture.read()
            if not ok:
                continue
            with self._lock:
                self._frame = frame

    def read(self) -> Optional[np.ndarray]:
        """Return a copy of the most recent frame, or None if none yet.

        Returns:
            Optional[np.ndarray].

        """
        with self._lock:
            if self._frame is None:
                return None
            return self._frame.copy()

    @property
    def resolution(self) -> tuple[int, int]:
        """Actual (width, height) negotiated with the device.

        Returns:
            tuple[int, int].

        """
        if self._capture is None:
            return (self._config.width, self._config.height)
        w = int(self._capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return (w, h)

    def stop(self) -> None:
        """Stop the reader thread and release the webcam.

        Returns:
            None.

        """
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    def __enter__(self) -> "CameraStream":
        """Enters the managed resource context and return the resource.

        Returns:
            'CameraStream'.

        """
        return self.start()

    def __exit__(self, *exc) -> None:
        """Exit the managed resource context and release its resources.

        Args:
            exc: Exc (unspecified type).

        Returns:
            None.

        """
        self.stop()
