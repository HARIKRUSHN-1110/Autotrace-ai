from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfileobj
from math import isfinite

from fastapi import UploadFile, HTTPException
from autotraceai.measurement.dataset import MeasurementDataset


SUPPORTED_EXTENSIONS = {".csv", ".mdf", ".mf4"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
AEB_SIGNALS = ["vehicle_speed", "relative_distance", "ttc", "aeb_state"]


def load_measurement(file_path: Path) -> MeasurementDataset:

    extension = file_path.suffix.lower()

    if extension == ".csv":
        return MeasurementDataset.from_csv(
            str(file_path)
        )

    if extension in {".mdf", ".mf4"}:
        return MeasurementDataset.from_mdf(
            file_path=file_path,
            signal_names=AEB_SIGNALS,
        )

    raise ValueError("Unsupported measurement format.")


def create_measurement_preview(
    upload: UploadFile,
) -> dict:

    extension = Path(upload.filename or "").suffix.lower()

    # Step 1: Validate file format
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Only CSV, MDF and MF4 files are supported.",
        )

    # Step 2: Validate file size
    if upload.size is not None and upload.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Measurement file exceeds 50 MB.",
        )

    # Step 3: Temporarily store the uploaded file
    # TemporaryDirectory(): existing measurement loaders expect a file path. However, FastAPI receives an uploaded file object. So,temporarily save the uploaded file so existing functions can read it
    # Python automatically removes the temporary directory when execution leaves the with block
    with TemporaryDirectory() as temp_dir:

        file_path = Path(temp_dir) / f"measurement{extension}"
        
        # Copies the uploaded file into our temporary file in chunks
        with file_path.open("wb") as destination:
            copyfileobj(upload.file, destination)

        if file_path.stat().st_size == 0:
            raise HTTPException(
                status_code=422,
                detail="Measurement file is empty.",
            )

        if file_path.stat().st_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Measurement file exceeds 50 MB.",
            )

        # Step 4: Load using our existing engineering code
        try:
            dataset = load_measurement(file_path)

            if not dataset.signal_names or not len(dataset.timestamps):
                raise ValueError("No measurement signals or timestamps found.")

            duration = float(dataset.duration)

            if not isfinite(duration) or duration < 0:
                raise ValueError("Invalid measurement duration.")

            # Step 5: Extract signal information
            signals = []

            for signal_name in dataset.signal_names:

                signal = dataset.get_signal(signal_name)

                signals.append({
                    "name": signal.name,
                    "unit": getattr(signal, "unit", None),
                    "sample_count": len(signal.values),
                })

            # Step 6: Return structured information
            return {
                "file_name": upload.filename,
                "file_format": extension.lstrip(".").upper(),
                "duration_s": round(duration, 6),
                "signal_count": len(signals),
                "signals": signals,
            }

        except ImportError as exc:
            raise HTTPException(
                status_code=503,
                detail="Required measurement library is unavailable.",
            ) from exc

        except (ValueError, KeyError, IndexError) as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid measurement: {exc}",
            ) from exc