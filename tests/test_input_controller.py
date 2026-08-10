from app.services.input_controller import _parse_key, InputController
from pynput.keyboard import Key
from app.pose.pose_matcher import MatchResult
from unittest.mock import patch, call
import pytest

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

# freeze the clock for every test so timing-dependent paths are deterministic
# tests that care about the debounce window take frozen_clock and move it themselves
@pytest.fixture(autouse=True)
def frozen_clock():
    with patch("app.services.input_controller.time.monotonic") as mock_time:
        mock_time.return_value = 0.0
        yield mock_time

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
    controller._active_keystroke = "w"
    assert controller.active_keystroke == "w"

# check that active_keystroke returns the correct string for a special key
def test_active_keystroke_with_special_key():
    controller = InputController()
    controller._active_key = Key.enter
    controller._active_keystroke = "enter"
    assert controller.active_keystroke == "enter"
# endregion

# region update tests

# check that update does nothing when there is no pose and no active key
def test_no_update_when_no_pose_detected():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()

        # NO POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(None)

        # check no key is pressed and no key is released
        mock_keyboard.return_value.press.assert_not_called()
        mock_keyboard.return_value.release.assert_not_called()

# check that pose with no bound key does not press or release anything
def test_no_update_when_pose_with_no_active_key_detected():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result(None)

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # check no key is pressed and no key is released
        mock_keyboard.return_value.press.assert_not_called()
        mock_keyboard.return_value.release.assert_not_called()

        # check no phantom active key was stored
        assert controller.active_keystroke is None

# check that update correctly presses a new key when there is no active key
def test_correct_update_when_key_press_after_no_active_key():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        assert controller.active_keystroke is None

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # check correct key is pressed and no key is released
        mock_keyboard.return_value.press.assert_called_once_with("w")
        mock_keyboard.return_value.release.assert_not_called()

        # check the pressed key is now the active key
        assert controller.active_keystroke == "w"

# check that update releases the active key but does not press the new one when a
# new pose is detected inside the debounce window
def test_no_press_when_new_pose_immediately_after_active_key(frozen_clock):
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")
        pose_2 = _make_match_result("a", name="test_pose_2")

        controller.update(pose)

        # NEW POSE ARRIVES BEFORE THE DEBOUNCE WINDOW HAS ELAPSED
        frozen_clock.return_value = 0.05
        controller.update(pose_2)

        mock_keyboard.return_value.press.assert_called_once_with("w")
        mock_keyboard.return_value.release.assert_called_once_with("w")
        assert controller.active_keystroke is None

# check that update correctly releases the active key and presses the new one when a
# new pose is detected after the debounce window has elapsed
def test_release_when_new_pose_after_debounce_window(frozen_clock):
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")
        pose_2 = _make_match_result("a", name="test_pose_2")

        controller.update(pose)

        # NEW POSE ARRIVES AFTER THE DEBOUNCE WINDOW HAS ELAPSED
        frozen_clock.return_value = 1.0
        controller.update(pose_2)

        assert mock_keyboard.return_value.press.call_args_list == [call("w"), call("a")]
        mock_keyboard.return_value.release.assert_called_once_with("w")

        # check the new key took over as the active key
        assert controller.active_keystroke == "a"

# check that update correctly releases the active key when no pose is inputted
def test_correct_update_when_no_key_after_existing_active_key():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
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

        # check the controller no longer thinks a key is held
        assert controller.active_keystroke is None

# check that update correctly does nothing when the new key is the same as current active key
def test_no_update_when_new_key_same_as_active_key():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # POSE FOUND ON NEW FRAME, AND CURRENT POSE ON PREVIOUS FRAME IS THE SAME
        controller.update(pose)

        # check that key is not release, and that the "w" key is only pressed once
        mock_keyboard.return_value.release.assert_not_called()
        mock_keyboard.return_value.press.assert_called_once_with("w")

        # check the key is still held
        assert controller.active_keystroke == "w"

