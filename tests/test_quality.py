# unit test cases for jitter analysis, missing timestamps, validating signal values, range violations

import pytest
from autotraceai.measurement.quality import analyze_jitter, detect_missing_samples, analyze_signal_values, classify_signal_value, validate_signal_range, validate_signal_ranges
from autotraceai.measurement.signal import Signal
from autotraceai.measurement.thresholds import SignalThreshold

# unit test cases for tter analysis
def test_zero_jitter():
    result = analyze_jitter(
        [0.0, 0.01, 0.02, 0.03],
        expected_interval=0.01,
    )

    assert result.mean_absolute_jitter == pytest.approx(0.0)
    assert result.max_absolute_jitter == pytest.approx(0.0)
    assert result.rms_jitter == pytest.approx(0.0)


def test_jitter_deviations():
    result = analyze_jitter(
        [0.0, 0.011, 0.020],
        expected_interval=0.01,
    )
    assert result.deviations == pytest.approx([0.001, -0.001])

def test_mean_absolute_jitter():
    result = analyze_jitter(
        [0.0, 0.011, 0.019, 0.032, 0.041, 0.050],
        expected_interval=0.01,
    )
    assert result.mean_absolute_jitter == pytest.approx(0.0016)


def test_max_absolute_jitter():
    result = analyze_jitter(
        [0.0, 0.011, 0.019, 0.032, 0.041, 0.050],
        expected_interval=0.01,
    )
    assert result.max_absolute_jitter == pytest.approx(0.003)

def test_rms_jitter():
    result = analyze_jitter(
        [0.0, 0.012, 0.020],
        expected_interval=0.01,
    )
    assert result.rms_jitter == pytest.approx(0.002)

def test_relative_jitter():
    result = analyze_jitter(
        [0.0, 0.012, 0.020],
        expected_interval=0.01,
    )
    assert result.max_relative_jitter_percent == (pytest.approx(20.0))


def test_automatic_reference_interval():
    result = analyze_jitter(
        [0.0, 0.01, 0.02, 0.03, 0.045]
    )
    assert result.reference_interval == pytest.approx(0.01)
    assert result.reference_is_estimated is True

def test_explicit_reference_interval():
    result = analyze_jitter(
        [0.0, 0.02, 0.04],
        expected_interval=0.01,
    )
    assert result.reference_interval == pytest.approx(0.01)
    assert result.reference_is_estimated is False

def test_invalid_reference_interval():
    with pytest.raises(ValueError, match="Reference interval"):
        analyze_jitter(
            [0.0, 0.01, 0.02],
            expected_interval=0.0,
        )

def test_insufficient_timestamps():
    with pytest.raises(ValueError, match="At least two"):
        analyze_jitter([0.0])

def test_invalid_timestamps():
    with pytest.raises(ValueError, match="Duplicate"):
        analyze_jitter([0.0, 0.01, 0.01])


# Missing sample unit test cases
def test_no_missing_samples():
    result = detect_missing_samples(
        [0.0, 0.01, 0.02, 0.03],
        expected_interval=0.01,
    )
    assert result.gap_count == 0
    assert result.estimated_missing_samples == 0
    assert result.estimated_completeness_percent == (pytest.approx(100.0))

def test_single_missing_sample():
    result = detect_missing_samples(
        [0.0, 0.01, 0.03, 0.04],
        expected_interval=0.01,
    )

    assert result.estimated_missing_samples == 1
    assert result.gap_count == 1


def test_multiple_missing_samples():
    result = detect_missing_samples(
        [0.0, 0.01, 0.02, 0.05, 0.06],
        expected_interval=0.01,
    )
    assert result.estimated_missing_samples == 2
    assert result.gap_count == 1

def test_multiple_sampling_gaps():
    result = detect_missing_samples(
        [0.0, 0.01, 0.03, 0.04, 0.07],
        expected_interval=0.01,
    )
    assert result.gap_count == 2
    assert result.estimated_missing_samples == 3

def test_gap_location():
    result = detect_missing_samples(
        [0.0, 0.01, 0.02, 0.05, 0.06],
        expected_interval=0.01,
    )

    gap = result.gaps[0]

    assert gap.start_index == 2
    assert gap.end_index == 3

    assert gap.start_timestamp == pytest.approx(0.02)
    assert gap.end_timestamp == pytest.approx(0.05)

    assert gap.observed_interval == pytest.approx(0.03)
    assert gap.interval_ratio == pytest.approx(3.0)

    assert gap.estimated_missing_samples == 2
    assert gap.classification == "potential_missing_samples"

def test_measurement_completeness():
    result = detect_missing_samples([0.0, 0.01, 0.02, 0.05, 0.06], expected_interval=0.01)

    assert result.recorded_sample_count == 5
    assert result.estimated_completeness_percent == (pytest.approx(5 / 7 * 100))

def test_small_jitter_is_not_missing():
    result = detect_missing_samples([0.0, 0.0102, 0.0198, 0.0301], expected_interval=0.01)

    assert result.gap_count == 0
    assert result.estimated_missing_samples == 0

