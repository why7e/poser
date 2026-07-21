from __future__ import annotations
import threading
import time
from collections import deque
import os, signal

import cv2
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import AppConfig
from .pipeline import PosePipeline
from .renderer import SkeletonRenderer

from pathlib import Path
from .pose_matcher import PoseMatcher, SavedPose
from .pose_sequencer import PoseSequencer
from .input_controller import InputController

import re

from .landmarks import PoseLandmark

# Create FastAPI app to communicate with the frontend
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

config = AppConfig()
pipeline = PosePipeline(config)
matcher = PoseMatcher(config.matcher)

try:
    matcher.load()
except FileNotFoundError:
    print("No existing pose library found. Starting with an empty library.")

renderer = SkeletonRenderer(config.render)

controller = InputController(config.input)
sequencer = PoseSequencer(config.sequencer)

try:
    matcher.load()
except FileNotFoundError:
    print(f"No pose library found, starting fresh.")


class PoseUpdate(BaseModel):
    new_name: str | None = None
    keystroke: str | None = None
    tolerance_deg: float | None = None
    min_match_ratio: float | None = None
    selected_landmarks: list[int] | None = None
    start_pose: str | None = None


def _pose_settings(pose: SavedPose) -> dict:
    """Fields the settings page needs (no skeleton landmarks)."""
    defaults = config.matcher
    tolerance = (
        pose.tolerance_deg if pose.tolerance_deg is not None else defaults.tolerance_deg
    )
    ratio = (
        pose.min_match_ratio
        if pose.min_match_ratio is not None
        else defaults.min_match_ratio
    )
    return {
        "name": pose.name,
        "keystroke": pose.keystroke,
        "tolerance_deg": tolerance,
        "min_match_ratio": ratio,
        "image": pose.image,
        "selected_landmarks": (
            list(pose.selected_landmarks)
            if pose.selected_landmarks is not None
            else None
        ),
        "start_pose": pose.start_pose,
    }


class PoseCreate(BaseModel):
    name: str
    keystroke: str | None = None
    overwrite: bool = False
    tolerance_deg: float | None = None
    min_match_ratio: float | None = None
    selected_landmarks: list[int] | None = None
    start_pose: str | None = None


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

# Temporarily stores only the latest captured pose image in memory.
pending_pose_image: tuple[str, bytes] | None = None


@app.post("/session/start")
def start_session():
    global session_active
    # Clear any arming state left over from a previous session so the first rep
    # of this session always starts from the start pose.
    sequencer.reset()
    session_active = True
    return JSONResponse({"started": True})


@app.post("/session/end")
def end_session():
    global session_active
    session_active = False
    controller.release_all()
    sequencer.reset()
    return JSONResponse({"started": False})


