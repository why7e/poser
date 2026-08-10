"""Desktop entry point: run the FastAPI server and show it in a native window.

Exposed as :func:`main` so it can be launched three ways with identical
behaviour: ``python -m app`` (via ``__main__``), ``python run_app.py``, and the
PyInstaller-built executable (which also targets ``run_app.py``).
"""

from __future__ import annotations

import socket
import threading
import time
from typing import Any

import uvicorn
import webview

HOST = "127.0.0.1"
PORT = 8000


class DesktopApi:
    """Expose native window controls to the webview frontend."""

    def __init__(self) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Returns:
            None.

        """
        self._window: Any = None
        self._on_top = False

    def attach_window(self, window: Any) -> None:
        """Attach window.

        Args:
            window: Window (Any).

        Returns:
            None.

        """
        self._window = window
        self._on_top = bool(window.on_top)

    def get_window_on_top(self) -> bool:
        """Return window on top.

        Returns:
            bool.

        """
        self._require_window()
        return self._on_top

    def set_window_on_top(self, enabled: bool) -> bool:
        """Set window on top.

        Args:
            enabled: Desired enabled state (bool).

        Returns:
            bool.

        """
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a boolean")

        window = self._require_window()
        native_window = getattr(window, "native", None)
        gui = getattr(window, "gui", None)
        gui_name = getattr(gui, "__name__", "")
        native_module = (
            type(native_window).__module__ if native_window is not None else ""
        )
        uses_winforms = gui_name == "webview.platforms.winforms" or (
            native_module == "webview.platforms.winforms"
        )

        if uses_winforms:

            def apply() -> None:
                """Apply the requested topmost state on the native UI thread.

                Returns:
                    None.

                """
                native_window.TopMost = enabled

            # JavaScript API calls run on a worker thread. WinForms window
            # properties must be changed on the native UI thread.
            if native_window.InvokeRequired:
                native_window.Invoke(gui.Func[gui.Type](apply))
            else:
                apply()
        else:
            window.on_top = enabled

        self._on_top = enabled
        return self._on_top

    def _require_window(self) -> Any:
        """Return the attached native window or raises if setup has not completed.

        Returns:
            Any.

        """
        if self._window is None:
            raise RuntimeError("The desktop window has not been created yet")
        return self._window


def _run_server() -> None:
    """Run server.

    Returns:
        None.

    """
    from .api.server import app

    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")


def _wait_for_server(timeout: float = 30.0) -> None:
    """Block until the server accepts connections, or give up after ``timeout``.

    Args:
        timeout: Maximum wait duration in seconds (float).

    Returns:
        None.

    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((HOST, PORT), timeout=0.1):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"Server did not start on {HOST}:{PORT} within {timeout}s")


def main() -> None:
    # FastAPI runs in a daemon thread so it dies with the process when the
    # window (on the main thread) is closed.
    """Start the API thread, create the desktop window, and run the native UI event loop.

    Returns:
        None.

    """
    threading.Thread(target=_run_server, daemon=True).start()
    _wait_for_server()

    # Allow the session report to be saved from the packaged window.
    webview.settings["ALLOW_DOWNLOADS"] = True
    desktop_api = DesktopApi()
    window = webview.create_window(
        title="Pose Preview",
        url=f"http://{HOST}:{PORT}",
        js_api=desktop_api,
        width=1200,
        height=800,
        resizable=True,
    )
    desktop_api.attach_window(window)
    webview.start()


if __name__ == "__main__":
    main()
