# unit tests for synchronization: 15 test cases
# unit tests for numeric interpolation: 15 test cases
# unit test cases for categorical interpolation: 17 test cases
# unit test cases for gap-aware interpolation: 8 unit tests
# unit tests for maximum holding duration tests for categorical samples: 13 unit tests
# unit tests after combining all signals in synchronization
import pytest
from autotraceai.measurement.signal import Signal
from autotraceai.measurement.synchronization import create_common_timeline, resample_numeric_signal, resample_categorical_signal, synchronize_signals


def test_uniform_common_timeline():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[50.0, 51.0, 52.0, 53.0],
    )

    timeline = create_common_timeline([signal], target_frequency=100)
    assert timeline == pytest.approx([0.0, 0.01, 0.02, 0.03])


def test_different_sampling_frequencies():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03, 0.04],
        values=[50, 51, 52, 53, 54],
    )

    distance = Signal(
        name="relative_distance",
        timestamps=[0.0, 0.02, 0.04],
        values=[40, 39, 38],
    )

    timeline = create_common_timeline([speed, distance], target_frequency=100)
    assert timeline == pytest.approx([0.0, 0.01, 0.02, 0.03, 0.04])

def test_overlapping_time_range():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[50, 51, 52, 53],
    )

    distance = Signal(
        name="relative_distance",
        timestamps=[0.01, 0.02, 0.03, 0.04],
        values=[40, 39, 38, 37],
    )

    timeline = create_common_timeline([speed, distance], target_frequency=100)
    assert timeline == pytest.approx([0.01, 0.02, 0.03])


def test_non_overlapping_signals():

    first = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, 51],
    )

    second = Signal(
        name="relative_distance",
        timestamps=[0.02, 0.03],
        values=[40, 39],
    )

    with pytest.raises(
        ValueError,
        match="no overlapping",
    ):
        create_common_timeline(
            [first, second],
            target_frequency=100,
        )


def test_empty_signal_collection():

    with pytest.raises(
        ValueError,
        match="At least one signal",
    ):
        create_common_timeline(
            [],
            target_frequency=100,
        )


def test_empty_signal_timestamps():

    signal = Signal(
        name="empty_signal",
        timestamps=[],
        values=[],
    )

    with pytest.raises(
        ValueError,
        match="no timestamps",
    ):
        create_common_timeline(
            [signal],
            target_frequency=100,
        )

# pytest.mark,parameterize: Instead of writing five separate functions to test five invalid inputs, we write one function and provide multiple input values.
@pytest.mark.parametrize("frequency", [0, -100, float("nan"), float("inf"), True])
def test_invalid_target_frequency(frequency):

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, 51],
    )

    with pytest.raises(ValueError, match="Target frequency"):
        create_common_timeline([signal], target_frequency=frequency)


def test_timeline_does_not_exceed_end():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.025],
        values=[50, 52],
    )

    timeline = create_common_timeline([signal], target_frequency=100)

    assert timeline == pytest.approx(
        [0.0, 0.01, 0.02]
    )

    assert timeline[-1] <= 0.025


def test_single_point_overlap():

    first = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, 51],
    )

    second = Signal(
        name="aeb_state",
        timestamps=[0.01, 0.02],
        values=["OFF", "ON"],
    )

    timeline = create_common_timeline(
        [first, second],
        target_frequency=100,
    )

    assert timeline == pytest.approx([0.01])


def test_original_timestamps_unchanged():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.02, 0.04],
        values=[50, 51, 52],
    )

    create_common_timeline(
        [signal],
        target_frequency=100,
    )

    assert signal.timestamps == [0.0, 0.02, 0.04]


def test_excessively_large_timeline():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 100.0],
        values=[50, 51],
    )

    with pytest.raises(ValueError,match="timeline is too large"):
        create_common_timeline(
            [signal],
            target_frequency=100_000,
        )

# Interpolation test cases


def test_linear_interpolation():

    signal = Signal(
        name="relative_distance",
        timestamps=[0.0, 0.02, 0.04],
        values=[40.0, 38.0, 36.0],
    )

    result = resample_numeric_signal(
        signal,
        [0.0, 0.01, 0.02, 0.03, 0.04],
    )

    assert result.signal.values == pytest.approx(
        [40.0, 39.0, 38.0, 37.0, 36.0]
    )


