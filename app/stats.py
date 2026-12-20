"""Summary statistics for a list of numbers."""

import statistics
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Summary:
    count: int
    mean: float
    median: float
    minimum: float
    maximum: float
    # Sample standard deviation (n - 1). Undefined for a single value.
    stdev: float | None


def summarize(values: Sequence[float]) -> Summary:
    if not values:
        raise ValueError("values must not be empty")
    return Summary(
        count=len(values),
        mean=statistics.fmean(values),
        median=statistics.median(values),
        minimum=min(values),
        maximum=max(values),
        stdev=statistics.stdev(values) if len(values) > 1 else None,
    )
