# this file contains both jitter analysis and missing sample detection and quantify sampling interval deviations 
# Answers what timing quality problems exist, and how significant are they?
# signal quality tests for valid or unvalid or missing values : 17 unit tests
import math
from dataclasses import dataclass
from statistics import mean
from typing import List, Sequence
from .sampling import analyze_sampling
from numbers import Real
from .signal import Signal, SignalValue
from .validation import validate_timestamps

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

# Situation 1 — if the configured sampling frequency is known already. Suppose a test engineer tells us that the measurement system records at 100 Hz, then can explicitly provide its expected interval of 0.01 seconds.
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
        raise ValueError("Reference interval must be finite and positive.")
    
    # Calculates individual interval deviations
    deviations = [
        interval - reference_interval
        for interval in sampling.intervals
    ]

    absolute_deviations = [abs(deviation) for deviation in deviations]

    mean_absolute_jitter = mean(absolute_deviations)
    max_absolute_jitter = max(absolute_deviations)

    # RMS gives greater weight to larger deviations than the mean absolute jitter does.
    rms_jitter = math.sqrt(mean([deviation ** 2 for deviation in deviations ]))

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

    # Expected time between samples if it was not predefined by engineers.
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
        raise ValueError("Reference interval must be finite and positive.")

    if (
        not math.isfinite(gap_threshold)
        or not 1.0 < gap_threshold <= 2.0
    ):
        raise ValueError("Gap threshold must be greater than 1 and at most 2.")

    if (
        not math.isfinite(ratio_tolerance)
        or not 0 <= ratio_tolerance < 0.5
    ):
        raise ValueError("Ratio tolerance must be between 0 (inclusive) and 0.5 (exclusive).")

    gaps: List[SamplingGap] = []

    total_missing = 0
    unexplained_gap_count = 0

    # here interval means observed interval
    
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


# Missing and invalid value detection and function will classify individual signal values into three categories: Valid, Missing, Invalid.
# will also calculate the following metrics:
#   - Total sample count
#   - Valid, missing and invalid value counts
#   - Measurement value completeness
#   - Usable value percentage
#   - Index and timestamp of every detected issue


# following dataclass SignalValueIssue is for multiple individual signal value isses within the same signal like within the vehicle_speed:

# SignalValueIssue — Issue 1:               SignalValueIssue — Issue 2:
#   Index: 2                                 Index: 5
#   Timestamp: 20 ms                         Timestamp: 50 ms
#   Value: NaN                               Value: Infinity
#   Classification: Missing                  Classification: Invalid
                                                                                                                                                      
@dataclass
class SignalValueIssue:
    index: int
    timestamp: float
    value: SignalValue
    classification: str
    reason: str

# Overall signal quality summary
#       Signal: vehicle_speed
#       Total samples: 10
#       Missing values: 1
#       Invalid values: 1

# Note: will later allow AI agent to generate evidence linked investigation reports
@dataclass
class SignalValueQuality:
    signal_name: str
    sample_count: int
    valid_count: int
    missing_count: int
    invalid_count: int
    issues: List[SignalValueIssue]

    @property
    def completeness_percent(self) -> float | None:

        if self.sample_count == 0:
            return None

        return ((self.sample_count - self.missing_count) / self.sample_count) * 100

    @property
    def usable_percent(self) -> float | None:

        if self.sample_count == 0:
            return None

        return (self.valid_count / self.sample_count) * 100
    

# Final outout of following class will be : classification = missing
#                                           reason = nan_value
def classify_signal_value(value: SignalValue) -> tuple[str, str]:

    # Case 1: missing Python value
    if value is None:
        return "missing", "none_value"

    # Case 2: boolean measurement
    if isinstance(value, bool):
        return "valid", "boolean_value"

    # Case 3: numeric measurement
    if isinstance(value, Real):
        # because pandas commonly represents empty numerical CSV cells as NaN.
        if math.isnan(value):
            return "missing", "nan_value"

        if not math.isfinite(value):
            return "invalid", "infinite_value"

        return "valid", "finite_numeric_value"

    # Case 4: Categorical measurement
    if isinstance(value, str):
        # removes leading and trailing whitespace.
        if not value.strip():
            return "missing", "empty_string"

        return "valid", "categorical_value"

    # Case 5: Unsupported data type
    return "invalid", "unsupported_value_type"



# Implementing overall quality analysis function

def analyze_signal_values(signal: Signal) -> SignalValueQuality:

    validate_timestamps(signal.timestamps)

    if len(signal.timestamps) != len(signal.values):
        raise ValueError("Signal timestamps and values must have equal length.")

    valid_count = 0
    missing_count = 0
    invalid_count = 0

    issues: List[SignalValueIssue] = []

    for index, (timestamp, value) in enumerate(zip(signal.timestamps, signal.values)):

        classification, reason = (classify_signal_value(value))

        if classification == "valid":
            valid_count += 1
            continue

        elif classification == "missing":
            missing_count += 1

        else:
            invalid_count += 1

        issue = SignalValueIssue(
            index=index,
            timestamp=timestamp,
            value=value,
            classification=classification,
            reason=reason,
        )
        # appends to the "issues" dictionary
        issues.append(issue)

    return SignalValueQuality(
        signal_name=signal.name,
        sample_count=len(signal.values),
        valid_count=valid_count,
        missing_count=missing_count,
        invalid_count=invalid_count,
        issues=issues,
    )
