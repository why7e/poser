"""
Allow ``python -m app`` to launch the application.
"""

from __future__ import annotations
import threading
import uvicorn
import webview
from .server import app
import time

# Start FastAPI in a background thread to avoid blockage with webview
def start_server() -> None:
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        log_level="warning",
    )

server_thread = threading.Thread(target=start_server, daemon=True)
server_thread.start()

time.sleep(1)

# Create PyWebView window nad point it at the browser created with React App
# This is on the main thread ie. when user closes the window, this returns and server thread dies too
webview.create_window(
    title="Pose Preview",
    url="http://127.0.0.1:8000",
    width=1200,
    height=750,
    resizable=True,
)

webview.start()