
import pytest

from autotraceai.measurement.signal import Signal
from autotraceai.measurement.dataset import MeasurementDataset

from autotraceai.analysis.metrics import MetricValue, extract_aeb_metrics
from autotraceai.analysis.test_result import TestResult,TestVerdict
from autotraceai.analysis.regression import classify_verdict_transition, compare_metric, compare_aeb_metrics, compare_test_results, compare_releases


def make_test_result(
    version="v1.0",
    verdict=TestVerdict.PASS,
    test_id="AEB_001",
    scenario_id="stationary_obstacle",
    configuration_id="config_A",
    delayed_activation=False,
):

    timestamps = [ 0.0, 0.1, 0.2, 0.3, 0.4, 0.5 ]

    if delayed_activation:

        states = [ "OFF", "OFF", "ON", "ON", "OFF", "OFF", ]
        speeds = [ 50, 50, 50, 49, 48, 47 ]
        ttc_values = [ 3.0, 2.0, 1.5, 0.3, 0.5, 0.8 ]

    else:

        states = [ "OFF", "ON", "ON", "ON", "OFF", "OFF", ]
        speeds = [ 50, 50, 49, 48, 47, 46 ]
        ttc_values = [ 3.0, 2.0, 1.5, 0.8, 1.0, 1.2 ]

    dataset = MeasurementDataset(
        timestamps=timestamps,
        signals={
            "vehicle_speed": Signal(name="vehicle_speed", timestamps=timestamps, values=speeds, unit="km/h"),
            "ttc": Signal(name="ttc", timestamps=timestamps, values=ttc_values, unit="s"),
            "aeb_state": Signal(name="aeb_state", timestamps=timestamps, values=states),
        },
    )

    return TestResult(
        test_id=test_id,
        scenario_id=scenario_id,
        configuration_id=configuration_id,
        software_version=version,
        verdict=verdict,
        metrics=extract_aeb_metrics(dataset),
    )

# Testing verdict transitions : 8 cases
@pytest.mark.parametrize(
    "baseline, candidate, expected",
    [
        ("PASS", "FAIL", "regression"),
        ("FAIL", "PASS", "improvement"),
        ("PASS", "PASS", "unchanged"),
        ("FAIL", "FAIL", "unchanged"),
        ("PASS", "ERROR", "inconclusive"),
        ("ERROR", "PASS", "inconclusive"),
        ("PASS", "NOT_EXECUTED", "inconclusive"),
        ("NOT_EXECUTED", "FAIL", "inconclusive"),
    ],
)
def test_verdict_transitions( baseline, candidate, expected):

    assert classify_verdict_transition( baseline, candidate) == expected

# Testing engineering metric comparisons : 10 cases


def test_significant_metric_difference():

    result = compare_metric(
        "minimum_ttc",
        MetricValue(1.0, "s", "measured"),
        MetricValue(0.6, "s", "measured"),
        tolerance=0.1,
    )

    assert result.absolute_difference == pytest.approx(-0.4)
    assert result.percentage_difference == pytest.approx(-40)
    assert result.classification == "significant_change"

def test_metric_within_tolerance():

    result = compare_metric(
        "minimum_ttc",
        MetricValue(1.0, "s", "measured"),
        MetricValue(0.95, "s", "measured"),
        tolerance=0.1,
    )

    assert result.classification == "within_tolerance"

def test_metric_at_tolerance_boundary():

    result = compare_metric(
        "minimum_ttc",
        MetricValue(1.0, "s", "measured"),
        MetricValue(1.1, "s", "measured"),
        tolerance=0.1,
    )

    assert result.classification == "within_tolerance"

def test_zero_baseline():

    result = compare_metric(
        "speed_reduction",
        MetricValue(0.0, "km/h", "derived"),
        MetricValue(5.0, "km/h", "derived"),
        tolerance=1.0,
    )

    assert result.absolute_difference == 5.0
    assert result.percentage_difference is None

    assert result.classification == "significant_change"


def test_missing_metric():

    result = compare_metric(
        "minimum_ttc",
        MetricValue(1.0, "s", "measured"),
        MetricValue(None, "s", "unavailable"),
        tolerance=0.1,
    )

    assert result.absolute_difference is None
    assert result.percentage_difference is None

    assert result.classification == "unavailable"


def test_metric_provenance_preserved():

    result = compare_metric(
        "ttc_at_activation",
        MetricValue(2.0, "s", "measured"),
        MetricValue(1.5, "s", "estimated"),
        tolerance=0.1,
    )

    assert result.baseline_provenance == "measured"
    assert result.candidate_provenance == "estimated"

def test_incompatible_metric_units():

    with pytest.raises(ValueError, match="Incompatible units"):

        compare_metric(
            "vehicle_speed",
            MetricValue(50, "km/h", "measured"),
            MetricValue(15, "m/s", "measured"),
            tolerance=1,
        )

