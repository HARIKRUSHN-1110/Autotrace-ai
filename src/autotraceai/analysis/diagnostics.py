# This module generates four capabilities:
#       - load timestamped diagnostic events from a CSV log
#       - correlate diagnostic events with recorded AEB events
#       - classify events occurring before, during or after AEB activity
#       - generate structured diagnostic evidence for AI agent 


import csv
import math

from dataclasses import dataclass, field
from numbers import Real
from pathlib import Path

from .events import AEBEvent
from .metrics import AEBMetrics

# this class stores an individual diagnostic observation
@dataclass
class DiagnosticEvent:

    timestamp: float
    ecu: str  # name of ecu e.g. radar, Brake
    event_code: str # for defining event code e.g. "RADAR_TIMEOUT"
    severity: str # e.g. info, warning, critical
    description: str

    def __post_init__(self):

        if (
            not isinstance(self.timestamp, Real)
            or isinstance(self.timestamp, bool)
            or not math.isfinite(self.timestamp)
        ):
            raise ValueError("Diagnostic timestamp must be finite.")

        self.severity = self.severity.strip().upper()

        if self.severity not in {"INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("Unsupported diagnostic severity.")

        for value in [self.ecu, self.event_code, self.description]:

            if not isinstance(value, str) or not value.strip():
                raise ValueError("Diagnostic metadata cannot be empty.")

# this class stores its timing relationship with an AEB event
@dataclass
class CorrelatedDiagnostic:

    diagnostic: DiagnosticEvent
    time_from_activation: float
    temporal_relationship: str

# below class collects all relevant diagnostic observations
@dataclass
class DiagnosticCorrelationResult:

    event: AEBEvent
    correlations: list[CorrelatedDiagnostic] = field(default_factory=list)
    status: str = "evaluated"
    notes: list[str] = field(default_factory=list)

    @property
    def before_activation_count(self) -> int:

        return sum(item.temporal_relationship == "before_activation" for item in self.correlations)

    @property
    def during_activation_count(self) -> int:

        return sum(item.temporal_relationship == "during_activation" for item in self.correlations)

    @property
    def after_deactivation_count(self) -> int:

        return sum(item.temporal_relationship == "after_deactivation" for item in self.correlations)

    @property
    def total_correlated(self) -> int:
        return len(self.correlations)


# multiple diagnostic events can have identical timestamps. so, should not reuse strict timestamp validation function here, because simultaneous diagnostic events are valid.
def load_diagnostic_events(
    file_path: str | Path,
) -> list[DiagnosticEvent]:

    required_columns = {"timestamp", "ecu", "event_code", "severity", "description"}

    events = []

    with open( file_path, mode="r", encoding="utf-8-sig", newline="", ) as file:

        reader = csv.DictReader(file)

        available_columns = set(reader.fieldnames or [])

        missing_columns = (required_columns - available_columns)

        if missing_columns:

            raise ValueError("Missing diagnostic columns: " f"{sorted(missing_columns)}")

        for row in reader:

            event = DiagnosticEvent(
                timestamp=float(row["timestamp"]),
                ecu=row["ecu"],
                event_code=row["event_code"],
                severity=row["severity"],
                description=row["description"],
            )

            events.append(event)

    # Unlike original measurement signals, diagnostic events do not necessarily arrive in order. Multiple ECUs may produce diagnostic messages independently. Sorting allows to reconstruct their recorded chronological sequence.

    return sorted(
        events,
        key=lambda event: event.timestamp,
    )


# Implementing the correlation function

# introducing two configurable parameters: pre_window = 0.1, post_window = 0.1,
# this means investigating diagnostic events starting 100 ms before AEB activation until 100 ms after AEB deactivation.


def correlate_diagnostic_events(
    aeb_event: AEBEvent,
    diagnostic_events: list[DiagnosticEvent],
    pre_window: float = 0.1,
    post_window: float = 0.1,
) -> DiagnosticCorrelationResult:

    # Step 1: Validating correlation windows
    for window in [pre_window, post_window]:

        if (
            not isinstance(window, Real)
            or isinstance(window, bool)
            or not math.isfinite(window)
            or window < 0
        ):
            raise ValueError("Correlation windows must be finite and non-negative.")

    result = DiagnosticCorrelationResult(event=aeb_event)

    # Step 2: Checking event completeness
    if not aeb_event.is_complete:

        result.status = "incomplete_event"

        result.notes.append("Full correlation requires observed activation and deactivation timestamps.")

        return result

    activation = aeb_event.activation_timestamp
    deactivation = aeb_event.deactivation_timestamp

    if (
        not math.isfinite(activation)
        or not math.isfinite(deactivation)
        or deactivation <= activation
    ):
        raise ValueError("Invalid AEB event timestamps.")

    # Step 3: Defining investigation window
    window_start = activation - pre_window
    window_end = deactivation + post_window

    # Step 4: Evaluate diagnostic events
    for diagnostic in sorted(
        diagnostic_events,
        key=lambda item: item.timestamp,
    ):

        timestamp = diagnostic.timestamp

        inside_window = (
            (
                timestamp >= window_start
                or math.isclose(
                    timestamp,
                    window_start,
                    rel_tol=0.0,
                    abs_tol=1e-12,
                )
            )
            and
            (
                timestamp <= window_end
                or math.isclose(
                    timestamp,
                    window_end,
                    rel_tol=0.0,
                    abs_tol=1e-12,
                )
            )
        )

        if not inside_window:
            continue

        # Step 5: Classify temporal relationship
        if timestamp < activation:

            relationship = "before_activation"

        elif timestamp <= deactivation:

            relationship = "during_activation"

        else:

            relationship = "after_deactivation"

        # Step 6: Calculate time difference like how early or how late the event occured
        time_difference = timestamp - activation

        # Step 7: Store structured evidence
        result.correlations.append(
            CorrelatedDiagnostic(
                diagnostic=diagnostic,
                time_from_activation=time_difference,
                temporal_relationship=relationship,
            )
        )

    return result

# main diagnostic analysis function and integrating with engineering metrics
def correlate_aeb_diagnostics(
    metrics: list[AEBMetrics],
    diagnostic_events: list[DiagnosticEvent],
    pre_window: float = 0.1,
    post_window: float = 0.1,
) -> list[DiagnosticCorrelationResult]:

    return [
        correlate_diagnostic_events(
            aeb_event=metric.event,
            diagnostic_events=diagnostic_events,
            pre_window=pre_window,
            post_window=post_window,
        )
        for metric in metrics
    ]
