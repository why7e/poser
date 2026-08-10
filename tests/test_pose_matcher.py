import math

import pytest

from app.config import MatcherConfig
from app.domain.exercise import DEFAULT_MATCH_CONNECTIONS, Exercise, ExercisePose
from app.domain.landmarks import Landmark, PoseLandmark, PoseResult, WorldLandmark
from app.pose.pose_matcher import (
    PoseMatcher,
    _angle_between,
    _torso_scale,
    _yaw_aligned,
    _MIN_BONE_LENGTH,
)

LEFT_SHOULDER = int(PoseLandmark.LEFT_SHOULDER)
LEFT_ELBOW = int(PoseLandmark.LEFT_ELBOW)
LEFT_WRIST = int(PoseLandmark.LEFT_WRIST)
LEFT_HIP = int(PoseLandmark.LEFT_HIP)
RIGHT_HIP = int(PoseLandmark.RIGHT_HIP)


class _FakeLibrary:
    """Minimal stand-in for an ExerciseSource (anything with `.exercises`)."""

    def __init__(self, exercises=()):
        self._exercises = list(exercises)

    @property
    def exercises(self):
        return self._exercises


# HELPER: a positionally-indexed tuple of live landmarks, indices 0..len(coords)-1
def _live(coords, cls=Landmark):
    return tuple(cls(x, y, z, 1.0, 1.0) for x, y, z in coords)


# HELPER: a positional WorldLandmark tuple long enough to hold the given
# indices; everything else is an invisible dummy at the origin. Needed
# because PoseResult stores landmarks positionally, so real landmark ids
# like the hips (23/24) require padding out to that length.
def _world_tuple(overrides):
    length = max(overrides) + 1
    points = [WorldLandmark(0.0, 0.0, 0.0, 0.0, 0.0) for _ in range(length)]
    for index, (x, y, z) in overrides.items():
        points[index] = WorldLandmark(x, y, z, 1.0, 1.0)
    return tuple(points)


# HELPER: an ExercisePose built from an explicit {index: (x, y, z)} mapping
def _pose(name, points, world_points=None, image=None):
    landmarks = {i: Landmark(x, y, z, 1.0, 1.0) for i, (x, y, z) in points.items()}
    world_landmarks = (
        {i: WorldLandmark(x, y, z, 1.0, 1.0) for i, (x, y, z) in world_points.items()}
        if world_points
        else {}
    )
    return ExercisePose(pose_name=name, landmarks=landmarks, world_landmarks=world_landmarks, image=image)


# HELPER: an Exercise with a target pose (and optional start pose) built from
# explicit {index: (x, y, z)} mappings, so bones can reference arbitrary
# landmark indices rather than always starting at 0.
def _exercise(
    name="armUp",
    *,
    target_points=None,
    start_points=None,
    keystroke=None,
    tolerance_deg=25.0,
    min_match_ratio=0.8,
    hold_duration_seconds=0.0,
    enabled=True,
):
    if target_points is None:
        target_points = {0: (0.0, 0.0, 0.0), 1: (1.0, 0.0, 0.0)}
    exercise = Exercise(
        name=name,
        keystroke=keystroke,
        tolerance_deg=tolerance_deg,
        min_match_ratio=min_match_ratio,
        hold_duration_seconds=hold_duration_seconds,
        enabled=enabled,
    )
    exercise.target_pose = _pose(f"{name}_targetPose", target_points)
    if start_points is not None:
        exercise.start_pose = _pose(f"{name}_startPose", start_points)
    return exercise


# HELPER: unit direction (x, y, z) of a bone rotated theta degrees from the x-axis
def _rotated(theta_deg):
    theta = math.radians(theta_deg)
    return (math.cos(theta), math.sin(theta), 0.0)


# region module-level geometry helper tests

# check perpendicular, parallel, anti-parallel and a known 45 degree case
def test_angle_between_known_cases():
    assert _angle_between((0, 1, 0), (1, 0, 0)) == 90.0
    assert _angle_between((1, 0, 0), (1, 0, 0)) == 0.0
    assert _angle_between((1, 0, 0), (-1, 0, 0)) == 180.0
    assert round(_angle_between((1, 0, 0), (0.7071, 0.7071, 0)), 2) == 45.0


