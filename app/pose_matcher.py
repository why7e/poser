"""
Pose matching engine.

Decides whether a live ``PoseResult`` corresponds to any previously saved pose.
Intentionally translation and scale independent by comparing unit vectors of
each bone.

Poses outside of a given tolerance or match ratio are not considered a match,
and will never be returned.

Typical use::

    matcher = PoseMatcher(config.matcher)
    matcher.load()                       # restore the saved library, if any

    # capture whatever is currently on screen as a new target pose
    matcher.add_pose("t_pose", live_result)
    matcher.save()

    # later, per frame:
    hit = matcher.match(live_result)
    if hit:
        print("matched", hit.name, "score", hit.score)
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .config import MatcherConfig
from .landmarks import (
    POSE_CONNECTIONS,
    Landmark,
    PoseLandmark,
    PoseResult,
    WorldLandmark,
)

#: This is to be updated on all BREAKING CHANGES which affect the on-disk schema
LIBRARY_VERSION = 3

#: Older schema versions that we can still read.
SUPPORTED_LOAD_VERSIONS = frozenset({2, 3})

#: Smallest bone length (in landmark units) we trust to define a direction;
#: shorter than this and the unit vector is dominated by noise, so we skip it.
_MIN_BONE_LENGTH = 1e-6

#: Bones used for matching: the full skeleton minus the face.
DEFAULT_MATCH_CONNECTIONS: tuple[tuple[int, int], ...] = tuple(
    (a, b)
    for (a, b) in POSE_CONNECTIONS
    if min(a, b) >= int(PoseLandmark.LEFT_SHOULDER)
)


class IncompatibleLibraryError(ValueError):
    """
    Raised when a pose library file's schema version does not match the
    ``LIBRARY_VERSION`` this build understands.
    """

    def __init__(self, found: object, expected: int = LIBRARY_VERSION) -> None:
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


@dataclass(slots=True)
class SavedPose:
    """
    A target pose stored in the pose library.

    Stores the raw landmarks (both image- and world-space) so the pose can be
    re-rendered or re-matched in either space later.

    Attributes:
        name: Unique label for this pose within the library.
        keystroke: Key this pose triggers when matched, named the way pynput
            expects: a single character (e.g. "a", "1", " ") for normal keys, or
            a ``pynput.keyboard.Key`` member name (e.g. "space", "enter", "esc",
            "up", "left", "shift", "ctrl") for special keys. ``None`` leaves the
            pose unbound.
            For reference if confused: https://speedsheet.io/s/pynput#FvcD
            
        landmarks: Image-space keypoints.
        world_landmarks: Metric world-space keypoints.
        tolerance_deg: Angular tolerance for pose to be matched.
        min_match_ratio: Match ratio for pose to be matched.
        start_pose: Name of another saved pose that must be matched before
            this one can trigger its keystroke. When set, this pose becomes
            a sequence "target": its keystroke fires as a single tap once the
            start pose has been seen and this pose is then matched, instead
            of being held down for as long as this pose matches. ``None``
            (default) keeps the pose standalone with the original hold
            behavior. See ``PoseSequencer``.
    """

    name: str
    keystroke: str | None = None
    enabled: bool = True
    image: str | None = None      # Base64 image or image filename
    landmarks: tuple[Landmark, ...] = ()
    world_landmarks: tuple[WorldLandmark, ...] = ()
    tolerance_deg: float | None = None
    min_match_ratio: float | None = None
    start_pose: str | None = None

    @classmethod
    def from_result(
        cls,
        name: str,
        result: PoseResult,
        *,
        image: str | None = None,
        keystroke: str | None = None,
        tolerance_deg: float | None = None,
        min_match_ratio: float | None = None,
        start_pose: str | None = None,
    ) -> "SavedPose":
        return cls(
            name=name,
            image=image,
            keystroke=keystroke,
            landmarks=tuple(result.landmarks),
            world_landmarks=tuple(result.world_landmarks),
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            start_pose=start_pose,
        )

    def to_dict(self) -> dict:
        data: dict = {
            "name": self.name,
            "enabled": self.enabled,
            "landmarks": [_landmark_to_dict(lm) for lm in self.landmarks],
            "world_landmarks": [_landmark_to_dict(lm) for lm in self.world_landmarks],
        }
        # Only persist optional fields when set, keeping the JSON clean.
        if self.keystroke is not None:
            data["keystroke"] = self.keystroke
        if self.tolerance_deg is not None:
            data["tolerance_deg"] = self.tolerance_deg
        if self.min_match_ratio is not None:
            data["min_match_ratio"] = self.min_match_ratio
        if self.image is not None:
            data["image"] = self.image
        if self.start_pose is not None:
            data["start_pose"] = self.start_pose
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "SavedPose":
        return cls(
            name=data["name"],
            enabled=data.get("enabled", True),
            image=data.get("image"),
            keystroke=data.get("keystroke"),
            landmarks=tuple(Landmark(**d) for d in data.get("landmarks", ())),
            world_landmarks=tuple(
                WorldLandmark(**d) for d in data.get("world_landmarks", ())
            ),
            tolerance_deg=data.get("tolerance_deg"),
            min_match_ratio=data.get("min_match_ratio"),
            start_pose=data.get("start_pose"),
        )


@dataclass(frozen=True, slots=True)
class MatchResult:
    """
    Outcome of comparing a live pose against one saved pose.

    Attributes:
        name: Name of the saved pose this result is for.
        keystroke: Key bound to the saved pose, in pynput notation (see
            ``SavedPose``); ``None`` if the pose has no key bound.
        matched: Whether the pose is considered detected.
        score: Fraction [0, 1] of comparable bones that fell within tolerance.
        mean_error_deg: Mean angular error over comparable bones (lower = closer).
        max_error_deg: Worst single-bone angular error.
        compared: Number of bones that could be compared (visible in both).
        start_pose: Name of the pose that must be matched before this one can
            trigger its keystroke, echoed from ``SavedPose``; ``None`` if this
            pose is standalone. See ``PoseSequencer``.
    """

    name: str
    keystroke: str | None
    matched: bool
    score: float
    mean_error_deg: float
    max_error_deg: float
    compared: int
    start_pose: str | None = None


def _landmark_to_dict(lm: Landmark | WorldLandmark) -> dict:
    return {
        "x": lm.x,
        "y": lm.y,
        "z": lm.z,
        "visibility": lm.visibility,
        "presence": lm.presence,
    }


def _validate_overrides(
    tolerance_deg: float | None, min_match_ratio: float | None
) -> None:
    """
    Reject out-of-range matching overrides; ``None`` (use the default) is fine.

    ``tolerance_deg`` is an angle between unit bone vectors, so beyond 90 degrees
    a bone points further away than toward the target. ``min_match_ratio`` is a
    fraction of bones, so it lives in [0, 1].
    """
    if tolerance_deg is not None and not 0.0 <= tolerance_deg <= 90.0:
        raise ValueError(
            f"tolerance_deg must be between 0 and 90, got {tolerance_deg!r}."
        )
    if min_match_ratio is not None and not 0.0 <= min_match_ratio <= 1.0:
        raise ValueError(
            f"min_match_ratio must be between 0 and 1, got {min_match_ratio!r}."
        )


def _validate_start_pose(
    poses: dict[str, "SavedPose"], name: str, start_pose: str | None
) -> None:
    """
    Reject a start-pose link that would be self-referencing or dangling;
    ``None`` (no link, i.e. a standalone pose) is always fine.
    """
    if start_pose is None:
        return
    if start_pose == name:
        raise ValueError(f"A pose cannot use itself ({name!r}) as its start pose.")
    if start_pose not in poses:
        raise ValueError(f"Start pose {start_pose!r} does not exist.")


class PoseMatcher:
    """
    Holds a library of saved poses and matches live poses against them.

    The library lives in memory; there are functions for persistence (save/load)
    below.
    """

    def __init__(
        self,
        config: MatcherConfig | None = None,
        connections: Iterable[tuple[int, int]] | None = None,
    ) -> None:
        self._config = config or MatcherConfig()
        self._connections: tuple[tuple[int, int], ...] = (
            tuple(connections)
            if connections is not None
            else DEFAULT_MATCH_CONNECTIONS
        )
        self._poses: dict[str, SavedPose] = {}

    # ---- library management -------------------------------------------------

    @property
    def names(self) -> tuple[str, ...]:
        """
        Names of all saved poses, in the order that they were inserted.
        """
        return tuple(self._poses)

    def get(self, name: str) -> SavedPose | None:
        return self._poses.get(name)

    def __len__(self) -> int:
        return len(self._poses)

    def __contains__(self, name: object) -> bool:
        return name in self._poses

    def add_pose(
        self,
        name: str,
        result: PoseResult,
        *,
        image: str | None = None,
        keystroke: str | None = None,
        tolerance_deg: float | None = None,
        min_match_ratio: float | None = None,
        start_pose: str | None = None,
        overwrite: bool = False,
    ) -> SavedPose:
        """
        Capture the current pose from a live ``PoseResult`` and store it.

        `keystroke` is the key this pose triggers, named the way pynput expects
        (see ``SavedPose``); it is echoed back on every ``MatchResult``.
        `start_pose`, if given, must name another existing pose (see
        ``SavedPose.start_pose``); raises ``ValueError`` if it is missing or
        equal to `name`.
        `overwrite` allows for overwriting of an existing pose with the same name.
        """
        _validate_overrides(tolerance_deg, min_match_ratio)
        if not result.detected:
            raise ValueError("Cannot capture a pose: no body detected in the frame.")
        if name in self._poses and not overwrite:
            raise ValueError(
                f"A pose named {name!r} already exists; pass overwrite=True to replace it."
            )
        _validate_start_pose(self._poses, name, start_pose)
        pose = SavedPose.from_result(
            name,
            result,
            image=image,
            keystroke=keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            start_pose=start_pose,
        )
        self._poses[name] = pose
        return pose

    def get_pose(self, name:str) -> SavedPose:
        """
        Gets info on an existing pose, useful for the frontend to show what has
        currently been set
        """
        if name not in self._poses:
            raise ValueError(f"Pose with name {name!r} does not exist.")
        return self._poses[name]

    
    def edit_pose(
            self,
            name:str,
            tolerance_deg: float | None = None,
            min_match_ratio: float | None = None
        ) -> SavedPose:
        """
        Edit the details of an existing pose, using the unique name of the pose.
        This does not change the pose itself, but related parameters.

        Necessary under the design of add default pose -> edit
        """
        _validate_overrides(tolerance_deg, min_match_ratio)
        if name not in self._poses:
            raise ValueError(f"Pose with name {name!r} does not exist.")
        pose = self._poses[name]
        if tolerance_deg is not None:
            pose.tolerance_deg = tolerance_deg
        if min_match_ratio is not None:
            pose.min_match_ratio = min_match_ratio
        return pose

    def set_start_pose(self, name: str, start_pose: str | None) -> SavedPose:
        """
        Set or clear the pose that must be matched before `name` can trigger
        its keystroke (see ``SavedPose.start_pose``). Pass ``start_pose=None``
        to make the pose standalone again (hold-while-matched).

        Raises ``ValueError`` if `name` doesn't exist, or `start_pose` is
        self-referencing or doesn't exist.
        """
        if name not in self._poses:
            raise ValueError(f"Pose with name {name!r} does not exist.")
        _validate_start_pose(self._poses, name, start_pose)
        pose = self._poses[name]
        pose.start_pose = start_pose
        return pose

    def rename_pose(self, old_name: str, new_name: str) -> SavedPose:
        """Change a pose's name. Used by the settings page."""
        if old_name not in self._poses:
            raise ValueError(f"Pose with name {old_name!r} does not exist.")
        if new_name in self._poses and new_name != old_name:
            raise ValueError(f"A pose named {new_name!r} already exists.")
        pose = self._poses.pop(old_name)
        pose.name = new_name
        self._poses[new_name] = pose
        # Cascade: any pose that used the old name as its start pose now
        # points at the new one, so sequences survive a rename.
        for other in self._poses.values():
            if other.start_pose == old_name:
                other.start_pose = new_name
        return pose

    def remove_pose(self, name: str) -> bool:
        """
        Delete a saved pose. Returns True if it existed.

        Any pose that used it as a start pose reverts to standalone
        (hold-while-matched) behavior, since its sequence link is now dangling.
        """
        removed = self._poses.pop(name, None) is not None
        if removed:
            for other in self._poses.values():
                if other.start_pose == name:
                    other.start_pose = None
        return removed

    def set_tolerance(
        self,
        name: str,
        tolerance_deg: float | None = None,
        min_match_ratio: float | None = None,
    ) -> None:
        """
        Update a specified pose's overrides (``None`` reverts to the default).
        """
        pose = self._poses.get(name)
        if pose is None:
            raise KeyError(name)
        pose.tolerance_deg = tolerance_deg
        pose.min_match_ratio = min_match_ratio

    def clear(self) -> None:
        self._poses.clear()

    # ---- persistence --------------------------------------------------------

    def save(self, path: str | Path | None = None) -> Path:
        """
        Saves the current pose library as a JSON object. Uses the configured
        path if none given.
        """
        path = Path(path) if path is not None else self._config.library_path
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": LIBRARY_VERSION,
            "poses": [pose.to_dict() for pose in self._poses.values()],
        }
        with path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return path

    def load(
        self, path: str | Path | None = None, *, replace: bool = True
    ) -> tuple[str, ...]:
        """
        Load poses from JSON.

        With ``replace`` (default) the current library is discarded first; set it
        to False to merge the file's poses into the existing library. Returns the
        names that were loaded.

        Raises ``IncompatibleLibraryError`` if the file's schema version does not
        match ``LIBRARY_VERSION``, and stops loading.
        """
        path = Path(path) if path is not None else self._config.library_path
        with path.open(encoding="utf-8") as f:
            payload = json.load(f)

        version = payload.get("version")
        if version not in SUPPORTED_LOAD_VERSIONS:
            raise IncompatibleLibraryError(version)

        loaded = {
            data["name"]: SavedPose.from_dict(data)
            for data in payload.get("poses", ())
        }
        for pose in loaded.values():
            if pose.start_pose is not None and pose.start_pose not in loaded:
                pose.start_pose = None
        if replace:
            self._poses = loaded
        else:
            self._poses.update(loaded)
        return tuple(loaded)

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
        # TODO: Consider making an enabled poses filter so disabled poses don't even get evaluated
        results = [
            self._evaluate(pose, result)
            for pose in self._poses.values()
            if pose.enabled
        ]
        results.sort(key=lambda r: (-r.score, r.mean_error_deg))
        return results

    def _evaluate(self, saved: SavedPose, result: PoseResult) -> MatchResult:
        cfg = self._config
        tolerance = saved.tolerance_deg if saved.tolerance_deg is not None else cfg.tolerance_deg
        ratio = (
            saved.min_match_ratio
            if saved.min_match_ratio is not None
            else cfg.min_match_ratio
        )

        saved_pts, live_pts = self._resolve_space(saved, result)
        saved_dirs = self._bone_directions(saved_pts)
        live_dirs = self._bone_directions(live_pts)

        shared = saved_dirs.keys() & live_dirs.keys()
        if not shared:
            return MatchResult(
                saved.name,
                saved.keystroke,
                False,
                0.0,
                180.0,
                180.0,
                0,
                start_pose=saved.start_pose,
            )

        errors = [
            _angle_between(saved_dirs[bone], live_dirs[bone]) for bone in shared
        ]
        compared = len(errors)
        within = sum(1 for e in errors if e <= tolerance)
        score = within / compared
        matched = compared >= cfg.min_connections and score >= ratio

        return MatchResult(
            name=saved.name,
            keystroke=saved.keystroke,
            matched=matched,
            score=score,
            mean_error_deg=sum(errors) / compared,
            max_error_deg=max(errors),
            compared=compared,
            start_pose=saved.start_pose,
        )

    def _resolve_space(
        self, saved: SavedPose, result: PoseResult
    ) -> tuple[
        tuple[Landmark | WorldLandmark, ...],
        tuple[Landmark | WorldLandmark, ...],
    ]:
        """
        Return coordinate space that both saved and live poses are defined in,
        prioritising world landmarks.
        """
        if (
            self._config.use_world_landmarks
            and saved.world_landmarks
            and result.world_landmarks
        ):
            return saved.world_landmarks, result.world_landmarks
        return saved.landmarks, result.landmarks

    def _bone_directions(
        self, points: tuple[Landmark | WorldLandmark, ...]
    ) -> dict[tuple[int, int], tuple[float, float, float]]:
        """
        Unit direction vector of each usable bone, keyed by its connection.

        Each bone connection (a, b) is defined in POSE_CONNECTIONS from landmarks.py
        """
        cfg = self._config
        directions: dict[tuple[int, int], tuple[float, float, float]] = {}
        if not points:
            return directions

        for a, b in self._connections:
            start, end = points[a], points[b]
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
            directions[(a, b)] = (dx / length, dy / length, dz / length)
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
