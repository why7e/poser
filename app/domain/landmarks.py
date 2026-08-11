"""Pose data model.

Coordinates are stored normalized to [0, 1] relative to the image so they are
resolution-independent
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum


class PoseLandmark(IntEnum):
    """The 33 body landmarks used by the MediaPipe Pose landmarker model.

    https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker#models
    """

    NOSE = 0
    LEFT_EYE_INNER = 1
    LEFT_EYE = 2
    LEFT_EYE_OUTER = 3
    RIGHT_EYE_INNER = 4
    RIGHT_EYE = 5
    RIGHT_EYE_OUTER = 6
    LEFT_EAR = 7
    RIGHT_EAR = 8
    MOUTH_LEFT = 9
    MOUTH_RIGHT = 10
    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12
    LEFT_ELBOW = 13
    RIGHT_ELBOW = 14
    LEFT_WRIST = 15
    RIGHT_WRIST = 16
    LEFT_PINKY = 17
    RIGHT_PINKY = 18
    LEFT_INDEX = 19
    RIGHT_INDEX = 20
    LEFT_THUMB = 21
    RIGHT_THUMB = 22
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_KNEE = 25
    RIGHT_KNEE = 26
    LEFT_ANKLE = 27
    RIGHT_ANKLE = 28
    LEFT_HEEL = 29
    RIGHT_HEEL = 30
    LEFT_FOOT_INDEX = 31
    RIGHT_FOOT_INDEX = 32


#: All connections/joints, taken from the diagram provided in documentation
POSE_CONNECTIONS: tuple[tuple[int, int], ...] = (
    # Face
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 7),
    (0, 4),
    (4, 5),
    (5, 6),
    (6, 8),
    (9, 10),
    # Shoulders / torso
    (11, 12),
    (11, 23),
    (12, 24),
    (23, 24),
    # Left arm
    (11, 13),
    (13, 15),
    (15, 17),
    (15, 19),
    (15, 21),
    (17, 19),
    # Right arm
    (12, 14),
    (14, 16),
    (16, 18),
    (16, 20),
    (16, 22),
    (18, 20),
    # Left leg
    (23, 25),
    (25, 27),
    (27, 29),
    (29, 31),
    (27, 31),
    # Right leg
    (24, 26),
    (26, 28),
    (28, 30),
    (30, 32),
    (28, 32),
)


@dataclass(frozen=True, slots=True)
class Landmark:
    """A single body keypoint.

    Attributes:
        x, y: Position normalized to [0, 1] relative to the image width/height.
        z: Depth relative to the hip midpoint, in roughly the same scale as x
            (smaller = closer to the camera). Normalized image-space depth.
        visibility: Likelihood [0, 1] the point is visible (not occluded).
        presence: Likelihood [0, 1] the point is present in the frame.

    """

    x: float
    y: float
    z: float
    visibility: float
    presence: float


@dataclass(frozen=True, slots=True)
class WorldLandmark:
    """A keypoint in real-world metric space (metres), origin at the hip centre.

    Independent of camera distance, but *not* of camera angle: the axes stay
    aligned to the camera, so turning on the spot rotates every coordinate.
    ``PoseMatcher`` cancels that heading itself before comparing bones.
    """

    x: float
    y: float
    z: float
    visibility: float
    presence: float


@dataclass(frozen=True, slots=True)
class PoseResult:
    """The outcome of running the landmark model on a single frame.

    Holds pose data of 1 individual identified in the frame. When
    no pose is found, ``detected`` is False and the landmark lists are empty.
    """

    timestamp_ms: int
    image_width: int
    image_height: int
    landmarks: tuple[Landmark, ...] = field(default_factory=tuple)
    world_landmarks: tuple[WorldLandmark, ...] = field(default_factory=tuple)

    @property
    def detected(self) -> bool:
        """Report whether this result contains any detected image-space landmarks.

        Returns:
            bool.

        """
        return bool(self.landmarks)

    def get(self, landmark: PoseLandmark) -> Landmark | None:
        """Return a landmark by its name, or None if no pose.

        Args:
            landmark: Landmark (PoseLandmark).

        Returns:
            Landmark | None.

        """
        if not self.landmarks:
            return None
        return self.landmarks[int(landmark)]

    def pixel(self, landmark: PoseLandmark) -> tuple[int, int] | None:
        """Return the (x, y) pixel coordinate of a landmark, or None.

        Args:
            landmark: Landmark (PoseLandmark).

        Returns:
            tuple[int, int] | None.

        """
        lm = self.get(landmark)
        if lm is None:
            return None
        return (round(lm.x * self.image_width), round(lm.y * self.image_height))
