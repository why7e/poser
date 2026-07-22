from __future__ import annotations
import threading
import time
from collections import deque
from typing import cast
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
from .pose_matcher import PoseMatcher
from .pose_sequencer import PoseSequencer
from .input_controller import InputController

import re

from .landmarks import PoseLandmark

from .exercise import Exercise, ExerciseLibrary, PoseType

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
exercise_library = ExerciseLibrary("data/exercises.json")

try:
    exercise_library.load()
except FileNotFoundError:
    print("No existing exercise library found. Starting with an empty library.")
except ValueError as error:
    print(f"Failed to load exercise library: {error}")

matcher = PoseMatcher(exercise_library, config.matcher)
renderer = SkeletonRenderer(config.render)

controller = InputController(config.input)
sequencer = PoseSequencer(config.sequencer)


class ExerciseCreate(BaseModel):
    name: str
    keystroke: str | None = None
    tolerance_deg: float | None = None
    min_match_ratio: float | None = None
    selected_landmarks: list[int] | None = None
    enabled: bool = True
    overwrite: bool = False


class ExerciseUpdate(BaseModel):
    new_name: str | None = None
    keystroke: str | None = None
    tolerance_deg: float | None = None
    min_match_ratio: float | None = None
    selected_landmarks: list[int] | None = None
    enabled: bool | None = None


class PoseRecord(BaseModel):
    pose_name: str | None = None


def _exercise_settings(exercise: Exercise) -> dict:
    """Fields the settings page needs (no skeleton landmarks)."""
    defaults = config.matcher
    tolerance = (
        exercise.tolerance_deg
        if exercise.tolerance_deg is not None
        else defaults.tolerance_deg
    )
    ratio = (
        exercise.min_match_ratio
        if exercise.min_match_ratio is not None
        else defaults.min_match_ratio
    )
    return {
        "name": exercise.name,
        "keystroke": exercise.keystroke,
        "tolerance_deg": tolerance,
        "min_match_ratio": ratio,
        "enabled": exercise.enabled,
        "selected_landmarks": (
            list(exercise.selected_landmarks)
            if exercise.selected_landmarks is not None
            else None
        ),
        "start_pose": (
            exercise.start_pose.to_dict() if exercise.start_pose is not None else None
        ),
        "target_pose": (
            exercise.target_pose.to_dict() if exercise.target_pose is not None else None
        ),
    }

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
pending_pose_images: dict[str, bytes] = {}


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


def _rename_exercise_pose_images(
    exercise: Exercise, new_exercise_name: str
) -> None:
    """Rename the .jpg on disk when the user renames an exercise on the settings page."""
    poses = (
        ("startPose", exercise.start_pose),
        ("targetPose", exercise.target_pose),
    )

    for suffix, pose in poses:
        if pose is None:
            continue

        old_pose_name = pose.pose_name
        new_pose_name = f"{new_exercise_name}_{suffix}"
        old_file = POSE_IMAGE_DIR / f"{safe_filename(old_pose_name)}.jpg"
        new_file = POSE_IMAGE_DIR / f"{safe_filename(new_pose_name)}.jpg"

        if old_file.exists() and old_file != new_file:
            if new_file.exists():
                new_file.unlink()
            old_file.rename(new_file)

        # Rename an image that has been captured but not saved yet.
        if old_pose_name in pending_pose_images:
            pending_pose_images[new_pose_name] = pending_pose_images.pop(old_pose_name)

        pose.pose_name = new_pose_name
        if pose.image is not None:
            pose.image = "target_pose_images/" f"{safe_filename(new_pose_name)}.jpg"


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


