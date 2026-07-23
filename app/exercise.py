from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Literal

from .landmarks import (
    POSE_CONNECTIONS,
    Landmark,
    PoseLandmark,
    PoseResult,
    WorldLandmark,
)

#: This is to be updated on all BREAKING CHANGES which affect the on-disk schema
EXERCISE_LIBRARY_VERSION = 4

PoseType = Literal["start", "target"]

#: Bones used for matching: the full skeleton minus the face.
DEFAULT_MATCH_CONNECTIONS: tuple[tuple[int, int], ...] = tuple(
    (start, end)
    for start, end in POSE_CONNECTIONS
    if min(start, end) >= int(PoseLandmark.LEFT_SHOULDER)
)


class IncompatibleLibraryError(ValueError):
    """
    Raised when a pose library file's schema version does not match the
    ``LIBRARY_VERSION`` this build understands.
    """

    def __init__(self, found: object, expected: int = EXERCISE_LIBRARY_VERSION) -> None:
        self.found = found
        self.expected = expected
        if isinstance(found, int) and found > expected:
            self.hint = "the file was written by a newer build; please update the app"
        else:
            self.hint = (
                "this pose library was saved using an older application build, "
                "please try again using the matching version."
            )
        super().__init__(
            f"Unsupported pose library schema version {found!r} "
            f"(expected {expected}): {self.hint}."
        )


def _normalise_selected_landmarks(
    selected_landmarks: Iterable[int | PoseLandmark] | None,
) -> tuple[int, ...] | None:
    """
    Validate and normalise selected landmark indexes.
    None means that all available body landmarks should be used.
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
    tolerance_deg: float | None, min_match_ratio: float | None
) -> None:
    """
    Reject out-of-range matching overrides; ``None`` (use the default) is fine.

    ``tolerance_deg`` is an angle between unit bone vectors, so beyond 90 degrees
    a bone points further away than toward the target. ``min_match_ratio`` is a
    fraction of bones, so it lives in [0, 1].
    """
    # Persisted JSON may be edited manually, so reject non-finite numbers too.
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


def _as_float(value: object, field_name: str) -> float:
    """Convert a numeric setting to float with a domain-friendly error."""
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a number.")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a number.") from exc


def _landmark_to_dict(landmark: Landmark | WorldLandmark) -> dict:
    return {
        "x": landmark.x,
        "y": landmark.y,
        "z": landmark.z,
        "visibility": landmark.visibility,
        "presence": landmark.presence,
    }


@dataclass(slots=True)
class ExercisePose:
    """
    A pose belonging to an exercise.

    Pose-specific data only belongs here. Matching settings belong to the
    parent Exercise.
    """

    pose_name: str
    landmarks: dict[int, Landmark] = field(default_factory=dict)
    world_landmarks: dict[int, WorldLandmark] = field(default_factory=dict)
    image: str | None = None

    def __post_init__(self) -> None:
        self.validate()

    def validate(self, *, require_landmarks: bool = False) -> None:
        """Normalise pose metadata and optionally require captured landmarks."""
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
        """
        Capture the current pose from a live ``PoseResult`` and store it.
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
    """
    A complete user-facing exercise.

    The start pose is optional. The target pose is required before saving.
    """

    name: str
    keystroke: str | None = None
    tolerance_deg: float = 20.0
    min_match_ratio: float = 0.8
    enabled: bool = True

    selected_landmarks: tuple[int, ...] | None = None

    start_pose: ExercisePose | None = None
    target_pose: ExercisePose | None = None

    def __post_init__(self) -> None:
        self.validate()

    def validate(self, *, require_target: bool = False) -> None:
        """Validate the exercise before it is attached or persisted."""
        if not isinstance(self.name, str):
            raise ValueError("Exercise name must be a string.")
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Exercise name is required.")
        self.tolerance_deg = _as_float(self.tolerance_deg, "Exercise tolerance")
        self.min_match_ratio = _as_float(
            self.min_match_ratio, "Minimum match ratio"
        )
        _validate_overrides(self.tolerance_deg, self.min_match_ratio)
        self.selected_landmarks = _normalise_selected_landmarks(
            self.selected_landmarks
        )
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
        """Capture and assign this exercise's start or target pose."""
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
        """Remove the optional start pose."""
        self.start_pose = None

    def update_settings(
        self,
        *,
        keystroke: str | None = None,
        update_keystroke: bool = False,
        tolerance_deg: float | None = None,
        min_match_ratio: float | None = None,
        enabled: bool | None = None,
    ) -> None:
        """Update matching settings without changing calibrated poses."""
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
        _validate_overrides(tolerance, ratio)
        if update_keystroke and keystroke is not None and not isinstance(
            keystroke, str
        ):
            raise ValueError("Exercise keystroke must be a string or null.")
        if enabled is not None and not isinstance(enabled, bool):
            raise ValueError("Exercise enabled state must be a boolean.")

        if tolerance is not None:
            self.tolerance_deg = tolerance
        if ratio is not None:
            self.min_match_ratio = ratio
        if update_keystroke:
            self.keystroke = keystroke.strip() if keystroke else None
        if enabled is not None:
            self.enabled = enabled

    def set_selected_landmarks(
        self,
        selected_landmarks: Iterable[int | PoseLandmark] | None,
    ) -> None:
        """Set matching landmarks unless existing poses require recalibration."""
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
        self.validate(require_target=True)

        return {
            "name": self.name,
            "keystroke": self.keystroke,
            "tolerance_deg": self.tolerance_deg,
            "min_match_ratio": self.min_match_ratio,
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
        raw_name = data["name"]
        if not isinstance(raw_name, str):
            raise ValueError("Saved exercise name must be a string.")
        name = raw_name.strip()

        if not name:
            raise ValueError("Saved exercise has an empty name.")

        tolerance_deg = _as_float(data["tolerance_deg"], "Exercise tolerance")
        min_match_ratio = _as_float(
            data["min_match_ratio"], "Minimum match ratio"
        )

        _validate_overrides(tolerance_deg, min_match_ratio)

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
            enabled=enabled,
            selected_landmarks=selected_landmarks,
            start_pose=(
                ExercisePose.from_dict(start_data) if start_data is not None else None
            ),
            target_pose=ExercisePose.from_dict(target_data),
        )


