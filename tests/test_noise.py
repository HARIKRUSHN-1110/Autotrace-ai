
import pytest

from autotraceai.measurement.signal import Signal
from autotraceai.measurement.thresholds import NoiseThreshold, SignalThreshold
from autotraceai.measurement.quality import detect_noise_and_spikes


THRESHOLD = NoiseThreshold(
    noise_threshold=0.5,
    spike_threshold=5.0,
    max_interval=0.03,
    unit="km/h",
)


def test_normal_linear_signal():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[50, 51, 52, 53],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.evaluated_count == 2
    assert result.noise_count == 0
    assert result.spike_count == 0


def test_isolated_positive_spike():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, 65, 51],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.spike_count == 1

    issue = result.issues[0]

    assert issue.index == 1
    assert issue.timestamp == pytest.approx(0.01)
    assert issue.expected_value == pytest.approx(50.5)
    assert issue.deviation == pytest.approx(14.5)


def test_negative_spike():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, 35, 50],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.spike_count == 1
    assert result.issues[0].deviation == 15.0


def test_small_noise_candidate():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, 52, 50],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.noise_count == 1
    assert result.spike_count == 0


def test_repeated_noise_candidates():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03, 0.04],
        values=[50, 52, 50, 52, 50],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.noise_count == 3
    assert result.spike_count == 0
    assert result.abnormal_percent == 100.0


def test_smooth_braking_not_flagged():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[50.0, 49.8, 49.6, 49.4],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.issues == []


def test_irregular_sampling():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.03],
        values=[50, 51, 53],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.evaluated_count == 1
    assert result.issues == []


def test_missing_value_skipped():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, None, 51],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.skipped_count == 1
    assert result.evaluated_count == 0
    assert result.issues == []


def test_excessive_gap_skipped():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 15.0],
        values=[50, 65, 51],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.skipped_count == 1
    assert result.spike_count == 0


def test_range_violation_skipped():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, 350, 51],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD, value_threshold=SignalThreshold(0, 250))

    assert result.skipped_count == 1
    assert result.issues == []


def test_insufficient_measurements():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, 51],
    )

    result = detect_noise_and_spikes(signal, THRESHOLD)

    assert result.evaluated_count == 0
    assert result.abnormal_percent is None


def test_original_measurements_preserved():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, 65, 51],
    )

    detect_noise_and_spikes(signal, THRESHOLD)

    assert signal.values == [50, 65, 51]
    assert signal.timestamps == [0.0, 0.01, 0.02]


def test_invalid_threshold_configuration():

    with pytest.raises(ValueError, match="Spike threshold must exceed"):
        NoiseThreshold(noise_threshold=5.0, spike_threshold=1.0)


def test_categorical_signal_rejected():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.01, 0.02],
        values=["OFF", "ON", "OFF"],
    )

    with pytest.raises(ValueError, match="numeric values"):

        detect_noise_and_spikes(signal, THRESHOLD)
