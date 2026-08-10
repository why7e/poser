import json

import pytest

from app.pose.pose_matcher import (
    PoseMatcher,
    MatchResult,
    SavedPose,
    IncompatibleLibraryError,
    LIBRARY_VERSION,
    _angle_between,
    _MIN_BONE_LENGTH,
)
from app.domain.landmarks import Landmark, WorldLandmark, PoseResult
from app.config import MatcherConfig

# HELPER function to create a PoseResult object for testing
def _make_pose_result(landmarks):
    return PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=landmarks,
    )


# HELPER function for tests that just need any valid, detected two-point pose
def _detected_points():
    return (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(0.5, 0.5, 0.0, 1.0, 1.0),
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

# check that bone direction calculation returns an empty dict when given no points
def test_bone_directions_returns_empty_dict_when_no_points():
    matcher = PoseMatcher(connections=[(0, 1)])

    directions = matcher._bone_directions(())

    assert directions == {}
# endregion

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

# check that evaluate reports no match when saved and live poses share no comparable bones
def test_match_returns_no_match_when_no_shared_bones():
    matcher = PoseMatcher(connections=[(0, 1)])

    saved_points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(1.0, 0.0, 0.0, 1.0, 1.0),
    )
    target_pose_result = _make_pose_result(saved_points)
    matcher.add_pose("test_pose", target_pose_result)

    # same landmark count, but the bone's endpoint is now invisible, so no
    # bones can be compared between saved and live
    config = MatcherConfig()
    below_min_visibility = config.min_visibility / 2
    live_points = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(1.0, 0.0, 0.0, below_min_visibility, 1.0),
    )
    live_pose_result = _make_pose_result(live_points)

    ranked_results = matcher.rank(live_pose_result)

    assert len(ranked_results) == 1
    assert ranked_results[0].matched is False
    assert ranked_results[0].compared == 0
    assert ranked_results[0].score == 0.0
    assert ranked_results[0].mean_error_deg == 180.0
    assert ranked_results[0].max_error_deg == 180.0

# check that world landmarks are used for matching when configured and available
def test_match_uses_world_landmarks_when_configured():
    config = MatcherConfig(use_world_landmarks=True)
    matcher = PoseMatcher(config=config, connections=[(0, 1), (1, 2), (2, 3)])

    # image-space landmarks are deliberately opposite directions, but
    # world-space landmarks are identical, so a match confirms world space
    # was actually used
    image_points_a = (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(0.5, 0.5, 0.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 0.0, 1.0, 1.0),
        Landmark(1.5, 1.5, 0.0, 1.0, 1.0),
    )
    image_points_b = (
        Landmark(1.5, 1.5, 2.0, 1.0, 1.0),
        Landmark(1.0, 1.0, 2.5, 1.0, 1.0),
        Landmark(0.5, 0.5, 3.0, 1.0, 1.0),
        Landmark(0.0, 0.0, 3.5, 1.0, 1.0),
    )
    world_points = (
        WorldLandmark(0.0, 0.0, 0.0, 1.0, 1.0),
        WorldLandmark(0.5, 0.5, 0.0, 1.0, 1.0),
        WorldLandmark(1.0, 1.0, 0.0, 1.0, 1.0),
        WorldLandmark(1.5, 1.5, 0.0, 1.0, 1.0),
    )

    target_pose_result = PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=image_points_a,
        world_landmarks=world_points,
    )
    matcher.add_pose("test_pose", target_pose_result)

    live_pose_result = PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=image_points_b,
        world_landmarks=world_points,
    )

    match_result = matcher.match(live_pose_result)

    assert match_result is not None
    assert match_result.name == "test_pose"
    assert match_result.matched is True
# endregion

# region rank tests

# check that rank returns an empty list when the live pose has no detected body
def test_rank_returns_empty_list_when_not_detected():
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(())

    assert matcher.rank(result) == []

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

# region SavedPose to_dict / from_dict tests

