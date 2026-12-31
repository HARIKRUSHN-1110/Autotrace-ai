import math

from bisect import bisect_left
from dataclasses import dataclass
from numbers import Real

from autotraceai.measurement.signal import Signal
from autotraceai.measurement.dataset import MeasurementDataset
from autotraceai.measurement.quality import classify_signal_value
from autotraceai.measurement.synchronization import resample_numeric_signal
from autotraceai.measurement.thresholds import SignalThreshold, AEB_SIGNAL_THRESHOLDS
from autotraceai.analysis.events import AEBEvent,detect_aeb_events


# could simply return numerical values but need MetricValue class because AI agent needs additional context like the numerical value, its unit and whether it was directly measured or estimated provenance
#       measured	- Retrieved directly from an acceptable original measurement
#       estimated	- Obtained through interpolation
#       derived	    - Calculated from other measurements or metrics
#       unavailable	- Insufficient usable proof
@dataclass
class MetricValue:
    value: float | None
    unit: str
    provenance: str


@dataclass
class AEBMetrics:
    event: AEBEvent

    active_duration: MetricValue

    ttc_at_activation: MetricValue
    minimum_ttc: MetricValue
    minimum_ttc_timestamp: float | None

    speed_at_activation: MetricValue
    speed_at_deactivation: MetricValue
    speed_reduction: MetricValue

    average_acceleration: MetricValue

    ttc_sample_count: int
    usable_ttc_sample_count: int

# still need interpolation because must preserve whether this metric was measured, estimated or unavailable and will use our existing gap-aware numeric interpolation function for this without synchronizing the entire dataset unnecessarily.

# Implementing a reusable point value extraction function
def is_usable_numeric_value(
    value,
    threshold: SignalThreshold,
) -> bool:

    classification, _ = classify_signal_value(value)

    if classification != "valid":
        return False

    if (not isinstance(value, Real) or isinstance(value, bool)):
        return False

    if (threshold.min_value is not None and value < threshold.min_value):
        return False

    if (threshold.max_value is not None and value > threshold.max_value):
        return False

    return True

# there is a slight difference between existing resample_numeric_signal() and in extract_value_at_timestamp() like existing resample_numeric_signal() rejects the entire source signal if it contains missing or invalid values. e.g. AEB activates at 15 ms. If we directly pass the entire signal to our existing resampling function, it raises an error if there is 'None' value at 0 ms.

# - existing synchronization resampling: Align multiple signals onto a common timeline for cross-signal analysis and performs full multi-signal synchronization using numeric interpolation and categorical forward filling.
# - metrics extraction: below Analyzes and detects events from original measurements and performs gap-aware local interpolation only at the required event timestamps.
#       Function	                    Responsibility
# -------------------------------------------------------------------------
#   bisect_left()	              -   Locate neighboring measurements
#   extract_value_at_timestamp()  -	  select and validate relevant measurements
#   resample_numeric_signal()	  -   perform actual interpolation
#   MetricValue	                  -   Store the result, unit and provenance

def extract_value_at_timestamp(
    signal: Signal | None,
    timestamp: float | None,
    threshold: SignalThreshold,
    max_interpolation_gap: float = 0.03,
) -> MetricValue:

    if (
        isinstance(max_interpolation_gap, bool)
        or not math.isfinite(max_interpolation_gap)
        or max_interpolation_gap <= 0
    ):
        raise ValueError("Maximum interpolation gap must be finite and positive.")
    
    unavailable = MetricValue(
        value=None,
        unit=threshold.unit,
        provenance="unavailable",
    )

    if (signal is None or timestamp is None or not signal.timestamps):
        return unavailable

    index = bisect_left(signal.timestamps, timestamp)

    # Case 1: Original measurement exists
    if (
        index < len(signal.timestamps)
        and signal.timestamps[index] == timestamp
    ):

        value = signal.values[index]

        if not is_usable_numeric_value(value, threshold):
            return unavailable

        return MetricValue(
            value=float(value),
            unit=threshold.unit,
            provenance="measured",
        )

    # Case 2: Target is outside recorded timeline
    if index == 0 or index == len(signal.timestamps):
        return unavailable

    # Case 3: Retrieve neighboring measurements

    # extracting only two neighboring measurements because remember that existing numeric resampling function rejects source signals containing missing or non-finite values. If a signal contains 1,000 measurements and one unrelated missing measurement, we should not necessarily lose the ability to calculate TTC at activation. Instead, retrieve only the two measurements surrounding the requested timestamp and check their validity before interpolating. do not skip over missing neighboring measurements to find more distant ones. We also do not perform extrapolation.

    left_index = index - 1
    right_index = index

    left_value = signal.values[left_index]
    right_value = signal.values[right_index]

    if not (
        is_usable_numeric_value(left_value, threshold)
        and is_usable_numeric_value(right_value, threshold)
    ):
        return unavailable

    # Case 4: Reuse existing interpolation algorithm
    local_signal = Signal(
        name=signal.name,
        timestamps=[signal.timestamps[left_index], signal.timestamps[right_index]],
        values=[left_value, right_value],
        unit=signal.unit,
    )

    result = resample_numeric_signal(
        signal=local_signal,
        target_timestamps=[timestamp],
        max_interpolation_gap=max_interpolation_gap,
    )

    value = result.signal.values[0]

    if not is_usable_numeric_value(value, threshold):
        return unavailable

    return MetricValue(
        value=float(value),
        unit=threshold.unit,
        provenance="estimated",
    )

