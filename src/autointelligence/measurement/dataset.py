# this is dummy dataset created for testing only on first day to check wheather working or not.

from typing import Dict, List
import pandas as pd
from .signal import Signal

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
            raise ValueError(
                "CSV file must contain a 'timestamp' column."
            )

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

    def get_signal(self, name: str) -> Signal:
        if name not in self.signals:
            raise KeyError(
                f"Signal '{name}' not found."
            )

        return self.signals[name]

    @property
    def duration(self) -> float:
        if not self.timestamps:
            return 0.0

        return self.timestamps[-1] - self.timestamps[0]