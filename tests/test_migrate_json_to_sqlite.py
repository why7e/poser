import json
import sqlite3

import pytest

from app import migrate_json_to_sqlite as migrate_module
from app.persistence.database import (
    DatabaseNotEmptyError,
    DatabaseSchemaError,
    UnsupportedDatabaseError,
    initialise_database,
    load_patients,
)
from app.domain.exercise import DEFAULT_MATCH_CONNECTIONS
from app.domain.landmarks import Landmark, PoseLandmark, PoseResult, WorldLandmark
from app.migrate_json_to_sqlite import (
    MigrationResult,
    _load_legacy_patients,
    main,
    migrate_json_to_sqlite,
)
from app.domain.patients import (
    PATIENT_LIBRARY_VERSION,
    IncompatiblePatientLibraryError,
    Patient,
)

# a pair of directly connected body joints, taken from the module's own bone list
CONNECTED_PAIR = DEFAULT_MATCH_CONNECTIONS[0]


# HELPER function to make a full skeleton of image-space landmarks
def _make_landmarks(count=len(PoseLandmark)):
    return tuple(
        Landmark(
            x=0.01 * index,
            y=0.02 * index,
            z=0.0,
            visibility=1.0,
            presence=1.0,
        )
        for index in range(count)
    )


# HELPER function to make a full skeleton of world-space landmarks
def _make_world_landmarks(count=len(PoseLandmark)):
    return tuple(
        WorldLandmark(
            x=0.1 * index,
            y=0.2 * index,
            z=0.3 * index,
            visibility=1.0,
            presence=1.0,
        )
        for index in range(count)
    )


# HELPER function to make a detected pose result carrying both coordinate spaces
def _make_pose_result():
    return PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=_make_landmarks(),
        world_landmarks=_make_world_landmarks(),
    )


# HELPER function, creating a fully calibrated patient, ready to serialise
def _make_patient(
    patient_id="01",
    mrn="01",
    first_name="Bruce",
    last_name="Wayne",
    *,
    exercise_names=("armUp",),
    with_start_pose=True,
):
    patient = Patient(
        patient_id=patient_id,
        mrn=mrn,
        first_name=first_name,
        last_name=last_name,
        gender="male",
        date_of_birth="1990-01-01",
        rehabilitation_type="shoulder",
        photo="bruce.jpg",
    )

    for name in exercise_names:
        patient.create_exercise(
            name, keystroke="space", selected_landmarks=CONNECTED_PAIR
        )
        if with_start_pose:
            patient.record_pose(name, "start", _make_pose_result())
        patient.record_pose(name, "target", _make_pose_result(), image=f"{name}.jpg")

    return patient


