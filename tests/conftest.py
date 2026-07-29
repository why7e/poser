from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    # temporarily replaces the real .stream method with a fake one
    # for as long as we are inside this 'with' block.
    with patch("app.pipeline.PosePipeline.stream", return_value=iter([])):

        # import server.py now that the fake is active.
        from app import server

        # wrap the real FastAPI app in a TestClient.
        test_client = TestClient(server.app)

        # hand the client to whichever test asked for it.
        yield test_client