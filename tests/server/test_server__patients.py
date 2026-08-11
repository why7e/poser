from unittest.mock import Mock

import pytest

from app.api import server
from app.domain.landmarks import Landmark, PoseResult


def _detected_result():
    return PoseResult(
        timestamp_ms=0, image_width=100, image_height=100,
        landmarks=(Landmark(0.0, 0.0, 0.0, 1.0, 1.0), Landmark(0.5, 0.5, 0.0, 1.0, 1.0)),
    )


def _payload(**overrides):
    data = dict(
        mrn="MRN-0001",
        first_name="Bruce",
        last_name="Wayne",
        gender="male",
        date_of_birth="1990-01-01",
        rehabilitation_type="shoulder",
    )
    data.update(overrides)
    return data


# region GET /patients

# check that a fresh library returns an empty patient list
def test_list_patients_empty_initially(client):
    response = client.get("/patients")

    assert response.status_code == 200
    body = response.json()
    assert body["patients"] == []
    assert body["selected_patient_id"] is None
    assert body["persistence_error"] is None


# check that created patients and the current selection are both reported
def test_list_patients_returns_created_patients_and_selected_id(client):
    created = client.post("/patients", json=_payload()).json()

    response = client.get("/patients")
    body = response.json()

    assert [p["patient_id"] for p in body["patients"]] == [created["patient_id"]]
    assert body["selected_patient_id"] == created["patient_id"]


# check that a locked persistence error is surfaced to the frontend rather than hidden
def test_list_patients_reports_persistence_error(client, monkeypatch):
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.get("/patients")

    assert response.json()["persistence_error"] == "database is incompatible"

# endregion


# region POST /patients