# uses only original measurements for minimum TTC because want to report the lowest actually observed, usable TTC during the recorded event window.
# If some TTC measurements are missing, the actual minimum could have been lower than the minimum we observed. Therefore, also return the number of recorded and usable TTC samples. These counts do not measure temporal coverage or account for missing timestamps.
def extract_minimum_ttc(
    signal: Signal | None,
    start_timestamp: float,
    end_timestamp: float,
    threshold: SignalThreshold,
) -> tuple[MetricValue, float | None, int, int]:

    if signal is None:
        return (MetricValue(None, threshold.unit, "unavailable"), None, 0, 0)
    
    candidates = []
    sample_count = 0

    for timestamp, value in zip(signal.timestamps, signal.values):
        if not (start_timestamp <= timestamp <= end_timestamp):
            continue

        sample_count += 1

        if is_usable_numeric_value(value, threshold):

            candidates.append((timestamp, float(value)))

    if not candidates:

        return (
            MetricValue(None, threshold.unit, "unavailable"),
            None,
            sample_count,
            0,
        )

    timestamp, minimum_value = min(
        candidates,
        key=lambda item: item[1],
    )

    return (
        MetricValue(
            value=minimum_value,
            unit=threshold.unit,
            provenance="measured",
        ),
        timestamp,
        sample_count,
        len(candidates),
    )

# Implementing main engineering metrics engine because This is main engineering analysis function. From now on, we can analyze an entire measurement dataset using a single function call like -> results = extract_aeb_metrics(dataset)

def extract_aeb_metrics(
    dataset: MeasurementDataset,
    max_state_gap: float = 0.1,
    max_interpolation_gap: float = 0.03,
) -> list[AEBMetrics]:

    # Step 1: Retrieve relevant signals
    # Unlike get_signal(), the dictionary's .get() method returns None when a key does not exist instead of raising KeyError
    aeb = dataset.signals.get("aeb_state")
    speed = dataset.signals.get("vehicle_speed")
    ttc = dataset.signals.get("ttc")

    if aeb is None:
        return []

    speed_threshold = AEB_SIGNAL_THRESHOLDS["vehicle_speed"]
    ttc_threshold = AEB_SIGNAL_THRESHOLDS["ttc"]

    # Check available unit metadata
    for signal, expected_unit in [(speed, "km/h"), (ttc, "s")]:

        if (signal is not None and signal.unit and signal.unit != expected_unit):

            raise ValueError(f"Signal '{signal.name}' must use '{expected_unit}', got '{signal.unit}'.")

    # Step 2: Detect recorded AEB events
    events = detect_aeb_events(signal=aeb, max_state_gap=max_state_gap)
    results: list[AEBMetrics] = []

    for event in events:

        activation = event.activation_timestamp
        deactivation = event.deactivation_timestamp

        duration = event.active_duration

        # Step 3: Extract point-in-time metrics
        ttc_at_activation = extract_value_at_timestamp(ttc, activation, ttc_threshold, max_interpolation_gap)
        speed_at_activation = extract_value_at_timestamp(speed, activation, speed_threshold, max_interpolation_gap)
        speed_at_deactivation = extract_value_at_timestamp(speed, deactivation, speed_threshold, max_interpolation_gap)

        # Step 4: Determine observed event window
        start = event.first_on_timestamp

        end = (
            deactivation
            if deactivation is not None
            else event.last_on_timestamp
        )

        # Step 5: Extract minimum observed TTC
        minimum_ttc, minimum_ttc_timestamp, ttc_sample_count, usable_ttc_sample_count = extract_minimum_ttc( ttc, start, end, ttc_threshold)

        # Step 6: Calculate derived metrics
        speed_reduction = None
        average_acceleration = None

        initial_speed = speed_at_activation.value
        final_speed = speed_at_deactivation.value

        if (
            event.is_complete
            and initial_speed is not None
            and final_speed is not None
        ):

            speed_reduction = (initial_speed - final_speed)

            if duration is not None and duration > 0:

                average_acceleration = ((final_speed - initial_speed) / 3.6 / duration)

        # Step 7: Collect engineering evidence
        results.append(
            AEBMetrics(
                event=event,

                active_duration=MetricValue(
                    duration,
                    "s",
                    "derived" if duration is not None
                    else "unavailable",
                ),

                ttc_at_activation=ttc_at_activation,
                minimum_ttc=minimum_ttc,
                minimum_ttc_timestamp=minimum_ttc_timestamp,

                speed_at_activation=speed_at_activation,
                speed_at_deactivation=speed_at_deactivation,

                speed_reduction=MetricValue(
                    speed_reduction,
                    "km/h",
                    "derived" if speed_reduction is not None
                    else "unavailable",
                ),

                average_acceleration=MetricValue(
                    average_acceleration,
                    "m/s²",
                    "derived" if average_acceleration is not None
                    else "unavailable",
                ),

                ttc_sample_count=ttc_sample_count,
                usable_ttc_sample_count=usable_ttc_sample_count,
            )
        )

    return results
