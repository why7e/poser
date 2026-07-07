"""
Desktop entry point: run the FastAPI server and show it in a native window.

Exposed as :func:`main` so it can be launched three ways with identical
behaviour: ``python -m app`` (via ``__main__``), ``python run_app.py``, and the
PyInstaller-built executable (which also targets ``run_app.py``).
"""

from __future__ import annotations

import os
import platform
import socket
import threading
import time

# pywebview's Windows EdgeChromium renderer is hosted by the WinForms backend,
# which imports pythonnet/clr. Configure pythonnet before webview can import it;
# setting this after a failed clr import can leave pythonnet half-initialized in
# frozen builds.
if platform.system() == "Windows":
    os.environ.setdefault("PYWEBVIEW_GUI", "edgechromium")
    os.environ.setdefault("PYTHONNET_RUNTIME", "coreclr")

import uvicorn
import webview

HOST = "127.0.0.1"
PORT = 8000


def _run_server() -> None:
    from .server import app

    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")


def _wait_for_server(timeout: float = 30.0) -> None:
    """Block until the server accepts connections, or give up after ``timeout``."""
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
    threading.Thread(target=_run_server, daemon=True).start()
    _wait_for_server()

    webview.create_window(
        title="Pose Preview",
        url=f"http://{HOST}:{PORT}",
        width=1200,
        height=800,
        resizable=True,
    )
    gui = "edgechromium" if platform.system() == "Windows" else None
    webview.start(gui=gui)


if __name__ == "__main__":
    main()
