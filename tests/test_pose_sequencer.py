import pytest

from app.config import SequencerConfig
from app.pose.pose_matcher import MatchResult
from app.pose.pose_sequencer import PoseSequencer


def _make_match(name, matched=True, start_pose=None, hold_duration_seconds=0.0):
    return MatchResult(
        name=name,
        keystroke=None,
        matched=matched,
        score=1.0 if matched else 0.0,
        mean_error_deg=0.0,
        max_error_deg=0.0,
        compared=1,
        start_pose=start_pose,
        hold_duration_seconds=hold_duration_seconds,
    )


@pytest.fixture
def sequencer():
    return PoseSequencer()


@pytest.fixture
def sequencer_with_timeout():
    return PoseSequencer(SequencerConfig(arm_timeout_seconds=2.0))


# region standalone hold tests

# check that a standalone pose with no hold duration holds on the first matched frame
def test_standalone_pose_holds_immediately_when_no_hold_duration(sequencer):
    match = _make_match("armUp", matched=True, hold_duration_seconds=0.0)
    decision = sequencer.update([match], now=0.0)

    assert decision.hold is match
    assert decision.tap is None
    assert decision.best is match


# check that a standalone pose does not hold before its dwell time has elapsed
def test_standalone_pose_does_not_hold_before_dwell_time_elapses(sequencer):
    match = _make_match("armUp", matched=True, hold_duration_seconds=1.0)
    decision = sequencer.update([match], now=0.0)

    assert decision.hold is None


# check that a standalone pose holds once the dwell time has elapsed
def test_standalone_pose_holds_after_dwell_time_elapses(sequencer):
    match = _make_match("armUp", matched=True, hold_duration_seconds=1.0)
    sequencer.update([match], now=0.0)
    decision = sequencer.update([match], now=1.0)

    assert decision.hold is match


# check that breaking a pose mid-dwell resets the timer rather than carrying it over
def test_standalone_pose_dwell_resets_when_match_breaks(sequencer):
    match = _make_match("armUp", matched=True, hold_duration_seconds=1.0)
    sequencer.update([match], now=0.0)

    broken = _make_match("armUp", matched=False, hold_duration_seconds=1.0)
    sequencer.update([broken], now=0.5)

    rematch = _make_match("armUp", matched=True, hold_duration_seconds=1.0)
    decision = sequencer.update([rematch], now=0.6)
    assert decision.hold is None  # freshly restarted, not yet enough elapsed

    decision = sequencer.update([rematch], now=1.6)
    assert decision.hold is rematch


# check that an unmatched pose never holds or becomes best
def test_no_hold_or_best_when_pose_not_matched(sequencer):
    match = _make_match("armUp", matched=False)
    decision = sequencer.update([match], now=0.0)

    assert decision.hold is None
    assert decision.best is None


# check that best reports the top matched pose even while its dwell hasn't completed
def test_best_reports_top_matched_pose_regardless_of_hold_status(sequencer):
    match = _make_match("armUp", matched=True, hold_duration_seconds=5.0)
    decision = sequencer.update([match], now=0.0)

    assert decision.best is match
    assert decision.hold is None


# check that a sequence target is never used for hold, even ranked above a standalone pose
def test_sequence_target_is_skipped_for_hold_even_if_higher_ranked(sequencer):
    target = _make_match("target", matched=True, start_pose="start", hold_duration_seconds=0.0)
    standalone = _make_match("standalone", matched=True, hold_duration_seconds=0.0)
    decision = sequencer.update([target, standalone], now=0.0)

    assert decision.hold is standalone
    assert decision.best is target

# endregion


# region arming and firing tests

# check that a target arms once its start pose is matched
def test_target_arms_when_start_pose_matched(sequencer):
    start = _make_match("start", matched=True)
    target = _make_match("target", matched=False, start_pose="start")
    sequencer.update([start, target], now=0.0)

    assert "target" in sequencer.armed


# check that a target does not arm if it's already matched in the same frame as its start pose
def test_target_does_not_arm_or_fire_if_matched_alongside_start_pose(sequencer):
    start = _make_match("start", matched=True)
    target = _make_match("target", matched=True, start_pose="start")
    decision = sequencer.update([start, target], now=0.0)

    assert "target" not in sequencer.armed
    assert decision.tap is None


# check that an armed target fires a tap once matched, when it has no hold duration
def test_tap_fires_when_armed_target_matched_with_no_hold_duration(sequencer):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start")
    sequencer.update([start, target_unmatched], now=0.0)

    target_matched = _make_match("target", matched=True, start_pose="start", hold_duration_seconds=0.0)
    decision = sequencer.update([target_matched], now=1.0)

    assert decision.tap is target_matched
    assert "target" not in sequencer.armed  # consumed


# check that a tap only fires once the target has been held for its dwell duration
def test_tap_requires_hold_duration_before_firing(sequencer):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start", hold_duration_seconds=0.5)
    sequencer.update([start, target_unmatched], now=0.0)

    target_matched = _make_match("target", matched=True, start_pose="start", hold_duration_seconds=0.5)
    decision = sequencer.update([target_matched], now=1.0)
    assert decision.tap is None  # dwell just started

    decision = sequencer.update([target_matched], now=1.5)
    assert decision.tap is target_matched


# check that after a tap fires, the next rep needs the start pose matched again
def test_next_rep_requires_start_pose_again_after_tap(sequencer):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start")
    sequencer.update([start, target_unmatched], now=0.0)

    target_matched = _make_match("target", matched=True, start_pose="start")
    sequencer.update([target_matched], now=1.0)  # fires, consumes the arm

    decision = sequencer.update([target_matched], now=2.0)
    assert decision.tap is None


