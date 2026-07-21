"""FastAPI server for patient management and the live pose session."""

from __future__ import annotations

import os
import re
import signal
import threading
import time
from collections import deque
from typing import cast, Any
from pathlib import Path

import cv2
from fastapi import BackgroundTasks, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import AppConfig, ROOT_DIR
from .exercise import Exercise, ExerciseLibrary, PoseType
from .input_controller import InputController
from .landmarks import PoseLandmark
from .patients import IncompatiblePatientLibraryError, Patient, PatientLibrary
from .pipeline import PosePipeline
from .pose_matcher import PoseMatcher
from .pose_sequencer import PoseSequencer
from .renderer import SkeletonRenderer


class PatientCreate(BaseModel):
    first_name: str
    last_name: str
    gender: str
    date_of_birth: str
    rehabilitation_type: str
    height_cm: float
    weight_kg: float
    photo: str | None = None


class PatientUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    gender: str | None = None
    date_of_birth: str | None = None
    rehabilitation_type: str | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    photo: str | None = None


class PatientSelection(BaseModel):
    patient_id: str


class SessionStart(BaseModel):
    patient_id: str | None = None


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


class _PatientExerciseView:
    """Expose only one patient's exercises to the existing matcher."""

    def __init__(self, patient: Patient) -> None:
        self._patient = patient

    @property
    def exercises(self) -> tuple[Exercise, ...]:
        return tuple(self._patient.exercises.values())


def _fields_set(model: BaseModel) -> set[str]:
    fields = getattr(model, "model_fields_set", None)
    if fields is None:
        fields = getattr(model, "__fields_set__", set())
    return set(fields)


def _model_data(model: BaseModel, *, exclude_unset: bool = False) -> dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump(exclude_unset=exclude_unset)
    return model.dict(exclude_unset=exclude_unset)


def _exercise_settings(exercise: Exercise) -> dict[str, Any]:
    return {
        "name": exercise.name,
        "keystroke": exercise.keystroke,
        "tolerance_deg": exercise.tolerance_deg,
        "min_match_ratio": exercise.min_match_ratio,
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


def _patient_settings(patient: Patient) -> dict[str, Any]:
    return {
        "patient_id": patient.patient_id,
        "first_name": patient.first_name,
        "last_name": patient.last_name,
        "full_name": patient.full_name,
        "gender": patient.gender,
        "date_of_birth": patient.date_of_birth,
        "rehabilitation_type": patient.rehabilitation_type,
        "height_cm": patient.height_cm,
        "weight_kg": patient.weight_kg,
        "photo": patient.photo,
        "exercises": [
            _exercise_settings(exercise) for exercise in patient.exercises.values()
        ],
    }


app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

config = AppConfig()
patient_library = PatientLibrary()
persistence_error: str | None = None

try:
    patient_library.load()
except FileNotFoundError:
    print("No existing patient library found. Starting with an empty library.")
except (IncompatiblePatientLibraryError, ValueError) as error:
    # Leave an incompatible file untouched and prevent mutation endpoints from
    # overwriting it.
    persistence_error = str(error)
    print(f"Failed to load patient library: {error}")

pipeline = PosePipeline(config)
renderer = SkeletonRenderer(config.render)
controller = InputController(config.input)
sequencer = PoseSequencer(config.sequencer)

selected_patient_id: str | None = None
matcher: PoseMatcher | None = None
if patient_library.patient_ids:
    selected_patient_id = patient_library.patient_ids[0]
    matcher = PoseMatcher(
        _PatientExerciseView(patient_library.get_patient(selected_patient_id)),
        config.matcher,
    )

frame_times: deque[float] = deque(maxlen=30)
last_time = time.monotonic()
frame_lock = threading.Lock()
latest_frame: bytes | None = None
latest_result: Any = None
session_active = False
pending_pose_images: dict[str, bytes] = {}

POSE_IMAGE_DIR = ROOT_DIR / "data" / "target_pose_images"
DIST_DIR = ROOT_DIR / "frontend" / "dist"
ASSETS_DIR = DIST_DIR / "assets"
INDEX_FILE = DIST_DIR / "index.html"


def safe_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", name)


def ensure_writable() -> None:
    if persistence_error is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Patient persistence is locked because the existing file is "
                f"incompatible or malformed: {persistence_error}"
            ),
        )


