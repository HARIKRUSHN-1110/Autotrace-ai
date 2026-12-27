# Creates the FastAPI application and defines API endpoints
# run from the project root using python -m uvicorn
from fastapi import FastAPI, HTTPException, UploadFile
from .measurements import create_measurement_preview
from .workbooks import InvalidWorkbook, read_results

app = FastAPI(title="AutoTrace AI", version="0.1.0")


def load_engine():
    # Keep health and docs available even if the Python project is not installed.
    from autotraceai.analysis.regression import compare_releases
    from autotraceai.analysis.test_result import TestResult, TestVerdict
    return compare_releases, TestResult, TestVerdict


@app.get("/api/health")
def health():
    # Check that the server runs and the existing comparison code imports
    try:
        load_engine()
    except ImportError as exc:
        return {"status": "degraded", "comparison_ready": False, "detail": str(exc)}
    return {"status": "ok", "comparison_ready": True}


def read_upload(upload: UploadFile, side: str):
    if not (upload.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(415, f"{side}: expected an .xlsx file.")
    if upload.size is not None and upload.size > 5 * 1024**2:
        raise HTTPException(413, f"{side}: maximum workbook size is 5 MiB.")
    try:
        return read_results(upload.file)
    except InvalidWorkbook as exc:
        raise HTTPException(422, f"{side}: {exc}") from exc

# Receive two Excel workbooks, validate their contents, call existing regression engine and return comparison results to React
@app.post("/api/releases/compare")
def compare_workbooks(baseline_results: UploadFile, candidate_results: UploadFile):
    # Match two Excel exports using the project's existing regression engine.
    try:
        compare_releases, TestResult, TestVerdict = load_engine()
    except ImportError as exc:
        raise HTTPException(503, f"Comparison engine unavailable: {exc}") from exc

    def to_results(upload, side):
        records = read_upload(upload, side)
        return [TestResult(
            test_id=r["test_id"], scenario_id=r["scenario_id"],
            software_version=r["software_version"], configuration_id=r["configuration_id"],
            verdict=TestVerdict(r["verdict"]),
        ) for r in records]

    try:
        baseline = to_results(baseline_results, "Baseline")
        candidate = to_results(candidate_results, "Candidate")
        before, after = baseline[0].software_version, candidate[0].software_version
        if before == after:
            raise HTTPException(422, "Choose two different software versions.")
        comparison = compare_releases(
            baseline_version=before, candidate_version=after,
            baseline_results=baseline, candidate_results=candidate,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    left = {test.test_id: test for test in baseline}
    right = {test.test_id: test for test in candidate}
    rows = []
    for change in comparison.comparisons:
        a, b = left[change.test_id], right[change.test_id]
        rows.append({
            "test_id": change.test_id,
            "baseline_verdict": a.verdict,
            "candidate_verdict": b.verdict,
            "baseline_scenario": a.scenario_id,
            "candidate_scenario": b.scenario_id,
            "baseline_configuration": a.configuration_id,
            "candidate_configuration": b.configuration_id,
            "classification": change.classification,
        })
    return {
        "baseline_version": before, "candidate_version": after,
        "rows": rows,
        "added_tests": sorted(right.keys() - left.keys()),
        "removed_tests": sorted(left.keys() - right.keys()),
    }

# It makes the file optional. An tester might want to inspect a single recording without comparing two software releases
@app.post("/api/measurements/preview")
def preview_measurements(
    baseline_measurement: UploadFile | None = None,
    candidate_measurement: UploadFile | None = None,
):
    # Preview uploaded automotive measurement recordings

    if baseline_measurement is None and candidate_measurement is None:
        raise HTTPException(status_code=422, detail="Upload at least one measurement file.")

    result = {"baseline": None, "candidate": None, }

    if baseline_measurement is not None:
        result["baseline"] = create_measurement_preview(baseline_measurement)

    if candidate_measurement is not None:
        result["candidate"] = create_measurement_preview(candidate_measurement)

    return result