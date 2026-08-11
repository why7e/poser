from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.domain.patients import PatientLibrary
from app.services.calibration import CalibrationService
from app.services.session import SessionService

# Importing the API constructs and starts the camera/model pipeline.
with patch("app.pose.pipeline.PosePipeline") as pipeline_type:
    pipeline_type.return_value.stream.return_value = iter([])
    from app.api import server


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "patient_library", PatientLibrary(tmp_path / "patients.db"))
    monkeypatch.setattr(server, "selected_patient_id", None)
    monkeypatch.setattr(server, "matcher", None)
    monkeypatch.setattr(server, "persistence_error", None)
    monkeypatch.setattr(server, "session", SessionService())

    calibration = CalibrationService()
    monkeypatch.setattr(server, "calibration", calibration)
    monkeypatch.setattr(server, "pending_exercise_drafts", calibration.drafts)
    monkeypatch.setattr(server, "pending_pose_images", calibration.images)
    monkeypatch.setattr(server, "calibration_lock", calibration.lock)

    monkeypatch.setattr(server, "latest_frame", None)
    monkeypatch.setattr(server, "latest_result", None)
    monkeypatch.setattr(server, "SESSION_REPORT_DIR", tmp_path / "session_reports")
    monkeypatch.setattr(server, "POSE_IMAGE_DIR", tmp_path / "pose_images")
    monkeypatch.setattr(server.config, "mirror", True)
    server.frame_times.clear()

    yield TestClient(server.app)
