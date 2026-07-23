"""Patient records and versioned JSON persistence."""

from __future__ import annotations

import copy
import json
import os
import re
import secrets
import string
import tempfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping

from .config import PATIENT_LIBRARY_PATH
from .exercise import Exercise, ExercisePose, PoseType
from .landmarks import PoseLandmark, PoseResult

PATIENT_LIBRARY_VERSION = 2
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PATIENT_ID_LENGTH = 10
_PATIENT_ID_ALPHABET = string.ascii_letters + string.digits


def _generate_patient_id() -> str:
    """Return a cryptographically random 10-character alphanumeric ID."""
    return "".join(
        secrets.choice(_PATIENT_ID_ALPHABET) for _ in range(PATIENT_ID_LENGTH)
    )


class IncompatiblePatientLibraryError(ValueError):
    """Raised when a patient file uses an unsupported schema."""

    def __init__(
        self,
        found: object,
        expected: int = PATIENT_LIBRARY_VERSION,
        *,
        legacy: bool = False,
    ) -> None:
        self.found = found
        self.expected = expected
        if legacy:
            hint = (
                "the file is a legacy pose/exercise library without stable "
                "patient identities; it was left untouched for manual migration"
            )

        elif isinstance(found, int) and found > expected:
            hint = "the file was written by a newer build; please update the app"

        else:
            hint = "the file uses an older or unsupported patient schema"
        super().__init__(
            f"Unsupported patient library schema version {found!r} "
            f"(expected {expected}): {hint}."
        )


