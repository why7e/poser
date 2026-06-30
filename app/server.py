from __future__ import annotations
import threading
import time
from collections import deque
import os, signal

import cv2
from fastapi import FastAPI, BackgroundTasks
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from .config import AppConfig
from .pipeline import PosePipeline
from .renderer import SkeletonRenderer

from pathlib import Path
from .pose_matcher import PoseMatcher
from .input_controller import InputController

# Create FastAPI app to communicate with the frontend
app = FastAPI()

config = AppConfig()
pipeline = PosePipeline(config)
matcher = PoseMatcher(config.matcher)
try:
    matcher.load()
except FileNotFoundError:
    pass
renderer = SkeletonRenderer(config.render)
matcher = PoseMatcher(config.matcher)
controller = InputController()

try:
    matcher.load()
except FileNotFoundError:
    print(f"[{APP_NAME}] No pose library found, starting fresh.")


# Smooth FPS over a short window of recent frame intervals.
frame_times: deque[float] = deque(maxlen=30)
last_time = time.monotonic()

# A lock ensures only one thread reads a frame at a time ie. avoid simultaneous requests that could corrupt the frame data.
frame_lock = threading.Lock()
# Variable to store the most recent JPEG-encoded video frame
latest_frame: bytes | None = None 
# Variable to store the most recent pose detection result, used by /match
latest_result = None

# Track the session state
session_active = False

@app.post("/session/start")
def start_session():
    global session_active
    session_active = True
    return JSONResponse({"started": True})

@app.post("/session/end")
def end_session():
    global session_active
    session_active = False
    return JSONResponse({"started": False})


### Background thread to continuously obtain and render frames ###
def capture_loop() -> None:
    global latest_frame, latest_result, last_time

    for frame, result in pipeline.stream():
        match_result = matcher.match(result)
        controller.update(match_result)
        now = time.monotonic()
        frame_times.append(now - last_time)
        last_time = now

        fps = len(frame_times) / sum(frame_times) if frame_times else 0.0
        renderer.draw(frame, result)
        renderer.draw_fps(frame, fps)

        if session_active:
            match = matcher.match(result)
            renderer.show_pose_name(frame, match)

        success, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not success:
            continue

        with frame_lock:
            latest_frame = buffer.tobytes()
            latest_result = result


# Start the capture loop in a daemon thread so that it dies automatically when the main program exits.
capture_thread = threading.Thread(target=capture_loop, daemon=True)
capture_thread.start()


# Compresses OpenCV frames into MJPEG format to quickly stream live video feeds over HTTP without demanding complex processing
def generate_mjpeg():
    while True:
        with frame_lock:
            frame = latest_frame

        if frame is None:
            time.sleep(0.01)  # no frame yet, wait a bit
            continue

        # MJPEG multipart format
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + frame +
            b"\r\n"
        )
        time.sleep(0.033)  # ~30fps cap

### Endpoints to connect to frontend ###

# Never-ending stream of JPEG frames
# Used by <img src="http://localhost:8000/video"> in HTML
@app.get("/video")
def video_feed():
    return StreamingResponse(
        generate_mjpeg(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


# Flips config.mirror
@app.post("/mirror")
def toggle_mirror():
    config.mirror = not config.mirror
    return JSONResponse({"mirror": config.mirror})


# Allows frontend to poll this every second to show a live FPS counter
# Can add other stats in the future, even if it's not part of the video stream itself.
@app.get("/status")
def get_status():
    fps = len(frame_times) / sum(frame_times) if frame_times else 0.0
    return JSONResponse({
        "fps": round(fps, 1),
        "mirror": config.mirror,
    })

# Quit the app
@app.post("/quit")
def quit_app(background_tasks: BackgroundTasks):
    background_tasks.add_task(os.kill, os.getpid(), signal.SIGTERM)
    return {"status": "ok", "message": "Application shutting down."}

# Returns the names and keystrokes of all currently saved poses
@app.get("/poses")
def list_poses():
    return JSONResponse({
        "poses": [
            {
                "name": name,
                "keystroke": matcher.get(name).keystroke,
            }
            for name in matcher.names
        ]
    })

BASE_DIR = Path(__file__).resolve().parent.parent

DIST_DIR = BASE_DIR / "frontend" / "dist"
ASSETS_DIR = DIST_DIR / "assets"
INDEX_FILE = DIST_DIR / "index.html"

if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")

# Configures FastAPI to serve React application
@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)

    return {
        "error": "Frontend build not found",
        "message": "Run: npm run build -- --root frontend",
        "expected_path": str(INDEX_FILE)
    }

@app.get("/match")
def get_match():
    if not session_active:
        return JSONResponse({"matched": False, "name": None})
    with frame_lock:
        result = latest_result
    if result is None:
        return JSONResponse({"matched": False, "name": None})
    hit = matcher.match(result)
    if hit is None:
        return JSONResponse({"matched": False, "name": None})
    return JSONResponse({"matched": True, "name": hit.name})

