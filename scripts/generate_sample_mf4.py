# generates a small, genuine MF4 binary file containing simulated AEB measurements
from pathlib import Path

import numpy as np
from asammdf import MDF, Signal


output_path = (Path(__file__).resolve().parents[1] / "data/sample/aeb_measurement.mf4")

output_path.parent.mkdir(parents=True, exist_ok=True)
speed = Signal(
    name="vehicle_speed",
    samples=np.array([50.0, 50.0, 50.0, 50.0, 50.0, 49.8, 49.6, 49.4, 49.2, 49.0, 48.8]),
    timestamps=np.linspace(0.0, 0.10, 11),
    unit="km/h",
)

distance = Signal(
    name="relative_distance",
    samples=np.array([40.0, 39.8, 39.6, 39.4, 39.2, 39.0]),
    timestamps=np.linspace(0.0, 0.10, 6),
    unit="m",
)

ttc = Signal(
    name="ttc",
    samples=np.array([4.0, 3.98, 3.96, 3.94, 3.92, 3.90]),
    timestamps=np.linspace(0.0, 0.10, 6),
    unit="s",
)

aeb_state = Signal(
    name="aeb_state",
    samples=np.array([b"OFF", b"ON", b"ON", ], dtype="S3"),
    timestamps=np.array([0.0, 0.05, 0.10]),
    encoding="utf-8",
)

with MDF(version="4.10") as measurement:

    # Separate groups preserve independent timelines
    measurement.append([speed])
    measurement.append([distance])
    measurement.append([ttc])
    measurement.append([aeb_state])

    measurement.save(output_path, overwrite=True)

print(f"MF4 file created: {output_path}")
