"""FastAPI server for patient management and the live pose session."""

from __future__ import annotations

import copy
import os
import signal
import threading
import time
from collections import deque
from .session_stats import SessionStats
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import cv2
from fastapi import BackgroundTasks, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import AppConfig
from .exercise import Exercise, PoseType
from .input_controller import InputController
from .landmarks import PoseLandmark
from .database import DatabaseSchemaError
from .patients import Patient, PatientLibrary
from .paths import resource_dir, user_data_path
from .pipeline import PosePipeline
from .pose_matcher import PoseMatcher
from .pose_sequencer import PoseSequencer
from .renderer import SkeletonRenderer

import asyncio
import logging

# Create FastAPI app to communicate with the frontend
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

config = AppConfig()
patient_library = PatientLibrary()
persistence_error: str | None = None
# Serialize each in-memory mutation with its complete SQLite snapshot write.
persistence_lock = threading.RLock()

try:
    patient_library.load()
except FileNotFoundError:
    print("No existing patient library found. Starting with an empty library.")
except (DatabaseSchemaError, ValueError) as error:
    # Leave an incompatible database untouched and prevent mutation endpoints
    # from overwriting it.
    persistence_error = str(error)
    print(f"Failed to load patient library: {error}")

pipeline = PosePipeline(config)
renderer = SkeletonRenderer(config.render)
controller = InputController(config.input)
sequencer = PoseSequencer(config.sequencer)


class PatientCreate(BaseModel):
    mrn: str
    first_name: str
    last_name: str
    gender: str
    date_of_birth: str
    rehabilitation_type: str
    photo: str | None = None


class PatientUpdate(BaseModel):
    mrn: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    gender: str | None = None
    date_of_birth: str | None = None
    rehabilitation_type: str | None = None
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
    # How long the target pose must be held before the keystroke fires (0–10s).
    hold_duration_seconds: float | None = None
    selected_landmarks: list[int] | None = None
    enabled: bool = True
    overwrite: bool = False


class ExerciseUpdate(BaseModel):
    new_name: str | None = None
    keystroke: str | None = None
    tolerance_deg: float | None = None
    min_match_ratio: float | None = None
    hold_duration_seconds: float | None = None
    selected_landmarks: list[int] | None = None
    enabled: bool | None = None


class ExerciseSave(BaseModel):
    name: str | None = None


@dataclass(slots=True)
class ExerciseDraft:
    exercise: Exercise
    overwrite: bool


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
        "hold_duration_seconds": exercise.hold_duration_seconds,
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
        "mrn": patient.mrn,
        "first_name": patient.first_name,
        "last_name": patient.last_name,
        "full_name": patient.full_name,
        "gender": patient.gender,
        "date_of_birth": patient.date_of_birth,
        "rehabilitation_type": patient.rehabilitation_type,
        "photo": patient.photo,
        "exercises": [
            _exercise_settings(exercise) for exercise in patient.exercises.values()
        ],
    }


selected_patient_id: str | None = None
matcher: PoseMatcher | None = None
if patient_library.patient_ids:
    selected_patient_id = patient_library.patient_ids[0]
    matcher = PoseMatcher(
        _PatientExerciseView(patient_library.get_patient(selected_patient_id)),
        config.matcher,
    )

# Smooth FPS over a short window of recent frame intervals.
frame_times: deque[float] = deque(maxlen=30)
last_time = time.monotonic()

# A lock ensures only one thread reads a frame at a time ie. avoid simultaneous requests that could corrupt the frame data.
frame_lock = threading.Lock()

# Variable to store the most recent JPEG-encoded video frame
latest_frame: bytes | None = None

# Variable to store the most recent pose detection result, used by /match
latest_result: Any = None

# Track the session state
session_active = False

# Statistics for the currently active or most recently completed session.
session_stats = SessionStats()

# The camera thread writes statistics while API endpoints may read/export them.
session_stats_lock = threading.RLock()

# Stores the most recently generated report
latest_session_report: Path | None = None

# Stores the latest successfully matched exercise for the frontend highlight
latest_valid_exercise: str | None = None

# Stores the time when the latest successful match occurred
latest_valid_exercise_time: float = 0.0

# Used to prevents a held standalone target pose from being counted once per camera frame
previous_held_name: str | None = None

last_held_time: float = 0.0

# Temporarily stores captured pose images in memory until they are saved.
pending_pose_images: dict[str, bytes] = {}

# Calibration is transactional: drafts remain separate from the live patient
# library until the user explicitly saves them.
pending_exercise_drafts: dict[tuple[str, str], ExerciseDraft] = {}
calibration_lock = threading.RLock()

