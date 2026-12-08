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

    "vehicle_speed": SignalThreshold( min_value=0, max_value=250, unit="km/h", ),

    "relative_distance": SignalThreshold(min_value=0, max_value=250, unit="m"),

    "ttc": SignalThreshold(min_value=0, max_value=20, unit="s"),

    "brake_pedal_position": SignalThreshold(min_value=0, max_value=100, unit="%"),

    "longitudinal_acceleration": SignalThreshold(min_value=-15, max_value=10, unit="m/s²"),
}


# Rate of change validation

# max_interval: follows the same engineering principle as earlier gap-aware interpolation. like e.g. We could mathematically calculate the average acceleration between 10 ms and 15 seconds. but it will not tell us whether there was a sudden acceleration or braking during that gap. So, If the source interval exceeds x max-interval ms, we skip rate-of-change evaluation for that interval.
@dataclass(frozen=True)
class RateOfChangeThreshold:
    min_rate: float | None = None
    max_rate: float | None = None
    unit: str = ""
    value_scale: float = 1.0  # conversion factor for source values e.g. from km/h to m/s
    max_interval: float | None = None

    def __post_init__(self):

        # Reuse existing threshold validation
        SignalThreshold(min_value=self.min_rate, max_value=self.max_rate, unit=self.unit)

        for value, name in [
            (self.value_scale, "Value scale"),
            (self.max_interval, "Maximum interval"),
        ]:

            if value is None and name == "Maximum interval":
                continue

            if (
                not isinstance(value, Real)
                or isinstance(value, bool)
                or not math.isfinite(value)
                or value <= 0
                ):

                raise ValueError( f"{name} must be finite and positive.")


AEB_RATE_THRESHOLDS = {

    "vehicle_speed": RateOfChangeThreshold(min_rate=-15.0, max_rate=10.0, unit="m/s²", value_scale=1 / 3.6, max_interval=0.03),

    "relative_distance": RateOfChangeThreshold(min_rate=-100.0, max_rate=100.0, unit="m/s", max_interval=0.03),

    "brake_pedal_position": RateOfChangeThreshold(min_rate=-1000.0, max_rate=1000.0, unit="percentage points/s", max_interval=0.03),

    "longitudinal_acceleration": RateOfChangeThreshold(min_rate=-100.0, max_rate=100.0, unit="m/s³", max_interval=0.03)
}


# noise and spike thresholds

@dataclass(frozen=True)
class NoiseThreshold:
    noise_threshold: float
    spike_threshold: float
    max_interval: float = 0.03
    unit: str = ""

    def __post_init__(self):

        for value in [
            self.noise_threshold,
            self.spike_threshold,
            self.max_interval,
        ]:

            if (
                not isinstance(value, Real)
                or isinstance(value, bool)
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError( "Thresholds must be finite and positive." )

        if self.spike_threshold <= self.noise_threshold:
            raise ValueError( "Spike threshold must exceed noise threshold." )


# initial AEB noise threshold configuration

AEB_NOISE_THRESHOLDS = {

    "vehicle_speed": NoiseThreshold( noise_threshold=0.5, spike_threshold=5.0, max_interval=0.03, unit="km/h", ),

    "relative_distance": NoiseThreshold( noise_threshold=0.2, spike_threshold=2.0, max_interval=0.03, unit="m", ),
}