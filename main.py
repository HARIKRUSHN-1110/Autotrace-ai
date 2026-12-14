# Practical demonstration of all validations, RAG components

from autotraceai.measurement.dataset import MeasurementDataset
from autotraceai.measurement.sampling import analyze_sampling
from autotraceai.measurement.quality import analyze_jitter, detect_missing_samples, analyze_signal_values
from autotraceai.measurement.signal import Signal
from autotraceai.measurement.synchronization import create_common_timeline, resample_numeric_signal, resample_categorical_signal, synchronize_signals
from autotraceai.measurement.quality import analyze_signal_values,validate_signal_ranges, validate_rate_of_change, detect_noise_and_spikes
from autotraceai.measurement.thresholds import AEB_SIGNAL_THRESHOLDS, AEB_RATE_THRESHOLDS, AEB_NOISE_THRESHOLDS
from autotraceai.analysis.metrics import extract_aeb_metrics
from autotraceai.analysis.test_result import TestResult, TestVerdict
from autotraceai.analysis.regression import compare_releases
from autotraceai.analysis.metrics import extract_aeb_metrics
from autotraceai.analysis.diagnostics import load_diagnostic_events, correlate_aeb_diagnostics
from autotraceai.rag.vector_store import EngineeringVectorStore
from autotraceai.rag.retriever import EngineeringRetriever

dataset = MeasurementDataset.from_csv("data/sample/aeb_measurement.csv")

signal = dataset.get_signal("vehicle_speed")

statistics = analyze_sampling(signal.timestamps)

print(f"Signal: {signal.name}")
print(f"Sample count: {statistics.sample_count}")

print("Mean interval: " f"{statistics.mean_interval:.4f} s")

print("Median interval: " f"{statistics.median_interval:.4f} s")

print("Sampling frequency: " f"{statistics.sampling_frequency:.2f} Hz")

print(f"Uniform sampling: {statistics.is_uniform}")

# jitter analysis part comes
jitter = analyze_jitter(signal.timestamps, expected_interval=0.01)

print("\n--- Sampling Jitter Analysis ---")

print("Reference interval: " f"{jitter.reference_interval * 1000:.4f} ms")

print("Mean absolute jitter: " f"{jitter.mean_absolute_jitter * 1000:.4f} ms")

print("Maximum absolute jitter: " f"{jitter.max_absolute_jitter * 1000:.4f} ms")

print("RMS jitter: " f"{jitter.rms_jitter * 1000:.4f} ms")

print("Maximum relative jitter: " f"{jitter.max_relative_jitter_percent:.2f}%")

# temporary demonstration for irregular timestamps

irregular_timestamps = [0.000, 0.011, 0.019, 0.032, 0.041, 0.050]

result = analyze_jitter(irregular_timestamps, expected_interval=0.01)

print("\n--- Irregular Sampling Analysis ---")

print("Mean absolute jitter: " f"{result.mean_absolute_jitter * 1000:.2f} ms")

print("Maximum absolute jitter: " f"{result.max_absolute_jitter * 1000:.2f} ms")

print("RMS jitter: " f"{result.rms_jitter * 1000:.2f} ms")

print("Maximum relative jitter: " f"{result.max_relative_jitter_percent:.2f}%")


# Missing sample detection demonstration

missing_sample_timestamps = [0.00,0.01,0.02,0.05,0.06]

missing_result = detect_missing_samples(
    missing_sample_timestamps,
    expected_interval=0.01,
)

print("\n--- Missing Sample Detection ---")

print("Reference interval: " f"{missing_result.reference_interval * 1000:.2f} ms")

print("Recorded samples: " f"{missing_result.recorded_sample_count}")

print("Abnormal gaps: " f"{missing_result.gap_count}")

print("Estimated missing samples: " f"{missing_result.estimated_missing_samples}")

print("Unexplained gaps: " f"{missing_result.unexplained_gap_count}")

completeness = missing_result.estimated_completeness_percent

if completeness is None:
    print("Estimated completeness: Unknown")
else:
    print(f"Estimated completeness: {completeness:.2f}%")

for gap in missing_result.gaps:

    print("\n--- Gap Details ---")

    print("Start timestamp: " f"{gap.start_timestamp * 1000:.2f} ms")

    print("End timestamp: " f"{gap.end_timestamp * 1000:.2f} ms")

    print("Observed interval: " f"{gap.observed_interval * 1000:.2f} ms")
    print("Estimated missing samples: " f"{gap.estimated_missing_samples}")

    print("Classification: " f"{gap.classification}" )



