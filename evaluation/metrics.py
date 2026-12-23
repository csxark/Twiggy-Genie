from __future__ import annotations

import math
import statistics


def latency_summary(values: list[float]) -> dict:
    if not values:
        return {"count": 0, "mean_ms": None, "median_ms": None, "p95_ms": None, "min_ms": None, "max_ms": None}
    ordered = sorted(values)
    return {"count": len(values), "mean_ms": round(statistics.fmean(values), 2), "median_ms": round(statistics.median(values), 2), "p95_ms": round(ordered[max(0, math.ceil(.95 * len(ordered)) - 1)], 2), "min_ms": round(ordered[0], 2), "max_ms": round(ordered[-1], 2)}
