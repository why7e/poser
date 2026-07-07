from app.pose_matcher import PoseMatcher, MatchResult, SavedPose, _angle_between, _MIN_BONE_LENGTH
from app.landmarks import Landmark, WorldLandmark, PoseResult
from app.config import MatcherConfig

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