# demonstartion of synchronization

speed_signal = Signal(
    name="vehicle_speed",
    timestamps=[0.00, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06],
    values=[50, 50, 49, 48, 47, 45, 43],
)

radar_signal = Signal(
    name="relative_distance",
    timestamps=[0.00, 0.02, 0.04, 0.06],
    values=[30, 29, 28, 27],
)

aeb_signal = Signal(
    name="aeb_state",
    timestamps=[0.005, 0.015, 0.025, 0.035,
                0.045, 0.055, 0.065],
    values=["OFF", "OFF", "OFF", "ON",
            "ON", "ON", "ON"],
)

signals = [speed_signal, radar_signal, aeb_signal]

timeline = create_common_timeline(signals, target_frequency=100)

print("\n--- Common Timeline Generation ---")

print(f"Target frequency: 100 Hz")
print(f"Target sample count: {len(timeline)}")

print( f"Start time: {timeline[0] * 1000:.2f} ms" )
print( f"End time: {timeline[-1] * 1000:.2f} ms" ) 
print( "Common timeline (ms):", [round(t * 1000, 2) for t in timeline])


# Interpolation of numeric resampling demonstration

speed = Signal(
    name="vehicle_speed",
    timestamps=[0.0, 0.01, 0.02, 0.03, 0.04],
    values=[50, 49, 48, 47, 46],
)

distance = Signal(
    name="relative_distance",
    timestamps=[0.0, 0.02, 0.04],
    values=[40, 38, 36],
)

common_timeline = create_common_timeline([speed, distance], target_frequency=100) 
speed_result = resample_numeric_signal(speed, common_timeline) 
distance_result = resample_numeric_signal( distance, common_timeline)

print("\n--- Numeric Signal Synchronization ---")

print(
    f"{'Time(ms)':<12}"
    f"{'Speed':<12}"
    f"{'Distance':<12}"
    f"{'Distance source'}"
)

for index, timestamp in enumerate(common_timeline):

    source = (
        "Interpolated"
        if distance_result.interpolated_mask[index]
        else "Measured"
    )

    print(
        f"{timestamp * 1000:<12.1f}"
        f"{speed_result.signal.values[index]:<12.2f}"
        f"{distance_result.signal.values[index]:<12.2f}"
        f"{source}"
    )


# Combining numeric resampling with categorical resampling

vehicle_speed = Signal(
    name="vehicle_speed",
    timestamps=[0.0, 0.01, 0.02, 0.03, 0.04],
    values=[50, 49, 48, 47, 46],
)

ttc_signal = Signal(
    name="ttc",
    timestamps=[0.0, 0.02, 0.04],
    values=[2.5, 1.5, 0.5],
)

aeb_state = Signal(
    name="aeb_state",
    timestamps=[0.0, 0.02, 0.04],
    values=["OFF", "ON", "ON"],
)

common_timeline = create_common_timeline([vehicle_speed, ttc_signal, aeb_state], target_frequency=100) 
speed_result = resample_numeric_signal(vehicle_speed, common_timeline) 
ttc_result = resample_numeric_signal(ttc_signal, common_timeline) 
aeb_result = resample_categorical_signal(aeb_state, common_timeline)

print("\n--- Mixed Signal Synchronization ---")

print(
    f"{'Time(ms)':<12}"
    f"{'Speed':<12}"
    f"{'TTC':<12}"
    f"{'AEB State':<12}"
    f"{'State source'}"
)

for index, timestamp in enumerate(common_timeline):

    state_source = (
        "Forward-filled"
        if aeb_result.interpolated_mask[index]
        else "Measured"
    )

    print(
        f"{timestamp * 1000:<12.1f}"
        f"{speed_result.signal.values[index]:<12.2f}"
        f"{ttc_result.signal.values[index]:<12.2f}"
        f"{aeb_result.signal.values[index]:<12}"
        f"{state_source}"
    )

# Gap-aware numeric interpolation resampling demonstartion

ttc_with_gaps = Signal(
    name="ttc",
    timestamps=[0.0, 0.02, 0.10],
    values=[3.0, 2.0, 1.0],
)

target_timestamps = [
    0.0, 0.01, 0.02,
    0.03, 0.04, 0.05,
    0.06, 0.07, 0.08,
    0.09, 0.10,
]

