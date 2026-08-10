"""FastAPI server for patient management and the live pose session."""

from __future__ import annotations

import copy
import os
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import cv2
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ..config import AppConfig
from ..domain.exercise import Exercise, PoseType
from ..domain.patients import Patient, PatientLibrary
from ..paths import resource_dir, user_data_path
from ..persistence.database import DatabaseSchemaError
from ..pose.pipeline import PosePipeline
from ..pose.pose_matcher import PoseMatcher
from ..pose.pose_sequencer import PoseSequencer
from ..pose.renderer import SkeletonRenderer
from ..services.calibration import CalibrationService, ExerciseDraft
from ..services.input_controller import InputController
from ..services.session import SessionService

# Create FastAPI app to communicate with the frontend
_DEV_FRONTEND_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_DEV_FRONTEND_ORIGINS),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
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


class _PatientExerciseView:
    """Expose only one patient's exercises to the existing matcher."""

    def __init__(self, patient: Patient) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            patient: Patient being processed (Patient).

        Returns:
            None.

        """
        self._patient = patient

    @property
    def exercises(self) -> tuple[Exercise, ...]:
        """Return the active patient's exercises through the interface expected by PoseMatcher.

        Returns:
            tuple[Exercise, ...].

        """
        return tuple(self._patient.exercises.values())


def _fields_set(model: Any) -> set[str]:
    """Return explicitly supplied Pydantic fields across supported Pydantic versions.

    Args:
        model: Model (Any).

    Returns:
        set[str].

    """
    fields = getattr(model, "model_fields_set", None)
    if fields is None:
        fields = getattr(model, "__fields_set__", set())
    return set(fields)


def _model_data(model: Any, *, exclude_unset: bool = False) -> dict[str, Any]:
    """Serialize a Pydantic request model across supported Pydantic versions.

    Args:
        model: Model (Any).
        exclude_unset: Exclude unset (bool).

    Returns:
        dict[str, Any].

    """
    if hasattr(model, "model_dump"):
        return model.model_dump(exclude_unset=exclude_unset)
    return model.dict(exclude_unset=exclude_unset)


def _exercise_settings(exercise: Exercise) -> dict[str, Any]:
    """Fields the settings page needs (no skeleton landmarks).

    Args:
        exercise: Exercise being processed (Exercise).

    Returns:
        dict[str, Any].

    """
    return {
        "name": exercise.name,
        "keystroke": exercise.keystroke,
        "tolerance_deg": exercise.tolerance_deg,
        "min_match_ratio": exercise.min_match_ratio,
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
    """Serialize a patient and their exercise settings for API responses.

    Args:
        patient: Patient being processed (Patient).

    Returns:
        dict[str, Any].

    """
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

session = SessionService()
calibration = CalibrationService()

# Compatibility aliases for diagnostics and tests that inspect draft state.
pending_pose_images = calibration.images
pending_exercise_drafts = calibration.drafts
calibration_lock = calibration.lock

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
    """Return a unique URL path for a newly captured pose image.

    Returns:
        str.

    """
    return f"pose_images/{uuid4().hex}.jpg"


def _pose_image_file(image: str | None) -> Path | None:
    """Resolve a stored image URL to a file in the managed image directory.

    Args:
        image: Managed pose-image path (str | None).

    Returns:
        Path | None.

    """
    if image is None:
        return None
    return POSE_IMAGE_DIR / Path(image).name


def _write_pose_image(image: str, contents: bytes) -> Path:
    """Atomically write a new immutable pose image and return its final path.

    Args:
        image: Managed pose-image path (str).
        contents: Encoded file contents (bytes).

    Returns:
        Path.

    """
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
    """Best-effort delete a pose image that is no longer referenced by SQLite.

    Args:
        image: Managed pose-image path (str | None).

    Returns:
        None.

    """
    image_file = _pose_image_file(image)
    if image_file is None:
        return
    try:
        image_file.unlink(missing_ok=True)
    except OSError:
        pass


def _safe_filename(value: str) -> str:
    """Convert text into a filename-safe value.

    Args:
        value: Value (str).

    Returns:
        str.

    """
    safe = "".join(
        character if character.isalnum() or character in {"-", "_"} else "_"
        for character in value.strip()
    )
    return safe.strip("_") or "patient"


def _generate_session_report() -> Path:
    """Generate session report.

    Returns:
        Path.

    """
    with session.lock:
        if session.stats.started_at is None:
            raise ValueError("No session statistics are available.")
        stats = session.stats.copy()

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
    """Ensure writable.

    Returns:
        None.

    """
    if persistence_error is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Patient persistence is locked because the existing database is "
                f"incompatible or malformed: {persistence_error}"
            ),
        )


def _patient_or_404(patient_id: str) -> Patient:
    """Return the requested patient or raises an HTTP 404 response.

    Args:
        patient_id: Patient identifier (str).

    Returns:
        Patient.

    """
    try:
        return patient_library.get_patient(patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _exercise_or_404(patient_id: str, exercise_name: str) -> Exercise:
    """Return the requested patient exercise or raises an HTTP 404 response.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).

    Returns:
        Exercise.

    """
    try:
        return patient_library.get_exercise(patient_id, exercise_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _draft_key(patient_id: str, exercise_name: str) -> tuple[str, str]:
    """Build the canonical patient-scoped calibration-draft key.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).

    Returns:
        tuple[str, str].

    """
    return patient_id, exercise_name.strip()


def _draft_or_404(patient_id: str, exercise_name: str) -> ExerciseDraft:
    """Return the requested calibration draft or raises an HTTP 404 response.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).

    Returns:
        ExerciseDraft.

    """
    draft = calibration.get(patient_id, exercise_name)
    if draft is None:
        raise HTTPException(
            status_code=404,
            detail=f"No calibration draft exists for exercise {exercise_name!r}.",
        )
    return draft


def _active_patient_or_409() -> Patient:
    """Return the selected patient or raises an HTTP 409 response when no patient is active.

    Returns:
        Patient.

    """
    if selected_patient_id is None:
        raise HTTPException(
            status_code=409,
            detail="No patient is selected.",
        )
    return _patient_or_404(selected_patient_id)


def _select_active_patient(patient_id: str) -> Patient:
    """Select active patient.

    Args:
        patient_id: Patient identifier (str).

    Returns:
        Patient.

    """
    global matcher, selected_patient_id

    patient = patient_library.get_patient(patient_id)
    if selected_patient_id != patient.patient_id:
        controller.release_all()
        sequencer.reset()
    selected_patient_id = patient.patient_id
    matcher = PoseMatcher(_PatientExerciseView(patient), config.matcher)
    return patient


def _persist() -> Path:
    """Persist the patient library to SQLite and return the database path.

    Returns:
        Path.

    """
    _ensure_writable()
    try:
        return patient_library.save()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _restore_patient_library(snapshot: dict[str, Patient]) -> None:
    """Restore memory after a failed SQLite save and refresh the matcher.

    Args:
        snapshot: Patient-library state to restore (dict[str, Patient]).

    Returns:
        None.

    """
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
    """Update logical pose names while retaining immutable image filenames.

    Args:
        patient: Patient being processed (Patient).
        exercise: Exercise being processed (Exercise).
        new_exercise_name: New exercise name (str).

    Returns:
        None.

    """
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
        calibration.rename_capture(old_pose_name, new_pose_name)

        pose.pose_name = new_pose_name


# Create an exercise draft without exposing it through the patient library.
def _create_exercise_for_patient(patient: Patient, data: Any) -> Exercise:
    """Create an isolated exercise calibration draft using validated API settings.

    Args:
        patient: Patient being processed (Patient).
        data: Validated or serialized input data (Any).

    Returns:
        Exercise.

    """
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
        data.hold_duration_seconds if data.hold_duration_seconds is not None else 0.0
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
        calibration.replace(
            patient.patient_id,
            exercise,
            overwrite=data.overwrite,
        )
    return exercise


def _update_exercise_for_patient(patient: Patient, name: str, body: Any) -> Exercise:
    """Update one patient's saved exercise under the persistence lock.

    Args:
        patient: Patient being processed (Patient).
        name: Resource name (str).
        body: Validated request fields to apply (Any).

    Returns:
        Exercise.

    """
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
    """Record pose.

    Args:
        patient: Patient being processed (Patient).
        exercise_name: Exercise name (str).
        pose_type: Start or target pose type (str).

    Returns:
        dict[str, Any].

    """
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
            calibration.capture(pose.pose_name, frame)
            pose.image = _new_pose_image()

    return {
        "message": "Pose recorded. Save exercises to persist the calibration.",
        "pose": pose.to_dict(),
        "exercise": _exercise_settings(draft.exercise),
    }


def _remove_start_pose(patient: Patient, exercise_name: str) -> dict[str, Any]:
    """Remove an optional start pose and persist the patient hierarchy.

    Args:
        patient: Patient being processed (Patient).
        exercise_name: Exercise name (str).

    Returns:
        dict[str, Any].

    """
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
    """Best-effort delete images after an exercise is removed from SQLite.

    Args:
        exercise: Exercise being processed (Exercise).

    Returns:
        None.

    """
    for pose in (exercise.start_pose, exercise.target_pose):
        if pose is None:
            continue
        pending_pose_images.pop(pose.pose_name, None)
        _delete_pose_image(pose.image)


def _delete_patient_pose_images(patient: Patient) -> None:
    """Delete all persisted and pending pose images owned by a patient.

    Args:
        patient: Patient being processed (Patient).

    Returns:
        None.

    """
    for exercise in patient.exercises.values():
        _delete_exercise_pose_images(exercise)


# Discard a draft and only its in-memory images. Persisted images may belong to
# an existing exercise that this draft intended to overwrite and must remain.
def _discard_exercise_draft(patient_id: str, exercise_name: str) -> bool:
    """Discard the named calibration draft and report whether it existed.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).

    Returns:
        bool.

    """
    return calibration.discard(patient_id, exercise_name)


def _discard_patient_exercise_drafts(patient_id: str) -> None:
    """Discard patient exercise drafts.

    Args:
        patient_id: Patient identifier (str).

    Returns:
        None.

    """
    calibration.discard_patient(patient_id)


def _delete_replaced_pose_images(
    previous: Exercise | None, committed: Exercise
) -> None:
    """Best-effort remove old images no longer referenced after a commit.

    Args:
        previous: Previous (Exercise | None).
        committed: Committed (Exercise).

    Returns:
        None.

    """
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
    """Commit one calibrated draft and its captured images.

    Args:
        patient: Patient being processed (Patient).
        exercise_name: Exercise name (str | None).

    Returns:
        tuple[Exercise, Path].

    """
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
    """Capture, match, render, and JPEG-encode frames until the camera pipeline stops.

    Returns:
        None.

    """
    global last_time, latest_frame, latest_result

    for frame, result in pipeline.stream():
        now = time.monotonic()
        frame_times.append(now - last_time)
        last_time = now
        fps = len(frame_times) / sum(frame_times) if frame_times else 0.0
        frame = renderer.draw(frame, result, mirror=config.mirror)
        renderer.draw_fps(frame, fps)

        if session.active and matcher is not None:
            ranked = matcher.rank(result)
            decision = sequencer.update(ranked)
            controller.update(decision.hold)
            if decision.tap is not None:
                controller.tap(decision.tap.keystroke)
            session.record_decision(
                decision,
                now,
                highlight_seconds=_MATCH_HIGHLIGHT_SECONDS,
                release_seconds=_HOLD_RELEASE_SECONDS,
            )
            renderer.show_pose_name(frame, decision.best)
        else:
            session.clear_match_state()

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
    """Yield the latest JPEG frame using MJPEG multipart boundaries at approximately 30 FPS.

    Returns:
        iterator of bytes.

    """
    while True:
        with frame_lock:
            frame = latest_frame
        if frame is None:
            time.sleep(0.01)  # no frame yet, wait a bit
            continue

        # MJPEG multipart format
        yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")
        time.sleep(0.033)  # ~30fps cap


from . import exercises, patients, sessions, video

app.include_router(patients.router)
app.include_router(exercises.router)
app.include_router(sessions.router)
app.include_router(video.router)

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
    """Serve the React entry point for client-side routes, or explains how to build it.

    Args:
        full_path: Client-side application path (str).

    Returns:
        FileResponse or error dict.

    """
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)
    return {
        "error": "Frontend build not found",
        "message": "Run: npm run build -- --root frontend",
        "expected_path": str(INDEX_FILE),
    }
