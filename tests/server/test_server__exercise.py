from unittest.mock import Mock

import pytest

from app.api import server
from app.domain.landmarks import Landmark, PoseResult
from app.persistence.database import DatabaseSchemaError


def _patient_payload(**overrides):
    data = dict(
        mrn="MRN-0001", first_name="Bruce", last_name="Wayne",
        gender="male", date_of_birth="1990-01-01", rehabilitation_type="shoulder",
    )
    data.update(overrides)
    return data


def _exercise_payload(name="armUp", **overrides):
    data = dict(name=name, keystroke="space")
    data.update(overrides)
    return data


def _detected_result():
    return PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(Landmark(0.0, 0.0, 0.0, 1.0, 1.0), Landmark(0.5, 0.5, 0.0, 1.0, 1.0)),
    )


def _create_patient(client, **overrides):
    return client.post("/patients", json=_patient_payload(**overrides)).json()


def _create_and_commit_exercise(client, monkeypatch, patient_id, name="armUp", **create_overrides):
    """Create a draft, record its target pose with no captured frame (so no
    image is written), and commit it. Returns the /exercises/save response."""
    client.post(f"/patients/{patient_id}/exercises", json=_exercise_payload(name=name, **create_overrides))
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{patient_id}/exercises/{name}/poses/target")
    return client.post(f"/patients/{patient_id}/exercises/save", json={"name": name})


# region create draft (POST /patients/{id}/exercises)

# check that creating a draft returns the exercise settings without adding it to the patient yet
def test_create_exercise_returns_draft_without_committing(client):
    patient = _create_patient(client)

    response = client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())

    assert response.status_code == 201
    assert response.json()["exercise"]["name"] == "armUp"
    assert client.get(f"/patients/{patient['patient_id']}/exercises/armUp").status_code == 404


# check that a duplicate draft name against an already-committed exercise is rejected
def test_create_exercise_rejects_duplicate_name_without_overwrite(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())

    assert response.status_code == 400


# check that overwrite=True replaces an existing draft rather than rejecting it
def test_create_exercise_overwrite_replaces_existing_draft(client):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload(keystroke="a"))

    response = client.post(
        f"/patients/{patient['patient_id']}/exercises",
        json=_exercise_payload(keystroke="b", overwrite=True),
    )

    assert response.status_code == 201
    assert response.json()["exercise"]["keystroke"] == "b"


# check that an invalid exercise (tolerance out of range) is rejected with no draft left behind
def test_create_exercise_rejects_invalid_settings(client):
    patient = _create_patient(client)

    response = client.post(
        f"/patients/{patient['patient_id']}/exercises",
        json=_exercise_payload(tolerance_deg=91.0),
    )

    assert response.status_code == 400


# check that draft creation is blocked with a 409 while persistence is locked
def test_create_exercise_returns_409_when_persistence_locked(client, monkeypatch):
    patient = _create_patient(client)
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())

    assert response.status_code == 409

# endregion


# region listing and fetching (GET /patients/{id}/exercises[/{name}])

# check that a patient with no committed exercises returns an empty list
def test_list_exercises_empty_before_commit(client):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())

    response = client.get(f"/patients/{patient['patient_id']}/exercises")

    assert response.json()["exercises"] == []


# check that a committed exercise appears in the listing
def test_list_exercises_returns_committed_exercise(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.get(f"/patients/{patient['patient_id']}/exercises")

    assert [e["name"] for e in response.json()["exercises"]] == ["armUp"]


# check that fetching a single committed exercise returns its settings
def test_get_exercise_returns_committed_exercise(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.get(f"/patients/{patient['patient_id']}/exercises/armUp")

    assert response.status_code == 200
    assert response.json()["target_pose"] is not None


# check that a draft-only exercise (not yet committed) is not fetchable
def test_get_exercise_404_for_uncommitted_draft(client):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())

    response = client.get(f"/patients/{patient['patient_id']}/exercises/armUp")

    assert response.status_code == 404

# endregion


# region recording poses (POST .../poses/{pose_type})

# check that a pose is recorded onto the draft when a detected result is available
def test_record_pose_succeeds_with_detected_result(client, monkeypatch):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())

    response = client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")

    assert response.status_code == 200
    assert response.json()["pose"]["image"] is None  # no frame captured, so no image path