gap_result = resample_numeric_signal(
    ttc_with_gaps,
    target_timestamps,
    max_interpolation_gap=0.03,
)

print("\n--- Gap-Aware Numeric Resampling ---")

print(
    f"{'Time(ms)':<12}"
    f"{'TTC(s)':<15}"
    f"{'Provenance'}"
)

for timestamp, value, source in zip(
    gap_result.signal.timestamps,
    gap_result.signal.values,
    gap_result.provenance,
):

    displayed_value = (
        "Unavailable"
        if value is None
        else f"{value:.2f}"
    )

    print(
        f"{timestamp * 1000:<12.1f}"
        f"{displayed_value:<15}"
        f"{source}"
    )


# Practical demonstration of maximum hold duration of categorical resamplings

aeb_with_gaps = Signal(
    name="aeb_state",
    timestamps=[0.0, 0.02, 0.10],
    values=["OFF", "OFF", "ON"],
)

target_timestamps = [
    0.0, 0.01, 0.02,
    0.03, 0.04, 0.05,
    0.06, 0.07, 0.08,
    0.09, 0.10,
]

hold_result = resample_categorical_signal(
    aeb_with_gaps,
    target_timestamps,
    max_hold_duration=0.02,
)

print("\n--- Gap-Aware Categorical Resampling ---")

print(
    f"{'Time(ms)':<12}"
    f"{'AEB State':<15}"
    f"{'Provenance'}"
)

for timestamp, value, source in zip(
    hold_result.signal.timestamps,
    hold_result.signal.values,
    hold_result.provenance,
):

    displayed_value = (
        "Unavailable"
        if value is None
        else str(value)
    )

    print(
        f"{timestamp * 1000:<12.1f}"
        f"{displayed_value:<15}"
        f"{source}"
    )

# complete synchronization pipeline using all signals in single function


speed_signal = Signal(
    name="vehicle_speed",
    timestamps=[0.0, 0.02, 0.04, 0.06, 0.08, 0.10],
    values=[50, 49, 48, 46, 44, 42],
)

ttc_signal = Signal(
    name="ttc",
    timestamps=[0.0, 0.02, 0.10],
    values=[3.0, 2.0, 1.0],
)

aeb_signal = Signal(
    name="aeb_state",
    timestamps=[0.0, 0.02, 0.06, 0.10],
    values=["OFF", "OFF", "ON", "ON"],
)

synchronized = synchronize_signals(
    signals=[
        speed_signal,
        ttc_signal,
        aeb_signal,
    ],
    target_frequency=100,
    max_interpolation_gap=0.03,
    max_hold_duration=0.02,
)

print("\n--- Multi-Signal Synchronization ---")

print(f"Target frequency: {synchronized.target_frequency} Hz")
print(f"Sample count: {synchronized.sample_count}")
print(f"Signals: {synchronized.signal_names}")

print(
    f"\n{'Time(ms)':<12}"
    f"{'Speed':<15}"
    f"{'TTC':<15}"
    f"{'AEB State':<15}"
)

for index, timestamp in enumerate(synchronized.timestamps):

    row = f"{timestamp * 1000:<12.1f}"

    for name in synchronized.signal_names:

        result = synchronized.get_result(name)

        value = result.signal.values[index]

        if value is None:
            displayed_value = "Unavailable"

        elif isinstance(value, (int, float)):
            displayed_value = f"{value:.2f}"

        else:
            displayed_value = str(value)

        row = row + f"{displayed_value:<15}"

    print(row)


# demonstartion of connecting measuement dataset integration

dataset = MeasurementDataset.from_csv("data/sample/aeb_measurement.csv")

synchronized_dataset = dataset.synchronize(target_frequency=200, max_interpolation_gap=0.03, max_hold_duration=0.02)

print("\n--- MeasurementDataset Synchronization ---")

print(f"Original sample count: " f"{len(dataset.timestamps)}")
print(f"Synchronized sample count: " f"{synchronized_dataset.sample_count}")
print(f"Target frequency: " f"{synchronized_dataset.target_frequency} Hz")
print(f"Signals: " f"{synchronized_dataset.signal_names}")

print(
    f"\n{'Time(ms)':<12}"
    f"{'Speed':<12}"
    f"{'Distance':<12}"
    f"{'TTC':<12}"
    f"{'AEB State':<12}"
)

