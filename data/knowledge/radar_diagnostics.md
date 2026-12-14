# Radar and Object Detection Diagnostics

Source: AutoTrace AI synthetic diagnostic guide.

## RADAR_TIMEOUT

RADAR_TIMEOUT represents a missing or delayed radar
object message in the synthetic AutoTrace AI diagnostic log.

Possible investigation areas include communication
latency, missing CAN messages, ECU processing delays
and radar availability.

Recommended checks include radar message timestamps,
message cycle times and object-data validity signals.

## OBJECT_INVALID

OBJECT_INVALID indicates that environmental object data
has been marked invalid in the demonstration system.

Possible explanations include stale measurements,
sensor limitations or inconsistent object tracking.

If invalid object data occurs before recorded AEB
activation, investigate whether the AEB decision
logic received valid and timely environmental information.

Temporal proximity alone does not prove causation.