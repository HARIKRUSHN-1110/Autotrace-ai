# temporary file for intial testing, can be deleted later
import pytest
from src.autointelligence.measurement.signal import Signal


def test_signal_creation():
    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.00, 0.01, 0.02],
        values=[50.2, 50.3, 50.4],
    )

    assert signal.name == "vehicle_speed"
    assert len(signal.timestamps) == 3
    assert len(signal.values) == 3
    assert signal.values[0] == 50.2


def test_signal_length_mismatch():
    try:
        Signal(
            name="ttc",
            timestamps=[0.00, 0.01],
            values=[3.2, 3.1, 3.0]
        )
        assert False, "Expected ValueError"
        
    except ValueError:
        assert True

def test_numeric_signal():
    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.1, 0.2],
        values=[50.2, 50.3, 50.4]
    )
    assert signal.is_numeric is True

def test_categorical_signal():
    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.1, 0.2],
        values=["OFF", "ON", "ON"],
    )
    assert signal.is_numeric is False

def test_boolean_signal():
    signal = Signal(
        name="brake_active",
        timestamps=[0.0, 0.1],
        values=[False, True],
    )
    assert signal.is_numeric is False

def test_empty_signal():
    signal = Signal(
        name="empty_signal",
        timestamps=[],
        values=[],
    )
    assert signal.is_numeric is False

def test_mixed_signal():
    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.1],
        values=[50.2, "ERROR"],
    )
    assert signal.is_numeric is False

def test_signal_with_duplicate_timestamps():
    with pytest.raises(ValueError, match="Duplicate"):
        Signal(
            name="vehicle_speed",
            timestamps=[0.0, 0.1, 0.1],
            values=[50.2, 50.3, 50.4],
        )

def test_signal_with_non_monotonic_timestamps():
    with pytest.raises(ValueError, match="Non-monotonic"):
        Signal(
            name="ttc",
            timestamps=[0.0, 0.2, 0.1],
            values=[3.2, 3.1, 3.0],
        )
