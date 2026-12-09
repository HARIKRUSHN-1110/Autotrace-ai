from dataclasses import dataclass
from typing import List, Union
from .validation import validate_timestamps
import pytest
# because in automotive measurement data, not every signal contains numerical values.
# None: because an unavailable measurement is not equivalent to zero.
SignalValue = Union[float, int, str, bool, None]

@dataclass
class Signal:
    name: str
    timestamps: List[float]
    values: List[SignalValue]
    unit : str = "" # km/h or m/s

    def __post_init__(self):
        if len(self.timestamps) != len(self.values):
            raise ValueError(
                f"Signal '{self.name}' has "
                f"{len(self.timestamps)} timestamps but "
                f"{len(self.values)} values."
            )
        validate_timestamps(self.timestamps)

# isinstance(): checks whether a particular value is an integer or a floating-point number.
# all(): returns True only when every element satisfies the given condition.
# bool(self.values): prevents empty signal from being classified as numeric.
    @property
    def is_numeric(self) -> bool:
        return bool(self.values) and all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            for value in self.values
        )
    
    def test_signal_with_duplicate_timestamps():
        with pytest.raises(ValueError, match="Duplicate"):
            Signal(
                name="vehicle_speed",
                timestamps=[0.0, 0.1, 0.1],
                values=[50.2, 50.3, 50.4])

    def test_signal_with_non_monotonic_timestamps():
        with pytest.raises(ValueError, match="Non-monotonic"):
            Signal(
                name="ttc",
                timestamps=[0.0, 0.2, 0.1],
                values=[3.2, 3.1, 3.0])
