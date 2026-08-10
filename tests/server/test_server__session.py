from types import SimpleNamespace
from unittest.mock import Mock

from app.api import server


def _patient_payload(**overrides):
    data = dict(
        mrn="MRN-0001", first_name="Bruce", last_name="Wayne",
        gender="male", date_of_birth="1990-01-01", rehabilitation_type="shoulder",
    )
    data.update(overrides)
    return data


def _create_patient(client, **overrides):
    return client.post("/patients", json=_patient_payload(**overrides)).json()


def _hit(exercise_name="armUp", pose_type="target"):
    """Minimal duck-typed stand-in for a MatchResult, for session_stats.record()."""
    return SimpleNamespace(exercise_name=exercise_name, name=exercise_name, pose_type=pose_type)


# region POST /patient/select

# check that selecting an existing patient by body returns it and builds a matcher
def test_select_patient_body_sets_selection_and_matcher(client):
    created = _create_patient(client, mrn="MRN-0001")
    _create_patient(client, mrn="MRN-0002", first_name="Clark", last_name="Kent")

    response = client.post("/patient/select", json={"patient_id": created["patient_id"]})

    assert response.status_code == 200
    assert response.json()["selected_patient_id"] == created["patient_id"]
    assert server.matcher is not None


# check that selecting a missing patient returns 404
def test_select_patient_body_404_when_missing(client):
    response = client.post("/patient/select", json={"patient_id": "does-not-exist"})

    assert response.status_code == 404


# check that switching to a different patient resets controller and sequencer
def test_select_patient_body_resets_controller_and_sequencer_when_switching(client, monkeypatch):
    first = _create_patient(client, mrn="MRN-0001")
    second = _create_patient(client, mrn="MRN-0002", first_name="Clark", last_name="Kent")
    release_all = Mock()
    reset = Mock()
    monkeypatch.setattr(server.controller, "release_all", release_all)
    monkeypatch.setattr(server.sequencer, "reset", reset)

    client.post("/patient/select", json={"patient_id": second["patient_id"]})

    release_all.assert_called_once()
    reset.assert_called_once()

# endregion


# region POST /session/start

# check that starting with no patient selected and none given returns 409
def test_start_session_409_when_no_patient_selected(client):
    response = client.post("/session/start")

    assert response.status_code == 409
    assert server.session.active is False


# check that starting against the already-selected patient succeeds with zeroed stats
def test_start_session_succeeds_with_already_selected_patient(client):
    patient = _create_patient(client)

    response = client.post("/session/start")

    assert response.status_code == 200
    body = response.json()
    assert body["started"] is True
    assert body["patient_id"] == patient["patient_id"]
    assert body["stats"]["total_hits"] == 0
    assert server.session.active is True


# check that supplying patient_id in the body selects that patient before starting
def test_start_session_selects_patient_from_body(client):
    first = _create_patient(client, mrn="MRN-0001")
    second = _create_patient(client, mrn="MRN-0002", first_name="Clark", last_name="Kent")
    # first is auto-selected on creation; explicitly start against second instead
    response = client.post("/session/start", json={"patient_id": second["patient_id"]})

    assert response.status_code == 200
    assert response.json()["patient_id"] == second["patient_id"]
    assert server.selected_patient_id == second["patient_id"]


# check that an invalid patient_id in the body returns 404 and does not start a session
def test_start_session_404_for_invalid_patient_id_in_body(client):
    _create_patient(client)

    response = client.post("/session/start", json={"patient_id": "does-not-exist"})

    assert response.status_code == 404
    assert server.session.active is False


# check that starting resets the sequencer, controller, and an existing matcher
def test_start_session_resets_sequencer_controller_and_matcher(client, monkeypatch):
    _create_patient(client)
    release_all = Mock()
    sequencer_reset = Mock()
    matcher_reset = Mock()
    monkeypatch.setattr(server.controller, "release_all", release_all)
    monkeypatch.setattr(server.sequencer, "reset", sequencer_reset)
    monkeypatch.setattr(server.matcher, "reset", matcher_reset)

    client.post("/session/start")

    release_all.assert_called_once()
    sequencer_reset.assert_called_once()
    matcher_reset.assert_called_once()


# check that starting clears a previously matched exercise so /match reports nothing
def test_start_session_clears_latest_valid_exercise(client, monkeypatch):
    _create_patient(client)
    monkeypatch.setattr(server.session, "latest_valid_exercise", "armUp")

    client.post("/session/start")

    assert server.session.latest_valid_exercise is None


# check that starting a new session resets stats even if the previous session had recorded hits
def test_start_session_resets_stats_from_previous_session(client):
    _create_patient(client)
    client.post("/session/start")
    server.session.stats.record(_hit())
    assert server.session.stats.total_hits == 1

    response = client.post("/session/start")

    assert response.json()["stats"]["total_hits"] == 0
    assert server.session.stats.total_hits == 0

