from app.input_controller import _parse_key, InputController
from pynput.keyboard import Key
from app.pose_matcher import MatchResult
from unittest.mock import patch, call

# NOTE: comments in CAPITAL LETTERS describe the frame state being simulated
# (e.g. pose detected, no pose, active key from previous frame). 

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

# region _parse_key tests

# check that _parse_key correctly converts single characters to respective key inputs
def test_parse_key_single_character():
    assert _parse_key("w") == "w"
    assert _parse_key("a") == "a"
    assert _parse_key("s") == "s"
    assert _parse_key("d") == "d"
    assert _parse_key("1") == "1"
    assert _parse_key("!") == "!"

# check that a literal space character is treated as its own key, not converted to Key.space
# this input path shouldn't be reachable via the frontend, but is here as a defensive test
def test_parse_key_literal_space():
    assert _parse_key(" ") == " "

# check that _parse_key correctly converts special keys to respective key inputs
def test_parse_key_special_key():
    assert _parse_key("enter") == Key.enter
    assert _parse_key("space") == Key.space
    assert _parse_key("shift") == Key.shift
    assert _parse_key("ctrl") == Key.ctrl

# check that _parse_key returns None for invalid keys
def test_parse_key_invalid_key():
    assert _parse_key("invalid_key") is None
    assert _parse_key("123") is None
    assert _parse_key("") is None
# endregion

# region active_keystroke tests

# check that active_keystroke returns None when no key is active
def test_active_keystroke_when_none():
    controller = InputController()
    assert controller.active_keystroke is None

# check that active_keystroke returns the correct string for a single character key
def test_active_keystroke_with_character():
    controller = InputController()
    controller._active_key = "w"
    assert controller.active_keystroke == "w"

# check that active_keystroke returns the correct string for a special key
def test_active_keystroke_with_special_key():
    controller = InputController()
    controller._active_key = Key.enter
    assert controller.active_keystroke == "enter"
# endregion

# region update tests

# check that update does nothing when there is no pose and no active key
def test_no_update_when_no_pose_detected():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()

        # NO POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(None)

        # check no key is pressed and no key is released
        mock_keyboard.return_value.press.assert_not_called()
        mock_keyboard.return_value.release.assert_not_called()

# check that pose with no bound key does not press or release anything
def test_no_update_when_pose_with_no_active_key_detected():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result(None)

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # check no key is pressed and no key is released
        mock_keyboard.return_value.press.assert_not_called()
        mock_keyboard.return_value.release.assert_not_called()


# check that update correctly presses a new key when there is no active key
def test_correct_update_when_key_press_after_no_active_key():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # check correct key is pressed and no key is released
        mock_keyboard.return_value.press.assert_called_once_with("w")
        mock_keyboard.return_value.release.assert_not_called()

# check that update correctly does not release the active key when a new pose is detected immediately after the previous pose (debounce)
def test_no_press_when_new_pose_immediately_after_active_key():
    with patch("app.input_controller.Controller") as mock_keyboard, \
         patch("app.input_controller.time.monotonic") as mock_time:
        mock_time.return_value = 0.0
        controller = InputController()
        pose = _make_match_result("w")
        pose_2 = _make_match_result("a", name="test_pose_2")

        controller.update(pose)

        mock_time.return_value = 0.05
        controller.update(pose_2)

        mock_keyboard.return_value.press.assert_called_once_with("w")
        mock_keyboard.return_value.release.assert_called_once_with("w")
        assert controller.active_keystroke is None

# check that update correctly releases the active key when a new pose is detected after the previous pose after a certain time (debounce)
def test_release_when_new_pose_after_debounce_window():
    with patch("app.input_controller.Controller") as mock_keyboard, \
         patch("app.input_controller.time.monotonic") as mock_time:
        mock_time.return_value = 0.0
        controller = InputController()
        pose = _make_match_result("w")
        pose_2 = _make_match_result("a", name="test_pose_2")

        controller.update(pose)

        mock_time.return_value = 1.0
        controller.update(pose_2)

        assert mock_keyboard.return_value.press.call_args_list == [call("w"), call("a")]
        mock_keyboard.return_value.release.assert_called_once_with("w")

# check that update correctly releases the active key when no pose is inputted
def test_correct_update_when_no_key_after_existing_active_key():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)
 
        # NO POSE FOUND ON NEW FRAME, AND A CURRENT POSE IS DETECTED ON PREVIOUS FRAME
        controller.update(None)

        # check correct key is released
        # check only one key press occured, which happened on the previous frame
        mock_keyboard.return_value.release.assert_called_once_with("w")
        assert mock_keyboard.return_value.press.call_count == 1



# check that update correctly does nothing when the new key is the same as current active key
def test_no_update_when_new_key_same_as_active_key():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # POSE FOUND ON NEW FRAME, AND CURRENT POSE ON PREVIOUS FRAME IS THE SAME
        controller.update(pose)

        # check that key is not release, and that the "w" key is only pressed once
        mock_keyboard.return_value.release.assert_not_called()
        mock_keyboard.return_value.press.assert_called_once_with("w")
# endregion

# region release_all test

# check that release_all successfully releases keys
def test_correctly_release_all_with_active_pose():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # RELEASE ALL KEYS
        controller.release_all()

        # check that active key is released
        mock_keyboard.return_value.release.assert_called_once_with("w")

# check that release_all does not release keys with no active key
def test_correctly_release_all_with_no_active_pose():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()

        # RELEASE ALL KEYS
        controller.release_all()

        # check that no key was released
        mock_keyboard.return_value.release.assert_not_called()