def patient_or_404(patient_id: str) -> Patient:
    try:
        return patient_library.get_patient(patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def exercise_or_404(patient_id: str, exercise_name: str) -> Exercise:
    try:
        return patient_library.get_exercise(patient_id, exercise_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def active_patient_or_409() -> Patient:
    if selected_patient_id is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "No patient is selected."
            ),
        )
    return patient_or_404(selected_patient_id)


def select_active_patient(patient_id: str) -> Patient:
    global matcher, selected_patient_id

    patient = patient_library.get_patient(patient_id)
    if selected_patient_id != patient.patient_id:
        controller.release_all()
        sequencer.reset()
    selected_patient_id = patient.patient_id
    matcher = PoseMatcher(_PatientExerciseView(patient), config.matcher)
    return patient


def persist() -> Path:
    ensure_writable()
    try:
        return patient_library.save()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def rename_pose_images(
    patient: Patient, exercise: Exercise, new_exercise_name: str
) -> None:
    for suffix, pose in (
        ("startPose", exercise.start_pose),
        ("targetPose", exercise.target_pose),
    ):
        if pose is None:
            continue
        old_pose_name = pose.pose_name
        new_pose_name = f"{patient.patient_id}_{new_exercise_name}_{suffix}"
        old_file = POSE_IMAGE_DIR / f"{safe_filename(old_pose_name)}.jpg"
        new_file = POSE_IMAGE_DIR / f"{safe_filename(new_pose_name)}.jpg"
        if old_file.exists() and old_file != new_file:
            if new_file.exists():
                new_file.unlink()
            old_file.rename(new_file)
        if old_pose_name in pending_pose_images:
            pending_pose_images[new_pose_name] = pending_pose_images.pop(old_pose_name)
        pose.pose_name = new_pose_name
        if pose.image is not None:
            pose.image = f"target_pose_images/{safe_filename(new_pose_name)}.jpg"