# check that torso scale is the hip-to-shoulder midpoint distance when both are present
def test_torso_scale_returns_hip_to_shoulder_distance():
    points = {
        LEFT_HIP: Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        RIGHT_HIP: Landmark(1.0, 0.0, 0.0, 1.0, 1.0),
        LEFT_SHOULDER: Landmark(0.0, 1.0, 0.0, 1.0, 1.0),
        int(PoseLandmark.RIGHT_SHOULDER): Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
    }
    assert _torso_scale(points) == 1.0


# check torso scale is 0.0 when the hips are missing
def test_torso_scale_zero_when_hips_missing():
    points = {
        LEFT_SHOULDER: Landmark(0.0, 1.0, 0.0, 1.0, 1.0),
        int(PoseLandmark.RIGHT_SHOULDER): Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
    }
    assert _torso_scale(points) == 0.0


# check torso scale is 0.0 when the shoulders are missing
def test_torso_scale_zero_when_shoulders_missing():
    points = {
        LEFT_HIP: Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        RIGHT_HIP: Landmark(1.0, 0.0, 0.0, 1.0, 1.0),
    }
    assert _torso_scale(points) == 0.0


# check that yaw alignment is a no-op when the hips already square up to the camera
def test_yaw_aligned_no_op_when_already_square():
    points = {
        LEFT_HIP: Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        RIGHT_HIP: Landmark(1.0, 0.0, 0.0, 1.0, 1.0),
        99: Landmark(2.0, 0.0, 3.0, 1.0, 1.0),
    }
    aligned = _yaw_aligned(points)
    assert aligned[99].x == pytest.approx(2.0)
    assert aligned[99].z == pytest.approx(3.0)


# check that yaw alignment rotates the hip line, and every other point with it, onto the x-axis
def test_yaw_aligned_rotates_points_by_hip_heading():
    points = {
        LEFT_HIP: Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        RIGHT_HIP: Landmark(0.0, 0.0, 1.0, 1.0, 1.0),  # hips lie along z
        99: Landmark(1.0, 0.0, 0.0, 1.0, 1.0),
    }
    aligned = _yaw_aligned(points)

    right_hip = aligned[RIGHT_HIP]
    assert right_hip.x == pytest.approx(1.0)
    assert right_hip.z == pytest.approx(0.0)

    other = aligned[99]
    assert other.x == pytest.approx(0.0)
    assert other.z == pytest.approx(-1.0)


# check that yaw alignment returns None when a hip landmark is missing
def test_yaw_aligned_returns_none_when_hip_missing():
    points = {LEFT_HIP: Landmark(0.0, 0.0, 0.0, 1.0, 1.0)}
    assert _yaw_aligned(points) is None


# check that yaw alignment returns None when the hips are too close together to measure a heading
def test_yaw_aligned_returns_none_when_hip_separation_too_small():
    points = {
        LEFT_HIP: Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        RIGHT_HIP: Landmark(0.01, 0.0, 0.01, 1.0, 1.0),
    }
    assert _yaw_aligned(points) is None

# endregion


# region PoseMatcher construction tests

# check that omitting connections defaults to DEFAULT_MATCH_CONNECTIONS
def test_matcher_uses_default_connections_when_not_provided():
    matcher = PoseMatcher(_FakeLibrary())
    assert matcher._connections == DEFAULT_MATCH_CONNECTIONS


# check that omitting config defaults to a plain MatcherConfig
def test_matcher_uses_default_config_when_not_provided():
    matcher = PoseMatcher(_FakeLibrary())
    assert matcher._config.tolerance_deg == MatcherConfig().tolerance_deg


# check that custom connections are stored as a tuple
def test_matcher_stores_custom_connections_as_tuple():
    matcher = PoseMatcher(_FakeLibrary(), connections=[(1, 2), (3, 4)])
    assert matcher._connections == ((1, 2), (3, 4))

