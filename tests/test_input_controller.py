from app.input_controller import _parse_key, InputController
from pynput.keyboard import Key
from app.pose_matcher import MatchResult
from unittest.mock import patch

# NOTE: comments in CAPITAL LETTERS describe the frame state being simulated
# (e.g. pose detected, no pose, active key from previous frame). 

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
        pose = MatchResult(
            name="test_pose",
            keystroke=None,
            matched=True,
            score=1.0,
            mean_error_deg=0.0,
            max_error_deg=0.0,
            compared=10,
        )

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # check no key is pressed and no key is released
        mock_keyboard.return_value.press.assert_not_called()
        mock_keyboard.return_value.release.assert_not_called()


# check that update correctly presses a new key when there is no active key
def test_correct_update_when_key_press_after_no_active_key():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = MatchResult(
            name="test_pose",
            keystroke="w",
            matched=True,
            score=1.0,
            mean_error_deg=0.0,
            max_error_deg=0.0,
            compared=10,
        )

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # check correct key is pressed and no key is released
        mock_keyboard.return_value.press.assert_called_once_with("w")
        mock_keyboard.return_value.release.assert_not_called()

# check that update correctly presses a new key when there is an active key and releases the previous key
def test_correct_update_when_key_press_after_existing_active_key():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = MatchResult(
            name="test_pose",
            keystroke="w",
            matched=True,
            score=1.0,
            mean_error_deg=0.0,
            max_error_deg=0.0,
            compared=10,
        )
        pose_2 = MatchResult(
            name="test_pose_2",
            keystroke="a",
            matched=True,
            score=1.0,
            mean_error_deg=0.0,
            max_error_deg=0.0,
            compared=10,
        )

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # DIFFERENT POSE FOUND ON NEW FRAME, AND A CURRENT POSE IS DETECTED ON PREVIOUS FRAME
        controller.update(pose_2)

        # check correct key is pressed and correct key is released
        assert mock_keyboard.return_value.press.call_count == 2
        mock_keyboard.return_value.release.assert_called_once_with("w")
        mock_keyboard.return_value.press.assert_called_with("a")

# check that update correctly releases the active key when no pose is inputted
def test_correct_update_when_no_key_after_existing_active_key():
    with patch("app.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = MatchResult(
            name="test_pose",
            keystroke="w",
            matched=True,
            score=1.0,
            mean_error_deg=0.0,
            max_error_deg=0.0,
            compared=10,
        )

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
        pose = MatchResult(
            name="test_pose",
            keystroke="w",
            matched=True,
            score=1.0,
            mean_error_deg=0.0,
            max_error_deg=0.0,
            compared=10,
        )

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
        pose = MatchResult(
            name="test_pose",
            keystroke="w",
            matched=True,
            score=1.0,
            mean_error_deg=0.0,
            max_error_deg=0.0,
            compared=10,
        )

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