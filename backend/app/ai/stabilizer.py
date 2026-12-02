"""Temporal stabilization of per-frame gesture predictions.

A gesture is emitted once when it has been the majority over a sliding window
with enough average confidence. Holding the gesture does not re-emit it; the
same gesture is emitted again only after the hand leaves that gesture and a
cooldown has passed. This prevents flicker and repeated messages.
"""
from __future__ import annotations

import time
from collections import Counter, deque
from dataclasses import dataclass


@dataclass
class StableGesture:
    label: str
    confidence: float


class GestureStabilizer:
    def __init__(self, window: int = 8, min_agree: int = 6, min_confidence: float = 0.7,
                 cooldown_s: float = 2.0, clock=time.monotonic):
        if min_agree > window:
            raise ValueError("min_agree must be <= window")
        self.window = window
        self.min_agree = min_agree
        self.min_confidence = min_confidence
        self.cooldown_s = cooldown_s
        self.clock = clock
        self.frames: deque[tuple[str | None, float]] = deque(maxlen=window)
        self.active: str | None = None  # gesture currently being held
        self.last_emitted: str | None = None
        self.last_emitted_at = float("-inf")

    def hold_progress(self, label: str | None) -> float:
        """How close `label` is to becoming stable (0..1), for a UI progress ring.
        Returns 1.0 while that gesture is the one being held."""
        if label is None:
            return 0.0
        if label == self.active:
            return 1.0
        n = sum(1 for lbl, _ in self.frames if lbl == label)
        return round(min(1.0, n / self.min_agree), 3)

    def reset(self) -> None:
        self.frames.clear()
        self.active = None

    def update(self, label: str | None, confidence: float = 0.0) -> StableGesture | None:
        """Feed one frame (label=None when no hand). Returns a gesture when it
        becomes stable and should be emitted, otherwise None."""
        if label is not None and confidence < self.min_confidence:
            label = None  # low-confidence frames count as "no gesture"
        self.frames.append((label, confidence))

        counts = Counter(lbl for lbl, _ in self.frames if lbl is not None)
        if not counts:
            self.active = None
            return None
        top, n = counts.most_common(1)[0]
        if n < self.min_agree:
            if self.active is not None and counts.get(self.active, 0) < self.min_agree:
                self.active = None  # the held gesture has been released
            return None
        if top == self.active:
            return None  # still holding the same gesture

        self.active = top
        now = self.clock()
        if top == self.last_emitted and now - self.last_emitted_at < self.cooldown_s:
            return None
        confs = [c for lbl, c in self.frames if lbl == top]
        self.last_emitted, self.last_emitted_at = top, now
        return StableGesture(top, round(sum(confs) / len(confs), 4))