# check that optional fields are omitted from the dict when unset, keeping the JSON clean
def test_saved_pose_to_dict_omits_unset_optional_fields():
    pose = SavedPose(name="test_pose", landmarks=_detected_points())

    data = pose.to_dict()

    assert "keystroke" not in data
    assert "tolerance_deg" not in data
    assert "min_match_ratio" not in data
    assert "image" not in data

# check that optional fields are included in the dict when set
def test_saved_pose_to_dict_includes_set_optional_fields():
    pose = SavedPose(
        name="test_pose",
        keystroke="a",
        image="some_image.png",
        tolerance_deg=10.0,
        min_match_ratio=0.5,
        landmarks=_detected_points(),
    )

    data = pose.to_dict()

    assert data["keystroke"] == "a"
    assert data["image"] == "some_image.png"
    assert data["tolerance_deg"] == 10.0
    assert data["min_match_ratio"] == 0.5

# check that a pose survives a to_dict / from_dict round trip unchanged
def test_saved_pose_to_dict_from_dict_round_trip():
    original = SavedPose(
        name="test_pose",
        keystroke="a",
        enabled=False,
        image="some_image.png",
        tolerance_deg=10.0,
        min_match_ratio=0.5,
        landmarks=_detected_points(),
    )

    restored = SavedPose.from_dict(original.to_dict())

    assert restored == original
# endregion

# region persistence (save / load) tests

# check that save followed by load on a new matcher restores the saved poses
def test_save_and_load_round_trip_restores_poses(tmp_path):
    library_path = tmp_path / "poses.json"
    matcher = PoseMatcher(connections=[(0, 1)])
    result = _make_pose_result(_detected_points())
    matcher.add_pose(
        "test_pose",
        result,
        keystroke="a",
        tolerance_deg=10.0,
        min_match_ratio=0.5,
    )

    matcher.save(library_path)

    reloaded = PoseMatcher(connections=[(0, 1)])
    loaded_names = reloaded.load(library_path)

    assert loaded_names == ("test_pose",)
    restored = reloaded.get("test_pose")
    assert restored.keystroke == "a"
    assert restored.tolerance_deg == 10.0
    assert restored.min_match_ratio == 0.5
    assert restored.landmarks == _detected_points()

# check that load(replace=True), the default, discards poses not present in the file
def test_load_with_replace_true_discards_existing_poses(tmp_path):
    library_path = tmp_path / "poses.json"
    result = _make_pose_result(_detected_points())

    saver = PoseMatcher(connections=[(0, 1)])
    saver.add_pose("saved_pose", result)
    saver.save(library_path)

    matcher = PoseMatcher(connections=[(0, 1)])
    matcher.add_pose("pre_existing_pose", result)

    matcher.load(library_path)

    assert "pre_existing_pose" not in matcher
    assert "saved_pose" in matcher

# check that load(replace=False) merges the file's poses into the existing library
def test_load_with_replace_false_merges_poses(tmp_path):
    library_path = tmp_path / "poses.json"
    result = _make_pose_result(_detected_points())

    saver = PoseMatcher(connections=[(0, 1)])
    saver.add_pose("saved_pose", result)
    saver.save(library_path)

    matcher = PoseMatcher(connections=[(0, 1)])
    matcher.add_pose("pre_existing_pose", result)

    matcher.load(library_path, replace=False)

    assert "pre_existing_pose" in matcher
    assert "saved_pose" in matcher

# check that loading a library file with a mismatched schema version raises
def test_load_raises_incompatible_library_error_on_version_mismatch(tmp_path):
    library_path = tmp_path / "poses.json"
    library_path.write_text(json.dumps({"version": LIBRARY_VERSION + 1, "poses": []}))

    matcher = PoseMatcher(connections=[(0, 1)])

    with pytest.raises(IncompatibleLibraryError):
        matcher.load(library_path)

# check the hint given when the library file is older than this build understands
def test_incompatible_library_error_hint_for_older_version():
    error = IncompatibleLibraryError(LIBRARY_VERSION - 1)

    assert "older" in error.hint

# check the hint given when the library file is newer than this build understands
def test_incompatible_library_error_hint_for_newer_version():
    error = IncompatibleLibraryError(LIBRARY_VERSION + 1)

    assert "newer" in error.hint
# endregion