# check that recording without a detected result is rejected
def test_record_pose_rejects_when_no_result_detected(client):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())

    response = client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")

    assert response.status_code == 400

# check that recording a pose is rejected when the selected landmarks are not all present in the detected result
def test_record_pose_rejects_when_selected_landmarks_not_captured_in_live_result(client, monkeypatch):
    patient = _create_patient(client)
    client.post(
        f"/patients/{patient['patient_id']}/exercises",
        json=_exercise_payload(selected_landmarks=[11, 13]),  # LEFT_SHOULDER, LEFT_ELBOW
    )
    monkeypatch.setattr(server, "latest_result", _detected_result())  # only 2 landmarks, indices 0-1

    response = client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")

    assert response.status_code == 400


# check that recording against a nonexistent draft returns 404
def test_record_pose_404_when_no_draft_exists(client, monkeypatch):
    patient = _create_patient(client)
    monkeypatch.setattr(server, "latest_result", _detected_result())

    response = client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")

    assert response.status_code == 404


# check that an invalid pose_type is rejected
def test_record_pose_rejects_invalid_pose_type(client, monkeypatch):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())

    response = client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/middle")

    assert response.status_code == 400


# check that recording a pose is blocked with a 409 while persistence is locked
def test_record_pose_returns_409_when_persistence_locked(client, monkeypatch):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")

    assert response.status_code == 409

# endregion


# region committing drafts (POST /patients/{id}/exercises/save)

# check that committing a draft with a target pose adds it to the patient
def test_commit_draft_adds_exercise_to_patient(client, monkeypatch):
    patient = _create_patient(client)

    response = _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    assert response.status_code == 200
    assert "armUp" in response.json()["exercises"]


# check that committing removes the draft afterwards
def test_commit_draft_removes_draft_after_success(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    assert server.pending_exercise_drafts == {}


# check that committing without a target pose fails and leaves the draft in place
def test_commit_draft_rejects_missing_target_pose_and_keeps_draft(client):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())

    response = client.post(f"/patients/{patient['patient_id']}/exercises/save", json={"name": "armUp"})

    assert response.status_code == 400
    assert len(server.pending_exercise_drafts) == 1


# check that committing with no name specified requires exactly one pending draft
def test_commit_draft_without_name_requires_single_draft(client, monkeypatch):
    patient = _create_patient(client)
    monkeypatch.setattr(server, "latest_result", _detected_result())

    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload(name="armUp"))
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload(name="squat"))
    client.post(f"/patients/{patient['patient_id']}/exercises/squat/poses/target")

    response = client.post(f"/patients/{patient['patient_id']}/exercises/save", json=None)

    assert response.status_code == 400


# check that committing a nonexistent draft name returns 404
def test_commit_draft_404_when_named_draft_missing(client):
    patient = _create_patient(client)

    response = client.post(f"/patients/{patient['patient_id']}/exercises/save", json={"name": "nope"})

    assert response.status_code == 404


# check that committing is blocked with a 409 while persistence is locked
def test_commit_draft_returns_409_when_persistence_locked(client, monkeypatch):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.post(f"/patients/{patient['patient_id']}/exercises/save", json={"name": "armUp"})

    assert response.status_code == 409

# check that committing a draft with the same name as an existing committed exercise overwrites it
def test_commit_draft_overwrite_replaces_previously_committed_exercise(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"], keystroke="a")

    client.post(
        f"/patients/{patient['patient_id']}/exercises",
        json=_exercise_payload(keystroke="b", overwrite=True),
    )
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")
    response = client.post(f"/patients/{patient['patient_id']}/exercises/save", json={"name": "armUp"})

    assert response.status_code == 200
    refetched = client.get(f"/patients/{patient['patient_id']}/exercises/armUp").json()
    assert refetched["keystroke"] == "b"


# check that omitting the name succeeds when exactly one draft is pending
def test_commit_draft_without_name_succeeds_when_exactly_one_pending(client, monkeypatch):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")

    response = client.post(f"/patients/{patient['patient_id']}/exercises/save", json=None)

    assert response.status_code == 200
    assert "armUp" in response.json()["exercises"]

# endregion


# region discarding drafts (DELETE .../draft)

# check that discarding a draft removes it
def test_discard_draft_removes_pending_draft(client):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())

    response = client.delete(f"/patients/{patient['patient_id']}/exercises/armUp/draft")

    assert response.status_code == 204
    assert server.pending_exercise_drafts == {}


