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
from typing import Mapping
from .thresholds import SignalThreshold, RateOfChangeThreshold, NoiseThreshold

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


# Physical range validation

# need "deviation" because we do not only want to determine whether a signal violates a threshold. We also want to know by how much.
@dataclass
class RangeViolation:
    index: int
    timestamp: float
    value: float
    violated_threshold: float
    direction: str
    deviation: float


@dataclass
class SignalRangeQuality:
    signal_name: str
    threshold: SignalThreshold
    sample_count: int
    evaluated_count: int
    within_range_count: int
    below_minimum_count: int
    above_maximum_count: int
    skipped_count: int
    violations: List[RangeViolation]

    @property
    def violation_count(self) -> int:

        return (self.below_minimum_count + self.above_maximum_count)
    
    @property
    def compliance_percent(self) -> float | None:

        if self.evaluated_count == 0:
            return None

        return (self.within_range_count / self.evaluated_count) * 100
    
    @property
    def evaluation_coverage_percent(self) -> float | None:

        if self.sample_count == 0:
            return None

        return (self.evaluated_count / self.sample_count) * 100
    

def validate_signal_range(
    signal: Signal,
    threshold: SignalThreshold,
) -> SignalRangeQuality:

    validate_timestamps(signal.timestamps)

    if len(signal.timestamps) != len(signal.values):
        raise ValueError("Signal timestamps and values must have equal length.")

    evaluated_count = 0
    within_range_count = 0
    below_minimum_count = 0
    above_maximum_count = 0
    skipped_count = 0

    violations: List[RangeViolation] = []

    # Why to use classification again because before checking physical plausibility, need to establish whether the measurement is available and mathematically usable. For example, we cannot meaningfully check whether None lies between 0 and 250.
    for index, (timestamp, value) in enumerate(zip(signal.timestamps, signal.values)):

        classification, reason = (classify_signal_value(value))

        # Step 1: Skip missing and invalid values
        if classification != "valid":

            skipped_count += 1
            continue

        # Step 2: Reject non-numeric measurements
        if (not isinstance(value, Real) or isinstance(value, bool)):

            raise ValueError(f"Signal '{signal.name}' must contain numeric values for range validation.")

        evaluated_count += 1

        # Step 3: Check minimum threshold
        if (threshold.min_value is not None and value < threshold.min_value):

            below_minimum_count += 1

            violation = RangeViolation(
                index=index,
                timestamp=timestamp,
                value=value,
                violated_threshold=threshold.min_value,
                direction="below_minimum",
                deviation=threshold.min_value - value,
            )

            violations.append(violation)

        # Step 4: Check maximum threshold
        elif (threshold.max_value is not None and value > threshold.max_value):

            above_maximum_count += 1

            violation = RangeViolation(
                index=index,
                timestamp=timestamp,
                value=value,
                violated_threshold=threshold.max_value,
                direction="above_maximum",
                deviation=value - threshold.max_value,
            )

            violations.append(violation)

        # Step 5: Measurement is within range
        else:
            within_range_count += 1

    return SignalRangeQuality(
        signal_name=signal.name,
        threshold=threshold,
        sample_count=len(signal.values),
        evaluated_count=evaluated_count,
        within_range_count=within_range_count,
        below_minimum_count=below_minimum_count,
        above_maximum_count=above_maximum_count,
        skipped_count=skipped_count,
        violations=violations,
    )


# Multi-signal engineering validation engine

# Combinimg threshold validation for multiple signals as implemented individual signal validation. So, automating it for multiple signals, just as previously did with synchronization.

def validate_signal_ranges(
    signals: Sequence[Signal],
    thresholds: Mapping[str, SignalThreshold],
) -> dict[str, SignalRangeQuality]:

    signal_names = [signal.name for signal in signals]

    if len(signal_names) != len(set(signal_names)):
        raise ValueError("Duplicate signal names are not allowed.")

    unknown_signals = (set(thresholds) - set(signal_names))

    if unknown_signals:
        raise KeyError(f"Thresholds configured for unknown signals: " f"{sorted(unknown_signals)}")

    results: dict[str, SignalRangeQuality] = {}

    for signal in signals:

        if signal.name not in thresholds:
            continue

        threshold = thresholds[signal.name]

        result = validate_signal_range(signal, threshold)

        results[signal.name] = result

    return results


