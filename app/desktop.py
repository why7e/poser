"""
Desktop entry point: run the FastAPI server and show it in a native window.

Exposed as :func:`main` so it can be launched three ways with identical
behaviour: ``python -m app`` (via ``__main__``), ``python run_app.py``, and the
PyInstaller-built executable (which also targets ``run_app.py``).
"""

from __future__ import annotations

import os
import platform
import queue
import socket
import threading
import time

if platform.system() == "Windows":
    os.environ.setdefault("QT_API", "pyqt6")

import uvicorn

HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def _run_server(error_queue: queue.Queue[BaseException], port: int) -> None:
    try:
        from .server import app

        uvicorn.run(app, host=HOST, port=port, log_level="warning")
    except BaseException as exc:
        error_queue.put(exc)


def _find_available_port(start: int = DEFAULT_PORT, attempts: int = 50) -> int:
    for port in range(start, start + attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.bind((HOST, port))
        except OSError:
            continue
        return port

    raise RuntimeError(
        f"Could not find an available local port from {start} to "
        f"{start + attempts - 1}. Close another Poser/app server and try again."
    )


def _raise_server_error(exc: BaseException) -> None:
    if isinstance(exc, SystemExit):
        raise RuntimeError(f"Server process exited while starting: {exc}") from exc
    raise RuntimeError("Server failed while starting. See the original error above.") from exc


def _wait_for_server(
    error_queue: queue.Queue[BaseException],
    port: int,
    timeout: float = 30.0,
) -> None:
    """Block until the server accepts connections, or give up after ``timeout``."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            exc = error_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            _raise_server_error(exc)

        try:
            with socket.create_connection((HOST, port), timeout=0.1):
                return
        except OSError:
            time.sleep(0.1)

    try:
        exc = error_queue.get_nowait()
    except queue.Empty:
        pass
    else:
        _raise_server_error(exc)

    raise RuntimeError(f"Server did not start on {HOST}:{port} within {timeout}s")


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
    port = _find_available_port()

    # FastAPI runs in a daemon thread so it dies with the process when the
    # window (on the main thread) is closed.
    error_queue: queue.Queue[BaseException] = queue.Queue()
    threading.Thread(target=_run_server, args=(error_queue, port), daemon=True).start()
    _wait_for_server(error_queue, port)

    _show_window(f"http://{HOST}:{port}")


if __name__ == "__main__":
    main()
