"""
Pose matching engine.

Decides whether a live ``PoseResult`` corresponds to any previously saved pose.
Intentionally translation and scale independent by comparing unit vectors of
each bone.

Poses outside of a given tolerance or match ratio are not considered a match,
and will never be returned.

Typical use::

    patient = patient_library.get_patient(patient_id)
    matcher = PoseMatcher(patient, config.matcher)

    # later, per frame:
    hit = matcher.match(live_result)
    if hit:
        print("matched", hit.name, "score", hit.score)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Literal, Mapping, Protocol

from .config import MatcherConfig
from .landmarks import (
    Landmark,
    PoseLandmark,
    PoseResult,
    WorldLandmark,
)

from .exercise import DEFAULT_MATCH_CONNECTIONS, Exercise, ExercisePose

#: Smallest bone length (in landmark units) we trust to define a direction;
#: shorter than this and the unit vector is dominated by noise, so we skip it.
_MIN_BONE_LENGTH = 1e-6

PoseType = Literal["start", "target"]


class ExerciseSource(Protocol):
    """Any ordered collection exposing exercises for matching."""

    @property
    def exercises(self) -> Iterable[Exercise]: ...


@dataclass(frozen=True, slots=True)
class MatchResult:
    """
    Outcome of comparing a live pose against one saved pose.

    Attributes:
        name: Name of the saved pose this result is for.
        keystroke: Key bound to the saved pose, in pynput notation (see
            ``Exercise``); ``None`` if the exercise has no key bound.
        matched: Whether the pose is considered detected.
        score: Fraction [0, 1] of comparable bones that fell within tolerance.
        mean_error_deg: Mean angular error over comparable bones (lower = closer).
        max_error_deg: Worst single-bone angular error.
        compared: Number of bones that could be compared (visible in both).
        start_pose: Name of the pose that must be matched before this one can
            trigger its keystroke, echoed from ``Exercise``; ``None`` if this
            pose is standalone. See ``PoseSequencer``.
        hold_duration_seconds: How long this target pose must stay matched
            before the sequencer fires. ``0`` means fire immediately. Start
            poses always use ``0``.
    """

    name: str
    keystroke: str | None
    matched: bool
    score: float
    mean_error_deg: float
    max_error_deg: float
    compared: int
    start_pose: str | None = None
    hold_duration_seconds: float = 0.0

    exercise_name: str | None = None
    pose_type: PoseType | None = None

class PoseMatcher:
    """
    Matches live pose results against saved exercises.
    The matcher does not create, edit, save or load exercises.
    """

    def __init__(
        self,
        library: ExerciseSource,
        config: MatcherConfig | None = None,
        connections: Iterable[tuple[int, int]] | None = None,
    ) -> None:
        self._library = library
        self._config = config or MatcherConfig()
        self._connections = (
            tuple(connections) if connections is not None else DEFAULT_MATCH_CONNECTIONS
        )

    # ---- matching -----------------------------------------------------------

    def match(self, result: PoseResult) -> MatchResult | None:
        """
        Return the best matching saved pose, or None if nothing matches.
        """
        for candidate in self.rank(result):
            if candidate.matched:
                return candidate
        return None

    def rank(self, result: PoseResult) -> list[MatchResult]:
        """
        Score the live pose against every saved pose.

        Returns results sorted best-first (highest score, then lowest mean
        error).
        """
        if not result.detected:
            return []

        results: list[MatchResult] = []

        for exercise in self._library.exercises:
            if not exercise.enabled:
                continue

            if exercise.start_pose is not None:
                results.append(
                    self._evaluate(
                        exercise=exercise,
                        saved_pose=exercise.start_pose,
                        result=result,
                        pose_type="start",
                    )
                )

            if exercise.target_pose is not None:
                results.append(
                    self._evaluate(
                        exercise=exercise,
                        saved_pose=exercise.target_pose,
                        result=result,
                        pose_type="target",
                    )
                )
        results.sort(key=lambda match: (-match.score, match.mean_error_deg))
        return results

    def _evaluate(self, exercise: Exercise, saved_pose: ExercisePose, result: PoseResult, pose_type: PoseType) -> MatchResult:
        connections = self._connections_for_exercise(exercise, saved_pose)

        saved_pts, live_pts = self._resolve_space(saved_pose, result)
        saved_dirs = self._bone_directions(saved_pts, connections)
        live_dirs = self._bone_directions(live_pts, connections)

        shared = saved_dirs.keys() & live_dirs.keys()

        start_pose_name = (
            exercise.start_pose.pose_name
            if (pose_type == "target" and exercise.start_pose is not None)
            else None
        )

        # Only a target pose should trigger the exercise key.
        keystroke = (exercise.keystroke if pose_type == "target" else None)
        # Hold duration only applies to the target pose (before the key fires).
        hold_duration = (
            exercise.hold_duration_seconds if pose_type == "target" else 0.0
        )
        if not shared:
            return MatchResult(
                name=saved_pose.pose_name,
                keystroke=keystroke,
                matched=False,
                score=0.0,
                mean_error_deg=180.0,
                max_error_deg=180.0,
                compared=0,
                start_pose=start_pose_name,
                hold_duration_seconds=hold_duration,
                exercise_name=exercise.name,
                pose_type=pose_type,
            )

        # Computes the angular error for every selected bone
        errors = [
            _angle_between(saved_dirs[connection], live_dirs[connection])
            for connection in shared
        ]
        compared = len(errors)

        # Compare each error against tolerance_deg
        within_tolerance = sum(1 for e in errors if e <= exercise.tolerance_deg)
        score = within_tolerance / compared

        # A pose using only a few selected bones should not be forced to meet
        # the global minimum connection count.
        available_connections = len(connections)
        required_connections = min(
            self._config.min_connections,
            available_connections,
        )

        matched = compared >= required_connections and score >= exercise.min_match_ratio

        return MatchResult(
            name=saved_pose.pose_name,
            keystroke=keystroke,
            matched=matched,
            score=score,
            mean_error_deg=sum(errors) / compared,
            max_error_deg=max(errors),
            compared=compared,
            start_pose=start_pose_name,
            hold_duration_seconds=hold_duration,
            exercise_name=exercise.name,
            pose_type=pose_type,
        )

    def _resolve_space(
        self, saved_pose: ExercisePose, result: PoseResult
    ) -> tuple[
        Mapping[int, Landmark | WorldLandmark] | tuple[Landmark | WorldLandmark, ...],
        Mapping[int, Landmark | WorldLandmark] | tuple[Landmark | WorldLandmark, ...],
    ]:
        """
        Choose the coordinate space that both the saved and live poses are
        defined in, preferring metric world space (camera-independent) when it
        is available on both sides, and falling back to normalized image space.
        """
        if (
            self._config.use_world_landmarks
            and saved_pose.world_landmarks
            and result.world_landmarks
        ):
            return saved_pose.world_landmarks, result.world_landmarks
        return saved_pose.landmarks, result.landmarks

    def _connections_for_exercise(
        self,
        exercise: Exercise,
        pose: ExercisePose,
    ) -> tuple[tuple[int, int], ...]:
        """
        Return only connections whose endpoints are included in the exercise

        If no selection was stored, use all configured matching connections.
        """
        if exercise.selected_landmarks is not None:
            selected = set(exercise.selected_landmarks)
        else:
            selected = set(pose.landmarks)

        return tuple(
            (start, end)
            for start, end in self._connections
            if start in selected and end in selected
        )

    def _bone_directions(
        self,
        points: Mapping[int, Landmark | WorldLandmark]|tuple[Landmark | WorldLandmark, ...],
        connections: Iterable[tuple[int, int]],
    ) -> dict[tuple[int, int], tuple[float, float, float]]:
        """
        Unit direction vector of each usable bone, keyed by its connection.

        Each bone connection (a, b) is defined in POSE_CONNECTIONS from landmarks.py
        """
        cfg = self._config
        directions: dict[tuple[int, int], tuple[float, float, float]] = {}
        if not points:
            return directions

        for start_index, end_index in connections:
            if isinstance(points, dict):
                start = points.get(start_index)
                end = points.get(end_index)

                if start is None or end is None:
                    continue
            else:
                if start_index >= len(points) or end_index >= len(points):
                    continue
                start, end = points[start_index], points[end_index]
            if (
                start.visibility < cfg.min_visibility
                or end.visibility < cfg.min_visibility
            ):
                continue

            dx = end.x - start.x
            dy = end.y - start.y
            dz = end.z - start.z

            length = math.sqrt(dx * dx + dy * dy + dz * dz)

            if length < _MIN_BONE_LENGTH:
                continue
            directions[(start_index, end_index)] = (
                dx / length,
                dy / length,
                dz / length,
            )
        return directions

def _angle_between(
    u: tuple[float, float, float], v: tuple[float, float, float]
) -> float:
    """
    Angle in degrees between two unit vectors.

    acos(dot) gives the degree difference between the two.
    """
    dot = u[0] * v[0] + u[1] * v[1] + u[2] * v[2]
    # Guard against math errors
    dot = max(-1.0, min(1.0, dot))
    return math.degrees(math.acos(dot))