# Rate of change quality checking

# storing two indices and two timestamps because in range validation, each violation belongs to an individual measurement. And in rate of change validation, each violation belongs to a transition between two measurements. So, it can not be cannot immediately determined which of the two measurements caused the abnormal transition. that is why preserving both are necessary.
@dataclass
class RateOfChangeViolation:
    start_index: int
    end_index: int

    start_timestamp: float
    end_timestamp: float

    previous_value: float
    current_value: float

    interval: float
    rate: float

    violated_threshold: float
    direction: str
    deviation: float


@dataclass
class SkippedRateInterval:
    start_index: int
    end_index: int

    start_timestamp: float
    end_timestamp: float

    reason: str


@dataclass
class RateOfChangeQuality:
    signal_name: str
    threshold: RateOfChangeThreshold

    sample_count: int
    evaluated_count: int
    within_limit_count: int

    # For N measurements, can calculate at most N-1 rates.
    rates: List[float | None] # stores one entry per consecutive interval rather than one entry per sample.

    violations: List[RateOfChangeViolation]
    skipped_intervals: List[SkippedRateInterval]

    @property
    def interval_count(self) -> int:

        return max(0, self.sample_count - 1)

    @property
    def violation_count(self) -> int:

        return len(self.violations)

    @property
    def skipped_count(self) -> int:

        return len(self.skipped_intervals)

    @property
    def compliance_percent(self) -> float | None:

        if self.evaluated_count == 0:
            return None

        return (self.within_limit_count / self.evaluated_count) * 100

    @property
    def evaluation_coverage_percent(self) -> float | None:

        if self.interval_count == 0:
            return None

        return (self.evaluated_count / self.interval_count) * 100

