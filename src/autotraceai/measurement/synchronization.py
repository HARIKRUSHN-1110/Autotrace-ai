# this file contains synchronization functions like timeline generation, interpolation, resampling and multi-signal alignment functions.

import math
from numbers import Real
from typing import List, Sequence
from .signal import Signal
from .validation import validate_timestamps
from bisect import bisect_left, bisect_right
from dataclasses import dataclass

# signals: Sequence[Signal] works with multiple Signal objects because synchronization depends on their collective recording ranges.
def create_common_timeline(
    signals: Sequence[Signal],
    target_frequency: float,
) -> List[float]:

    if not signals:
        raise ValueError("At least one signal is required.")

    if (
        not isinstance(target_frequency, Real)
        or isinstance(target_frequency, bool)
        or not math.isfinite(target_frequency)
        or target_frequency <= 0
    ):
        raise ValueError("Target frequency must be finite and positive.")

    for signal in signals:

        if not signal.timestamps:
            raise ValueError(f"Signal '{signal.name}' has no timestamps.")

        validate_timestamps(signal.timestamps)

    start_time = max(signal.timestamps[0] for signal in signals)

    end_time = min(signal.timestamps[-1] for signal in signals)

    if start_time > end_time:
        raise ValueError("Signals have no overlapping time range.")

    interval = 1.0 / target_frequency

    duration = end_time - start_time

    raw_steps = duration / interval

    if not math.isfinite(raw_steps) or raw_steps >= 1_000_000:
        raise ValueError("Requested timeline is too large.")

    nearest_integer = round(raw_steps)

    if math.isclose(
        raw_steps,
        nearest_integer,
        rel_tol=0.0,
        abs_tol=1e-9,
    ):
        number_of_steps = nearest_integer
    else:
        number_of_steps = math.floor(raw_steps)

    # calculate each timestamp relative to the starting time instead of repeatedly adding the interval. This helps reduce accumulated floating-point errors. The min() prevents a tiny numerical overshoot beyond the ending timestamp.

    timeline = [
        min(start_time + i * interval, end_time)
        for i in range(number_of_steps + 1)
        ]

    validate_timestamps(timeline)

    return timeline


# Interpolation estimation


# why? : the missing intermediate values, allowing analysis engine to compare signals at common timestamps.
# For AEB investigation agent, this will help determine the vehicle speed, relative distance and TTC at the recorded time of an AEB activation event.
# interpolated values are estimates, not actual sensor measurements.
@dataclass
class ResamplingResult:
    signal: Signal
    interpolated_mask: List[bool]

    # interpolated_mask : need to distinguish original measurements from estimated measurements and unavailable measurements.
    # Unavailable measurement(None) means insufficient acceptable evidence to estimate a value.
    # E.g. timestamps = [0.00, 0.01, 0.02, None, 0.04]
    #      values = [40.0, 39.0, 38.0, 37.0, 36.0]
    #      interpolated_mask = [False, True, False, False, False]

    # Note: AI agent should be able to identify whether its values are based on recorded evidence or interpolated estimates.

    # now new properties will produce:
    #           unavailable_mask = [False, False, True, True, False]
    #           provenance = [ "measured", "estimated", "unavailable", "unavailable", "measured" ]
    # and now analysis will use provenance when distinguishing measured, estimated and unavailable values.

    @property
    def unavailable_mask(self) -> List[bool]:
        return [
            value is None
            for value in self.signal.values
        ]

    @property
    def provenance(self) -> List[str]:
        return [
            "unavailable" if value is None
            else "estimated"
            if interpolated
            else "measured"
            for value, interpolated in zip(
                self.signal.values,
                self.interpolated_mask,
            )
        ]

