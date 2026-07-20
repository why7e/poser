import pytest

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

# helper for tests that just need any valid, detected two-point pose
def _detected_points():
    return (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(0.5, 0.5, 0.0, 1.0, 1.0),
    )

# region add_pose tests

# check that add_pose stores a new pose under the given name
def test_add_pose_stores_new_pose():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())

    saved = matcher.add_pose("test_pose", result)

    assert saved.name == "test_pose"
    assert matcher.get("test_pose") is saved
    assert "test_pose" in matcher.names

# check that add_pose raises an error when no body was detected in the frame
def test_add_pose_raises_when_not_detected():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(())

    with pytest.raises(ValueError):
        matcher.add_pose("test_pose", result)

# check that add_pose raises when a pose with the same name already exists
def test_add_pose_raises_on_duplicate_name_without_overwrite():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result)

    with pytest.raises(ValueError):
        matcher.add_pose("test_pose", result)

# check that add_pose replaces an existing pose when overwrite is True
def test_add_pose_overwrites_existing_pose_when_allowed():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result, keystroke="a")

    matcher.add_pose("test_pose", result, keystroke="b", overwrite=True)

    assert matcher.get("test_pose").keystroke == "b"
    assert len(matcher) == 1

# check that add_pose rejects an out-of-range tolerance_deg override
def test_add_pose_raises_on_invalid_tolerance_deg():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())

    with pytest.raises(ValueError):
        matcher.add_pose("test_pose", result, tolerance_deg=91.0)

# check that add_pose rejects an out-of-range min_match_ratio override
def test_add_pose_raises_on_invalid_min_match_ratio():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())

    with pytest.raises(ValueError):
        matcher.add_pose("test_pose", result, min_match_ratio=1.5)
# endregion

# region get_pose tests

# check that get_pose returns the saved pose by name
def test_get_pose_returns_existing_pose():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result)

    assert matcher.get_pose("test_pose").name == "test_pose"

# check that get_pose raises when the pose does not exist
def test_get_pose_raises_when_missing():
    matcher = PoseMatcher(connections=[(0, 1)])

    with pytest.raises(ValueError):
        matcher.get_pose("missing_pose")
# endregion

# region edit_pose tests

# check that edit_pose updates the tolerance and match ratio overrides
def test_edit_pose_updates_overrides():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result)

    edited = matcher.edit_pose("test_pose", tolerance_deg=10.0, min_match_ratio=0.5)

    assert edited.tolerance_deg == 10.0
    assert edited.min_match_ratio == 0.5

# check that edit_pose leaves overrides untouched when not provided
def test_edit_pose_keeps_existing_values_when_not_provided():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result, tolerance_deg=10.0, min_match_ratio=0.5)

    edited = matcher.edit_pose("test_pose")

    assert edited.tolerance_deg == 10.0
    assert edited.min_match_ratio == 0.5

# check that edit_pose raises when the pose does not exist
def test_edit_pose_raises_when_missing():
    matcher = PoseMatcher(connections=[(0, 1)])

    with pytest.raises(ValueError):
        matcher.edit_pose("missing_pose", tolerance_deg=10.0)

# check that edit_pose rejects an out-of-range override
def test_edit_pose_raises_on_invalid_override():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result)

    with pytest.raises(ValueError):
        matcher.edit_pose("test_pose", min_match_ratio=-0.1)
# endregion

# region rename_pose tests

# check that rename_pose changes the name and keeps the pose accessible under the new name
def test_rename_pose_renames_successfully():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("old_name", result)

    renamed = matcher.rename_pose("old_name", "new_name")

    assert renamed.name == "new_name"
    assert matcher.get("new_name") is renamed
    assert matcher.get("old_name") is None

# check that rename_pose raises when the old name does not exist
def test_rename_pose_raises_when_old_name_missing():
    matcher = PoseMatcher(connections=[(0, 1)])

    with pytest.raises(ValueError):
        matcher.rename_pose("missing_pose", "new_name")

# check that rename_pose raises when the new name is already taken by a different pose
def test_rename_pose_raises_when_new_name_already_exists():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("pose_a", result)
    matcher.add_pose("pose_b", result)

    with pytest.raises(ValueError):
        matcher.rename_pose("pose_a", "pose_b")

# check that renaming a pose to its own current name is a no-op, not a collision
def test_rename_pose_allows_renaming_to_same_name():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("pose_a", result)

    renamed = matcher.rename_pose("pose_a", "pose_a")

    assert renamed.name == "pose_a"
    assert len(matcher) == 1
# endregion

# region remove_pose tests

# check that remove_pose deletes an existing pose and reports success
def test_remove_pose_deletes_existing_pose():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result)

    removed = matcher.remove_pose("test_pose")

    assert removed is True
    assert "test_pose" not in matcher

# check that remove_pose returns False when the pose does not exist
def test_remove_pose_returns_false_when_missing():
    matcher = PoseMatcher(connections=[(0, 1)])

    assert matcher.remove_pose("missing_pose") is False
# endregion

# region clear / names / __len__ / __contains__ / get tests

# check the basic collection-like accessors: names, __len__, __contains__, get, and clear
def test_collection_accessors_reflect_library_state():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())

    assert matcher.get("missing_pose") is None
    assert len(matcher) == 0
    assert "test_pose" not in matcher

    matcher.add_pose("test_pose", result)

    assert matcher.names == ("test_pose",)
    assert len(matcher) == 1
    assert "test_pose" in matcher

    matcher.clear()

    assert len(matcher) == 0
    assert "test_pose" not in matcher
    assert matcher.get("test_pose") is None
# endregion

# region set_tolerance tests

# check that set_tolerance updates a pose's overrides
def test_set_tolerance_updates_pose_overrides():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result)

    matcher.set_tolerance("test_pose", tolerance_deg=15.0, min_match_ratio=0.8)

    saved = matcher.get("test_pose")
    assert saved.tolerance_deg == 15.0
    assert saved.min_match_ratio == 0.8

# check that set_tolerance resets overrides to None when called with no values
def test_set_tolerance_resets_overrides_to_none():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose("test_pose", result, tolerance_deg=15.0, min_match_ratio=0.8)

    matcher.set_tolerance("test_pose")

    saved = matcher.get("test_pose")
    assert saved.tolerance_deg is None
    assert saved.min_match_ratio is None

# check that set_tolerance raises KeyError when the pose does not exist
def test_set_tolerance_raises_when_missing():
    matcher = PoseMatcher(connections=[(0, 1)])

    with pytest.raises(KeyError):
        matcher.set_tolerance("missing_pose", tolerance_deg=15.0)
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