# Note: It does not automatically interpolate missing values, and also does not silently connect the measurements on either side of a missing value.
# e.g. if value is invalid or missing then rate of change would be skipped
def validate_rate_of_change(
    signal: Signal,
    threshold: RateOfChangeThreshold,
    value_threshold: SignalThreshold | None = None,
) -> RateOfChangeQuality:

    validate_timestamps(signal.timestamps)

    if len(signal.timestamps) != len(signal.values):
        raise ValueError("Signal timestamps and values must have equal length.")

    # Step 1: Evaluate basic value quality
    quality_flags = [
        classify_signal_value(value)[0]
        for value in signal.values
    ]

    # Reject valid but non-numeric measurements
    for value, classification in zip(signal.values, quality_flags):

        if classification == "valid" and (
            not isinstance(value, Real)
            or isinstance(value, bool)
        ):
            raise ValueError(f"Signal '{signal.name}' must contain " "numeric values for rate validation.")

    # Step 2: Identify existing range violations
    out_of_range_indices = set()

    if value_threshold is not None:

        range_result = validate_signal_range(signal, value_threshold)

        out_of_range_indices = {violation.index for violation in range_result.violations}

    evaluated_count = 0
    within_limit_count = 0

    rates: List[float | None] = []

    violations: List[RateOfChangeViolation] = []

    skipped_intervals: List[SkippedRateInterval] = []

    # Step 3: Process consecutive measurements
    for index in range(1, len(signal.values)):

        previous_index = index - 1

        t0 = signal.timestamps[previous_index]
        t1 = signal.timestamps[index]

        x0 = signal.values[previous_index]
        x1 = signal.values[index]

        # by using the actual timestamps ensure that the derivative calculation respects non-uniform sampling and sampling jitter because do not assume that every measurement was recorded at exactly 100 Hz or predefined rates in rate of change validation.
        interval = t1 - t0

        skip_reason = None

        # Check missing or invalid values
        if (
            quality_flags[previous_index] != "valid"
            or quality_flags[index] != "valid"
        ):
            skip_reason = "missing_or_invalid_value"

        # Check original measurement range
        elif (
            previous_index in out_of_range_indices
            or index in out_of_range_indices
        ):
            skip_reason = "out_of_range_value"

        # Check excessive time interval
        elif (
            threshold.max_interval is not None
            and interval > threshold.max_interval
            and not math.isclose(
                interval,
                threshold.max_interval,
                rel_tol=1e-9,
                abs_tol=0.0,
            )
        ):
            skip_reason = "excessive_interval"

        if skip_reason is not None:

            rates.append(None)

            skipped_intervals.append(
                SkippedRateInterval(
                    start_index=previous_index,
                    end_index=index,
                    start_timestamp=t0,
                    end_timestamp=t1,
                    reason=skip_reason,
                )
            )

            continue

        # Step 4: Calculate rate of change
        rate = ((x1 - x0) * threshold.value_scale) / interval

        if not math.isfinite(rate):
            rates.append(None)

            skipped_intervals.append(
                SkippedRateInterval(
                    start_index=previous_index,
                    end_index=index,
                    start_timestamp=t0,
                    end_timestamp=t1,
                    reason="non_finite_rate",
                )
            )

            continue

        rates.append(rate)

        evaluated_count += 1

        violated_threshold = None
        direction = None

        # Step 5: Check minimum rate
        if (
            threshold.min_rate is not None
            and rate < threshold.min_rate
            and not math.isclose(
                rate,
                threshold.min_rate,
                rel_tol=1e-9,
                abs_tol=1e-9,
            )
        ):
            violated_threshold = threshold.min_rate
            direction = "below_minimum"

        # Step 6: Check maximum rate
        elif (
            threshold.max_rate is not None
            and rate > threshold.max_rate
            and not math.isclose(
                rate,
                threshold.max_rate,
                rel_tol=1e-9,
                abs_tol=1e-9,
            )
        ):
            violated_threshold = threshold.max_rate
            direction = "above_maximum"

        # Step 7: Store validation result
        if violated_threshold is None:

            within_limit_count += 1

        else:

            violations.append(
                RateOfChangeViolation(
                    start_index=previous_index,
                    end_index=index,
                    start_timestamp=t0,
                    end_timestamp=t1,
                    previous_value=x0,
                    current_value=x1,
                    interval=interval,
                    rate=rate,
                    violated_threshold=violated_threshold,
                    direction=direction,
                    deviation=abs(
                        rate - violated_threshold
                    ),
                )
            )

    return RateOfChangeQuality(
        signal_name=signal.name,
        threshold=threshold,
        sample_count=len(signal.values),
        evaluated_count=evaluated_count,
        within_limit_count=within_limit_count,
        rates=rates,
        violations=violations,
        skipped_intervals=skipped_intervals,
    )


def validate_signal_rates(
    signals: Sequence[Signal],
    thresholds: Mapping[str, RateOfChangeThreshold],
    value_thresholds: Mapping[str, SignalThreshold] | None = None,
) -> dict[str, RateOfChangeQuality]:

    names = [signal.name for signal in signals]

    if len(names) != len(set(names)):
        raise ValueError("Duplicate signal names are not allowed.")
    unknown_signals = set(thresholds) - set(names)

    if unknown_signals:
        raise KeyError(
            f"Thresholds configured for unknown signals: "
            f"{sorted(unknown_signals)}"
        )

    results: dict[str, RateOfChangeQuality] = {}

    for signal in signals:

        if signal.name not in thresholds:
            continue

        value_threshold = (
            value_thresholds.get(signal.name)
            if value_thresholds is not None
            else None
        )

        results[signal.name] = validate_rate_of_change(
            signal=signal,
            threshold=thresholds[signal.name],
            value_threshold=value_threshold,
        )

    return results

# Noise threshold

# result will contain the location, measured value, expected value and deviation of every suspicious measurement
@dataclass
class NoiseIssue:
    index: int
    timestamp: float
    measured_value: float
    expected_value: float
    deviation: float
    classification: str


