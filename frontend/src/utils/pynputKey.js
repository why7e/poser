export function toPynputKey(event) {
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
}

export function formatKeyDisplay(keystroke) {
  return keystroke || "";
}
