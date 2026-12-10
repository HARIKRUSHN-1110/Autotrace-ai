import pytest

from autotraceai.measurement.signal import Signal
from autotraceai.analysis.events import detect_aeb_events


def make_aeb_signal(values):

    return Signal(
        name="aeb_state",
        timestamps=[
            index * 0.01
            for index in range(len(values))
        ],
        values=values,
    )


def test_complete_aeb_event():

    signal = make_aeb_signal(["OFF", "ON", "ON", "OFF"])

    events = detect_aeb_events(signal)

    assert len(events) == 1

    event = events[0]

    assert event.activation_timestamp == pytest.approx(0.01)
    assert event.deactivation_timestamp == pytest.approx(0.03)
    assert event.active_duration == pytest.approx(0.02)

    assert event.last_off_before_activation == 0.0
    assert event.is_complete


def test_no_aeb_activation():

    signal = make_aeb_signal(["OFF", "OFF", "OFF"])

    assert detect_aeb_events(signal) == []


def test_multiple_aeb_events():

    signal = make_aeb_signal(["OFF", "ON", "OFF", "ON", "OFF"])
    events = detect_aeb_events(signal)

    assert len(events) == 2

    assert events[0].activation_timestamp == pytest.approx(0.01)
    assert events[1].activation_timestamp == pytest.approx(0.03)

    assert all(event.is_complete for event in events)


def test_recording_starts_active():

    signal = make_aeb_signal(["ON", "ON", "OFF"])

    event = detect_aeb_events(signal)[0]

    assert event.activation_timestamp is None
    assert event.first_on_timestamp == 0.0
    assert event.deactivation_timestamp == pytest.approx(0.02)
    assert event.active_duration is None
    assert not event.is_complete


def test_recording_ends_active():

    signal = make_aeb_signal(["OFF", "ON", "ON"])

    event = detect_aeb_events(signal)[0]

    assert event.activation_timestamp == pytest.approx(0.01)
    assert event.deactivation_timestamp is None
    assert event.last_on_timestamp == pytest.approx(0.02)
    assert event.active_duration is None
    assert not event.is_complete


def test_missing_state_interrupts_event():

    signal = make_aeb_signal(["OFF", "ON", None, "ON", "OFF"])

    events = detect_aeb_events(signal)

    assert len(events) == 2

    assert events[0].deactivation_timestamp is None
    assert events[1].activation_timestamp is None

    assert not events[0].is_complete
    assert not events[1].is_complete


def test_excessive_state_gap():

    signal = Signal(
        name="aeb_state",
        timestamps=[0.0, 0.01, 15.0, 15.01],
        values=["OFF", "ON", "ON", "OFF"],
    )

    events = detect_aeb_events(signal, max_state_gap=0.1)

    assert len(events) == 2
    assert all(not event.is_complete for event in events )


def test_empty_aeb_signal():

    signal = make_aeb_signal([])

    assert detect_aeb_events(signal) == []
