"""Patient records and SQLite persistence."""

from __future__ import annotations

import copy
import re
import secrets
import string
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping

from ..config import PATIENT_LIBRARY_PATH
from .exercise import Exercise, ExercisePose, PoseType
from .landmarks import PoseLandmark, PoseResult

PATIENT_LIBRARY_VERSION = 2
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PATIENT_ID_LENGTH = 10
PATIENT_NAME_MAX_LENGTH = 50
_PATIENT_ID_ALPHABET = string.ascii_letters + string.digits


def _generate_patient_id() -> str:
    """Return a cryptographically random 10-character alphanumeric ID.

    Returns:
        str.

    """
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
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            found: Found (object).
            expected: Expected (int).
            legacy: Legacy (bool).

        Returns:
            None.

        """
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
    """Return a stripped, non-empty string.

    Args:
        value: Value (object).
        field_name: Field name (str).

    Returns:
        str.

    """
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    value = value.strip()

    if not value:
        raise ValueError(f"{field_name} is required.")

    return value


def _normalise_optional_text(value: object, field_name: str) -> str | None:
    """Return a stripped string, treating null or blank as absent.

    Args:
        value: Value (object).
        field_name: Field name (str).

    Returns:
        str | None.

    """
    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string or null.")

    return value.strip() or None


def _normalise_patient_name(value: object, field_name: str) -> str:
    """Return a required patient name no longer than the supported limit.

    Args:
        value: Value (object).
        field_name: Field name (str).

    Returns:
        str.

    """
    name = _normalise_required_text(value, field_name)
    if len(name) > PATIENT_NAME_MAX_LENGTH:
        raise ValueError(
            f"{field_name} must be {PATIENT_NAME_MAX_LENGTH} characters or fewer."
        )
    return name


def _normalise_date_of_birth(value: object) -> str:
    """Validate the required ISO YYYY-MM-DD date of birth.

    Args:
        value: Value (object).

    Returns:
        str.

    """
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
        """Normalize and validate the newly created dataclass instance.

        Returns:
            None.

        """
        self.exercises = copy.deepcopy(dict(self.exercises))
        self.validate()

    @property
    def full_name(self) -> str:
        """Return the patient's display name from first and last names.

        Returns:
            str.

        """
        return f"{self.first_name} {self.last_name}"

    @property
    def exercise_names(self) -> tuple[str, ...]:
        """Return exercise names in insertion order.

        Returns:
            tuple[str, ...].

        """
        return tuple(self.exercises)

    def validate(self, *, require_target_poses: bool = False) -> None:
        """Normalise and validate the patient and nested exercises.

        Args:
            require_target_poses: Require target poses (bool).

        Returns:
            None.

        """
        self.patient_id = _normalise_required_text(self.patient_id, "Patient ID")
        self.mrn = _normalise_required_text(self.mrn, "Medical record number")
        self.first_name = _normalise_patient_name(self.first_name, "First name")
        self.last_name = _normalise_patient_name(self.last_name, "Last name")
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
        """Return an exercise from this patient's namespace.

        Args:
            name: Resource name (str).

        Returns:
            Exercise.

        """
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
        hold_duration_seconds: float = 0.0,
        selected_landmarks: Iterable[int | PoseLandmark] | None = None,
        enabled: bool = True,
        overwrite: bool = False,
    ) -> Exercise:
        """Create an exercise whose target pose will be captured next.

        Args:
            name: Resource name (str).
            keystroke: Keystroke (str | None).
            tolerance_deg: Tolerance deg (float).
            min_match_ratio: Min match ratio (float).
            hold_duration_seconds: Hold duration seconds (float).
            selected_landmarks: Selected landmarks (Iterable[int | PoseLandmark] |
                                None).
            enabled: Desired enabled state (bool).
            overwrite: Overwrite (bool).

        Returns:
            Exercise.

        """
        name = _normalise_required_text(name, "Exercise name")
        if name in self.exercises and not overwrite:
            raise ValueError(f"An exercise named {name!r} already exists.")

        exercise = Exercise(
            name=name,
            keystroke=keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            hold_duration_seconds=hold_duration_seconds,
            selected_landmarks=(
                tuple(selected_landmarks) if selected_landmarks is not None else None
            ),
            enabled=enabled,
        )

        self.exercises[name] = exercise
        return exercise

    def add_exercise(self, exercise: Exercise, *, overwrite: bool = False) -> Exercise:
        """Add an independent copy of an existing exercise.

        Args:
            exercise: Exercise being processed (Exercise).
            overwrite: Overwrite (bool).

        Returns:
            Exercise.

        """
        exercise = copy.deepcopy(exercise)
        exercise.validate()

        if exercise.name in self.exercises and not overwrite:
            raise ValueError(f"An exercise named {exercise.name!r} already exists.")

        self._scope_template_pose_names(exercise)
        self.exercises[exercise.name] = exercise

        return exercise

    def _scope_template_pose_names(self, exercise: Exercise) -> None:
        """Give copied template poses patient-specific storage IDs.

        Args:
            exercise: Exercise being processed (Exercise).

        Returns:
            None.

        """
        if exercise.start_pose is not None:
            exercise.start_pose.pose_name = self._pose_name(exercise, "startPose")

        if exercise.target_pose is not None:
            exercise.target_pose.pose_name = self._pose_name(exercise, "targetPose")

    def _pose_name(self, exercise: Exercise, suffix: str) -> str:
        """Build name.

        Args:
            exercise: Exercise being processed (Exercise).
            suffix: Suffix (str).

        Returns:
            str.

        """
        return f"{self.patient_id}_{exercise.name}_{suffix}"

    def remove_exercise(self, name: str) -> bool:
        """Remove an exercise, returning whether it existed.

        Args:
            name: Resource name (str).

        Returns:
            bool.

        """
        return self.exercises.pop(name.strip(), None) is not None

    def rename_exercise(self, old_name: str, new_name: str) -> Exercise:
        """Rename an exercise and update its key in this patient.

        Args:
            old_name: Old name (str).
            new_name: New name (str).

        Returns:
            Exercise.

        """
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
        """Record a pose with an ID scoped to this patient and exercise.

        Args:
            exercise_name: Exercise name (str).
            pose_type: Start or target pose type (PoseType).
            result: Current pose-estimation or match result (PoseResult).
            pose_name: Pose identifier (str | None).
            image: Managed pose-image path (str | None).

        Returns:
            ExercisePose.

        """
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
        """Remove start pose.

        Args:
            exercise_name: Exercise name (str).

        Returns:
            Exercise.

        """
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
        hold_duration_seconds: float | None = None,
        enabled: bool | None = None,
    ) -> Exercise:
        """Edit exercise.

        Args:
            name: Resource name (str).
            keystroke: Keystroke (str | None).
            update_keystroke: Update keystroke (bool).
            tolerance_deg: Tolerance deg (float | None).
            min_match_ratio: Min match ratio (float | None).
            hold_duration_seconds: Hold duration seconds (float | None).
            enabled: Desired enabled state (bool | None).

        Returns:
            Exercise.

        """
        exercise = self.get_exercise(name)
        exercise.update_settings(
            keystroke=keystroke,
            update_keystroke=update_keystroke,
            tolerance_deg=tolerance_deg,
            min_match_ratio=min_match_ratio,
            hold_duration_seconds=hold_duration_seconds,
            enabled=enabled,
        )
        return exercise

    def set_selected_landmarks(
        self,
        exercise_name: str,
        selected_landmarks: Iterable[int | PoseLandmark] | None,
    ) -> Exercise:
        """Set selected landmarks.

        Args:
            exercise_name: Exercise name (str).
            selected_landmarks: Selected landmarks (Iterable[int | PoseLandmark] |
                                None).

        Returns:
            Exercise.

        """
        exercise = self.get_exercise(exercise_name)
        exercise.set_selected_landmarks(selected_landmarks)
        return exercise

    def to_dict(self) -> dict:
        """Serialize using Exercise's canonical nested schema.

        Returns:
            dict.

        """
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
        """Reconstruct a patient and reject malformed or duplicate exercises.

        Args:
            data: Validated or serialized input data (Mapping[str, object]).

        Returns:
            'Patient'.

        """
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
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            path: Filesystem or database path (str | Path).

        Returns:
            None.

        """
        self._path = Path(path)
        self._patients: dict[str, Patient] = {}

    @property
    def patients(self) -> tuple[Patient, ...]:
        """Return patients in insertion order as an immutable tuple.

        Returns:
            tuple[Patient, ...].

        """
        return tuple(self._patients.values())

    @property
    def patient_ids(self) -> tuple[str, ...]:
        """Return all patient identifiers in insertion order.

        Returns:
            tuple[str, ...].

        """
        return tuple(self._patients)

    def __len__(self) -> int:
        """Return the number of items in the collection.

        Returns:
            int.

        """
        return len(self._patients)

    def __contains__(self, patient_id: object) -> bool:
        """Check whether the collection contains the supplied identifier.

        Args:
            patient_id: Patient identifier (object).

        Returns:
            bool.

        """
        return patient_id in self._patients

    @staticmethod
    def _validate_unique_mrns(patients: Iterable[Patient]) -> None:
        """Require one patient profile per medical record number.

        Args:
            patients: Patients (Iterable[Patient]).

        Returns:
            None.

        """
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
        """Ensure mrn available.

        Args:
            patient: Patient being processed (Patient).
            exclude_patient_id: Exclude patient id (str | None).

        Returns:
            None.

        """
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
        """Create patient.

        Args:
            mrn: Mrn (str).
            first_name: First name (str).
            last_name: Last name (str).
            gender: Gender (str).
            date_of_birth: Date of birth (str).
            rehabilitation_type: Rehabilitation type (str).
            photo: Photo (str | None).
            patient_id: Patient identifier (str | None).

        Returns:
            Patient.

        """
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
        """Add patient.

        Args:
            patient: Patient being processed (Patient).

        Returns:
            Patient.

        """
        patient = copy.deepcopy(patient)
        patient.validate()

        if patient.patient_id in self._patients:
            raise ValueError(f"Patient ID {patient.patient_id!r} already exists.")

        self._ensure_mrn_available(patient)

        self._patients[patient.patient_id] = patient
        return patient

    def get_patient(self, patient_id: str) -> Patient:
        """Return patient.

        Args:
            patient_id: Patient identifier (str).

        Returns:
            Patient.

        """
        patient_id = _normalise_required_text(patient_id, "Patient ID")
        patient = self._patients.get(patient_id)

        if patient is None:
            raise ValueError(f"Patient {patient_id!r} does not exist.")

        return patient

    def find_patients_by_name(
        self, first_name: str, last_name: str | None = None
    ) -> tuple[Patient, ...]:
        """Find patients by name.

        Args:
            first_name: First name (str).
            last_name: Last name (str | None).

        Returns:
            tuple[Patient, ...].

        """
        first = first_name.strip().casefold()
        last = last_name.strip().casefold() if last_name is not None else None

        return tuple(
            patient
            for patient in self._patients.values()
            if patient.first_name.casefold() == first
            and (last is None or patient.last_name.casefold() == last)
        )

    def edit_patient(self, patient_id: str, **changes: object) -> Patient:
        """Apply a validated partial edit without changing patient identity.

        Args:
            patient_id: Patient identifier (str).
            changes: Changes (object).

        Returns:
            Patient.

        """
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
            self._ensure_mrn_available(patient, exclude_patient_id=patient.patient_id)
        except (TypeError, ValueError):
            for name, value in previous.items():
                setattr(patient, name, value)
            raise
        return patient

    def remove_patient(self, patient_id: str) -> bool:
        """Remove patient.

        Args:
            patient_id: Patient identifier (str).

        Returns:
            bool.

        """
        return self._patients.pop(patient_id.strip(), None) is not None

    def add_exercise(self, patient_id: str, exercise: Exercise) -> Exercise:
        """Add a validated exercise to the identified patient and return the stored copy.

        Args:
            patient_id: Patient identifier (str).
            exercise: Exercise being processed (Exercise).

        Returns:
            Exercise.

        """
        return self.get_patient(patient_id).add_exercise(exercise)

    def get_exercise(self, patient_id: str, exercise_name: str) -> Exercise:
        """Return one named exercise belonging to the identified patient.

        Args:
            patient_id: Patient identifier (str).
            exercise_name: Exercise name (str).

        Returns:
            Exercise.

        """
        return self.get_patient(patient_id).get_exercise(exercise_name)

    def remove_exercise(self, patient_id: str, exercise_name: str) -> bool:
        """Remove one patient exercise and report whether it existed.

        Args:
            patient_id: Patient identifier (str).
            exercise_name: Exercise name (str).

        Returns:
            bool.

        """
        return self.get_patient(patient_id).remove_exercise(exercise_name)

    def clear(self) -> None:
        """Remove every patient from the in-memory library.

        Returns:
            None.

        """
        self._patients.clear()

    def snapshot(self) -> dict[str, Patient]:
        """Return a deep copy of the current patient library for safe persistence.

        Returns:
            dict[str, Patient].

        """
        return copy.deepcopy(self._patients)

    def restore(self, snapshot: Mapping[str, Patient]) -> None:
        """Restore the patient library from a snapshot, replacing all existing patients.

        Args:
            snapshot: Patient-library state to restore (Mapping[str, Patient]).

        Returns:
            None.

        """
        self._patients = copy.deepcopy(dict(snapshot))

    @staticmethod
    def _validate_unique_pose_names(patients: Iterable[Patient]) -> None:
        """Rejects duplicate pose names across the supplied patient hierarchy.

        Args:
            patients: Patients (Iterable[Patient]).

        Returns:
            None.

        """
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
        """Validate and atomically replace the SQLite patient database.

        Args:
            path: Filesystem or database path (str | Path | None).

        Returns:
            Path.

        """
        from ..persistence.database import save_patients

        destination = Path(path) if path is not None else self._path
        self._validate_unique_mrns(self._patients.values())
        self._validate_unique_pose_names(self._patients.values())
        patients = tuple(self._patients.values())
        for patient in patients:
            patient.validate(require_target_poses=True)
        return save_patients(destination, patients)

    def load(
        self, path: str | Path | None = None, *, replace: bool = True
    ) -> tuple[str, ...]:
        """Load patients from SQLite, replacing or safely merging.

        Args:
            path: Filesystem or database path (str | Path | None).
            replace: Replace (bool).

        Returns:
            tuple[str, ...].

        """
        from ..persistence.database import load_patients

        source = Path(path) if path is not None else self._path

        loaded = {patient.patient_id: patient for patient in load_patients(source)}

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
