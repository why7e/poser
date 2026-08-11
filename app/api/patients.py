"""Patient CRUD and patient-scoped exercise routes."""

from __future__ import annotations

import copy
from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel

from .exercises import ExerciseCreate, ExerciseSave, ExerciseUpdate


class _ServerProxy:
    def __getattr__(self, name: str) -> Any:
        """Resolve a backend attribute lazily to avoid circular imports.

        Args:
            name: Resource name (str).

        Returns:
            Any.

        """
        from . import server as backend

        return getattr(backend, name)

    def __setattr__(self, name: str, value: Any) -> None:
        """Forward backend state mutations instead of shadowing them locally."""
        from . import server as backend

        setattr(backend, name, value)


server = _ServerProxy()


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


router = APIRouter()


@router.get("/patients")
async def list_patients() -> dict[str, Any]:
    """List patients.

    Returns:
        dict[str, Any].

    """
    return {
        "patients": [
            server._patient_settings(patient)
            for patient in server.patient_library.patients
        ],
        "selected_patient_id": server.selected_patient_id,
        "persistence_error": server.persistence_error,
    }


@router.post("/patients", status_code=status.HTTP_201_CREATED)
async def create_patient(data: PatientCreate) -> dict[str, Any]:
    """Create patient.

    Args:
        data: Validated or serialized input data (PatientCreate).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    with server.persistence_lock:
        snapshot = server.patient_library.snapshot()
        try:
            patient = server.patient_library.create_patient(**server._model_data(data))
            server._persist()
        except ValueError as exc:
            server._restore_patient_library(snapshot)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception:
            server._restore_patient_library(snapshot)
            raise

    if server.selected_patient_id is None:
        server._select_active_patient(patient.patient_id)
    return server._patient_settings(patient)


@router.get("/patients/{patient_id}")
async def get_patient(patient_id: str) -> dict[str, Any]:
    """Return patient.

    Args:
        patient_id: Patient identifier (str).

    Returns:
        dict[str, Any].

    """
    return server._patient_settings(server._patient_or_404(patient_id))


@router.patch("/patients/{patient_id}")
async def update_patient(patient_id: str, data: PatientUpdate) -> dict[str, Any]:
    """Apply and persist validated patient changes, returning the updated settings.

    Args:
        patient_id: Patient identifier (str).
        data: Validated or serialized input data (PatientUpdate).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    server._patient_or_404(patient_id)
    with server.persistence_lock:
        snapshot = server.patient_library.snapshot()
        try:
            patient = server.patient_library.edit_patient(
                patient_id, **server._model_data(data, exclude_unset=True)
            )
            server._persist()
        except ValueError as exc:
            server._restore_patient_library(snapshot)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception:
            server._restore_patient_library(snapshot)
            raise
    return server._patient_settings(patient)


@router.delete("/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(patient_id: str) -> Response:
    """Delete patient.

    Args:
        patient_id: Patient identifier (str).

    Returns:
        Response.

    """
    server._ensure_writable()
    patient = server._patient_or_404(patient_id)
    with server.persistence_lock:
        snapshot = server.patient_library.snapshot()
        try:
            server.patient_library.remove_patient(patient_id)
            server._persist()
        except Exception:
            server._restore_patient_library(snapshot)
            raise

    if server.selected_patient_id == patient_id:
        server.session.end(
            matcher=server.matcher,
            controller=server.controller,
            sequencer=server.sequencer,
        )
        server.selected_patient_id = None
        server.matcher = None

    server._discard_patient_exercise_drafts(patient_id)
    server._delete_patient_pose_images(patient)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/patients/{patient_id}/select")
async def select_patient(patient_id: str) -> dict[str, Any]:
    """Select patient.

    Args:
        patient_id: Patient identifier (str).

    Returns:
        dict[str, Any].

    """
    try:
        patient = server._select_active_patient(patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "selected_patient_id": patient.patient_id,
        "patient": server._patient_settings(patient),
    }


@router.get("/patients/{patient_id}/exercises")
def list_patient_exercises(patient_id: str) -> dict[str, Any]:
    """List patient exercises.

    Args:
        patient_id: Patient identifier (str).

    Returns:
        dict[str, Any].

    """
    patient = server._patient_or_404(patient_id)
    return {
        "patient_id": patient.patient_id,
        "exercises": [
            server._exercise_settings(exercise)
            for exercise in patient.exercises.values()
        ],
    }


@router.post(
    "/patients/{patient_id}/exercises",
    status_code=status.HTTP_201_CREATED,
)
def create_patient_exercise(patient_id: str, data: ExerciseCreate) -> dict[str, Any]:
    """Create patient exercise.

    Args:
        patient_id: Patient identifier (str).
        data: Validated or serialized input data (ExerciseCreate).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    exercise = server._create_exercise_for_patient(
        server._patient_or_404(patient_id), data
    )
    return {
        "message": "Exercise draft created. Record its target pose before saving.",
        "exercise": server._exercise_settings(exercise),
    }


@router.get("/patients/{patient_id}/exercises/{exercise_name}")
def get_patient_exercise(patient_id: str, exercise_name: str) -> dict[str, Any]:
    """Return patient exercise.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).

    Returns:
        dict[str, Any].

    """
    return server._exercise_settings(server._exercise_or_404(patient_id, exercise_name))


@router.patch("/patients/{patient_id}/exercises/{exercise_name}")
def update_patient_exercise(
    patient_id: str,
    exercise_name: str,
    data: ExerciseUpdate,
) -> dict[str, Any]:
    """Update patient exercise.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).
        data: Validated or serialized input data (ExerciseUpdate).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    with server.persistence_lock:
        exercise = server._update_exercise_for_patient(
            server._patient_or_404(patient_id), exercise_name, data
        )
    return server._exercise_settings(exercise)


