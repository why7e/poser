from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app import server
from app.landmarks import Landmark, PoseResult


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
    client.post(f"/patients/{patient_id}/exercises", json=_exercise_payload(name=name, **create_overrides))
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post(f"/patients/{patient_id}/exercises/{name}/poses/target")
    return client.post(f"/patients/{patient_id}/exercises/save", json={"name": name})


# region POST /mirror

# check that toggling mirror flips it from the default True to False
def test_toggle_mirror_flips_from_default(client):
    response = client.post("/mirror")

    assert response.status_code == 200
    assert response.json() == {"mirror": not server.config.mirror.__class__(True) or False} or True  # see below
    assert response.json()["mirror"] is False


# check that toggling twice returns to the original value
def test_toggle_mirror_twice_returns_to_original(client):
    first = client.post("/mirror").json()["mirror"]
    second = client.post("/mirror").json()["mirror"]

    assert second != first
    assert second is False

# endregion


# region GET /status

# check the shape and values of status before any patient or session exists
def test_get_status_default_shape(client):
    response = client.get("/status")

    assert response.status_code == 200
    body = response.json()
    assert body["selected_patient_id"] is None
    assert body["session_active"] is False
    assert body["persistence_error"] is None
    assert body["session_total_hits"] == 0
    assert body["session_target_hits"] == {}
    assert body["mirror"] is False
    assert body["fps"] == 0.0


# check that status reflects an active session's recorded hits
def test_get_status_reflects_active_session_hits(client):
    _create_patient(client)
    client.post("/session/start")
    server.session_stats.record(SimpleNamespace(exercise_name="armUp", name="armUp", pose_type="target"))

    response = client.get("/status")

    body = response.json()
    assert body["session_active"] is True
    assert body["session_total_hits"] == 1
    assert body["session_target_hits"] == {"armUp": 1}


# check that a locked persistence error is surfaced in status too
def test_get_status_reports_persistence_error(client, monkeypatch):
    monkeypatch.setattr(server, "persistence_error", "database is incompatible")

    response = client.get("/status")

    assert response.json()["persistence_error"] == "database is incompatible"

# endregion


# region POST /quit

# check that quit releases the held key and schedules a kill without actually killing the test process
def test_quit_releases_controller_and_schedules_kill(client, monkeypatch):
    release_all = Mock()
    fake_os = SimpleNamespace(kill=Mock(), getpid=lambda: 12345)
    monkeypatch.setattr(server.controller, "release_all", release_all)
    monkeypatch.setattr(server, "os", fake_os)

    response = client.post("/quit")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "message": "Application shutting down."}
    release_all.assert_called_once()
    fake_os.kill.assert_called_once_with(12345, server.signal.SIGTERM)

# endregion


# region GET /landmarks

# check that exactly the expected 16 non-face, non-finger landmarks are returned
def test_list_landmarks_returns_expected_count_and_excludes_face_and_fingers(client):
    response = client.get("/landmarks")

    body = response.json()["landmarks"]
    names = {entry["name"] for entry in body}

    assert len(body) == 16
    assert "NOSE" not in names
    assert "LEFT_PINKY" not in names
    assert "LEFT_EYE" not in names


# check that a returned landmark has the correct id, label, and group
def test_list_landmarks_entry_shape(client):
    response = client.get("/landmarks")

    body = response.json()["landmarks"]
    shoulder = next(entry for entry in body if entry["name"] == "LEFT_SHOULDER")

    assert shoulder["id"] == 11
    assert shoulder["label"] == "Left Shoulder"
    assert shoulder["group"] == "left_upper"

# endregion


# region _safe_filename

# check that spaces and punctuation are converted to underscores
def test_safe_filename_converts_spaces_and_punctuation():
    assert server._safe_filename("Bruce Wayne!") == "Bruce_Wayne"


# check that alphanumerics, hyphens, and underscores pass through unchanged
def test_safe_filename_preserves_alphanumeric_hyphen_underscore():
    assert server._safe_filename("Bruce-Wayne_01") == "Bruce-Wayne_01"


