# this is dataset created for testing only on first day to check wheather working or not.

from typing import Dict, List, Sequence
import pandas as pd
from .signal import Signal
from .synchronization import SynchronizationResult, synchronize_signals
from pathlib import Path
from asammdf import MDF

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
    

    @classmethod
    def from_mdf(
        cls,
        file_path: str | Path,
        signal_names: Sequence[str],
    ) -> "MeasurementDataset":

        path = Path(file_path)

        # Step 1: Validate file
        if not path.is_file():
            raise FileNotFoundError(f"Measurement file not found: {path}")

        if path.suffix.lower() not in {".mdf", ".mf4"}:
            raise ValueError("Expected an MDF or MF4 measurement file.")

        # Step 2: Validate signal selection
        if not signal_names:
            raise ValueError("At least one signal must be selected.")
        if len(signal_names) != len(set(signal_names)):
            raise ValueError("Duplicate signal names are not allowed.")
        signals: dict[str, Signal] = {}

        # Step 3: Open measurement file
        with MDF(path) as measurement:

            for name in signal_names:

                occurrences = measurement.whereis(name)

                if not occurrences:
                    raise KeyError(f"Signal '{name}' not found.")

                if len(occurrences) > 1:
                    raise ValueError(f"Signal '{name}' is ambiguous.")

                group, channel = occurrences[0]

                # Step 4: Extract physical measurements
                # raw=False because requesting the converted physical values using the conversion information stored in the file.
                # invalidation bit record the invalid or impossible values and do not let the value pass as a original value
                mdf_signal = measurement.get(
                    name=name,
                    group=group,
                    index=channel,
                    raw=False,
                    ignore_invalidation_bits=True,
                )

                if mdf_signal.samples.ndim != 1:
                    raise ValueError(f"Signal '{name}' must be scalar.")

                timestamps = (mdf_signal.timestamps.tolist())
                samples = mdf_signal.samples.tolist()
                invalidation_bits = mdf_signal.invalidation_bits

                if not timestamps:
                    raise ValueError(f"Signal '{name}' has no samples.")

                # Step 5: Convert values to Python types
                values = []

                for index, value in enumerate(samples):

                    if (invalidation_bits is not None and invalidation_bits[index]):
                        values.append(None)
                        continue

                    if isinstance(value, bytes):

                        value = value.decode(mdf_signal.encoding or "utf-8").rstrip("\x00")

                    if not isinstance( value, (int, float, str, bool) ):
                        raise ValueError(f"Unsupported value type in '{name}'.")

                    values.append(value)

                # Step 6: Create internal Signal object
                signals[name] = Signal(
                    name=name,
                    timestamps=timestamps,
                    values=values,
                    unit=mdf_signal.unit or "",
                )

        # Step 7: Collect available dataset timestamps
        # Unlike CSV dataset, MF4 signals do not necessarily share identical timestamps. The dataset-level timestamp list represents all distinct recorded timestamps. Each individual signal retains its own original timeline. This union is not a synchronized timeline. Actual synchronization will still be performed by dataset.synchronize() method.

        dataset_timestamps = sorted({
            timestamp
            for signal in signals.values()
            for timestamp in signal.timestamps
        })

        return cls(
            timestamps=dataset_timestamps,
            signals=signals,
        )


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