def resample_numeric_signal(
    signal: Signal,
    target_timestamps: Sequence[float],
    max_interpolation_gap: float | None = None,
) -> ResamplingResult:

    validate_timestamps(signal.timestamps)
    validate_timestamps(target_timestamps)

    if not signal.timestamps: 
        raise ValueError( "Source signal must not be empty.") 
    
    if len(signal.timestamps) != len(signal.values): 
        raise ValueError( "Source timestamps and values must have equal length.") 
    
    if not signal.is_numeric: 
        raise ValueError( f"Signal '{signal.name}' must be numeric.")
    
    if not all(math.isfinite(value) for value in signal.values):
        raise ValueError( "Source values must be finite.")
    
    if max_interpolation_gap is not None:

        if (
            not isinstance(max_interpolation_gap, Real)
            or isinstance(max_interpolation_gap, bool)
            or not math.isfinite(max_interpolation_gap)
            or max_interpolation_gap <= 0
        ):
            raise ValueError("Maximum interpolation gap must be " "finite and positive.")


    source_times = signal.timestamps
    source_values = signal.values

    resampled_values: List[float] = []
    interpolated_mask: List[bool] = []

    for target_time in target_timestamps:

        if (target_time < source_times[0] or target_time > source_times[-1]):
            raise ValueError(f"Target timestamp {target_time} is " "outside the source time range.")
        
        # bisect_left(): uses binary search to find the position where a target value belongs inside an already sorted collection.
        # E.g. timestamps = [0.00, 0.02, 0.04, 0.06]
        #      index = bisect_left(timestamps, 0.03)
        #      print(index) -> 2

        index = bisect_left(source_times, target_time)

        # Case 1: Original measurement exists at the target timestamp, so don't need interpolation.
        if (
            index < len(source_times)
            and source_times[index] == target_time
        ):
            resampled_values.append(source_values[index])
            interpolated_mask.append(False)

            continue

        left_index = index - 1
        right_index = index

        t0 = source_times[left_index]
        t1 = source_times[right_index]

        y0 = source_values[left_index]
        y1 = source_values[right_index]

        weight = (target_time - t0) / (t1 - t0)

        interpolated_value = (y0 + weight * (y1 - y0))

        # Calculate the source measurement gap
        source_gap = t1 - t0

        # Case 2: Interpolation is not permitted
        if (
            max_interpolation_gap is not None
            and source_gap > max_interpolation_gap
            and not math.isclose(
                source_gap,
                max_interpolation_gap,
                rel_tol=1e-9,
                abs_tol=0.0,
            )
        ):
            # store None instead of calculating an unreliable estimate.
            resampled_values.append(None)
            interpolated_mask.append(False)

            continue

        # Case 3: Interpolation is permitted

        weight = (target_time - t0) / source_gap

        interpolated_value = (y0 + weight * (y1 - y0))

        resampled_values.append(interpolated_value)
        interpolated_mask.append(True)

    resampled_signal = Signal(
        name=signal.name,
        timestamps=list(target_timestamps),
        values=resampled_values
    )

    return ResamplingResult(
        signal=resampled_signal,
        interpolated_mask=interpolated_mask
    )


