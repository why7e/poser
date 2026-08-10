# tests/test_exercise.py

import pytest

from app.domain.exercise import (
    DEFAULT_MATCH_CONNECTIONS,
    Exercise,
    ExercisePose,
    PoseType,
    _as_float,
    _normalise_selected_landmarks,
    _validate_overrides,
)
from app.domain.landmarks import Landmark, PoseLandmark, PoseResult, WorldLandmark

CONNECTED_PAIR = DEFAULT_MATCH_CONNECTIONS[0]
START, END = CONNECTED_PAIR


# HELPER function to make a minimal valid image-space landmark dict
def _make_landmarks(indices=None):
    indices = indices or (START, END)
    return {i: Landmark(x=0.1 * i, y=0.2 * i, z=0.0, visibility=1.0, presence=1.0) for i in indices}


# HELPER function to make a minimal valid world-space landmark dict
def _make_world_landmarks(indices=None):
    indices = indices or (START, END)
    return {i: WorldLandmark(x=0.1 * i, y=0.2 * i, z=0.3 * i, visibility=1.0, presence=1.0) for i in indices}


# HELPER function to make a full PoseResult
def _make_pose_result(n=33):
    return PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=tuple(
            Landmark(x=0.01 * i, y=0.02 * i, z=0.0, visibility=1.0, presence=1.0)
            for i in range(n)
        ),
        world_landmarks=tuple(
            WorldLandmark(x=0.1 * i, y=0.2 * i, z=0.3 * i, visibility=1.0, presence=1.0)
            for i in range(n)
        ),
    )


# HELPER function to make a valid ExercisePose
def _make_pose(pose_name="batman_armUp_targetPose", indices=None):
    return ExercisePose(
        pose_name=pose_name,
        landmarks=_make_landmarks(indices),
        world_landmarks=_make_world_landmarks(indices),
    )


# HELPER function to make a valid Exercise with a target pose
def _make_exercise(name="armUp", *, with_target=True, with_start=False, **kw):
    exercise = Exercise(
        name=name,
        selected_landmarks=CONNECTED_PAIR,
        **kw,
    )
    if with_target:
        exercise.target_pose = _make_pose(f"batman_{name}_targetPose")
    if with_start:
        exercise.start_pose = _make_pose(f"batman_{name}_startPose")
    return exercise


# region _as_float tests

# check that a bool is rejected with a meaningful error
def test_as_float_raises_on_non_float():
    with pytest.raises(ValueError, match="must be a number"):
        _as_float(True, "Exercise tolerance")
    with pytest.raises(ValueError, match="must be a number"):
        _as_float("abc", "Exercise tolerance")


# check that a numeric value converts correctly
def test_as_float_converts_numeric():
    assert _as_float(15, "Exercise tolerance") == 15.0

# endregion

# region _normalise_selected_landmarks tests

# check that None passes through unchanged
def test_normalise_selected_landmarks_none_passthrough():
    assert _normalise_selected_landmarks(None) is None


# check that duplicate indices are deduplicated
def test_normalise_selected_landmarks_deduplicates():
    result = _normalise_selected_landmarks([START, END, START])
    assert result.count(START) == 1


# check that an empty iterable raises
def test_normalise_selected_landmarks_empty_raises():
    with pytest.raises(ValueError, match="At least one landmark"):
        _normalise_selected_landmarks([])


# check that an invalid landmark index raises
def test_normalise_selected_landmarks_invalid_index_raises():
    with pytest.raises(ValueError, match="Invalid landmark indexes"):
        _normalise_selected_landmarks([9999])


# check that landmarks with no connected bone raises
def test_normalise_selected_landmarks_no_connected_bones_raises():
    # landmark 32 is right foot index and 31 is left foot index, which are not connected in the default connection set
    with pytest.raises(ValueError, match="do not form any connected bones"):
        _normalise_selected_landmarks([32, 31])

# endregion

# region _validate_overrides tests

# check that out-of-range tolerance_deg raises
@pytest.mark.parametrize("value", [91.0, -1.0, float("inf")])
def test_validate_overrides_raises_on_bad_tolerance(value):
    with pytest.raises(ValueError, match="tolerance_deg"):
        _validate_overrides(value, None)


# check that out-of-range min_match_ratio raises
@pytest.mark.parametrize("value", [1.5, -0.1, float("nan")])
def test_validate_overrides_raises_on_bad_ratio(value):
    with pytest.raises(ValueError, match="min_match_ratio"):
        _validate_overrides(None, value)


# check that None values pass through without raising
def test_validate_overrides_accepts_none():
    _validate_overrides(None, None)

# endregion

# region ExercisePose tests

