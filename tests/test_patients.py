# tests/test_patients.py

import pytest

from app.domain.exercise import DEFAULT_MATCH_CONNECTIONS, Exercise, ExercisePose
from app.domain.landmarks import Landmark, PoseLandmark, PoseResult, WorldLandmark
from app.domain.patients import (
    PATIENT_LIBRARY_VERSION,
    IncompatiblePatientLibraryError,
    Patient,
    PatientLibrary,
)

CONNECTED_PAIR = DEFAULT_MATCH_CONNECTIONS[0]


# HELPER function to make a full skeleton of image-space landmarks
def _make_landmarks(count=len(PoseLandmark)):
    return tuple(
        Landmark(x=0.01 * i, y=0.02 * i, z=0.0, visibility=1.0, presence=1.0)
        for i in range(count)
    )


# HELPER function to make a full skeleton of world-space landmarks
def _make_world_landmarks(count=len(PoseLandmark)):
    return tuple(
        WorldLandmark(x=0.1 * i, y=0.2 * i, z=0.3 * i, visibility=1.0, presence=1.0)
        for i in range(count)
    )


# HELPER function to make a detected pose result
def _make_pose_result():
    return PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=_make_landmarks(),
        world_landmarks=_make_world_landmarks(),
    )


# HELPER function to make a minimal valid patient with no exercises
def _make_patient(
    patient_id="batman",
    mrn="MRN-0001",
    first_name="Bruce",
    last_name="Wayne",
    gender="male",
    date_of_birth="1990-01-01",
    rehabilitation_type="shoulder",
    **kw,
):
    return Patient(
        patient_id=patient_id,
        mrn=mrn,
        first_name=first_name,
        last_name=last_name,
        gender=gender,
        date_of_birth=date_of_birth,
        rehabilitation_type=rehabilitation_type,
        **kw,
    )


# HELPER function to make a PatientLibrary with batman already added
def _make_library():
    library = PatientLibrary.__new__(PatientLibrary)
    library._path = None
    library._patients = {}
    return library


# region Patient construction and validation tests

# check that a valid patient constructs without error
def test_patient_constructs_with_valid_fields():
    patient = _make_patient()
    assert patient.patient_id == "batman"
    assert patient.full_name == "Bruce Wayne"


# check that whitespace is stripped from required text fields on construction
def test_patient_strips_whitespace_from_fields():
    patient = _make_patient(first_name="  Bruce  ", last_name="  Wayne  ")
    assert patient.first_name == "Bruce"
    assert patient.last_name == "Wayne"


# check that a blank required field raises on construction
@pytest.mark.parametrize("field, value", [
    ("patient_id", ""),
    ("patient_id", "   "),
    ("mrn", ""),
    ("first_name", ""),
    ("last_name", ""),
    ("gender", ""),
    ("rehabilitation_type", ""),
])
def test_patient_raises_on_blank_required_field(field, value):
    kwargs = {field: value}
    with pytest.raises(ValueError):
        _make_patient(**kwargs)


# check that photo=None is stored as None
def test_patient_accepts_null_photo():
    patient = _make_patient(photo=None)
    assert patient.photo is None


# check that a blank photo string is normalised to None
def test_patient_normalises_blank_photo_to_none():
    patient = _make_patient(photo="   ")
    assert patient.photo is None


# check that a future date of birth is rejected
def test_patient_raises_on_future_date_of_birth():
    with pytest.raises(ValueError, match="future"):
        _make_patient(date_of_birth="2999-01-01")


# check that an invalid ISO date format is rejected
@pytest.mark.parametrize("dob", ["01-01-1990", "1990/01/01", "not-a-date", "1990-13-01"])
def test_patient_raises_on_invalid_date_format(dob):
    with pytest.raises(ValueError):
        _make_patient(date_of_birth=dob)


