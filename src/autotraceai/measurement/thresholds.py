# store the engineering threshold configuration.

import math
from dataclasses import dataclass
from numbers import Real

# Both optional minimum and maximum thresholds are defined because not every engineering signal requires both limits
# by default "frozen=True" because this makes the threshold configuration immutable after creation. And python will raise a FrozenInstanceError which will prevent accidental modification
@dataclass(frozen=True)
class SignalThreshold:
    min_value: float | None = None
    max_value: float | None = None
    unit: str = ""

    def __post_init__(self):

        if self.min_value is None and self.max_value is None:
            raise ValueError("At least one threshold must be specified.")

        for limit in [self.min_value, self.max_value]:

            if limit is not None and (
                not isinstance(limit, Real)
                or isinstance(limit, bool)
                or not math.isfinite(limit)
            ):
                raise ValueError("Threshold must be finite and numeric.")
            
        if (
            self.min_value is not None
            and self.max_value is not None
            and self.min_value > self.max_value
        ):
            raise ValueError("Minimum threshold cannot exceed maximum threshold.")

# initial engineering limits are stored centrally
AEB_SIGNAL_THRESHOLDS = {
    "vehicle_speed": SignalThreshold(
        min_value=0,
        max_value=250,
        unit="km/h",
    ),

    "relative_distance": SignalThreshold(min_value=0, max_value=250, unit="m"),

    "ttc": SignalThreshold(min_value=0, max_value=20, unit="s"),

    "brake_pedal_position": SignalThreshold(min_value=0, max_value=100, unit="%"),

    "longitudinal_acceleration": SignalThreshold(min_value=-15, max_value=10, unit="m/s²"),
}
