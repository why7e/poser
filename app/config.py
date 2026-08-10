"""Configuration objects for the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from .paths import APP_NAME, resource_dir, user_data_path

#: Read-only assets bundled with the app (the pose model lives here).
MODELS_DIR = resource_dir() / "models"
#: Patient library (SQLite): writable, per-user location when frozen.
PATIENT_LIBRARY_PATH = user_data_path() / "data" / "patients.db"


class ModelVariant(str, Enum):
    """Speed/accuracy trade-off of the pose model. lite is best for 30fps CPU."""

    LITE = "lite"
    FULL = "full"
    HEAVY = "heavy"


@dataclass(slots=True)
class CameraConfig:
    index: int = 0  # webcam device index
    width: int = 1280
    height: int = 720
    fps: int = 30


@dataclass(slots=True)
class ModelConfig:
    variant: ModelVariant = ModelVariant.FULL
    #: Where the .task file lives; resolved from variant if left as None.
    model_path: Path | None = None
    min_pose_detection_confidence: float = 0.5
    min_pose_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5

    def resolve_path(self) -> Path:
        """Resolve path.

        Returns:
            Path.

        """
        if self.model_path is not None:
            return self.model_path
        return MODELS_DIR / f"pose_landmarker_{self.variant.value}.task"


@dataclass(slots=True)
class RenderConfig:
    #: Hide landmarks whose visibility is below this before drawing.
    visibility_threshold: float = 0.5
    point_radius: int = 4
    line_thickness: int = 2
    point_color: tuple[int, int, int] = (255, 0, 0)  # BGR
    connection_color: tuple[int, int, int] = (255, 255, 255)
    show_fps: bool = True
    show_status: bool = True
    show_pose_name: bool = True


@dataclass(slots=True)
class MatcherConfig:
    """Default settings for the pose matching engine (see PoseMatcher).

    For a match, the unit vector of the live bone (line between two landmarks)
    must match within some tolerance the unit vector of a saved bone.
    """

    # Max angular difference (degrees) between the live and saved bone
    tolerance_deg: float = 25.0
    # Fraction of the exercise's bones that must be within tolerance to declare
    # a match (1.0 = every bone must align). Bones that cannot be compared,
    # because either end is occluded, count against this fraction.
    min_match_ratio: float = 0.8
    # Ignore a bone if either of its endpoints has visibility below this.
    # (This is a confidence level returned by the model)
    min_visibility: float = 0.5
    # Require at least this many comparable bones before declaring a match,
    # so a pose seen from behind / mostly occluded never matches by accident.
    min_connections: int = 3
    # Match in metric 3D world space (camera-independent) when available,
    # falling back to normalized image space otherwise.
    use_world_landmarks: bool = True
    # Once a pose is matched its tolerance widens by this factor until it stops
    # matching, so a bone sitting on the threshold cannot flicker the match.
    release_factor: float = 1.3
    # Remove body yaw before comparing bones, so the patient does not have to
    # stand on the same heading they calibrated on. World space only.
    normalise_yaw: bool = True


@dataclass(slots=True)
class InputConfig:
    """Settings for keystroke simulation (see InputController)."""

    # Minimum seconds between successive key presses. A new press requested
    # sooner than this after the previous one is deferred until the window
    # has elapsed, so pose flicker can't hammer the key.
    debounce_seconds: float = 0.5


@dataclass(slots=True)
class SequencerConfig:
    """Settings for start-pose -> target-pose sequences (see PoseSequencer)."""

    # Seconds an armed sequence stays armed after its start pose was last
    # matched; None = never expires. Each target's hold_duration_seconds is
    # added on top so time to reach the pose and time to hold it both fit.
    arm_timeout_seconds: float | None = 10.0


@dataclass(slots=True)
class AppConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    render: RenderConfig = field(default_factory=RenderConfig)
    matcher: MatcherConfig = field(default_factory=MatcherConfig)
    input: InputConfig = field(default_factory=InputConfig)
    sequencer: SequencerConfig = field(default_factory=SequencerConfig)
    #: Flip the frame horizontally so the preview behaves like a mirror.
    mirror: bool = True
    window_name: str = APP_NAME
