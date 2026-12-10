
import pytest

from autotraceai.measurement.signal import Signal
from autotraceai.measurement.dataset import MeasurementDataset
from autotraceai.measurement.thresholds import SignalThreshold
from autotraceai.analysis.metrics import extract_value_at_timestamp, extract_minimum_ttc, extract_aeb_metrics


TTC_THRESHOLD = SignalThreshold(min_value=0, max_value=20, unit="s")

@pytest.fixture
def aeb_dataset():

    timestamps = [0.00, 0.01, 0.02, 0.03, 0.04]

    speed = Signal(
        name="vehicle_speed",
        timestamps=timestamps.copy(),
        values=[50.0, 50.0, 49.8, 49.6, 49.4],
        unit="km/h",
    )

    ttc = Signal(
        name="ttc",
        timestamps=[0.00, 0.02, 0.03, 0.04],
        values=[3.0, 2.0, 1.0, 1.5],
        unit="s",
    )

    aeb = Signal(
        name="aeb_state",
        timestamps=timestamps.copy(),
        values=["OFF", "ON", "ON", "OFF", "OFF"],
    )

    return MeasurementDataset(
        timestamps=timestamps,
        signals={
            "vehicle_speed": speed,
            "ttc": ttc,
            "aeb_state": aeb,
        },
    )


def test_measured_metric(aeb_dataset):

    ttc = aeb_dataset.get_signal("ttc")

    result = extract_value_at_timestamp(ttc, 0.02, TTC_THRESHOLD)

    assert result.value == 2.0
    assert result.unit == "s"
    assert result.provenance == "measured"


def test_interpolated_metric(aeb_dataset):

    ttc = aeb_dataset.get_signal("ttc")

    result = extract_value_at_timestamp(ttc, 0.01, TTC_THRESHOLD)
    assert result.value == pytest.approx(2.5)
    assert result.provenance == "estimated"


def test_metric_excessive_gap(aeb_dataset):

    ttc = aeb_dataset.get_signal("ttc")

    result = extract_value_at_timestamp(ttc, 0.01, TTC_THRESHOLD, max_interpolation_gap=0.005)

    assert result.value is None
    assert result.provenance == "unavailable"


def test_metric_extrapolation_prevented(aeb_dataset):

    ttc = aeb_dataset.get_signal("ttc")

    result = extract_value_at_timestamp(ttc, 1.0, TTC_THRESHOLD)

    assert result.value is None
    assert result.provenance == "unavailable"


@pytest.mark.parametrize("invalid_value", [None, float("nan"), float("inf"), -5.0])
def test_invalid_interpolation_source(invalid_value):

    ttc = Signal(name="ttc", timestamps=[0.0, 0.02], values=[3.0, invalid_value], unit="s")

    result = extract_value_at_timestamp(ttc, 0.01, TTC_THRESHOLD)

    assert result.value is None
    assert result.provenance == "unavailable"


def test_minimum_observed_ttc():

    ttc = Signal(name="ttc", timestamps=[0.0, 0.01, 0.02, 0.03], values=[3.0, None, 1.0, 2.0], unit="s")

    metric, timestamp, total, usable = extract_minimum_ttc(ttc, 0.0, 0.03, TTC_THRESHOLD)

    assert metric.value == 1.0
    assert timestamp == 0.02
    assert metric.provenance == "measured"

    assert total == 4
    assert usable == 3


def test_complete_engineering_metrics(aeb_dataset):

    results = extract_aeb_metrics(aeb_dataset)

    assert len(results) == 1

    result = results[0]

    assert result.event.is_complete

    assert result.active_duration.value == pytest.approx(0.02)

    assert result.ttc_at_activation.value == pytest.approx(2.5)

    assert result.minimum_ttc.value == 1.0

    assert result.speed_at_activation.value == 50.0
    assert result.speed_at_deactivation.value == 49.6

    assert result.speed_reduction.value == pytest.approx(0.4)

    assert result.average_acceleration.value == pytest.approx(-5.55555556)

def test_incomplete_event_metrics(aeb_dataset):

    aeb = aeb_dataset.get_signal("aeb_state")

    aeb.values = ["OFF", "ON", "ON", "ON", "ON"]

    result = extract_aeb_metrics(aeb_dataset)[0]

    assert not result.event.is_complete

    assert result.active_duration.value is None
    assert result.speed_reduction.value is None
    assert result.average_acceleration.value is None

    assert result.speed_at_activation.value == 50.0


def test_no_event_metrics(aeb_dataset):

    aeb = aeb_dataset.get_signal("aeb_state")

    aeb.values = ["OFF"] * 5

    assert extract_aeb_metrics(aeb_dataset) == []


def test_original_dataset_preserved(aeb_dataset):

    originals = {
        name: (
            signal.timestamps.copy(),
            signal.values.copy(),
        )
        for name, signal in aeb_dataset.signals.items()
    }

    extract_aeb_metrics(aeb_dataset)

    for name, signal in aeb_dataset.signals.items():

        assert signal.timestamps == originals[name][0]
        assert signal.values == originals[name][1]


def test_incompatible_speed_unit(aeb_dataset):

    speed = aeb_dataset.get_signal("vehicle_speed")
    speed.unit = "m/s"

    with pytest.raises(ValueError, match="must use"):

        extract_aeb_metrics(aeb_dataset)