def test_missing_sample_with_jitter():
    result = detect_missing_samples([0.0, 0.01, 0.0303, 0.04], expected_interval=0.01)

    assert result.estimated_missing_samples == 1
    assert result.unexplained_gap_count == 0

def test_unexplained_gap():
    result = detect_missing_samples([0.0, 0.01, 0.035, 0.045], expected_interval=0.01)

    assert result.gap_count == 1
    assert result.unexplained_gap_count == 1
    assert result.gaps[0].classification == "unexplained_gap"
    assert result.gaps[0].estimated_missing_samples is None
    assert result.estimated_completeness_percent is None


def test_automatic_reference_for_missing_samples():
    result = detect_missing_samples([0.0, 0.01, 0.02, 0.04, 0.05, 0.06])

    assert result.reference_interval == pytest.approx(0.01)
    assert result.reference_is_estimated is True
    assert result.estimated_missing_samples == 1

def test_invalid_missing_sample_reference():

    with pytest.raises(ValueError, match="Reference interval"):
        detect_missing_samples([0.0, 0.01, 0.02], expected_interval=0.0)

def test_invalid_gap_threshold():

    with pytest.raises(ValueError, match="Gap threshold"):
        detect_missing_samples([0.0, 0.01, 0.02], gap_threshold=1.0)

def test_invalid_ratio_tolerance():

    with pytest.raises(ValueError, match="Ratio tolerance"):
        detect_missing_samples([0.0, 0.01, 0.02], ratio_tolerance=0.5)

def test_invalid_timestamps_for_missing_samples():

    with pytest.raises(ValueError, match="Duplicate"):
        detect_missing_samples([0.0, 0.01, 0.01])


# test cases for missing and invalid values

@pytest.mark.parametrize(
    "value",
    [50.2, 0.0, "OFF", False],
)
def test_valid_signal_value(value):

    classification, reason = classify_signal_value(value)

    assert classification == "valid"


@pytest.mark.parametrize(
    "value, expected_reason",
    [
        (None, "none_value"),
        (float("nan"), "nan_value"),
        ("", "empty_string"),
        ("   ", "empty_string"),
    ],
)
def test_missing_signal_value(value, expected_reason):

    classification, reason = classify_signal_value(value)

    assert classification == "missing"
    assert reason == expected_reason


@pytest.mark.parametrize( "value", [float("inf"), float("-inf")])
def test_invalid_signal_value(value):

    classification, reason = classify_signal_value(value)

    assert classification == "invalid"
    assert reason == "infinite_value"


def test_signal_value_quality_counts():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03, 0.04],
        values=[50.2, 50.3, None, float("inf"), 50.4],
    )

    result = analyze_signal_values(signal)

    assert result.sample_count == 5
    assert result.valid_count == 3
    assert result.missing_count == 1
    assert result.invalid_count == 1


def test_signal_value_issue_location():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.01, 0.02],
        values=[3.0, None, 2.0],
    )

    result = analyze_signal_values(signal)

    issue = result.issues[0]

    assert issue.index == 1
    assert issue.timestamp == pytest.approx(0.01)
    assert issue.value is None
    assert issue.classification == "missing"
    assert issue.reason == "none_value"


def test_signal_value_completeness():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[3.0, None, float("inf"), 2.0],
    )

    result = analyze_signal_values(signal)

    assert result.completeness_percent == (pytest.approx(75.0))
    assert result.usable_percent == (pytest.approx(50.0))


def test_empty_signal_quality():

    signal = Signal(
        name="empty_signal",
        timestamps=[],
        values=[],
    )

    result = analyze_signal_values(signal)

    assert result.sample_count == 0
    assert result.valid_count == 0
    assert result.issues == []
    assert result.completeness_percent is None
    assert result.usable_percent is None


def test_quality_analysis_preserves_original_signal():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.01, 0.02],
        values=[3.0, None, 2.0],
    )

    analyze_signal_values(signal)

    assert signal.timestamps == [0.0, 0.01, 0.02]
    assert signal.values == [3.0, None, 2.0]


def test_fully_valid_signal_quality():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50.0, 49.0, 48.0],
    )

    result = analyze_signal_values(signal)

    assert result.valid_count == 3
    assert result.missing_count == 0
    assert result.invalid_count == 0
    assert result.issues == []
    assert result.completeness_percent == 100.0
    assert result.usable_percent == 100.0


def test_unsupported_value_type():

    classification, reason = classify_signal_value([1, 2])
    assert classification == "invalid"
    assert reason == "unsupported_value_type"


# unit test cases for range violations using thresholds : these twelve test functions will produce 14 test cases
def test_signal_values_within_range():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, 60, 70],
    )

    result = validate_signal_range(signal, SignalThreshold(0, 250))

    assert result.within_range_count == 3
    assert result.violation_count == 0
    assert result.compliance_percent == 100.0


def test_below_minimum_threshold():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, -15],
    )

    result = validate_signal_range(signal, SignalThreshold(0, 250))

    assert result.below_minimum_count == 1

    violation = result.violations[0]

    assert violation.index == 1
    assert violation.value == -15
    assert violation.violated_threshold == 0
    assert violation.direction == "below_minimum"
    assert violation.deviation == 15


