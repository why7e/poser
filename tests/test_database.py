import sqlite3

import pytest

from app.persistence.database import (
    DatabaseNotEmptyError,
    DatabaseSchemaError,
    SCHEMA_VERSION,
    UnsupportedDatabaseError,
    connect,
    initialise_database,
    load_patients,
    save_patients,
)
from app.domain.exercise import DEFAULT_MATCH_CONNECTIONS
from app.domain.landmarks import Landmark, PoseLandmark, PoseResult, WorldLandmark
from app.domain.patients import Patient


CONNECTED_PAIR = DEFAULT_MATCH_CONNECTIONS[0]


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "patients.db"


def _make_landmarks(count=len(PoseLandmark)):
    return tuple(
        Landmark(
            x=0.01 * index,
            y=0.02 * index,
            z=0.0,
            visibility=0.5 + 0.001 * index,
            presence=0.9 - 0.001 * index,
        )
        for index in range(1, count + 1)
    )


def _make_world_landmarks(count=len(PoseLandmark)):
    return tuple(
        WorldLandmark(
            x=0.1 * index,
            y=0.2 * index,
            z=0.3 * index,
            visibility=0.5 + 0.001 * index,
            presence=0.9 - 0.001 * index,
        )
        for index in range(1, count + 1)
    )


def _make_pose_result():
    return PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=_make_landmarks(),
        world_landmarks=_make_world_landmarks(),
    )


def _make_patient(
    patient_id,
    mrn,
    first_name,
    last_name,
    *,
    exercise_names=("armUp",),
    with_start_pose=True,
    photo=None,
    selected_landmarks=CONNECTED_PAIR,
):
    patient = Patient(
        patient_id=patient_id,
        mrn=mrn,
        first_name=first_name,
        last_name=last_name,
        gender="male",
        date_of_birth="1990-01-01",
        rehabilitation_type="shoulder",
        photo=photo,
    )

    for name in exercise_names:
        patient.create_exercise(
            name, keystroke="space", selected_landmarks=selected_landmarks
        )
        if with_start_pose:
            patient.record_pose(name, "start", _make_pose_result())
        patient.record_pose(name, "target", _make_pose_result(), image=f"{name}.jpg")

    return patient


@pytest.fixture
def batman():
    def _make(**kw):
        return _make_patient("batman", "MRN-0001", "Bruce", "Wayne", **kw)
    
    return _make


@pytest.fixture
def superman():
    def _make(**kw):
        return _make_patient("superman", "MRN-0002", "Clark", "Kent", **kw)
    
    return _make

# region initialise_database tests

# check that a fresh path gets the file, correct user_version, and all five tables
def test_initialise_creates_schema(db_path):
    initialise_database(db_path)

    assert db_path.exists()
    with connect(db_path) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }

    assert version == SCHEMA_VERSION
    assert tables == {
        "patients",
        "exercises",
        "exercise_selected_landmarks",
        "exercise_poses",
        "pose_landmarks",
    }


# check that parent directories are created if they don't exist yet
def test_initialise_creates_missing_directories(tmp_path):
    path = tmp_path / "nested" / "deeper" / "patients.db"

    initialise_database(path)

    assert path.exists()


# check that calling initialise twice on an existing database is safe
def test_initialise_is_idempotent(db_path, batman):
    initialise_database(db_path)
    save_patients(db_path, [batman()])
    initialise_database(db_path)

    assert load_patients(db_path)[0].patient_id == "batman"


