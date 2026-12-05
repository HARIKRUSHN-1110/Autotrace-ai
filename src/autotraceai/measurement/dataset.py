# this is dataset created for testing only on first day to check wheather working or not.

from typing import Dict, List, Sequence
import pandas as pd
from .signal import Signal
from .synchronization import SynchronizationResult, synchronize_signals

# the important part is that pandas read csv into a DataFrame and then the below loop goes through timestamps(which is not a signal) and diffrent signals like vehicle_speed, relative_distance, ttc, aeb_state
# then this class will be called in test_measurement_dataset.py file for asserting/testing 
class MeasurementDataset:
    def __init__(
        self,
        timestamps: List[float],
        signals: Dict[str, Signal],
    ):
        self.timestamps = timestamps
        self.signals = signals

    @classmethod
    def from_csv(cls, file_path: str):
        dataframe = pd.read_csv(file_path, comment="#")

        if "timestamp" not in dataframe.columns:
            raise ValueError("CSV file must contain a 'timestamp' column.")

        timestamps = dataframe["timestamp"].tolist()

        signals = {}

        for column in dataframe.columns:
            if column == "timestamp":
                continue

            signal = Signal(
                name=column,
                timestamps=timestamps,
                values=dataframe[column].tolist(),
            )

            signals[column] = signal

        return cls(
            timestamps=timestamps,
            signals=signals,
        )

    @property
    def signal_names(self) -> List[str]:
        return list(self.signals.keys())

    # if the dataset does not contain engine_temperature, get_signal() method raises a KeyError.
    def get_signal(self, name: str) -> Signal:
        if name not in self.signals:
            raise KeyError(f"Signal '{name}' not found.")

        return self.signals[name]

    @property
    def duration(self) -> float:
        if not self.timestamps:
            return 0.0

        return self.timestamps[-1] - self.timestamps[0]
    

    # returning a separate result object preserves original dataset and avoids losing measurement provenance.
    def synchronize(
        self,
        target_frequency: float,
        signal_names: Sequence[str] | None = None,
        max_interpolation_gap: float | None = None,
        max_hold_duration: float | None = None,
    ) -> SynchronizationResult:

        if signal_names is None:
            selected_signals = list(self.signals.values())

        else:
            selected_signals = [self.get_signal(name) for name in signal_names]

        return synchronize_signals(
            signals=selected_signals,
            target_frequency=target_frequency,
            max_interpolation_gap=max_interpolation_gap,
            max_hold_duration=max_hold_duration,
        )