# Create an exercise
@app.post("/exercises")
def create_exercise(
    data: ExerciseCreate,
):
    tolerance_deg = (
        data.tolerance_deg
        if data.tolerance_deg is not None
        else config.matcher.tolerance_deg
    )

    min_match_ratio = (
        data.min_match_ratio
        if data.min_match_ratio is not None
        else config.matcher.min_match_ratio
    )

    try:
        exercise = exercise_library.create_exercise(
            name=data.name,
            keystroke=data.keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            selected_landmarks=(data.selected_landmarks),
            enabled=data.enabled,
            overwrite=data.overwrite,
        )

        return {
            "message": ("Exercise created. " "Record its target pose before saving."),
            "exercise": _exercise_settings(exercise),
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


# Quit the app
@app.post("/quit")
def quit_app(background_tasks: BackgroundTasks):
    background_tasks.add_task(os.kill, os.getpid(), signal.SIGTERM)
    return {"status": "ok", "message": "Application shutting down."}


# Add pose
@app.post("/exercises/{exercise_name}/poses/{pose_type}")
# Save the current detected pose as a new target pose
# Reads the request body send by the frontend as JSON and converts into a Python dictionary
def record_exercise_pose(exercise_name: str, pose_type: str, data: PoseRecord):
    global pending_pose_images
    exercise = exercise_library.get_exercise(exercise_name)

    with frame_lock:
        result = latest_result
        frame = latest_frame

    if result is None or not result.detected:
        return JSONResponse(
            {"error": "No pose detected. Please stand in front of the camera."},
            status_code=400,
        )
    if pose_type not in {"start", "target"}:
        raise HTTPException(
            status_code=400,
            detail="pose_type must be either 'start' or 'target'.",
        )
    # Validated above, so it is one of the two literals record_pose expects.
    pose_type = cast(PoseType, pose_type)

    default_pose_name = (
        f"{exercise.name}_startPose"
        if pose_type == "start"
        else f"{exercise.name}_targetPose"
    )

    pose_name = (
        data.pose_name.strip()
        if (data.pose_name is not None and data.pose_name.strip())
        else default_pose_name
    )
    image_path = None

    # Temporarily stores the captured image
    if frame is not None:
        pending_pose_images[pose_name] = frame
        image_path = f"target_pose_images/{safe_filename(pose_name)}.jpg"

    try:
        pose = exercise_library.record_pose(
            exercise_name=exercise_name,
            pose_type=pose_type,
            result=result,
            pose_name=pose_name,
            image=image_path,
        )
        return JSONResponse(
            {
                "message": "Pose recorded successfully, press save button to save this pose",
                "pose": pose.to_dict(),
                "exercise": _exercise_settings(exercise),
            }
        )
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


# Remove an optional start pose
@app.delete("/exercises/{exercise_name}/poses/start")
def remove_exercise_start_pose(exercise_name: str):
    try:
        exercise = exercise_library.get_exercise(exercise_name)
        old_start_pose = exercise.start_pose

        exercise_library.remove_start_pose(exercise_name)

        if old_start_pose is not None:
            pending_pose_images.pop(old_start_pose.pose_name, None)

            image_file = (
                POSE_IMAGE_DIR
                / f"{safe_filename(old_start_pose.pose_name)}.jpg"
            )

            if image_file.exists():
                image_file.unlink()

        return {
            "message": "Start pose removed.",
            "exercise": _exercise_settings(exercise),
        }

    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


# Save the current exercise library to JSON.
@app.post("/exercises/save")
def save_exercises():
    path = exercise_library.save()
    # Save only the latest pending captured pose image
    for pose_name, frame_bytes in pending_pose_images.items():
        filename = f"{safe_filename(pose_name)}.jpg"
        full_path = POSE_IMAGE_DIR / filename

        with full_path.open("wb") as f:
            f.write(frame_bytes)

    pending_pose_images.clear()

    return JSONResponse(
        {
            "message": "Exercise library saved",
            "path": str(path),
            "exercises": exercise_library.names,
        }
    )


# Load exercises from JSON.
@app.post("/exercises/load")
def load_exercises():
    try:
        loaded = exercise_library.load()
        sequencer.reset()
        controller.release_all()
        return JSONResponse(
            {
                "message": "Exercises library loaded",
                "exercises": loaded,
            }
        )
    except FileNotFoundError:
        return JSONResponse(
            {
                "message": "No saved exercises library found",
                "exercises": [],
            }
        )


# Returns a list of exercises
@app.get("/exercises")
def list_exercises():
    return {
        "exercises": [
            _exercise_settings(exercise) for exercise in exercise_library.exercises
        ]
    }

@app.get("/exercises/exists")
def exercise_exists(name: str):
    exercise_name = name.strip()
    return {
        "exists": exercise_name in exercise_library.names,
    }


# Get an exercise
@app.get("/exercises/{name}")
def get_exercise_settings(name: str):
    try:
        exercise = exercise_library.get_exercise(name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _exercise_settings(exercise)


@app.patch("/exercises/{name}")
def update_exercise_settings(name: str, body: ExerciseUpdate):
    try:
        current_name = name
        if body.new_name and body.new_name.strip() and body.new_name != name:
            new_name = body.new_name.strip()
            exercise = exercise_library.rename_exercise(name, new_name)
            _rename_exercise_pose_images(exercise, new_exercise_name=new_name)
            current_name = new_name
        exercise = exercise_library.edit_exercise(
            current_name,
            keystroke=body.keystroke,
            update_keystroke=("keystroke" in body.model_fields_set),
            tolerance_deg=body.tolerance_deg,
            min_match_ratio=body.min_match_ratio,
            enabled=body.enabled,
        )
        if "selected_landmarks" in body.model_fields_set:
            exercise = exercise_library.set_selected_landmarks(
                current_name,
                body.selected_landmarks,
            )

        exercise_library.save()
        return _exercise_settings(exercise)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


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
        return JSONResponse(
            {"matched": False, "name": None, "exercise_name": None, "pose_type": None}
        )
    hit = matcher.match(result)
    if hit is None:
        return JSONResponse(
            {"matched": False, "name": None, "exercise_name": None, "pose_type": None}
        )
    return JSONResponse(
        {
            "matched": True,
            "name": hit.name,
            "exercise_name": hit.exercise_name,
            "pose_type": hit.pose_type,
        }
    )


# Toggle the 'enabled' state of a saved pose
@app.post("/exercises/{name}/toggle")
def toggle_pose(name: str):
    try:
        exercise = exercise_library.get_exercise(name)
    except ValueError:
        return JSONResponse({"error": "exercise not found"}, status_code=404)
    exercise.enabled = not exercise.enabled
    exercise_library.save()
    return JSONResponse({"name": name, "enabled": exercise.enabled})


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
