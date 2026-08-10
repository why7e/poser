/**
 * toPynputKey: translates a browser KeyboardEvent into a pynput-compatible key 
 * name, so key bindings captured in the UI can be sent to (and matched against)
 * the backend
 * @param {KeyboardEvent} event
 * @returns {string|null} the pynput key name, or null if the key isn't
 *   supported
 */
export const toPynputKey = (event) => {
  // Special/named keys that don't map 1:1 onto pynput's naming
  const keyMap = {
    " ": "space",
    Enter: "enter",
    Escape: "esc",
    Backspace: "backspace",
    Tab: "tab",
    Delete: "delete",
    Shift: "shift",
    Control: "ctrl",
    Alt: "alt",
    Meta: "cmd",
    ArrowUp: "up",
    ArrowDown: "down",
    ArrowLeft: "left",
    ArrowRight: "right",
    CapsLock: "caps_lock",
    Home: "home",
    End: "end",
    PageUp: "page_up",
    PageDown: "page_down",
    Insert: "insert",
  };

  if (keyMap[event.key]) {
    return keyMap[event.key];
  }

  if (event.key.length === 1) {
    return event.key.toLowerCase();
  }

  return null;
};

/**
 * formatKeyDisplay: formats a stored keystroke value for display in the UI
 * @param {string|null|undefined} keystroke
 * @returns {string} the keystroke, or an empty string if unset.
 */
export const formatKeyDisplay = (keystroke) => {
  return keystroke || "";
};