for index, timestamp in enumerate(synchronized_dataset.timestamps):

    row = f"{timestamp * 1000:<12.1f}"

    for name in synchronized_dataset.signal_names:

        result = synchronized_dataset.get_result(name)

        value = result.signal.values[index]

        if value is None:
            displayed_value = "Unavailable"

        elif isinstance(value, bool):
            displayed_value = str(value)

        elif isinstance(value, (int, float)):
            displayed_value = f"{value:.2f}"

        else:
            displayed_value = str(value)

        row += f"{displayed_value:<12}"

    print(row)


# Signal Value Quality Analysis for invalid values
speed_with_invalid_values = Signal(
    name="vehicle_speed",
    timestamps=[ 0.00, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09],
    values=[ 50.2, 50.3, float("nan"), 50.5, 50.4, float("inf"), 50.2, None, 50.1, 50.0]
    )

quality = analyze_signal_values(speed_with_invalid_values)

print("\n--- Signal Value Quality Analysis ---")

print(f"Signal: {quality.signal_name}")
print(f"Total samples: {quality.sample_count}")
print(f"Valid values: {quality.valid_count}")
print(f"Missing values: {quality.missing_count}")
print(f"Invalid values: {quality.invalid_count}")

print( f"Value completeness: " f"{quality.completeness_percent:.2f}%")
print( f"Usable values: " f"{quality.usable_percent:.2f}%")

print("\n--- Detected Value Issues ---")

for issue in quality.issues:

    print(
        f"Index: {issue.index}, "
        f"Time: {issue.timestamp * 1000:.1f} ms, "
        f"Value: {issue.value}, "
        f"Classification: {issue.classification}, "
        f"Reason: {issue.reason}"
    )


# Now demonstrating complete engineering validation engine

speed_signal = Signal(
    name="vehicle_speed",
    timestamps=[0.00, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09],
    values=[50.2, 50.3, 350.0, 50.5, -15.0, None, 50.2, float("inf"), 50.1, 50.0],
)

ttc_signal = Signal(
    name="ttc",
    timestamps=[0.00, 0.01, 0.02, 0.03, 0.04],
    values=[3.0, 2.5, -1.0, 25.0, 1.0, ])

signals = [speed_signal, ttc_signal]

selected_thresholds = {
    signal.name: AEB_SIGNAL_THRESHOLDS[signal.name]
    for signal in signals
    if signal.name in AEB_SIGNAL_THRESHOLDS
}

range_results = validate_signal_ranges(signals, selected_thresholds)

print("\n--- Engineering Range Validation ---")

for signal in signals:

    basic_quality = analyze_signal_values(signal)

    range_quality = range_results[signal.name]

    threshold = range_quality.threshold

    print(f"\nSignal: {signal.name}")

    print(
        f"Allowed range: "
        f"{threshold.min_value} to "
        f"{threshold.max_value} "
        f"{threshold.unit}"
    )

    print(f"Total samples: {range_quality.sample_count}")

    print(f"Missing values: {basic_quality.missing_count}")
    print(f"Invalid values: {basic_quality.invalid_count}")

    print(f"Evaluated: {range_quality.evaluated_count}")
    print(f"Within range: {range_quality.within_range_count}")
    print(f"Below minimum: {range_quality.below_minimum_count}")
    print(f"Above maximum: {range_quality.above_maximum_count}")
    print(f"Skipped: {range_quality.skipped_count}")

    compliance = range_quality.compliance_percent
    coverage = range_quality.evaluation_coverage_percent

    print("Range compliance: " + (f"{compliance:.2f}%" if compliance is not None else "Unavailable" ) )
    print("Evaluation coverage: " + (f"{coverage:.2f}%" if coverage is not None else "Unavailable" ) )

    print("\nDetected range violations:")

    for violation in range_quality.violations:

        print(
            f"Time: {violation.timestamp * 1000:.1f} ms, "
            f"Value: {violation.value}, "
            f"Threshold: {violation.violated_threshold}, "
            f"Direction: {violation.direction}, "
            f"Deviation: {violation.deviation:.2f} "
            f"{threshold.unit}"
        )


# demonstration of rate of change validation

speed_with_spike = Signal(
    name="vehicle_speed",
    timestamps=[0.00, 0.01, 0.02, 0.03, 0.04, 0.05, 0.10, 0.11],
    values=[50.0, 50.2, 150.0, 50.4, 50.5, None, 50.6, 50.8],
)

