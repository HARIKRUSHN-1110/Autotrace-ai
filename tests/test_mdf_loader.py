import pytest
import numpy as np

from asammdf import MDF, Signal as MDFSignal
from autotraceai.measurement.dataset import MeasurementDataset

@pytest.fixture
def sample_mf4(tmp_path):

    path = tmp_path / "test_measurement.mf4"

    speed = MDFSignal(
        name="vehicle_speed",
        timestamps=np.array([0.0, 0.01, 0.02]),
        samples=np.array([50.0, 49.0, 48.0]),
        unit="km/h",
    )

    ttc = MDFSignal(
        name="ttc",
        timestamps=np.array([0.0, 0.02]),
        samples=np.array([3.0, 2.0]),
        unit="s",
    )

    aeb = MDFSignal(
        name="aeb_state",
        timestamps=np.array([0.0, 0.02]),
        samples=np.array([b"OFF", b"ON"], dtype="S3"),
        encoding="utf-8",
    )

    with MDF(version="4.10") as measurement:

        measurement.append([speed])
        measurement.append([ttc])
        measurement.append([aeb])

        measurement.save(path, overwrite=True)

    return path


def test_load_mf4_numeric_signal(sample_mf4):

    dataset = MeasurementDataset.from_mdf(sample_mf4, ["vehicle_speed"])

    speed = dataset.get_signal("vehicle_speed")

    assert speed.values == [50.0, 49.0, 48.0]
    assert speed.timestamps == pytest.approx([0.0, 0.01, 0.02])
    assert speed.is_numeric


def test_mf4_preserves_signal_units(sample_mf4):

    dataset = MeasurementDataset.from_mdf(sample_mf4, ["vehicle_speed", "ttc"])

    assert dataset.get_signal("vehicle_speed").unit == "km/h"
    assert dataset.get_signal("ttc").unit == "s"


def test_mf4_categorical_signal(sample_mf4):

    dataset = MeasurementDataset.from_mdf(sample_mf4, ["aeb_state"])

    signal = dataset.get_signal("aeb_state")

    assert signal.values == ["OFF", "ON"]
    assert not signal.is_numeric


def test_mf4_independent_timelines(sample_mf4):

    dataset = MeasurementDataset.from_mdf(sample_mf4, ["vehicle_speed", "ttc"])
    speed = dataset.get_signal("vehicle_speed")
    ttc = dataset.get_signal("ttc")

    assert len(speed.timestamps) == 3
    assert len(ttc.timestamps) == 2
    assert dataset.timestamps == pytest.approx([0.0, 0.01, 0.02])

def test_mf4_selected_signals(sample_mf4):

    dataset = MeasurementDataset.from_mdf(sample_mf4, ["ttc"])
    assert dataset.signal_names == ["ttc"]


def test_mf4_unknown_signal(sample_mf4):

    with pytest.raises(KeyError, match="not found"):
        MeasurementDataset.from_mdf(sample_mf4, ["unknown_signal"])


def test_mf4_missing_file(tmp_path):

    with pytest.raises(FileNotFoundError):
        MeasurementDataset.from_mdf(tmp_path / "missing.mf4", ["vehicle_speed"])

def test_mf4_empty_selection(sample_mf4):

    with pytest.raises(ValueError, match="At least one signal"):
        MeasurementDataset.from_mdf(sample_mf4, [])


def test_mf4_duplicate_selection(sample_mf4):

    with pytest.raises(ValueError, match="Duplicate signal names"):
        MeasurementDataset.from_mdf(sample_mf4, ["ttc", "ttc"])

def test_mf4_synchronization(sample_mf4):

    dataset = MeasurementDataset.from_mdf(sample_mf4, ["vehicle_speed", "ttc", "aeb_state"])

    result = dataset.synchronize(
        target_frequency=100,
        max_interpolation_gap=0.03,
        max_hold_duration=0.02,
    )

    assert result.sample_count == 3
    assert result.get_result("ttc" ).signal.values == pytest.approx([3.0, 2.5, 2.0])
    assert result.get_result("aeb_state" ).signal.values == ["OFF", "OFF", "ON"]
    assert result.get_result("ttc").provenance == ["measured", "estimated", "measured"]
    assert result.get_result("ttc").signal.unit == "s"


def test_mf4_invalidated_measurement(tmp_path):

    path = tmp_path / "invalidated.mf4"

    signal = MDFSignal(
        name="vehicle_speed",
        timestamps=np.array([0.0, 0.01, 0.02]),
        samples=np.array([50.0, 999.0, 49.0]),
        invalidation_bits=np.array([
            False, True, False
        ], dtype=bool),
        unit="km/h",
    )

    with MDF(version="4.10") as measurement:
        measurement.append([signal])
        measurement.save(path, overwrite=True)

    dataset = MeasurementDataset.from_mdf(path, ["vehicle_speed"])

    speed = dataset.get_signal("vehicle_speed")

    assert speed.values == [50.0, None, 49.0]
    assert len(speed.timestamps) == 3


def test_mf4_ambiguous_channel(tmp_path):

    path = tmp_path / "duplicate_channels.mf4"

    signal = MDFSignal(
        name="vehicle_speed",
        timestamps=np.array([0.0, 0.01]),
        samples=np.array([50.0, 49.0]),
    )

    with MDF(version="4.10") as measurement:
        measurement.append([signal])
        measurement.append([signal])
        measurement.save(path, overwrite=True)

    with pytest.raises(ValueError, match="ambiguous"):
        MeasurementDataset.from_mdf(path, ["vehicle_speed"])
