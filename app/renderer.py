"""
Draw the tracked skeleton (and status text) onto a frame.
"""

from __future__ import annotations

import cv2
import numpy as np

from .config import RenderConfig
from .landmarks import POSE_CONNECTIONS, PoseResult
from .pose_matcher import MatchResult

RED = (0, 0, 255)
YELLOW = (0, 255, 255)
GREEN = (0, 255, 0)

class SkeletonRenderer:
    def __init__(self, config: RenderConfig) -> None:
        self._config = config

    def draw(
        self, frame: np.ndarray, result: PoseResult, *, mirror: bool = False
    ) -> np.ndarray:
        """
        Annotate video ``frame`` with the skeleton/status and return it.

        Landmarks are in unmirrored frame coordinates, so a mirrored preview has
        to flip after the skeleton is drawn but before any text, which would
        otherwise read backwards. Callers must use the returned frame: it is a
        new array when ``mirror`` is set, and every later overlay (FPS, pose
        name) belongs on that one.
        """
        self._draw_skeleton(frame, result)
        if mirror:
            frame = cv2.flip(frame, 1)
        self._draw_status(frame, result)
        return frame

    def _draw_skeleton(self, frame: np.ndarray, result: PoseResult) -> None:
        if not result.detected:
            return

        cfg = self._config
        h, w = frame.shape[:2]
        landmarks = result.landmarks

        def visible(idx: int) -> bool:
            return landmarks[idx].visibility >= cfg.visibility_threshold

        def to_px(idx: int) -> tuple[int, int]:
            lm = landmarks[idx]
            return (round(lm.x * w), round(lm.y * h))

        # Connections first so joints draw on top.
        for start, end in POSE_CONNECTIONS:
            if visible(start) and visible(end):
                cv2.line(
                    frame, to_px(start), to_px(end),
                    cfg.connection_color, cfg.line_thickness, cv2.LINE_AA,
                )

        for idx in range(len(landmarks)):
            if visible(idx):
                cv2.circle(
                    frame, to_px(idx), cfg.point_radius,
                    cfg.point_color, -1, cv2.LINE_AA,
                )

    def _draw_status(self, frame: np.ndarray, result: PoseResult) -> None:
        cfg = self._config
        if not cfg.show_status:
            return
        text = "DETECTED" if result.detected else "NOT DETECTED"
        color = GREEN if result.detected else RED
        cv2.putText(
            frame, text, (12, 28),
            cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA,
        )

    def draw_fps(self, frame: np.ndarray, fps: float) -> np.ndarray:
        if not self._config.show_fps:
            return frame
        cv2.putText(
            frame, f"{fps:5.1f} FPS", (12, frame.shape[0] - 16),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, YELLOW, 2, cv2.LINE_AA,
        )
        return frame

    def show_pose_name(self, frame: np.ndarray, match: MatchResult | None) -> np.ndarray:
        """
        Display the matched pose name, or 'No match',
        if pose-name rendering is enabled.
        """

        if not self._config.show_pose_name:
            return frame

        if match is None:
            text = "No match"
            color = YELLOW
        elif isinstance(match, MatchResult):
            if match.exercise_name is not None and match.pose_type is not None:
                pose_label = (
                    "Start Pose" if match.pose_type == "start" else "Target Pose"
                )
                text = f"{match.exercise_name} - {pose_label}"
            else:
                # Compatibility fallback
                text = match.name
            color = GREEN
        else:
            return frame

        cv2.putText(
            frame, text, (12, 60),
            cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA,
        )
        return frame