# check that a blank pose_name raises on construction
def test_exercise_pose_raises_on_blank_name():
    with pytest.raises(ValueError, match="required"):
        ExercisePose(pose_name="   ", landmarks=_make_landmarks())


# check that pose_name is stripped on construction
def test_exercise_pose_strips_pose_name():
    pose = ExercisePose(pose_name="  myPose  ", landmarks=_make_landmarks())
    assert pose.pose_name == "myPose"


# check that validate with require_landmarks raises on an empty landmark dict
def test_exercise_pose_validate_raises_when_no_landmarks():
    pose = ExercisePose(pose_name="myPose", landmarks=_make_landmarks())
    pose.landmarks = {}
    with pytest.raises(ValueError, match="no landmarks"):
        pose.validate(require_landmarks=True)


# check that a blank image string is normalised to None
def test_exercise_pose_normalises_blank_image_to_none():
    pose = ExercisePose(
        pose_name="myPose",
        landmarks=_make_landmarks(),
        image="   ",
    )
    assert pose.image is None


# check that from_result raises when no body is detected
def test_exercise_pose_from_result_raises_when_not_detected():
    empty_result = PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=(),
        world_landmarks=(),
    )
    with pytest.raises(ValueError, match="no body detected"):
        ExercisePose.from_result("myPose", empty_result)


# check that from_result filters landmarks to the selected set
def test_exercise_pose_from_result_filters_to_selected_landmarks():
    result = _make_pose_result()
    pose = ExercisePose.from_result(
        "myPose",
        result,
        selected_landmarks=CONNECTED_PAIR,
    )
    assert set(pose.landmarks.keys()) == set(CONNECTED_PAIR)


# check that from_result captures all landmarks when selection is None
def test_exercise_pose_from_result_captures_all_when_no_selection():
    result = _make_pose_result(n=5)
    pose = ExercisePose.from_result("myPose", result)
    assert set(pose.landmarks.keys()) == {0, 1, 2, 3, 4}


# check that to_dict and from_dict round trip preserves all fields
def test_exercise_pose_round_trips_through_dict():
    original = _make_pose()
    original.image = "armUp.jpg"
    restored = ExercisePose.from_dict(original.to_dict())
    assert restored.pose_name == original.pose_name
    assert restored.landmarks == original.landmarks
    assert restored.world_landmarks == original.world_landmarks
    assert restored.image == original.image


# check that from_dict raises when pose_name is missing or empty
def test_exercise_pose_from_dict_raises_on_empty_name():
    data = _make_pose().to_dict()
    data["pose_name"] = "   "
    with pytest.raises(ValueError, match="empty pose ID"):
        ExercisePose.from_dict(data)


# check that from_dict raises when landmarks list is empty
def test_exercise_pose_from_dict_raises_on_empty_landmarks():
    data = _make_pose().to_dict()
    data["landmarks"] = []
    with pytest.raises(ValueError, match="no landmarks"):
        ExercisePose.from_dict(data)


# check that from_dict raises when landmarks is not a list
def test_exercise_pose_from_dict_raises_when_landmarks_not_a_list():
    data = _make_pose().to_dict()
    data["landmarks"] = "not a list"
    with pytest.raises(ValueError, match="must be a JSON list"):
        ExercisePose.from_dict(data)


# check that ExercisePose raises when pose_name is not a string
def test_exercise_pose_raises_on_non_string_name():
    with pytest.raises(ValueError, match="must be a string"):
        ExercisePose(pose_name=123, landmarks=_make_landmarks())


# check that ExercisePose raises when image is not a string or null
def test_exercise_pose_raises_on_non_string_image():
    pose = ExercisePose(pose_name="myPose", landmarks=_make_landmarks())
    pose.image = 123
    with pytest.raises(ValueError, match="must be a string or null"):
        pose.validate()


# check that from_result raises when no landmarks survive the selection filter
def test_exercise_pose_from_result_raises_when_no_usable_landmarks():
    result = _make_pose_result(n=2)  # only indices 0 and 1
    # CONNECTED_PAIR contains valid body landmark indices (e.g. 11, 12)
    # but the result only has indices 0 and 1, so none match
    with pytest.raises(ValueError, match="No usable landmarks"):
        ExercisePose.from_result("myPose", result, selected_landmarks=CONNECTED_PAIR)

# check that from_dict raises when pose_name is not a string
def test_exercise_pose_from_dict_raises_on_non_string_name():
    data = _make_pose().to_dict()
    data["pose_name"] = 123
    with pytest.raises(ValueError, match="must be a string"):
        ExercisePose.from_dict(data)

# endregion

# region Exercise construction and validation tests