# check that when two armed targets match in the same frame, only the higher-ranked one fires
def test_only_highest_ranked_armed_target_fires_when_multiple_armed(sequencer):
    start = _make_match("start", matched=True)
    t1_unmatched = _make_match("t1", matched=False, start_pose="start")
    t2_unmatched = _make_match("t2", matched=False, start_pose="start")
    sequencer.update([start, t1_unmatched, t2_unmatched], now=0.0)

    t1_matched = _make_match("t1", matched=True, start_pose="start")
    t2_matched = _make_match("t2", matched=True, start_pose="start")
    decision = sequencer.update([t1_matched, t2_matched], now=1.0)  # t1 ranked first

    assert decision.tap is t1_matched
    assert "t2" in sequencer.armed  # untouched, still waiting for its own frame


# check that re-matching a start pose while already armed refreshes the arm timestamp
def test_rearming_refreshes_timestamp(sequencer):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start")

    sequencer.update([start, target_unmatched], now=0.0)
    first_armed_at = sequencer._armed["target"][0]

    sequencer.update([start, target_unmatched], now=5.0)
    second_armed_at = sequencer._armed["target"][0]

    assert second_armed_at == 5.0
    assert second_armed_at != first_armed_at

# endregion


# region purge tests

# check that an armed target is purged once its pose is no longer present at all
def test_armed_target_purged_when_pose_no_longer_present(sequencer):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start")
    sequencer.update([start, target_unmatched], now=0.0)
    assert "target" in sequencer.armed

    sequencer.update([start], now=1.0)  # target dropped from ranked entirely
    assert "target" not in sequencer.armed


# check that an empty ranked list (e.g. no pose detected) doesn't wipe armed state
def test_purge_skipped_when_ranked_list_is_empty(sequencer):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start")
    sequencer.update([start, target_unmatched], now=0.0)
    assert "target" in sequencer.armed

    sequencer.update([], now=1.0)
    assert "target" in sequencer.armed

# endregion


# region arm expiry tests

# check that an armed target expires once the timeout window has passed
def test_armed_target_expires_after_timeout(sequencer_with_timeout):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start", hold_duration_seconds=0.0)
    sequencer_with_timeout.update([start, target_unmatched], now=0.0)

    sequencer_with_timeout.update([target_unmatched], now=2.5)  # base timeout is 2.0
    assert "target" not in sequencer_with_timeout.armed


# check that an armed target survives right up to its timeout window
def test_armed_target_survives_within_timeout_window(sequencer_with_timeout):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start", hold_duration_seconds=0.0)
    sequencer_with_timeout.update([start, target_unmatched], now=0.0)

    sequencer_with_timeout.update([target_unmatched], now=1.9)
    assert "target" in sequencer_with_timeout.armed


# check that the expiry window is base timeout plus the target's own hold duration
def test_arm_window_includes_target_hold_duration(sequencer_with_timeout):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start", hold_duration_seconds=3.0)
    sequencer_with_timeout.update([start, target_unmatched], now=0.0)  # window = 2.0 + 3.0 = 5.0

    sequencer_with_timeout.update([target_unmatched], now=4.9)
    assert "target" in sequencer_with_timeout.armed

    sequencer_with_timeout.update([target_unmatched], now=5.1)
    assert "target" not in sequencer_with_timeout.armed


# check that arms never expire when arm_timeout_seconds is None
def test_arm_never_expires_when_timeout_is_none():
    sequencer = PoseSequencer(SequencerConfig(arm_timeout_seconds=None))
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start")
    sequencer.update([start, target_unmatched], now=0.0)

    sequencer.update([target_unmatched], now=1_000_000.0)
    assert "target" in sequencer.armed

# endregion


# region armed property and reset tests

# check that the armed property lists target names oldest-armed first
def test_armed_property_orders_oldest_first(sequencer):
    start_a = _make_match("startA", matched=True)
    target_a = _make_match("targetA", matched=False, start_pose="startA")
    sequencer.update([start_a, target_a], now=0.0)

    start_a_unmatched = _make_match("startA", matched=False)
    start_b = _make_match("startB", matched=True)
    target_b = _make_match("targetB", matched=False, start_pose="startB")
    sequencer.update([start_a_unmatched, start_b, target_a, target_b], now=1.0)

    assert sequencer.armed == ("targetA", "targetB")


# check that reset clears both armed targets and in-progress dwell timers
def test_reset_clears_armed_and_dwell_state(sequencer):
    start = _make_match("start", matched=True)
    target_unmatched = _make_match("target", matched=False, start_pose="start", hold_duration_seconds=1.0)
    sequencer.update([start, target_unmatched], now=0.0)
    assert sequencer.armed == ("target",)

    sequencer.reset()
    assert sequencer.armed == ()

    standalone = _make_match("armUp", matched=True, hold_duration_seconds=1.0)
    sequencer.update([standalone], now=0.0)
    decision = sequencer.update([standalone], now=0.5)
    assert decision.hold is None  # dwell restarted after reset, not enough elapsed

# endregion


# region default clock tests

# check that update() falls back to time.monotonic() when now isn't provided
def test_update_uses_wall_clock_when_now_not_provided(sequencer, monkeypatch):
    import app.pose.pose_sequencer as module

    monkeypatch.setattr(module.time, "monotonic", lambda: 42.0)
    match = _make_match("armUp", matched=True, hold_duration_seconds=0.0)
    decision = sequencer.update([match])

    assert decision.hold is match

# endregion