# endregion


# region PoseMatcher._bone_directions tests

# check correct unit vector along a single axis
def test_bone_directions_unit_vector_single_axis():
    matcher = PoseMatcher(_FakeLibrary())
    points = (Landmark(0.0, 0.0, 0.0, 1.0, 1.0), Landmark(1.0, 0.0, 0.0, 1.0, 1.0))
    directions = matcher._bone_directions(points, [(0, 1)])
    assert directions[(0, 1)] == (1.0, 0.0, 0.0)


# check that a diagonal bone normalises correctly
def test_bone_directions_normalises_diagonal():
    matcher = PoseMatcher(_FakeLibrary())
    points = (Landmark(0.0, 0.0, 0.0, 1.0, 1.0), Landmark(1.0, 1.0, 0.0, 1.0, 1.0))
    x, y, z = matcher._bone_directions(points, [(0, 1)])[(0, 1)]
    assert round(x, 4) == 0.7071
    assert round(y, 4) == 0.7071
    assert z == 0.0


# check that a bone is skipped when either endpoint is below the visibility threshold
def test_bone_directions_skips_bone_with_low_visibility_endpoint():
    matcher = PoseMatcher(_FakeLibrary())
    below = MatcherConfig().min_visibility / 2
    points = (Landmark(0.0, 0.0, 0.0, 1.0, 1.0), Landmark(1.0, 1.0, 0.0, below, 1.0))
    assert (0, 1) not in matcher._bone_directions(points, [(0, 1)])


# check that a bone shorter than the absolute floor is skipped when torso scale can't be measured
def test_bone_directions_skips_bone_shorter_than_absolute_floor():
    matcher = PoseMatcher(_FakeLibrary())
    tiny = _MIN_BONE_LENGTH / 2
    points = (Landmark(0.0, 0.0, 0.0, 1.0, 1.0), Landmark(tiny, tiny, 0.0, 1.0, 1.0))
    assert (0, 1) not in matcher._bone_directions(points, [(0, 1)])


# check that the noise floor scales to torso size once hips and shoulders are measurable
def test_bone_directions_scales_noise_floor_to_torso_when_measurable():
    matcher = PoseMatcher(_FakeLibrary())
    points = {
        LEFT_HIP: Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        RIGHT_HIP: Landmark(1.0, 0.0, 0.0, 1.0, 1.0),
        LEFT_SHOULDER: Landmark(0.0, 1.0, 0.0, 1.0, 1.0),
        int(PoseLandmark.RIGHT_SHOULDER): Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
        # torso scale is 1.0, so the noise floor is 0.08; a 0.05-long bone is
        # dropped even though it's well above the absolute _MIN_BONE_LENGTH
        0: Landmark(2.0, 2.0, 0.0, 1.0, 1.0),
        1: Landmark(2.05, 2.0, 0.0, 1.0, 1.0),
    }
    assert (0, 1) not in matcher._bone_directions(points, [(0, 1)])


# check that an empty point set returns an empty dict
def test_bone_directions_empty_when_no_points():
    matcher = PoseMatcher(_FakeLibrary())
    assert matcher._bone_directions((), [(0, 1)]) == {}


# check that a connection is skipped when one endpoint doesn't exist at all
def test_bone_directions_skips_connection_with_missing_endpoint():
    matcher = PoseMatcher(_FakeLibrary())
    points = (Landmark(0.0, 0.0, 0.0, 1.0, 1.0),)  # index 1 doesn't exist
    assert (0, 1) not in matcher._bone_directions(points, [(0, 1)])

# endregion


# region PoseMatcher._connections_for_exercise tests

# check that connections fall back to the pose's own captured landmarks when no selection is set
def test_connections_for_exercise_falls_back_to_pose_landmarks_when_unselected():
    matcher = PoseMatcher(_FakeLibrary())  # default connections = DEFAULT_MATCH_CONNECTIONS
    exercise = Exercise(name="armUp")  # selected_landmarks defaults to None
    pose = ExercisePose(
        pose_name="p",
        landmarks={LEFT_SHOULDER: Landmark(0, 0, 0, 1, 1), LEFT_ELBOW: Landmark(1, 0, 0, 1, 1)},
    )
    assert matcher._connections_for_exercise(exercise, pose) == ((LEFT_SHOULDER, LEFT_ELBOW),)


