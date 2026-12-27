# Small integration check against the installed project's actual comparison code.
from pathlib import Path

from fastapi import UploadFile

from .main import compare_workbooks, health


def main():

    status = health()

    if not status["comparison_ready"]:
        raise SystemExit(f"Cannot import the comparison engine. {status['detail']}")
    
    examples = Path(__file__).parent / "examples"

    with (examples / "baseline.xlsx").open("rb") as a, (examples / "candidate.xlsx").open("rb") as b:

        result = compare_workbooks(
            UploadFile(file=a, filename="baseline.xlsx"),
            UploadFile(file=b, filename="candidate.xlsx"),
        )

    observed = {r["test_id"]: r["classification"] for r in result["rows"]}

    expected = {
        "AEB_001": "regression", "AEB_002": "unchanged", "AEB_003": "improvement",
        "AEB_004": "inconclusive", "AEB_005": "not_comparable",
    }

    if observed != expected or result["added_tests"] != ["AEB_007"] or result["removed_tests"] != ["AEB_006"]:
        raise SystemExit(f"Unexpected result. Check the original example files and engine. {result}")
    
    print("Excel comparison passed: 5 matched, 1 added, 1 removed.")


if __name__ == "__main__":
    main()