def test_above_maximum_threshold():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, 350],
    )

    result = validate_signal_range(signal, SignalThreshold(0, 250))

    assert result.above_maximum_count == 1

    violation = result.violations[0]

    assert violation.timestamp == pytest.approx(0.01)
    assert violation.value == 350
    assert violation.violated_threshold == 250
    assert violation.direction == "above_maximum"
    assert violation.deviation == 100


def test_exact_threshold_boundaries():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[0, 250],
    )

    result = validate_signal_range(signal, SignalThreshold(0, 250))

    assert result.within_range_count == 2
    assert result.violation_count == 0


def test_minimum_only_validation():

    signal = Signal(
        name="relative_distance",
        timestamps=[0.0, 0.01, 0.02],
        values=[-5, 20, 500],
    )

    result = validate_signal_range(signal, SignalThreshold(min_value=0))

    assert result.below_minimum_count == 1
    assert result.above_maximum_count == 0
    assert result.within_range_count == 2


def test_maximum_only_validation():

    signal = Signal(
        name="brake_pedal_position",
        timestamps=[0.0, 0.01, 0.02],
        values=[20, 100, 150],
    )

    result = validate_signal_range(signal, SignalThreshold(max_value=100))

    assert result.above_maximum_count == 1
    assert result.within_range_count == 2


def test_missing_and_invalid_values_skipped():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03, 0.04],
        values=[
            50, None, float("nan"),
            float("inf"), 350,
        ],
    )

    result = validate_signal_range(signal, SignalThreshold(0, 250))

    assert result.sample_count == 5
    assert result.skipped_count == 3
    assert result.evaluated_count == 2
    assert result.within_range_count == 1
    assert result.violation_count == 1

    assert result.compliance_percent == 50.0
    assert result.evaluation_coverage_percent == 40.0


@pytest.mark.parametrize(
    "values",
    [
        ["OFF", "ON"],
        [False, True],
        [50, "ERROR"],
    ],
)
def test_non_numeric_range_validation_rejected(values):

    signal = Signal(
        name="invalid_signal",
        timestamps=[0.0, 0.01],
        values=values,
    )

    with pytest.raises(ValueError, match="numeric values"):
        validate_signal_range(signal, SignalThreshold(0, 250))

def test_empty_signal_range_quality():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[],
        values=[],
    )

    result = validate_signal_range(signal, SignalThreshold(0, 250))

    assert result.sample_count == 0
    assert result.violations == []
    assert result.compliance_percent is None
    assert result.evaluation_coverage_percent is None


def test_all_values_missing():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.01],
        values=[None, None],
    )

    result = validate_signal_range(signal, SignalThreshold(0, 20))

    assert result.skipped_count == 2
    assert result.evaluated_count == 0
    assert result.compliance_percent is None
    assert result.evaluation_coverage_percent == 0.0


def test_range_validation_preserves_original():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, -15, 350],
    )

    validate_signal_range(signal, SignalThreshold(0, 250))

    assert signal.timestamps == [0.0, 0.01, 0.02]
    assert signal.values == [50, -15, 350]


def test_mixed_range_violations():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[-10, 50, 300, 100],
    )

    result = validate_signal_range(signal, SignalThreshold(0, 250))

    assert result.below_minimum_count == 1
    assert result.above_maximum_count == 1
    assert result.violation_count == 2
    assert result.within_range_count == 2
    assert result.compliance_percent == 50.0

    assert [issue.index for issue in result.violations] == [0, 2]



# Test cases for multi-signal range validation, which produces another 4 integration test cases

def test_validate_multiple_signal_ranges():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, 350],
    )

    ttc = Signal(
        name="ttc",
        timestamps=[0.0, 0.01],
        values=[3.0, -1.0],
    )

    results = validate_signal_ranges([speed, ttc], {"vehicle_speed": SignalThreshold(0, 250), "ttc": SignalThreshold(0, 20)})

    assert len(results) == 2
    assert (results["vehicle_speed"].above_maximum_count == 1)
    assert (results["ttc"].below_minimum_count == 1)

def test_unconfigured_signal_skipped():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, 48],
    )

    aeb = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.01],
        values=["OFF", "ON"],
    )

    results = validate_signal_ranges([speed, aeb], { "vehicle_speed": SignalThreshold(0, 250)})

    assert list(results.keys()) == ["vehicle_speed"]
    assert "aeb_state" not in results


def test_unknown_threshold_signal_rejected():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0],
        values=[50],
    )

    with pytest.raises(KeyError, match="unknown signals"):
        validate_signal_ranges([speed], {"unknown_signal": SignalThreshold(0, 250)})


def test_duplicate_range_signal_names_rejected():

    first = Signal(
        name="vehicle_speed",
        timestamps=[0.0],
        values=[50],
    )

    second = Signal(
        name="vehicle_speed",
        timestamps=[0.0],
        values=[60],
    )

    with pytest.raises(ValueError, match="Duplicate signal names"):
        validate_signal_ranges([first, second], { "vehicle_speed": SignalThreshold(0, 250)})
