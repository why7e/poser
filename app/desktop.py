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

if platform.system() == "Windows":
    os.environ.setdefault("QT_API", "pyqt6")

import uvicorn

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


def _show_window(url: str) -> None:
    if platform.system() == "Windows":
        from qtpy.QtCore import QUrl
        from qtpy.QtWebEngineWidgets import QWebEngineView
        from qtpy.QtWidgets import QApplication, QMainWindow

        app = QApplication([])
        window = QMainWindow()
        window.setWindowTitle("Pose Preview")
        window.resize(1200, 800)

        view = QWebEngineView()
        view.setUrl(QUrl(url))
        window.setCentralWidget(view)
        window.show()

        app.exec()
        return

    import webview

    webview.create_window(
        title="Pose Preview",
        url=url,
        width=1200,
        height=800,
        resizable=True,
    )
    webview.start()


def main() -> None:
    # FastAPI runs in a daemon thread so it dies with the process when the
    # window (on the main thread) is closed.
    threading.Thread(target=_run_server, daemon=True).start()
    _wait_for_server()

    _show_window(f"http://{HOST}:{PORT}")


if __name__ == "__main__":
    main()
