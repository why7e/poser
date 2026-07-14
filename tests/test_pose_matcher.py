from app.pose_matcher import PoseMatcher, MatchResult, SavedPose, _angle_between, _MIN_BONE_LENGTH
from app.landmarks import Landmark, WorldLandmark, PoseResult
from app.config import MatcherConfig

# HELPER function to create a PoseResult object for testing
def _make_pose_result(landmarks):
    return PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=landmarks,
    )

# HELPER function to create a MatchResult object for testing
def _make_match_result(keystroke, name="test_pose"):
    return MatchResult(
        name=name,
        keystroke=keystroke,
        matched=True,
        score=1.0,
        mean_error_deg=0.0,
        max_error_deg=0.0,
        compared=10,
    )

# region _angle_between tests

def test_angle_between():
    # test with perpendicular unit vectors
    a = (0, 1, 0)
    b = (1, 0, 0)
    assert _angle_between(a, b) == 90.0

    # test with parallel unit vectors
    a = (1, 0, 0)
    b = (1, 0, 0)
    assert _angle_between(a, b) == 0.0

    # test with anti-parallel unit vectors
    a = (1, 0, 0)
    b = (-1, 0, 0)
    assert _angle_between(a, b) == 180.0
    
    # test with unit vectors at a known angle (45 degrees)
    a = (1, 0, 0)
    b = (0.7071, 0.7071, 0)
    assert round(_angle_between(a, b), 2) == 45.0
# endregion

# region _bone_direction tests

# check determination of bone direction vectors from landmarks
def test_bone_directions_correct_unit_vector_in_one_dimension():
    matcher = PoseMatcher(connections=[(0, 1)])

    points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(1.0, 0.0, 0.0, 1.0, 1.0),
    )

    directions = matcher._bone_directions(points)

    assert directions[(0, 1)] == (1.0, 0.0, 0.0)

# check direction is normalised correctly
def test_bone_directions_correct_unit_vector_in_two_dimensions():
    matcher = PoseMatcher(connections=[(0, 1)])

    points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
    )

    directions = matcher._bone_directions(points)
    x, y, z = directions[(0, 1)]

    assert round(x, 4) == 0.7071
    assert round(y, 4) == 0.7071
    assert round(z, 4) == 0.0

# check that bones are not calculated if one of the landmarks is below the minimum visibility threshold
def test_bone_directions_do_not_calculate_with_one_invisible_landmark():
    matcher = PoseMatcher(connections=[(0, 1)])

    config = MatcherConfig()
    below_min_visibility = config.min_visibility / 2

    points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 0.0, below_min_visibility, 1.0),
    )

    directions = matcher._bone_directions(points)

    assert (0, 1) not in directions

# check that bones are not calculated if two of the landmarks are below the minimum visibility threshold
def test_bone_directions_do_not_calculate_with_two_invisible_landmarks():
    matcher = PoseMatcher(connections=[(0, 1)])

    config = MatcherConfig()
    below_min_visibility = config.min_visibility / 2

    points = (
        Landmark(0.0, 0.0, 0.0, below_min_visibility, 1.0),
        Landmark(1.0, 1.0, 0.0, below_min_visibility, 1.0),
    )

    directions = matcher._bone_directions(points)

    assert (0, 1) not in directions

# check that bones are not calculated if the landmarks are too close together
def test_bone_directions_do_not_calculate_with_landmarks_that_are_too_close():
    matcher = PoseMatcher(connections=[(0, 1)])

    smaller_than_min_length = _MIN_BONE_LENGTH / 2

    points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(smaller_than_min_length, smaller_than_min_length, 0, 1.0, 1.0),
    )

    directions = matcher._bone_directions(points)

    assert (0, 1) not in directions
# endregion

# region match tests

# check that match returns a matched pose when the live pose is identical to the target pose
def test_match_returns_matched_pose_when_identical():
    matcher = PoseMatcher(connections=[(0, 1), (1, 2), (2, 3)])
    
    points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(0.5, 0.5, 0.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
        Landmark(1.5, 1.5, 0.0, 1.0, 1.0),
    )

    target_pose_result = _make_pose_result(points)
    matcher.add_pose("test_pose", target_pose_result)

    live_pose_result = _make_pose_result(points)

    match_result = matcher.match(live_pose_result)

    assert match_result.name == "test_pose"
    assert match_result.matched is True

# check that match returns None when the live pose is the opposite of the target pose
def test_match_returns_no_match_when_vectors_are_opposite():
    matcher = PoseMatcher(connections=[(0, 1), (1, 2), (2, 3)])
    
    target_points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(0.5, 0.5, 0.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
        Landmark(1.5, 1.5, 0.0, 1.0, 1.0),
    )

    target_pose_result = _make_pose_result(target_points)
    matcher.add_pose("test_pose", target_pose_result)

    # because matched as vectors, this pose is different from the target pose
    live_points = (
        Landmark(1.5, 1.5, 2.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 2.5, 1.0, 1.0),
        Landmark(0.5, 0.5, 3.0, 1.0, 1.0),
        Landmark(0.0, 0.0, 3.5, 1.0, 1.0),
    )

    live_pose_result = _make_pose_result(live_points)

    match_result = matcher.match(live_pose_result)

    assert match_result is None
# endregion

# region rank tests

# check that rank returns poses in the correct order based on similarity to the live pose
def test_rank_outputs_correctly_ranked_poses():
    matcher = PoseMatcher(connections=[(0, 1), (1, 2), (2, 3)])
    
    # this serves as both a saved pose and the live pose
    points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(0.5, 0.5, 0.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
        Landmark(1.5, 1.5, 0.0, 1.0, 1.0),
    )

    # create a live pose that is slightly different from the target pose
    slightly_different_points = (
        Landmark(0.0, 0.0, 0.001, 1.0, 1.0),
        Landmark(0.5, 0.5, -0.001, 1.0, 1.0),
        Landmark(1.0, 1.05, 0.005, 1.0, 1.0),
        Landmark(1.5, 1.45, -0.005, 1.0, 1.0),
    )

    target_pose_result = _make_pose_result(points)
    matcher.add_pose("identical_to_live", target_pose_result)

    slightly_different_target_pose = _make_pose_result(slightly_different_points)
    matcher.add_pose("slightly_different_to_live", slightly_different_target_pose)

    live_pose_result = target_pose_result

    ranked_results = matcher.rank(live_pose_result)

    assert len(ranked_results) == 2
    assert ranked_results[0].name == "identical_to_live"
    assert ranked_results[1].name == "slightly_different_to_live"

# check that rank does not return disabled poses
def test_rank_does_not_return_disabled_poses():
    matcher = PoseMatcher(connections=[(0, 1), (1, 2), (2, 3)])
    
    points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(0.5, 0.5, 0.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
        Landmark(1.5, 1.5, 0.0, 1.0, 1.0),
    )

    target_pose_result = _make_pose_result(points)
    matcher.add_pose("enabled_pose", target_pose_result)

    matcher.add_pose("disabled_pose", target_pose_result)
    pose_to_disable = matcher.get("disabled_pose")
    pose_to_disable.enabled = False

    live_pose_result = target_pose_result

    ranked_results = matcher.rank(live_pose_result)

    assert len(ranked_results) == 1
    assert ranked_results[0].name == "enabled_pose"
# endregion