# check that a blank name raises on construction
def test_exercise_raises_on_blank_name():
    with pytest.raises(ValueError, match="required"):
        Exercise(name="   ", selected_landmarks=CONNECTED_PAIR)


# check that a non-string name raises
def test_exercise_raises_on_non_string_name():
    with pytest.raises(ValueError, match="must be a string"):
        Exercise(name=123, selected_landmarks=CONNECTED_PAIR)


# check that out-of-range tolerance_deg raises
def test_exercise_raises_on_invalid_tolerance():
    with pytest.raises(ValueError, match="tolerance_deg"):
        Exercise(name="armUp", tolerance_deg=91.0, selected_landmarks=CONNECTED_PAIR)


# check that out-of-range min_match_ratio raises
def test_exercise_raises_on_invalid_ratio():
    with pytest.raises(ValueError, match="min_match_ratio"):
        Exercise(name="armUp", min_match_ratio=1.5, selected_landmarks=CONNECTED_PAIR)


# check that a non-bool enabled raises
def test_exercise_raises_on_non_bool_enabled():
    with pytest.raises(ValueError, match="must be a boolean"):
        Exercise(name="armUp", enabled=1, selected_landmarks=CONNECTED_PAIR)


# check that a non-string keystroke raises
def test_exercise_raises_on_non_string_keystroke():
    with pytest.raises(ValueError, match="must be a string"):
        Exercise(name="armUp", keystroke=123, selected_landmarks=CONNECTED_PAIR)


# check that a blank keystroke is normalised to None
def test_exercise_normalises_blank_keystroke_to_none():
    exercise = Exercise(name="armUp", keystroke="   ", selected_landmarks=CONNECTED_PAIR)
    assert exercise.keystroke is None

# endregion

# region Exercise.validate tests

# check that validate with require_target raises when no target pose exists
def test_exercise_validate_raises_when_no_target_pose():
    exercise = Exercise(name="armUp", selected_landmarks=CONNECTED_PAIR)
    with pytest.raises(ValueError, match="no target pose"):
        exercise.validate(require_target=True)


# check that validate with require_target passes when target pose is present
def test_exercise_validate_passes_with_target_pose():
    exercise = _make_exercise(with_target=True)
    exercise.validate(require_target=True)

# endregion

# region Exercise.record_pose tests

# check that record_pose assigns the target pose
def test_exercise_record_pose_assigns_target():
    exercise = Exercise(name="armUp", selected_landmarks=CONNECTED_PAIR)
    result = _make_pose_result()
    pose = exercise.record_pose("target", result, pose_name="batman_armUp_targetPose")
    assert exercise.target_pose is pose
    assert exercise.target_pose.pose_name == "batman_armUp_targetPose"


# check that record_pose assigns the start pose
def test_exercise_record_pose_assigns_start():
    exercise = Exercise(name="armUp", selected_landmarks=CONNECTED_PAIR)
    result = _make_pose_result()
    pose = exercise.record_pose("start", result, pose_name="batman_armUp_startPose")
    assert exercise.start_pose is pose


# check that record_pose raises on an invalid pose_type
def test_exercise_record_pose_raises_on_invalid_type():
    exercise = Exercise(name="armUp", selected_landmarks=CONNECTED_PAIR)
    result = _make_pose_result()
    with pytest.raises(ValueError, match="pose_type"):
        exercise.record_pose("middle", result, pose_name="batman_armUp_middlePose")

# endregion

# region Exercise.remove_start_pose tests

# check that remove_start_pose clears the start pose
def test_exercise_remove_start_pose_clears_it():
    exercise = _make_exercise(with_start=True, with_target=True)
    assert exercise.start_pose is not None
    exercise.remove_start_pose()
    assert exercise.start_pose is None

# endregion

# region Exercise.update_settings tests

# check that update_settings applies tolerance and ratio changes
def test_exercise_update_settings_applies_changes():
    exercise = _make_exercise()
    exercise.update_settings(tolerance_deg=10.0, min_match_ratio=0.5)
    assert exercise.tolerance_deg == 10.0
    assert exercise.min_match_ratio == 0.5


# check that update_settings updates keystroke when flag is set
def test_exercise_update_settings_updates_keystroke_when_flagged():
    exercise = _make_exercise(keystroke="a")
    exercise.update_settings(keystroke="b", update_keystroke=True)
    assert exercise.keystroke == "b"


# check that update_settings ignores keystroke when flag is not set
def test_exercise_update_settings_ignores_keystroke_without_flag():
    exercise = _make_exercise(keystroke="a")
    exercise.update_settings(keystroke="b", update_keystroke=False)
    assert exercise.keystroke == "a"


