"""In-memory latency tracking with a log file for later analysis."""
from __future__ import annotations

import logging
import threading
from collections import defaultdict, deque

import numpy as np

latency_log = logging.getLogger("wesal.latency")


class LatencyTracker:
    def __init__(self, maxlen: int = 2000):
        self._series: dict[str, deque] = defaultdict(lambda: deque(maxlen=maxlen))
        self._lock = threading.Lock()

    def record(self, name: str, ms: float, **extra) -> None:
        if ms is None or not np.isfinite(ms) or ms < 0 or ms > 600_000:
            return
        with self._lock:
            self._series[name].append(float(ms))
        details = " ".join(f"{k}={v}" for k, v in extra.items())
        latency_log.info("%s=%.2fms %s", name, ms, details)

    def record_quiet(self, name: str, ms: float) -> None:
        """Record for the summary without writing a log line (high-frequency series)."""
        if ms is None or not np.isfinite(ms) or ms < 0:
            return
        with self._lock:
            self._series[name].append(float(ms))

    def summary(self) -> dict:
        with self._lock:
            snapshot = {k: list(v) for k, v in self._series.items()}
        out = {}
        for name, values in snapshot.items():
            if not values:
                continue
            arr = np.array(values)
            out[name] = {
                "count": int(arr.size),
                "mean_ms": round(float(arr.mean()), 2),
                "p50_ms": round(float(np.percentile(arr, 50)), 2),
                "p95_ms": round(float(np.percentile(arr, 95)), 2),
                "max_ms": round(float(arr.max()), 2),
            }
        return out