# check that exercise_names returns names in insertion order
def test_patient_exercise_names_preserves_order():
    patient = _make_patient()
    patient.create_exercise("jump", selected_landmarks=CONNECTED_PAIR)
    patient.create_exercise("crouch", selected_landmarks=CONNECTED_PAIR)
    patient.create_exercise("reload", selected_landmarks=CONNECTED_PAIR)

    assert patient.exercise_names == ("jump", "crouch", "reload")

# endregion

# region Patient.create_exercise tests

# check that create_exercise adds the exercise to the patient
def test_create_exercise_adds_exercise():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)

    assert "armUp" in patient.exercises


# check that creating a duplicate exercise name raises
def test_create_exercise_raises_on_duplicate_name():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)

    with pytest.raises(ValueError, match="already exists"):
        patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)


# check that overwrite=True replaces an existing exercise
def test_create_exercise_overwrites_when_flag_set():
    patient = _make_patient()
    patient.create_exercise("armUp", keystroke="space", selected_landmarks=CONNECTED_PAIR)
    patient.create_exercise("armUp", keystroke="a", selected_landmarks=CONNECTED_PAIR, overwrite=True)

    assert patient.exercises["armUp"].keystroke == "a"

# endregion

# region Patient.add_exercise tests

# check that add_exercise deep copies and scopes pose names to the patient
def test_add_exercise_scopes_pose_names():
    patient = _make_patient()
    exercise = Exercise(name="armUp", selected_landmarks=CONNECTED_PAIR)
    exercise.start_pose = ExercisePose(
        pose_name="generic_startPose",
        landmarks={CONNECTED_PAIR[0]: Landmark(x=0.1, y=0.2, z=0.0, visibility=1.0, presence=1.0)},
    )
    exercise.target_pose = ExercisePose(
        pose_name="generic_targetPose",
        landmarks={CONNECTED_PAIR[0]: Landmark(x=0.1, y=0.2, z=0.0, visibility=1.0, presence=1.0)},
    )
    patient.add_exercise(exercise)
    assert patient.exercises["armUp"].start_pose.pose_name == "batman_armUp_startPose"
    assert patient.exercises["armUp"].target_pose.pose_name == "batman_armUp_targetPose"

# check that add_exercise raises on duplicate name without overwrite
def test_add_exercise_raises_on_duplicate_without_overwrite():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    exercise = Exercise(name="armUp", selected_landmarks=CONNECTED_PAIR)
    with pytest.raises(ValueError, match="already exists"):
        patient.add_exercise(exercise)

# endregion

# region Patient.rename_exercise tests

# check that rename_exercise updates the key and the exercise name
def test_rename_exercise_updates_name_and_key():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    patient.rename_exercise("armUp", "armDown")

    assert "armDown" in patient.exercises
    assert "armUp" not in patient.exercises
    assert patient.exercises["armDown"].name == "armDown"


# check that renaming to the same name is a no-op
def test_rename_exercise_same_name_is_noop():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    exercise = patient.rename_exercise("armUp", "armUp")

    assert exercise.name == "armUp"
    assert "armUp" in patient.exercises


# check that renaming to an existing name raises
def test_rename_exercise_raises_when_target_name_exists():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    patient.create_exercise("crouch", selected_landmarks=CONNECTED_PAIR)

    with pytest.raises(ValueError, match="already exists"):
        patient.rename_exercise("armUp", "crouch")


# check that renaming a missing exercise raises
def test_rename_exercise_raises_when_exercise_missing():
    patient = _make_patient()

    with pytest.raises(ValueError):
        patient.rename_exercise("nope", "armUp")

# endregion

# region Patient.record_pose tests

# check that record_pose scopes the pose name to the patient and exercise
def test_record_pose_scopes_name_by_default():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    pose = patient.record_pose("armUp", "target", _make_pose_result())

    assert pose.pose_name == "batman_armUp_targetPose"


# check that a custom pose name without the prefix gets the prefix prepended
def test_record_pose_prepends_prefix_to_custom_name():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    pose = patient.record_pose("armUp", "target", _make_pose_result(), pose_name="myPose")

    assert pose.pose_name == "batman_armUp_myPose"