# endregion


# region POST /session/end

# check that ending an active session deactivates it and returns final stats with a download link
def test_end_session_deactivates_and_returns_stats_with_download_url(client):
    _create_patient(client)
    client.post("/session/start")
    server.session.stats.record(_hit())

    response = client.post("/session/end")

    assert response.status_code == 200
    body = response.json()
    assert body["started"] is False
    assert body["stats"]["total_hits"] == 1
    assert body["download_url"] == "/session/stats/download"
    assert server.session.active is False
    assert server.session.latest_report is not None
    assert server.session.latest_report.exists()


# check that ending without ever starting is safe and reports no download available
def test_end_session_without_starting_is_safe_with_no_download(client):
    response = client.post("/session/end")

    assert response.status_code == 200
    body = response.json()
    assert body["started"] is False
    assert body["download_url"] is None
    assert server.session.latest_report is None


# check that ending resets controller, sequencer, and an existing matcher
def test_end_session_resets_controller_sequencer_and_matcher(client, monkeypatch):
    _create_patient(client)
    client.post("/session/start")
    release_all = Mock()
    sequencer_reset = Mock()
    matcher_reset = Mock()
    monkeypatch.setattr(server.controller, "release_all", release_all)
    monkeypatch.setattr(server.sequencer, "reset", sequencer_reset)
    monkeypatch.setattr(server.matcher, "reset", matcher_reset)

    client.post("/session/end")

    release_all.assert_called_once()
    sequencer_reset.assert_called_once()
    matcher_reset.assert_called_once()


# check that calling end twice in a row does not error and keeps the same ended_at
def test_end_session_is_idempotent(client):
    _create_patient(client)
    client.post("/session/start")
    client.post("/session/end")
    first_ended_at = server.session.stats.ended_at

    response = client.post("/session/end")

    assert response.status_code == 200
    assert server.session.stats.ended_at == first_ended_at

# check that ending a session after the patient has been deleted still generates a report and uses the patient_id in the filename
def test_end_session_falls_back_to_patient_id_when_patient_deleted_mid_session(client):
    patient = _create_patient(client)
    client.post("/session/start")
    server.session.stats.record(_hit())
    client.delete(f"/patients/{patient['patient_id']}")  # also calls session_stats.end() internally

    response = client.post("/session/end")

    assert response.status_code == 200
    assert server.session.latest_report is not None
    assert server.session.latest_report.exists()
    assert patient["patient_id"] in server.session.latest_report.name

# endregion


# region GET /session/stats

# check that stats reflect the current in-progress session
def test_get_session_stats_reflects_active_session(client):
    _create_patient(client)
    client.post("/session/start")
    server.session.stats.record(_hit())

    response = client.get("/session/stats")

    assert response.status_code == 200
    assert response.json()["total_hits"] == 1


# check that stats before any session has started come back in their empty shape
def test_get_session_stats_empty_before_any_session(client):
    response = client.get("/session/stats")

    body = response.json()
    assert body["total_hits"] == 0
    assert body["started_at"] is None

# endregion


# region GET /session/stats/download

# check that download returns 404 when no report has ever been generated
def test_download_session_stats_404_when_no_report_generated(client):
    response = client.get("/session/stats/download")

    assert response.status_code == 404


# check that download returns 404 when the recorded report path no longer exists on disk
def test_download_session_stats_404_when_report_file_missing(client, tmp_path):
    monkeypatch_path = tmp_path / "deleted_report.xlsx"  # never created
    server.session.latest_report = monkeypatch_path

    response = client.get("/session/stats/download")

    assert response.status_code == 404


# check that a successfully generated report downloads with the correct content type
def test_download_session_stats_succeeds_after_end_session(client):
    _create_patient(client)
    client.post("/session/start")
    client.post("/session/end")

    response = client.get("/session/stats/download")

    assert response.status_code == 200
    assert response.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# endregion


# region GET /match

# check that no session active reports unmatched regardless of latest_valid_exercise
def test_match_reports_unmatched_when_session_inactive(client, monkeypatch):
    monkeypatch.setattr(server.session, "latest_valid_exercise", "armUp")

    response = client.get("/match")

    assert response.json()["matched"] is False


# check that an active session with no currently matched exercise reports unmatched
def test_match_reports_unmatched_when_no_current_match(client):
    _create_patient(client)
    client.post("/session/start")

    response = client.get("/match")

    assert response.json()["matched"] is False


# check that an active session with a current match reports it along with the selected patient
def test_match_reports_matched_exercise_and_patient(client, monkeypatch):
    patient = _create_patient(client)
    client.post("/session/start")
    monkeypatch.setattr(server.session, "latest_valid_exercise", "armUp")

    response = client.get("/match")

    body = response.json()
    assert body["matched"] is True
    assert body["exercise_name"] == "armUp"
    assert body["patient_id"] == patient["patient_id"]

# endregion
