# AEB Braking Performance

Source: AutoTrace AI engineering knowledge notes.

## Speed Reduction

Speed reduction is calculated as vehicle speed at
recorded AEB activation minus vehicle speed at recorded
deactivation.

Lower speed reduction can indicate changed intervention
behavior when test conditions are comparable.

## Average Acceleration

Average acceleration is calculated from the net vehicle
speed change divided by the recorded event duration.

Vehicle speed must be converted from km/h to m/s before
calculating acceleration in m/s².

Average acceleration does not describe peak deceleration
or the complete braking profile.

## BRAKE_WARNING

BRAKE_WARNING is a synthetic diagnostic event indicating
a possible brake-response abnormality.

Investigate brake requests, actuator response and actual
longitudinal acceleration before concluding that a brake
system malfunction occurred.