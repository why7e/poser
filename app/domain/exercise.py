from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Literal

from ..config import MatcherConfig
from .landmarks import (
    POSE_CONNECTIONS,
    Landmark,
    PoseLandmark,
    PoseResult,
    WorldLandmark,
)

PoseType = Literal["start", "target"]

#: Matching defaults for an exercise the caller did not configure.
_MATCHER_DEFAULTS = MatcherConfig()

#: Hand landmarks. Their bones are a few centimetres long, so landmark noise
#: swings their direction by tens of degrees and they carry no usable signal.
_FINGER_LANDMARKS = frozenset(
    {
        int(PoseLandmark.LEFT_PINKY),
        int(PoseLandmark.RIGHT_PINKY),
        int(PoseLandmark.LEFT_INDEX),
        int(PoseLandmark.RIGHT_INDEX),
        int(PoseLandmark.LEFT_THUMB),
        int(PoseLandmark.RIGHT_THUMB),
    }
)

#: Bones used for matching: the full skeleton minus the face and the hands.
DEFAULT_MATCH_CONNECTIONS: tuple[tuple[int, int], ...] = tuple(
    (start, end)
    for start, end in POSE_CONNECTIONS
    if min(start, end) >= int(PoseLandmark.LEFT_SHOULDER)
    and not _FINGER_LANDMARKS & {start, end}
)


def _normalise_selected_landmarks(
    selected_landmarks: Iterable[int | PoseLandmark] | None,
) -> tuple[int, ...] | None:
    """Validate and normalise selected landmark indexes.

    None means that all available body landmarks should be used.

    Args:
        selected_landmarks: Selected landmarks (Iterable[int | PoseLandmark] | None).

    Returns:
        tuple[int, ...] | None.

    """
    if selected_landmarks is None:
        return None

    selected = tuple(dict.fromkeys(int(landmark) for landmark in selected_landmarks))

    if not selected:
        raise ValueError("At least one landmark must be selected.")

    valid_indexes = {int(landmark) for landmark in PoseLandmark}
    invalid = [index for index in selected if index not in valid_indexes]

    if invalid:
        raise ValueError(
            f"Invalid landmark indexes: {invalid}. "
            f"Expected values between 0 and {len(PoseLandmark) - 1}."
        )

    # Matching uses bone directions, so at least one connected pair is required.
    selected_set = set(selected)
    usable_connections = [
        (start, end)
        for start, end in DEFAULT_MATCH_CONNECTIONS
        if (start in selected_set and end in selected_set)
    ]

    if not usable_connections:
        raise ValueError(
            "The selected landmarks do not form any connected bones. "
            "Select at least two directly connected joints."
        )

    return selected


def _validate_overrides(
    tolerance_deg: float | None,
    min_match_ratio: float | None,
    hold_duration_seconds: float | None = None,
) -> None:
    """Reject out-of-range matching overrides; ``None`` (use the default) is fine.

    ``tolerance_deg`` is an angle between unit bone vectors, so beyond 90 degrees
    a bone points further away than toward the target. ``min_match_ratio`` is a
    fraction of bones, so it lives in [0, 1]. ``hold_duration_seconds`` is how
    long the target pose must stay matched before it counts (0 = instant).

    Args:
        tolerance_deg: Tolerance deg (float | None).
        min_match_ratio: Min match ratio (float | None).
        hold_duration_seconds: Hold duration seconds (float | None).

    Returns:
        None.

    """
    # Persisted data may be edited manually, so reject non-finite numbers too.
    if tolerance_deg is not None and (
        not math.isfinite(tolerance_deg) or not 0.0 <= tolerance_deg <= 90.0
    ):
        raise ValueError(
            f"tolerance_deg must be between 0 and 90, received {tolerance_deg!r}."
        )
    if min_match_ratio is not None and (
        not math.isfinite(min_match_ratio) or not 0.0 <= min_match_ratio <= 1.0
    ):
        raise ValueError(
            f"min_match_ratio must be between 0 and 1, received {min_match_ratio!r}."
        )
    if hold_duration_seconds is not None and (
        not math.isfinite(hold_duration_seconds)
        or not 0.0 <= hold_duration_seconds <= 10.0
    ):
        raise ValueError(
            "hold_duration_seconds must be between 0 and 10, "
            f"received {hold_duration_seconds!r}."
        )


def _as_float(value: object, field_name: str) -> float:
    """Convert a numeric setting to float with a domain-friendly error.

    Args:
        value: Value (object).
        field_name: Field name (str).

    Returns:
        float.

    """
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a number.")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a number.") from exc