# check that a custom pose name that already has the prefix is left unchanged
def test_record_pose_leaves_prefixed_name_unchanged():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    pose = patient.record_pose(
        "armUp", "target", _make_pose_result(), pose_name="batman_armUp_custom"
    )

    assert pose.pose_name == "batman_armUp_custom"


# check that an invalid pose type raises
def test_record_pose_raises_on_invalid_pose_type():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)

    with pytest.raises(ValueError, match="pose_type"):
        patient.record_pose("armUp", "middle", _make_pose_result())

# endregion

# region Patient.remove_exercise and remove_start_pose tests

# check that remove_exercise returns True when the exercise existed
def test_remove_exercise_returns_true_when_found():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)

    assert patient.remove_exercise("armUp") is True
    assert "armUp" not in patient.exercises


# check that remove_exercise returns False when the exercise didn't exist
def test_remove_exercise_returns_false_when_missing():
    patient = _make_patient()

    assert patient.remove_exercise("nope") is False


# check that remove_start_pose clears the start pose on the exercise
def test_remove_start_pose_clears_pose():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    patient.record_pose("armUp", "start", _make_pose_result())
    patient.record_pose("armUp", "target", _make_pose_result())

    patient.remove_start_pose("armUp")

    assert patient.exercises["armUp"].start_pose is None

# endregion

# region Patient.set_selected_landmarks tests

# check that set_selected_landmarks delegates to the exercise
def test_patient_set_selected_landmarks_delegates():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    second_pair = DEFAULT_MATCH_CONNECTIONS[1]
    patient.set_selected_landmarks("armUp", second_pair)
    assert patient.exercises["armUp"].selected_landmarks == second_pair

# endregion

# region Patient.from_dict and to_dict tests

# check that a round trip through to_dict and from_dict returns an equal patient
def test_patient_round_trips_through_dict():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    patient.record_pose("armUp", "target", _make_pose_result())

    restored = Patient.from_dict(patient.to_dict())

    assert restored == patient


# check that a missing required field is rejected with the field name
@pytest.mark.parametrize("field", [
    "patient_id", "mrn", "first_name", "last_name",
    "gender", "date_of_birth", "rehabilitation_type",
])
def test_from_dict_raises_on_missing_field(field):
    data = _make_patient().to_dict()
    del data[field]

    with pytest.raises(ValueError, match=f"{field}"):
        Patient.from_dict(data)


# check that a non-mapping input is rejected
def test_from_dict_raises_when_not_a_mapping():
    with pytest.raises(ValueError, match="JSON object"):
        Patient.from_dict([])


# check that exercises not being a list is rejected
def test_from_dict_raises_when_exercises_not_a_list():
    data = _make_patient().to_dict()
    data["exercises"] = "not a list"

    with pytest.raises(ValueError, match="JSON list"):
        Patient.from_dict(data)


# check that a duplicate exercise name in the dict is rejected
def test_from_dict_raises_on_duplicate_exercise_name():
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    patient.record_pose("armUp", "target", _make_pose_result())
    data = patient.to_dict()
    data["exercises"].append(data["exercises"][0])

    with pytest.raises(ValueError, match="Duplicate exercise name"):
        Patient.from_dict(data)

# check that from_dict raises when an exercise record is not a dict
def test_from_dict_raises_when_exercise_record_not_a_dict():
    data = _make_patient().to_dict()
    data["exercises"] = ["not a dict"]
    with pytest.raises(ValueError, match="JSON object"):
        Patient.from_dict(data)

# endregion

# region PatientLibrary tests

# check that create_patient adds the patient with a generated ID
def test_library_create_patient_adds_patient():
    library = _make_library()
    patient = library.create_patient(
        mrn="MRN-0001",
        first_name="Bruce",
        last_name="Wayne",
        gender="male",
        date_of_birth="1990-01-01",
        rehabilitation_type="shoulder",
    )

    assert patient.patient_id in library
    assert len(library) == 1