# check that an explicit selection wins over the pose's own captured landmarks
def test_connections_for_exercise_uses_explicit_selection_over_pose_landmarks():
    matcher = PoseMatcher(_FakeLibrary())
    exercise = Exercise(name="armUp", selected_landmarks=(LEFT_SHOULDER, LEFT_ELBOW, LEFT_WRIST))
    # the saved pose only captured two of the three selected landmarks —
    # selection should still win and pull in the elbow-wrist bone too
    pose = ExercisePose(
        pose_name="p",
        landmarks={LEFT_SHOULDER: Landmark(0, 0, 0, 1, 1), LEFT_ELBOW: Landmark(1, 0, 0, 1, 1)},
    )
    connections = matcher._connections_for_exercise(exercise, pose)
    assert set(connections) == {(LEFT_SHOULDER, LEFT_ELBOW), (LEFT_ELBOW, LEFT_WRIST)}


# check that a pose with only one landmark yields no usable bones
def test_connections_for_exercise_returns_empty_when_pose_has_no_usable_bones():
    matcher = PoseMatcher(_FakeLibrary())
    exercise = Exercise(name="armUp")
    pose = ExercisePose(pose_name="p", landmarks={LEFT_SHOULDER: Landmark(0, 0, 0, 1, 1)})
    assert matcher._connections_for_exercise(exercise, pose) == ()

# endregion


# region PoseMatcher._resolve_space tests

# check that world landmarks are preferred over image landmarks when both are available
def test_resolve_space_prefers_world_landmarks_when_both_available():
    config = MatcherConfig(use_world_landmarks=True, normalise_yaw=False)
    matcher = PoseMatcher(_FakeLibrary(), config=config)
    pose = ExercisePose(
        pose_name="p",
        landmarks={0: Landmark(9, 9, 9, 1, 1)},
        world_landmarks={0: WorldLandmark(1, 2, 3, 1, 1)},
    )
    result = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(Landmark(9, 9, 9, 1, 1),),
        world_landmarks=(WorldLandmark(4, 5, 6, 1, 1),),
    )
    saved_pts, live_pts = matcher._resolve_space(pose, result)
    assert saved_pts[0].x == 1.0
    assert live_pts[0].x == 4.0


# check that image space is used when the saved pose has no world landmarks
def test_resolve_space_falls_back_to_image_space_when_saved_pose_has_no_world_landmarks():
    config = MatcherConfig(use_world_landmarks=True)
    matcher = PoseMatcher(_FakeLibrary(), config=config)
    pose = ExercisePose(pose_name="p", landmarks={0: Landmark(9, 9, 9, 1, 1)})
    result = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(Landmark(9, 9, 9, 1, 1),),
        world_landmarks=(WorldLandmark(4, 5, 6, 1, 1),),
    )
    saved_pts, live_pts = matcher._resolve_space(pose, result)
    assert saved_pts[0].x == 9.0
    assert live_pts[0].x == 9.0


# check that image space is used when the live result has no world landmarks
def test_resolve_space_falls_back_to_image_space_when_live_result_has_no_world_landmarks():
    config = MatcherConfig(use_world_landmarks=True)
    matcher = PoseMatcher(_FakeLibrary(), config=config)
    pose = ExercisePose(
        pose_name="p",
        landmarks={0: Landmark(9, 9, 9, 1, 1)},
        world_landmarks={0: WorldLandmark(1, 2, 3, 1, 1)},
    )
    result = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(Landmark(9, 9, 9, 1, 1),),
    )
    saved_pts, live_pts = matcher._resolve_space(pose, result)
    assert saved_pts[0].x == 9.0
    assert live_pts[0].x == 9.0