# Pose images and session reports are user data: writable, per-user location
# when frozen.
SESSION_REPORT_DIR = user_data_path() / "data" / "session_reports"
POSE_IMAGE_DIR = user_data_path() / "data" / "pose_images"
# The built frontend is a read-only bundled asset (project tree in dev,
# PyInstaller's unpack dir when frozen).
DIST_DIR = resource_dir() / "frontend" / "dist"
ASSETS_DIR = DIST_DIR / "assets"
INDEX_FILE = DIST_DIR / "index.html"


def _new_pose_image() -> str:
    """Return a unique URL path for a newly captured pose image."""
    return f"pose_images/{uuid4().hex}.jpg"


def _pose_image_file(image: str | None) -> Path | None:
    """Resolve a stored image URL to a file in the managed image directory."""
    if image is None:
        return None
    return POSE_IMAGE_DIR / Path(image).name


def _write_pose_image(image: str, contents: bytes) -> Path:
    """Atomically write a new immutable pose image and return its final path."""
    destination = _pose_image_file(image)
    if destination is None:
        raise ValueError("Pose image path is required.")

    POSE_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Pose image already exists: {destination.name}")

    temporary = destination.with_name(f".{destination.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as file:
            file.write(contents)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def _delete_pose_image(image: str | None) -> None:
    """Best-effort delete a pose image that is no longer referenced by SQLite."""
    image_file = _pose_image_file(image)
    if image_file is None:
        return
    try:
        image_file.unlink(missing_ok=True)
    except OSError:
        pass

def _safe_filename(value: str) -> str:
    """Convert text into a filename-safe value."""
    safe = "".join(
        character if character.isalnum() or character in {"-", "_"}
        else "_"
        for character in value.strip()
    )
    return safe.strip("_") or "patient"

def _generate_session_report() -> Path:
    with session_stats_lock:
        if session_stats.started_at is None:
            raise ValueError("No session statistics are available.")

        stats = session_stats.copy()

    patient: Patient | None = None

    if stats.patient_id is not None:
        try:
            patient = patient_library.get_patient(stats.patient_id)
        except ValueError:
            pass

    patient_name = (
        patient.full_name if patient is not None else stats.patient_id or "patient"
    )

    timestamp = stats.started_at.strftime("%Y%m%d_%H%M%S")

    report_path = (
        SESSION_REPORT_DIR
        / f"{_safe_filename(patient_name)}_pose_session_{timestamp}.xlsx"
    )

    return stats.export_excel(
        report_path,
        patient=patient,
    )


def _ensure_writable() -> None:
    if persistence_error is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Patient persistence is locked because the existing database is "
                f"incompatible or malformed: {persistence_error}"
            ),
        )