# check that creating a patient returns 201 with the patient's data
def test_create_patient_returns_201_and_patient_data(client):
    response = client.post("/patients", json=_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["mrn"] == "MRN-0001"
    assert body["full_name"] == "Bruce Wayne"
    assert body["exercises"] == []


# check that the first patient created becomes the selected patient with a live matcher
def test_create_patient_auto_selects_first_patient(client):
    created = client.post("/patients", json=_payload()).json()

    assert server.selected_patient_id == created["patient_id"]
    assert server.matcher is not None


# check that creating a second patient does not change an existing selection
def test_create_patient_does_not_change_selection_when_one_already_selected(client):
    first = client.post("/patients", json=_payload(mrn="MRN-0001")).json()
    client.post("/patients", json=_payload(mrn="MRN-0002", first_name="Clark", last_name="Kent"))

    assert server.selected_patient_id == first["patient_id"]


# check that a duplicate MRN is rejected, case-insensitively, with no side effects
def test_create_patient_rejects_duplicate_mrn(client):
    client.post("/patients", json=_payload(mrn="MRN-0001"))

    response = client.post("/patients", json=_payload(mrn="mrn-0001", first_name="Clark", last_name="Kent"))

    assert response.status_code == 400
    assert len(server.patient_library) == 1


# check that an invalid field (blank first name) is rejected with a 400
def test_create_patient_rejects_invalid_field(client):
    response = client.post("/patients", json=_payload(first_name=""))

    assert response.status_code == 400
    assert len(server.patient_library) == 0


# check that a failed persist rolls the in-memory library back to its prior snapshot
def test_create_patient_rolls_back_in_memory_state_when_persist_fails(client, monkeypatch):
    monkeypatch.setattr(server.patient_library, "save", Mock(side_effect=ValueError("disk full")))

    response = client.post("/patients", json=_payload())

    assert response.status_code == 400
    assert len(server.patient_library) == 0


# check that creation is blocked with a 409 while persistence is locked
def test_create_patient_returns_409_when_persistence_locked(client, monkeypatch):
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.post("/patients", json=_payload())

    assert response.status_code == 409

# endregion


# region GET /patients/{id}

# check that an existing patient is returned by id
def test_get_patient_returns_data(client):
    created = client.post("/patients", json=_payload()).json()

    response = client.get(f"/patients/{created['patient_id']}")

    assert response.status_code == 200
    assert response.json()["mrn"] == "MRN-0001"


# check that a missing patient returns 404
def test_get_patient_404_when_missing(client):
    response = client.get("/patients/does-not-exist")

    assert response.status_code == 404

# endregion


# region PATCH /patients/{id}

# check that a partial update applies only the given fields
def test_update_patient_applies_changes(client):
    created = client.post("/patients", json=_payload()).json()

    response = client.patch(f"/patients/{created['patient_id']}", json={"first_name": "Thomas"})

    assert response.status_code == 200
    body = response.json()
    assert body["first_name"] == "Thomas"
    assert body["last_name"] == "Wayne"  # untouched


# check that updating a missing patient returns 404
def test_update_patient_404_when_missing(client):
    response = client.patch("/patients/does-not-exist", json={"first_name": "Thomas"})

    assert response.status_code == 404


# check that an invalid field value is rejected and leaves the patient unchanged
def test_update_patient_rejects_invalid_field_and_leaves_patient_unchanged(client):
    created = client.post("/patients", json=_payload()).json()

    response = client.patch(f"/patients/{created['patient_id']}", json={"first_name": ""})

    assert response.status_code == 400
    refetched = client.get(f"/patients/{created['patient_id']}").json()
    assert refetched["first_name"] == "Bruce"


# check that updates are blocked with a 409 while persistence is locked
def test_update_patient_returns_409_when_persistence_locked(client, monkeypatch):
    created = client.post("/patients", json=_payload()).json()
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.patch(f"/patients/{created['patient_id']}", json={"first_name": "Thomas"})

    assert response.status_code == 409

# check that a failed persist rolls the in-memory library back to its prior snapshot
def test_update_patient_propagates_non_value_error_persist_failure_after_rollback(client, monkeypatch):
    created = client.post("/patients", json=_payload()).json()
    monkeypatch.setattr(server.patient_library, "save", Mock(side_effect=OSError("disk full")))

    with pytest.raises(OSError):
        client.patch(f"/patients/{created['patient_id']}", json={"first_name": "Thomas"})

    monkeypatch.setattr(server.patient_library, "save", Mock())
    refetched = client.get(f"/patients/{created['patient_id']}").json()
    assert refetched["first_name"] == "Bruce"

# endregion


# region DELETE /patients/{id}

# check that deleting an existing patient returns 204 and removes it
def test_delete_patient_returns_204_and_removes_patient(client):
    created = client.post("/patients", json=_payload()).json()

    response = client.delete(f"/patients/{created['patient_id']}")

    assert response.status_code == 204
    assert len(server.patient_library) == 0


# check that deleting a missing patient returns 404
def test_delete_patient_404_when_missing(client):
    response = client.delete("/patients/does-not-exist")

    assert response.status_code == 404


# check that deleting the currently selected patient resets session and matcher state
def test_delete_patient_resets_session_state_when_selected_patient_deleted(client, monkeypatch):
    created = client.post("/patients", json=_payload()).json()
    monkeypatch.setattr(server.session, "active", True)

    client.delete(f"/patients/{created['patient_id']}")

    assert server.session.active is False
    assert server.selected_patient_id is None
    assert server.matcher is None


# check that deleting a non-selected patient leaves session and selection untouched
def test_delete_patient_does_not_reset_session_when_different_patient_deleted(client, monkeypatch):
    selected = client.post("/patients", json=_payload(mrn="MRN-0001")).json()
    other = client.post("/patients", json=_payload(mrn="MRN-0002", first_name="Clark", last_name="Kent")).json()
    monkeypatch.setattr(server.session, "active", True)

    client.delete(f"/patients/{other['patient_id']}")

    assert server.session.active is True
    assert server.selected_patient_id == selected["patient_id"]


# check that a failed persist restores the patient rather than losing it
def test_delete_patient_rolls_back_when_persist_fails(client, monkeypatch):
    created = client.post("/patients", json=_payload()).json()
    monkeypatch.setattr(server.patient_library, "save", Mock(side_effect=ValueError("disk full")))

    response = client.delete(f"/patients/{created['patient_id']}")

    assert response.status_code == 400
    assert len(server.patient_library) == 1


# check that deletion is blocked with a 409 while persistence is locked
def test_delete_patient_returns_409_when_persistence_locked(client, monkeypatch):
    created = client.post("/patients", json=_payload()).json()
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.delete(f"/patients/{created['patient_id']}")

    assert response.status_code == 409
    assert len(server.patient_library) == 1

# check that deleting a patient with a committed exercise still succeeds and cleans up correctly
def test_delete_patient_with_committed_exercise_succeeds(client, monkeypatch):
    created = client.post("/patients", json=_payload()).json()
    client.post(f"/patients/{created['patient_id']}/exercises", json={"name": "armUp", "keystroke": "space"})
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{created['patient_id']}/exercises/armUp/poses/target")
    client.post(f"/patients/{created['patient_id']}/exercises/save", json={"name": "armUp"})

    response = client.delete(f"/patients/{created['patient_id']}")

    assert response.status_code == 204
    assert len(server.patient_library) == 0


# check that deleting a patient with an uncommitted draft still succeeds and discards the draft
def test_delete_patient_with_pending_draft_discards_it(client):
    created = client.post("/patients", json=_payload()).json()
    client.post(f"/patients/{created['patient_id']}/exercises", json={"name": "armUp", "keystroke": "space"})
    assert len(server.pending_exercise_drafts) == 1

    response = client.delete(f"/patients/{created['patient_id']}")

    assert response.status_code == 204
    assert server.pending_exercise_drafts == {}

# endregion


# region POST /patients/{id}/select

# check that selecting a patient updates the selected id and builds a matcher
def test_select_patient_sets_selected_id_and_matcher(client):
    created = client.post("/patients", json=_payload(mrn="MRN-0001")).json()
    client.post("/patients", json=_payload(mrn="MRN-0002", first_name="Clark", last_name="Kent"))

    response = client.post(f"/patients/{created['patient_id']}/select")

    assert response.status_code == 200
    assert response.json()["selected_patient_id"] == created["patient_id"]
    assert server.matcher is not None


# check that selecting a missing patient returns 404
def test_select_patient_404_when_missing(client):
    response = client.post("/patients/does-not-exist/select")

    assert response.status_code == 404


# check that switching to a different patient releases held input and resets the sequencer
def test_select_patient_resets_controller_and_sequencer_when_switching(client, monkeypatch):
    first = client.post("/patients", json=_payload(mrn="MRN-0001")).json()
    second = client.post("/patients", json=_payload(mrn="MRN-0002", first_name="Clark", last_name="Kent")).json()
    client.post(f"/patients/{first['patient_id']}/select")

    release_all = Mock()
    reset = Mock()
    monkeypatch.setattr(server.controller, "release_all", release_all)
    monkeypatch.setattr(server.sequencer, "reset", reset)

    client.post(f"/patients/{second['patient_id']}/select")

    release_all.assert_called_once()
    reset.assert_called_once()


# check that reselecting the already-active patient does not reset controller or sequencer
def test_select_patient_no_reset_when_reselecting_same_patient(client, monkeypatch):
    created = client.post("/patients", json=_payload()).json()

    release_all = Mock()
    reset = Mock()
    monkeypatch.setattr(server.controller, "release_all", release_all)
    monkeypatch.setattr(server.sequencer, "reset", reset)

    client.post(f"/patients/{created['patient_id']}/select")

    release_all.assert_not_called()
    reset.assert_not_called()

# endregion