@pytest.mark.parametrize("tolerance", [-1, float("nan"), float("inf")])
def test_invalid_tolerance(tolerance):

    with pytest.raises(ValueError, match="Tolerance"):

        compare_metric(
            "minimum_ttc",
            MetricValue(1.0, "s", "measured"),
            MetricValue(0.5, "s", "measured"),
            tolerance=tolerance,
        )


# Testing individual test case comparisons : 7 cases

def test_complete_regression_comparison():

    baseline = make_test_result(version="v1.0", verdict=TestVerdict.PASS)
    candidate = make_test_result(version="v2.0", verdict=TestVerdict.FAIL, delayed_activation=True)
    result = compare_test_results(baseline, candidate)
    assert result.classification == "regression"

    metrics = {
        metric.metric_name: metric
        for metric in result.metric_comparisons
    }

    assert len(metrics) == 9

    activation = metrics["activation_timestamp"]

    assert activation.baseline_value == pytest.approx(0.1)
    assert activation.candidate_value == pytest.approx(0.2)

    assert activation.absolute_difference == pytest.approx(0.1)

    assert activation.classification == "significant_change"

    minimum_ttc = metrics["minimum_ttc"]

    assert minimum_ttc.absolute_difference == pytest.approx(-0.5)


def test_different_scenarios():

    baseline = make_test_result()

    candidate = make_test_result(version="v2.0", scenario_id="moving_obstacle", verdict=TestVerdict.FAIL)

    result = compare_test_results(baseline, candidate)

    assert result.classification == "not_comparable"
    assert result.metric_comparisons == []


def test_different_configurations():

    baseline = make_test_result()

    candidate = make_test_result(version="v2.0", configuration_id="config_B")

    result = compare_test_results(baseline, candidate)
    assert result.classification == "not_comparable"


def test_different_test_ids():

    baseline = make_test_result(test_id="AEB_001")

    candidate = make_test_result(version="v2.0", test_id="AEB_002")

    with pytest.raises(ValueError, match="different test IDs"):

        compare_test_results(baseline, candidate)

def test_regression_without_aeb_metrics():

    baseline = make_test_result()

    candidate = make_test_result(version="v2.0", verdict=TestVerdict.FAIL)

    candidate.metrics = []

    result = compare_test_results(baseline, candidate)

    assert result.classification == "regression"
    assert result.metric_comparisons == []
    assert result.notes


def test_custom_tolerance():

    baseline = make_test_result()

    candidate = make_test_result(version="v2.0", delayed_activation=True)
    comparisons = compare_aeb_metrics(
        baseline.metrics[0],
        candidate.metrics[0],
        tolerances={ "activation_timestamp": 0.2, }
        )

    activation = next(
        metric
        for metric in comparisons
        if metric.metric_name == "activation_timestamp"
    )

    assert activation.classification == "within_tolerance"


def test_performance_change_without_verdict_regression():

    baseline = make_test_result()

    candidate = make_test_result(version="v2.0", verdict=TestVerdict.PASS, delayed_activation=True)

    result = compare_test_results(baseline, candidate)
    assert result.classification == "unchanged"
    assert len(result.significant_changes) > 0


# Testing complete software release comparison : 5 cases

def test_release_comparison():

    baseline = [
        make_test_result(test_id="AEB_001"),
        make_test_result(test_id="AEB_002"),
        make_test_result(test_id="AEB_003", verdict=TestVerdict.FAIL),
        make_test_result(test_id="AEB_004"),
    ]

    candidate = [
        make_test_result(version="v2.0", test_id="AEB_001", verdict=TestVerdict.FAIL, delayed_activation=True),
        make_test_result(version="v2.0", test_id="AEB_002"),
        make_test_result(version="v2.0", test_id="AEB_003"),
        make_test_result(version="v2.0", test_id="AEB_005"),
    ]

    result = compare_releases(
        baseline_version="v1.0",
        candidate_version="v2.0",
        baseline_results=baseline,
        candidate_results=candidate,
    )

    assert len(result.comparisons) == 3

    assert result.regression_count == 1
    assert result.improvement_count == 1

    assert result.added_tests == ["AEB_005"]
    assert result.removed_tests == ["AEB_004"]

    assert result.regressions[0].test_id == "AEB_001"


def test_duplicate_test_ids_rejected():

    baseline = [make_test_result(), make_test_result()]

    with pytest.raises(ValueError, match="Duplicate test ID"):
        compare_releases("v1.0", "v2.0", baseline, [])


def test_incorrect_release_version():

    baseline = [ make_test_result(version="v3.0"), ]

    with pytest.raises(ValueError, match="Unexpected software version"):
        compare_releases("v1.0", "v2.0", baseline, [])


def test_empty_release_comparison():

    result = compare_releases("v1.0", "v2.0", [], [])

    assert result.comparisons == []
    assert result.regression_count == 0
    assert result.added_tests == []
    assert result.removed_tests == []


def test_same_release_rejected():

    with pytest.raises(ValueError, match="versions must be different"):
        compare_releases("v1.0", "v1.0", [], [])
