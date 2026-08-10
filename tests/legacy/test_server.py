import pytest

from app.domain.landmarks import Landmark, PoseResult
from unittest.mock import patch

from app.api import server

@pytest.fixture(autouse=True)
def reset_server_state():
    server.matcher.clear()
    with patch.object(server.matcher, "save", return_value=None):
        yield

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

# check that /match returns no match when session is inactive
def test_match_returns_no_match_when_session_inactive(client):
    server.session_active = False

    response = client.get("/match")
    data = response.json()

    assert response.status_code == 200
    assert data["matched"] is False
    assert data["name"] is None

# check that /match returns no match when there is no latest result
def test_match_returns_no_match_when_no_result(client):
    server.session_active = True
    server.latest_result = None

    response = client.get("/match")
    data = response.json()

    assert response.status_code == 200
    assert data["matched"] is False
    assert data["name"] is None

# check that /match returns no match when no pose matches the latest result
def test_match_returns_no_match_when_no_pose_matches(client):
    server.session_active = True
    server.latest_result = _make_pose_result(_detected_points())

    response = client.get("/match")
    data = response.json()

    assert response.status_code == 200
    assert data["matched"] is False
    assert data["name"] is None

# check that /match returns a match when a pose matches the latest result
def test_match_returns_match_when_pose_matches(client):
    from app.pose.pose_matcher import MatchResult

    server.session_active = True
    server.latest_result = _make_pose_result(_detected_points())

    fake_match = MatchResult(
        name="test_pose",
        keystroke="w",
        matched=True,
        score=1.0,
        mean_error_deg=0.0,
        max_error_deg=0.0,
        compared=3,
    )

    with patch.object(server.matcher, "match", return_value=fake_match):
        response = client.get("/match")
        data = response.json()

    assert response.status_code == 200
    assert data["matched"] is True
    assert data["name"] == "test_pose"

# check that /poses/save saves the pose library and returns the correct response
def test_save_poses_saves_library(client):
    from pathlib import Path

    server.pending_pose_image = None

    with patch.object(server.matcher, "save", return_value=Path("poses.json")) as mock_save:
        response = client.post("/poses/save")
        data = response.json()

        mock_save.assert_called_once()

    assert response.status_code == 200
    assert data["message"] == "Pose library saved"
    assert data["path"] == "poses.json"
    assert "poses" in data

# check that /poses/load loads the pose library and returns the correct response
def test_load_poses_loads_library(client):
    with patch.object(server.matcher, "load", return_value=("test_pose",)) as mock_load:
        response = client.post("/poses/load")
        data = response.json()

        mock_load.assert_called_once()

    assert response.status_code == 200
    assert data["message"] == "Pose library loaded"
    assert data["poses"] == ["test_pose"]

# check that /poses/load returns an empty list when no pose library is found
def test_load_poses_returns_empty_when_no_library(client):
    with patch.object(server.matcher, "load", side_effect=FileNotFoundError):
        response = client.post("/poses/load")
        data = response.json()

    assert response.status_code == 200
    assert data["message"] == "No saved pose library found"
    assert data["poses"] == []

# check that /poses/{name} PATCH updates keystroke and tolerance settings without renaming
def test_update_pose_settings_updates_without_rename(client):
    result = _make_pose_result(_detected_points())
    server.matcher.add_pose("test_pose", result, keystroke="w")

    response = client.patch("/poses/test_pose", json={
        "keystroke": "a",
        "tolerance_deg": 20.0,
        "min_match_ratio": 0.8,
    })
    data = response.json()

    assert response.status_code == 200
    assert data["keystroke"] == "a"
    assert data["tolerance_deg"] == 20.0
    assert data["min_match_ratio"] == 0.8
    assert data["name"] == "test_pose"

# check that /poses/{name} PATCH renames the pose when new_name is provided
def test_update_pose_settings_renames_pose(client):
    result = _make_pose_result(_detected_points())
    server.matcher.add_pose("old_name", result, keystroke="w")

    response = client.patch("/poses/old_name", json={
        "new_name": "new_name",
        "keystroke": "w",
    })
    data = response.json()

    assert response.status_code == 200
    assert data["name"] == "new_name"
    assert server.matcher.get("new_name") is not None
    assert server.matcher.get("old_name") is None

# check that /poses/{name} PATCH returns 400 for an invalid tolerance_deg override
def test_update_pose_settings_returns_400_for_invalid_tolerance(client):
    result = _make_pose_result(_detected_points())
    server.matcher.add_pose("test_pose", result, keystroke="w")

    response = client.patch("/poses/test_pose", json={
        "tolerance_deg": 91.0,
    })
    data = response.json()

    assert response.status_code == 400
    assert "detail" in data

# check that /poses/{name} PATCH returns 400 for a nonexistent pose
def test_update_pose_settings_returns_400_for_nonexistent_pose(client):
    response = client.patch("/poses/nonexistent_pose", json={
        "keystroke": "w",
    })
    data = response.json()

    assert response.status_code == 400
    assert "detail" in data

# check that /poses/add returns 400 when no name is provided
def test_add_pose_returns_400_when_no_name(client):
    response = client.post("/poses/add", json={})
    data = response.json()

    assert response.status_code == 400
    assert data["error"] == "Pose name is required"

# check that /poses/add returns 400 when no pose is detected
def test_add_pose_returns_400_when_no_pose_detected(client):
    server.latest_result = None

    response = client.post("/poses/add", json={"name": "test_pose"})
    data = response.json()

    assert response.status_code == 400
    assert data["error"] == "No pose detected. Please stand in front of the camera."

# check that /poses/add successfully adds a pose when a valid pose is detected
def test_add_pose_successfully_adds_pose(client):
    server.latest_result = _make_pose_result(_detected_points())
    server.latest_frame = None  # no frame, skips image saving branch

    response = client.post("/poses/add", json={
        "name": "test_pose",
        "keystroke": "w",
    })
    data = response.json()

    assert response.status_code == 200
    assert data["name"] == "test_pose"
    assert data["keystroke"] == "w"
    assert "test_pose" in server.matcher.names

# check that /poses/add returns 400 when a pose with the same name already exists
def test_add_pose_returns_400_on_duplicate_name(client):
    result = _make_pose_result(_detected_points())
    server.latest_result = result
    server.latest_frame = None
    server.matcher.add_pose("test_pose", result)

    response = client.post("/poses/add", json={"name": "test_pose"})
    data = response.json()

    assert response.status_code == 400
    assert "error" in data