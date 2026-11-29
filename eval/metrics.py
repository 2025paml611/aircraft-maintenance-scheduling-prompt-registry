from __future__ import annotations

import math
from typing import Iterable


def percentile(values: Iterable[float], percentile_rank: float) -> float | None:
    ordered = sorted(values)
    if not ordered:
        return None
    if len(ordered) == 1:
        return float(ordered[0])
    position = (len(ordered) - 1) * percentile_rank
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    return float(
        ordered[lower] * (upper - position)
        + ordered[upper] * (position - lower)
    )


def exact_match(actual: dict[str, object], expected: dict[str, object]) -> bool:
    return actual == expected
