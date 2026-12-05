# this is datset that called from sample csv file for assering on the first day.
# As well as, it also contains testing of synchronization of all dataset signals.

from autotraceai.measurement.dataset import MeasurementDataset
import pytest
from autotraceai.measurement.signal import Signal

DATASET_PATH = "data/sample/aeb_measurement.csv"


def test_dataset_loads():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    assert len(dataset.timestamps) == 10
    assert len(dataset.signal_names) == 4

def test_signal_names():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    assert "vehicle_speed" in dataset.signal_names
    assert "relative_distance" in dataset.signal_names
    assert "ttc" in dataset.signal_names
    assert "aeb_state" in dataset.signal_names

def test_get_signal():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)
    ttc = dataset.get_signal("ttc")

    assert ttc.name == "ttc"
    assert ttc.values[0] == 3.20


def test_duration():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    assert dataset.duration == 0.09


def test_dataset_synchronize_all_signals():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)
    result = dataset.synchronize(target_frequency=100)

    assert result.signal_names == dataset.signal_names
    assert result.sample_count == 10
    assert result.target_frequency == 100
    assert result.timestamps == pytest.approx(dataset.timestamps)

# whether the function processes only the signals requested by the engineer.
def test_dataset_synchronize_selected_signals():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)
    result = dataset.synchronize(target_frequency=100, signal_names=["ttc", "aeb_state"])

    assert result.signal_names == [ "ttc", "aeb_state" ]
    assert len(result.results) == 2 
    assert "vehicle_speed" not in result.results

# verifies that synchronization still works when signals inside a dataset have different sampling frequencies
def test_dataset_synchronize_different_frequencies():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02],
        values=[50, 49, 48],
    )

    ttc = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[3.0, 2.0],
    )

    dataset = MeasurementDataset(timestamps=[0.0, 0.01, 0.02], signals={"vehicle_speed": speed, "ttc": ttc, })
    result = dataset.synchronize(target_frequency=100, )

    assert result.get_result("ttc").signal.values == pytest.approx( [3.0, 2.5, 2.0])
    assert result.get_result("ttc").provenance == ["measured", "estimated", "measured"]

# verifying whether dataset method correctly passes both gap protection parameters to the synchronization engine.
def test_dataset_synchronize_gap_protection():

    ttc = Signal(
        name="ttc",
        timestamps=[0.0, 0.10],
        values=[3.0, 1.0]
    )

    aeb = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.10],
        values=["OFF", "ON"]
    )

    dataset = MeasurementDataset(timestamps=[0.0, 0.10], signals={ "ttc": ttc, "aeb_state": aeb, })
    result = dataset.synchronize(target_frequency=100, max_interpolation_gap=0.03, max_hold_duration=0.02)

    ttc_result = result.get_result("ttc")
    aeb_result = result.get_result("aeb_state")

    assert ttc_result.signal.values[1] is None
    assert aeb_result.signal.values[1] == "OFF"
    assert aeb_result.signal.values[3] is None
    assert ttc_result.provenance[1] == "unavailable"
    assert aeb_result.provenance[1] == "estimated"

# Unknown signal rejection
def test_dataset_synchronize_unknown_signal():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    with pytest.raises(KeyError, match="not found"):
        dataset.synchronize(target_frequency=100, signal_names=["unknown_signal"])

# Empty signal selection
def test_dataset_synchronize_empty_selection():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    with pytest.raises(ValueError, match="At least one signal"):
        dataset.synchronize(target_frequency=100, signal_names=[])

# Duplicate signal selection
def test_dataset_synchronize_duplicate_selection():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    with pytest.raises(ValueError, match="Duplicate signal names"):
        dataset.synchronize(target_frequency=100, signal_names=["ttc", "ttc"])


# original dataset preservation
def test_dataset_synchronize_preserves_original():

    dataset = MeasurementDataset.from_csv(DATASET_PATH)
    original_timestamps = list(dataset.timestamps)

    original_signals = {

        name: (list(signal.timestamps), 
               list(signal.values))

        for name, signal in dataset.signals.items()
    }

    result = dataset.synchronize(target_frequency=200)

    assert dataset.timestamps == original_timestamps
    # ensures that even though new result contains 19 samples, original dataset still contains its original 10 samples or not.
    for name, signal in dataset.signals.items():

        assert signal.timestamps == (original_signals[name][0])

        assert signal.values == (original_signals[name][1])

        # verifies that the synchronized signal is a different Python object
        assert result.get_result(name).signal is not signal

    assert result.sample_count == 19
