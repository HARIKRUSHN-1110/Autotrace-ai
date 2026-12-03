# Implementing the timestamps sampling analysis module
import math

from dataclasses import dataclass
from statistics import mean, median
from typing import Sequence, List

from .validation import validate_timestamps

# Instead of returning multiple independent values or unstructured dictionary,defined a structured result. So, later other components of project can easily access individual metrics. And will also make it easier for future AI agent to consume structured results.
@dataclass
class SamplingStatistics:
    sample_count: int
    intervals: List[float]
    min_interval: float
    max_interval: float
    mean_interval: float
    median_interval: float
    sampling_frequency: float
    is_uniform: bool


def analyze_sampling(
    timestamps: Sequence[float],
    tolerance: float = 0.01,
) -> SamplingStatistics:

    validate_timestamps(timestamps)

    if len(timestamps) < 2:
        raise ValueError(
            "At least two timestamps are required."
        )

    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError(
            "Tolerance must be finite and non-negative."
        )

    intervals = [timestamps[i] - timestamps[i - 1] for i in range(1, len(timestamps))]

    mean_interval = mean(intervals)
    median_interval = median(intervals)

    sampling_frequency = 1.0 / mean_interval

    # math.isclose(): because floating point calculations in Python are not always exact. e.g. 0.3 - 0.2 will return approximately 0.09999999999999998. Therefore, directly comparing sampling intervals using == could incorrectly classify a uniform signal as non-uniform.

    is_uniform = all(
        math.isclose(
            interval,
            median_interval,
            rel_tol=tolerance,
            abs_tol=0.0,
        )
        for interval in intervals
    )

    return SamplingStatistics(
        sample_count=len(timestamps),
        intervals=intervals,
        min_interval=min(intervals),
        max_interval=max(intervals),
        mean_interval=mean_interval,
        median_interval=median_interval,
        sampling_frequency=sampling_frequency,
        is_uniform=is_uniform,
    )
