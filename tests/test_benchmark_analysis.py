# Small offline regression check, No real LLM, account, or dataset required.
import csv
import json

from scripts.analyze_benchmark import analyze
from scripts.expanded_benchmark import control_tools


def test_analysis_with_a_missing_judgment(tmp_path):
    def run(agent, repeat, elapsed):
        return {
            "architecture": agent, "case_id": "DEMO", "repeat": repeat,
            "execution_time_s": elapsed, "success": True,
            "scores": {"factual_accuracy": 100, "evidence_grounding": 100,
                       "completeness": 50, "hallucination_indicator": 50},
            "judgment": {
                "claims": [
                    {"accuracy": "correct", "grounded": True, "claim": "A", "reason": "yes"},
                    {"accuracy": "unverifiable", "grounded": True, "claim": "B", "reason": "gap"}
                ],
                "criteria": [{"criterion_id": 1, "status": "partial", "reason": "incomplete"}]
            }
        }

    failed = run("multi", 2, 4)
    failed.update(judgment=None, scores=None, evaluation_error="demo failure")
    data = {"cases": [{"id": "DEMO", "criteria": ["Check A and B"]}],
            "references": {"DEMO": []},
            "results": [run("single", 1, 1), run("multi", 1, 2), run("single", 2, 1), failed]}
    path = tmp_path / "demo.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    folder = analyze(path)

    with (folder / "paired.csv").open(encoding="utf-8-sig", newline="") as stream:
        metrics = {row["metric"]: row for row in csv.DictReader(stream) if row["case_id"] == "ALL"}
    assert metrics["execution_time_s"]["pairs"] == "2"
    assert float(metrics["execution_time_s"]["multi_minus_single"]) == 2
    assert metrics["incorrect_pct"]["pairs"] == "1"
    assert float(metrics["incorrect_pct"]["multi"]) == 0
    assert float(metrics["unverifiable_pct"]["multi"]) == 50
    review = (folder / "review.csv").read_text(encoding="utf-8-sig")
    assert "unverifiable / grounded" in review
    assert "judge failure" in review
    assert "Check A and B" in review


def test_controls_use_distinct_evidence():
    for fixture, verdict, ttc in [("unchanged", "PASS", 0.8), ("missing_ttc", "FAIL", None)]:
        tools = {t.name: t for t in control_tools(fixture)}
        comparison = json.loads(tools["compare_software_releases"].invoke({}))
        assert comparison["candidate"] == verdict
        values = json.loads(tools["extract_engineering_metrics"].invoke({"release": "candidate"}))
        assert values["minimum_ttc_s"] == ttc
