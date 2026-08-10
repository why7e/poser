"""One-time importer for the legacy version-2 patient JSON file."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from .config import PATIENT_LIBRARY_PATH
from .persistence.database import save_patients
from .domain.patients import (
    PATIENT_LIBRARY_VERSION,
    IncompatiblePatientLibraryError,
    Patient,
    PatientLibrary,
)

ROOT_DIR = Path(__file__).resolve().parent.parent

LEGACY_PATIENT_LIBRARY_PATH = ROOT_DIR / "data" / "patients.json"


@dataclass(frozen=True, slots=True)
class MigrationResult:
    patients: int
    exercises: int
    poses: int
    landmarks: int
    source: Path
    destination: Path

    def __str__(self) -> str:
        """Return the human-readable string representation.

        Returns:
            str.

        """
        return (
            f"Migrated {self.patients} patients, {self.exercises} exercises, "
            f"{self.poses} poses, and {self.landmarks} landmarks to "
            f"{self.destination}. The source JSON was left unchanged."
        )


def _load_legacy_patients(path: Path) -> tuple[Patient, ...]:
    """Load legacy patients.

    Args:
        path: Filesystem or database path (Path).

    Returns:
        tuple[Patient, ...].

    """
    try:
        with path.open(encoding="utf-8") as source:
            payload = json.load(source)
    except json.JSONDecodeError as error:
        raise ValueError(f"Malformed patient JSON: {error}") from error

    if not isinstance(payload, dict):
        raise ValueError("Patient library must be a JSON object.")

    version = payload.get("version")

    if "poses" in payload or "exercises" in payload:
        raise IncompatiblePatientLibraryError(version, legacy=True)

    if version != PATIENT_LIBRARY_VERSION:
        raise IncompatiblePatientLibraryError(version)

    raw_patients = payload.get("patients")
    if not isinstance(raw_patients, list):
        raise ValueError("Patient library 'patients' must be a JSON list.")

    patients = tuple(Patient.from_dict(record) for record in raw_patients)
    patient_ids = [patient.patient_id for patient in patients]
    if len(patient_ids) != len(set(patient_ids)):
        raise ValueError("Patient JSON contains duplicate patient IDs.")

    PatientLibrary._validate_unique_mrns(patients)
    PatientLibrary._validate_unique_pose_names(patients)
    for patient in patients:
        patient.validate(require_target_poses=True)
    return patients


def migrate_json_to_sqlite(
    json_path: str | Path = LEGACY_PATIENT_LIBRARY_PATH,
    database_path: str | Path = PATIENT_LIBRARY_PATH,
) -> MigrationResult:
    """Import a validated JSON hierarchy into an empty SQLite database.

    Args:
        json_path: Json path (str | Path).
        database_path: Database path (str | Path).

    Returns:
        MigrationResult.

    """
    source = Path(json_path)
    destination = Path(database_path)
    patients = _load_legacy_patients(source)

    if destination.exists():
        save_patients(destination, patients, require_empty=True)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                prefix=f".{destination.name}.",
                suffix=".tmp",
                dir=destination.parent,
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)

            save_patients(temporary_path, patients, require_empty=True)
            os.replace(temporary_path, destination)
            temporary_path = None
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    exercise_count = 0
    pose_count = 0
    landmark_count = 0
    for patient in patients:
        exercise_count += len(patient.exercises)
        for exercise in patient.exercises.values():
            for pose in (exercise.start_pose, exercise.target_pose):
                if pose is None:
                    continue
                pose_count += 1
                landmark_count += len(pose.landmarks)
                landmark_count += len(pose.world_landmarks)

    return MigrationResult(
        patients=len(patients),
        exercises=exercise_count,
        poses=pose_count,
        landmarks=landmark_count,
        source=source,
        destination=destination,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Parse migration CLI arguments, performs the import, and return a process exit code.

    Args:
        argv: Command-line arguments; use process arguments when omitted (Sequence[str]
              | None).

    Returns:
        int.

    """
    parser = argparse.ArgumentParser(
        description="Migrate a version-2 patient JSON file to SQLite."
    )
    parser.add_argument(
        "--json",
        type=Path,
        default=LEGACY_PATIENT_LIBRARY_PATH,
        dest="json_path",
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=PATIENT_LIBRARY_PATH,
        dest="database_path",
    )
    arguments = parser.parse_args(argv)
    print(migrate_json_to_sqlite(arguments.json_path, arguments.database_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
