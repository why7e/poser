import pytest

from app.landmarks import Landmark, PoseResult
from app.pose_matcher import PoseMatcher
from unittest.mock import patch

from app import server

@pytest.fixture(autouse=True)
def clear_matcher():
    server.matcher.clear()

# HELPER function to create a PoseResult object for testing
def _make_pose_result(landmarks):
    return PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=landmarks,
    )

# HELPER function for tests that just need any valid, detected two-point pose
def _detected_points():
    return (
        Landmark(0.0, 0.0, 0.0, 1.0, 1.0),
        Landmark(0.5, 0.5, 0.0, 1.0, 1.0),
    )

# check that /status returns the current fps and mirror state
def test_status_returns_fps_and_mirror(client):
    response = client.get("/status")
    data = response.json()

    assert response.status_code == 200
    assert data["fps"] == 0.0
    assert data["mirror"] == server.config.mirror

# check that /mirror toggles the mirror state and returns the new state
def test_status_returns_fps_and_mirror_after_update(client):
    response = client.get("/status")
    data = response.json()

    pre_mirror = data["mirror"]

    client.post("/mirror")
    mirrored_response = client.get("/status")
    mirrored_data = mirrored_response.json()

    assert mirrored_response.status_code == 200
    assert mirrored_data["fps"] == 0.0
    assert mirrored_data["mirror"] != pre_mirror

# check that /session/start returns a 200 status code and a JSON response indicating the session has started
def test_session_starts_successfully(client):
    response = client.post("/session/start")
    data = response.json()

    assert response.status_code == 200
    assert server.session_active is True
    assert data["started"] is True

# check that /session/end returns a 200 status code and a JSON response indicating the session has stopped
def test_session_ends_successfully(client):
    server.session_active = True  # assume session is active

    response = client.post("/session/end")
    data = response.json()

    assert response.status_code == 200
    assert server.session_active is False
    assert data["started"] is False

def test_session_end_clears_active_key(client):
    server.session_active = True
    with patch.object(server.controller, "_keyboard") as mock_keyboard:
        server.controller._active_key = "w"

        response = client.post("/session/end")
        data = response.json()

    assert response.status_code == 200
    assert server.session_active is False
    assert data["started"] is False
    assert server.controller._active_key is None  # active key should be cleared

# check that /poses returns the list of saved poses with their names and keystrokes
def test_list_poses_returns_saved_poses(client):
    result = _make_pose_result(_detected_points())
    server.matcher.add_pose("test_pose", result, keystroke="w")

    response = client.get("/poses")
    data = response.json()

    assert response.status_code == 200
    assert data["poses"] == [{"name": "test_pose", "keystroke": "w"}]

# check that /poses/{name}/toggle flips enabled state of the pose and returns the name and new state
def test_toggle_pose_flips_enabled_state_both_ways(client):
    result = _make_pose_result(_detected_points())
    server.matcher.add_pose("test_pose", result, keystroke="w")

    response = client.post("/poses/test_pose/toggle")
    data = response.json()

    assert response.status_code == 200
    assert data["name"] == "test_pose"
    assert data["enabled"] is False  # pose should now be disabled

    # Toggle again to re-enable
    response = client.post("/poses/test_pose/toggle")
    data = response.json()

    assert response.status_code == 200
    assert data["name"] == "test_pose"
    assert data["enabled"] is True  # pose should now be enabled again

# check that /poses/{name}/toggle returns 404 for a non-existent pose
def test_toggle_pose_returns_404_for_nonexistent_pose(client):
    response = client.post("/poses/nonexistent_pose/toggle")
    data = response.json()

    assert response.status_code == 404
    assert "error" in data

# check that /poses/{name} returns the correct pose settings for a saved pose with default tolerance and min_match_ratio
def test_get_pose_settings_returns_correct_default_data(client):
    result = _make_pose_result(_detected_points())
    server.matcher.add_pose("test_pose", result, keystroke="w")

    response = client.get("/poses/test_pose")
    data = response.json()

    assert response.status_code == 200
    assert data["name"] == "test_pose"
    assert data["keystroke"] == "w"
    assert data["enabled"] is True
    assert data["tolerance_deg"] == server.config.matcher.tolerance_deg
    assert data["min_match_ratio"] == server.config.matcher.min_match_ratio
    assert data["image"] is None

# check that /poses/{name} returns the pose's own overrides instead of the defaults when set
def test_get_pose_settings_returns_explicit_overrides(client):
    result = _make_pose_result(_detected_points())
    tolerance_override = server.config.matcher.tolerance_deg + 5.0
    if tolerance_override > 90.0:
        tolerance_override = server.config.matcher.tolerance_deg - 5.0

    min_match_override = server.config.matcher.min_match_ratio + 0.1
    if min_match_override > 1.0:
        min_match_override = server.config.matcher.min_match_ratio - 0.1
    
    server.matcher.add_pose(
        "test_pose",
        result,
        keystroke="w",
        tolerance_deg=tolerance_override,
        min_match_ratio=min_match_override,
    )

    response = client.get("/poses/test_pose")
    data = response.json()

    assert response.status_code == 200
    assert data["name"] == "test_pose"
    assert data["keystroke"] == "w"
    assert data["tolerance_deg"] == tolerance_override
    assert data["min_match_ratio"] == min_match_override

# check that /poses/{name} returns 404 for a non-existent pose
def test_get_pose_settings_returns_404_for_nonexistent_pose(client):
    name = "nonexistent_pose"
    response = client.get(f"/poses/{name}")
    data = response.json()

    assert response.status_code == 404
    assert data["detail"] == f"Pose with name {name!r} does not exist."