### Background thread to continuously obtain and render frames ###
def capture_loop() -> None:
    global latest_frame, last_time, latest_result

    for frame, result in pipeline.stream():
        now = time.monotonic()
        frame_times.append(now - last_time)
        last_time = now

        fps = len(frame_times) / sum(frame_times) if frame_times else 0.0
        renderer.draw(frame, result)
        renderer.draw_fps(frame, fps)

        if session_active:
            ranked = matcher.rank(result)
            decision = sequencer.update(ranked)
            controller.update(decision.hold)
            if decision.tap is not None:
                controller.tap(decision.tap.keystroke)
            renderer.show_pose_name(frame, decision.best)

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
        yield (b"--frame\r\n" b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")
        time.sleep(0.033)  # ~30fps cap


POSE_IMAGE_DIR = Path("data/target_pose_images")
POSE_IMAGE_DIR.mkdir(parents=True, exist_ok=True)


def safe_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", name)


def _rename_pose_image(pose: SavedPose, old_name: str, new_name: str) -> None:
    """Rename the .jpg on disk when the user renames a pose on the settings page."""
    old_file = POSE_IMAGE_DIR / f"{safe_filename(old_name)}.jpg"
    new_file = POSE_IMAGE_DIR / f"{safe_filename(new_name)}.jpg"
    new_rel = f"target_pose_images/{safe_filename(new_name)}.jpg"

    if old_file.exists() and old_file != new_file:
        if new_file.exists():
            new_file.unlink()
        old_file.rename(new_file)

    if pose.image is not None:
        pose.image = new_rel


### Endpoints to connect to frontend ###


# Never-ending stream of JPEG frames
# Used by <img src="http://localhost:8000/video"> in HTML
@app.get("/video")
def video_feed():
    return StreamingResponse(
        generate_mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame"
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
    return JSONResponse(
        {
            "fps": round(fps, 1),
            "mirror": config.mirror,
        }
    )


# Quit the app
@app.post("/quit")
def quit_app(background_tasks: BackgroundTasks):
    background_tasks.add_task(os.kill, os.getpid(), signal.SIGTERM)
    return {"status": "ok", "message": "Application shutting down."}


@app.post("/poses/add")
# Save the current detected pose as a new target pose
# Reads the request body send by the frontend as JSON and converts into a Python dictionary
def add_pose(data: PoseCreate):
    global pending_pose_image

    name = data.name.strip()

    if not name:
        return JSONResponse({"error": "Pose name is required"}, status_code=400)

    with frame_lock:
        result = latest_result
        frame = latest_frame

    if result is None or not result.detected:
        return JSONResponse(
            {"error": "No pose detected. Please stand in front of the camera."},
            status_code=400,
        )
    image_path = None

    # Temporarily stores the captured image
    if frame is not None:
        pending_pose_image = (name, frame)
        image_path = f"target_pose_images/{safe_filename(name)}.jpg"

    try:
        pose = matcher.add_pose(
            name=name,
            result=result,
            image=image_path,
            keystroke=data.keystroke,
            overwrite=data.overwrite,
            tolerance_deg=data.tolerance_deg,
            min_match_ratio=data.min_match_ratio,
            selected_landmarks=data.selected_landmarks,
            start_pose=data.start_pose,
        )
        return JSONResponse({
            "message": "Pose recorded successfully, press save button to save this pose",
            "name": pose.name,
            "image": pose.image,
            "keystroke": pose.keystroke,
            "tolerance_deg": pose.tolerance_deg,
            "min_match_ratio": pose.min_match_ratio,
            "start_pose": pose.start_pose,
            "selected_landmarks": (
                    list(pose.selected_landmarks)
                    if pose.selected_landmarks is not None
                    else None
                ),
            "poses": matcher.names,
        })
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


# Save the current pose library to JSON.
@app.post("/poses/save")
def save_poses():
    global pending_pose_image
    # Save only the latest pending captured pose image
    if pending_pose_image is not None:
        name, frame_bytes = pending_pose_image

        filename = f"{safe_filename(name)}.jpg"
        full_path = POSE_IMAGE_DIR / filename

        with full_path.open("wb") as f:
            f.write(frame_bytes)

        pending_pose_image = None

    path = matcher.save()

    return JSONResponse(
        {
            "message": "Pose library saved",
            "path": str(path),
            "poses": matcher.names,
        }
    )


# Load saved poses from JSON.
@app.post("/poses/load")
def load_poses():
    try:
        loaded = matcher.load()
        return JSONResponse(
            {
                "message": "Pose library loaded",
                "poses": loaded,
            }
        )
    except FileNotFoundError:
        return JSONResponse(
            {
                "message": "No saved pose library found",
                "poses": [],
            }
        )


# Returns the names and keystrokes of all currently saved poses
@app.get("/poses")
def list_poses():
    poses = []
    for name in matcher.names:
        pose = matcher.get(name)
        if pose is None:
            continue
        poses.append({
            "name": name,
            "keystroke": pose.keystroke,
            "start_pose": pose.start_pose,
        })
    return JSONResponse({"poses": poses})

@app.get("/poses/{name}")
def get_pose_settings(name: str):
    try:
        pose = matcher.get_pose(name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _pose_settings(pose)


@app.patch("/poses/{name}")
def update_pose_settings(name: str, body: PoseUpdate):
    try:
        current_name = name
        if body.new_name and body.new_name.strip() and body.new_name != name:
            old_name = name
            new_name = body.new_name.strip()
            matcher.rename_pose(old_name, new_name)
            current_name = new_name
            pose = matcher.get_pose(current_name)
            _rename_pose_image(pose, old_name, new_name)
        selected_was_provided = "selected_landmarks" in body.model_fields_set
        pose = matcher.edit_pose(
            current_name,
            tolerance_deg=body.tolerance_deg,
            min_match_ratio=body.min_match_ratio,
            selected_landmarks=body.selected_landmarks,
            update_selected_landmarks=selected_was_provided,
        )
        # Added for backwards compatibility, so it doesn't overwrite previous Nones
        if "keystroke" in body.model_fields_set:
            pose.keystroke = body.keystroke
        if "start_pose" in body.model_fields_set:
            matcher.set_start_pose(current_name, body.start_pose)
        matcher.save()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _pose_settings(pose)


BASE_DIR = Path(__file__).resolve().parent.parent

DIST_DIR = BASE_DIR / "frontend" / "dist"
ASSETS_DIR = DIST_DIR / "assets"
INDEX_FILE = DIST_DIR / "index.html"

if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")

app.mount(
    "/target_pose_images",
    StaticFiles(directory="data/target_pose_images"),
    name="target_pose_images",
)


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


# Toggle the 'enabled' state of a saved pose
@app.post("/poses/{name}/toggle")
def toggle_pose(name: str):
    pose = matcher.get(name)
    if pose is None:
        return JSONResponse({"error": "pose not found"}, status_code=404)
    pose.enabled = not pose.enabled
    return JSONResponse({"name": name, "enabled": pose.enabled})


# Exclude fingers landmark
_EXCLUDED_LANDMARKS = {
    PoseLandmark.LEFT_PINKY,
    PoseLandmark.RIGHT_PINKY,
    PoseLandmark.LEFT_INDEX,
    PoseLandmark.RIGHT_INDEX,
    PoseLandmark.LEFT_THUMB,
    PoseLandmark.RIGHT_THUMB,
}

_LANDMARK_GROUPS = {
    PoseLandmark.LEFT_SHOULDER: "left_upper",
    PoseLandmark.LEFT_ELBOW: "left_upper",
    PoseLandmark.LEFT_WRIST: "left_upper",
    PoseLandmark.RIGHT_SHOULDER: "right_upper",
    PoseLandmark.RIGHT_ELBOW: "right_upper",
    PoseLandmark.RIGHT_WRIST: "right_upper",
    PoseLandmark.LEFT_HIP: "left_lower",
    PoseLandmark.LEFT_KNEE: "left_lower",
    PoseLandmark.LEFT_ANKLE: "left_lower",
    PoseLandmark.LEFT_HEEL: "left_lower",
    PoseLandmark.LEFT_FOOT_INDEX: "left_lower",
    PoseLandmark.RIGHT_HIP: "right_lower",
    PoseLandmark.RIGHT_KNEE: "right_lower",
    PoseLandmark.RIGHT_ANKLE: "right_lower",
    PoseLandmark.RIGHT_HEEL: "right_lower",
    PoseLandmark.RIGHT_FOOT_INDEX: "right_lower",
}


@app.get("/landmarks")
def list_landmarks():
    return {
        "landmarks": [
            {
                "id": int(landmark),
                "name": landmark.name,
                "label": landmark.name.replace("_", " ").title(),
                "group": _LANDMARK_GROUPS[landmark],
            }
            for landmark in PoseLandmark
            # Excludes face landmarks
            if landmark in _LANDMARK_GROUPS
            # Exclude hand finger landmarks
            and landmark not in _EXCLUDED_LANDMARKS
        ]
    }


@app.get("/exercises/exists")
def exercise_exists(name: str):
    exercise_name = name.strip()
    return {
        "exists": exercise_name in matcher.names,
    }


# Configures FastAPI to serve React application
@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)

    return {
        "error": "Frontend build not found",
        "message": "Run: npm run build -- --root frontend",
        "expected_path": str(INDEX_FILE),
    }