# check that world landmarks are ignored entirely when disabled in config
def test_resolve_space_ignores_world_landmarks_when_disabled_in_config():
    config = MatcherConfig(use_world_landmarks=False)
    matcher = PoseMatcher(_FakeLibrary(), config=config)
    pose = ExercisePose(
        pose_name="p",
        landmarks={0: Landmark(9, 9, 9, 1, 1)},
        world_landmarks={0: WorldLandmark(1, 2, 3, 1, 1)},
    )
    result = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(Landmark(9, 9, 9, 1, 1),),
        world_landmarks=(WorldLandmark(4, 5, 6, 1, 1),),
    )
    saved_pts, live_pts = matcher._resolve_space(pose, result)
    assert saved_pts[0].x == 9.0
    assert live_pts[0].x == 9.0


# check that yaw normalisation rotates the live world landmarks onto the saved heading
def test_resolve_space_yaw_normalises_hip_heading_between_saved_and_live():
    config = MatcherConfig(use_world_landmarks=True, normalise_yaw=True)
    matcher = PoseMatcher(_FakeLibrary(), config=config)
    pose = ExercisePose(
        pose_name="p",
        world_landmarks={LEFT_HIP: WorldLandmark(0, 0, 0, 1, 1), RIGHT_HIP: WorldLandmark(1, 0, 0, 1, 1)},
    )
    # live hips point along z instead of x — a different heading than calibration
    result = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(),
        world_landmarks=_world_tuple({LEFT_HIP: (0, 0, 0), RIGHT_HIP: (0, 0, 1)}),
    )
    saved_pts, live_pts = matcher._resolve_space(pose, result)
    assert live_pts[RIGHT_HIP].x == pytest.approx(1.0)
    assert live_pts[RIGHT_HIP].z == pytest.approx(0.0)


# check that alignment is skipped (raw world landmarks returned) when the saved side has no hip line
def test_resolve_space_falls_back_to_raw_world_landmarks_when_hips_missing_on_saved_side():
    config = MatcherConfig(use_world_landmarks=True, normalise_yaw=True)
    matcher = PoseMatcher(_FakeLibrary(), config=config)
    pose = ExercisePose(pose_name="p", world_landmarks={0: WorldLandmark(1, 2, 3, 1, 1)})  # no hips saved
    result = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(),
        world_landmarks=_world_tuple({LEFT_HIP: (0, 0, 0), RIGHT_HIP: (1, 0, 0), 0: (4, 5, 6)}),
    )
    saved_pts, live_pts = matcher._resolve_space(pose, result)
    assert live_pts[0].x == 4.0


# check that yaw normalisation is skipped entirely when disabled, even with hips present
def test_resolve_space_skips_yaw_when_disabled_even_with_hips_present():
    config = MatcherConfig(use_world_landmarks=True, normalise_yaw=False)
    matcher = PoseMatcher(_FakeLibrary(), config=config)
    pose = ExercisePose(
        pose_name="p",
        world_landmarks={LEFT_HIP: WorldLandmark(0, 0, 0, 1, 1), RIGHT_HIP: WorldLandmark(1, 0, 0, 1, 1)},
    )
    result = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(),
        world_landmarks=_world_tuple({LEFT_HIP: (0, 0, 0), RIGHT_HIP: (0, 0, 1)}),
    )
    saved_pts, live_pts = matcher._resolve_space(pose, result)
    # left unrotated — hips still point along z, not x
    assert live_pts[RIGHT_HIP].x == pytest.approx(0.0)
    assert live_pts[RIGHT_HIP].z == pytest.approx(1.0)

# endregion


# region core matching tests (score, compared, min_connections)

# check that an identical live pose is reported as a full match
def test_evaluate_reports_full_match_for_identical_pose():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)})
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]))
    result = matcher.match(live)
    assert result is not None
    assert result.matched is True
    assert result.score == 1.0
    assert result.mean_error_deg == 0.0
    assert result.compared == 1


# check that an opposite-direction bone is reported as no match
def test_evaluate_reports_no_match_for_opposite_direction():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)})
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (-1, 0, 0)]))
    assert matcher.match(live) is None


