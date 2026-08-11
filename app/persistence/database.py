"""SQLite schema management and persistence for patient exercise data.

The database stores the complete patient hierarchy: patients, exercises,
selected landmarks, calibrated poses, and pose landmarks. Pose images remain
separate JPEG files; the database stores only their relative paths.

``save_patients`` replaces the hierarchy inside one SQLite transaction, so a
failed write leaves the previously committed snapshot intact.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Sequence

from ..domain.landmarks import Landmark, WorldLandmark
from ..domain.exercise import Exercise, ExercisePose
from ..domain.patients import Patient

SCHEMA_VERSION = 2


class DatabaseSchemaError(ValueError):
    """Raised when a database cannot be safely read or written by this build."""


class UnsupportedDatabaseError(DatabaseSchemaError):
    """Raised when the database uses an unsupported application schema version."""

    def __init__(self, found: int, expected: int = SCHEMA_VERSION) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            found: Found (int).
            expected: Expected (int).

        Returns:
            None.

        """
        self.found = found
        self.expected = expected

        super().__init__(
            f"Unsupported database schema version {found} (expected {expected})"
        )


class DatabaseNotEmptyError(ValueError):
    """Raised when an import destination already contains patient data."""


# Schema created for a new database. Changes that make an existing database
# incompatible must increment SCHEMA_VERSION and provide an explicit migration.
SCHEMA_SQL = """
CREATE TABLE patients (
    patient_id TEXT PRIMARY KEY,
    position INTEGER NOT NULL UNIQUE CHECK (position >= 0),
    mrn TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK (length(trim(mrn)) > 0),
    first_name TEXT NOT NULL CHECK (length(trim(first_name)) > 0),
    last_name TEXT NOT NULL CHECK (length(trim(last_name)) > 0),
    gender TEXT NOT NULL CHECK (length(trim(gender)) > 0),
    date_of_birth TEXT NOT NULL,
    rehabilitation_type TEXT NOT NULL
        CHECK (length(trim(rehabilitation_type)) > 0),
    photo TEXT
);

CREATE INDEX patients_name_idx
    ON patients(last_name COLLATE NOCASE, first_name COLLATE NOCASE);

CREATE TABLE exercises (
    exercise_id INTEGER PRIMARY KEY,
    patient_id TEXT NOT NULL
        REFERENCES patients(patient_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    keystroke TEXT,
    tolerance_deg REAL NOT NULL
        CHECK (tolerance_deg BETWEEN 0.0 AND 90.0),
    min_match_ratio REAL NOT NULL
        CHECK (min_match_ratio BETWEEN 0.0 AND 1.0),
    -- Seconds the target pose must stay matched before the keystroke fires.
    -- 0 means fire as soon as the pose matches.
    hold_duration_seconds REAL NOT NULL DEFAULT 0.0
        CHECK (hold_duration_seconds BETWEEN 0.0 AND 10.0),
    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1)),
    UNIQUE (patient_id, position),
    UNIQUE (patient_id, name)
);

CREATE INDEX exercises_patient_id_idx ON exercises(patient_id);

CREATE TABLE exercise_selected_landmarks (
    exercise_id INTEGER NOT NULL
        REFERENCES exercises(exercise_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    landmark_index INTEGER NOT NULL CHECK (landmark_index >= 0),
    PRIMARY KEY (exercise_id, position),
    UNIQUE (exercise_id, landmark_index)
);

CREATE TABLE exercise_poses (
    pose_id INTEGER PRIMARY KEY,
    exercise_id INTEGER NOT NULL
        REFERENCES exercises(exercise_id) ON DELETE CASCADE,
    pose_type TEXT NOT NULL CHECK (pose_type IN ('start', 'target')),
    pose_name TEXT NOT NULL UNIQUE CHECK (length(trim(pose_name)) > 0),
    image TEXT,
    UNIQUE (exercise_id, pose_type)
);

CREATE INDEX exercise_poses_exercise_id_idx
    ON exercise_poses(exercise_id);

CREATE TABLE pose_landmarks (
    pose_id INTEGER NOT NULL
        REFERENCES exercise_poses(pose_id) ON DELETE CASCADE,
    space TEXT NOT NULL CHECK (space IN ('image', 'world')),
    position INTEGER NOT NULL CHECK (position >= 0),
    landmark_index INTEGER NOT NULL CHECK (landmark_index >= 0),
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    visibility REAL,
    presence REAL,
    PRIMARY KEY (pose_id, space, landmark_index),
    UNIQUE (pose_id, space, position)
);

CREATE INDEX pose_landmarks_pose_id_idx ON pose_landmarks(pose_id);
"""