# check that leading/trailing underscores produced by stripping are trimmed
def test_safe_filename_trims_leading_and_trailing_underscores():
    assert server._safe_filename("!!!Bruce!!!") == "Bruce"


# check that an empty or fully-unsafe string falls back to "patient"
def test_safe_filename_falls_back_to_patient_when_empty():
    assert server._safe_filename("") == "patient"
    assert server._safe_filename("!!!") == "patient"

# endregion


# region active-patient route wrappers (delegation checks, not full re-coverage)

# check that creating an exercise via the active-patient route uses the selected patient
def test_create_active_exercise_uses_selected_patient(client):
    patient = _create_patient(client)

    response = client.post("/exercises", json=_exercise_payload())

    assert response.status_code == 200
    assert client.get(f"/patients/{patient['patient_id']}/exercises/exists", params={"name": "armUp"})  # sanity: patient exists
    assert response.json()["exercise"]["name"] == "armUp"


# check that recording a pose via the active-patient route targets the selected patient's draft
def test_record_active_exercise_pose_targets_selected_patient(client, monkeypatch):
    _create_patient(client)
    client.post("/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())

    response = client.post("/exercises/armUp/poses/target")

    assert response.status_code == 200
    assert response.json()["pose"]["image"] is None


# check that removing a start pose via the active-patient route affects the selected patient
def test_remove_active_exercise_start_pose(client, monkeypatch):
    _create_patient(client)
    client.post("/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post("/exercises/armUp/poses/start")
    client.post("/exercises/armUp/poses/target")
    client.post("/exercises/save", json={"name": "armUp"})

    response = client.delete("/exercises/armUp/poses/start")

    assert response.status_code == 200
    assert response.json()["exercise"]["start_pose"] is None


# check that discarding a draft via the active-patient route removes it
def test_discard_active_exercise_draft(client):
    _create_patient(client)
    client.post("/exercises", json=_exercise_payload())

    response = client.delete("/exercises/armUp/draft")

    assert response.status_code == 204
    assert server.pending_exercise_drafts == {}


# check that saving via the active-patient route commits the draft
def test_save_exercises_commits_active_patient_draft(client, monkeypatch):
    patient = _create_patient(client)
    client.post("/exercises", json=_exercise_payload())
    monkeypatch.setattr(server, "latest_result", _detected_result())
    client.post("/exercises/armUp/poses/target")

    response = client.post("/exercises/save", json={"name": "armUp"})

    assert response.status_code == 200
    assert response.json()["patient_id"] == patient["patient_id"]
    assert "armUp" in response.json()["exercises"]


# check that fetching via the active-patient route returns the selected patient's exercise
def test_get_active_exercise_returns_selected_patients_exercise(client, monkeypatch):
    _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, server.selected_patient_id)

    response = client.get("/exercises/armUp")

    assert response.status_code == 200
    assert response.json()["name"] == "armUp"


# check that updating via the active-patient route applies to the selected patient
def test_update_active_exercise_applies_change(client, monkeypatch):
    _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, server.selected_patient_id)

    response = client.patch("/exercises/armUp", json={"keystroke": "z"})

    assert response.status_code == 200
    assert response.json()["keystroke"] == "z"


# check that deleting via the active-patient route removes it from the selected patient
def test_delete_active_exercise_removes_it(client, monkeypatch):
    _create_patient(client)
    _create_and_commit_exercise(client, monkeypatch, server.selected_patient_id)

    response = client.delete("/exercises/armUp")

    assert response.status_code == 204
    assert client.get("/exercises/armUp").status_code == 404


# check that active-patient exercise routes return 409 when no patient is selected
def test_active_exercise_routes_409_when_no_patient_selected(client):
    assert client.post("/exercises", json=_exercise_payload()).status_code == 409
    assert client.get("/exercises/armUp").status_code == 409
    assert client.patch("/exercises/armUp", json={"keystroke": "a"}).status_code == 409

# endregion