def test_interpolated_mask():

    signal = Signal(
        name="relative_distance",
        timestamps=[0.0, 0.02, 0.04],
        values=[40.0, 38.0, 36.0],
    )

    result = resample_numeric_signal(
        signal,
        [0.0, 0.01, 0.02, 0.03, 0.04],
    )

    assert result.interpolated_mask == [
        False, True, False, True, False
    ]


def test_non_midpoint_interpolation():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.04],
        values=[40.0, 60.0],
    )

    result = resample_numeric_signal(
        signal,
        [0.01, 0.03],
    )

    assert result.signal.values == pytest.approx(
        [45.0, 55.0]
    )


def test_exact_timestamp_preservation():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.01, 0.02],
        values=[3.0, 2.5, 2.0],
    )

    result = resample_numeric_signal(
        signal,
        signal.timestamps,
    )

    assert result.signal.values == signal.values

    assert result.interpolated_mask == [
        False, False, False
    ]


def test_resampled_timestamps():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[3.0, 2.0],
    )

    target = [0.0, 0.01, 0.02]

    result = resample_numeric_signal(signal, target)

    assert result.signal.timestamps == target
    assert result.signal.name == "ttc"


@pytest.mark.parametrize(
    "target",
    [[-0.01], [0.03]],
)
def test_extrapolation_rejected(target):

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.02],
        values=[50.0, 48.0],
    )

    with pytest.raises(
        ValueError,
        match="outside the source time range",
    ):
        resample_numeric_signal(signal, target)


def test_categorical_interpolation_rejected():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02],
        values=["OFF", "ON"],
    )

    with pytest.raises(ValueError, match="must be numeric"):

        resample_numeric_signal(
            signal,
            [0.0, 0.01, 0.02],
        )


def test_empty_source_signal():

    signal = Signal(
        name="empty_signal",
        timestamps=[],
        values=[],
    )

    with pytest.raises(ValueError, match="must not be empty"):

        resample_numeric_signal(signal, [0.0])


def test_single_sample_signal():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0],
        values=[50.0],
    )

    result = resample_numeric_signal(signal, [0.0])

    assert result.signal.values == [50.0]
    assert result.interpolated_mask == [False]


def test_invalid_target_timestamps():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.02],
        values=[50.0, 48.0],
    )

    with pytest.raises(ValueError, match="Duplicate"):

        resample_numeric_signal(
            signal,
            [0.0, 0.01, 0.01],
        )


@pytest.mark.parametrize(
    "invalid_value",
    [float("nan"), float("inf")],
)
def test_non_finite_source_values(invalid_value):

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.02],
        values=[50.0, invalid_value],
    )

    with pytest.raises(ValueError, match="must be finite"):

        resample_numeric_signal(signal, [0.01])


def test_original_signal_unchanged():

    signal = Signal(
        name="relative_distance",
        timestamps=[0.0, 0.02],
        values=[40.0, 38.0],
    )

    resample_numeric_signal(signal, [0.0, 0.01, 0.02])

    assert signal.timestamps == [0.0, 0.02]
    assert signal.values == [40.0, 38.0]


def test_empty_target_timeline():

    signal = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.02],
        values=[50.0, 48.0],
    )

    result = resample_numeric_signal(signal, [])

    assert result.signal.timestamps == []
    assert result.signal.values == []
    assert result.interpolated_mask == []


# categorical resampling test cases

def test_categorical_forward_filling():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02, 0.04],
        values=["OFF", "ON", "OFF"],
    )

    result = resample_categorical_signal(signal, [0.0, 0.01, 0.02, 0.03, 0.04]) 

    assert result.signal.values == ["OFF", "OFF", "ON", "ON", "OFF"]

def test_boolean_forward_filling():

    signal = Signal(
        name="brake_active",
        timestamps=[0.0, 0.02, 0.04],
        values=[False, True, False],
    )

    result = resample_categorical_signal(signal, [0.0, 0.01, 0.02, 0.03, 0.04])

    assert result.signal.values == [False, False, True, True, False]


def test_categorical_forward_filled_mask():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02, 0.04],
        values=["OFF", "ON", "OFF"],
    )

    result = resample_categorical_signal(signal, [0.0, 0.01, 0.02, 0.03, 0.04])

    assert result.interpolated_mask == [False, True, False, True, False]


