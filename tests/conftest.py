import app.pipeline as pipeline_module
from app.pipeline import PosePipeline


class _FakePoseTracker:
    """Stand-in for the real PoseTracker so PosePipeline's constructor never
    loads mediapipe's actual model or touches GPU/GL libraries."""

    def __init__(self, *args, **kwargs):
        pass

    def process(self, frame, timestamp_ms):
        raise NotImplementedError("stubbed for tests")

    def close(self):
        pass


pipeline_module.PoseTracker = _FakePoseTracker
PosePipeline.stream = lambda self: iter([])

from app import server

import pytest
from fastapi.testclient import TestClient

from app.patients import PatientLibrary
from app.session_stats import SessionStats


@pytest.fixture
def client(tmp_path, monkeypatch):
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
    monkeypatch.setattr(server, "latest_session_report", None)
    monkeypatch.setattr(server, "SESSION_REPORT_DIR", tmp_path / "session_reports")

    test_client = TestClient(server.app)
    yield test_client