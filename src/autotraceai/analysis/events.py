# AEB event detection

import math
from dataclasses import dataclass
from autotraceai.measurement.signal import Signal
from autotraceai.measurement.validation import validate_timestamps


@dataclass
class AEBEvent:
    first_on_timestamp: float
    last_on_timestamp: float

    activation_timestamp: float | None = None
    deactivation_timestamp: float | None = None

    last_off_before_activation: float | None = None

    @property
    def is_complete(self) -> bool:

        return (self.activation_timestamp is not None and self.deactivation_timestamp is not None)
    @property
    def active_duration(self) -> float | None:

        if not self.is_complete:
            return None

        return (self.deactivation_timestamp - self.activation_timestamp)

def detect_aeb_events(
    signal: Signal,
    max_state_gap: float = 0.1, # allowed gap to conclude the state of AEB
) -> list[AEBEvent]:

    validate_timestamps(signal.timestamps)

    if len(signal.timestamps) != len(signal.values):
        raise ValueError("Signal timestamps and values must have equal length.")

    if (
        isinstance(max_state_gap, bool)
        or not math.isfinite(max_state_gap)
        or max_state_gap <= 0
    ):
        raise ValueError("Maximum state gap must be finite and positive.")

    events: list[AEBEvent] = [] # variable 'events' will only contain objects of the AEBEvent class

    current_event = None
    previous_state = None
    previous_timestamp = None

    for timestamp, value in zip(signal.timestamps, signal.values):

        # Step 1: Normalize supported state values
        if isinstance(value, str):

            state = value.strip().upper()

            if state not in {"ON", "OFF"}:
                state = None

        else:
            state = None

        # Step 2: Detect large sampling gaps
        gap_detected = (
            previous_timestamp is not None
            and timestamp - previous_timestamp > max_state_gap
            and not math.isclose(
                timestamp - previous_timestamp,
                max_state_gap,
                rel_tol=1e-9,
                abs_tol=0.0,
            )
        )

        # Step 3: Interrupt uncertain events
        if gap_detected or state is None:

            if current_event is not None:
                events.append(current_event)
                current_event = None

            previous_state = None

        # Step 4: Process active state, in starting current_event must be None then track current_event and record all related timestamps
        if state == "ON":

            if current_event is None:

                activation_timestamp = None
                last_off_timestamp = None

                if previous_state == "OFF":
                    activation_timestamp = timestamp
                    last_off_timestamp = previous_timestamp
                
                # creating object of AEBEvent to store first_on and last_on_timestamp, and later updating individual attributes of that object
                current_event = AEBEvent(
                    first_on_timestamp=timestamp,
                    last_on_timestamp=timestamp,
                    activation_timestamp=activation_timestamp,
                    last_off_before_activation=last_off_timestamp,
                )

            else:

                current_event.last_on_timestamp = timestamp

        # Step 5: Process deactivation : modifying the existing object rather than creating a new one
        elif state == "OFF":

            if current_event is not None:

                current_event.deactivation_timestamp = timestamp

                events.append(current_event)

                current_event = None

        previous_state = state
        previous_timestamp = timestamp

    # Step 6: Preserve unfinished events
    if current_event is not None:
        events.append(current_event)

    return events