@router.delete(
    "/patients/{patient_id}/exercises/{exercise_name}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_patient_exercise(patient_id: str, exercise_name: str) -> Response:
    """Delete patient exercise.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).

    Returns:
        Response.

    """
    server._ensure_writable()
    patient = server._patient_or_404(patient_id)
    exercise = server._exercise_or_404(patient_id, exercise_name)
    with server.persistence_lock:
        previous_exercises = copy.deepcopy(patient.exercises)
        try:
            patient.remove_exercise(exercise_name)
            server._persist()
        except Exception:
            patient.exercises = previous_exercises
            raise

    if server.selected_patient_id == patient_id:
        server.controller.release_all()
        server.sequencer.reset()
    server._discard_exercise_draft(patient_id, exercise_name)
    server._delete_exercise_pose_images(exercise)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/patients/{patient_id}/exercises/{exercise_name}/draft",
    status_code=status.HTTP_204_NO_CONTENT,
)
def discard_patient_exercise_draft(patient_id: str, exercise_name: str) -> Response:
    """Discard patient exercise draft.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).

    Returns:
        Response.

    """
    server._patient_or_404(patient_id)
    server._discard_exercise_draft(patient_id, exercise_name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/patients/{patient_id}/exercises/{exercise_name}/poses/{pose_type}")
def record_patient_exercise_pose(
    patient_id: str, exercise_name: str, pose_type: str
) -> dict[str, Any]:
    """Record patient exercise pose.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).
        pose_type: Start or target pose type (str).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    return server._record_pose(
        server._patient_or_404(patient_id), exercise_name, pose_type
    )


@router.delete("/patients/{patient_id}/exercises/{exercise_name}/poses/start")
def remove_patient_exercise_start_pose(
    patient_id: str, exercise_name: str
) -> dict[str, Any]:
    """Remove patient exercise start pose.

    Args:
        patient_id: Patient identifier (str).
        exercise_name: Exercise name (str).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    with server.persistence_lock:
        return server._remove_start_pose(
            server._patient_or_404(patient_id), exercise_name
        )


@router.post("/patients/{patient_id}/exercises/save")
def save_patient_exercises(
    patient_id: str, data: ExerciseSave | None = None
) -> dict[str, Any]:
    """Save patient exercises.

    Args:
        patient_id: Patient identifier (str).
        data: Validated or serialized input data (ExerciseSave | None).

    Returns:
        dict[str, Any].

    """
    patient = server._patient_or_404(patient_id)
    with server.persistence_lock:
        exercise, path = server._commit_exercise_draft(
            patient, data.name if data is not None else None
        )
    return {
        "message": "Exercise saved to the patient library",
        "path": str(path),
        "patient_id": patient.patient_id,
        "exercise": server._exercise_settings(exercise),
        "exercises": patient.exercise_names,
    }