def test_categorical_exact_timestamp():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02, 0.04],
        values=["OFF", "ON", "OFF"],
    )

    result = resample_categorical_signal(signal, [0.02])

    assert result.signal.values == ["ON"]
    assert result.interpolated_mask == [False]


def test_forward_filling_never_uses_future_state():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(signal,[0.019])

    assert result.signal.values == ["OFF"]
    assert result.interpolated_mask == [True]


def test_multiple_categorical_states():

    signal = Signal(
        name="gear_position",
        timestamps=[0.0, 0.02, 0.04, 0.06],
        values=["P", "R", "N", "D"],
    )

    result = resample_categorical_signal(signal,[0.01, 0.03, 0.05, 0.06])

    assert result.signal.values == ["P", "R", "N", "D"]


@pytest.mark.parametrize(
    "values",
    [
        [50.0, 48.0],
        ["OFF", 1],
        ["OFF", True],
        ["OFF", None],
    ],
)
def test_invalid_categorical_values(values):

    signal = Signal(
        name="invalid_signal",
        timestamps=[0.0, 0.02],
        values=values,
    )

    with pytest.raises( ValueError, match="only string or only boolean", ):
        resample_categorical_signal(signal,[0.01])


@pytest.mark.parametrize(
    "target",
    [[-0.01], [0.03]],
)
def test_categorical_extrapolation_rejected(target):

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02],
        values=["OFF", "ON"],
    )

    with pytest.raises( ValueError, match="outside the source time range"):
        resample_categorical_signal(signal,target)


def test_empty_categorical_source():

    signal = Signal(
        name="empty_signal",
        timestamps=[],
        values=[],
    )

    with pytest.raises(ValueError, match="must not be empty"):
        resample_categorical_signal(signal,[0.0])


def test_empty_categorical_target():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(signal,[])

    assert result.signal.timestamps == []
    assert result.signal.values == []
    assert result.interpolated_mask == []


def test_single_categorical_sample():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0],
        values=["OFF"],
    )

    result = resample_categorical_signal(signal, [0.0])

    assert result.signal.values == ["OFF"]
    assert result.interpolated_mask == [False]


def test_invalid_categorical_target_timestamps():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02],
        values=["OFF", "ON"],
    )

    with pytest.raises(ValueError, match="Duplicate"):
        resample_categorical_signal(signal, [0.01, 0.01])


def test_original_categorical_signal_unchanged():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(
        signal,
        [0.0, 0.01, 0.02],
    )

    assert signal.timestamps == [0.0, 0.02]
    assert signal.values == ["OFF", "ON"]

    assert result.signal.name == signal.name
    assert result.signal.timestamps == [0.0, 0.01, 0.02]


# gap-aware interpolation unit tests

def test_interpolation_within_allowed_gap():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[3.0, 2.0],
    )

    result = resample_numeric_signal(
        signal,
        [0.01],
        max_interpolation_gap=0.03,
    )

    assert result.signal.values == pytest.approx([2.5])
    assert result.provenance == ["estimated"]


def test_interpolation_blocked_for_large_gap():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.10],
        values=[3.0, 1.0],
    )

    result = resample_numeric_signal(
        signal,
        [0.05],
        max_interpolation_gap=0.03,
    )

    assert result.signal.values == [None]
    assert result.unavailable_mask == [True]


def test_original_measurements_preserved_across_gap():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.10],
        values=[3.0, 1.0],
    )

    result = resample_numeric_signal(
        signal,
        [0.0, 0.05, 0.10],
        max_interpolation_gap=0.03,
    )

    assert result.signal.values == [3.0, None, 1.0] 
    assert result.provenance == ["measured", "unavailable", "measured"]

def test_interpolation_at_maximum_gap():

    signal = Signal(
        name="ttc",
        timestamps=[0.01, 0.04],
        values=[3.0, 0.0],
    )

    result = resample_numeric_signal(
        signal,
        [0.025],
        max_interpolation_gap=0.03,
    )

    assert result.signal.values == pytest.approx([1.5])


def test_mixed_interpolation_provenance():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.02, 0.10],
        values=[3.0, 2.0, 1.0],
    )

    result = resample_numeric_signal(
        signal,
        [0.0, 0.01, 0.02, 0.05, 0.10],
        max_interpolation_gap=0.03,
    )

    assert result.signal.values == [ 3.0, 2.5, 2.0, None, 1.0 ] 
    assert result.interpolated_mask == [False, True, False, False, False] 
    assert result.unavailable_mask == [False, False, False, True, False]
    assert result.provenance == ["measured", "estimated", "measured", "unavailable", "measured",]


