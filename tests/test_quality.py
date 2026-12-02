# unit test cases for jitter analysis and missing timestamps

import pytest
from autointelligence.measurement.quality import analyze_jitter, detect_missing_samples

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
    result = detect_missing_samples(
        [0.0, 0.01, 0.02, 0.05, 0.06],
        expected_interval=0.01,
    )
    assert result.recorded_sample_count == 5
    assert result.estimated_completeness_percent == (pytest.approx(5 / 7 * 100))

def test_small_jitter_is_not_missing():
    result = detect_missing_samples(
        [0.0, 0.0102, 0.0198, 0.0301],
        expected_interval=0.01,
    )
    assert result.gap_count == 0
    assert result.estimated_missing_samples == 0

def test_missing_sample_with_jitter():
    result = detect_missing_samples(
        [0.0, 0.01, 0.0303, 0.04],
        expected_interval=0.01,
    )

    assert result.estimated_missing_samples == 1
    assert result.unexplained_gap_count == 0

def test_unexplained_gap():
    result = detect_missing_samples(
        [0.0, 0.01, 0.035, 0.045],
        expected_interval=0.01,
    )

    assert result.gap_count == 1
    assert result.unexplained_gap_count == 1
    assert result.gaps[0].classification == "unexplained_gap"
    assert result.gaps[0].estimated_missing_samples is None
    assert result.estimated_completeness_percent is None


def test_automatic_reference_for_missing_samples():
    result = detect_missing_samples(
        [0.0, 0.01, 0.02, 0.04, 0.05, 0.06]
    )

    assert result.reference_interval == pytest.approx(0.01)
    assert result.reference_is_estimated is True
    assert result.estimated_missing_samples == 1

def test_invalid_missing_sample_reference():
    with pytest.raises(ValueError, match="Reference interval"):
        detect_missing_samples(
            [0.0, 0.01, 0.02],
            expected_interval=0.0,
        )

def test_invalid_gap_threshold():
    with pytest.raises(ValueError, match="Gap threshold"):
        detect_missing_samples(
            [0.0, 0.01, 0.02],
            gap_threshold=1.0,
        )

def test_invalid_ratio_tolerance():
    with pytest.raises(ValueError, match="Ratio tolerance"):
        detect_missing_samples(
            [0.0, 0.01, 0.02],
            ratio_tolerance=0.5,
        )

def test_invalid_timestamps_for_missing_samples():
    with pytest.raises(ValueError, match="Duplicate"):
        detect_missing_samples(
            [0.0, 0.01, 0.01]
        )