# check that a duplicate MRN is rejected on create
def test_library_create_patient_raises_on_duplicate_mrn():
    library = _make_library()
    library.create_patient(
        mrn="MRN-0001",
        first_name="Bruce",
        last_name="Wayne",
        gender="male",
        date_of_birth="1990-01-01",
        rehabilitation_type="shoulder",
    )

    with pytest.raises(ValueError, match="already assigned"):
        library.create_patient(
            mrn="mrn-0001",  # NOCASE collision
            first_name="Clark",
            last_name="Kent",
            gender="male",
            date_of_birth="1990-01-01",
            rehabilitation_type="knee",
        )


# check that add_patient deep copies so external mutations don't affect the library
def test_library_add_patient_deep_copies():
    library = _make_library()
    patient = _make_patient()
    library.add_patient(patient)

    patient.first_name = "Mutated"

    assert library.get_patient("batman").first_name == "Bruce"


# check that add_patient raises on a duplicate patient ID
def test_library_add_patient_raises_on_duplicate_id():
    library = _make_library()
    library.add_patient(_make_patient())

    with pytest.raises(ValueError, match="already exists"):
        library.add_patient(_make_patient())


# check that get_patient raises when the patient doesn't exist
def test_library_get_patient_raises_when_missing():
    library = _make_library()

    with pytest.raises(ValueError, match="does not exist"):
        library.get_patient("batman")


# check that find_patients_by_name is case-insensitive
def test_library_find_patients_by_name_is_case_insensitive():
    library = _make_library()
    library.add_patient(_make_patient())

    results = library.find_patients_by_name("BRUCE", "WAYNE")

    assert len(results) == 1
    assert results[0].patient_id == "batman"


# check that find_patients_by_name with only first name returns partial matches
def test_library_find_patients_by_first_name_only():
    library = _make_library()
    library.add_patient(_make_patient(patient_id="batman", mrn="MRN-0001"))
    library.add_patient(_make_patient(
        patient_id="superman", mrn="MRN-0002",
        first_name="Bruce", last_name="Kent",
    ))

    results = library.find_patients_by_name("Bruce")

    assert len(results) == 2


# check that edit_patient applies valid changes
def test_library_edit_patient_applies_changes():
    library = _make_library()
    library.add_patient(_make_patient())

    library.edit_patient("batman", first_name="Thomas")

    assert library.get_patient("batman").first_name == "Thomas"


# check that edit_patient rolls back all changes on validation failure
def test_library_edit_patient_rolls_back_on_failure():
    library = _make_library()
    library.add_patient(_make_patient())

    with pytest.raises(ValueError):
        library.edit_patient("batman", first_name="")

    assert library.get_patient("batman").first_name == "Bruce"


# check that edit_patient rejects unknown fields
def test_library_edit_patient_raises_on_unknown_field():
    library = _make_library()
    library.add_patient(_make_patient())

    with pytest.raises(ValueError, match="Unsupported"):
        library.edit_patient("batman", exercises=[])


# check that remove_patient returns True when found and False when missing
def test_library_remove_patient_returns_correct_bool():
    library = _make_library()
    library.add_patient(_make_patient())

    assert library.remove_patient("batman") is True
    assert library.remove_patient("batman") is False


# check that snapshot is a deep copy so mutations don't affect the library
def test_library_snapshot_is_deep_copy():
    library = _make_library()
    library.add_patient(_make_patient())
    snap = library.snapshot()

    snap["batman"].first_name = "Mutated"

    assert library.get_patient("batman").first_name == "Bruce"


# check that restore replaces existing patients
def test_library_restore_replaces_patients():
    library = _make_library()
    library.add_patient(_make_patient())
    snap = library.snapshot()
    library.clear()
    library.add_patient(_make_patient(
        patient_id="superman", mrn="MRN-0002",
        first_name="Clark", last_name="Kent",
    ))

    library.restore(snap)

    assert "batman" in library
    assert "superman" not in library

