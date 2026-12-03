# this file contains both jitter analysis and missing sample detection and quantify sampling interval deviations 
# Answers what timing quality problems exist, and how significant are they?
import math
from dataclasses import dataclass
from statistics import mean
from typing import List, Sequence
from .sampling import analyze_sampling
from numbers import Real

# Jitter Analysis
@dataclass
class JitterStatistics:
    reference_interval: float
    reference_is_estimated: bool
    deviations: List[float]
    mean_absolute_jitter: float
    max_absolute_jitter: float
    rms_jitter: float
    max_relative_jitter_percent: float

# expected_interval: float | None = None will allow to operate in two different situations.

# Situation 1 — if the configured sampling frequency is known already. Suppose atest engineer tells us that the measurement system records at 100 Hz, then can explicitly provide its expected interval of 0.01 seconds.
# Situation 2 — if  the configured sampling frequency is unknown. like we might receive a CSV measurement file without any recording configuration or metadata. In this situation, estimating the reference interval using the median sampling interval.

def analyze_jitter(
    timestamps: Sequence[float],
    expected_interval: float | None = None,
) -> JitterStatistics:

    sampling = analyze_sampling(timestamps)

    # will help agent distinguish known specifications from inferred information.
    reference_is_estimated = expected_interval is None

    if expected_interval is None:
        reference_interval = sampling.median_interval
    else:
        reference_interval = expected_interval

    if (
        not math.isfinite(reference_interval)
        or reference_interval <= 0
    ):
        raise ValueError(
            "Reference interval must be finite and positive."
        )
    
    # Calculates individual interval deviations
    deviations = [
        interval - reference_interval
        for interval in sampling.intervals
    ]

    absolute_deviations = [
        abs(deviation)
        for deviation in deviations
    ]

    mean_absolute_jitter = mean(absolute_deviations)

    max_absolute_jitter = max(absolute_deviations)

    # RMS gives greater weight to larger deviations than the mean absolute jitter does.
    rms_jitter = math.sqrt(
        mean([
            deviation ** 2
            for deviation in deviations
        ])
    )

    max_relative_jitter_percent = (max_absolute_jitter / reference_interval) * 100

    return JitterStatistics(
        reference_interval=reference_interval,
        reference_is_estimated=reference_is_estimated,
        deviations=deviations,
        mean_absolute_jitter=mean_absolute_jitter,
        max_absolute_jitter=max_absolute_jitter,
        rms_jitter=rms_jitter,
        max_relative_jitter_percent=max_relative_jitter_percent
    )


# Missing Sample analysis

# class MissingSampleStatistics is for Overall measurement quality summary -> e.g. Reference interval: 10 ms, Recorded samples: 5, Estimated missing samples: 2, Completeness: 71.43%
# class SamplingGap is for Individual gap evidence -> Start timestamp: 20 ms, End timestamp: 50 ms, Duration: 30 ms, Estimated missing samples: 2
@dataclass
class SamplingGap:
    start_index: int
    end_index: int
    start_timestamp: float
    end_timestamp: float
    observed_interval: float
    interval_ratio: float
    estimated_missing_samples: int | None
    classification: str

# Overall measurement quality summary
@dataclass
class MissingSampleStatistics:
    reference_interval: float
    reference_is_estimated: bool
    recorded_sample_count: int
    gap_count: int
    gaps: List[SamplingGap]
    estimated_missing_samples: int
    unexplained_gap_count: int
    estimated_completeness_percent: float | None

# gap_threshold: float = 1.5 -> choosing 1.5 times the reference interval as initial threshold for investigating potential missing samples.
def detect_missing_samples(
    timestamps: Sequence[float],
    expected_interval: float | None = None,
    gap_threshold: float = 1.5,
    ratio_tolerance: float = 0.1,
) -> MissingSampleStatistics:

    sampling = analyze_sampling(timestamps)

    reference_is_estimated = expected_interval is None

    reference_interval = (
        sampling.median_interval
        if expected_interval is None
        else expected_interval
    )

    if (
        not isinstance(reference_interval, Real)
        or isinstance(reference_interval, bool)
        or not math.isfinite(reference_interval)
        or reference_interval <= 0
    ):
        raise ValueError(
            "Reference interval must be finite and positive."
        )

    if (
        not math.isfinite(gap_threshold)
        or not 1.0 < gap_threshold <= 2.0
    ):
        raise ValueError(
            "Gap threshold must be greater than 1 "
            "and at most 2."
        )

    if (
        not math.isfinite(ratio_tolerance)
        or not 0 <= ratio_tolerance < 0.5
    ):
        raise ValueError(
            "Ratio tolerance must be between "
            "0 (inclusive) and 0.5 (exclusive)."
        )

    gaps: List[SamplingGap] = []

    total_missing = 0
    unexplained_gap_count = 0

    for index, interval in enumerate(sampling.intervals):

        ratio = interval / reference_interval

        if ratio < gap_threshold:
            continue

        nearest_multiple = math.floor(ratio + 0.5)

        is_consistent = (
            nearest_multiple >= 2
            and math.isclose(
                ratio,
                nearest_multiple,
                rel_tol=0.0,
                abs_tol=ratio_tolerance,
            )
        )

        if is_consistent:
            missing_count = nearest_multiple - 1
            total_missing += missing_count

            classification = "potential_missing_samples"

        else:
            missing_count = None
            unexplained_gap_count += 1

            classification = "unexplained_gap"

        gap = SamplingGap(
            start_index=index,
            end_index=index + 1,
            start_timestamp=timestamps[index],
            end_timestamp=timestamps[index + 1],
            observed_interval=interval,
            interval_ratio=ratio,
            estimated_missing_samples=missing_count,
            classification=classification,
        )

        gaps.append(gap)

    recorded_count = len(timestamps)

    if unexplained_gap_count > 0:
        completeness = None
    else:
        expected_count = recorded_count + total_missing

        completeness = (
            recorded_count / expected_count
        ) * 100

    return MissingSampleStatistics(
        reference_interval=reference_interval,
        reference_is_estimated=reference_is_estimated,
        recorded_sample_count=recorded_count,
        gap_count=len(gaps),
        gaps=gaps,
        estimated_missing_samples=total_missing,
        unexplained_gap_count=unexplained_gap_count,
        estimated_completeness_percent=completeness,
    )