# check that discarding a nonexistent draft is a no-op, not an error
def test_discard_draft_is_idempotent_when_nothing_pending(client):
    patient = _create_patient(client)

    response = client.delete(f"/patients/{patient['patient_id']}/exercises/armUp/draft")

    assert response.status_code == 204

# check that discarding a draft that already has a recorded pose still removes it cleanly
def test_discard_draft_with_recorded_pose(client, monkeypatch):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")

    response = client.delete(f"/patients/{patient['patient_id']}/exercises/armUp/draft")

    assert response.status_code == 204
    assert server.pending_exercise_drafts == {}

# endregion


# region updating a committed exercise (PATCH .../exercises/{name})

# check that a rename updates the exercise key and its pose names
def test_update_exercise_rename_updates_key_and_pose_names(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.patch(
        f"/patients/{patient['patient_id']}/exercises/armUp", json={"new_name": "armDown"}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "armDown"
    assert client.get(f"/patients/{patient['patient_id']}/exercises/armUp").status_code == 404
    renamed = client.get(f"/patients/{patient['patient_id']}/exercises/armDown").json()
    assert renamed["target_pose"]["pose_name"] == f"{patient['patient_id']}_armDown_targetPose"


# check that non-rename settings (tolerance, keystroke) are updated correctly
def test_update_exercise_applies_setting_changes(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.patch(
        f"/patients/{patient['patient_id']}/exercises/armUp",
        json={"tolerance_deg": 15.0, "keystroke": "x"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["tolerance_deg"] == 15.0
    assert body["keystroke"] == "x"


# check that selected_landmarks is only touched when explicitly included in the request
def test_update_exercise_only_changes_selected_landmarks_when_field_present(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.patch(f"/patients/{patient['patient_id']}/exercises/armUp", json={"keystroke": "y"})

    assert response.json()["selected_landmarks"] is None  # untouched, not reset


# check that an invalid update is rejected and leaves the exercise unchanged
def test_update_exercise_rejects_invalid_setting_and_leaves_exercise_unchanged(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.patch(
        f"/patients/{patient['patient_id']}/exercises/armUp", json={"min_match_ratio": 1.5}
    )

    assert response.status_code == 400
    refetched = client.get(f"/patients/{patient['patient_id']}/exercises/armUp").json()
    assert refetched["min_match_ratio"] == pytest.approx(0.8)


# check that renaming to an already-taken name is rejected
def test_update_exercise_rejects_rename_collision(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"], name="armUp")
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"], name="squat")

    response = client.patch(
        f"/patients/{patient['patient_id']}/exercises/armUp", json={"new_name": "squat"}
    )

    assert response.status_code == 400


# check that disabling an exercise releases the held key and resets the sequencer
def test_update_exercise_disabling_releases_controller_and_resets_sequencer(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])
    release_all = Mock()
    reset = Mock()
    monkeypatch.setattr(server.controller, "release_all", release_all)
    monkeypatch.setattr(server.sequencer, "reset", reset)

    client.patch(f"/patients/{patient['patient_id']}/exercises/armUp", json={"enabled": False})

    release_all.assert_called_once()
    reset.assert_called_once()


# check that updating a missing exercise returns 400
def test_update_exercise_400_when_missing(client):
    patient = _create_patient(client)

    response = client.patch(f"/patients/{patient['patient_id']}/exercises/nope", json={"keystroke": "a"})

    assert response.status_code == 400


# check that updates are blocked with a 409 while persistence is locked
def test_update_exercise_returns_409_when_persistence_locked(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.patch(f"/patients/{patient['patient_id']}/exercises/armUp", json={"keystroke": "z"})

    assert response.status_code == 409

# check that renaming to an empty or whitespace-only name is rejected
def test_update_exercise_rejects_blank_new_name(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.patch(
        f"/patients/{patient['patient_id']}/exercises/armUp", json={"new_name": "   "}
    )

    assert response.status_code == 400
    assert client.get(f"/patients/{patient['patient_id']}/exercises/armUp").status_code == 200


# check that updating selected_landmarks to the same value it already has succeeds (no-op)
def test_update_exercise_selected_landmarks_succeeds_when_value_unchanged(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.patch(
        f"/patients/{patient['patient_id']}/exercises/armUp", json={"selected_landmarks": None}
    )

    assert response.status_code == 200
    assert response.json()["selected_landmarks"] is None


# check that changing selected_landmarks after a pose has been captured is rejected, since it would invalidate the existing pose
def test_update_exercise_rejects_selected_landmarks_change_after_pose_captured(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.patch(
        f"/patients/{patient['patient_id']}/exercises/armUp", json={"selected_landmarks": [11, 13]}
    )

    assert response.status_code == 400

# endregion


# region removing the start pose (DELETE .../poses/start)

# check that removing an existing start pose clears it and persists
def test_remove_start_pose_clears_pose(client, monkeypatch):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/start")
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")
    client.post(f"/patients/{patient['patient_id']}/exercises/save", json={"name": "armUp"})

    response = client.delete(f"/patients/{patient['patient_id']}/exercises/armUp/poses/start")

    assert response.status_code == 200
    assert response.json()["exercise"]["start_pose"] is None


# check that removing a start pose from a missing exercise returns 404
def test_remove_start_pose_404_when_exercise_missing(client):
    patient = _create_patient(client)

    response = client.delete(f"/patients/{patient['patient_id']}/exercises/nope/poses/start")

    assert response.status_code == 404

# check that a failed persist rolls the start pose removal back rather than losing it
def test_remove_start_pose_propagates_non_value_error_persist_failure_after_rollback(client, monkeypatch):
    patient = _create_patient(client)
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/start")
    client.post(f"/patients/{patient['patient_id']}/exercises/armUp/poses/target")
    client.post(f"/patients/{patient['patient_id']}/exercises/save", json={"name": "armUp"})
    monkeypatch.setattr(server.patient_library, "save", Mock(side_effect=OSError("disk full")))

    with pytest.raises(OSError):
        client.delete(f"/patients/{patient['patient_id']}/exercises/armUp/poses/start")

    monkeypatch.setattr(server.patient_library, "save", Mock())
    refetched = client.get(f"/patients/{patient['patient_id']}/exercises/armUp").json()
    assert refetched["start_pose"] is not None

# endregion


# region deleting a committed exercise (DELETE .../exercises/{name})

# check that deleting a committed exercise returns 204 and removes it
def test_delete_exercise_returns_204_and_removes_exercise(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.delete(f"/patients/{patient['patient_id']}/exercises/armUp")

    assert response.status_code == 204
    assert client.get(f"/patients/{patient['patient_id']}/exercises/armUp").status_code == 404


# check that deleting a missing exercise returns 404
def test_delete_exercise_404_when_missing(client):
    patient = _create_patient(client)

    response = client.delete(f"/patients/{patient['patient_id']}/exercises/nope")

    assert response.status_code == 404


# check that deleting an exercise on the selected patient resets controller and sequencer
def test_delete_exercise_resets_controller_and_sequencer_when_patient_selected(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])
    release_all = Mock()
    reset = Mock()
    monkeypatch.setattr(server.controller, "release_all", release_all)
    monkeypatch.setattr(server.sequencer, "reset", reset)

    client.delete(f"/patients/{patient['patient_id']}/exercises/armUp")

    release_all.assert_called_once()
    reset.assert_called_once()


# check that a failed persist rolls the exercise back rather than losing it
def test_delete_exercise_rolls_back_when_persist_fails(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])
    monkeypatch.setattr(server.patient_library, "save", Mock(side_effect=ValueError("disk full")))

    response = client.delete(f"/patients/{patient['patient_id']}/exercises/armUp")

    assert response.status_code == 400
    assert client.get(f"/patients/{patient['patient_id']}/exercises/armUp").status_code == 200

# check that a failed persist raises the exception after rolling back, rather than leaving the exercise deleted
def test_update_exercise_propagates_non_value_error_persist_failure_after_rollback(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])
    monkeypatch.setattr(server.patient_library, "save", Mock(side_effect=OSError("disk full")))

    with pytest.raises(OSError):
        client.patch(f"/patients/{patient['patient_id']}/exercises/armUp", json={"keystroke": "z"})

    monkeypatch.setattr(server.patient_library, "save", Mock())  # unblock so the check below can persist
    refetched = client.get(f"/patients/{patient['patient_id']}/exercises/armUp").json()
    assert refetched["keystroke"] == "space"  # unchanged, not "z"


# check the same for deletion: rollback still happens before the exception propagates
def test_delete_exercise_propagates_non_value_error_persist_failure_after_rollback(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])
    monkeypatch.setattr(server.patient_library, "save", Mock(side_effect=OSError("disk full")))

    with pytest.raises(OSError):
        client.delete(f"/patients/{patient['patient_id']}/exercises/armUp")

    monkeypatch.setattr(server.patient_library, "save", Mock())
    assert client.get(f"/patients/{patient['patient_id']}/exercises/armUp").status_code == 200

# endregion


# region loading from SQLite (POST /exercises/load)

# check that loading with no existing database returns an empty patient list rather than erroring
def test_load_exercises_returns_empty_when_no_database_exists(client):
    response = client.post("/exercises/load")

    assert response.status_code == 200
    assert response.json()["patients"] == []


# check that loading selects the first loaded patient and clears pending drafts
def test_load_exercises_selects_first_patient_and_clears_drafts(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])
    client.post(f"/patients/{patient['patient_id']}/exercises", json=_exercise_payload(name="leftover"))
    monkeypatch.setattr(server, "selected_patient_id", None)
    monkeypatch.setattr(server, "matcher", None)

    response = client.post("/exercises/load")

    assert response.status_code == 200
    assert patient["patient_id"] in response.json()["patients"]
    assert server.selected_patient_id == patient["patient_id"]
    assert server.matcher is not None
    assert server.pending_exercise_drafts == {}

# check that an incompatible database on load returns 409 rather than crashing
def test_load_exercises_returns_409_for_incompatible_database(client, monkeypatch):
    monkeypatch.setattr(
        server.patient_library, "load", Mock(side_effect=DatabaseSchemaError("bad schema"))
    )

    response = client.post("/exercises/load")

    assert response.status_code == 409

# check that loading against an existing empty database succeeds and leaves no patient selected
def test_load_exercises_succeeds_against_existing_empty_database(client, monkeypatch):
    patient = _create_patient(client)
    server.patient_library.remove_patient(patient["patient_id"])
    server.patient_library.save()
    monkeypatch.setattr(server, "selected_patient_id", None)
    monkeypatch.setattr(server, "matcher", None)

    response = client.post("/exercises/load")

    assert response.status_code == 200
    assert response.json()["patients"] == []
    assert server.selected_patient_id is None

# endregion


# region active-patient parity (a few representative checks, not full duplication)

# check that /exercises operates on the currently selected patient
def test_active_exercise_endpoints_operate_on_selected_patient(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.get("/exercises")

    assert response.json()["patient_id"] == patient["patient_id"]
    assert [e["name"] for e in response.json()["exercises"]] == ["armUp"]


# check that active-patient routes return 409 when no patient is selected
def test_active_exercise_endpoints_409_when_no_patient_selected(client):
    response = client.get("/exercises")

    assert response.status_code == 409


# check that /exercises/exists reports correctly for present and absent names
def test_active_exercise_exists_reports_correctly(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    assert client.get("/exercises/exists", params={"name": "armUp"}).json()["exists"] is True
    assert client.get("/exercises/exists", params={"name": "nope"}).json()["exists"] is False


# check that the toggle endpoint flips enabled state and returns it
def test_toggle_active_exercise_flips_enabled_state(client, monkeypatch):
    patient = _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, patient["patient_id"])

    response = client.post("/exercises/armUp/toggle")

    assert response.status_code == 200
    assert response.json()["enabled"] is False

# endregion
