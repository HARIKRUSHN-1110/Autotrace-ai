# this module contains regression testing across three result classes:
# 1. Metrics comparisions
# 2. Tests comparisions
# 3. Software release comparision
import math

from dataclasses import dataclass, field
from numbers import Real

from .test_result import TestResult, TestVerdict
from .metrics import AEBMetrics, MetricValue

# need metric tolerances because For example, AEB activation might occur at 1.000 seconds in one execution and 1.005 seconds in another execution. A difference of 5 ms might not be significant for a particular test specification
DEFAULT_METRIC_TOLERANCES = {
    "activation_timestamp": 0.05,
    "deactivation_timestamp": 0.05,
    "active_duration": 0.10,
    "ttc_at_activation": 0.10,
    "minimum_ttc": 0.10,
    "speed_at_activation": 1.0,
    "speed_at_deactivation": 1.0,
    "speed_reduction": 1.0,
    "average_acceleration": 0.5,
}


@dataclass
class MetricComparison:

    metric_name: str
    unit: str

    baseline_value: float | None
    candidate_value: float | None

    absolute_difference: float | None
    percentage_difference: float | None

    tolerance: float

    baseline_provenance: str
    candidate_provenance: str

    classification: str


@dataclass
class TestComparison:

    test_id: str

    baseline_version: str
    candidate_version: str

    baseline_verdict: str
    candidate_verdict: str

    classification: str

    metric_comparisons: list[MetricComparison] = field( default_factory=list)

    notes: list[str] = field(default_factory=list)

    @property
    def significant_changes(self) -> list[MetricComparison]:

        return [
            metric
            for metric in self.metric_comparisons
            if metric.classification == "significant_change"
        ]


@dataclass
class ReleaseComparison:

    baseline_version: str
    candidate_version: str

    comparisons: list[TestComparison]

    added_tests: list[str]
    removed_tests: list[str]

    @property
    def regressions(self) -> list[TestComparison]:

        return [
            result
            for result in self.comparisons
            if result.classification == "regression"
        ]

    @property
    def regression_count(self) -> int:

        return len(self.regressions)

    @property
    def improvement_count(self) -> int:

        return sum(result.classification == "improvement" for result in self.comparisons)


# basic verdict regression detection algorithm
def classify_verdict_transition(
    baseline: TestVerdict,
    candidate: TestVerdict,
) -> str:

    baseline = TestVerdict(baseline)
    candidate = TestVerdict(candidate)

    comparable_verdicts = {TestVerdict.PASS, TestVerdict.FAIL}

    if (baseline not in comparable_verdicts or candidate not in comparable_verdicts):
        return "inconclusive"

    if (baseline == TestVerdict.PASS and candidate == TestVerdict.FAIL):
        return "regression"

    if (baseline == TestVerdict.FAIL and candidate == TestVerdict.PASS):
        return "improvement"

    return "unchanged"


# individul metrics comparision
# 'MetricValue' class comes from metrics.py file, consisting of its value, unit and provanance, so can directly access respective values in both baseline and candidate dataset versions
def compare_metric(
    metric_name: str,
    baseline: MetricValue,
    candidate: MetricValue,
    tolerance: float,
) -> MetricComparison:

    if (
        not isinstance(tolerance, Real)
        or isinstance(tolerance, bool)
        or not math.isfinite(tolerance)
        or tolerance < 0
    ):
        raise ValueError("Tolerance must be finite and non-negative.")

    if baseline.unit != candidate.unit:

        raise ValueError(f"Incompatible units for '{metric_name}'.")

    baseline_value = baseline.value
    candidate_value = candidate.value

    difference = None
    percentage_difference = None

    classification = "unavailable"

    # Check that both measurements are usable
    usable = all(
        isinstance(metric.value, Real)
        and not isinstance(metric.value, bool)
        and math.isfinite(metric.value)
        and metric.provenance != "unavailable"
        for metric in [baseline, candidate]
    )

    if usable:

        difference = candidate_value - baseline_value

        if baseline_value != 0:

            percentage_difference = (difference / abs(baseline_value)) * 100

        # A change exactly at the tolerance is accepted
        exceeds_tolerance = (
            abs(difference) > tolerance
            and not math.isclose(
                abs(difference),
                tolerance,
                rel_tol=1e-9,
                abs_tol=1e-12,
            )
        )

        classification = (
            "significant_change"
            if exceeds_tolerance
            else "within_tolerance"
        )

    return MetricComparison(
        metric_name=metric_name,
        unit=baseline.unit,

        baseline_value=baseline_value,
        candidate_value=candidate_value,

        absolute_difference=difference,
        percentage_difference=percentage_difference,

        tolerance=tolerance,

        baseline_provenance=baseline.provenance,
        candidate_provenance=candidate.provenance,

        classification=classification,
    )


