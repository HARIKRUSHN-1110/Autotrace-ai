# The script reads the previously saved benchmark JSON, extracts problematic findings and saves them into a CSV file.
# Read saved AutoTrace AI benchmark JSON locally, with no model or network calls.
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "evaluation" / "results"
AGENTS = ("single", "multi")
QUALITY = ("factual_accuracy", "evidence_grounding", "completeness",
           "hallucination_indicator", "incorrect_pct", "unverifiable_pct")
COST = ("execution_time_s", "total_tokens", "llm_rounds", "tool_calls")


def percent(count, total):
    return round(100 * count / total, 2) if total else None


def inspect_run(run, case, reference):

    """Preserve each judgment and its reason so ambiguous labels can be audited."""

    row = {k: run.get(k) for k in ("case_id", "repeat", "architecture", "success", *COST)}
    row["fixture"] = case.get("fixture", "project")
    judgment = run.get("judgment") or {}
    row["judged"] = bool(run["success"] and judgment and run.get("scores"))
    issues = []

    def flag(kind, text, reason):
        issues.append({k: row[k] for k in ("case_id", "repeat", "architecture")} |
                      {"issue": kind, "item": text, "reason": reason})

    if not row["judged"]:
        flag("agent failure" if not run["success"] else "judge failure", "",
             run.get("error") or run.get("evaluation_error") or "Missing judgment")
        return row, issues

    row.update({k: run["scores"].get(k) for k in QUALITY[:4]})
    claims = judgment["claims"]
    counts = Counter(c["accuracy"] for c in claims)
    row["claims"] = len(claims)

    for label in ("correct", "incorrect", "unverifiable"):
        row[label] = counts[label]
    row["incorrect_pct"] = percent(row["incorrect"], len(claims))
    row["unverifiable_pct"] = percent(row["unverifiable"], len(claims))
    row["ungrounded"] = sum(not c["grounded"] for c in claims)
    row["grounded_unverifiable"] = sum(
        c["accuracy"] == "unverifiable" and c["grounded"] for c in claims
    )

    if not claims:
        flag("no claims", "", "Check the report and the judge's claim extraction.")
        
    for claim in claims:
        if claim["accuracy"] != "correct" or not claim["grounded"]:
            grounding = "grounded" if claim["grounded"] else "ungrounded"
            flag(f"{claim['accuracy']} / {grounding}", claim["claim"], claim["reason"])

    criteria = case.get("criteria", [])
    for item in judgment["criteria"]:
        if item["status"] != "met":
            n = item["criterion_id"]
            text = criteria[n-1] if 1 <= n <= len(criteria) else f"Criterion {n}"
            flag("criterion " + item["status"], text, item["reason"])

    # Different calls are a review hint. A different RAG query may return the same text.
    def signature(e):
        return e["tool"], json.dumps(e.get("arguments", {}), sort_keys=True)

    known = {signature(e) for e in reference}
    extra = {signature(e) for e in (run.get("report") or {}).get("evidence", [])
             if e.get("status") == "success"} - known
    row["calls_outside_reference"] = " | ".join(f"{t} {a}" for t, a in sorted(extra))
    return row, issues


def compare(rows):
    pairs = defaultdict(dict)
    for row in rows:
        key = (row["case_id"], row["repeat"])
        agent = row["architecture"]
        if agent not in AGENTS or agent in pairs[key]:
            raise ValueError(f"Unknown or duplicate architecture for {key}: {agent}")
        pairs[key][agent] = row

    output = []
    for metric in QUALITY + COST:
        values = []
        for pair in pairs.values():
            # Judge errors should not erase valid timing or token observations.
            eligible = "judged" if metric in QUALITY else "success"
            if all(a in pair and pair[a][eligible] and pair[a].get(metric) is not None
                   for a in AGENTS):
                values.append(tuple(pair[a][metric] for a in AGENTS))
        if not values:
            output.append({"metric": metric, "pairs": 0})
            continue
        singles, multis = zip(*values)
        diffs = [m - s for s, m in values]
        output.append({
            "metric": metric, "pairs": len(values),
            "single": round(mean(singles), 3), "multi": round(mean(multis), 3),
            "multi_minus_single": round(mean(diffs), 3),
            "median_difference": round(median(diffs), 3),
            "min_difference": round(min(diffs), 3),
            "max_difference": round(max(diffs), 3),
        })
    return output


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            # Keep arbitrary report text as text when opening CSV files in Excel.
            writer.writerow({k: "'" + v if isinstance(v, str) and
                             v.lstrip().startswith(("=", "+", "-", "@")) else v
                             for k, v in row.items()})


def analyze(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    cases = data.get("cases")
    if cases is None:
        original = ROOT / "data" / "evaluation" / "cases.json"
        cases = json.loads(original.read_text(encoding="utf-8-sig")) if original.exists() else []
        print("Original case definitions were not saved. Check criterion labels against your original cases.json.")
    lookup = {c["id"]: c for c in cases}
    rows, issues = [], []
    for run in data["results"]:
        cid = run["case_id"]
        row, flags = inspect_run(run, lookup.get(cid, {}), data["references"].get(cid, []))
        rows.append(row)
        issues.extend(flags)
    if not rows:
        raise ValueError("The benchmark contains no completed attempts.")

    folder = path.with_name(path.stem + "_analysis")
    folder.mkdir(exist_ok=True)
    print("Analyzing", path)
    if data.get("complete") is False:
        print("Partial run. Unfinished pairs are excluded from comparisons.")
    for agent in AGENTS:
        subset = [r for r in rows if r["architecture"] == agent]
        def count(field):
            return sum(r.get(field, 0) for r in subset)
        print(f"{agent}: {count('success')}/{len(subset)} completed, {count('judged')} judged. "
              f"Claims: {count('correct')} correct, {count('incorrect')} incorrect, "
              f"{count('unverifiable')} unverifiable "
              f"({count('grounded_unverifiable')} grounded but unverifiable).")
    summary = []
    for group in ["ALL", *sorted({r["case_id"] for r in rows})]:
        group_rows = [r for r in rows if group == "ALL" or r["case_id"] == group]
        summary.extend({"case_id": group, **r} for r in compare(group_rows))
    print(f"{'Metric':26} {'Pairs':>5} {'Single':>10} {'Multi':>10} {'Multi-single':>13}")
    for entry in summary:
        if entry["case_id"] == "ALL":
            print(f"{entry['metric']:26} {entry['pairs']:5} {entry.get('single','-'):>10} "
                  f"{entry.get('multi','-'):>10} {entry.get('multi_minus_single','-'):>13}")
    write_csv(folder / "runs.csv", rows, list(dict.fromkeys(k for r in rows for k in r)))
    write_csv(folder / "review.csv", issues,
              ["case_id", "repeat", "architecture", "issue", "item", "reason"])
    write_csv(folder / "paired.csv", summary, ["case_id", "metric", "pairs", "single",
              "multi", "multi_minus_single", "median_difference", "min_difference", "max_difference"])
    print(f"{len(issues)} review items. Open {folder / 'review.csv'}")
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, help="Defaults to the newest benchmark JSON")
    args = parser.parse_args()
    path = args.file or max(RESULTS.glob("benchmark_*.json"), default=None,
                            key=lambda p: p.stat().st_mtime_ns)
    if not path or not path.is_file():
        parser.error("Pass the path to your saved benchmark JSON.")
    analyze(path)
