"""Exercise routes operating on the selected patient."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel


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


class ExerciseCreate(BaseModel):
    name: str
    keystroke: str | None = None
    tolerance_deg: float | None = None
    min_match_ratio: float | None = None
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


router = APIRouter()


@router.post("/exercises")
def create_active_exercise(data: ExerciseCreate) -> dict[str, Any]:
    """Create a calibration draft for the active patient and return its settings.

    Args:
        data: Validated or serialized input data (ExerciseCreate).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    exercise = server._create_exercise_for_patient(
        server._active_patient_or_409(), data
    )
    return {
        "message": "Exercise draft created. Record its target pose before saving.",
        "exercise": server._exercise_settings(exercise),
    }


@router.post("/exercises/{exercise_name}/poses/{pose_type}")
def record_active_exercise_pose(exercise_name: str, pose_type: str) -> dict[str, Any]:
    """Record active exercise pose.

    Args:
        exercise_name: Exercise name (str).
        pose_type: Start or target pose type (str).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    return server._record_pose(
        server._active_patient_or_409(), exercise_name, pose_type
    )


@router.delete("/exercises/{exercise_name}/poses/start")
def remove_active_exercise_start_pose(exercise_name: str) -> dict[str, Any]:
    """Remove active exercise start pose.

    Args:
        exercise_name: Exercise name (str).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    with server.persistence_lock:
        return server._remove_start_pose(server._active_patient_or_409(), exercise_name)


@router.delete(
    "/exercises/{exercise_name}/draft",
    status_code=status.HTTP_204_NO_CONTENT,
)
def discard_active_exercise_draft(exercise_name: str) -> Response:
    """Discard the active patient's named calibration draft and return an empty response.

    Args:
        exercise_name: Exercise name (str).

    Returns:
        Response.

    """
    patient = server._active_patient_or_409()
    server._discard_exercise_draft(patient.patient_id, exercise_name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/exercises/save")
def save_exercises(
    data: ExerciseSave | None = None,
) -> dict[str, Any]:
    """Commit the selected active patient calibration and return the persisted exercise details.

    Args:
        data: Validated or serialized input data (ExerciseSave | None).

    Returns:
        dict[str, Any].

    """
    patient = server._active_patient_or_409()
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


@router.post("/exercises/load")
def load_exercises() -> dict[str, Any]:
    """Load exercises.

    Returns:
        dict[str, Any].

    """
    with server.persistence_lock:
        try:
            loaded = server.patient_library.load()
        except FileNotFoundError:
            return {"message": "No saved patient library found", "patients": []}
        except (server.DatabaseSchemaError, ValueError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        server.persistence_error = None
        server.controller.release_all()
        server.sequencer.reset()
        server.calibration.clear()

        if loaded:
            server._select_active_patient(loaded[0])
        else:
            server.selected_patient_id = None
            server.matcher = None
    return {"message": "Patient library loaded", "patients": loaded}


@router.get("/exercises")
def list_active_exercises() -> dict[str, Any]:
    """List active exercises.

    Returns:
        dict[str, Any].

    """
    patient = server._active_patient_or_409()
    return {
        "patient_id": patient.patient_id,
        "exercises": [
            server._exercise_settings(exercise)
            for exercise in patient.exercises.values()
        ],
    }


@router.get("/exercises/exists")
def active_exercise_exists(name: str) -> dict[str, bool]:
    """Report whether the active patient owns an exercise with the supplied name.

    Args:
        name: Resource name (str).

    Returns:
        dict[str, bool].

    """
    return {"exists": name.strip() in server._active_patient_or_409().exercises}


@router.get("/exercises/{name}")
def get_active_exercise(name: str) -> dict[str, Any]:
    """Return active exercise.

    Args:
        name: Resource name (str).

    Returns:
        dict[str, Any].

    """
    patient = server._active_patient_or_409()
    return server._exercise_settings(server._exercise_or_404(patient.patient_id, name))


@router.patch("/exercises/{name}")
def update_active_exercise(name: str, data: ExerciseUpdate) -> dict[str, Any]:
    """Update active exercise.

    Args:
        name: Resource name (str).
        data: Validated or serialized input data (ExerciseUpdate).

    Returns:
        dict[str, Any].

    """
    server._ensure_writable()
    with server.persistence_lock:
        exercise = server._update_exercise_for_patient(
            server._active_patient_or_409(), name, data
        )
    return server._exercise_settings(exercise)


@router.delete("/exercises/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_active_exercise(name: str) -> Response:
    """Delete active exercise.

    Args:
        name: Resource name (str).

    Returns:
        Response.

    """
    from . import patients

    patient = server._active_patient_or_409()
    return patients.delete_patient_exercise(patient.patient_id, name)


@router.post("/exercises/{name}/toggle")
def toggle_active_exercise(name: str) -> dict[str, Any]:
    """Toggle active exercise.

    Args:
        name: Resource name (str).

    Returns:
        dict[str, Any].

    """
    with server.persistence_lock:
        patient = server._active_patient_or_409()
        exercise = server._exercise_or_404(patient.patient_id, name)
        updated = server._update_exercise_for_patient(
            patient,
            name,
            ExerciseUpdate(enabled=not exercise.enabled),
        )
    return {"name": updated.name, "enabled": updated.enabled}
