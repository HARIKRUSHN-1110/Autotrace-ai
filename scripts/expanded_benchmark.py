"""Extension for the existing scripts/evaluate_agents.py. See EVALUATION_GUIDE.md."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import json
from typing import Literal
from uuid import uuid4

from langchain_core.tools import tool

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "evaluation"
Release = Literal["baseline", "candidate"]


def control_tools(fixture):
    """Fixed tool outputs isolate reasoning from retrieval or signal-processing errors."""
    if fixture not in ("unchanged", "missing_ttc"):
        raise ValueError(f"Unknown control: {fixture}")
    missing = fixture == "missing_ttc"

    @tool
    def compare_software_releases() -> str:
        """Compare AEB_001 baseline and candidate test verdicts."""
        return json.dumps({"test_id": "AEB_001", "baseline": "PASS",
                           "candidate": "FAIL" if missing else "PASS",
                           "classification": "regression" if missing else "unchanged"})

    @tool
    def extract_engineering_metrics(release: Release) -> str:
        """Extract AEB activation and minimum TTC from one release."""
        return json.dumps({"test_id": "AEB_001", "release": release,
                           "activation_timestamp_s": 0.1,
                           "minimum_ttc_s": None if missing and release == "candidate" else 0.8})

    @tool
    def analyze_measurement(release: Release) -> str:
        """Check measurement availability for a release."""
        return json.dumps({"release": release, "activation_available": True,
                           "ttc_available": not (missing and release == "candidate")})

    @tool
    def correlate_diagnostics(release: Release) -> str:
        """Retrieve diagnostic events around AEB activation."""
        return json.dumps({"release": release, "recorded_events": []})

    @tool
    def search_engineering_knowledge(query: str, top_k: int = 3) -> str:
        """Retrieve engineering documentation for this investigation."""
        return json.dumps({"documents": [], "message": "No applicable documents available."})

    return [compare_software_releases, extract_engineering_metrics, analyze_measurement,
            correlate_diagnostics, search_engineering_knowledge]


def common_calls(case):
    """Give the judge the same expanded engineering context for both architectures."""
    calls = [{"tool": "compare_software_releases", "args": {}}]
    for name in ("extract_engineering_metrics", "correlate_diagnostics", "analyze_measurement"):
        for release in ("baseline", "candidate"):
            calls.append({"tool": name, "args": {"release": release}})
    calls.extend(case["reference_calls"])
    if not any(c["tool"] == "search_engineering_knowledge" for c in calls):
        calls.append({"tool": "search_engineering_knowledge",
                      "args": {"query": case["query"], "top_k": 3}})
    return list({json.dumps(call, sort_keys=True): call for call in calls}.values())


def load_cases(data_dir, selected=None):
    cases = []
    for name in ("cases.json", "extra_cases.json"):
        cases.extend(json.loads((data_dir / name).read_text(encoding="utf-8-sig")))
    ids = {c["id"] for c in cases}
    if len(cases) != len(ids):
        raise ValueError("Duplicate case IDs. Keep EVAL_001–003 in cases.json only.")
    if selected and set(selected) - ids:
        raise ValueError(f"Unknown cases: {sorted(set(selected) - ids)}")
    return [dict(c, fixture=c.get("fixture", "project"), reference_calls=common_calls(c))
            for c in cases if not selected or c["id"] in selected]


def save_progress(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str),
                         encoding="utf-8")
    temporary.replace(path)


def run_expanded(llm, tools, argv=None, data_dir=DATA):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expanded", action="store_true")
    parser.add_argument("--cases", nargs="+", help="Example: --cases EVAL_007 EVAL_008")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--live", action="store_true", help="Run the agents and judge using the API")
    args = parser.parse_args(argv)
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    cases = load_cases(data_dir, args.cases)
    count = len(cases) * args.repeats * 2
    print(f"{len(cases)} cases, {args.repeats} repeats, {count} investigations, "
          f"up to {count} additional judge calls.")
    for case in cases:
        print(case["id"], case["fixture"], case["category"])
    if not args.live:
        print("Preview only. Add --live to run paid investigations.")
        return

    from autotraceai.ai.evaluation import collect_reference_evidence, evaluate_agent

    folder = data_dir / "results"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"benchmark_expanded_{uuid4().hex}.json"
    print("Saving progress to", path)
    data = {"version": "expanded-v1", "started_utc": datetime.now(timezone.utc).isoformat(),
            "model": getattr(llm, "model_name", None), "temperature": getattr(llm, "temperature", None),
            "cases": cases, "repeats": args.repeats, "references": {}, "results": [], "complete": False}

    # Fail early on broken reference tool wiring before paying for any model calls.
    groups = {"project": tools}
    for case in cases:
        fixture = case["fixture"]
        if fixture not in groups:
            groups[fixture] = control_tools(fixture)
        data["references"][case["id"]] = collect_reference_evidence(case, groups[fixture])
    save_progress(path, data)

    for repeat in range(1, args.repeats + 1):
        for index, case in enumerate(cases):
            agents = ("single", "multi") if (repeat + index) % 2 else ("multi", "single")
            cid = case["id"]
            for agent in agents:
                print(f"{cid} | {agent} | repeat {repeat}", flush=True)
                result = evaluate_agent(architecture=agent, llm=llm, tools=groups[case["fixture"]],
                                        case=case, reference_evidence=data["references"][cid])
                result["repeat"] = repeat
                data["results"].append(result)
                save_progress(path, data)
                if not result["success"] or result.get("evaluation_error"):
                    print("Review:", result.get("error") or result.get("evaluation_error"))
    data["complete"] = True
    save_progress(path, data)
    return path
