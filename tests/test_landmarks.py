from app.domain.landmarks import Landmark, PoseLandmark, PoseResult

def _make_full_pose_result():
    # 33 landmarks to match the full MediaPipe skeleton
    landmarks = tuple(
        Landmark(i * 0.01, i * 0.01, 0.0, 1.0, 1.0)
        for i in range(33)
    )
    return PoseResult(
        timestamp_ms=0,
        image_width=100,
        image_height=100,
        landmarks=landmarks,
    )

# check that detected returns True when landmarks are present
def test_pose_result_detected_when_landmarks_present():
    result = _make_full_pose_result()
    assert result.detected is True

# check that detected returns False when no landmarks are present
def test_pose_result_not_detected_when_no_landmarks():
    result = PoseResult(timestamp_ms=0, image_width=100, image_height=100)
    assert result.detected is False

# check that get returns the correct landmark by name
def test_pose_result_get_returns_correct_landmark():
    result = _make_full_pose_result()
    lm = result.get(PoseLandmark.NOSE)
    assert lm == result.landmarks[0]

# check that get returns None when no landmarks are present
def test_pose_result_get_returns_none_when_not_detected():
    result = PoseResult(timestamp_ms=0, image_width=100, image_height=100)
    assert result.get(PoseLandmark.NOSE) is None

# check that pixel returns the correct pixel coordinate for a landmark
def test_pose_result_pixel_returns_correct_coordinate():
    result = _make_full_pose_result()
    px = result.pixel(PoseLandmark.NOSE)
    lm = result.landmarks[0]
    assert px == (round(lm.x * 100), round(lm.y * 100))

# check that pixel returns None when no landmarks are present
def test_pose_result_pixel_returns_none_when_not_detected():
    result = PoseResult(timestamp_ms=0, image_width=100, image_height=100)
    assert result.pixel(PoseLandmark.NOSE) is None

# check that detected returns True when landmarks are present
def test_pose_result_detected_when_landmarks_present():
    result = _make_full_pose_result()
    assert result.detected is True

# check that detected returns False when no landmarks are present
def test_pose_result_not_detected_when_no_landmarks():
    result = PoseResult(timestamp_ms=0, image_width=100, image_height=100)
    assert result.detected is False