# check that update_settings applies enabled changes
def test_exercise_update_settings_applies_enabled():
    exercise = _make_exercise()
    exercise.update_settings(enabled=False)
    assert exercise.enabled is False


# check that update_settings raises on an out-of-range value
def test_exercise_update_settings_raises_on_invalid_ratio():
    exercise = _make_exercise()
    with pytest.raises(ValueError, match="min_match_ratio"):
        exercise.update_settings(min_match_ratio=1.5)


# check that update_settings raises when keystroke is not a string
def test_exercise_update_settings_raises_on_non_string_keystroke():
    exercise = _make_exercise()
    with pytest.raises(ValueError, match="must be a string"):
        exercise.update_settings(keystroke=123, update_keystroke=True)


# check that update_settings raises when enabled is not a bool
def test_exercise_update_settings_raises_on_non_bool_enabled():
    exercise = _make_exercise()
    with pytest.raises(ValueError, match="must be a boolean"):
        exercise.update_settings(enabled=1)

# endregion

# region Exercise.set_selected_landmarks tests

# check that set_selected_landmarks works when no poses are recorded yet
def test_exercise_set_selected_landmarks_with_no_poses():
    exercise = Exercise(name="armUp", selected_landmarks=CONNECTED_PAIR)
    second_pair = DEFAULT_MATCH_CONNECTIONS[1]
    exercise.set_selected_landmarks(second_pair)
    assert exercise.selected_landmarks == second_pair


# check that set_selected_landmarks raises when poses exist and selection changes
def test_exercise_set_selected_landmarks_raises_when_poses_exist():
    exercise = _make_exercise(with_target=True)
    second_pair = DEFAULT_MATCH_CONNECTIONS[1]
    with pytest.raises(ValueError, match="recalibration"):
        exercise.set_selected_landmarks(second_pair)


# check that setting the same landmarks when poses exist is allowed
def test_exercise_set_selected_landmarks_same_value_is_noop():
    exercise = _make_exercise(with_target=True)
    exercise.set_selected_landmarks(CONNECTED_PAIR)
    assert exercise.selected_landmarks == CONNECTED_PAIR

# endregion

# region Exercise.to_dict and from_dict tests

# check that to_dict raises when no target pose is set
def test_exercise_to_dict_raises_without_target():
    exercise = Exercise(name="armUp", selected_landmarks=CONNECTED_PAIR)
    with pytest.raises(ValueError, match="no target pose"):
        exercise.to_dict()


# check that a round trip through to_dict and from_dict returns an equal exercise
def test_exercise_round_trips_through_dict():
    original = _make_exercise(with_target=True, with_start=True, keystroke="space")
    restored = Exercise.from_dict(original.to_dict())
    assert restored.name == original.name
    assert restored.keystroke == original.keystroke
    assert restored.tolerance_deg == original.tolerance_deg
    assert restored.min_match_ratio == original.min_match_ratio
    assert restored.enabled == original.enabled
    assert restored.target_pose.pose_name == original.target_pose.pose_name
    assert restored.start_pose.pose_name == original.start_pose.pose_name


# check that from_dict raises when name is missing
def test_exercise_from_dict_raises_on_empty_name():
    data = _make_exercise().to_dict()
    data["name"] = "   "
    with pytest.raises(ValueError, match="empty name"):
        Exercise.from_dict(data)


# check that from_dict raises when target_pose is None
def test_exercise_from_dict_raises_when_no_target_pose():
    data = _make_exercise().to_dict()
    data["target_pose"] = None
    with pytest.raises(ValueError, match="no target pose"):
        Exercise.from_dict(data)


# check that from_dict raises when enabled is not a bool
def test_exercise_from_dict_raises_on_invalid_enabled():
    data = _make_exercise().to_dict()
    data["enabled"] = 1
    with pytest.raises(ValueError, match="must be a boolean"):
        Exercise.from_dict(data)


# check that from_dict raises when keystroke is not a string
def test_exercise_from_dict_raises_on_invalid_keystroke():
    data = _make_exercise().to_dict()
    data["keystroke"] = 123
    with pytest.raises(ValueError, match="must be a string"):
        Exercise.from_dict(data)


# check that selected_landmarks round trips correctly
def test_exercise_from_dict_preserves_selected_landmarks():
    original = _make_exercise()
    restored = Exercise.from_dict(original.to_dict())
    assert restored.selected_landmarks == CONNECTED_PAIR


# check that from_dict raises when exercise name is not a string
def test_exercise_from_dict_raises_on_non_string_name():
    data = _make_exercise().to_dict()
    data["name"] = 123
    with pytest.raises(ValueError, match="must be a string"):
        Exercise.from_dict(data)

# endregion