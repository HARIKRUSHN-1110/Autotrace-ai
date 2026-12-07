
import pytest

from autotraceai.measurement.signal import Signal
from autotraceai.measurement.thresholds import SignalThreshold, RateOfChangeThreshold
from autotraceai.measurement.quality import validate_rate_of_change, validate_signal_rates

SPEED_RATE_THRESHOLD = RateOfChangeThreshold(
    min_rate=-15.0,
    max_rate=10.0,
    unit="m/s²",
    value_scale=1 / 3.6,
    max_interval=0.03,
)

# Testing mathematical calculations
def test_constant_signal_rate():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50.0, 50.0, 50.0],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.rates == [0.0, 0.0]
    assert result.violation_count == 0
    assert result.within_limit_count == 2


def test_speed_unit_conversion():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.02],
        values=[50.0, 50.36],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.rates == pytest.approx([5.0])


def test_non_uniform_sampling():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.03],
        values=[50.0, 50.18, 50.54],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.rates == pytest.approx([5.0, 5.0])

def test_above_maximum_rate():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50.0, 51.08],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)
    assert result.violation_count == 1

    violation = result.violations[0]

    assert violation.rate == pytest.approx(30.0)
    assert violation.direction == "above_maximum"
    assert violation.violated_threshold == 10.0
    assert violation.deviation == pytest.approx(20.0)

    assert violation.start_index == 0
    assert violation.end_index == 1


def test_below_minimum_rate():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50.0, 48.92],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)
    assert result.violation_count == 1

    violation = result.violations[0]

    assert violation.rate == pytest.approx(-30.0)
    assert violation.direction == "below_minimum"
    assert violation.deviation == pytest.approx(15.0)


@pytest.mark.parametrize("change, expected_rate", [(0.36, 10.0), (-0.54, -15.0)])
def test_exact_rate_boundaries(change, expected_rate):

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50.0, 50.0 + change],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.rates == pytest.approx([expected_rate])
    assert result.violation_count == 0


# Testing missing values, gaps and range violations

@pytest.mark.parametrize("missing_value", [None, float("nan"), float("inf")])
def test_invalid_measurement_intervals_skipped(missing_value):

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[50.0, missing_value, 50.4, 50.58],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)
    assert result.rates[:2] == [None, None]
    assert result.rates[2] == pytest.approx(5.0)

    assert result.skipped_count == 2

    assert result.skipped_intervals[0].reason == ("missing_or_invalid_value")


def test_excessive_interval_skipped():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 15.0],
        values=[50.0, 50.18, 60.0],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.rates[0] == pytest.approx(5.0)
    assert result.rates[1] is None

    assert result.skipped_count == 1

    assert result.skipped_intervals[0].reason == ("excessive_interval")


def test_maximum_interval_boundary():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.03],
        values=[50.0, 50.54],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.rates == pytest.approx([5.0])
    assert result.skipped_count == 0


def test_out_of_range_values_skipped():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50.0, 350.0, 51.0],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD, value_threshold=SignalThreshold(0, 250))

    assert result.rates == [None, None]
    assert result.skipped_count == 2

    assert result.skipped_intervals[0].reason == ("out_of_range_value")


def test_rate_validation_without_range_filter():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50.0, 350.0, 51.0],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.violation_count == 2
    assert result.skipped_count == 0


# Testing engineering configuration and edge cases


@pytest.mark.parametrize("invalid_scale", [0.0, -1.0, float("nan"), True])
def test_invalid_value_scale(invalid_scale):

    with pytest.raises(ValueError, match="Value scale"):
        RateOfChangeThreshold(min_rate=-15, max_rate=10, value_scale=invalid_scale)


@pytest.mark.parametrize("invalid_interval", [0.0, -0.01, float("inf")])
def test_invalid_maximum_interval(invalid_interval):

    with pytest.raises(ValueError, match="Maximum interval"):
        RateOfChangeThreshold(min_rate=-15, max_rate=10, max_interval=invalid_interval)


def test_reversed_rate_thresholds():

    with pytest.raises(ValueError, match="Minimum threshold cannot exceed"):
        RateOfChangeThreshold(min_rate=10, max_rate=-15)


@pytest.mark.parametrize("timestamps, values", [([], []), ([0.0], [50.0])])
def test_insufficient_measurements(timestamps, values):

    signal = Signal(
        name="vehicle_speed",
        timestamps=timestamps,
        values=values,
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.interval_count == 0
    assert result.rates == []
    assert result.compliance_percent is None
    assert result.evaluation_coverage_percent is None


def test_categorical_rate_rejected():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.01],
        values=["OFF", "ON"],
    )

    with pytest.raises(ValueError, match="numeric values"):
        validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

def test_rate_quality_percentages():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[50.0, 50.18, 51.26, None],
    )

    result = validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert result.interval_count == 3
    assert result.evaluated_count == 2
    assert result.within_limit_count == 1
    assert result.violation_count == 1
    assert result.skipped_count == 1

    assert result.compliance_percent == 50.0

    assert result.evaluation_coverage_percent == (pytest.approx(2 / 3 * 100))


def test_rate_validation_preserves_original():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50.0, 150.0, 50.2],
    )

    validate_rate_of_change(signal, SPEED_RATE_THRESHOLD)

    assert signal.timestamps == [0.0, 0.01, 0.02]
    assert signal.values == [50.0, 150.0, 50.2]


# Finnaly testing multi-signal integration

def test_validate_multiple_signal_rates():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50.0, 51.08],
    )

    distance = Signal(
        name="relative_distance",
        timestamps=[0.0, 0.01],
        values=[40.0, 39.8],
    )

    results = validate_signal_rates(
        [speed, distance],
        {
            "vehicle_speed": SPEED_RATE_THRESHOLD,

            "relative_distance": RateOfChangeThreshold(
                min_rate=-100,
                max_rate=100,
                unit="m/s",
            ),
        },
    )

    assert len(results) == 2
    assert results["vehicle_speed"].violation_count == 1
    assert results["relative_distance"].rates == (pytest.approx([-20.0]))
    assert results["relative_distance"].violation_count == 0


def test_unconfigured_rate_signal_skipped():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50.0, 50.18],
    )

    aeb = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.01],
        values=["OFF", "ON"],
    )

    results = validate_signal_rates([speed, aeb], { "vehicle_speed": SPEED_RATE_THRESHOLD})

    assert list(results.keys()) == ["vehicle_speed"]


def test_unknown_rate_signal_rejected():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50.0, 50.18],
    )

    with pytest.raises(KeyError, match="unknown signals"):
        validate_signal_rates([signal], { "unknown_signal": SPEED_RATE_THRESHOLD})


def test_duplicate_rate_signal_names_rejected():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50.0, 50.18],
    )

    with pytest.raises(ValueError, match="Duplicate signal names"):
        validate_signal_rates( [signal, signal], {"vehicle_speed": SPEED_RATE_THRESHOLD})