def _patient_or_404(patient_id: str) -> Patient:
    try:
        return patient_library.get_patient(patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _exercise_or_404(patient_id: str, exercise_name: str) -> Exercise:
    try:
        return patient_library.get_exercise(patient_id, exercise_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _draft_key(patient_id: str, exercise_name: str) -> tuple[str, str]:
    return patient_id, exercise_name.strip()


def _draft_or_404(patient_id: str, exercise_name: str) -> ExerciseDraft:
    draft = pending_exercise_drafts.get(_draft_key(patient_id, exercise_name))
    if draft is None:
        raise HTTPException(
            status_code=404,
            detail=f"No calibration draft exists for exercise {exercise_name!r}.",
        )
    return draft


def _active_patient_or_409() -> Patient:
    if selected_patient_id is None:
        raise HTTPException(
            status_code=409,
            detail="No patient is selected.",
        )
    return _patient_or_404(selected_patient_id)


def _select_active_patient(patient_id: str) -> Patient:
    global matcher, selected_patient_id

    patient = patient_library.get_patient(patient_id)
    if selected_patient_id != patient.patient_id:
        controller.release_all()
        sequencer.reset()
    selected_patient_id = patient.patient_id
    matcher = PoseMatcher(_PatientExerciseView(patient), config.matcher)
    return patient


def _persist() -> Path:
    """Persist the patient library to SQLite and return the database path."""
    _ensure_writable()
    try:
        return patient_library.save()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _restore_patient_library(snapshot: dict[str, Patient]) -> None:
    """Restore memory after a failed SQLite save and refresh the matcher."""
    global matcher

    patient_library.restore(snapshot)
    if selected_patient_id is not None and selected_patient_id in patient_library:
        matcher = PoseMatcher(
            _PatientExerciseView(patient_library.get_patient(selected_patient_id)),
            config.matcher,
        )
    else:
        matcher = None


def _rename_exercise_poses(
    patient: Patient, exercise: Exercise, new_exercise_name: str
) -> None:
    """Update logical pose names while retaining immutable image filenames."""
    poses = (
        ("startPose", exercise.start_pose),
        ("targetPose", exercise.target_pose),
    )

    for suffix, pose in poses:
        if pose is None:
            continue

        old_pose_name = pose.pose_name
        new_pose_name = f"{patient.patient_id}_{new_exercise_name}_{suffix}"
        # Rename an image that has been captured but not saved yet.
        if old_pose_name in pending_pose_images:
            pending_pose_images[new_pose_name] = pending_pose_images.pop(old_pose_name)

        pose.pose_name = new_pose_name


# Create an exercise draft without exposing it through the patient library.
def _create_exercise_for_patient(patient: Patient, data: ExerciseCreate) -> Exercise:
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
    # Default to 0 so existing create calls keep instant-match behaviour.
    hold_duration = (
        data.hold_duration_seconds
        if data.hold_duration_seconds is not None
        else 0.0
    )

    try:
        exercise = Exercise(
            name=data.name,
            keystroke=data.keystroke,
            tolerance_deg=tolerance,
            min_match_ratio=ratio,
            hold_duration_seconds=hold_duration,
            selected_landmarks=data.selected_landmarks,
            enabled=data.enabled,
        )

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    with calibration_lock:
        if exercise.name in patient.exercises and not data.overwrite:
            raise HTTPException(
                status_code=400,
                detail=f"An exercise named {exercise.name!r} already exists.",
            )
        # Starting the same calibration again replaces any abandoned draft and
        # drops its in-memory captures.
        _discard_exercise_draft(patient.patient_id, exercise.name)
        pending_exercise_drafts[_draft_key(patient.patient_id, exercise.name)] = (
            ExerciseDraft(exercise=exercise, overwrite=data.overwrite)
        )
    return exercise


def _update_exercise_for_patient(
    patient: Patient, name: str, body: ExerciseUpdate
) -> Exercise:
    """Update one patient's saved exercise under the persistence lock."""
    fields = _fields_set(body)
    current_name = name
    previous_exercises = copy.deepcopy(patient.exercises)
    previous_pending_images = dict(pending_pose_images)

    try:
        exercise = patient.get_exercise(name)
        new_name = body.new_name.strip() if body.new_name is not None else name
        if not new_name:
            raise ValueError("Exercise name is required.")
        if new_name != name:
            patient.rename_exercise(name, new_name)
            _rename_exercise_poses(patient, exercise, new_name)
            current_name = new_name
        exercise = patient.edit_exercise(
            current_name,
            keystroke=body.keystroke,
            update_keystroke="keystroke" in fields,
            tolerance_deg=body.tolerance_deg,
            min_match_ratio=body.min_match_ratio,
            hold_duration_seconds=body.hold_duration_seconds,
            enabled=body.enabled,
        )
        if "selected_landmarks" in fields:
            exercise = patient.set_selected_landmarks(
                current_name, body.selected_landmarks
            )

        _persist()

    except ValueError as exc:
        patient.exercises = previous_exercises
        pending_pose_images.clear()
        pending_pose_images.update(previous_pending_images)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except Exception:
        patient.exercises = previous_exercises
        pending_pose_images.clear()
        pending_pose_images.update(previous_pending_images)
        raise

    if body.enabled is False:
        controller.release_all()
        sequencer.reset()
    return exercise


# Add pose
# Save the current detected pose as a new start or target pose.
def _record_pose(
    patient: Patient, exercise_name: str, pose_type: str
) -> dict[str, Any]:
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
    pose_name = f"{patient.patient_id}_{exercise_name}_{suffix}"

    with calibration_lock:
        draft = _draft_or_404(patient.patient_id, exercise_name)

        try:
            pose = draft.exercise.record_pose(
                pose_type,
                result,
                pose_name=pose_name,
            )

        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        # Keep the photo in memory with the draft. It is only written to disk
        # when this specific exercise is committed.
        if frame is not None:
            pending_pose_images[pose.pose_name] = frame
            pose.image = _new_pose_image()

    return {
        "message": "Pose recorded. Save exercises to persist the calibration.",
        "pose": pose.to_dict(),
        "exercise": _exercise_settings(draft.exercise),
    }


def _remove_start_pose(patient: Patient, exercise_name: str) -> dict[str, Any]:
    """Remove an optional start pose and persist the patient hierarchy."""
    previous_exercises = copy.deepcopy(patient.exercises)
    try:
        exercise = patient.get_exercise(exercise_name)
        old_pose = exercise.start_pose
        patient.remove_start_pose(exercise_name)
        _persist()

    except ValueError as exc:
        patient.exercises = previous_exercises
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except Exception:
        patient.exercises = previous_exercises
        raise

    if old_pose is not None:
        pending_pose_images.pop(old_pose.pose_name, None)
        _delete_pose_image(old_pose.image)

    return {
        "message": "Start pose removed.",
        "exercise": _exercise_settings(exercise),
    }


def _delete_exercise_pose_images(exercise: Exercise) -> None:
    """Best-effort delete images after an exercise is removed from SQLite."""
    for pose in (exercise.start_pose, exercise.target_pose):
        if pose is None:
            continue
        pending_pose_images.pop(pose.pose_name, None)
        _delete_pose_image(pose.image)


def _delete_patient_pose_images(patient: Patient) -> None:
    """Delete all persisted and pending pose images owned by a patient."""
    for exercise in patient.exercises.values():
        _delete_exercise_pose_images(exercise)


# Discard a draft and only its in-memory images. Persisted images may belong to
# an existing exercise that this draft intended to overwrite and must remain.
def _discard_exercise_draft(patient_id: str, exercise_name: str) -> bool:
    with calibration_lock:
        draft = pending_exercise_drafts.pop(_draft_key(patient_id, exercise_name), None)
        if draft is None:
            return False
        for pose in (draft.exercise.start_pose, draft.exercise.target_pose):
            if pose is not None:
                pending_pose_images.pop(pose.pose_name, None)
        return True


def _discard_patient_exercise_drafts(patient_id: str) -> None:
    with calibration_lock:
        draft_names = [
            exercise_name
            for draft_patient_id, exercise_name in pending_exercise_drafts
            if draft_patient_id == patient_id
        ]
        for exercise_name in draft_names:
            _discard_exercise_draft(patient_id, exercise_name)


def _delete_replaced_pose_images(
    previous: Exercise | None, committed: Exercise
) -> None:
    """Best-effort remove old images no longer referenced after a commit."""
    if previous is None:
        return
    for old_pose, new_pose in (
        (previous.start_pose, committed.start_pose),
        (previous.target_pose, committed.target_pose),
    ):
        if old_pose is None:
            continue

        if new_pose is not None and new_pose.image == old_pose.image:
            continue

        _delete_pose_image(old_pose.image)


def _commit_exercise_draft(
    patient: Patient, exercise_name: str | None = None
) -> tuple[Exercise, Path]:
    """Commit one calibrated draft and its captured images."""
    with calibration_lock:
        if exercise_name is None:
            matching_keys = [
                key for key in pending_exercise_drafts if key[0] == patient.patient_id
            ]
            if len(matching_keys) != 1:
                raise HTTPException(
                    status_code=400,
                    detail="Specify which exercise calibration to save.",
                )
            key = matching_keys[0]
        else:
            key = _draft_key(patient.patient_id, exercise_name)

        draft = pending_exercise_drafts.get(key)
        if draft is None:
            raise HTTPException(
                status_code=404,
                detail=f"No calibration draft exists for exercise {key[1]!r}.",
            )

        try:
            draft.exercise.validate(require_target=True)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        previous = patient.exercises.get(draft.exercise.name)
        previous_exercises = copy.deepcopy(patient.exercises)

        pose_frames = [
            (pose, pending_pose_images[pose.pose_name])
            for pose in (draft.exercise.start_pose, draft.exercise.target_pose)
            if pose is not None and pose.pose_name in pending_pose_images
        ]

        written_images: list[Path] = []
        try:
            for pose, frame in pose_frames:
                if pose.image is None:
                    raise ValueError(f"Pose {pose.pose_name!r} has no image path.")
                written_images.append(_write_pose_image(pose.image, frame))

            committed = patient.add_exercise(
                draft.exercise,
                overwrite=draft.overwrite,
            )
            path = _persist()

        except ValueError as exc:
            for image_file in written_images:
                try:
                    image_file.unlink(missing_ok=True)
                except OSError:
                    pass
            patient.exercises = previous_exercises
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        except Exception:
            for image_file in written_images:
                try:
                    image_file.unlink(missing_ok=True)
                except OSError:
                    pass
            patient.exercises = previous_exercises
            raise

        for pose, _ in pose_frames:
            pending_pose_images.pop(pose.pose_name, None)

        _delete_replaced_pose_images(previous, committed)
        pending_exercise_drafts.pop(key, None)
        return committed, path


### Background thread to continuously obtain and render frames ###
_MATCH_HIGHLIGHT_SECONDS = 0.75
_HOLD_RELEASE_SECONDS = 0.5

def _capture_loop() -> None:
    global last_time, latest_frame, latest_result
    global latest_valid_exercise, latest_valid_exercise_time
    global previous_held_name, last_held_time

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

            held_name = None
            # A complete start->target pose exercise sequence is detected
            if decision.tap is not None:
                controller.tap(decision.tap.keystroke)
                with session_stats_lock:
                    session_stats.record(decision.tap)

                latest_valid_exercise = decision.tap.exercise_name
                latest_valid_exercise_time = now
            # A pose is currently being held
            elif decision.hold is not None:
                held_name = decision.hold.name
                # If the exercise is a standalone exercise only require the target pose
                if decision.hold.pose_type == "target":
                    # Only record the pose when the pose first becomes held
                    # to avoid duplicate counts on every camera frame
                    if held_name != previous_held_name:
                        with session_stats_lock:
                            session_stats.record(decision.hold)
                    previous_held_name = held_name
                    last_held_time = now
                    
                    latest_valid_exercise = decision.hold.exercise_name
                    latest_valid_exercise_time = now
                # Holding start pose should not trigger a match
                elif decision.hold.pose_type == "start":
                    latest_valid_exercise = None
                    latest_valid_exercise_time = 0.0
            else:
                # Avoid repeated record counts of a held target pose
                # by determining whether the user has actually let go of a pose
                if (
                    previous_held_name is not None
                    and now - last_held_time >= _HOLD_RELEASE_SECONDS
                ):
                    previous_held_name = None
                # Remove the highlight when no valid target pose is currently being detected
                # after the configured highlight duration
                if (
                    latest_valid_exercise is not None
                    and now - latest_valid_exercise_time >= _MATCH_HIGHLIGHT_SECONDS
                ):
                    latest_valid_exercise = None
            # Store the current held pose so the next transition from unmatched to match can be detected
            renderer.show_pose_name(frame, decision.best)
        elif matcher is not None:
            # Show matching feedback in the preview without arming sequences
            # or sending keyboard input before the session starts.
            matcher.match(result)
            previous_held_name = None
            latest_valid_exercise = None
        success, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if success:
            with frame_lock:
                latest_frame = buffer.tobytes()
                latest_result = result


# Start the capture loop in a daemon thread so that it dies automatically when the main program exits.
capture_thread = threading.Thread(target=_capture_loop, daemon=True)
capture_thread.start()


# Compresses OpenCV frames into MJPEG format to quickly stream live video feeds over HTTP without demanding complex processing
def _generate_mjpeg():
    while True:
        with frame_lock:
            frame = latest_frame
        if frame is None:
            time.sleep(0.01)  # no frame yet, wait a bit
            continue

        # MJPEG multipart format
        yield (b"--frame\r\n" b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")
        time.sleep(0.033)  # ~30fps cap


### Endpoints to connect to frontend ###


# Patient CRUD
@app.get("/patients")
async def list_patients() -> dict[str, Any]:
    return {
        "patients": [
            _patient_settings(patient) for patient in patient_library.patients
        ],
        "selected_patient_id": selected_patient_id,
        "persistence_error": persistence_error,
    }


@app.post("/patients", status_code=status.HTTP_201_CREATED)
async def create_patient(data: PatientCreate) -> dict[str, Any]:
    """Create a patient and persist it, restoring memory if SQLite rejects it."""
    _ensure_writable()
    with persistence_lock:
        snapshot = patient_library.snapshot()
        try:
            patient = patient_library.create_patient(**_model_data(data))
            _persist()

        except ValueError as exc:
            _restore_patient_library(snapshot)
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        except Exception:
            _restore_patient_library(snapshot)
            raise

    if selected_patient_id is None:
        _select_active_patient(patient.patient_id)

    return _patient_settings(patient)


@app.get("/patients/{patient_id}")
async def get_patient(patient_id: str) -> dict[str, Any]:
    return _patient_settings(_patient_or_404(patient_id))


@app.patch("/patients/{patient_id}")
async def update_patient(patient_id: str, data: PatientUpdate) -> dict[str, Any]:
    """Update and persist a patient with in-memory rollback on failure."""
    _ensure_writable()
    _patient_or_404(patient_id)
    with persistence_lock:
        snapshot = patient_library.snapshot()

        try:
            patient = patient_library.edit_patient(
                patient_id, **_model_data(data, exclude_unset=True)
            )
            _persist()

        except ValueError as exc:
            _restore_patient_library(snapshot)
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        except Exception:
            _restore_patient_library(snapshot)
            raise

    return _patient_settings(patient)


# Removes a patient and all its exercises. If the deleted patient is the selected one, it also resets the session and matcher.
@app.delete("/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(patient_id: str) -> Response:
    """Persistently delete a patient, then clean up its session and images."""
    global matcher, selected_patient_id, session_active

    _ensure_writable()
    patient = _patient_or_404(patient_id)
    with persistence_lock:
        snapshot = patient_library.snapshot()
        try:
            patient_library.remove_patient(patient_id)
            _persist()

        except Exception:
            _restore_patient_library(snapshot)
            raise

    if selected_patient_id == patient_id:
        session_active = False
        controller.release_all()
        sequencer.reset()

        with session_stats_lock:
            session_stats.end()
        selected_patient_id = None
        matcher = None

    _discard_patient_exercise_drafts(patient_id)
    _delete_patient_pose_images(patient)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/patients/{patient_id}/select")
async def select_patient(patient_id: str) -> dict[str, Any]:
    try:
        patient = _select_active_patient(patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "selected_patient_id": patient.patient_id,
        "patient": _patient_settings(patient),
    }


# Patient-scoped exercise routes
@app.get("/patients/{patient_id}/exercises")
def list_patient_exercises(patient_id: str) -> dict[str, Any]:
    patient = _patient_or_404(patient_id)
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
def create_patient_exercise(patient_id: str, data: ExerciseCreate) -> dict[str, Any]:
    _ensure_writable()
    exercise = _create_exercise_for_patient(_patient_or_404(patient_id), data)
    return {
        "message": "Exercise draft created. Record its target pose before saving.",
        "exercise": _exercise_settings(exercise),
    }


@app.get("/patients/{patient_id}/exercises/{exercise_name}")
def get_patient_exercise(patient_id: str, exercise_name: str) -> dict[str, Any]:
    return _exercise_settings(_exercise_or_404(patient_id, exercise_name))


@app.patch("/patients/{patient_id}/exercises/{exercise_name}")
def update_patient_exercise(
    patient_id: str, exercise_name: str, data: ExerciseUpdate
) -> dict[str, Any]:
    """Update one patient's saved exercise under the persistence lock."""
    _ensure_writable()
    with persistence_lock:
        return _exercise_settings(
            _update_exercise_for_patient(
                _patient_or_404(patient_id), exercise_name, data
            )
        )


# Removes an exercise and its pose images from a patient. If the deleted
# exercise belongs to the selected patient, it also resets session state.
@app.delete(
    "/patients/{patient_id}/exercises/{exercise_name}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_patient_exercise(patient_id: str, exercise_name: str) -> Response:
    """Persistently delete an exercise before best-effort image cleanup."""
    _ensure_writable()
    patient = _patient_or_404(patient_id)
    exercise = _exercise_or_404(patient_id, exercise_name)

    with persistence_lock:
        previous_exercises = copy.deepcopy(patient.exercises)
        try:
            patient.remove_exercise(exercise_name)
            _persist()

        except Exception:
            patient.exercises = previous_exercises
            raise

    if selected_patient_id == patient_id:
        controller.release_all()
        sequencer.reset()

    _discard_exercise_draft(patient_id, exercise_name)
    _delete_exercise_pose_images(exercise)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.delete(
    "/patients/{patient_id}/exercises/{exercise_name}/draft",
    status_code=status.HTTP_204_NO_CONTENT,
)
def discard_patient_exercise_draft(patient_id: str, exercise_name: str) -> Response:
    _patient_or_404(patient_id)
    _discard_exercise_draft(patient_id, exercise_name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/patients/{patient_id}/exercises/{exercise_name}/poses/{pose_type}")
def record_patient_exercise_pose(
    patient_id: str,
    exercise_name: str,
    pose_type: str,
) -> dict[str, Any]:
    _ensure_writable()
    return _record_pose(_patient_or_404(patient_id), exercise_name, pose_type)


# Remove an optional start pose
@app.delete("/patients/{patient_id}/exercises/{exercise_name}/poses/start")
def remove_patient_exercise_start_pose(
    patient_id: str, exercise_name: str
) -> dict[str, Any]:
    """Remove and persist one patient's optional exercise start pose."""
    _ensure_writable()
    with persistence_lock:
        return _remove_start_pose(_patient_or_404(patient_id), exercise_name)


@app.post("/patients/{patient_id}/exercises/save")
def save_patient_exercises(
    patient_id: str, data: ExerciseSave | None = None
) -> dict[str, Any]:
    """Commit a calibrated exercise draft to the patient SQLite hierarchy."""
    patient = _patient_or_404(patient_id)

    with persistence_lock:
        exercise, path = _commit_exercise_draft(
            patient, data.name if data is not None else None
        )

    return {
        "message": "Exercise saved to the patient library",
        "path": str(path),
        "patient_id": patient.patient_id,
        "exercise": _exercise_settings(exercise),
        "exercises": patient.exercise_names,
    }


# Active patient and session routes
@app.post("/patient/select")
def select_patient_body(data: PatientSelection) -> dict[str, Any]:
    try:
        patient = _select_active_patient(data.patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "selected_patient_id": patient.patient_id,
        "patient": _patient_settings(patient),
    }


@app.post("/session/start")
async def start_session(data: SessionStart | None = None) -> dict[str, Any]:
    global session_active, latest_session_report, latest_valid_exercise, previous_held_name

    if data is not None and data.patient_id is not None:
        try:
            _select_active_patient(data.patient_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    patient = _active_patient_or_409()

    # Clear any arming state left over from a previous session so the first rep
    # of this session always starts from the start pose.
    sequencer.reset()
    controller.release_all()

    previous_held_name = None
    latest_session_report = None
    latest_valid_exercise = None

    with session_stats_lock:
        session_stats.start(patient.patient_id)
        stats = session_stats.to_dict()

    session_active = True

    return {
        "started": True,
        "patient_id": patient.patient_id,
        "stats": stats,
    }


@app.post("/session/end")
async def end_session() -> dict[str, Any]:
    global session_active, latest_session_report, previous_held_name
    previous_held_name = None
    session_active = False
    controller.release_all()
    sequencer.reset()
    with session_stats_lock:
        session_stats.end()
        stats = session_stats.to_dict()

    loop = asyncio.get_running_loop()
    try:
        latest_session_report = await loop.run_in_executor(
            None, _generate_session_report
        )
    except Exception:  # report is non-critical to ending the session
        logging.exception("Failed to generate session report")
        latest_session_report = None

    return {
        "started": False,
        "patient_id": selected_patient_id,
        "stats": stats,
        "download_url": (
            "/session/stats/download" if latest_session_report is not None else None
        ),
    }


@app.get("/session/stats")
def get_session_stats() -> dict[str, Any]:
    with session_stats_lock:
        return session_stats.to_dict()


@app.get("/session/stats/download")
def download_session_stats() -> FileResponse:
    if latest_session_report is None or not latest_session_report.exists():
        raise HTTPException(
            status_code=404,
            detail="No session report is available.",
        )

    return FileResponse(
        path=latest_session_report,
        filename=latest_session_report.name,
        media_type=(
            "application/vnd.openxmlformats-officedocument." "spreadsheetml.sheet"
        ),
    )


@app.get("/match")
def get_match() -> dict[str, Any]:
    if not session_active or latest_valid_exercise is None:
        return {
            "matched": False,
            "exercise_name": None,
            "patient_id": selected_patient_id,
        }
    return {
        "matched": True,
        "exercise_name": latest_valid_exercise,
        "patient_id": selected_patient_id,
    }


# Existing frontend routes operate on the selected patient.
@app.post("/exercises")
def create_active_exercise(data: ExerciseCreate) -> dict[str, Any]:
    _ensure_writable()
    exercise = _create_exercise_for_patient(_active_patient_or_409(), data)
    return {
        "message": "Exercise draft created. Record its target pose before saving.",
        "exercise": _exercise_settings(exercise),
    }


@app.post("/exercises/{exercise_name}/poses/{pose_type}")
def record_active_exercise_pose(exercise_name: str, pose_type: str) -> dict[str, Any]:
    _ensure_writable()
    return _record_pose(_active_patient_or_409(), exercise_name, pose_type)


@app.delete("/exercises/{exercise_name}/poses/start")
def remove_active_exercise_start_pose(exercise_name: str) -> dict[str, Any]:
    """Remove and persist the active patient's optional start pose."""
    _ensure_writable()
    with persistence_lock:
        return _remove_start_pose(_active_patient_or_409(), exercise_name)


@app.delete(
    "/exercises/{exercise_name}/draft",
    status_code=status.HTTP_204_NO_CONTENT,
)
def discard_active_exercise_draft(exercise_name: str) -> Response:
    patient = _active_patient_or_409()
    _discard_exercise_draft(patient.patient_id, exercise_name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Save the current patient exercise library to SQLite.
@app.post("/exercises/save")
def save_exercises(data: ExerciseSave | None = None) -> dict[str, Any]:
    """Commit the active patient's calibrated draft to SQLite."""
    patient = _active_patient_or_409()
    with persistence_lock:
        exercise, path = _commit_exercise_draft(
            patient, data.name if data is not None else None
        )
    return {
        "message": "Exercise saved to the patient library",
        "path": str(path),
        "patient_id": patient.patient_id,
        "exercise": _exercise_settings(exercise),
        "exercises": patient.exercise_names,
    }


# Load exercises from the patient database.
@app.post("/exercises/load")
def load_exercises() -> dict[str, Any]:
    """Load the patient library from SQLite and reset the session state.

    If no database exists, return an empty list of patients.
    """
    global matcher, persistence_error, selected_patient_id

    with persistence_lock:
        try:
            loaded = patient_library.load()

        except FileNotFoundError:
            return {"message": "No saved patient library found", "patients": []}

        except (DatabaseSchemaError, ValueError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        persistence_error = None
        controller.release_all()
        sequencer.reset()

        with calibration_lock:
            pending_exercise_drafts.clear()
            pending_pose_images.clear()

        if loaded:
            _select_active_patient(loaded[0])
        else:
            selected_patient_id = None
            matcher = None

    return {"message": "Patient library loaded", "patients": loaded}


# Returns a list of exercises for the selected patient.
@app.get("/exercises")
def list_active_exercises() -> dict[str, Any]:
    patient = _active_patient_or_409()
    return {
        "patient_id": patient.patient_id,
        "exercises": [
            _exercise_settings(exercise) for exercise in patient.exercises.values()
        ],
    }


@app.get("/exercises/exists")
def active_exercise_exists(name: str) -> dict[str, bool]:
    return {"exists": name.strip() in _active_patient_or_409().exercises}


# Get an exercise for the selected patient.
@app.get("/exercises/{name}")
def get_active_exercise(name: str) -> dict[str, Any]:
    patient = _active_patient_or_409()
    return _exercise_settings(_exercise_or_404(patient.patient_id, name))


@app.patch("/exercises/{name}")
def update_active_exercise(name: str, data: ExerciseUpdate) -> dict[str, Any]:
    """Update and persist one exercise belonging to the active patient."""
    _ensure_writable()
    with persistence_lock:
        return _exercise_settings(
            _update_exercise_for_patient(_active_patient_or_409(), name, data)
        )


@app.delete("/exercises/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_active_exercise(name: str) -> Response:
    patient = _active_patient_or_409()
    return delete_patient_exercise(patient.patient_id, name)


# Toggle the 'enabled' state of a saved exercise.
@app.post("/exercises/{name}/toggle")
def toggle_active_exercise(name: str) -> dict[str, Any]:
    """Toggle and persist the active patient's exercise enabled state."""
    with persistence_lock:
        patient = _active_patient_or_409()
        exercise = _exercise_or_404(patient.patient_id, name)
        updated = _update_exercise_for_patient(
            patient, name, ExerciseUpdate(enabled=not exercise.enabled)
        )
    return {"name": updated.name, "enabled": updated.enabled}


# Video and utility routes
# Never-ending stream of JPEG frames
# Used by <img src="http://localhost:8000/video"> in HTML
@app.get("/video")
def video_feed() -> StreamingResponse:
    return StreamingResponse(
        _generate_mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame"
    )


# Flips config.mirror
@app.post("/mirror")
def toggle_mirror() -> dict[str, bool]:
    config.mirror = not config.mirror
    return {"mirror": config.mirror}


# Allows frontend to poll this every second to show a live FPS counter
# Can add other stats in the future, even if it's not part of the video stream itself.
@app.get("/status")
def get_status() -> dict[str, Any]:
    fps = len(frame_times) / sum(frame_times) if frame_times else 0.0

    with session_stats_lock:
        total_hits = session_stats.total_hits
        target_hits = dict(session_stats.target_hits)
    return {
        "fps": round(fps, 1),
        "mirror": config.mirror,
        "selected_patient_id": selected_patient_id,
        "session_active": session_active,
        "persistence_error": persistence_error,
        "session_total_hits": total_hits,
        "session_target_hits": target_hits,
    }


# Quit the app
@app.post("/quit")
def quit_app(background_tasks: BackgroundTasks) -> dict[str, str]:
    controller.release_all()
    background_tasks.add_task(os.kill, os.getpid(), signal.SIGTERM)
    return {"status": "ok", "message": "Application shutting down."}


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
            # Exclude face landmarks and finger landmarks
            if landmark in _LANDMARK_GROUPS
        ]
    }


if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")
POSE_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
SESSION_REPORT_DIR.mkdir(parents=True, exist_ok=True)
app.mount(
    "/pose_images",
    StaticFiles(directory=POSE_IMAGE_DIR),
    name="pose_images",
)


# Configures FastAPI to serve the React application.
@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)
    return {
        "error": "Frontend build not found",
        "message": "Run: npm run build -- --root frontend",
        "expected_path": str(INDEX_FILE),
    }
