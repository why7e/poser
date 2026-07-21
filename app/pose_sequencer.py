"""
Start-pose -> target-pose handler.

A ``SavedPose`` can name another pose as its ``start_pose``. The sequencer
watches the ranked matches each frame and:

  * **arms** a target once its start pose is matched, and
  * **fires** the target's keystroke as a single tap once the target is then
    matched, consuming the arm. The next rep requires the start pose again.

Poses with no ``start_pose`` are left untouched: the sequencer reports which one
to *hold*, exactly reproducing the old ``PoseMatcher.match`` behavior.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from .config import SequencerConfig
from .pose_matcher import MatchResult


@dataclass(frozen=True, slots=True)
class SequencerDecision:
    """
    What the input layer should do this frame.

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
    """
    Tracks which sequence targets are currently armed and turns each frame's
    ranked matches into a hold/tap decision.
    """

    def __init__(self, config: SequencerConfig | None = None) -> None:
        self._config = config or SequencerConfig()
        # Target pose name -> time it was last armed. Presence in the
        # map means "armed and waiting for the target pose to be matched".
        self._armed: dict[str, float] = {}

    @property
    def armed(self) -> tuple[str, ...]:
        """Names of currently armed target poses, oldest-armed first."""
        return tuple(
            name for name, _ in sorted(self._armed.items(), key=lambda kv: kv[1])
        )

    def reset(self) -> None:
        """Forget all arming state. Call on session start/end."""
        self._armed.clear()

    def update(
        self, ranked: list[MatchResult], now: float | None = None
    ) -> SequencerDecision:
        """
        Advance the state machine by one frame and return what to do.

        `ranked` is the matcher's output for this frame, best-first (as from
        ``PoseMatcher.rank``). `now` is a monotonic timestamp; defaults to
        ``time.monotonic()`` and is injectable for tests.
        """
        if now is None:
            now = time.monotonic()

        # 1. Snapshot. `matched` preserves rank order for first-match-wins below.
        present = {r.name for r in ranked}
        matched = [r for r in ranked if r.matched]
        matched_names = {r.name for r in matched}

        # 2. Purge armed targets that no longer exist / were disabled. Skipped
        #    when nothing was ranked at all.
        if ranked:
            for name in [n for n in self._armed if n not in present]:
                del self._armed[name]

        # 3. Expire arms older than the timeout (None = never expire).
        timeout = self._config.arm_timeout_seconds
        if timeout is not None:
            for name in [
                n for n, t in self._armed.items() if now - t >= timeout
            ]:
                del self._armed[name]

        # 4. Fire: the best matched pose that is currently armed completes a rep.
        #    Consumed regardless of whether it has a keystroke bound (the rep
        #    still happened). At most one tap per frame.
        tap: MatchResult | None = None
        for r in matched:
            if r.name in self._armed:
                tap = r
                del self._armed[r.name]
                break

        # 5. Arm: every matched pose arms any target linked to it that is not
        #    itself currently matched. Re-arming refreshes the timestamp.
        for r in ranked:
            if r.start_pose in matched_names and r.name not in matched_names:
                self._armed[r.name] = now

        # 6. Hold: the single best matched pose drives the held key, but only if
        #    it is standalone. A matched-but-unarmed sequence target suppresses
        #    all output this frame.
        best = matched[0] if matched else None
        hold = best if best is not None and best.start_pose is None else None

        return SequencerDecision(best=best, hold=hold, tap=tap)
