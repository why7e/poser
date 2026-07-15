from __future__ import annotations

import math
import time

from pynput.keyboard import Controller, Key

from .config import InputConfig
from .pose_matcher import MatchResult

def _parse_key(keystroke: str) -> str | Key | None:
    # Single characters can be passed to pynput directly
    if len(keystroke) == 1:
        return keystroke

    # Longer strings are assumed to be named special keys (e.g. "space", "enter")
    # getattr returns None if the name doesn't exist on Key, instead of raising
    return getattr(Key, keystroke, None)

class InputController:
    """
    Holds a single key down while a pose is matched, releases it when it isn't.

    New presses are debounced: after a key is pressed, another press within
    ``InputConfig.debounce_seconds`` is deferred until the window has elapsed.
    Releases are never debounced, so keys can't get stuck.

    Call update() once per frame with the best MatchResult (or None).
    Call release_all() on shutdown to avoid stuck keys.
    """
    def __init__(self, config: InputConfig | None = None) -> None:
        self._config = config or InputConfig()

        # pynput controller that handles the actual keypress simulation
        self._keyboard = Controller()

        # The key currently being held down, or None if nothing is active
        self._active_key: str | Key | None = None

        # Time of the last press
        self._last_press_time: float = -math.inf

    @property
    def active_keystroke(self) -> str | None:
        """The keystroke string currently being held, or None."""
        if self._active_key is None:
            return None
        if isinstance(self._active_key, Key):
            # Key enum values have a .name attribute that returns string name
            return self._active_key.name
        
        # Already a plain character string, return as-is
        return self._active_key

    def update(self, result: MatchResult | None) -> None:
        """
        Call once per frame with the best matched pose result, or None.

        Releases the previously held key if the keystroke changed,
        then presses the new one. No-ops if the keystroke is unchanged.
        """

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

        if new_key is None:
            return

        # Debounce: leave the key unpressed while the window is still open.
        # update() runs every frame, so the press happens once it elapses.
        now = time.monotonic()
        if now - self._last_press_time < self._config.debounce_seconds:
            return

        self._active_key = new_key
        self._last_press_time = now
        self._keyboard.press(new_key)

    # Release all keys and reset the active key to None
    def release_all(self) -> None:
        self.update(None)