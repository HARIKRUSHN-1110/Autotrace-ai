# this is dataset created for testing only on first day to check wheather working or not.

from typing import Dict, List, Sequence
import pandas as pd
from .signal import Signal
from .synchronization import SynchronizationResult, synchronize_signals
from pathlib import Path
from asammdf import MDF

from .signal_mapping import TARGET_UNITS, select_source, split_name, prepare_csv_frame, normalize_signals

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

# discoverng the available channel names without loading every signal's measurement values. That is important when working with large MF4 recordings
def discover_channels(file_path):

    path = Path(file_path)

    if path.suffix.lower() == ".csv":
        dataframe = pd.read_csv(path, comment="#", nrows=0)
        return list(dataframe.columns)

    if path.suffix.lower() in {".mdf", ".mf4"}:

        with MDF(path) as measurement:
            return list(measurement.channels_db.keys())

    raise ValueError("Unsupported measurement format.")

# need separate analysis and visualization signals?
# Suppose a recording contains:
#       Original signal	  -   Engineering availability
#       VehicleSpeed 	  -   Available after mapping
#       EngineRPM	      -   Available for visualization
#       CoolantTemperature-	  Available for visualization
#       aeb_state	      -   Unavailable
# can still visualize the other recordings, but our AEB algorithms should not treat engine RPM or coolant temperature as AEB evidence.
def load_mapped_measurement(file_path, config=None):

    path = Path(file_path)
    config = config or {}

    channels = discover_channels(path)
    raw_signals = {}
    failures = {}

    effective_config = {
        name: dict(rule)
        for name, rule in config.items()
    }

    is_csv = path.suffix.lower() == ".csv"

    # CSV recordings
    if is_csv:

        dataframe = pd.read_csv(path, comment="#")

        dataframe = prepare_csv_frame(dataframe, config=config)

        timestamps = dataframe["timestamp"].tolist()

        for column in dataframe.columns:

            if column == "timestamp":
                continue

            _, unit = split_name(column)

            raw_signals[column] = Signal(
                name=column,
                timestamps=timestamps,
                values=dataframe[column].tolist(),
                unit=unit,
            )

    # MDF and MF4 recordings
    else:

        for target in TARGET_UNITS:

            rule = effective_config.setdefault(target, {})

            try:

                source = select_source(target, channels, rule)

                # Raw bus messages are not decoded signals.
                if any(
                    marker in source.lower()
                    for marker in ("can_dataframe", "can_remoteframe", "lin_frame")
                ):
                    raise ValueError("Raw bus channel requires decoding.")

                rule["source"] = source

                if source not in raw_signals:

                    dataset = MeasurementDataset.from_mdf(file_path=path, signal_names=[source])

                    raw_signals[source] = (dataset.get_signal(source))

            except (ValueError, KeyError, TypeError) as exc:

                failures[target] = str(exc)

                # Prevent fallback to an ambiguous channel.
                rule["source"] = ""

        # Optional additional channel for visualization.
        preview = config.get("preview", {}).get("source")

        if preview and preview not in raw_signals:

            try:

                dataset = MeasurementDataset.from_mdf(file_path=path, signal_names=[preview])

                raw_signals[preview] = (dataset.get_signal(preview))

            except (ValueError, KeyError, TypeError) as exc:

                failures["preview"] = str(exc)

    # Convert recognized engineering signals.
    normalized, coverage = normalize_signals(
        signals=raw_signals.values(),
        config=effective_config,
        legacy_csv_units=is_csv,
    )

    for target, reason in failures.items():

        coverage[target] = {
            "status": "unavailable",
            "source": config.get(target, {}).get("source"),
            "reason": reason,
        }

    # Prevent one channel from representing
    # multiple different engineering signals.
    for source in raw_signals:

        targets = [
            name
            for name in normalized
            if coverage[name].get("source") == source
        ]

        if len(targets) > 1:

            for target in targets:

                normalized.pop(target)

                coverage[target] = {
                    "status": "unavailable",
                    "source": source,
                    "reason": "Channel mapped to multiple signals.",
                }

    # Preserve the individual measurement timelines.
    timestamps = sorted({
        timestamp
        for signal in normalized.values()
        for timestamp in signal.timestamps
    })

    analysis_dataset = MeasurementDataset(timestamps=timestamps, signals=normalized)

    # Engineering and visualization signals remain separate.
    display_signals = dict(normalized)

    used_sources = {
        item["source"]
        for item in coverage.values()
        if item["status"] == "available"
    }

    for name, signal in raw_signals.items():

        if name not in used_sources:
            display_signals["recorded:" + name] = signal

    return (
        analysis_dataset,
        display_signals,
        coverage,
        channels,
    )