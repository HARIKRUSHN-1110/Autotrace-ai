# AEB Functional Requirements

Source: AutoTrace AI synthetic engineering specification.
Authority: Prototype only.

## REQ-AEB-001: Activation timing

AEB activation timing should be evaluated relative to
the defined test scenario and collision risk.

Delayed activation can reduce the available braking
time and increase collision risk.

For the AutoTrace AI demonstration scenario, an
activation timestamp difference greater than 50 ms
is considered a significant investigation finding.

This tolerance is illustrative and does not represent
an official automotive safety requirement.

## REQ-AEB-002: Input validity

AEB decision-making depends on valid environmental
and vehicle-state information.

Invalid object data, outdated sensor measurements
and communication interruptions should be investigated
when abnormal activation behavior is observed.

Actual fallback behavior depends on the system design.