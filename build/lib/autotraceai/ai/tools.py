import json

from dataclasses import dataclass, asdict
from typing import Literal
from langchain_core.tools import tool

from autotraceai.measurement.dataset import MeasurementDataset
from autotraceai.measurement.quality import validate_signal_range
from autotraceai.measurement.thresholds import AEB_SIGNAL_THRESHOLDS
from autotraceai.analysis.metrics import extract_aeb_metrics
from autotraceai.analysis.test_result import TestResult, TestVerdict
from autotraceai.analysis.regression import compare_releases
from autotraceai.analysis.diagnostics import DiagnosticEvent, correlate_aeb_diagnostics
from autotraceai.rag.retriever import EngineeringRetriever

# Input container
# existing TestResult contains extracted engineering metrics, but it does not contain the original measurement dataset or diagnostic log. InvestigationRun provides all the necessary inputs for tools.
@dataclass
class InvestigationRun:

    dataset: MeasurementDataset
    test_id: str
    scenario_id: str
    software_version: str
    configuration_id: str
    verdict: TestVerdict
    diagnostics: list[DiagnosticEvent] | None = None

    def to_test_result(self) -> TestResult:

        return TestResult(
            test_id=self.test_id,
            scenario_id=self.scenario_id,
            software_version=self.software_version,
            configuration_id=self.configuration_id,
            verdict=self.verdict,
            metrics=extract_aeb_metrics(self.dataset),
        )

def serialize_evidence(data) -> str:

    return json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False,
    )



# Implementing the tools factory
# The below five tools will be defined inside a factory function, so they can access the already loaded datasets and retriever

def build_engineering_tools(
    baseline: InvestigationRun,
    candidate: InvestigationRun,
    retriever: EngineeringRetriever,
):

    runs = {
        "baseline": baseline,
        "candidate": candidate,
    }
   
    # langchain Literal validation -> 'release' is expected to contain one of two strings : either Baseline or candidate, nothing else
    # It returns the entire candidate InvestigationRun object. We can then access like:
    #                   - run.dataset, run.software_version, run.diagnostics, run.verdict
    def get_run(release: Literal["baseline", "candidate"]) -> InvestigationRun:
        return runs[release]
    
    # Tool 1 : measurement quality analysis
    # this tool initially allows physical range validation only, can be later extended to include existing sampling, noise and rate of change analysis if the agent requires those capabilities
    @tool
    def analyze_measurement(release: Literal["baseline", "candidate"]) -> str:
        
        """Check configured physical signal ranges for the
        selected release. Return measurement quality evidence
        and report which signals could not be evaluated."""

        run = get_run(release)

        results = []
        skipped_signals = []

        for name, threshold in AEB_SIGNAL_THRESHOLDS.items():

            if name not in run.dataset.signal_names:

                skipped_signals.append(name)
                continue

            signal = run.dataset.get_signal(name)

            if signal.unit and signal.unit != threshold.unit:

                skipped_signals.append(name)
                continue

            quality = validate_signal_range(signal, threshold)

            results.append(asdict(quality))

        return serialize_evidence({
            "release": release,
            "software_version": run.software_version,
            "analysis_type": "physical_range_validation",
            "signal_results": results,
            "skipped_signals": skipped_signals,
        })
    
    # Tool 2 : Engineering metrics extraction
    # if this tool is called then existing metric extraction engine will internally detect AEB events and perform any necessary local interpolation
    @tool
    def extract_engineering_metrics(release: Literal["baseline", "candidate"]) -> str:
        
        """Extract AEB activation timing, active duration,
        TTC, vehicle speed reduction and acceleration
        from the selected software release."""

        run = get_run(release)

        metrics = extract_aeb_metrics(run.dataset)

        return serialize_evidence({
            "release": release,
            "software_version": run.software_version,
            "test_id": run.test_id,
            "event_count": len(metrics),
            "events": [asdict(metric) for metric in metrics],
        })
    
    # Tool 3 : Software release comparison
    # this tool does not require arguments. The baseline and candidate datasets have already been given when creating tool factory function. The LLM only needs to decide if release comparison is required or not.
    @tool
    def compare_software_releases() -> str:

        """Compare baseline and candidate software releases.
        Detect functional verdict regressions and significant
        AEB engineering metric differences. Use this tool
        for cross-release failure investigations."""

        report = compare_releases(
            baseline_version=baseline.software_version,
            candidate_version=candidate.software_version,
            baseline_results=[baseline.to_test_result()],
            candidate_results=[candidate.to_test_result()],
        )

        evidence = asdict(report)

        evidence["regression_count"] = report.regression_count

        evidence["improvement_count"] = report.improvement_count

        evidence["significant_change_count"] = sum(len(comparison.significant_changes)
            for comparison in report.comparisons
        )

        return serialize_evidence(evidence)
    
    # Tool 4 : Diagnostic event correlation
    # an unavailable diagnostic log is not the same as a diagnostic log containing zero events, this difference is crucial so the LLM does not incorrectly claim that no faults occurred
    @tool
    def correlate_diagnostics(release: Literal["baseline", "candidate"]) -> str:
        
        """Correlate recorded diagnostic events with AEB
        activation and deactivation. Identify diagnostic
        events before, during and after AEB activity.
        Temporal correlation does not establish causation."""

        run = get_run(release)

        if run.diagnostics is None:

            return serialize_evidence({
                "release": release,
                "status": "diagnostic_log_unavailable",
                "correlations": [],
            })

        metrics = extract_aeb_metrics(run.dataset)

        results = correlate_aeb_diagnostics(
            metrics=metrics,
            diagnostic_events=run.diagnostics,
            pre_window=0.1,
            post_window=0.1,
        )

        return serialize_evidence({
            "release": release,
            "status": (
                "evaluated"
                if results
                else "no_aeb_events_detected"
            ),
            "recorded_diagnostic_count": len(run.diagnostics),
            "aeb_events": [asdict(result) for result in results],
        })
    

    # Tool 5 : Engineering knowledge retrieval
    @tool
    def search_engineering_knowledge(query: str, top_k: int = 3) -> str:

        """Search the engineering knowledge base for relevant
        AEB requirements, diagnostic explanations, engineering
        guidance and troubleshooting information. Results are
        prototype knowledge, not certified OEM requirements."""

        if not 1 <= top_k <= 5:

            raise ValueError("top_k must be between 1 and 5.")

        documents = retriever.retrieve( query=query, top_k=top_k, )
        return serialize_evidence({
            "query": query,
            "source_authority": "AutoTrace AI prototype knowledge",
            "retrieved_chunks": [asdict(document) for document in documents],
        })
    
    # return all tools
    return [
        analyze_measurement,
        extract_engineering_metrics,
        compare_software_releases,
        correlate_diagnostics,
        search_engineering_knowledge,
    ]