"""
Allow ``python -m app`` to launch the application.
"""

from __future__ import annotations
import socket
import threading
import time
from typing import Any

import uvicorn
import webview

from .desktop import main

HOST = "127.0.0.1"
PORT = 8000


class DesktopApi:
    """Expose native window controls to the webview frontend."""

    def __init__(self) -> None:
        self._window: Any = None
        self._on_top = False

    def attach_window(self, window: Any) -> None:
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
        gui_name = getattr(gui, "__name__", "")
        native_module = (
            type(native_window).__module__ if native_window is not None else ""
        )
        uses_winforms = gui_name == "webview.platforms.winforms" or (
            native_module == "webview.platforms.winforms"
        )

        if uses_winforms:

            def apply() -> None:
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
        if self._window is None:
            raise RuntimeError("The desktop window has not been created yet")
        return self._window


# Start FastAPI in a background thread to avoid blockage with webview
def start_server() -> None:
    uvicorn.run(
        app,
        host=HOST,
        port=PORT,
        log_level="warning",
    )

server_thread = threading.Thread(target=start_server, daemon=True)
server_thread.start()

# Wait until server is ready before opening PyWebView window
while True:
    try:
        with socket.create_connection((HOST, PORT), timeout=0.1):
            break
    except OSError:
        time.sleep(0.1)

# Enable file downloads
webview.settings['ALLOW_DOWNLOADS'] = True

# Create PyWebView window and point it at the browser created with React App.
# This is on the main thread ie. when user closes the window, this returns and
# server thread dies too.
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
main()
