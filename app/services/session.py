"""Lifecycle and repetition tracking for live pose sessions."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from ..reports.session_stats import SessionStats


class SessionService:
    """Coordinate mutable session state shared by the camera and API threads."""

    def __init__(self) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Returns:
            None.

        """
        self.lock = threading.RLock()
        self.stats = SessionStats()
        self.active = False
        self.latest_report: Path | None = None
        self.latest_valid_exercise: str | None = None
        self.latest_valid_exercise_time = 0.0
        self.previous_held_name: str | None = None
        self.last_held_time = 0.0

    def start(
        self, patient_id: str, *, matcher: Any, controller: Any, sequencer: Any
    ) -> dict[str, Any]:
        """Reset runtime collaborators, start statistics, and return initial state.

        Args:
            patient_id: Patient identifier (str).
            matcher: Pose matcher used by the session (Any).
            controller: Controller (Any).
            sequencer: Sequencer (Any).

        Returns:
            dict[str, Any].

        """
        sequencer.reset()
        if matcher is not None:
            matcher.reset()
        controller.release_all()

        self.previous_held_name = None
        self.latest_report = None
        self.latest_valid_exercise = None
        with self.lock:
            self.stats.start(patient_id)
            result = self.stats.to_dict()
        self.active = True
        return result

    def end(self, *, matcher: Any, controller: Any, sequencer: Any) -> dict[str, Any]:
        """Release runtime state, end statistics, and return the completed session summary.

        Args:
            matcher: Pose matcher used by the session (Any).
            controller: Controller (Any).
            sequencer: Sequencer (Any).

        Returns:
            dict[str, Any].

        """
        self.previous_held_name = None
        self.active = False
        controller.release_all()
        sequencer.reset()
        if matcher is not None:
            matcher.reset()
        with self.lock:
            self.stats.end()
            return self.stats.to_dict()

    def record_decision(
        self,
        decision: Any,
        now: float,
        *,
        highlight_seconds: float,
        release_seconds: float,
    ) -> None:
        """Record decision.

        Args:
            decision: Current pose-sequencer decision (Any).
            now: Current monotonic timestamp (float).
            highlight_seconds: Highlight seconds (float).
            release_seconds: Release seconds (float).

        Returns:
            None.

        """
        if decision.tap is not None:
            with self.lock:
                self.stats.record(decision.tap)
            self.latest_valid_exercise = decision.tap.exercise_name
            self.latest_valid_exercise_time = now
        elif decision.hold is not None and decision.hold.pose_type == "target":
            if decision.hold.name != self.previous_held_name:
                with self.lock:
                    self.stats.record(decision.hold)
            self.previous_held_name = decision.hold.name
            self.last_held_time = now
            self.latest_valid_exercise = decision.hold.exercise_name
            self.latest_valid_exercise_time = now
        elif decision.hold is not None:
            self.latest_valid_exercise = None
            self.latest_valid_exercise_time = 0.0
        else:
            if (
                self.previous_held_name is not None
                and now - self.last_held_time >= release_seconds
            ):
                self.previous_held_name = None
            if (
                self.latest_valid_exercise is not None
                and now - self.latest_valid_exercise_time >= highlight_seconds
            ):
                self.latest_valid_exercise = None

    def clear_match_state(self) -> None:
        """Clear match state.

        Returns:
            None.

        """
        self.previous_held_name = None
        self.latest_valid_exercise = None

    def stats_dict(self) -> dict[str, Any]:
        """Return dict.

        Returns:
            dict[str, Any].

        """
        with self.lock:
            return self.stats.to_dict()

    def match_payload(self, patient_id: str | None) -> dict[str, Any]:
        """Build the frontend match payload from the active session and latest successful exercise.

        Args:
            patient_id: Patient identifier (str | None).

        Returns:
            dict[str, Any].

        """
        matched = self.active and self.latest_valid_exercise is not None
        return {
            "matched": matched,
            "exercise_name": self.latest_valid_exercise if matched else None,
            "patient_id": patient_id,
        }
