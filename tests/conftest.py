import os
from unittest.mock import patch

os.environ.setdefault("PYNPUT_BACKEND", "dummy")
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    # Avoid camera/model initialisation while importing the API application.
    with patch("app.pose.pipeline.PosePipeline") as pipeline_type:
        pipeline_type.return_value.stream.return_value = iter([])

        from app.api import server

        yield TestClient(server.app)