# check that a database from a future build is rejected with the right version info
def test_initialise_raises_on_unsupported_version(db_path):
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE patients (patient_id TEXT);
            PRAGMA user_version = 99;
            """
        )
    finally:
        conn.close()

    with pytest.raises(UnsupportedDatabaseError) as error:
        initialise_database(db_path)

    assert error.value.found == 99
    assert error.value.expected == SCHEMA_VERSION


# check that a non-empty database with no version is rejected rather than written into
def test_initialise_raises_on_unversioned_nonempty_database(db_path):
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE unrelated (id INTEGER)")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(DatabaseSchemaError):
        initialise_database(db_path)


# check that a missing table is caught
def test_initialise_raises_on_missing_table(db_path):
    initialise_database(db_path)
    with connect(db_path) as conn:
        conn.execute("DROP TABLE pose_landmarks")
        conn.commit()

    with pytest.raises(DatabaseSchemaError, match="missing tables"):
        initialise_database(db_path)


# check that an extra table is also caught
def test_initialise_raises_on_unexpected_table(db_path):
    initialise_database(db_path)
    with connect(db_path) as conn:
        conn.execute("CREATE TABLE intruder (id INTEGER)")
        conn.commit()

    with pytest.raises(DatabaseSchemaError, match="unexpected tables"):
        initialise_database(db_path)


# check that a garbage file raises DatabaseSchemaError rather than a bare sqlite3 error
def test_initialise_raises_on_corrupt_file(db_path):
    db_path.write_bytes(b"this is not a database")

    with pytest.raises(DatabaseSchemaError):
        initialise_database(db_path)

# endregion

# region save and load round trip tests

# check that a single patient saves and loads back equal
def test_round_trip_single_patient(db_path, batman):
    save_patients(db_path, [batman()])

    assert load_patients(db_path) == (batman(),)


# check that two patients come back in the right order
def test_round_trip_preserves_patient_order(db_path, batman, superman):
    save_patients(db_path, [superman(), batman()])
    restored = load_patients(db_path)

    assert [p.patient_id for p in restored] == ["superman", "batman"]

DESCENDING_PAIR = (PoseLandmark.RIGHT_ELBOW, PoseLandmark.RIGHT_SHOULDER)

def test_round_trip_preserves_landmark_order(db_path, batman):
    save_patients(db_path, [batman(selected_landmarks=DESCENDING_PAIR)])
    restored = load_patients(db_path)[0].exercises["armUp"].target_pose
    assert list(restored.landmarks.keys()) == [lm.value for lm in DESCENDING_PAIR]

# check that landmark ordering survives independent of index value
def test_round_trip_preserves_landmark_order_connected_pair(db_path, batman):
    save_patients(db_path, [batman()])
    restored = load_patients(db_path)[0].exercises["armUp"].target_pose

    assert list(restored.landmarks.keys()) == list(CONNECTED_PAIR)


# check that image and world landmarks don't cross-contaminate
def test_round_trip_preserves_landmark_types(db_path, batman):
    save_patients(db_path, [batman()])
    pose = load_patients(db_path)[0].exercises["armUp"].target_pose

    assert all(isinstance(lm, Landmark) for lm in pose.landmarks.values())
    assert all(isinstance(lm, WorldLandmark) for lm in pose.world_landmarks.values())


# check that patient photo remains None if it was None, and that pose image filename is preserved
def test_round_trip_nullables(db_path, batman):
    save_patients(db_path, [batman(photo=None)])
    patient = load_patients(db_path)[0]
    exercise = patient.exercises["armUp"]

    assert patient.photo is None
    assert exercise.target_pose.image == "armUp.jpg"


# check that enabled=False comes back as False and not 0
def test_round_trip_enabled_false(db_path, batman):
    patient = batman()
    patient.edit_exercise("armUp", enabled=False)
    save_patients(db_path, [patient])

    restored = load_patients(db_path)[0].exercises["armUp"]

    assert restored.enabled is False


# check that the same exercise name across two patients works because pose names are patient-scoped
def test_round_trip_same_exercise_name_across_patients(db_path, batman, superman):
    save_patients(db_path, [batman(), superman()])
    restored = load_patients(db_path)

    assert all("armUp" in p.exercises for p in restored)
    pose_names = {p.exercises["armUp"].target_pose.pose_name for p in restored}
    assert len(pose_names) == 2

# check that an exercise with no start pose saves and loads with only the target
def test_round_trip_exercise_without_start_pose(db_path, batman):
    save_patients(db_path, [batman(with_start_pose=False)])
    exercise = load_patients(db_path)[0].exercises["armUp"]

    assert exercise.start_pose is None
    assert exercise.target_pose is not None

# check that a non-null photo round trips correctly
def test_round_trip_photo(db_path, batman):
    save_patients(db_path, [batman(photo="photo.jpg")])
    patient = load_patients(db_path)[0]
    assert patient.photo == "photo.jpg"

# endregion

# region overwrite tests

# check that saving twice replaces the first set of data
def test_save_overwrites_existing_data(db_path, batman, superman):
    save_patients(db_path, [batman()])
    save_patients(db_path, [superman()])
    restored = load_patients(db_path)

    assert len(restored) == 1
    assert restored[0].patient_id == "superman"


# check that a failed save leaves the previous snapshot intact
def test_failed_save_leaves_previous_snapshot(db_path, batman, superman):
    save_patients(db_path, [batman()])

    # duplicate patient_id, so the second insert fails after the first has written rows
    with pytest.raises(DatabaseSchemaError, match="Could not save patients"):
        save_patients(db_path, [superman(), superman()])

    restored = load_patients(db_path)
    assert [p.patient_id for p in restored] == ["batman"]

# check that overwriting leaves no orphan rows in any child table
def test_save_overwrites_leaves_no_orphan_rows(db_path, batman):
    save_patients(db_path, [batman()])
    save_patients(db_path, [])

    with connect(db_path) as conn:
        for table in (
            "patients",
            "exercises",
            "exercise_selected_landmarks",
            "exercise_poses",
            "pose_landmarks",
        ):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0

# endregion

# region require_empty tests

# check that require_empty=True succeeds on a fresh database
def test_require_empty_succeeds_on_empty_database(db_path, batman):
    save_patients(db_path, [batman()], require_empty=True)

    assert load_patients(db_path)[0].patient_id == "batman"


# check that require_empty=True refuses to write into a database that already has data
def test_require_empty_raises_when_database_has_data(db_path, batman, superman):
    save_patients(db_path, [batman()])

    with pytest.raises(DatabaseNotEmptyError):
        save_patients(db_path, [superman()], require_empty=True)

    assert load_patients(db_path)[0].patient_id == "batman"

# check that require_empty=True succeeds on an initialised but rowless database
def test_require_empty_succeeds_on_initialised_empty_database(db_path, batman):
    initialise_database(db_path)
    save_patients(db_path, [batman()], require_empty=True)
    assert load_patients(db_path)[0].patient_id == "batman"

# endregion

# region load_patients tests

# check that loading from a missing file raises FileNotFoundError
def test_load_raises_when_file_missing(db_path):
    with pytest.raises(FileNotFoundError):
        load_patients(db_path)


# check that loading from a corrupt file raises DatabaseSchemaError
def test_load_raises_on_corrupt_file(db_path):
    db_path.write_bytes(b"this is not a database")

    with pytest.raises(DatabaseSchemaError):
        load_patients(db_path)

# check that load rejects a database from a future build
def test_load_raises_on_unsupported_version(db_path):
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE patients (patient_id TEXT);
            PRAGMA user_version = 99;
            """
        )
    finally:
        conn.close()

    with pytest.raises(UnsupportedDatabaseError):
        load_patients(db_path)

# endregion