def test_interpolation_without_gap_limit():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.10],
        values=[3.0, 1.0],
    )

    result = resample_numeric_signal(signal, [0.05])

    assert result.signal.values == pytest.approx([2.0])

@pytest.mark.parametrize(
    "invalid_gap",
    [0.0, -0.01, float("nan"), float("inf"), True],
)
def test_invalid_maximum_interpolation_gap(invalid_gap):

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[3.0, 2.0],
    )

    with pytest.raises(ValueError, match="Maximum interpolation gap"):
        resample_numeric_signal(
            signal,
            [0.01],
            max_interpolation_gap=invalid_gap,
        )

def test_gap_protection_preserves_source_signal():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.10],
        values=[3.0, 1.0],
    )

    resample_numeric_signal(
        signal,
        [0.0, 0.05, 0.10],
        max_interpolation_gap=0.03,
    )

    assert signal.timestamps == [0.0, 0.10]
    assert signal.values == [3.0, 1.0]


# maximum holding duration unit tests for categorical resamplings

def test_forward_filling_within_hold_duration():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.10],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(
        signal,
        [0.01],
        max_hold_duration=0.02,
    )

    assert result.signal.values == ["OFF"]
    assert result.provenance == ["estimated"]


def test_stale_categorical_value_blocked():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.10],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(
        signal,
        [0.05],
        max_hold_duration=0.02,
    )

    assert result.signal.values == [None]
    assert result.unavailable_mask == [True]
    assert result.provenance == ["unavailable"]


def test_forward_filling_at_maximum_hold_duration():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.01, 0.10],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(
        signal,
        [0.03],
        max_hold_duration=0.02,
    )

    assert result.signal.values == ["OFF"]
    assert result.provenance == ["estimated"]


def test_measured_categorical_values_preserved():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.10],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(
        signal,
        [0.0, 0.05, 0.10],
        max_hold_duration=0.02,
    )

    assert result.signal.values == [ "OFF", None, "ON"]
    assert result.provenance == ["measured", "unavailable", "measured"]

def test_hold_duration_resets_after_new_measurement():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.04, 0.10],
        values=["OFF", "ON", "OFF"],
    )

    result = resample_categorical_signal(
        signal,
        [0.03, 0.05, 0.07],
        max_hold_duration=0.02,
    )

    assert result.signal.values == [None, "ON", None]
    assert result.provenance == ["unavailable", "estimated", "unavailable"]


def test_boolean_signal_hold_duration():

    signal = Signal(
        name="brake_active",
        timestamps=[0.0, 0.10],
        values=[False, True],
    )

    result = resample_categorical_signal(
        signal,
        [0.0, 0.01, 0.05, 0.10],
        max_hold_duration=0.02,
    )

    assert result.signal.values == [False, False, None, True] 
    assert result.provenance == ["measured", "estimated", "unavailable", "measured"]


def test_forward_filling_without_hold_limit():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.10],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(signal, [0.05])
    assert result.signal.values == ["OFF"]


@pytest.mark.parametrize(
    "invalid_duration",
    [0.0, -0.01, float("nan"), float("inf"), True],
)
def test_invalid_maximum_hold_duration(invalid_duration):

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.10],
        values=["OFF", "ON"],
    )

    with pytest.raises(
        ValueError,
        match="Maximum holding duration",
    ):
        resample_categorical_signal(
            signal,
            [0.01],
            max_hold_duration=invalid_duration,
        )


def test_hold_protection_preserves_original_signal():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.10],
        values=["OFF", "ON"],
    )

    result = resample_categorical_signal(
        signal,
        [0.0, 0.05, 0.10],
        max_hold_duration=0.02,
    )

    assert signal.timestamps == [0.0, 0.10]
    assert signal.values == ["OFF", "ON"]
    assert result.signal.timestamps == [0.0, 0.05, 0.10]
    assert result.signal is not signal

# unit tests for combining all signals into one signal_synchronization function


