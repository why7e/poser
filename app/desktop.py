"""Native desktop controls exposed to the webview frontend."""

from __future__ import annotations

from typing import Any, Protocol


class _DesktopWindow(Protocol):
    on_top: bool
    native: Any
    gui: Any


class DesktopApi:
    """Small, testable bridge between JavaScript and the pywebview window."""

    def __init__(self) -> None:
        self._window: _DesktopWindow | None = None
        self._on_top = False

    def attach_window(self, window: _DesktopWindow) -> None:
        self._window = window
        self._on_top = bool(window.on_top)

    def get_window_on_top(self) -> bool:
        self._require_window()
        return self._on_top

    def set_window_on_top(self, enabled: bool) -> bool:
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a boolean")

        window = self._require_window()
        native_window = getattr(window, "native", None)
        gui = getattr(window, "gui", None)

        if self._is_winforms_window(window, native_window):
            self._set_winforms_on_top(gui, native_window, enabled)
        else:
            # Cocoa, GTK, and Qt marshal this property change to their GUI
            # threads in pywebview's platform implementations.
            window.on_top = enabled

        self._on_top = enabled
        return self._on_top

    @staticmethod
    def _is_winforms_window(window: _DesktopWindow, native_window: Any) -> bool:
        gui_name = getattr(getattr(window, "gui", None), "__name__", "")
        native_module = (
            type(native_window).__module__ if native_window is not None else ""
        )
        return gui_name == "webview.platforms.winforms" or native_module == (
            "webview.platforms.winforms"
        )

    @staticmethod
    def _set_winforms_on_top(gui: Any, native_window: Any, enabled: bool) -> None:
        def apply() -> None:
            native_window.TopMost = enabled

        if native_window.InvokeRequired:
            # pywebview's WinForms backend currently writes TopMost directly
            # from the calling thread. JavaScript API calls run on a worker
            # thread, so explicitly use the same UI-thread dispatch mechanism
            # as pywebview's other window operations.
            native_window.Invoke(gui.Func[gui.Type](apply))
        else:
            apply()

    def _require_window(self) -> _DesktopWindow:
        if self._window is None:
            raise RuntimeError("The desktop window has not been created yet")
        return self._window