rate_quality = validate_rate_of_change(
    signal=speed_with_spike,
    threshold=AEB_RATE_THRESHOLDS["vehicle_speed"],
    value_threshold=AEB_SIGNAL_THRESHOLDS["vehicle_speed"],
)

print("\n--- Rate-of-Change Validation ---")

print(f"Signal: {rate_quality.signal_name}")
print(f"Total samples: {rate_quality.sample_count}")
print(f"Total intervals: {rate_quality.interval_count}")
print(f"Evaluated intervals: {rate_quality.evaluated_count}")
print(f"Within limits: {rate_quality.within_limit_count}")
print(f"Violations: {rate_quality.violation_count}")
print(f"Skipped intervals: {rate_quality.skipped_count}")

compliance = rate_quality.compliance_percent
coverage = rate_quality.evaluation_coverage_percent

if compliance is not None:
    print(f"Rate compliance: {compliance:.2f}%")

if coverage is not None:
    print(f"Evaluation coverage: {coverage:.2f}%")

print("\n--- Detected Rate Violations ---")

for violation in rate_quality.violations:

    print(
        f"Interval: "
        f"{violation.start_timestamp * 1000:.1f} - "
        f"{violation.end_timestamp * 1000:.1f} ms, "
        f"Rate: {violation.rate:.2f} "
        f"{rate_quality.threshold.unit}, "
        f"Direction: {violation.direction}, "
        f"Deviation: {violation.deviation:.2f}"
    )

print("\n--- Skipped Intervals ---")

for skipped in rate_quality.skipped_intervals:

    print(
        f"Interval: "
        f"{skipped.start_timestamp * 1000:.1f} - "
        f"{skipped.end_timestamp * 1000:.1f} ms, "
        f"Reason: {skipped.reason}"
    )


# demonstration of noise spike

noisy_speed = Signal(
    name="vehicle_speed",
    timestamps=[0.00, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09],
    values=[50.0, 50.1, 50.2, 65.0, 50.4, 50.5, 52.0, 50.7, 50.8, 50.9])

noise_quality = detect_noise_and_spikes(
    signal=noisy_speed,
    threshold=AEB_NOISE_THRESHOLDS["vehicle_speed"],
    value_threshold=AEB_SIGNAL_THRESHOLDS["vehicle_speed"],
)

print("\n--- Noise and Spike Detection ---")

print(f"Signal: {noise_quality.signal_name}")
print(f"Total samples: {noise_quality.sample_count}")
print(f"Evaluated samples: {noise_quality.evaluated_count}")
print(f"Skipped samples: {noise_quality.skipped_count}")
print(f"Noise candidates: {noise_quality.noise_count}")
print(f"Spike candidates: {noise_quality.spike_count}")

print("\n--- Detected Issues ---")

for issue in noise_quality.issues:

    print(
        f"Time: {issue.timestamp * 1000:.1f} ms, "
        f"Measured: {issue.measured_value:.2f}, "
        f"Expected: {issue.expected_value:.2f}, "
        f"Deviation: {issue.deviation:.2f}, "
        f"Classification: {issue.classification}"
    )

# Integrating MF4 loading

mdf_dataset = MeasurementDataset.from_mdf(
    "data/sample/aeb_measurement.mf4",
    signal_names=[
        "vehicle_speed",
        "relative_distance",
        "ttc",
        "aeb_state",
    ],
)

print("\n--- MDF/MF4 Measurement Loading ---")

print(f"Signals: {mdf_dataset.signal_names}")
print(f"Duration: {mdf_dataset.duration:.3f} seconds")

for name in mdf_dataset.signal_names:

    signal = mdf_dataset.get_signal(name)

    print(f"\nSignal: {signal.name}")
    print(f"Unit: {signal.unit or 'N/A'}")
    print(f"Samples: {len(signal.values)}")
    print(f"Values: {signal.values}")


# synchronizing these mdf measurements

mdf_synchronized = mdf_dataset.synchronize(
    target_frequency=100,
    max_interpolation_gap=0.03,
    max_hold_duration=0.02,
)

print("\n--- MF4 Signal Synchronization ---")

print(
    f"Target frequency: "
    f"{mdf_synchronized.target_frequency} Hz"
)

print(
    f"Sample count: "
    f"{mdf_synchronized.sample_count}"
)