# check the placeholder values (score 0, error 180, compared 0) when no bones are shared at all
def test_evaluate_reports_placeholder_values_when_no_shared_bones():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)})
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    below = MatcherConfig().min_visibility / 2
    live = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(Landmark(0, 0, 0, 1.0, 1.0), Landmark(1, 0, 0, below, 1.0)),
    )
    ranked = matcher.rank(live)
    assert len(ranked) == 1
    r = ranked[0]
    assert r.matched is False
    assert r.score == 0.0
    assert r.mean_error_deg == 180.0
    assert r.max_error_deg == 180.0
    assert r.compared == 0


# check that score is scored against the saved pose's own bone count, not just the shared ones
def test_score_denominator_uses_saved_bone_count_not_just_shared():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0), 2: (2, 0, 0)}, min_match_ratio=0.4)
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1), (1, 2)])
    below = MatcherConfig().min_visibility / 2
    live = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(
            Landmark(0, 0, 0, 1.0, 1.0),
            Landmark(1, 0, 0, 1.0, 1.0),
            Landmark(2, 0, 0, below, 1.0),  # third point occluded
        ),
    )
    result = matcher.rank(live)[0]
    assert result.compared == 1        # only the shoulder-elbow bone could be compared
    assert result.score == 0.5         # scored against 2 saved bones, not 1


# check that the required bone count shrinks to what's available for a small exercise
def test_min_connections_shrinks_to_available_bones_for_small_exercises():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)}, min_match_ratio=1.0)
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]))
    result = matcher.match(live)
    # only one bone exists at all — matching it is enough despite the global
    # min_connections default of 3
    assert result is not None
    assert result.matched is True


# check that a pose still fails when too few bones are comparable, even with a perfect score on the visible ones
def test_matched_requires_enough_comparable_bones_even_with_perfect_score_on_visible_ones():
    exercise = _exercise(
        target_points={0: (0, 0, 0), 1: (1, 0, 0), 2: (2, 0, 0)}, min_match_ratio=0.1,
    )
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1), (1, 2)])
    # only two of the three points are present in the live frame at all
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]))
    assert matcher.match(live) is None

# endregion


# region latching / hysteresis tests

# check that a matched pose keeps a widened tolerance until it breaks, then reverts
def test_latched_pose_keeps_a_widened_tolerance_until_it_breaks():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)}, tolerance_deg=10.0, min_match_ratio=1.0)
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])  # default release_factor = 1.3

    def live_at(theta_deg):
        return PoseResult(
            timestamp_ms=0, image_width=100, image_height=100,
            landmarks=_live([(0, 0, 0), _rotated(theta_deg)]),
        )

    assert matcher.match(live_at(0.0)) is not None   # exact match, latches
    assert matcher.match(live_at(11.0)) is not None  # beyond base 10deg, within widened 13deg
    assert matcher.match(live_at(20.0)) is None       # beyond the widened tolerance too, breaks
    assert matcher.match(live_at(11.0)) is None       # no longer latched, base tolerance applies again


# check that reset() clears the widened tolerance from a previously matched pose
def test_reset_clears_latched_state():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)}, tolerance_deg=10.0, min_match_ratio=1.0)
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])

    def live_at(theta_deg):
        return PoseResult(
            timestamp_ms=0, image_width=100, image_height=100,
            landmarks=_live([(0, 0, 0), _rotated(theta_deg)]),
        )

    matcher.match(live_at(0.0))  # latches
    matcher.reset()

    assert matcher.match(live_at(11.0)) is None  # widened tolerance no longer applies


# check that rank() clears latched state and returns [] when nothing is detected
def test_rank_clears_latched_and_returns_empty_when_not_detected():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)}, tolerance_deg=10.0, min_match_ratio=1.0)
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    matcher.match(PoseResult(
        timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]),
    ))  # latches

    empty = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=())
    assert matcher.rank(empty) == []

    result = matcher.match(PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=_live([(0, 0, 0), _rotated(11.0)]),
    ))
    assert result is None  # the latch was cleared by the empty frame

# endregion


# region rank metadata, filtering and ordering tests

