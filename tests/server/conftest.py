from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.patients import PatientLibrary
from app.session_stats import SessionStats


@pytest.fixture
def client(tmp_path, monkeypatch):
    with patch("app.pipeline.PosePipeline.stream", return_value=iter([])):
        from app import server

        monkeypatch.setattr(server, "patient_library", PatientLibrary(tmp_path / "patients.db"))
        monkeypatch.setattr(server, "selected_patient_id", None)
        monkeypatch.setattr(server, "matcher", None)
        monkeypatch.setattr(server, "persistence_error", None)
        monkeypatch.setattr(server, "session_active", False)
        monkeypatch.setattr(server, "session_stats", SessionStats())
        monkeypatch.setattr(server, "pending_exercise_drafts", {})
        monkeypatch.setattr(server, "pending_pose_images", {})
        monkeypatch.setattr(server, "latest_frame", None)
        monkeypatch.setattr(server, "latest_result", None)

        test_client = TestClient(server.app)
        yield test_client