@dataclass
class SignalNoiseQuality:
    signal_name: str
    threshold: NoiseThreshold
    sample_count: int
    evaluated_count: int
    skipped_count: int
    issues: List[NoiseIssue]

    @property
    def noise_count(self) -> int:

        return sum(issue.classification == "noise_candidate" for issue in self.issues)

    @property
    def spike_count(self) -> int:

        return sum(issue.classification == "spike_candidate" for issue in self.issues)

    @property
    def abnormal_percent(self) -> float | None:

        if self.evaluated_count == 0:
            return None

        return (len(self.issues) / self.evaluated_count) * 100
    

def detect_noise_and_spikes(
    signal: Signal,
    threshold: NoiseThreshold,
    value_threshold: SignalThreshold | None = None,
) -> SignalNoiseQuality:

    validate_timestamps(signal.timestamps)

    if len(signal.timestamps) != len(signal.values):
        raise ValueError("Signal timestamps and values must have equal length.")

    # Step 1: Evaluate basic measurement quality
    quality_flags = [
        classify_signal_value(value)[0]
        for value in signal.values
    ]

    for value, classification in zip(signal.values, quality_flags):

        if classification == "valid" and (
            not isinstance(value, Real)
            or isinstance(value, bool)
        ):
            raise ValueError("Noise detection requires numeric values.")

    # Step 2: Identify existing range violations
    out_of_range_indices = set()

    if value_threshold is not None:

        range_result = validate_signal_range(signal, value_threshold)

        out_of_range_indices = {violation.index for violation in range_result.violations}

    issues: List[NoiseIssue] = []

    evaluated_count = 0
    skipped_count = 0

    # Step 3: Examine three consecutive measurements
    for index in range(1, len(signal.values) - 1):
        # Unlike rate of change validation, which requires two measurements, our noise detection algorithm requires three
        indices = [index - 1, index, index + 1]

        if any(
            quality_flags[i] != "valid"
            or i in out_of_range_indices
            for i in indices
        ):
            skipped_count += 1
            continue

        t0 = signal.timestamps[index - 1]
        t1 = signal.timestamps[index]
        t2 = signal.timestamps[index + 1]

        x0 = signal.values[index - 1]
        x1 = signal.values[index]
        x2 = signal.values[index + 1]

        # Step 4: Protect against excessive sampling gaps
        intervals = [t1 - t0, t2 - t1]

        if any(
            interval > threshold.max_interval
            and not math.isclose(
                interval,
                threshold.max_interval,
                rel_tol=1e-9,
                abs_tol=0.0,
            )
            for interval in intervals
        ):
            skipped_count += 1
            continue

        # Step 5: time-weighted interpolation to estimate expected local value
        weight = (t1 - t0) / (t2 - t0)

        expected_value = x0 + weight * (x2 - x0)

        deviation = abs(x1 - expected_value)

        if (
            not math.isfinite(expected_value)
            or not math.isfinite(deviation)
        ):
            skipped_count += 1
            continue

        evaluated_count += 1

        # Step 6: Detect a local direction reversal
        direction_reversal = ((x1 > x0 and x1 > x2) or (x1 < x0 and x1 < x2))

        classification = None

        # Step 7: Classify suspicious measurements
        if (
            deviation >= threshold.spike_threshold
            and direction_reversal
        ):
            classification = "spike_candidate"

        elif deviation >= threshold.noise_threshold:
            classification = "noise_candidate"

        # Step 8: Preserve detected evidence
        if classification is not None:

            issues.append(
                NoiseIssue(
                    index=index,
                    timestamp=t1,
                    measured_value=x1,
                    expected_value=expected_value,
                    deviation=deviation,
                    classification=classification,
                )
            )

    return SignalNoiseQuality(
        signal_name=signal.name,
        threshold=threshold,
        sample_count=len(signal.values),
        evaluated_count=evaluated_count,
        skipped_count=skipped_count,
        issues=issues,
    )