def _normalise_required_text(value: object, field_name: str) -> str:
    """Return a stripped, non-empty string."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    value = value.strip()

    if not value:
        raise ValueError(f"{field_name} is required.")
    
    return value


def _normalise_optional_text(value: object, field_name: str) -> str | None:
    """Return a stripped string, treating null or blank as absent."""
    if value is None:
        return None
    
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string or null.")
    
    return value.strip() or None


def _normalise_date_of_birth(value: object) -> str:
    """Validate the required ISO YYYY-MM-DD date of birth."""
    value = _normalise_required_text(value, "Date of birth")
    if not _ISO_DATE_RE.fullmatch(value):
        raise ValueError("Date of birth must use ISO YYYY-MM-DD format.")
    
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Date of birth must be a valid ISO YYYY-MM-DD date.") from exc
    
    if parsed > date.today():
        raise ValueError("Date of birth cannot be in the future.")
    
    return value


@dataclass(slots=True)
class Patient:
    """A patient and the exercises owned by that patient."""

    patient_id: str
    mrn: str
    first_name: str
    last_name: str
    gender: str
    date_of_birth: str
    rehabilitation_type: str
    photo: str | None = None
    exercises: dict[str, Exercise] = field(default_factory=dict)


    def __post_init__(self) -> None:
        self.exercises = copy.deepcopy(dict(self.exercises))
        self.validate()


    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


    @property
    def exercise_names(self) -> tuple[str, ...]:
        """Return exercise names in insertion order."""
        return tuple(self.exercises)


    def validate(self, *, require_target_poses: bool = False) -> None:
        """Normalise and validate the patient and nested exercises."""
        self.patient_id = _normalise_required_text(self.patient_id, "Patient ID")
        self.mrn = _normalise_required_text(self.mrn, "Medical record number")
        self.first_name = _normalise_required_text(self.first_name, "First name")
        self.last_name = _normalise_required_text(self.last_name, "Last name")
        self.gender = _normalise_required_text(self.gender, "Gender")
        self.date_of_birth = _normalise_date_of_birth(self.date_of_birth)
        self.rehabilitation_type = _normalise_required_text(
            self.rehabilitation_type, "Rehabilitation type"
        )

        self.photo = _normalise_optional_text(self.photo, "Photo")

        exercises: dict[str, Exercise] = {}
        for key, exercise in self.exercises.items():
            if not isinstance(exercise, Exercise):
                raise ValueError(f"Exercise {key!r} is not a valid Exercise.")
            exercise.validate(require_target=require_target_poses)

            if exercise.name in exercises:
                raise ValueError(f"Duplicate exercise name {exercise.name!r}.")
            
            exercises[exercise.name] = exercise
        self.exercises = exercises


    def get_exercise(self, name: str) -> Exercise:
        """Return an exercise from this patient's namespace."""
        name = _normalise_required_text(name, "Exercise name")
        exercise = self.exercises.get(name)

        if exercise is None:
            raise ValueError(
                f"Exercise {name!r} does not exist for patient {self.patient_id!r}."
            )
        
        return exercise


    def create_exercise(
        self,
        name: str,
        *,
        keystroke: str | None = None,
        tolerance_deg: float = 20.0,
        min_match_ratio: float = 0.8,
        selected_landmarks: Iterable[int | PoseLandmark] | None = None,
        enabled: bool = True,
        overwrite: bool = False,
    ) -> Exercise:
        """Create an exercise whose target pose will be captured next."""
        name = _normalise_required_text(name, "Exercise name")
        if name in self.exercises and not overwrite:
            raise ValueError(f"An exercise named {name!r} already exists.")
        
        exercise = Exercise(
            name=name,
            keystroke=keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            selected_landmarks=(
                tuple(selected_landmarks)
                if selected_landmarks is not None
                else None
            ),
            enabled=enabled,
        )

        self.exercises[name] = exercise
        return exercise


    def add_exercise(
        self, exercise: Exercise, *, overwrite: bool = False
    ) -> Exercise:
        """Add an independent copy of an existing exercise."""
        exercise = copy.deepcopy(exercise)
        exercise.validate()

        if exercise.name in self.exercises and not overwrite:
            raise ValueError(f"An exercise named {exercise.name!r} already exists.")
        
        self._scope_template_pose_names(exercise)
        self.exercises[exercise.name] = exercise

        return exercise


    def _scope_template_pose_names(self, exercise: Exercise) -> None:
        """Give copied template poses patient-specific storage IDs."""
        if exercise.start_pose is not None:
            exercise.start_pose.pose_name = self._pose_name(exercise, "startPose")

        if exercise.target_pose is not None:
            exercise.target_pose.pose_name = self._pose_name(exercise, "targetPose")


    def _pose_name(self, exercise: Exercise, suffix: str) -> str:
        return f"{self.patient_id}_{exercise.name}_{suffix}"


    def remove_exercise(self, name: str) -> bool:
        """Remove an exercise, returning whether it existed."""
        return self.exercises.pop(name.strip(), None) is not None


    def rename_exercise(self, old_name: str, new_name: str) -> Exercise:
        """Rename an exercise and update its key in this patient."""
        exercise = self.get_exercise(old_name)
        new_name = _normalise_required_text(new_name, "Exercise name")

        if new_name in self.exercises and new_name != exercise.name:
            raise ValueError(f"An exercise named {new_name!r} already exists.")
        
        if new_name == exercise.name:
            return exercise
        
        del self.exercises[exercise.name]
        exercise.name = new_name
        self.exercises[new_name] = exercise
        return exercise


    def record_pose(
        self,
        exercise_name: str,
        pose_type: PoseType,
        result: PoseResult,
        *,
        pose_name: str | None = None,
        image: str | None = None,
    ) -> ExercisePose:
        """Record a pose with an ID scoped to this patient and exercise."""
        exercise = self.get_exercise(exercise_name)

        if pose_type not in ("start", "target"):
            raise ValueError("pose_type must be either 'start' or 'target'.")
        
        suffix = "startPose" if pose_type == "start" else "targetPose"

        custom_name = _normalise_optional_text(pose_name, "Pose name")
        if custom_name is None:
            resolved_name = self._pose_name(exercise, suffix)
        else:
            prefix = f"{self.patient_id}_{exercise.name}_"
            resolved_name = (
                custom_name
                if custom_name.startswith(prefix)
                else f"{prefix}{custom_name}"
            )

        return exercise.record_pose(
            pose_type,
            result,
            pose_name=resolved_name,
            image=image,
        )


    def remove_start_pose(self, exercise_name: str) -> Exercise:
        exercise = self.get_exercise(exercise_name)
        exercise.remove_start_pose()
        return exercise


    def edit_exercise(
        self,
        name: str,
        *,
        keystroke: str | None = None,
        update_keystroke: bool = False,
        tolerance_deg: float | None = None,
        min_match_ratio: float | None = None,
        enabled: bool | None = None,
    ) -> Exercise:
        exercise = self.get_exercise(name)
        exercise.update_settings(
            keystroke=keystroke,
            update_keystroke=update_keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            enabled=enabled,
        )
        return exercise


    def set_selected_landmarks(
        self,
        exercise_name: str,
        selected_landmarks: Iterable[int | PoseLandmark] | None,
    ) -> Exercise:
        exercise = self.get_exercise(exercise_name)
        exercise.set_selected_landmarks(selected_landmarks)
        return exercise


    def to_dict(self) -> dict:
        """Serialize using Exercise's canonical nested schema."""
        self.validate()
        return {
            "patient_id": self.patient_id,
            "mrn": self.mrn,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "gender": self.gender,
            "date_of_birth": self.date_of_birth,
            "rehabilitation_type": self.rehabilitation_type,
            "photo": self.photo,
            "exercises": [exercise.to_dict() for exercise in self.exercises.values()],
        }


    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "Patient":
        """Reconstruct a patient and reject malformed or duplicate exercises."""
        if not isinstance(data, Mapping):
            raise ValueError("Each patient record must be a JSON object.")
        
        raw_exercises = data.get("exercises", [])

        if not isinstance(raw_exercises, list):
            raise ValueError("Patient exercises must be a JSON list.")

        exercises: dict[str, Exercise] = {}
        for raw_exercise in raw_exercises:
            if not isinstance(raw_exercise, dict):
                raise ValueError("Each exercise record must be a JSON object.")
            exercise = Exercise.from_dict(raw_exercise)

            if exercise.name in exercises:
                raise ValueError(f"Duplicate exercise name {exercise.name!r}.")
            exercises[exercise.name] = exercise

        required = (
            "patient_id",
            "mrn",
            "first_name",
            "last_name",
            "gender",
            "date_of_birth",
            "rehabilitation_type",
        )

        missing = next((field for field in required if field not in data), None)

        if missing is not None:
            raise ValueError(f"Patient record is missing field {missing!r}.")
        
        return cls(
            patient_id=data["patient_id"],  
            mrn=data["mrn"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            gender=data["gender"],
            date_of_birth=data["date_of_birth"],
            rehabilitation_type=data["rehabilitation_type"],
            photo=data.get("photo"),
            exercises=exercises,
        )


class PatientLibrary:
    """Own and persist the complete insertion-ordered patient collection."""

    def __init__(self, path: str | Path = PATIENT_LIBRARY_PATH) -> None:
        self._path = Path(path)
        self._patients: dict[str, Patient] = {}


    @property
    def patients(self) -> tuple[Patient, ...]:
        return tuple(self._patients.values())


    @property
    def patient_ids(self) -> tuple[str, ...]:
        return tuple(self._patients)


    def __len__(self) -> int:
        return len(self._patients)


    def __contains__(self, patient_id: object) -> bool:
        return patient_id in self._patients


    @staticmethod
    def _validate_unique_mrns(patients: Iterable[Patient]) -> None:
        """Require one patient profile per medical record number."""
        patients_by_mrn: dict[str, Patient] = {}
        for patient in patients:
            key = patient.mrn.casefold()
            existing = patients_by_mrn.get(key)
            if existing is not None:
                raise ValueError(
                    f"{patient.mrn} already assigned to Patient "
                    f"{existing.first_name} {existing.last_name}"
                )
            patients_by_mrn[key] = patient


    def _ensure_mrn_available(
        self, patient: Patient, *, exclude_patient_id: str | None = None
    ) -> None:
        for existing in self._patients.values():
            if existing.patient_id == exclude_patient_id:
                continue
            if existing.mrn.casefold() == patient.mrn.casefold():
                raise ValueError(
                    f"{patient.mrn} already assigned to Patient "
                    f"{existing.first_name} {existing.last_name}"
                )


    def create_patient(
        self,
        *,
        mrn: str,
        first_name: str,
        last_name: str,
        gender: str,
        date_of_birth: str,
        rehabilitation_type: str,
        photo: str | None = None,
        patient_id: str | None = None,
    ) -> Patient:
        if patient_id is None:
            # Collisions are extraordinarily unlikely, but never allow one to
            # overwrite or reject an otherwise valid new patient.
            for _ in range(100):
                candidate = _generate_patient_id()
                if candidate not in self._patients:
                    patient_id = candidate
                    break
            else:
                raise RuntimeError("Unable to generate a unique patient ID.")

        patient = Patient(
            patient_id=patient_id,
            mrn=mrn,
            first_name=first_name,
            last_name=last_name,
            gender=gender,
            date_of_birth=date_of_birth,
            rehabilitation_type=rehabilitation_type,
            photo=photo,
        )

        if patient.patient_id in self._patients:
            raise ValueError(f"Patient ID {patient.patient_id!r} already exists.")

        self._ensure_mrn_available(patient)
        
        self._patients[patient.patient_id] = patient
        return patient


    def add_patient(self, patient: Patient) -> Patient:
        patient = copy.deepcopy(patient)
        patient.validate()

        if patient.patient_id in self._patients:
            raise ValueError(f"Patient ID {patient.patient_id!r} already exists.")

        self._ensure_mrn_available(patient)
        
        self._patients[patient.patient_id] = patient
        return patient


    def get_patient(self, patient_id: str) -> Patient:
        patient_id = _normalise_required_text(patient_id, "Patient ID")
        patient = self._patients.get(patient_id)

        if patient is None:
            raise ValueError(f"Patient {patient_id!r} does not exist.")
        
        return patient


    def find_patients_by_name(
        self, first_name: str, last_name: str | None = None
    ) -> tuple[Patient, ...]:
        first = first_name.strip().casefold()
        last = last_name.strip().casefold() if last_name is not None else None

        return tuple(
            patient
            for patient in self._patients.values()
            if patient.first_name.casefold() == first
            and (last is None or patient.last_name.casefold() == last)
        )


    def edit_patient(self, patient_id: str, **changes: object) -> Patient:
        """Apply a validated partial edit without changing patient identity."""
        patient = self.get_patient(patient_id)
        editable = {
            "mrn",
            "first_name",
            "last_name",
            "gender",
            "date_of_birth",
            "rehabilitation_type",
            "photo",
        }
        unknown = set(changes) - editable
        if unknown:
            raise ValueError(f"Unsupported patient fields: {sorted(unknown)!r}.")

        previous = {name: getattr(patient, name) for name in editable}
        try:
            for name, value in changes.items():
                setattr(patient, name, value)
            patient.validate()
            self._ensure_mrn_available(
                patient, exclude_patient_id=patient.patient_id
            )
        except (TypeError, ValueError):
            for name, value in previous.items():
                setattr(patient, name, value)
            raise
        return patient


    def remove_patient(self, patient_id: str) -> bool:
        return self._patients.pop(patient_id.strip(), None) is not None


    def add_exercise(self, patient_id: str, exercise: Exercise) -> Exercise:
        return self.get_patient(patient_id).add_exercise(exercise)


    def get_exercise(self, patient_id: str, exercise_name: str) -> Exercise:
        return self.get_patient(patient_id).get_exercise(exercise_name)


    def remove_exercise(self, patient_id: str, exercise_name: str) -> bool:
        return self.get_patient(patient_id).remove_exercise(exercise_name)


    def clear(self) -> None:
        self._patients.clear()


    @staticmethod
    def _validate_unique_pose_names(patients: Iterable[Patient]) -> None:
        pose_names: set[str] = set()
        for patient in patients:
            for exercise in patient.exercises.values():
                for pose in (exercise.start_pose, exercise.target_pose):
                    if pose is None:
                        continue
                    if pose.pose_name in pose_names:
                        raise ValueError(f"Duplicate pose ID {pose.pose_name!r}.")
                    pose_names.add(pose.pose_name)


    def save(self, path: str | Path | None = None) -> Path:
        """Validate and atomically replace the versioned JSON file."""
        destination = Path(path) if path is not None else self._path
        patient_data = [patient.to_dict() for patient in self._patients.values()]
        self._validate_unique_mrns(self._patients.values())
        self._validate_unique_pose_names(self._patients.values())

        payload = {
            "version": PATIENT_LIBRARY_VERSION,
            "patients": patient_data,
        }

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=destination.parent,
                prefix=f".{destination.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                json.dump(payload, temporary, indent=2)
                temporary.write("\n")
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, destination)
        
        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise

        return destination


    def load(
        self, path: str | Path | None = None, *, replace: bool = True
    ) -> tuple[str, ...]:
        """Load and validate a patient file, replacing or safely merging."""
        source = Path(path) if path is not None else self._path

        with source.open(encoding="utf-8") as file:
            payload = json.load(file)
        
        if not isinstance(payload, dict):
            raise ValueError("Patient library must be a JSON object.")
        
        version = payload.get("version")
        
        if version != PATIENT_LIBRARY_VERSION:
            raise IncompatiblePatientLibraryError(
                version,
                legacy="poses" in payload or "exercises" in payload,
            )
        
        raw_patients = payload.get("patients")

        if not isinstance(raw_patients, list):
            raise ValueError("Patient library 'patients' must be a JSON list.")

        loaded: dict[str, Patient] = {}

        for raw_patient in raw_patients:
            patient = Patient.from_dict(raw_patient)
            if patient.patient_id in loaded:
                raise ValueError(f"Duplicate patient ID {patient.patient_id!r}.")
            
            loaded[patient.patient_id] = patient

        self._validate_unique_mrns(loaded.values())
        self._validate_unique_pose_names(loaded.values())

        if replace:
            self._patients = loaded
        else:
            duplicate_ids = set(self._patients).intersection(loaded)

            if duplicate_ids:
                duplicate = next(iter(duplicate_ids))
                raise ValueError(f"Patient ID {duplicate!r} already exists.")
            
            combined = {**self._patients, **loaded}
            self._validate_unique_mrns(combined.values())
            self._validate_unique_pose_names(combined.values())
            self._patients = combined
        return tuple(loaded)
