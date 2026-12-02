import pytest
from autointelligence.measurement.sampling import analyze_sampling

def test_uniform_sampling():
    result = analyze_sampling(
        [0.0, 0.01, 0.02, 0.03]
    )

    assert result.sample_count == 4
    assert result.is_uniform is True

# pytest.approx() allows us to compare floating-point numbers while accounting for small numerical precision errors. important because almost all future engineering calculations will involve floating-point values, including TTC, acceleration, braking distances and timing measurements.

def test_sampling_intervals():
    result = analyze_sampling(
        [0.0, 0.01, 0.02, 0.04]
    )
    assert result.intervals == pytest.approx(
        [0.01, 0.01, 0.02]
    )

def test_sampling_frequency():
    result = analyze_sampling(
        [0.0, 0.01, 0.02, 0.03]
    )

    assert result.sampling_frequency == pytest.approx(
        100.0
    )

def test_sampling_statistics():
    result = analyze_sampling(
        [0.0, 0.01, 0.02, 0.04]
    )
    assert result.min_interval == pytest.approx(0.01)
    assert result.max_interval == pytest.approx(0.02)
    assert result.mean_interval == pytest.approx(0.04 / 3)
    assert result.median_interval == pytest.approx(0.01)

def test_non_uniform_sampling():
    result = analyze_sampling(
        [0.0, 0.01, 0.03, 0.04]
    )

    assert result.is_uniform is False


def test_sampling_with_tolerance():
    result = analyze_sampling(
        [0.0, 0.01, 0.02005, 0.03],
        tolerance=0.01,
    )
    assert result.is_uniform is True

def test_empty_timestamps():
    with pytest.raises(ValueError, match="At least two"):
        analyze_sampling([])


def test_single_timestamp():
    with pytest.raises(ValueError, match="At least two"):
        analyze_sampling([0.0])


def test_invalid_timestamps():
    with pytest.raises(ValueError, match="Duplicate"):
        analyze_sampling([0.0, 0.1, 0.1])


def test_negative_tolerance():
    with pytest.raises(ValueError, match="Tolerance"):
        analyze_sampling(
            [0.0, 0.1, 0.2],
            tolerance=-0.01,
        )