print(
    f"\n{'Time(ms)':<12}"
    f"{'Speed':<15}"
    f"{'Distance':<15}"
    f"{'TTC':<15}"
    f"{'AEB State':<15}"
)

for index, timestamp in enumerate(mdf_synchronized.timestamps):

    row = f"{timestamp * 1000:<12.1f}"

    for name in mdf_synchronized.signal_names:

        result = mdf_synchronized.get_result(name)
        value = result.signal.values[index]

        if value is None:
            displayed = "Unavailable"

        elif isinstance(value, bool):
            displayed = str(value)

        elif isinstance(value, (int, float)):
            displayed = f"{value:.2f}"

        else:
            displayed = str(value)

        row += f"{displayed:<15}"

    print(row)



# demonstration of AEB metrics analysis

engineering_dataset = MeasurementDataset.from_mdf(
    "data/sample/aeb_measurement.mf4",
    signal_names=["vehicle_speed", "ttc", "aeb_state"],
)

engineering_results = extract_aeb_metrics(
    dataset=engineering_dataset,
    max_state_gap=0.1,
    max_interpolation_gap=0.03,
)

print("\n--- AEB Engineering Metrics ---")

print(f"Detected AEB events: {len(engineering_results)}")

for index, result in enumerate(engineering_results, start=1):

    print(f"\nAEB Event {index}")

    print(f"Complete event: {result.event.is_complete}")

    print(f"Activation timestamp:" f"{result.event.activation_timestamp}")

    print(f"Deactivation timestamp:" f"{result.event.deactivation_timestamp}")

    metrics = {
        "Active duration": result.active_duration,
        "TTC at activation": result.ttc_at_activation,
        "Minimum observed TTC": result.minimum_ttc,
        "Speed at activation": result.speed_at_activation,
        "Speed at deactivation": result.speed_at_deactivation,
        "Speed reduction": result.speed_reduction,
        "Average acceleration": result.average_acceleration,
    }

    for name, metric in metrics.items():

        if metric.value is None:

            displayed_value = "Unavailable"

        else:

            displayed_value = (f"{metric.value:.3f} {metric.unit}")

        print(f"{name}: {displayed_value} " f"[{metric.provenance}]")

    print(f"Minimum TTC timestamp: " f"{result.minimum_ttc_timestamp}")

    print(f"Usable TTC samples: " f"{result.usable_ttc_sample_count}/" f"{result.ttc_sample_count}")


# complete AEB event only for testing of metrics analysis

timestamps = [ 0.0, 0.1, 0.2, 0.3, 0.4, 0.5 ]

complete_dataset = MeasurementDataset(
    timestamps=timestamps,
    signals={
        "vehicle_speed": Signal(
            name="vehicle_speed",
            timestamps=timestamps,
            values=[50, 50, 49, 48, 47, 46],
            unit="km/h",
        ),

        "ttc": Signal(
            name="ttc",
            timestamps=timestamps,
            values=[3.0, 2.0, 1.5, 0.8, 1.0, 1.2],
            unit="s",
        ),

        "aeb_state": Signal(
            name="aeb_state",
            timestamps=timestamps,
            values=[
                "OFF", "ON", "ON",
                "ON", "OFF", "OFF",
            ],
        ),
    },
)

complete_result = extract_aeb_metrics(complete_dataset )[0]

from dataclasses import asdict
from pprint import pprint

print("\n--- Complete AEB Engineering Evidence ---")

pprint(asdict(complete_result))


# practical demonstration of software regression testing

baseline_dataset = MeasurementDataset.from_csv("data/sample/aeb_baseline.csv")

candidate_dataset = MeasurementDataset.from_csv("data/sample/aeb_candidate.csv")

# Extract engineering metrics using existing algorithms
baseline_metrics = extract_aeb_metrics(baseline_dataset)

candidate_metrics = extract_aeb_metrics(candidate_dataset)

# Store externally supplied verdicts
baseline_test = TestResult(
    test_id="AEB_001",
    scenario_id="stationary_obstacle",
    software_version="v1.0",
    configuration_id="config_A",
    verdict=TestVerdict.PASS,
    metrics=baseline_metrics,
)

candidate_test = TestResult(
    test_id="AEB_001",
    scenario_id="stationary_obstacle",
    software_version="v2.0",
    configuration_id="config_A",
    verdict=TestVerdict.FAIL,
    metrics=candidate_metrics,
)