# HELPER function to write a legacy patient library JSON file
def _write_legacy_json(path, patients, *, version=PATIENT_LIBRARY_VERSION, **extra):
    payload = {
        "version": version,
        "patients": [patient.to_dict() for patient in patients],
        **extra,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return path


# HELPER function to write an arbitrary payload as the legacy library
def _write_payload(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")

    return path


# HELPER function to return the source and destination paths for a migration, along with the patients
def _migration_paths(tmp_path, patients=None):
    patients = (_make_patient(),) if patients is None else patients
    source = _write_legacy_json(tmp_path / "patients.json", patients)

    return source, tmp_path / "patients.db", patients


# HELPER function to return the names of all entries in a directory, sorted for comparison
def _directory_entries(path):
    return sorted(entry.name for entry in path.iterdir())


# region successful migration tests

# check that a migration creates the database and reports what it moved
def test_migrate_creates_database_and_reports_counts(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)

    result = migrate_json_to_sqlite(source, destination)

    assert destination.exists()
    assert isinstance(result, MigrationResult)
    assert result.patients == 1
    assert result.exercises == 1
    assert result.poses == 2
    assert result.source == source
    assert result.destination == destination


# check that the migrated hierarchy, make sure that nothing is silently dropped or reshaped in transit
def test_migrate_round_trips_the_patient_hierarchy(tmp_path):
    source, destination, patients = _migration_paths(
        tmp_path, (_make_patient(exercise_names=("jump", "crouch")),)
    )

    migrate_json_to_sqlite(source, destination)

    assert load_patients(destination) == patients


# check that every scalar on a patient survives, including the optional photo
def test_migrate_preserves_patient_fields(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)

    migrate_json_to_sqlite(source, destination)
    restored = load_patients(destination)[0]

    assert restored.patient_id == "01"
    assert restored.mrn == "01"
    assert restored.full_name == "Bruce Wayne"
    assert restored.gender == "male"
    assert restored.date_of_birth == "1990-01-01"
    assert restored.rehabilitation_type == "shoulder"
    assert restored.photo == "bruce.jpg"


# check that exercise settings and the landmark selection survive
def test_migrate_preserves_exercise_settings(tmp_path):
    patient = _make_patient()
    patient.edit_exercise(
        "armUp", tolerance_deg=12.5, min_match_ratio=0.55, enabled=False
    )
    source, destination, _ = _migration_paths(tmp_path, (patient,))

    migrate_json_to_sqlite(source, destination)
    exercise = load_patients(destination)[0].exercises["armUp"]

    assert exercise.keystroke == "space"
    assert exercise.tolerance_deg == 12.5
    assert exercise.min_match_ratio == 0.55
    assert exercise.enabled is False
    assert exercise.selected_landmarks == CONNECTED_PAIR


# check that both coordinate spaces and the image path survive on a pose
def test_migrate_preserves_pose_landmarks_and_image(tmp_path):
    source, destination, patients = _migration_paths(tmp_path)

    migrate_json_to_sqlite(source, destination)
    restored = load_patients(destination)[0].exercises["armUp"]
    original = patients[0].exercises["armUp"]

    assert restored.target_pose.pose_name == original.target_pose.pose_name
    assert restored.target_pose.image == "armUp.jpg"
    assert restored.target_pose.landmarks == original.target_pose.landmarks
    assert restored.target_pose.world_landmarks == original.target_pose.world_landmarks
    assert all(
        isinstance(landmark, WorldLandmark)
        for landmark in restored.target_pose.world_landmarks.values()
    )


# check that an exercise with no start pose migrates with only the target
def test_migrate_handles_exercise_without_start_pose(tmp_path):
    source, destination, _ = _migration_paths(
        tmp_path, (_make_patient(with_start_pose=False),)
    )

    result = migrate_json_to_sqlite(source, destination)
    exercise = load_patients(destination)[0].exercises["armUp"]

    assert result.poses == 1
    assert exercise.start_pose is None
    assert exercise.target_pose is not None


# check that patient and exercise insertion order survives the round trip,
# since the database stores order explicitly rather than relying on rowid
def test_migrate_preserves_ordering(tmp_path):
    patients = (
        _make_patient(
            patient_id="01",
            mrn="01",
            exercise_names=("armUp", "crouch", "reload"),
        ),
        _make_patient(
            patient_id="02",
            mrn="02",
            first_name="Clark",
            last_name="Kent",
        ),
    )
    source, destination, _ = _migration_paths(tmp_path, patients)

    result = migrate_json_to_sqlite(source, destination)
    restored = load_patients(destination)

    assert result.exercises == 4

    assert [patient.patient_id for patient in restored] == [
        "01",
        "02",
    ]
    assert restored[0].exercise_names == ("armUp", "crouch", "reload")


# check that two patients may hold identically named exercises. Exercise names
# are only unique per patient, but pose_name is globally unique in the schema,
# so this only works because Patient scopes pose IDs by patient_id.
def test_migrate_allows_the_same_exercise_name_for_different_patients(tmp_path):
    patients = (
        _make_patient(patient_id="01", mrn="01"),
        _make_patient(
            patient_id="02",
            mrn="02",
            first_name="Clark",
            last_name="Kent",
        ),
    )
    source, destination, _ = _migration_paths(tmp_path, patients)

    result = migrate_json_to_sqlite(source, destination)
    restored = load_patients(destination)

    assert result.patients == 2
    assert {patient.exercises["armUp"].target_pose.pose_name for patient in restored} == {
        "01_armUp_targetPose",
        "02_armUp_targetPose",
    }


# check that the landmark tally counts image and world landmarks separately, so
# a single two-joint pose in both spaces reports four rather than two
def test_migration_result_counts_both_coordinate_spaces(tmp_path):
    source, destination, _ = _migration_paths(
        tmp_path, (_make_patient(with_start_pose=False),)
    )

    result = migrate_json_to_sqlite(source, destination)

    assert result.landmarks == len(CONNECTED_PAIR) * 2


# check that the source JSON is left byte-for-byte untouched
def test_migrate_leaves_the_source_json_unchanged(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    before = source.read_bytes()

    migrate_json_to_sqlite(source, destination)

    assert source.read_bytes() == before


# check that missing parent directories are created for the destination
def test_migrate_creates_missing_destination_directories(tmp_path):
    source, _, _ = _migration_paths(tmp_path)
    destination = tmp_path / "nested" / "deeper" / "patients.db"

    migrate_json_to_sqlite(source, destination)

    assert destination.exists()


# check that migrating into an already-initialised empty database works. This
# takes the direct-write branch rather than the temporary-file branch, so both
# paths need to produce the same result.
def test_migrate_into_an_existing_empty_database(tmp_path):
    source, destination, patients = _migration_paths(tmp_path)
    initialise_database(destination)

    migrate_json_to_sqlite(source, destination)

    assert load_patients(destination) == patients


# check that the temporary file used by the fresh-database branch is cleaned up
def test_migrate_leaves_no_temporary_file_behind(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)

    migrate_json_to_sqlite(source, destination)

    assert _directory_entries(tmp_path) == ["patients.db", "patients.json"]


# check the human-readable summary printed at the end of a migration
def test_migration_result_str_describes_the_outcome(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)

    summary = str(migrate_json_to_sqlite(source, destination))

    assert "1 patients" in summary
    assert str(destination) in summary
    assert "left unchanged" in summary


# check that an empty but well-formed library migrates to an empty database
def test_migrate_empty_patient_list(tmp_path):
    source = _write_legacy_json(tmp_path / "patients.json", ())
    destination = tmp_path / "patients.db"

    result = migrate_json_to_sqlite(source, destination)

    assert result.patients == 0
    assert load_patients(destination) == ()
# endregion

# region refusal to overwrite tests

# check that a second run refuses rather than duplicating or overwriting. This 
# guarantees the importer safe to re-run by mistake.
def test_migrate_refuses_to_run_twice(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    migrate_json_to_sqlite(source, destination)

    with pytest.raises(DatabaseNotEmptyError):
        migrate_json_to_sqlite(source, destination)


# check that the existing data is still intact after a refused second run
def test_refused_migration_leaves_existing_data_intact(tmp_path):
    source, destination, patients = _migration_paths(tmp_path)
    migrate_json_to_sqlite(source, destination)
    other = _write_legacy_json(
        tmp_path / "other.json",
        (
            _make_patient(
                patient_id="02",
                mrn="02",
                first_name="Clark",
                last_name="Kent",
            ),
        ),
    )

    with pytest.raises(DatabaseNotEmptyError):
        migrate_json_to_sqlite(other, destination)

    assert load_patients(destination) == patients
# endregion

# region invalid source tests

# check that a missing source file surfaces the filesystem error
def test_migrate_raises_when_source_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        migrate_json_to_sqlite(tmp_path / "nope.json", tmp_path / "patients.db")


# check that unparseable JSON is reported as a data error
def test_migrate_raises_on_malformed_json(tmp_path):
    source = tmp_path / "patients.json"
    source.write_text("{not json", encoding="utf-8")

    with pytest.raises(ValueError, match="Malformed patient JSON"):
        migrate_json_to_sqlite(source, tmp_path / "patients.db")


# check that a top-level JSON array is rejected
def test_migrate_raises_when_payload_is_not_an_object(tmp_path):
    source = _write_payload(tmp_path / "patients.json", [])

    with pytest.raises(ValueError, match="must be a JSON object"):
        migrate_json_to_sqlite(source, tmp_path / "patients.db")


# check that a mismatched schema version stops the migration
@pytest.mark.parametrize(
    "version", [PATIENT_LIBRARY_VERSION - 1, PATIENT_LIBRARY_VERSION + 1, None, "2"]
)
def test_migrate_raises_on_version_mismatch(tmp_path, version):
    source = _write_legacy_json(tmp_path / "patients.json", (), version=version)

    with pytest.raises(IncompatiblePatientLibraryError):
        migrate_json_to_sqlite(source, tmp_path / "patients.db")


# check that a pre-patient pose library is recognised as such, so the user is
# told the file needs manual migration rather than being given a version number
@pytest.mark.parametrize("legacy_key", ["poses", "exercises"])
def test_migrate_flags_a_pre_patient_library(tmp_path, legacy_key):
    source = _write_payload(tmp_path / "patients.json", {"version": PATIENT_LIBRARY_VERSION, legacy_key: []})

    with pytest.raises(IncompatiblePatientLibraryError) as error:
        migrate_json_to_sqlite(source, tmp_path / "patients.db")

    assert "manual migration" in str(error.value)


# check that a missing or non-list patients key is rejected
@pytest.mark.parametrize("patients", [None, {}, "none"])
def test_migrate_raises_when_patients_is_not_a_list(tmp_path, patients):
    source = _write_payload(
        tmp_path / "patients.json",
        {"version": PATIENT_LIBRARY_VERSION, "patients": patients},
    )

    with pytest.raises(ValueError, match="must be a JSON list"):
        migrate_json_to_sqlite(source, tmp_path / "patients.db")


# check that a patient record missing a required field is rejected
def test_migrate_raises_on_missing_patient_field(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    del payload["patients"][0]["mrn"]
    _write_payload(source, payload)

    with pytest.raises(ValueError, match="missing field"):
        migrate_json_to_sqlite(source, destination)


# check that two patients sharing a patient ID are rejected
def test_migrate_raises_on_duplicate_patient_ids(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    clone = json.loads(json.dumps(payload["patients"][0]))
    clone["mrn"] = "02"
    payload["patients"].append(clone)
    _write_payload(source, payload)

    with pytest.raises(ValueError, match="duplicate patient IDs"):
        migrate_json_to_sqlite(source, destination)


# check that a medical record number may only belong to one patient, and that
# the check ignores case so 'MRN01' cannot slip past 'mrn01'
@pytest.mark.parametrize("duplicate_mrn", ["mrn01", "MRN01"])
def test_migrate_raises_on_duplicate_mrns(tmp_path, duplicate_mrn):
    patients = (
        _make_patient(patient_id="01", mrn="mrn01"),
        _make_patient(
            patient_id="02",
            mrn=duplicate_mrn,
            first_name="Clark",
            last_name="Kent",
        ),
    )
    source, destination, _ = _migration_paths(tmp_path, patients)

    with pytest.raises(ValueError, match="already assigned"):
        migrate_json_to_sqlite(source, destination)


# check that a hand-edited file with colliding pose IDs is rejected before any
# database work, rather than failing later on the UNIQUE constraint
def test_migrate_raises_on_duplicate_pose_names(tmp_path):
    patients = (
        _make_patient(patient_id="01", mrn="01"),
        _make_patient(
            patient_id="02",
            mrn="02",
            first_name="Clark",
            last_name="Kent",
        ),
    )
    source, destination, _ = _migration_paths(tmp_path, patients)
    payload = json.loads(source.read_text(encoding="utf-8"))
    shared = payload["patients"][0]["exercises"][0]["target_pose"]["pose_name"]
    payload["patients"][1]["exercises"][0]["target_pose"]["pose_name"] = shared
    _write_payload(source, payload)

    with pytest.raises(ValueError, match="Duplicate pose ID"):
        migrate_json_to_sqlite(source, destination)

    assert not destination.exists()


# check that an exercise with no target pose stops the migration
def test_migrate_raises_when_an_exercise_has_no_target_pose(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["patients"][0]["exercises"][0]["target_pose"] = None
    _write_payload(source, payload)

    with pytest.raises(ValueError, match="no target pose"):
        migrate_json_to_sqlite(source, destination)


# check that a patient with an out-of-range setting is rejected
@pytest.mark.parametrize(
    "field, value",
    [
        ("tolerance_deg", 120.0),
        ("tolerance_deg", -1.0),
        ("min_match_ratio", 1.5),
        ("min_match_ratio", -0.1),
    ],
)
def test_migrate_raises_on_invalid_exercise_settings(tmp_path, field, value):
    source, destination, _ = _migration_paths(tmp_path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["patients"][0]["exercises"][0][field] = value
    _write_payload(source, payload)

    with pytest.raises(ValueError, match=f"{field} must be between"):
        migrate_json_to_sqlite(source, destination)

    assert not destination.exists()

# check that nothing is written when the source fails validation
def test_migrate_writes_nothing_when_the_source_is_invalid(tmp_path):
    source = tmp_path / "patients.json"
    source.write_text("{not json", encoding="utf-8")
    destination = tmp_path / "patients.db"

    with pytest.raises(ValueError):
        migrate_json_to_sqlite(source, destination)

    assert _directory_entries(tmp_path) == ["patients.json"]
# endregion

# region invalid destination tests

# check that a destination which is not a SQLite database is rejected
def test_migrate_raises_when_destination_is_not_a_database(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    destination.write_text("this is not a database", encoding="utf-8")

    with pytest.raises(DatabaseSchemaError):
        migrate_json_to_sqlite(source, destination)


# check that a destination written by a future build is rejected by version
def test_migrate_raises_on_unsupported_destination_schema(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    connection = sqlite3.connect(destination)
    try:
        connection.executescript(
            "CREATE TABLE patients (patient_id TEXT); PRAGMA user_version = 99;"
        )
    finally:
        connection.close()

    with pytest.raises(UnsupportedDatabaseError):
        migrate_json_to_sqlite(source, destination)


# check that an unrelated database with no schema version is rejected rather
# than being treated as empty and written into
def test_migrate_raises_on_unversioned_destination(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    connection = sqlite3.connect(destination)
    try:
        connection.execute("CREATE TABLE unrelated (id INTEGER)")
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(DatabaseSchemaError):
        migrate_json_to_sqlite(source, destination)


# check that a failed write leaves no half-built database and no stray
# temporary file in the destination directory
def test_failed_write_leaves_no_partial_database(tmp_path, monkeypatch):
    source, destination, _ = _migration_paths(tmp_path)

    def _explode(*args, **kwargs):
        raise RuntimeError("simulated write failure")

    monkeypatch.setattr(migrate_module, "save_patients", _explode)

    with pytest.raises(RuntimeError):
        migrate_json_to_sqlite(source, destination)

    assert _directory_entries(tmp_path) == ["patients.json"]
# endregion

# region _load_legacy_patients tests

# check that the loader returns validated patients without touching a database
def test_load_legacy_patients_returns_validated_patients(tmp_path):
    source, _, patients = _migration_paths(tmp_path)

    assert _load_legacy_patients(source) == patients


# check that the loader normalises whitespace through Patient validation
def test_load_legacy_patients_normalises_text_fields(tmp_path):
    source, _, _ = _migration_paths(tmp_path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["patients"][0]["first_name"] = "  Bruce  "
    _write_payload(source, payload)

    assert _load_legacy_patients(source)[0].first_name == "Bruce"
# endregion

# region command line tests

# check that the CLI migrates and reports success
def test_main_migrates_and_returns_zero(tmp_path, capsys):
    source, destination, patients = _migration_paths(tmp_path)

    exit_code = main(["--json", str(source), "--database", str(destination)])

    assert exit_code == 0
    assert "Migrated 1 patients" in capsys.readouterr().out
    assert load_patients(destination) == patients


# check that CLI errors propagate rather than being swallowed into a zero exit
def test_main_propagates_migration_errors(tmp_path):
    source, destination, _ = _migration_paths(tmp_path)
    main(["--json", str(source), "--database", str(destination)])

    with pytest.raises(DatabaseNotEmptyError):
        main(["--json", str(source), "--database", str(destination)])
# endregion