class ExerciseLibrary:
    """
    Holds a library of exercises- editing and persistence.

    PoseMatcher receives this library but does not modify or save it.
    """

    def __init__(
        self,
        path: str | Path = "data/exercises.json",
    ) -> None:
        self._path = Path(path)
        self._exercises: dict[str, Exercise] = {}

    # ---- library management -------------------------------------------------
    @property
    def names(self) -> tuple[str, ...]:
        """
        Names of all saved exercises, in the order that they were inserted.
        """
        return tuple(self._exercises)

    @property
    def exercises(self) -> tuple[Exercise, ...]:
        return tuple(self._exercises.values())

    def __len__(self) -> int:
        return len(self._exercises)

    def __contains__(self, name: object) -> bool:
        return name in self._exercises

    def get_exercise(self, name: str) -> Exercise:
        """
        Gets info on an existing exercise, useful for the frontend to show what has
        currently been set
        """
        exercise = self._exercises.get(name)

        if exercise is None:
            raise ValueError(f"Exercise {name!r} does not exist.")

        return exercise

    @staticmethod
    def _validate_unique_pose_names(
        exercises: Iterable[Exercise],
    ) -> None:
        pose_names: set[str] = set()

        for exercise in exercises:
            for pose in (
                exercise.start_pose,
                exercise.target_pose,
            ):
                if pose is None:
                    continue

                if pose.pose_name in pose_names:
                    raise ValueError(f"Duplicate pose ID " f"{pose.pose_name!r}.")

                pose_names.add(pose.pose_name)

    def clear(self) -> None:
        self._exercises.clear()

    def create_exercise(
        self,
        name: str,
        *,
        keystroke: str | None = None,
        tolerance_deg: float = 20.0,
        min_match_ratio: float = 0.8,
        selected_landmarks: Iterable[int | PoseLandmark] | None = None,
        enabled: bool = True,
        overwrite: bool = False,
    ) -> Exercise:
        """
        `keystroke` is the key this exercise triggers, named the way pynput expects
        `overwrite` allows for overwriting of an existing pose with the same name.
        """

        name = name.strip()
        if not name:
            raise ValueError("Exercise name is required.")

        if name in self._exercises and not overwrite:
            raise ValueError(
                f"An exercise named {name!r} already exists; pass overwrite=True to replace it."
            )

        _validate_overrides(tolerance_deg, min_match_ratio)
        selected = _normalise_selected_landmarks(selected_landmarks)

        exercise = Exercise(
            name=name,
            keystroke=keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            enabled=enabled,
            selected_landmarks=selected,
        )

        self._exercises[name] = exercise
        return exercise

    def add_exercise(
        self,
        exercise: Exercise,
        *,
        overwrite: bool = False,
    ) -> Exercise:
        exercise.validate()
        name = exercise.name

        if name in self._exercises and not overwrite:
            raise ValueError(f"An exercise named {name!r} already exists.")

        self._exercises[name] = exercise

        return exercise

    def record_pose(
        self,
        exercise_name: str,
        pose_type: PoseType,
        result: PoseResult,
        *,
        pose_name: str | None = None,
        image: str | None = None,
    ) -> ExercisePose:
        """
        Record either the start or target pose for an exercise.
        """
        exercise = self.get_exercise(exercise_name)

        if pose_name is None:
            suffix = "startPose" if pose_type == "start" else "targetPose"

            resolved_pose_name = f"{exercise.name}_{suffix}"
        else:
            resolved_pose_name = pose_name.strip()

        return exercise.record_pose(
            pose_type,
            result,
            pose_name=resolved_pose_name,
            image=image,
        )

    def remove_start_pose(
        self,
        exercise_name: str,
    ) -> Exercise:
        exercise = self.get_exercise(exercise_name)

        exercise.remove_start_pose()
        return exercise

    def edit_exercise(
        self,
        name: str,
        *,
        keystroke: str | None = None,
        update_keystroke: bool = False,
        tolerance_deg: float | None = None,
        min_match_ratio: float | None = None,
        enabled: bool | None = None,
    ) -> Exercise:
        """
        Edit the details of an existing exercise, using the unique name of the exercise.
        This does not change the poses themselves, but related parameters.
        """
        exercise = self.get_exercise(name)

        exercise.update_settings(
            keystroke=keystroke,
            update_keystroke=update_keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            enabled=enabled,
        )

        return exercise

    def set_selected_landmarks(
        self,
        exercise_name: str,
        selected_landmarks: Iterable[int | PoseLandmark] | None,
    ) -> Exercise:
        exercise = self.get_exercise(exercise_name)
        exercise.set_selected_landmarks(selected_landmarks)

        return exercise

    def rename_exercise(self, old_name: str, new_name: str) -> Exercise:
        """Change a exercise's name. Used by the settings page."""
        new_name = new_name.strip()
        if not new_name:
            raise ValueError("Exercise name is required.")
        if old_name not in self._exercises:
            raise ValueError(f"Exercise {old_name!r} does not exist.")
        if new_name in self._exercises and new_name != old_name:
            raise ValueError(f"An exercise named {new_name!r} already exists.")

        if new_name == old_name:
            return self._exercises[old_name]

        exercise = self._exercises.pop(old_name)

        exercise.name = new_name
        self._exercises[new_name] = exercise

        return exercise

    def remove_exercise(self, name: str) -> bool:
        """
        Delete a saved exercise. Returns True if it existed.
        """
        return self._exercises.pop(name, None) is not None

    # ---- Persistence --------------------------------------------------------

    def save(self, path: str | Path | None = None) -> Path:
        """
        Saves the current exercise library as a JSON object. Uses the configured
        path if none given.
        """

        # Each exercise must have a target pose
        incomplete = [
            exercise.name
            for exercise in self._exercises.values()
            if exercise.target_pose is None
        ]

        if incomplete:
            names = ", ".join(repr(name) for name in incomplete)
            raise ValueError("Cannot save exercises without target poses: " f"{names}.")

        # Each pose ID must be unique
        self._validate_unique_pose_names(self._exercises.values())

        path = Path(path) if path is not None else self._path
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": EXERCISE_LIBRARY_VERSION,
            "exercises": [exercise.to_dict() for exercise in self._exercises.values()],
        }
        with path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2)

        return path

    def load(
        self, path: str | Path | None = None, *, replace: bool = True
    ) -> tuple[str, ...]:
        """
        Load exercises from JSON.

        With ``replace`` (default) the current library is discarded first; set it
        to False to merge the file's exercises into the existing library. Returns the
        names that were loaded.

        Raises ``IncompatibleLibraryError`` if the file's schema version does not
        match ``LIBRARY_VERSION``, and stops loading.
        """
        path = Path(path) if path is not None else self._path
        with path.open(encoding="utf-8") as f:
            payload = json.load(f)

        version = payload.get("version")

        if version != EXERCISE_LIBRARY_VERSION:
            raise IncompatibleLibraryError(version)

        loaded: dict[str, Exercise] = {}

        for exercise_data in payload.get(
            "exercises",
            (),
        ):
            exercise = Exercise.from_dict(exercise_data)
            if exercise.name in loaded:
                raise ValueError(f"Duplicate exercise name " f"{exercise.name!r}.")

            loaded[exercise.name] = exercise

        self._validate_unique_pose_names(loaded.values())

        if replace:
            self._exercises = loaded
        else:
            duplicates = set(self._exercises).intersection(loaded)
            if duplicates:
                duplicate = next(iter(duplicates))
                raise ValueError(f"Exercise {duplicate!r} already exists.")
            combined = {**self._exercises, **loaded}

            self._validate_unique_pose_names(combined.values())
            self._exercises = combined

        return tuple(loaded)
