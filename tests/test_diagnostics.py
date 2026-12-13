# this file includes 20 test cases for diagnostics events
import pytest
from autotraceai.analysis.events import AEBEvent
from autotraceai.analysis.diagnostics import DiagnosticEvent, load_diagnostic_events, correlate_diagnostic_events

@pytest.fixture
def aeb_event():

    return AEBEvent(
        first_on_timestamp=0.2,
        last_on_timestamp=0.3,
        activation_timestamp=0.2,
        deactivation_timestamp=0.4,
        last_off_before_activation=0.1,
    )


def make_diagnostic(timestamp):

    return DiagnosticEvent(
        timestamp=timestamp,
        ecu="RADAR",
        event_code="RADAR_TIMEOUT",
        severity="ERROR",
        description="Radar communication timeout",
    )


def test_diagnostic_before_activation(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.12)])

    assert result.total_correlated == 1

    item = result.correlations[0]

    assert item.temporal_relationship == "before_activation"
    assert item.time_from_activation == pytest.approx(-0.08)


def test_diagnostic_during_activation(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.25)])
    assert result.during_activation_count == 1

    assert result.correlations[0].time_from_activation == (pytest.approx(0.05))


def test_diagnostic_after_deactivation(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.45)])

    assert result.after_deactivation_count == 1


def test_events_outside_window(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.02), make_diagnostic(0.80), ])
    assert result.total_correlated == 0
    assert result.status == "evaluated"


def test_multiple_diagnostic_events(aeb_event):

    diagnostics = [make_diagnostic(0.12), make_diagnostic(0.16), make_diagnostic(0.25), make_diagnostic(0.45)]

    result = correlate_diagnostic_events(aeb_event, diagnostics)

    assert result.total_correlated == 4
    assert result.before_activation_count == 2
    assert result.during_activation_count == 1
    assert result.after_deactivation_count == 1


def test_correlation_window_boundaries(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.1), make_diagnostic(0.5)], pre_window=0.1, post_window=0.1)

    assert result.total_correlated == 2


def test_exact_activation_and_deactivation(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.2), make_diagnostic(0.4)])
    assert result.during_activation_count == 2


def test_incomplete_aeb_event(aeb_event):

    aeb_event.deactivation_timestamp = None

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.12)])
    assert result.status == "incomplete_event"

    assert result.correlations == []
    assert result.notes


def test_empty_diagnostic_log(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [])
    assert result.total_correlated == 0


def test_custom_correlation_window(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.02)], pre_window=0.2)

    assert result.before_activation_count == 1


@pytest.mark.parametrize("window", [-0.1, float("nan"), float("inf")])
def test_invalid_correlation_window(aeb_event, window):

    with pytest.raises(ValueError, match="Correlation windows"):

        correlate_diagnostic_events(aeb_event, [], pre_window=window)

def test_simultaneous_diagnostic_events(aeb_event):

    result = correlate_diagnostic_events(aeb_event, [make_diagnostic(0.15), make_diagnostic(0.15)])

    assert result.total_correlated == 2


def test_original_diagnostics_preserved(aeb_event):

    diagnostics = [make_diagnostic(0.25), make_diagnostic(0.12)]

    original_order = diagnostics.copy()

    result = correlate_diagnostic_events(aeb_event, diagnostics)
    assert diagnostics == original_order

    assert result.correlations[0].diagnostic.timestamp == 0.12


# diagnostic loader tests

def test_load_diagnostic_csv(tmp_path):

    path = tmp_path / "diagnostics.csv"

    path.write_text(
        "timestamp,ecu,event_code,severity,description\n"
        "0.25,ESP,BRAKE_WARNING,WARNING,Brake warning\n"
        "0.12,RADAR,RADAR_TIMEOUT,ERROR,Radar timeout\n",
        encoding="utf-8",
    )

    events = load_diagnostic_events(path)

    assert len(events) == 2
    assert events[0].timestamp == 0.12
    assert events[0].ecu == "RADAR"
    assert events[0].severity == "ERROR"


def test_missing_diagnostic_columns(tmp_path):

    path = tmp_path / "invalid.csv"

    path.write_text("timestamp,ecu\n" "0.1,RADAR\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Missing diagnostic columns"):
        load_diagnostic_events(path)


def test_missing_diagnostic_file(tmp_path):

    with pytest.raises(FileNotFoundError):

        load_diagnostic_events(tmp_path / "missing.csv")


def test_invalid_diagnostic_timestamp():

    with pytest.raises(ValueError, match="timestamp must be finite"):

        make_diagnostic(float("nan"))


def test_invalid_diagnostic_severity():

    with pytest.raises(ValueError, match="Unsupported diagnostic severity"):
        DiagnosticEvent(
            timestamp=0.12,
            ecu="RADAR",
            event_code="TIMEOUT",
            severity="UNKNOWN",
            description="Radar timeout",
        )