_EXPECTED_TABLES = {
    "patients",
    "exercises",
    "exercise_selected_landmarks",
    "exercise_poses",
    "pose_landmarks",
}


def _open_connection(path: Path) -> sqlite3.Connection:
    """Open a configured SQLite connection with foreign-key enforcement and a busy timeout.

    Args:
        path: Filesystem or database path (Path).

    Returns:
        sqlite3.Connection.

    """
    connection = sqlite3.connect(path, timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


@contextmanager
def connect(path: str | Path) -> Iterator[sqlite3.Connection]:
    """Yield a transactional connection and always close it afterward.

    Args:
        path: Filesystem or database path (str | Path).

    Returns:
        Iterator[sqlite3.Connection].

    """
    connection = _open_connection(Path(path))
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _application_tables(connection: sqlite3.Connection) -> set[str]:
    """Return non-internal table names from the connected database.

    Args:
        connection: Open SQLite connection (sqlite3.Connection).

    Returns:
        set[str].

    """
    return {
        row["name"]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }


def _validate_schema(connection: sqlite3.Connection) -> None:
    """Validate the current schema and basic database integrity.

    Args:
        connection: Open SQLite connection (sqlite3.Connection).

    Returns:
        None.

    """
    tables = _application_tables(connection)

    if tables != _EXPECTED_TABLES:
        missing = _EXPECTED_TABLES - tables
        unexpected = tables - _EXPECTED_TABLES
        details = []

        if missing:
            details.append(f"missing tables: {', '.join(sorted(missing))}")

        if unexpected:
            details.append(f"unexpected tables: {', '.join(sorted(unexpected))}")

        raise DatabaseSchemaError(
            "Database schema mismatch (" + "; ".join(details) + ")."
        )

    integrity = connection.execute("PRAGMA quick_check").fetchone()[0]

    if integrity != "ok":
        raise DatabaseSchemaError(f"Database integrity check failed: {integrity}")

    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise DatabaseSchemaError("Database contains invalid foreign-key references.")


def initialise_database(path: str | Path) -> Path:
    """Create a new patient database or validate an existing database.

    Args:
        path: Filesystem or database path (str | Path).

    Returns:
        Path.

    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        connection = _open_connection(path)
    except sqlite3.DatabaseError as error:
        raise DatabaseSchemaError(f"Could not open database: {error}") from error

    try:
        try:
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            tables = _application_tables(connection)

            if version == 0 and not tables:
                # Empty database; initalise schema
                with connection:
                    connection.executescript(SCHEMA_SQL)
                    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version == 1 and SCHEMA_VERSION == 2:
                # Existing databases from before hold duration existed.
                # Fill existing rows with 0 (instant match, previous behaviour).
                with connection:
                    connection.execute(
                        """
                        ALTER TABLE exercises
                        ADD COLUMN hold_duration_seconds REAL NOT NULL DEFAULT 0.0
                            CHECK (hold_duration_seconds BETWEEN 0.0 AND 10.0)
                        """
                    )
                    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version != SCHEMA_VERSION:
                if version == 0:
                    raise DatabaseSchemaError(
                        "Database is not empty but has no schema version."
                    )
                raise UnsupportedDatabaseError(version, SCHEMA_VERSION)

            _validate_schema(connection)

        except sqlite3.DatabaseError as error:
            raise DatabaseSchemaError(
                f"Could not initialise database: {error}"
            ) from error

    finally:
        connection.close()

    return path


def _insert_landmarks(
    connection: sqlite3.Connection,
    pose_id: int,
    space: str,
    landmarks: dict,
) -> None:
    """Insert ordered image- or world-space landmarks for one pose.

    Args:
        connection: Open SQLite connection (sqlite3.Connection).
        pose_id: Pose id (int).
        space: Space (str).
        landmarks: Landmarks (dict).

    Returns:
        None.

    """
    connection.executemany(
        """
        INSERT INTO pose_landmarks (
            pose_id, space, position, landmark_index,
            x, y, z, visibility, presence
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            (
                pose_id,
                space,
                position,
                landmark_index,
                landmark.x,
                landmark.y,
                landmark.z,
                landmark.visibility,
                landmark.presence,
            )
            for position, (landmark_index, landmark) in enumerate(landmarks.items())
        ),
    )