def test_synchronize_mixed_signals():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.02, 0.04],
        values=[50.0, 48.0, 46.0],
    )

    aeb = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02, 0.04],
        values=["OFF", "ON", "OFF"],
    )

    result = synchronize_signals([speed, aeb], target_frequency=100)

    assert result.timestamps == pytest.approx([0.0, 0.01, 0.02, 0.03, 0.04])
    assert result.get_result("vehicle_speed").signal.values == pytest.approx([50, 49, 48, 47, 46])
    assert result.get_result("aeb_state").signal.values == ["OFF", "OFF", "ON", "ON", "OFF"]


def test_synchronization_common_timestamps():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01, 0.02, 0.03],
        values=[50, 49, 48, 47],
    )

    ttc = Signal(
        name="ttc",
        timestamps=[0.0, 0.03],
        values=[3.0, 1.5],
    )

    result = synchronize_signals([speed, ttc], target_frequency=100)

    for resampled in result.results.values():
        assert resampled.signal.timestamps == (result.timestamps)

def test_synchronization_numeric_gap_protection():

    ttc = Signal(
        name="ttc",
        timestamps=[0.0, 0.02, 0.10],
        values=[3.0, 2.0, 1.0],
    )

    result = synchronize_signals([ttc], target_frequency=100, max_interpolation_gap=0.03)
    values = result.get_result("ttc").signal.values

    assert values[1] == pytest.approx(2.5)
    assert values[2] == 2.0
    assert values[3] is None
    assert values[-1] == 1.0


def test_synchronization_categorical_hold_protection():

    aeb = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02, 0.10],
        values=["OFF", "OFF", "ON"],
    )

    result = synchronize_signals([aeb], target_frequency=100, max_hold_duration=0.02)
    values = result.get_result("aeb_state").signal.values

    assert values[3] == "OFF"
    assert values[4] == "OFF"
    assert values[5] is None
    assert values[-1] == "ON"


def test_synchronization_preserves_provenance():

    ttc = Signal(
        name="ttc",
        timestamps=[0.0, 0.02, 0.06],
        values=[3.0, 2.0, 1.0],
    )

    result = synchronize_signals([ttc], target_frequency=100, max_interpolation_gap=0.03)
    assert result.get_result("ttc").provenance == ["measured", "estimated", "measured", "unavailable", "unavailable", "unavailable", "measured"]


def test_synchronization_result_metadata():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[3.0, 2.0],
    )

    result = synchronize_signals([signal], target_frequency=100)

    assert result.target_frequency == 100
    assert result.sample_count == 3
    assert result.signal_names == ["ttc"]


def test_duplicate_signal_names_rejected():

    first = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[3.0, 2.0],
    )

    second = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[4.0, 3.0],
    )

    with pytest.raises(ValueError, match="Duplicate signal names"):
        synchronize_signals([first, second], target_frequency=100)


def test_empty_synchronization_input():

    with pytest.raises(ValueError, match="At least one signal"):
        synchronize_signals([], target_frequency=100)


def test_missing_synchronized_signal():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[3.0, 2.0],
    )

    result = synchronize_signals([signal], target_frequency=100)

    with pytest.raises(KeyError, match="not found"):
        result.get_result("vehicle_speed")


def test_synchronization_preserves_original_signals():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.02],
        values=[50, 48],
    )

    aeb = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.02],
        values=["OFF", "ON"],
    )

    result = synchronize_signals([speed, aeb], target_frequency=100)

    assert speed.timestamps == [0.0, 0.02]
    assert speed.values == [50, 48]

    assert aeb.timestamps == [0.0, 0.02]
    assert aeb.values == ["OFF", "ON"]

    assert result.get_result("vehicle_speed").signal is not speed
    assert result.get_result("aeb_state").signal is not aeb


def test_synchronization_non_overlapping_signals():

    speed = Signal(
        name="vehicle_speed",
        timestamps=[0.0, 0.01],
        values=[50, 48],
    )

    aeb = Signal(
        name="aeb_state",
        timestamps=[0.02, 0.03],
        values=["OFF", "ON"],
    )

    with pytest.raises(ValueError, match="no overlapping"):
        synchronize_signals([speed, aeb], target_frequency=100)


def test_synchronization_invalid_gap_configuration():

    signal = Signal(
        name="ttc",
        timestamps=[0.0, 0.02],
        values=[3.0, 2.0],
    )

    with pytest.raises(ValueError, match="Maximum holding duration"):
        synchronize_signals([signal], target_frequency=100, max_hold_duration=-0.01)