def _landmark_to_dict(landmark: Landmark | WorldLandmark) -> dict:
    """Serialize one image- or world-space landmark into persistence-ready primitives.

    Args:
        landmark: Landmark (Landmark | WorldLandmark).

    Returns:
        dict.

    """
    return {
        "x": landmark.x,
        "y": landmark.y,
        "z": landmark.z,
        "visibility": landmark.visibility,
        "presence": landmark.presence,
    }


@dataclass(slots=True)
class ExercisePose:
    """A pose belonging to an exercise.

    Pose-specific data only belongs here. Matching settings belong to the
    parent Exercise.
    """

    pose_name: str
    landmarks: dict[int, Landmark] = field(default_factory=dict)
    world_landmarks: dict[int, WorldLandmark] = field(default_factory=dict)
    image: str | None = None

    def __post_init__(self) -> None:
        """Normalize and validate the newly created dataclass instance.

        Returns:
            None.

        """
        self.validate()

    def validate(self, *, require_landmarks: bool = False) -> None:
        """Normalise pose metadata and optionally require captured landmarks.

        Args:
            require_landmarks: Require landmarks (bool).

        Returns:
            None.

        """
        if not isinstance(self.pose_name, str):
            raise ValueError("Pose ID must be a string.")

        self.pose_name = self.pose_name.strip()
        if not self.pose_name:
            raise ValueError("Pose ID is required.")

        if self.image is not None:
            if not isinstance(self.image, str):
                raise ValueError("Pose image must be a string or null.")
            self.image = self.image.strip() or None

        if require_landmarks and not self.landmarks:
            raise ValueError(f"Pose {self.pose_name!r} has no landmarks.")

    @classmethod
    def from_result(
        cls,
        pose_name: str,
        result: PoseResult,
        *,
        selected_landmarks: Iterable[int | PoseLandmark] | None = None,
        image: str | None = None,
    ) -> "ExercisePose":
        """Capture the current pose from a live ``PoseResult`` and store it.

        Args:
            pose_name: Pose identifier (str).
            result: Current pose-estimation or match result (PoseResult).
            selected_landmarks: Selected landmarks (Iterable[int | PoseLandmark] |
                                None).
            image: Managed pose-image path (str | None).

        Returns:
            'ExercisePose'.

        """
        if not result.detected:
            raise ValueError("Cannot capture a pose: no body detected in the frame.")

        selected = _normalise_selected_landmarks(selected_landmarks)

        if selected is None:
            indexes = tuple(range(len(result.landmarks)))
        else:
            indexes = selected

        landmarks = {
            index: result.landmarks[index]
            for index in indexes
            if index < len(result.landmarks)
        }

        # Capture the metric world-space landmarks for the same indices, so
        # matching can compare camera-independent 3D bone directions. May be
        # empty if the model produced no world landmarks for this frame; the
        # matcher then falls back to image space.
        world_landmarks = {
            index: result.world_landmarks[index]
            for index in indexes
            if index < len(result.world_landmarks)
        }

        if not landmarks:
            raise ValueError("No usable landmarks were captured.")

        return cls(
            pose_name=pose_name,
            landmarks=landmarks,
            world_landmarks=world_landmarks,
            image=image,
        )

    def to_dict(self) -> dict:
        """Validate and serialize this captured exercise pose.

        Returns:
            dict.

        """
        self.validate(require_landmarks=True)
        return {
            "pose_name": self.pose_name,
            "landmarks": [
                {
                    "index": index,
                    **_landmark_to_dict(landmark),
                }
                for index, landmark in self.landmarks.items()
            ],
            "world_landmarks": [
                {
                    "index": index,
                    **_landmark_to_dict(landmark),
                }
                for index, landmark in self.world_landmarks.items()
            ],
            "image": self.image,
        }

    @classmethod
    def from_dict(
        cls,
        data: dict,
    ) -> "ExercisePose":
        """Validate persisted pose data and reconstructs an ExercisePose.

        Args:
            data: Validated or serialized input data (dict).

        Returns:
            ExercisePose.

        """
        raw_pose_name = data["pose_name"]
        if not isinstance(raw_pose_name, str):
            raise ValueError("Saved pose ID must be a string.")
        pose_name = raw_pose_name.strip()

        if not pose_name:
            raise ValueError("Saved pose has an empty pose ID.")

        landmarks: dict[int, Landmark] = {}

        raw_landmarks = data.get("landmarks", ())
        if not isinstance(raw_landmarks, list):
            raise ValueError("Saved pose landmarks must be a JSON list.")
        for item in raw_landmarks:
            landmark_data = dict(item)
            index = int(landmark_data.pop("index"))

            landmarks[index] = Landmark(**landmark_data)

        if not landmarks:
            raise ValueError(f"Pose {pose_name!r} has no landmarks.")

        world_landmarks: dict[int, WorldLandmark] = {}

        for item in data.get("world_landmarks", ()):
            landmark_data = dict(item)
            index = int(landmark_data.pop("index"))

            world_landmarks[index] = WorldLandmark(**landmark_data)

        return cls(
            pose_name=pose_name,
            landmarks=landmarks,
            world_landmarks=world_landmarks,
            image=data.get("image"),
        )


