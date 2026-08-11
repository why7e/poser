"""Pose matching engine.

Decides whether a live ``PoseResult`` corresponds to any previously saved pose.
Intentionally translation and scale independent by comparing unit vectors of
each bone, and independent of the direction the patient is facing when matching
in world space (see ``_yaw_aligned``).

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
from dataclasses import dataclass, replace
from typing import Iterable, Literal, Mapping, Protocol

from ..config import MatcherConfig
from ..domain.landmarks import (
    Landmark,
    PoseLandmark,
    PoseResult,
    WorldLandmark,
)

from ..domain.exercise import DEFAULT_MATCH_CONNECTIONS, Exercise, ExercisePose

#: Smallest bone length (in landmark units) we trust to define a direction;
#: shorter than this and the unit vector is dominated by noise, so we skip it.
#: Only used when the body is too occluded to measure a torso.
_MIN_BONE_LENGTH = 1e-6

#: The same floor expressed against the body itself. A bone shorter than this
#: fraction of the hip-to-shoulder distance is noise whatever the units are.
_MIN_BONE_FRACTION = 0.08

#: Hip separation across the ground plane below which yaw cannot be measured,
#: e.g. the patient is lying down. Metres, so world space only.
_MIN_HIP_SEPARATION = 0.05

PoseType = Literal["start", "target"]

#: Either landmark storage form the matcher accepts: sparse (saved poses, keyed
#: by landmark index) or dense (live results, indexed positionally).
Points = (
    Mapping[int, "Landmark | WorldLandmark"] | tuple["Landmark | WorldLandmark", ...]
)


def _indexed(points: Points) -> Iterable[tuple[int, Landmark | WorldLandmark]]:
    """(index, landmark) pairs, for either storage form.

    Args:
        points: Points (Points).

    Returns:
        Iterable[tuple[int, Landmark | WorldLandmark]].

    """
    if isinstance(points, tuple):
        return enumerate(points)
    return points.items()


def _point(points: Points, index: int) -> Landmark | WorldLandmark | None:
    """One landmark by index, or None if this pose does not carry it.

    Args:
        points: Points (Points).
        index: Index (int).

    Returns:
        Landmark | WorldLandmark | None.

    """
    if isinstance(points, tuple):
        return points[index] if index < len(points) else None
    return points.get(index)


def _midpoint(
    points: Points, left_index: int, right_index: int
) -> tuple[float, float, float] | None:
    """Calculate the midpoint between two available landmarks.

    Args:
        points: Points (Points).
        left_index: Left index (int).
        right_index: Right index (int).

    Returns:
        coordinate tuple or None.

    """
    left = _point(points, left_index)
    right = _point(points, right_index)
    if left is None or right is None:
        return None
    return (
        (left.x + right.x) / 2,
        (left.y + right.y) / 2,
        (left.z + right.z) / 2,
    )


def _torso_scale(points: Points) -> float:
    """Hip-to-shoulder distance, or 0.0 if either end is missing.

    Args:
        points: Points (Points).

    Returns:
        float.

    """
    hips = _midpoint(points, int(PoseLandmark.LEFT_HIP), int(PoseLandmark.RIGHT_HIP))
    shoulders = _midpoint(
        points, int(PoseLandmark.LEFT_SHOULDER), int(PoseLandmark.RIGHT_SHOULDER)
    )
    if hips is None or shoulders is None:
        return 0.0
    return math.dist(hips, shoulders)


def _yaw_aligned(points: Points) -> Points | None:
    """Rotate about the vertical axis until the hip line squares up to the camera.

    World landmarks are hip-centred and metric but keep the camera's axes, so a
    patient standing on a different heading than the one they calibrated on
    reports every bone rotated by that difference. Rotating about the hips
    removes the heading and leaves trunk lean, and any twist of the shoulders
    against the hips, untouched.

    Returns None when there is no readable hip line to rotate against, e.g. a
    pose saved from an arm-only landmark selection, or a patient lying down.

    Args:
        points: Points (Points).

    Returns:
        Points | None.

    """
    left = _point(points, int(PoseLandmark.LEFT_HIP))
    right = _point(points, int(PoseLandmark.RIGHT_HIP))
    if left is None or right is None:
        return None

    dx = right.x - left.x
    dz = right.z - left.z
    separation = math.hypot(dx, dz)
    if separation < _MIN_HIP_SEPARATION:
        return None

    cos_yaw, sin_yaw = dx / separation, dz / separation
    return {
        index: replace(
            point,
            x=point.x * cos_yaw + point.z * sin_yaw,
            z=point.z * cos_yaw - point.x * sin_yaw,
        )
        for index, point in _indexed(points)
    }


class ExerciseSource(Protocol):
    """Any ordered collection exposing exercises for matching."""

    @property
    def exercises(self) -> Iterable[Exercise]:
        """Supply the ordered exercises that the matcher should evaluate.

        Returns:
            Iterable[Exercise].

        """
        ...


@dataclass(frozen=True, slots=True)
class MatchResult:
    """Outcome of comparing a live pose against one saved pose.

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
    """Match live pose results against saved exercises.

    The matcher does not create, edit, save or load exercises.
    """

    def __init__(
        self,
        library: ExerciseSource,
        config: MatcherConfig | None = None,
        connections: Iterable[tuple[int, int]] | None = None,
    ) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            library: Library (ExerciseSource).
            config: Configuration controlling this operation (MatcherConfig | None).
            connections: Connections (Iterable[tuple[int, int]] | None).

        Returns:
            None.

        """
        self._library = library
        self._config = config or MatcherConfig()
        self._connections = (
            tuple(connections) if connections is not None else DEFAULT_MATCH_CONNECTIONS
        )
        # Names of poses currently matched, which hold a widened tolerance until
        # they break. See MatcherConfig.release_factor.
        self._latched: set[str] = set()

    def reset(self) -> None:
        """Drop all hysteresis state. Call on session start/end.

        Returns:
            None.

        """
        self._latched.clear()

    # ---- matching -----------------------------------------------------------

    def match(self, result: PoseResult) -> MatchResult | None:
        """Return the best matching saved pose, or None if nothing matches.

        Args:
            result: Current pose-estimation or match result (PoseResult).

        Returns:
            MatchResult | None.

        """
        for candidate in self.rank(result):
            if candidate.matched:
                return candidate
        return None

    def rank(self, result: PoseResult) -> list[MatchResult]:
        """Score the live pose against every saved pose.

        Returns results sorted best-first (highest score, then lowest mean
        error).

        Args:
            result: Current pose-estimation or match result (PoseResult).

        Returns:
            list[MatchResult].

        """
        if not result.detected:
            # The patient has left the frame; nothing may stay latched.
            self._latched.clear()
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

    def _evaluate(
        self,
        exercise: Exercise,
        saved_pose: ExercisePose,
        result: PoseResult,
        pose_type: PoseType,
    ) -> MatchResult:
        """Score one saved pose against the live result using the exercise's matching settings.

        Args:
            exercise: Exercise being processed (Exercise).
            saved_pose: Saved pose (ExercisePose).
            result: Current pose-estimation or match result (PoseResult).
            pose_type: Start or target pose type (PoseType).

        Returns:
            MatchResult.

        """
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
        keystroke = exercise.keystroke if pose_type == "target" else None
        # Hold duration only applies to the target pose (before the key fires).
        hold_duration = exercise.hold_duration_seconds if pose_type == "target" else 0.0
        if not shared:
            self._latched.discard(saved_pose.pose_name)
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

        # An already-matched pose keeps a wider tolerance until it breaks, so a
        # bone resting on the threshold cannot toggle the match every frame.
        tolerance = exercise.tolerance_deg * (
            self._config.release_factor
            if saved_pose.pose_name in self._latched
            else 1.0
        )
        within_tolerance = sum(1 for e in errors if e <= tolerance)

        # Scored against the bones the saved pose actually carries, so dropping
        # a limb the therapist calibrated with counts as a failure rather than
        # shrinking the denominator. Bones never visible on either side (legs
        # below a laptop webcam, say) were never part of the exercise and are
        # left out of the score entirely.
        available_connections = len(saved_dirs)
        score = within_tolerance / available_connections

        # A pose using only a few selected bones should not be forced to meet
        # the global minimum connection count.
        required_connections = min(
            self._config.min_connections,
            available_connections,
        )

        matched = compared >= required_connections and score >= exercise.min_match_ratio

        if matched:
            self._latched.add(saved_pose.pose_name)
        else:
            self._latched.discard(saved_pose.pose_name)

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
    ) -> tuple[Points, Points]:
        """Choose the coordinate space that both the saved and live poses are.

        defined in, preferring metric world space (camera-independent) when it
        is available on both sides, and falling back to normalized image space.

        Yaw is only removed in world space; image-space depth is too noisy to
        recover a heading from.

        Args:
            saved_pose: Saved pose (ExercisePose).
            result: Current pose-estimation or match result (PoseResult).

        Returns:
            tuple[Points, Points].

        """
        if (
            self._config.use_world_landmarks
            and saved_pose.world_landmarks
            and result.world_landmarks
        ):
            if self._config.normalise_yaw:
                # Realigned per exercise per frame; hoist to one call per frame
                # if exercise counts ever grow enough to show up in the FPS.
                saved_aligned = _yaw_aligned(saved_pose.world_landmarks)
                live_aligned = _yaw_aligned(result.world_landmarks)
                # Align both or neither. A canonicalised live pose compared
                # against a saved one still in camera space is off by the
                # patient's whole heading.
                if saved_aligned is not None and live_aligned is not None:
                    return saved_aligned, live_aligned
            return saved_pose.world_landmarks, result.world_landmarks
        return saved_pose.landmarks, result.landmarks

    def _connections_for_exercise(
        self,
        exercise: Exercise,
        pose: ExercisePose,
    ) -> tuple[tuple[int, int], ...]:
        """Return only connections whose endpoints are included in the exercise.

        If no selection was stored, use all configured matching connections.

        Args:
            exercise: Exercise being processed (Exercise).
            pose: Pose (ExercisePose).

        Returns:
            tuple[tuple[int, int], ...].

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
        points: Points,
        connections: Iterable[tuple[int, int]],
    ) -> dict[tuple[int, int], tuple[float, float, float]]:
        """Return usable bone-direction vectors keyed by their connections.

        Each bone connection (a, b) is defined in POSE_CONNECTIONS from landmarks.py

        Args:
            points: Points (Points).
            connections: Connections (Iterable[tuple[int, int]]).

        Returns:
            dict[tuple[int, int], tuple[float, float, float]].

        """
        cfg = self._config
        directions: dict[tuple[int, int], tuple[float, float, float]] = {}
        if not points:
            return directions

        # Scale the noise floor to the body so it holds in both metric world
        # space and normalized image space.
        torso = _torso_scale(points)
        min_length = max(_MIN_BONE_LENGTH, torso * _MIN_BONE_FRACTION)

        for start_index, end_index in connections:
            start = _point(points, start_index)
            end = _point(points, end_index)
            if start is None or end is None:
                continue
            if (
                start.visibility < cfg.min_visibility
                or end.visibility < cfg.min_visibility
            ):
                continue

            dx = end.x - start.x
            dy = end.y - start.y
            dz = end.z - start.z

            length = math.sqrt(dx * dx + dy * dy + dz * dz)

            if length < min_length:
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
    """Angle in degrees between two unit vectors.

    acos(dot) gives the degree difference between the two.

    Args:
        u: U (tuple[float, float, float]).
        v: V (tuple[float, float, float]).

    Returns:
        float.

    """
    dot = u[0] * v[0] + u[1] * v[1] + u[2] * v[2]
    # Guard against math errors
    dot = max(-1.0, min(1.0, dot))
    return math.degrees(math.acos(dot))