# Compare software releases
release_report = compare_releases(
    baseline_version="v1.0",
    candidate_version="v2.0",
    baseline_results=[baseline_test],
    candidate_results=[candidate_test],
)

print("\n--- Software Release Comparison ---")

print( f"Baseline: {release_report.baseline_version}" )

print( f"Candidate: {release_report.candidate_version}" )
print( f"Compared tests: {len(release_report.comparisons)}" )
print( f"Regressions: {release_report.regression_count}" )

print( f"Improvements: {release_report.improvement_count}" )

for comparison in release_report.comparisons:

    print(f"\nTest ID: {comparison.test_id}")

    print( f"Verdict: {comparison.baseline_verdict} " f"-> {comparison.candidate_verdict}" )

    print( f"Classification: {comparison.classification}" )

    print("\n--- Engineering Metric Differences ---")

    print(
        f"{'Metric':<28}"
        f"{'Baseline':>10}"
        f"{'Candidate':>12}"
        f"{'Difference':>12}"
        f"{'Classification':>24}"
    )

    for metric in comparison.metric_comparisons:

        def display(value):

            if value is None:
                return "N/A"

            return f"{value:.3f}"

        print(
            f"{metric.metric_name:<28}"
            f"{display(metric.baseline_value):>10}"
            f"{display(metric.candidate_value):>12}"
            f"{display(metric.absolute_difference):>12}"
            f"{metric.classification:>24}"
        )

    for note in comparison.notes:

        print(f"Note: {note}")

    print(f"\nSignificant metric changes: " f"{len(comparison.significant_changes)}")

# Converting regression findings into structured data because have to prepare the evidence for AI agent
# existing dataclasses can be converted into dictionaries using Python's asdict() function
from dataclasses import asdict
import json

structured_evidence = asdict(release_report)

structured_evidence["regression_count"] = (release_report.regression_count)

structured_evidence["improvement_count"] = (release_report.improvement_count)

print("\n--- Structured Regression Evidence ---")

print(json.dumps(structured_evidence, indent=4))


# demonstration of diagnistics analysis

diagnostic_events = load_diagnostic_events("data/sample/candidate_diagnostics.csv")
diagnostic_results = correlate_aeb_diagnostics(
    metrics=candidate_metrics,
    diagnostic_events=diagnostic_events,
    pre_window=0.1,
    post_window=0.1,
)

print("\n--- Diagnostic Event Correlation ---")

print("Total recorded diagnostic events: " f"{len(diagnostic_events)}")

for index, result in enumerate(diagnostic_results, start=1):

    print(f"\nAEB Event {index}")

    print(f"Status: {result.status}")

    print("Activation: " f"{result.event.activation_timestamp} s")

    print("Total correlated events: " f"{result.total_correlated}")

    print("Before activation: " f"{result.before_activation_count}")

    print("During activation: " f"{result.during_activation_count}")
    print("After deactivation: " f"{result.after_deactivation_count}")

    print("\n--- Correlated Diagnostics ---")

    for item in result.correlations:

        diagnostic = item.diagnostic

        print(
            f"{diagnostic.timestamp:.3f} s | "
            f"{diagnostic.ecu:<8} | "
            f"{diagnostic.event_code:<20} | "
            f"{diagnostic.severity:<8} | "
            f"{item.time_from_activation * 1000:+.1f} ms | "
            f"{item.temporal_relationship}"
        )

    for note in result.notes:
        print(f"Note: {note}")


# practical demonstration of RAG components

vector_store = EngineeringVectorStore(database_path="data/chroma_db")

retriever = EngineeringRetriever(vector_store=vector_store)

query = ("How could radar timeout and invalid object data contribute to delayed AEB activation?")

retrieved_knowledge = retriever.retrieve(query=query, top_k=3)

print("\n--- Engineering Knowledge Retrieval ---")

print(f"Query: {query}")

print("Available chunks: " f"{vector_store.document_count}" )

print("Retrieved chunks: " f"{len(retrieved_knowledge)}" )

for index, document in enumerate(retrieved_knowledge, start=1):

    print(f"\n--- Retrieved Document {index} ---")

    print(f"Source: {document.source}")

    print(f"Chunk ID: {document.chunk_id}")

    print("Cosine distance: " f"{document.distance:.4f}")

    print(f"Content: {document.content}")