# check that PatientLibrary exercise delegators work correctly
def test_library_exercise_delegators():
    library = _make_library()
    library.add_patient(_make_patient())
    exercise = Exercise(name="jump", selected_landmarks=CONNECTED_PAIR)
    library.add_exercise("batman", exercise)
    assert library.get_exercise("batman", "jump").name == "jump"
    assert library.remove_exercise("batman", "jump") is True


# check that PatientLibrary.save writes patients to the database
def test_library_save_writes_to_database(tmp_path):
    from app.persistence.database import load_patients
    library = _make_library()
    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    patient.record_pose("armUp", "target", _make_pose_result())
    library.add_patient(patient)
    db = tmp_path / "patients.db"
    library.save(db)
    assert load_patients(db)[0].patient_id == "batman"

# endregion

# region PatientLibrary._validate_unique_mrns tests

# check that identical MRNs in different case are caught
def test_validate_unique_mrns_catches_case_insensitive_collision():
    patients = [
        _make_patient(patient_id="batman", mrn="mrn01"),
        _make_patient(patient_id="superman", mrn="MRN01"),
    ]

    with pytest.raises(ValueError, match="already assigned"):
        PatientLibrary._validate_unique_mrns(patients)

# endregion

# region PatientLibrary._validate_unique_pose_names tests

# check that duplicate pose names across patients are caught
def test_validate_unique_pose_names_catches_collision():
    p1 = _make_patient(patient_id="batman", mrn="MRN-0001")
    p1.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    p1.record_pose("armUp", "target", _make_pose_result())

    p2 = _make_patient(patient_id="superman", mrn="MRN-0002")
    p2.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    p2.record_pose("armUp", "target", _make_pose_result())

    # manually collide the pose names to simulate a hand-edited file
    p2.exercises["armUp"].target_pose.pose_name = (
        p1.exercises["armUp"].target_pose.pose_name
    )

    with pytest.raises(ValueError, match="Duplicate pose ID"):
        PatientLibrary._validate_unique_pose_names([p1, p2])

# endregion

# region PatientLibrary.load with replace=False tests

# check that load with replace=False merges without replacing existing patients
def test_library_load_replace_false_merges(tmp_path):
    from app.persistence.database import save_patients

    p1 = _make_patient(patient_id="batman", mrn="MRN-0001")
    p2 = _make_patient(patient_id="superman", mrn="MRN-0002",
                       first_name="Clark", last_name="Kent")
    p1.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    p1.record_pose("armUp", "target", _make_pose_result())
    p2.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    p2.record_pose("armUp", "target", _make_pose_result())

    db = tmp_path / "patients.db"
    save_patients(db, [p2])

    library = _make_library()
    library.add_patient(p1)
    library.load(db, replace=False)

    assert "batman" in library
    assert "superman" in library


# check that load with replace=False raises on a duplicate patient ID
def test_library_load_replace_false_raises_on_duplicate_id(tmp_path):
    from app.persistence.database import save_patients

    patient = _make_patient()
    patient.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    patient.record_pose("armUp", "target", _make_pose_result())

    db = tmp_path / "patients.db"
    save_patients(db, [patient])

    library = _make_library()
    library.add_patient(_make_patient())  # same patient_id

    with pytest.raises(ValueError, match="already exists"):
        library.load(db, replace=False)

# check that load with replace=True replaces existing patients
def test_library_load_replace_true_replaces(tmp_path):
    from app.persistence.database import save_patients
    p2 = _make_patient(patient_id="superman", mrn="MRN-0002",
                       first_name="Clark", last_name="Kent")
    p2.create_exercise("armUp", selected_landmarks=CONNECTED_PAIR)
    p2.record_pose("armUp", "target", _make_pose_result())
    db = tmp_path / "patients.db"
    save_patients(db, [p2])
    library = _make_library()
    library.add_patient(_make_patient())
    library.load(db, replace=True)
    assert "superman" in library
    assert "batman" not in library

# endregion