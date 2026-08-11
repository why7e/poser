from __future__ import annotations

import math
import time

from pynput.keyboard import Controller, Key

from ..config import InputConfig
from ..pose.pose_matcher import MatchResult


def _parse_key(keystroke: str) -> str | Key | None:
    # Single characters can be passed to pynput directly
    """Parse key.

    Args:
        keystroke: Keystroke (str).

    Returns:
        str | Key | None.

    """
    if len(keystroke) == 1:
        return keystroke

    # Longer strings are assumed to be named special keys (e.g. "space", "enter")
    # getattr returns None if the name doesn't exist on Key, instead of raising
    return getattr(Key, keystroke, None)


class InputController:
    """Convert matched poses into debounced keyboard input.

    Hold a key while a pose is matched and send one-shot taps for completed pose
    sequences.

    New presses are debounced: after a key is pressed, another press within
    ``InputConfig.debounce_seconds`` is deferred until the window has elapsed.
    Taps and holds share one press rate limit. Releases are never debounced, so
    keys can't get stuck.

    Call update() once per frame with the best held MatchResult (or None), and
    tap() whenever a sequence completes. Call release_all() on shutdown to avoid
    stuck keys.
    """

    def __init__(
        self,
        config: InputConfig | None = None,
        *,
        keyboard: Controller | None = None,
    ) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            config: Configuration controlling this operation (InputConfig | None).
            keyboard: Keyboard (Controller | None).

        Returns:
            None.

        """
        self._config = config or InputConfig()

        # pynput controller that handles the actual keypress simulation.
        # Injectable so tests can pass a fake instead of driving a real keyboard.
        self._keyboard = keyboard or Controller()

        # The key currently being held down, or None if nothing is active
        self._active_key: str | Key | None = None
        self._active_keystroke: str | None = None

        # A one-shot tap deferred by the debounce window, executed once it opens,
        # or None if none is pending. A newer tap replaces an older pending one.
        self._pending_tap: str | Key | None = None

        # Time of the last press (hold or tap)
        self._last_press_time: float = -math.inf

    @property
    def active_keystroke(self) -> str | None:
        """The keystroke string currently being held, or None.

        Returns:
            str | None.

        """
        return self._active_keystroke

    def tap(self, keystroke: str | None) -> None:
        """Fire a one-shot press+release, e.g. when a pose sequence completes.

        Executed immediately if the debounce window is open, otherwise deferred
        and flushed by the next update() once the window elapses (so a rep
        landing inside the window is delayed, never dropped). ``None`` or an
        unrecognised keystroke is a no-op.

        Args:
            keystroke: Keystroke (str | None).

        Returns:
            None.

        """
        key = _parse_key(keystroke) if keystroke is not None else None
        if key is None:
            return
        # A newer tap supersedes any still-pending one; reps are far slower than
        # the debounce window, so at most one can ever be usefully queued.
        self._pending_tap = key
        self._flush_tap()

    def _flush_tap(self) -> None:
        """Execute the pending tap if one is queued and debounce allows.

        Returns:
            None.

        """
        if self._pending_tap is None:
            return
        # Never tap a key we're physically holding: the release would lift it
        # while update() still believes it is held, desyncing the two.
        if self._pending_tap == self._active_key:
            self._pending_tap = None
            return
        now = time.monotonic()
        if now - self._last_press_time < self._config.debounce_seconds:
            return  # still within the window; keep it pending for a later frame

        key = self._pending_tap
        self._pending_tap = None
        self._last_press_time = now
        self._keyboard.press(key)
        self._keyboard.release(key)

    def update(self, result: MatchResult | None) -> None:
        """Call once per frame with the best matched pose result, or None.

        Flushes any deferred tap first (rep completions take priority over hold
        transitions), then releases the previously held key if the keystroke
        changed and presses the new one. No-ops if the keystroke is unchanged.

        Args:
            result: Current pose-estimation or match result (MatchResult | None).

        Returns:
            None.

        """
        # A tap deferred by an earlier frame's debounce may be due now.
        self._flush_tap()

        # Grab the keystroke string from the result, or None if no result
        keystroke = result.keystroke if result is not None else None

        # Convert string into a pynput Key or character, or None if no keystroke
        new_key = _parse_key(keystroke) if keystroke is not None else None

        # If the new key is the same as the currently active key, do nothing and return early
        if new_key == self._active_key:
            return

        # If the active key is not None, release it before pressing the new key
        if self._active_key is not None:
            self._keyboard.release(self._active_key)
            self._active_key = None
            self._active_keystroke = None

        if new_key is None:
            return

        # Debounce: leave the key unpressed while the window is still open.
        # update() runs every frame, so the press happens once it elapses.
        now = time.monotonic()
        if now - self._last_press_time < self._config.debounce_seconds:
            return

        self._active_key = new_key
        self._active_keystroke = keystroke
        self._last_press_time = now
        self._keyboard.press(new_key)

    # Release the held key and drop any pending tap. Reset to a clean state.
    def release_all(self) -> None:
        """Release all.

        Returns:
            None.

        """
        self._pending_tap = None
        self._last_press_time = -math.inf
        self.update(None)
