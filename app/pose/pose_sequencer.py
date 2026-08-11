"""Start-pose -> target-pose handler.

A ``SavedPose`` can name another pose as its ``start_pose``. The sequencer
watches the ranked matches each frame and:

  * **arms** a target once its start pose is matched, and
  * **fires** the target's keystroke as a single tap once the target is then
    matched for long enough (see ``hold_duration_seconds``), consuming the
    arm. The next rep requires the start pose again.

Poses with no ``start_pose`` are left untouched: the sequencer reports the
best-scoring standalone pose to *hold*, but only after the required dwell time.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from ..config import SequencerConfig
from .pose_matcher import MatchResult


@dataclass(frozen=True, slots=True)
class SequencerDecision:
    """What the input layer should do this frame.

    Attributes:
        best: The best matched pose this frame (or None), regardless of whether
            it is standalone or a sequence target. Purely for display/overlay.
        hold: The standalone pose whose key should be held down (None to
            release).
        tap: Keystroke that should be triggered (down and up). Occurs when a
             target pose is identified.

    """

    best: MatchResult | None
    hold: MatchResult | None
    tap: MatchResult | None


class PoseSequencer:
    """Turn ranked frame matches into hold and tap decisions.

    Track which sequence targets are currently armed between frames.
    """

    def __init__(self, config: SequencerConfig | None = None) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Args:
            config: Configuration controlling this operation (SequencerConfig | None).

        Returns:
            None.

        """
        self._config = config or SequencerConfig()
        # Target pose name -> (armed_at, timeout_seconds). timeout_seconds is
        # None when arms never expire. Presence in the map means "armed and
        # waiting for the target pose to be matched".
        self._armed: dict[str, tuple[float, float | None]] = {}
        # Pose name -> when the current continuous match streak began.
        # Used so the target must stay matched for hold_duration_seconds.
        self._dwell_started: dict[str, float] = {}

    @property
    def armed(self) -> tuple[str, ...]:
        """Names of currently armed target poses, oldest-armed first.

        Returns:
            tuple[str, ...].

        """
        return tuple(
            name
            for name, (armed_at, _) in sorted(
                self._armed.items(), key=lambda kv: kv[1][0]
            )
        )

    def reset(self) -> None:
        """Forget all arming and dwell state. Call on session start/end.

        Returns:
            None.

        """
        self._armed.clear()
        self._dwell_started.clear()

    def update(
        self, ranked: list[MatchResult], now: float | None = None
    ) -> SequencerDecision:
        """Advance the state machine by one frame and return what to do.

        `ranked` is the matcher's output for this frame, best-first (as from
        ``PoseMatcher.rank``). `now` is a monotonic timestamp; defaults to
        ``time.monotonic()`` and is injectable for tests.

        Args:
            ranked: Ranked (list[MatchResult]).
            now: Current monotonic timestamp (float | None).

        Returns:
            SequencerDecision.

        """
        if now is None:
            now = time.monotonic()

        # 1. Snapshot. `matched` preserves rank order for first-match-wins below.
        present = {r.name for r in ranked}
        matched = [r for r in ranked if r.matched]
        matched_names = {r.name for r in matched}

        # Drop dwell timers for poses that are no longer matched this frame.
        # Breaking the pose means the hold-duration timer starts again.
        for name in [n for n in self._dwell_started if n not in matched_names]:
            del self._dwell_started[name]

        # 2. Purge armed targets that no longer exist / were disabled. Skipped
        #    when nothing was ranked at all.
        if ranked:
            for name in [n for n in self._armed if n not in present]:
                del self._armed[name]
                self._dwell_started.pop(name, None)

        # 3. Expire arms past their window (None = never expire). The window
        #    is base arm_timeout plus the target's hold_duration so a long
        #    hold requirement does not eat into time to reach the target.
        for name, (armed_at, timeout) in list(self._armed.items()):
            if timeout is not None and now - armed_at >= timeout:
                del self._armed[name]
                self._dwell_started.pop(name, None)

        # 4. Fire: the best matched pose that is currently armed completes a
        #    rep, but only after it has been held long enough. Consumed
        #    regardless of whether it has a keystroke bound (the rep still
        #    happened). At most one tap per frame.
        tap: MatchResult | None = None
        for r in matched:
            if r.name not in self._armed:
                continue
            if not self._has_held_long_enough(r, now):
                continue
            tap = r
            del self._armed[r.name]
            self._dwell_started.pop(r.name, None)
            break

        # 5. Arm: every matched pose arms any target linked to it that is not
        #    itself currently matched. Re-arming refreshes the timestamp.
        base_timeout = self._config.arm_timeout_seconds
        for r in ranked:
            if r.start_pose in matched_names and r.name not in matched_names:
                if base_timeout is None:
                    timeout: float | None = None
                else:
                    timeout = base_timeout + r.hold_duration_seconds
                self._armed[r.name] = (now, timeout)

        # 6. Hold: the best matched *standalone* pose drives the held key once
        #    it has been held long enough. Sequence targets are skipped rather
        #    than suppressing the frame, so a higher-scoring sequence cannot
        #    starve a standalone exercise.
        best = matched[0] if matched else None
        hold: MatchResult | None = None
        standalone = next((r for r in matched if r.start_pose is None), None)
        if standalone is not None and self._has_held_long_enough(standalone, now):
            hold = standalone

        return SequencerDecision(best=best, hold=hold, tap=tap)

    def _has_held_long_enough(self, result: MatchResult, now: float) -> bool:
        """Return whether ``result`` has stayed matched for its hold duration.

        ``hold_duration_seconds == 0`` keeps the old instant behaviour.
        Otherwise the first matched frame starts a timer; later frames only
        succeed once enough time has passed without leaving the pose.

        Args:
            result: Current pose-estimation or match result (MatchResult).
            now: Current monotonic timestamp (float).

        Returns:
            bool.

        """
        duration = result.hold_duration_seconds
        if duration <= 0:
            return True

        started_at = self._dwell_started.get(result.name)
        if started_at is None:
            # First frame of this match streak — start the timer, do not fire yet.
            self._dwell_started[result.name] = now
            return False

        return (now - started_at) >= duration