# check that a pose bound to a keystroke _parse_key cannot resolve is ignored
def test_no_update_when_pose_with_unparseable_key():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("invalid_key")

        # POSE FOUND ON NEW FRAME, BUT ITS KEYSTROKE IS NOT A REAL KEY
        controller.update(pose)

        mock_keyboard.return_value.press.assert_not_called()
        mock_keyboard.return_value.release.assert_not_called()
        assert controller.active_keystroke is None

# check that update presses the parsed special key rather than the raw string
def test_correct_update_with_special_key():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("space")

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        mock_keyboard.return_value.press.assert_called_once_with(Key.space)
        assert controller.active_keystroke == "space"
# endregion

# region release_all test

# check that release_all successfully releases keys
def test_correctly_release_all_with_active_pose():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        # POSE FOUND ON NEW FRAME, AND NO CURRENT POSE
        controller.update(pose)

        # RELEASE ALL KEYS
        controller.release_all()

        # check that active key is released
        mock_keyboard.return_value.release.assert_called_once_with("w")

        # check state is cleared, otherwise the next update thinks a key is still held
        assert controller.active_keystroke is None

# check that release_all does not release keys with no active key
def test_correctly_release_all_with_no_active_pose():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()

        # RELEASE ALL KEYS
        controller.release_all()

        # check that no key was released
        mock_keyboard.return_value.release.assert_not_called()

# check that calling release_all twice does not release a second time
def test_release_all_is_idempotent():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        controller.update(pose)

        controller.release_all()
        controller.release_all()

        mock_keyboard.return_value.release.assert_called_once_with("w")
        assert controller.active_keystroke is None

# endregion

# region tap tests

# check that tap fires immediately when the debounce window is open
def test_tap_fires_immediately_when_debounce_open():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()

        controller.tap("w")

        mock_keyboard.return_value.press.assert_called_once_with("w")
        mock_keyboard.return_value.release.assert_called_once_with("w")

# check that tap is deferred when inside the debounce window, then fires on the next update
def test_tap_deferred_inside_debounce_window(frozen_clock):
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        controller.update(pose)

        # TAP ARRIVES BEFORE THE DEBOUNCE WINDOW HAS ELAPSED
        frozen_clock.return_value = 0.05
        controller.tap("a")

        mock_keyboard.return_value.press.assert_called_once_with("w")

        # DEBOUNCE WINDOW ELAPSES, NEXT UPDATE SHOULD FLUSH THE PENDING TAP
        frozen_clock.return_value = 1.0
        controller.update(pose)

        assert mock_keyboard.return_value.press.call_args_list == [call("w"), call("a")]
        assert mock_keyboard.return_value.release.call_args_list == [call("a")]

# check that tapping the currently held key is a no-op
def test_tap_held_key_is_noop():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        controller.update(pose)
        controller.tap("w")

        # only the original hold press, no tap press+release
        mock_keyboard.return_value.press.assert_called_once_with("w")
        mock_keyboard.return_value.release.assert_not_called()

# check that a newer tap replaces a pending one
def test_newer_tap_replaces_pending_tap(frozen_clock):
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()
        pose = _make_match_result("w")

        controller.update(pose)

        # TWO TAPS ARRIVE BEFORE THE DEBOUNCE WINDOW HAS ELAPSED
        frozen_clock.return_value = 0.05
        controller.tap("a")
        controller.tap("s")

        # DEBOUNCE WINDOW ELAPSES
        frozen_clock.return_value = 1.0
        controller.update(pose)

        # only "s" should have fired, not "a"
        taps = [c for c in mock_keyboard.return_value.press.call_args_list if c == call("a") or c == call("s")]
        assert call("a") not in taps
        assert call("s") in taps

# check that tap with None is a no-op
def test_tap_none_is_noop():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()

        controller.tap(None)

        mock_keyboard.return_value.press.assert_not_called()
        mock_keyboard.return_value.release.assert_not_called()

# check that tap with an unrecognised keystroke is a no-op
def test_tap_invalid_key_is_noop():
    with patch("app.services.input_controller.Controller") as mock_keyboard:
        controller = InputController()

        controller.tap("invalid_key")

        mock_keyboard.return_value.press.assert_not_called()
        mock_keyboard.return_value.release.assert_not_called()

# endregion