# interpolation of categorical resampling signals
def resample_categorical_signal(
    signal: Signal,
    target_timestamps: Sequence[float],
    max_hold_duration: float | None=None,
) -> ResamplingResult:

    validate_timestamps(signal.timestamps)
    validate_timestamps(target_timestamps)

    if not signal.timestamps:
        raise ValueError("Source signal must not be empty.")

    if len(signal.timestamps) != len(signal.values):
        raise ValueError("Source timestamps and values must have equal length.")

    is_string_signal = all(isinstance(value, str) for value in signal.values ) 
    is_boolean_signal = all(isinstance(value, bool) for value in signal.values )

    if not (is_string_signal or is_boolean_signal):
        raise ValueError(f"Signal '{signal.name}' must contain " "only string or only boolean values.")
    
    if max_hold_duration is not None:

        if (
            not isinstance(max_hold_duration, Real)
            or isinstance(max_hold_duration, bool)
            or not math.isfinite(max_hold_duration)
            or max_hold_duration <= 0
        ):
            raise ValueError("Maximum holding duration must be " "finite and positive.")

    source_times = signal.timestamps
    source_values = signal.values

    resampled_values: List[str | bool] = []
    interpolated_mask: List[bool] = []

    for target_time in target_timestamps:

        if (
            target_time < source_times[0]
            or target_time > source_times[-1]
        ):
            raise ValueError(f"Target timestamp {target_time} is " "outside the source time range.")
        
        # bisect_right: In forward filling, only need the latest available measurement at or before our target timestamp.
        
        index = bisect_right(source_times, target_time) - 1
    
        # Calculate age of previous measurement
        measurement_age = (target_time - source_times[index])

        # Prevent stale measurements
        if (
            max_hold_duration is not None
            and measurement_age > max_hold_duration
            and not math.isclose(
                measurement_age,
                max_hold_duration,
                rel_tol=1e-9,
                abs_tol=0.0,
            )
        ):
            resampled_values.append(None)
            interpolated_mask.append(False)

            continue    

        selected_value = source_values[index]

        resampled_values.append(selected_value)

        is_forward_filled = (source_times[index] != target_time)

        interpolated_mask.append(is_forward_filled)

    resampled_signal = Signal(
        name=signal.name,
        timestamps=list(target_timestamps),
        values=resampled_values,
    )

    return ResamplingResult(
        signal=resampled_signal,
        interpolated_mask=interpolated_mask,
    )

# Multisignal Synchronization Dataclass : because existing ResamplingResult contains the result of resampling one individual signal. But synchronizing multiple signals simultaneously. therefore, need a higher-level container.


@dataclass
class SynchronizationResult:
    timestamps: List[float]
    target_frequency: float
    results: dict[str, ResamplingResult]

    @property
    def signal_names(self) -> List[str]:
        return list(self.results.keys())

    @property
    def sample_count(self) -> int:
        return len(self.timestamps)

    # below dictionary allows to access individual signals directly by their names.
    def get_result(self, name: str) -> ResamplingResult:

        if name not in self.results:
            raise KeyError(f"Signal '{name}' not found.")

        return self.results[name]


def synchronize_signals(
    signals: Sequence[Signal],
    target_frequency: float,
    max_interpolation_gap: float | None = None,
    max_hold_duration: float | None = None,
) -> SynchronizationResult:

    # 1: Validating signal names because storing synchronization results in a dictionary, otherwise second result would overwrite the first one. and silently overwriting a measurement could destroy important evidence.
    names = [signal.name for signal in signals]

    if len(names) != len(set(names)):
        raise ValueError("Duplicate signal names are not allowed.")

    # 2: Validating gap protection setting
    for limit, name in [
        (max_interpolation_gap, "Maximum interpolation gap"),
        (max_hold_duration, "Maximum holding duration"),
    ]:
        if limit is not None and (
            not isinstance(limit, Real)
            or isinstance(limit, bool)
            or not math.isfinite(limit)
            or limit <= 0
        ):
            raise ValueError(f"{name} must be finite and positive.")

    # 3: Generating common timeline
    timeline = create_common_timeline(
        signals,
        target_frequency,
    )

    results: dict[str, ResamplingResult] = {}

    # 4: Resampling each signal
    # Remember the is_numeric property implemented at the beginning of a project e.g. Signal-> vehicle_speed,	is_numeric-> True,	Selected method -> Linear interpolation, and same for all the signals
    for signal in signals:

        if signal.is_numeric:

            resampling_result = resample_numeric_signal(
                signal,
                timeline,
                max_interpolation_gap=max_interpolation_gap,
            )

        else:

            resampling_result = resample_categorical_signal(
                signal,
                timeline,
                max_hold_duration=max_hold_duration,
            )

        # 5: Store individual result
        results[signal.name] = resampling_result

    # Step 6: Return combined result
    return SynchronizationResult(
        timestamps=timeline,
        target_frequency=target_frequency,
        results=results,
    )
