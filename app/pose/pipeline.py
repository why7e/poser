"""Yield model- and display-agnostic frame and pose-result pairs.

This wrapper performs pipeline actions unrelated to models, windows, or GUIs.

The frame yielded is the *same* frame the landmarks were computed from, so any
consumer can overlay without coordinate mismatch.

Frames are handed to the model unmirrored. MediaPipe reads anatomical left and
right from appearance, so flipping the frame first swaps every LEFT_/RIGHT_
label and silently invalidates poses calibrated the other way round. Consumers
that want a mirrored preview pass ``mirror=True`` to ``SkeletonRenderer.draw``,
which flips between the skeleton and the text.
"""

from __future__ import annotations

import time
from typing import Iterator

import numpy as np

from .camera import CameraStream
from ..config import AppConfig
from ..domain.landmarks import PoseResult
from .pose_tracker import PoseEstimator, PoseTracker


class PosePipeline:
    def __init__(
        self,
        config: AppConfig,
        estimator: PoseEstimator | None = None,
    ) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            config: Configuration controlling this operation (AppConfig).
            estimator: Estimator (PoseEstimator | None).

        Returns:
            None.

        """
        self._config = config
        self._camera = CameraStream(config.camera)
        # Allow injecting a fake/alternative estimator (tests, model swaps).
        self._estimator = estimator or PoseTracker(config.model)
        self._t0 = 0.0

    def _now_ms(self) -> int:
        """Return ms.

        Returns:
            int.

        """
        return int((time.monotonic() - self._t0) * 1000)

    def stream(self) -> Iterator[tuple[np.ndarray, PoseResult]]:
        """Yield (frame, PoseResult) pairs until stopped.

        Waits until the first frame is available, then runs continuously. The
        caller controls the loop (and can break out at any time).

        Returns:
            Iterator[tuple[np.ndarray, PoseResult]].

        """
        self._t0 = time.monotonic()
        self._camera.start()
        try:
            while True:
                frame = self._camera.read()
                if frame is None:
                    time.sleep(0.005)  # slow loop down
                    continue

                result = self._estimator.process(frame, self._now_ms())
                yield frame, result
        finally:
            self.close()

    def close(self) -> None:
        """Close the pose estimator and camera resources.

        Returns:
            None.

        """
        self._camera.stop()
        self._estimator.close()