@dataclass(slots=True)
class Exercise:
    """A complete user-facing exercise.

    The start pose is optional. The target pose is required before saving.
    """

    name: str
    keystroke: str | None = None
    tolerance_deg: float = _MATCHER_DEFAULTS.tolerance_deg
    min_match_ratio: float = _MATCHER_DEFAULTS.min_match_ratio
    # Seconds the target pose must stay matched before the exercise counts.
    # 0 means the pose counts as soon as it matches (current behaviour).
    hold_duration_seconds: float = 0.0
    enabled: bool = True

    selected_landmarks: tuple[int, ...] | None = None

    start_pose: ExercisePose | None = None
    target_pose: ExercisePose | None = None

    def __post_init__(self) -> None:
        """Normalize and validate the newly created dataclass instance.

        Returns:
            None.

        """
        self.validate()

    def validate(self, *, require_target: bool = False) -> None:
        """Validate the exercise before it is attached or persisted.

        Args:
            require_target: Require target (bool).

        Returns:
            None.

        """
        if not isinstance(self.name, str):
            raise ValueError("Exercise name must be a string.")
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Exercise name is required.")
        self.tolerance_deg = _as_float(self.tolerance_deg, "Exercise tolerance")
        self.min_match_ratio = _as_float(self.min_match_ratio, "Minimum match ratio")
        self.hold_duration_seconds = _as_float(
            self.hold_duration_seconds, "Hold duration"
        )
        _validate_overrides(
            self.tolerance_deg,
            self.min_match_ratio,
            self.hold_duration_seconds,
        )
        self.selected_landmarks = _normalise_selected_landmarks(self.selected_landmarks)
        if self.keystroke is not None:
            if not isinstance(self.keystroke, str):
                raise ValueError("Exercise keystroke must be a string or null.")
            self.keystroke = self.keystroke.strip() or None
        if not isinstance(self.enabled, bool):
            raise ValueError("Exercise enabled state must be a boolean.")
        for pose in (self.start_pose, self.target_pose):
            if pose is not None:
                pose.validate(require_landmarks=require_target)
        if require_target and self.target_pose is None:
            raise ValueError(f"Exercise {self.name!r} has no target pose.")

    def record_pose(
        self,
        pose_type: PoseType,
        result: PoseResult,
        *,
        pose_name: str,
        image: str | None = None,
    ) -> ExercisePose:
        """Capture and assign this exercise's start or target pose.

        Args:
            pose_type: Start or target pose type (PoseType).
            result: Current pose-estimation or match result (PoseResult).
            pose_name: Pose identifier (str).
            image: Managed pose-image path (str | None).

        Returns:
            ExercisePose.

        """
        if pose_type not in ("start", "target"):
            raise ValueError("pose_type must be either 'start' or 'target'.")

        pose = ExercisePose.from_result(
            pose_name=pose_name,
            result=result,
            selected_landmarks=self.selected_landmarks,
            image=image,
        )
        if pose_type == "start":
            self.start_pose = pose
        else:
            self.target_pose = pose
        return pose

    def remove_start_pose(self) -> None:
        """Remove the optional start pose.

        Returns:
            None.

        """
        self.start_pose = None

    def update_settings(
        self,
        *,
        keystroke: str | None = None,
        update_keystroke: bool = False,
        tolerance_deg: float | None = None,
        min_match_ratio: float | None = None,
        hold_duration_seconds: float | None = None,
        enabled: bool | None = None,
    ) -> None:
        """Update matching settings without changing calibrated poses.

        Args:
            keystroke: Keystroke (str | None).
            update_keystroke: Update keystroke (bool).
            tolerance_deg: Tolerance deg (float | None).
            min_match_ratio: Min match ratio (float | None).
            hold_duration_seconds: Hold duration seconds (float | None).
            enabled: Desired enabled state (bool | None).

        Returns:
            None.

        """
        tolerance = (
            _as_float(tolerance_deg, "Exercise tolerance")
            if tolerance_deg is not None
            else None
        )
        ratio = (
            _as_float(min_match_ratio, "Minimum match ratio")
            if min_match_ratio is not None
            else None
        )
        hold_duration = (
            _as_float(hold_duration_seconds, "Hold duration")
            if hold_duration_seconds is not None
            else None
        )
        _validate_overrides(tolerance, ratio, hold_duration)
        if (
            update_keystroke
            and keystroke is not None
            and not isinstance(keystroke, str)
        ):
            raise ValueError("Exercise keystroke must be a string or null.")
        if enabled is not None and not isinstance(enabled, bool):
            raise ValueError("Exercise enabled state must be a boolean.")

        if tolerance is not None:
            self.tolerance_deg = tolerance
        if ratio is not None:
            self.min_match_ratio = ratio
        if hold_duration is not None:
            self.hold_duration_seconds = hold_duration
        if update_keystroke:
            self.keystroke = keystroke.strip() if keystroke else None
        if enabled is not None:
            self.enabled = enabled

    def set_selected_landmarks(
        self,
        selected_landmarks: Iterable[int | PoseLandmark] | None,
    ) -> None:
        """Set matching landmarks unless existing poses require recalibration.

        Args:
            selected_landmarks: Selected landmarks (Iterable[int | PoseLandmark] |
                                None).

        Returns:
            None.

        """
        normalised = _normalise_selected_landmarks(selected_landmarks)
        if (self.start_pose is not None or self.target_pose is not None) and (
            normalised != self.selected_landmarks
        ):
            raise ValueError(
                "Changing landmark selection requires recalibration. "
                "Please record the pose again."
            )
        self.selected_landmarks = normalised

    def to_dict(self) -> dict:
        """Validate and serialize this exercise and its poses.

        Returns:
            dict.

        """
        self.validate(require_target=True)

        return {
            "name": self.name,
            "keystroke": self.keystroke,
            "tolerance_deg": self.tolerance_deg,
            "min_match_ratio": self.min_match_ratio,
            "hold_duration_seconds": self.hold_duration_seconds,
            "enabled": self.enabled,
            "selected_landmarks": (
                list(self.selected_landmarks)
                if self.selected_landmarks is not None
                else None
            ),
            "start_pose": (
                self.start_pose.to_dict() if self.start_pose is not None else None
            ),
            "target_pose": self.target_pose.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Exercise":
        """Validate persisted settings and reconstructs an Exercise.

        Args:
            data: Validated or serialized input data (dict).

        Returns:
            Exercise.

        """
        raw_name = data["name"]
        if not isinstance(raw_name, str):
            raise ValueError("Saved exercise name must be a string.")
        name = raw_name.strip()

        if not name:
            raise ValueError("Saved exercise has an empty name.")

        tolerance_deg = _as_float(data["tolerance_deg"], "Exercise tolerance")
        min_match_ratio = _as_float(data["min_match_ratio"], "Minimum match ratio")
        # Older saved data may not include hold duration; default to instant.
        hold_duration_seconds = _as_float(
            data.get("hold_duration_seconds", 0.0), "Hold duration"
        )

        _validate_overrides(tolerance_deg, min_match_ratio, hold_duration_seconds)

        selected_data = data.get("selected_landmarks")
        selected_landmarks = (
            _normalise_selected_landmarks(selected_data)
            if selected_data is not None
            else None
        )

        target_data = data.get("target_pose")

        if target_data is None:
            raise ValueError(f"Exercise {name!r} has no target pose.")

        start_data = data.get("start_pose")
        enabled = data.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError(f"Exercise {name!r} enabled state must be a boolean.")
        keystroke = data.get("keystroke")
        if keystroke is not None and not isinstance(keystroke, str):
            raise ValueError(f"Exercise {name!r} keystroke must be a string or null.")

        return cls(
            name=name,
            keystroke=keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            hold_duration_seconds=hold_duration_seconds,
            enabled=enabled,
            selected_landmarks=selected_landmarks,
            start_pose=(
                ExercisePose.from_dict(start_data) if start_data is not None else None
            ),
            target_pose=ExercisePose.from_dict(target_data),
        )