def _insert_patients(
    connection: sqlite3.Connection,
    patients: Sequence[Patient],
) -> None:
    """Insert a complete ordered patient hierarchy on one connection.

    Parent rows are inserted before their children. Foreign-key cascades remove
    child rows when the parent is deleted.

    Args:
        connection: Open SQLite connection (sqlite3.Connection).
        patients: Patients (Sequence[Patient]).

    Returns:
        None.

    """
    for patient_position, patient in enumerate(patients):
        connection.execute(
            """
            INSERT INTO patients (
                patient_id, position, mrn, first_name, last_name,
                gender, date_of_birth, rehabilitation_type, photo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient.patient_id,
                patient_position,
                patient.mrn,
                patient.first_name,
                patient.last_name,
                patient.gender,
                patient.date_of_birth,
                patient.rehabilitation_type,
                patient.photo,
            ),
        )

        for exercise_position, exercise in enumerate(patient.exercises.values()):
            cursor = connection.execute(
                """
                INSERT INTO exercises (
                    patient_id, position, name, keystroke,
                    tolerance_deg, min_match_ratio, hold_duration_seconds, enabled
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    patient.patient_id,
                    exercise_position,
                    exercise.name,
                    exercise.keystroke,
                    exercise.tolerance_deg,
                    exercise.min_match_ratio,
                    exercise.hold_duration_seconds,
                    int(exercise.enabled),
                ),
            )

            exercise_id = cursor.lastrowid
            assert exercise_id is not None, "Failed to insert exercise"

            if exercise.selected_landmarks:
                connection.executemany(
                    """
                    INSERT INTO exercise_selected_landmarks (
                        exercise_id, position, landmark_index
                    ) VALUES (?, ?, ?)
                    """,
                    (
                        (exercise_id, position, landmark_index)
                        for position, landmark_index in enumerate(
                            exercise.selected_landmarks
                        )
                    ),
                )

            for pose_type, pose in (
                ("start", exercise.start_pose),
                ("target", exercise.target_pose),
            ):
                if pose is None:
                    continue

                cursor = connection.execute(
                    """
                    INSERT INTO exercise_poses (
                        exercise_id, pose_type, pose_name, image
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        exercise_id,
                        pose_type,
                        pose.pose_name,
                        pose.image,
                    ),
                )

                pose_id = cursor.lastrowid
                assert pose_id is not None, "Failed to insert pose"

                _insert_landmarks(connection, pose_id, "image", pose.landmarks)
                _insert_landmarks(connection, pose_id, "world", pose.world_landmarks)


def save_patients(
    path: str | Path,
    patients: Sequence[Patient],
    *,
    require_empty: bool = False,
) -> Path:
    """Save a complete ordered patient hierarchy to a database.

    Args:
        path: Filesystem or database path (str | Path).
        patients: Patients (Sequence[Patient]).
        require_empty: Require empty (bool).

    Returns:
        Path.

    """
    path = initialise_database(path)

    try:
        with connect(path) as connection:
            count = connection.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM patients) +
                    (SELECT COUNT(*) FROM exercises) +
                    (SELECT COUNT(*) FROM exercise_selected_landmarks) +
                    (SELECT COUNT(*) FROM exercise_poses) +
                    (SELECT COUNT(*) FROM pose_landmarks)
                """
            ).fetchone()[0]

            if require_empty and count:
                raise DatabaseNotEmptyError(
                    f"Database {path} already contains {count} rows of patient data."
                )

            if not require_empty:
                connection.execute("DELETE FROM patients")

            _insert_patients(connection, patients)

    except sqlite3.DatabaseError as error:
        raise DatabaseSchemaError(f"Could not save patients: {error}") from error
    return path


