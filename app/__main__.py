"""
Allow ``python -m app`` to launch the application.
"""

from __future__ import annotations
import threading
import uvicorn
import webview
import time
import socket

from .server import app

HOST = "127.0.0.1"
PORT = 8000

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
# Create PyWebView window and point it at the browser created with React App
# This is on the main thread ie. when user closes the window, this returns and server thread dies too
webview.create_window(
    title="Pose Preview",
    url=f"http://{HOST}:{PORT}",
    width=1200,
    height=800,
    resizable=True,
)

webview.start()
