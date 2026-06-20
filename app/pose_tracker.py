"""
MediaPipe Tasks Pose Landmarker wrapper.

Converts frames in and plain ``PoseResult`` objects out.
The ``PoseEstimator`` Protocol documents the seam where a different
model could be dropped in later.
"""

from __future__ import annotations

from typing import Protocol

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from .config import ModelConfig
from .landmarks import Landmark, PoseResult, WorldLandmark
from .model_downloader import ensure_model


class PoseEstimator(Protocol):
    """Interface the pipeline relies on. Implement this to swap models."""

    def process(self, frame_bgr: np.ndarray, timestamp_ms: int) -> PoseResult: ...

    def close(self) -> None: ...


class PoseTracker:
    """
    MediaPipe-backed estimator running in synchronous VIDEO mode.

    VIDEO mode returns results in order on the calling thread, which keeps the
    overlay perfectly in sync with the frame it was computed from.
    """

    def __init__(self, config: ModelConfig) -> None:
        model_path = str(ensure_model(config))
        options = vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=model_path),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=config.min_pose_detection_confidence,
            min_pose_presence_confidence=config.min_pose_presence_confidence,
            min_tracking_confidence=config.min_tracking_confidence,
            output_segmentation_masks=False,
        )
        self._landmarker = vision.PoseLandmarker.create_from_options(options)
        self._last_ts = -1

    def process(self, frame_bgr: np.ndarray, timestamp_ms: int) -> PoseResult:
        height, width = frame_bgr.shape[:2]

        # MediaPipe requires that all frame timestamps be sequential
        if timestamp_ms <= self._last_ts:
            timestamp_ms = self._last_ts + 1
        self._last_ts = timestamp_ms

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)

        if not result.pose_landmarks:
            return PoseResult(
                timestamp_ms=timestamp_ms, image_width=width, image_height=height
            )

        # Only handling the first detected individual
        landmarks = tuple(
            Landmark(lm.x, lm.y, lm.z, lm.visibility, lm.presence)
            for lm in result.pose_landmarks[0]
        )
        world = ()
        if result.pose_world_landmarks:
            world = tuple(
                WorldLandmark(lm.x, lm.y, lm.z, lm.visibility, lm.presence)
                for lm in result.pose_world_landmarks[0]
            )

        return PoseResult(
            timestamp_ms=timestamp_ms,
            image_width=width,
            image_height=height,
            landmarks=landmarks,
            world_landmarks=world,
        )

    def close(self) -> None:
        self._landmarker.close()

    def __enter__(self) -> "PoseTracker":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
