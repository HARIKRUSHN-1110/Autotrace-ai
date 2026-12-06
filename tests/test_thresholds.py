# Unit tests for threshold violations

import pytest
from dataclasses import FrozenInstanceError
from autotraceai.measurement.thresholds import SignalThreshold

def test_valid_signal_threshold():

    threshold = SignalThreshold(min_value=0, max_value=250, unit="km/h")

    assert threshold.min_value == 0
    assert threshold.max_value == 250
    assert threshold.unit == "km/h"


@pytest.mark.parametrize("minimum, maximum", [(0, None), (None, 250)])

def test_one_sided_threshold(minimum, maximum):

    threshold = SignalThreshold(min_value=minimum, max_value=maximum)

    assert threshold.min_value == minimum
    assert threshold.max_value == maximum

def test_missing_thresholds():

    with pytest.raises(ValueError, match="At least one threshold"):
        SignalThreshold()

def test_reversed_thresholds():

    with pytest.raises(ValueError, match="Minimum threshold cannot exceed"):
        SignalThreshold(min_value=250, max_value=0)

@pytest.mark.parametrize("invalid_limit", [float("nan"), float("inf"), float("-inf"), True, "250"])

def test_invalid_threshold_value(invalid_limit):

    with pytest.raises(ValueError, match="finite and numeric"):
        SignalThreshold(max_value=invalid_limit)

def test_immutable_threshold():

    threshold = SignalThreshold(min_value=0, max_value=250)

    with pytest.raises(FrozenInstanceError):
        threshold.max_value = 500