# Compare all AEB engineering metrics
# 'AEBMetrics' class is called from metrics.py file where it returns AEB-event and all other AEB values like minimum ttc, speed, acceleration, activation-deactivation timestamps and all etc. which consist of MetricValue class. 
def compare_aeb_metrics(
    baseline: AEBMetrics,
    candidate: AEBMetrics,
    tolerances: dict[str, float] | None = None,
) -> list[MetricComparison]:

    effective_tolerances = {**DEFAULT_METRIC_TOLERANCES}

    if tolerances is not None:

        unknown_metrics = (set(tolerances) - set(DEFAULT_METRIC_TOLERANCES))

        if unknown_metrics:

            raise ValueError(f"Unknown metrics: {sorted(unknown_metrics)}")

        effective_tolerances.update(tolerances)

    comparisons = []

    # since metric names are defined in the tolerance dictionary, can be simply iterated through them and reuse compare_metric()
    for name, tolerance in effective_tolerances.items():

        # Event timestamps are stored inside AEBEvent
        # getattr() : using this python function to avoid manually writing nine different metric comparison statements
        # e.g. name = "minimum_ttc"
        #      value = getattr(baseline, name) ->  value = baseline.minimum_ttc

        if name in {"activation_timestamp", "deactivation_timestamp"}:

            baseline_timestamp = getattr(baseline.event, name)

            candidate_timestamp = getattr(candidate.event, name)

            baseline_metric = MetricValue(
                value=baseline_timestamp,
                unit="s",
                provenance=(
                    "measured"
                    if baseline_timestamp is not None
                    else "unavailable"
                ),
            )

            candidate_metric = MetricValue(
                value=candidate_timestamp,
                unit="s",
                provenance=(
                    "measured"
                    if candidate_timestamp is not None
                    else "unavailable"
                ),
            )

        # Other metrics are already MetricValue objects
        else:

            baseline_metric = getattr(baseline, name)
            candidate_metric = getattr(candidate, name)

        comparison = compare_metric(
            metric_name=name,
            baseline=baseline_metric,
            candidate=candidate_metric,
            tolerance=tolerance,
        )

        comparisons.append(comparison)

    return comparisons


# Implementing individual test comparison
def compare_test_results(
    baseline: TestResult,
    candidate: TestResult,
    tolerances: dict[str, float] | None = None,
) -> TestComparison:

    if baseline.test_id != candidate.test_id:

        raise ValueError("Cannot compare different test IDs.")

    result = TestComparison(
        test_id=baseline.test_id,

        baseline_version=baseline.software_version,
        candidate_version=candidate.software_version,

        baseline_verdict=baseline.verdict.value,
        candidate_verdict=candidate.verdict.value,

        classification="inconclusive",
    )

    # Step 1: Verify comparable scenarios
    if baseline.scenario_id != candidate.scenario_id:

        result.classification = "not_comparable"
        result.notes.append("Different test scenarios.")

        return result

    # Step 2: Verify comparable configurations
    if (baseline.configuration_id != candidate.configuration_id):
        result.classification = "not_comparable"
        result.notes.append("Different test configurations.")

        return result

    # Step 3: Compare test verdicts
    result.classification = classify_verdict_transition(baseline.verdict, candidate.verdict)

    if result.classification == "inconclusive":

        result.notes.append("Functional verdict comparison is inconclusive.")
        return result

    # Step 4: Check available AEB events
    # but why? : Suppose the baseline recording contains one AEB activation, while the candidate recording contains three. We cannot simply compare the first event from each recording and assume they correspond to the same physical situation.For the initial implementation, only compare metrics when each recording contains exactly one event. Otherwise, preserve the verdict comparison and report that event matching is unavailable.also can be extended this later if a real use case requires multiple event matching.

    if (len(baseline.metrics) != 1 or len(candidate.metrics) != 1):

        result.notes.append("Metric comparison requires exactly one AEB event in each recording.")

        return result

    # Step 5: Compare engineering metrics
    baseline_metrics = baseline.metrics[0]
    candidate_metrics = candidate.metrics[0]

    if (not baseline_metrics.event.is_complete or not candidate_metrics.event.is_complete):
        result.notes.append("One or both AEB events are incomplete.")

    result.metric_comparisons = compare_aeb_metrics(
        baseline=baseline_metrics,
        candidate=candidate_metrics,
        tolerances=tolerances,
    )

    return result


# Implementing software release comparison that normally contain many test cases, not just one. and algorithm must identify matching, added and removed test cases


def index_test_results(
    results: list[TestResult],
    expected_version: str,
) -> dict[str, TestResult]:

    indexed_results = {}

    for result in results:

        if result.software_version != expected_version:

            raise ValueError(
                f"Unexpected software version "
                f"'{result.software_version}'."
            )

        if result.test_id in indexed_results:

            raise ValueError(
                f"Duplicate test ID: '{result.test_id}'."
            )

        indexed_results[result.test_id] = result

    return indexed_results


def compare_releases(
    baseline_version: str,
    candidate_version: str,

    baseline_results: list[TestResult],
    candidate_results: list[TestResult],

    tolerances: dict[str, float] | None = None,
) -> ReleaseComparison:

    if baseline_version == candidate_version:

        raise ValueError("Software release versions must be different.")
    
    # Step 1: Index results using test IDs
    baseline_index = index_test_results(baseline_results, baseline_version)
    candidate_index = index_test_results(candidate_results, candidate_version)

    baseline_ids = set(baseline_index)
    candidate_ids = set(candidate_index)

    # Step 2: Find common test cases
    common_ids = baseline_ids & candidate_ids

    # Step 3: Identify added and removed tests
    added_tests = sorted(candidate_ids - baseline_ids)

    removed_tests = sorted(baseline_ids - candidate_ids)

    comparisons = []

    # Step 4: Compare corresponding test results
    # Using dictionaries indexed by test IDs so that do not need nested loops to find corresponding test results
    for test_id in sorted(common_ids):

        comparison = compare_test_results(
            baseline=baseline_index[test_id],
            candidate=candidate_index[test_id],
            tolerances=tolerances,
        )

        comparisons.append(comparison)

    # Step 5: Return structured release evidence
    return ReleaseComparison(
        baseline_version=baseline_version,
        candidate_version=candidate_version,
        comparisons=comparisons,
        added_tests=added_tests,
        removed_tests=removed_tests,
    )