# check that keystroke, hold duration and start-pose name are only attached to the target result
def test_target_result_carries_keystroke_hold_duration_and_start_pose_name():
    exercise = _exercise(
        target_points={0: (0, 0, 0), 1: (1, 0, 0)},
        start_points={0: (0, 1, 0), 1: (1, 1, 0)},
        keystroke="space",
        hold_duration_seconds=2.0,
    )
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]))

    ranked = matcher.rank(live)
    target = next(r for r in ranked if r.pose_type == "target")
    start = next(r for r in ranked if r.pose_type == "start")

    assert target.keystroke == "space"
    assert target.hold_duration_seconds == 2.0
    assert target.start_pose == exercise.start_pose.pose_name
    assert target.exercise_name == "armUp"

    assert start.keystroke is None
    assert start.hold_duration_seconds == 0.0
    assert start.start_pose is None
    assert start.exercise_name == "armUp"


# check that the target's start_pose field is None when the exercise has no start pose
def test_target_start_pose_is_none_when_exercise_has_no_start_pose():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)})
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]))

    ranked = matcher.rank(live)
    assert len(ranked) == 1
    assert ranked[0].start_pose is None


# check that disabled exercises are skipped entirely
def test_rank_skips_disabled_exercises():
    exercise = _exercise(target_points={0: (0, 0, 0), 1: (1, 0, 0)}, enabled=False)
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]))
    assert matcher.rank(live) == []


# check that an exercise with neither a start nor a target pose contributes nothing
def test_rank_contributes_nothing_for_an_exercise_with_no_poses():
    exercise = Exercise(name="empty")
    matcher = PoseMatcher(_FakeLibrary([exercise]), connections=[(0, 1)])
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]))
    assert matcher.rank(live) == []


# check that results are sorted by score first, then mean error as a tiebreak
def test_rank_orders_by_score_then_mean_error_as_tiebreak():
    close = _exercise(name="close", target_points={0: (0, 0, 0), 1: _rotated(2.0)})
    far = _exercise(name="far", target_points={0: (0, 0, 0), 1: _rotated(15.0)})
    matcher = PoseMatcher(_FakeLibrary([far, close]), connections=[(0, 1)])
    live = PoseResult(timestamp_ms=0, image_width=100, image_height=100, landmarks=_live([(0, 0, 0), (1, 0, 0)]))

    ranked = matcher.rank(live)
    # both score 1.0 (single bone, both within the default 25deg tolerance),
    # so the mean error tiebreak decides the order
    assert [r.name for r in ranked] == [close.target_pose.pose_name, far.target_pose.pose_name]


# check that match() skips a higher-scoring but unmatched pose and returns a lower-scoring matched one
def test_match_returns_first_matched_result_even_if_a_higher_scoring_pose_is_unmatched():
    # "U" scores 2/3 ≈ 0.667 but needs 0.7 to count — unmatched
    u_exercise = _exercise(
        name="U",
        target_points={0: (0, 0, 0), 1: (1, 0, 0), 2: (2, 0, 0), 3: (3, 0, 0)},
        min_match_ratio=0.7,
    )
    # "M" scores 1/2 = 0.5 but only needs 0.4 — matched, despite the lower score
    m_exercise = _exercise(
        name="M",
        target_points={4: (0, 0, 0), 5: (1, 0, 0), 6: (2, 0, 0)},
        min_match_ratio=0.4,
    )
    matcher = PoseMatcher(
        _FakeLibrary([u_exercise, m_exercise]),
        connections=[(0, 1), (1, 2), (2, 3), (4, 5), (5, 6)],
    )
    live = PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=_live([
            (0, 0, 0), (1, 0, 0), (2, 0, 0), (1, 0, 0),  # U: bones 0-1, 1-2 match; 2-3 reversed
            (0, 0, 0), (1, 0, 0), (0, 0, 0),              # M: bone 4-5 matches; 5-6 reversed
        ]),
    )

    result = matcher.match(live)
    assert result is not None
    assert result.name == m_exercise.target_pose.pose_name

# endregion
