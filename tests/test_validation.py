# this file validates different different timestamps and cases
import pytest

from autointelligence.measurement.validation import validate_timestamps

# pytest.raises(): Previously we manually tested exceptions using try and except. Now used a more professional pytest features.
def test_valid_timestamps():
    validate_timestamps([0.0, 0.1, 0.2, 0.3])

def test_duplicate_timestamps():
    with pytest.raises(ValueError, match="Duplicate"):
        validate_timestamps([0.0, 0.1, 0.1, 0.2])

def test_non_monotonic_timestamps():
    with pytest.raises(ValueError, match="Non-monotonic"):
        validate_timestamps([0.0, 0.2, 0.1])

def test_non_numeric_timestamps():
    with pytest.raises(ValueError, match="Non-numeric"):
        validate_timestamps([0.0, "abc", 0.2])

def test_nan_timestamps():
    with pytest.raises(ValueError, match="Non-finite"):
        validate_timestamps([0.0, float("nan"), 0.2])

def test_infinite_timestamps():
    with pytest.raises(ValueError, match="Non-finite"):
        validate_timestamps([0.0, float("inf")])

def test_boolean_timestamps():
    with pytest.raises(ValueError, match="Non-numeric"):
        validate_timestamps([0.0, True, 0.2])

def test_empty_timestamps():
    validate_timestamps([])

def test_single_timestamp():
    validate_timestamps([0.0])

def test_non_uniform_timestamps():
    validate_timestamps([0.0, 0.01, 0.04, 0.09])

def test_negative_timestamps():
    validate_timestamps([-0.2, -0.1, 0.0, 0.1])