def _read_landmarks(
    connection: sqlite3.Connection,
    pose_id: int,
    space: str,
) -> dict:
    """Load one pose's landmarks in their original order and coordinate space.

    Args:
        connection: Open SQLite connection (sqlite3.Connection).
        pose_id: Pose id (int).
        space: Space (str).

    Returns:
        dict.

    """
    landmark_type = Landmark if space == "image" else WorldLandmark
    rows = connection.execute(
        """
        SELECT landmark_index, x, y, z, visibility, presence
        FROM pose_landmarks
        WHERE pose_id = ? AND space = ?
        ORDER BY position
        """,
        (pose_id, space),
    )

    return {
        row["landmark_index"]: landmark_type(
            x=row["x"],
            y=row["y"],
            z=row["z"],
            visibility=row["visibility"],
            presence=row["presence"],
        )
        for row in rows
    }


def _read_exercise(
    connection: sqlite3.Connection,
    row: sqlite3.Row,
):
    """Reconstruct and validate one exercise and its nested pose data.

    Args:
        connection: Open SQLite connection (sqlite3.Connection).
        row: SQLite result row (sqlite3.Row).

    Returns:
        Exercise.

    """
    poses = {}
    for pose_row in connection.execute(
        """
        SELECT pose_id, pose_type, pose_name, image
        FROM exercise_poses
        WHERE exercise_id = ?
        ORDER BY CASE pose_type WHEN 'start' THEN 0 ELSE 1 END
        """,
        (row["exercise_id"],),
    ):
        pose = ExercisePose(
            pose_name=pose_row["pose_name"],
            landmarks=_read_landmarks(connection, pose_row["pose_id"], "image"),
            world_landmarks=_read_landmarks(connection, pose_row["pose_id"], "world"),
            image=pose_row["image"],
        )

        pose.validate(require_landmarks=True)
        poses[pose_row["pose_type"]] = pose

    selected_rows = connection.execute(
        """
        SELECT landmark_index
        FROM exercise_selected_landmarks
        WHERE exercise_id = ?
        ORDER BY position
        """,
        (row["exercise_id"],),
    )

    selected_values = tuple(item["landmark_index"] for item in selected_rows)

    exercise = Exercise(
        name=row["name"],
        keystroke=row["keystroke"],
        tolerance_deg=row["tolerance_deg"],
        min_match_ratio=row["min_match_ratio"],
        hold_duration_seconds=row["hold_duration_seconds"],
        enabled=bool(row["enabled"]),
        start_pose=poses.get("start"),
        target_pose=poses.get("target"),
        selected_landmarks=selected_values or None,
    )

    exercise.validate(require_target=True)
    return exercise


def load_patients(path: str | Path) -> tuple[Patient, ...]:
    """Load and validate the complete patient hierarchy.

    Args:
        path: Filesystem or database path (str | Path).

    Returns:
        tuple[Patient, ...].

    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Database file {path} does not exist.")

    initialise_database(path)

    patients = []
    try:
        with connect(path) as connection:
            for patient_row in connection.execute(
                "SELECT * FROM patients ORDER BY position"
            ):
                exercises = {}
                for exercise_row in connection.execute(
                    "SELECT * FROM exercises WHERE patient_id = ? ORDER BY position",
                    (patient_row["patient_id"],),
                ):
                    exercise = _read_exercise(connection, exercise_row)
                    exercises[exercise.name] = exercise

                patients.append(
                    Patient(
                        patient_id=patient_row["patient_id"],
                        mrn=patient_row["mrn"],
                        first_name=patient_row["first_name"],
                        last_name=patient_row["last_name"],
                        gender=patient_row["gender"],
                        date_of_birth=patient_row["date_of_birth"],
                        rehabilitation_type=patient_row["rehabilitation_type"],
                        photo=patient_row["photo"],
                        exercises=exercises,
                    )
                )

    except sqlite3.DatabaseError as error:
        raise DatabaseSchemaError(f"Could not load patients: {error}") from error

    except (IndexError, KeyError, TypeError) as error:
        raise DatabaseSchemaError(
            f"Patient database contains invalid data: {error}"
        ) from error

    return tuple(patients)