def create_exercise_for_patient(
    patient: Patient, data: ExerciseCreate
) -> Exercise:
    tolerance = (
        data.tolerance_deg
        if data.tolerance_deg is not None
        else config.matcher.tolerance_deg
    )
    ratio = (
        data.min_match_ratio
        if data.min_match_ratio is not None
        else config.matcher.min_match_ratio
    )
    try:
        return patient.create_exercise(
            name=data.name,
            keystroke=data.keystroke,
            tolerance_deg=tolerance,
            min_match_ratio=ratio,
            selected_landmarks=data.selected_landmarks,
            enabled=data.enabled,
            overwrite=data.overwrite,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def update_exercise_for_patient(
    patient: Patient, name: str, body: ExerciseUpdate
) -> Exercise:
    fields = _fields_set(body)
    current_name = name
    try:
        exercise = patient.get_exercise(name)
        new_name = body.new_name.strip() if body.new_name is not None else name
        if not new_name:
            raise ValueError("Exercise name is required.")
        if new_name != name:
            patient.rename_exercise(name, new_name)
            rename_pose_images(patient, exercise, new_name)
            current_name = new_name
        exercise = patient.edit_exercise(
            current_name,
            keystroke=body.keystroke,
            update_keystroke="keystroke" in fields,
            tolerance_deg=body.tolerance_deg,
            min_match_ratio=body.min_match_ratio,
            enabled=body.enabled,
        )
        if "selected_landmarks" in fields:
            exercise = patient.set_selected_landmarks(
                current_name, body.selected_landmarks
            )
        if body.enabled is False:
            controller.release_all()
            sequencer.reset()
        persist()
        return exercise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def record_pose(
    patient: Patient, exercise_name: str, pose_type: str, data: PoseRecord
) -> dict[str, Any]:
    exercise_or_404(patient.patient_id, exercise_name)
    if pose_type not in {"start", "target"}:
        raise HTTPException(
            status_code=400,
            detail="pose_type must be either 'start' or 'target'.",
        )
    # Validated above, so it is one of the two literals record_pose expects.
    pose_type = cast(PoseType, pose_type)
    with frame_lock:
        result = latest_result
        frame = latest_frame
    if result is None or not result.detected:
        raise HTTPException(
            status_code=400,
            detail="No pose detected. Please stand in front of the camera.",
        )
    suffix = "startPose" if pose_type == "start" else "targetPose"
    pose_name = (
        data.pose_name.strip()
        if data.pose_name is not None and data.pose_name.strip()
        else f"{patient.patient_id}_{exercise_name}_{suffix}"
    )
    try:
        pose = patient.record_pose(
            exercise_name,
            pose_type,
            result,
            pose_name=pose_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if frame is not None:
        pending_pose_images[pose.pose_name] = frame
        pose.image = f"target_pose_images/{safe_filename(pose.pose_name)}.jpg"
    return {
        "message": "Pose recorded. Save exercises to persist the calibration.",
        "pose": pose.to_dict(),
        "exercise": _exercise_settings(patient.get_exercise(exercise_name)),
    }


def remove_start_pose(patient: Patient, exercise_name: str) -> dict[str, Any]:
    try:
        exercise = patient.get_exercise(exercise_name)
        old_pose = exercise.start_pose
        patient.remove_start_pose(exercise_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if old_pose is not None:
        pending_pose_images.pop(old_pose.pose_name, None)
        image_file = POSE_IMAGE_DIR / f"{safe_filename(old_pose.pose_name)}.jpg"
        image_file.unlink(missing_ok=True)
    persist()
    return {
        "message": "Start pose removed.",
        "exercise": _exercise_settings(exercise),
    }


def save_pose_images() -> None:
    POSE_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for pose_name, frame_bytes in pending_pose_images.items():
        image_file = POSE_IMAGE_DIR / f"{safe_filename(pose_name)}.jpg"
        with image_file.open("wb") as file:
            file.write(frame_bytes)
    pending_pose_images.clear()


def capture_loop() -> None:
    global last_time, latest_frame, latest_result

    for frame, result in pipeline.stream():
        now = time.monotonic()
        frame_times.append(now - last_time)
        last_time = now
        fps = len(frame_times) / sum(frame_times) if frame_times else 0.0
        renderer.draw(frame, result)
        renderer.draw_fps(frame, fps)
        if session_active and matcher is not None:
            ranked = matcher.rank(result)
            decision = sequencer.update(ranked)
            controller.update(decision.hold)
            if decision.tap is not None:
                controller.tap(decision.tap.keystroke)
            renderer.show_pose_name(frame, decision.best)
        success, buffer = cv2.imencode(
            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80]
        )
        if success:
            with frame_lock:
                latest_frame = buffer.tobytes()
                latest_result = result


capture_thread = threading.Thread(target=capture_loop, daemon=True)
capture_thread.start()


def generate_mjpeg():
    while True:
        with frame_lock:
            frame = latest_frame
        if frame is None:
            time.sleep(0.01)
            continue
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + frame
            + b"\r\n"
        )
        time.sleep(0.033)


# Patient CRUD
@app.get("/patients")
async def list_patients() -> dict[str, Any]:
    return {
        "patients": [_patient_settings(patient) for patient in patient_library.patients],
        "selected_patient_id": selected_patient_id,
        "persistence_error": persistence_error,
    }


@app.post("/patients", status_code=status.HTTP_201_CREATED)
async def create_patient(data: PatientCreate) -> dict[str, Any]:
    ensure_writable()
    try:
        patient = patient_library.create_patient(**_model_data(data))
        persist()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if selected_patient_id is None:
        select_active_patient(patient.patient_id)
    return _patient_settings(patient)


@app.get("/patients/{patient_id}")
async def get_patient(patient_id: str) -> dict[str, Any]:
    return _patient_settings(patient_or_404(patient_id))


@app.patch("/patients/{patient_id}")
async def update_patient(patient_id: str, data: PatientUpdate) -> dict[str, Any]:
    ensure_writable()
    patient_or_404(patient_id)
    try:
        patient = patient_library.edit_patient(
            patient_id, **_model_data(data, exclude_unset=True)
        )
        persist()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _patient_settings(patient)


@app.delete("/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(patient_id: str) -> Response:
    global matcher, selected_patient_id, session_active

    ensure_writable()
    patient_or_404(patient_id)
    if selected_patient_id == patient_id:
        session_active = False
        controller.release_all()
        sequencer.reset()
        selected_patient_id = None
        matcher = None
    patient_library.remove_patient(patient_id)
    persist()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/patients/{patient_id}/select")
async def select_patient(patient_id: str) -> dict[str, Any]:
    try:
        patient = select_active_patient(patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "selected_patient_id": patient.patient_id,
        "patient": _patient_settings(patient),
    }


# Patient-scoped exercise routes
@app.get("/patients/{patient_id}/exercises")
def list_patient_exercises(patient_id: str) -> dict[str, Any]:
    patient = patient_or_404(patient_id)
    return {
        "patient_id": patient.patient_id,
        "exercises": [
            _exercise_settings(exercise) for exercise in patient.exercises.values()
        ],
    }


@app.post(
    "/patients/{patient_id}/exercises",
    status_code=status.HTTP_201_CREATED,
)
def create_patient_exercise(
    patient_id: str, data: ExerciseCreate
) -> dict[str, Any]:
    ensure_writable()
    exercise = create_exercise_for_patient(patient_or_404(patient_id), data)
    return {
        "message": "Exercise created. Record its target pose before saving.",
        "exercise": _exercise_settings(exercise),
    }


@app.get("/patients/{patient_id}/exercises/{exercise_name}")
def get_patient_exercise(patient_id: str, exercise_name: str) -> dict[str, Any]:
    return _exercise_settings(exercise_or_404(patient_id, exercise_name))


@app.patch("/patients/{patient_id}/exercises/{exercise_name}")
def update_patient_exercise(
    patient_id: str, exercise_name: str, data: ExerciseUpdate
) -> dict[str, Any]:
    ensure_writable()
    return _exercise_settings(
        update_exercise_for_patient(
            patient_or_404(patient_id), exercise_name, data
        )
    )


@app.delete(
    "/patients/{patient_id}/exercises/{exercise_name}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_patient_exercise(patient_id: str, exercise_name: str) -> Response:
    ensure_writable()
    patient = patient_or_404(patient_id)
    exercise_or_404(patient_id, exercise_name)
    if selected_patient_id == patient_id:
        controller.release_all()
        sequencer.reset()
    patient.remove_exercise(exercise_name)
    persist()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/patients/{patient_id}/exercises/{exercise_name}/poses/{pose_type}")
def record_patient_exercise_pose(
    patient_id: str,
    exercise_name: str,
    pose_type: str,
    data: PoseRecord,
) -> dict[str, Any]:
    ensure_writable()
    return record_pose(patient_or_404(patient_id), exercise_name, pose_type, data)


@app.delete("/patients/{patient_id}/exercises/{exercise_name}/poses/start")
def remove_patient_exercise_start_pose(
    patient_id: str, exercise_name: str
) -> dict[str, Any]:
    ensure_writable()
    return remove_start_pose(patient_or_404(patient_id), exercise_name)


@app.post("/patients/{patient_id}/exercises/save")
def save_patient_exercises(patient_id: str) -> dict[str, Any]:
    patient = patient_or_404(patient_id)
    path = persist()
    save_pose_images()
    return {
        "message": "Patient library saved",
        "path": str(path),
        "patient_id": patient.patient_id,
        "exercises": patient.exercise_names,
    }


# Active patient and session routes
@app.post("/patient/select")
def select_patient_body(data: PatientSelection) -> dict[str, Any]:
    try:
        patient = select_active_patient(data.patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "selected_patient_id": patient.patient_id,
        "patient": _patient_settings(patient),
    }


@app.post("/session/start")
async def start_session(data: SessionStart | None = None) -> dict[str, Any]:
    global session_active

    if data is not None and data.patient_id is not None:
        try:
            select_active_patient(data.patient_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    patient = active_patient_or_409()
    sequencer.reset()
    session_active = True
    return {"started": True, "patient_id": patient.patient_id}


@app.post("/session/end")
async def end_session() -> dict[str, Any]:
    global session_active

    session_active = False
    controller.release_all()
    sequencer.reset()
    return {"started": False, "patient_id": selected_patient_id}


@app.get("/match")
def get_match() -> dict[str, Any]:
    empty = {
        "matched": False,
        "name": None,
        "exercise_name": None,
        "pose_type": None,
        "patient_id": selected_patient_id,
    }
    if not session_active or matcher is None:
        return empty
    with frame_lock:
        result = latest_result
    if result is None:
        return empty
    hit = matcher.match(result)
    if hit is None:
        return empty
    return {
        "matched": True,
        "name": hit.name,
        "exercise_name": hit.exercise_name,
        "pose_type": hit.pose_type,
        "patient_id": selected_patient_id,
    }


# Existing frontend routes operate on the selected patient.
@app.post("/exercises")
def create_active_exercise(data: ExerciseCreate) -> dict[str, Any]:
    ensure_writable()
    exercise = create_exercise_for_patient(active_patient_or_409(), data)
    return {
        "message": "Exercise created. Record its target pose before saving.",
        "exercise": _exercise_settings(exercise),
    }


@app.post("/exercises/{exercise_name}/poses/{pose_type}")
def record_active_exercise_pose(
    exercise_name: str, pose_type: str, data: PoseRecord
) -> dict[str, Any]:
    ensure_writable()
    return record_pose(active_patient_or_409(), exercise_name, pose_type, data)


@app.delete("/exercises/{exercise_name}/poses/start")
def remove_active_exercise_start_pose(exercise_name: str) -> dict[str, Any]:
    ensure_writable()
    return remove_start_pose(active_patient_or_409(), exercise_name)


@app.post("/exercises/save")
def save_exercises() -> dict[str, Any]:
    patient = active_patient_or_409()
    path = persist()
    save_pose_images()
    return {
        "message": "Patient library saved",
        "path": str(path),
        "patient_id": patient.patient_id,
        "exercises": patient.exercise_names,
    }


@app.post("/exercises/load")
def load_exercises() -> dict[str, Any]:
    global matcher, persistence_error, selected_patient_id

    try:
        loaded = patient_library.load()
    except FileNotFoundError:
        return {"message": "No saved patient library found", "patients": []}
    except (IncompatiblePatientLibraryError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    persistence_error = None
    controller.release_all()
    sequencer.reset()
    if loaded:
        select_active_patient(loaded[0])
    else:
        selected_patient_id = None
        matcher = None
    return {"message": "Patient library loaded", "patients": loaded}


@app.get("/exercises")
def list_active_exercises() -> dict[str, Any]:
    patient = active_patient_or_409()
    return {
        "patient_id": patient.patient_id,
        "exercises": [
            _exercise_settings(exercise) for exercise in patient.exercises.values()
        ],
    }


@app.get("/exercises/exists")
def active_exercise_exists(name: str) -> dict[str, bool]:
    return {"exists": name.strip() in active_patient_or_409().exercises}


@app.get("/exercises/{name}")
def get_active_exercise(name: str) -> dict[str, Any]:
    patient = active_patient_or_409()
    return _exercise_settings(exercise_or_404(patient.patient_id, name))


@app.patch("/exercises/{name}")
def update_active_exercise(name: str, data: ExerciseUpdate) -> dict[str, Any]:
    ensure_writable()
    return _exercise_settings(
        update_exercise_for_patient(active_patient_or_409(), name, data)
    )


@app.delete("/exercises/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_active_exercise(name: str) -> Response:
    patient = active_patient_or_409()
    return delete_patient_exercise(patient.patient_id, name)


@app.post("/exercises/{name}/toggle")
def toggle_active_exercise(name: str) -> dict[str, Any]:
    patient = active_patient_or_409()
    exercise = exercise_or_404(patient.patient_id, name)
    updated = update_exercise_for_patient(
        patient, name, ExerciseUpdate(enabled=not exercise.enabled)
    )
    return {"name": updated.name, "enabled": updated.enabled}


# Video and utility routes
@app.get("/video")
def video_feed() -> StreamingResponse:
    return StreamingResponse(
        generate_mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.post("/mirror")
def toggle_mirror() -> dict[str, bool]:
    config.mirror = not config.mirror
    return {"mirror": config.mirror}


@app.get("/status")
def get_status() -> dict[str, Any]:
    fps = len(frame_times) / sum(frame_times) if frame_times else 0.0
    return {
        "fps": round(fps, 1),
        "mirror": config.mirror,
        "selected_patient_id": selected_patient_id,
        "session_active": session_active,
        "persistence_error": persistence_error,
    }


@app.post("/quit")
def quit_app(background_tasks: BackgroundTasks) -> dict[str, str]:
    controller.release_all()
    background_tasks.add_task(os.kill, os.getpid(), signal.SIGTERM)
    return {"status": "ok", "message": "Application shutting down."}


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
def list_landmarks() -> dict[str, Any]:
    return {
        "landmarks": [
            {
                "id": int(landmark),
                "name": landmark.name,
                "label": landmark.name.replace("_", " ").title(),
                "group": _LANDMARK_GROUPS[landmark],
            }
            for landmark in PoseLandmark
            if landmark in _LANDMARK_GROUPS
            and landmark not in _EXCLUDED_LANDMARKS
        ]
    }


if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")
POSE_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
app.mount(
    "/target_pose_images",
    StaticFiles(directory=POSE_IMAGE_DIR),
    name="target_pose_images",
)


@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)
    return {
        "error": "Frontend build not found",
        "message": "Run: npm run build -- --root frontend",
        "expected_path": str(INDEX_FILE),
    }
