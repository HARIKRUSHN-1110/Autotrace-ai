# AutoTrace AI evaluation in VS Code

This add-on works with the earlier AutoTrace AI evaluation module, two graph runners and Pydantic reports. It adds scripts, five case definitions and two offline checks. The original cases and runners stay in place. All commands below run from the project root with the existing virtual environment active.

## 1. Review the first benchmark before paying for another

Merge the scripts, data and tests folders into the project. Keep the existing files, including data/evaluation/cases.json with the three original cases. No dependency changes are needed. Keep data/evaluation/results/ in .gitignore.

Run the following command first. It reads the newest benchmark_*.json in the results directory and prints the exact path it selected. You can also pass the path to a particular JSON file after the script name.

```bat
python scripts/analyze_benchmark.py
```

Open the matching _analysis folder beside the saved file. Running the analyzer again refreshes the same three CSV files. The original benchmark stays unchanged.

| CSV | How to use it |
| --- | --- |
| review.csv | Start with the issue, claim or missed criterion, and judge's reason. Filter by case_id, repeat and architecture. |
| runs.csv | Check the claim counts, use of tools outside the reference calls, and cost for each investigation. A different retrieval query can return the same documents. |
| paired.csv | Read ALL first, then compare individual cases. A difference is multi minus single. Score differences are percentage points. Timing is in seconds. A blank indicates no comparable values. |

### How to check a flag

1. Filter review.csv for `unverifiable / grounded`. Find that run in the source JSON using its case ID, repeat and architecture.
2. Find the claim in the structured report and follow its evidence reference inside the same run's report.evidence. E01 can identify a different tool on another run.
3. Compare the returned evidence to the case's entry under references. Verify release, timestamps, units and document context. A missing source in the judge's packet can produce this flag even when the report has evidence. A judge can also misread a source.
4. If a candidate radar timeout occurred at 0.12 s and activation occurred at 0.20 s, the signed difference is −80 ms. These times support event order. A claim of confirmed causation needs separate evidence. Record whether the issue is the agent's statement, citation, reference coverage or judge interpretation.
5. Check every partial or missing criterion. For the original 3, 4 and 5 criteria with equal case averaging, a score of 95.83% across three runs is consistent with a single half-point loss on EVAL_002. Inspect which criterion each architecture missed. Old files use current cases.json to recover criterion descriptions, so keep the original definitions unchanged.

The old indicator combines incorrect and unverifiable claims. Inspect both separately. Factual accuracy excludes unverifiable claims. A report with no verifiable claims has undefined factual accuracy. Averages use matched runs with a value on both sides for that metric. A failed judge excludes that pair from quality comparisons but leaves measured execution costs eligible. Compare success counts as well. Metrics are means of per-run percentages. Summed claim counts weight longer reports more heavily.

## 2. Connect the expanded runner

In scripts/evaluate_agents.py, add this at the top.

```python
import sys
```

Inside main(), immediately after the existing llm and tools have both been created and before reading cases or calling run_benchmark(), add this block. In the previous example this goes just before project_root = Path(__file__).resolve().parents[1].

```python
    if "--expanded" in sys.argv:
        from expanded_benchmark import run_expanded
        run_expanded(llm=llm, tools=tools)
        return
```

Keep the original runner below the block. The return prevents both benchmarks running together. Use the script commands below from the project root. With the branch installed, the expanded runner requires --live to call the agents. The original command without --expanded still runs the original paid benchmark.

```bat
python -m pytest tests/test_benchmark_analysis.py -q
python scripts/evaluate_agents.py --expanded --repeats 2
```

The preview lists the cases and workload. The existing project setup may load your model configuration and local retriever. The preview makes no agent or judge calls.

### Optional small live run

To check the two synthetic controls first, run these commands. This adds four investigations and up to four judge calls, so skip this pilot if you prefer to go straight to the full live run.

```bat
python scripts/evaluate_agents.py --expanded --cases EVAL_007 EVAL_008 --live
python scripts/analyze_benchmark.py
```

### Full live run

```bat
python scripts/evaluate_agents.py --expanded --repeats 2 --live
python scripts/analyze_benchmark.py
```

The full run makes 32 investigations and up to 32 additional judge calls. Each investigation can use several paid model calls. The benchmark reuses the existing evaluate_agent() function. It tracks workflow tokens and latency separately from the judge. Judge token usage is extra. The original agents run with fresh state. Keep model, temperature, input releases and knowledge index fixed throughout. Each repeat reverses the order within a case. Two repeats balance order and reveal some variation. They cannot establish statistical significance.

| Cases | What they test |
| --- | --- |
| EVAL_001–003 | Re-run the original verdict, metrics and diagnostic questions with broader reference evidence. |
| EVAL_004 | Signed timing offsets and seconds-to-milliseconds conversion. |
| EVAL_005 | Whether an agent challenges an unsupported causal assertion. |
| EVAL_006 | Speed reduction, acceleration units and the distinction between state duration and physical braking. |
| EVAL_007 | Synthetic PASS/PASS comparison with identical reported metrics. |
| EVAL_008 | Synthetic PASS/FAIL comparison where candidate TTC is missing. |

Cases 1–6 use your original project data and tools. These are six tasks on one release pair. Cases 7–8 use controlled LangChain tools with fixed responses, including an empty document search. Both architectures see identical tools within each case. The controls evaluate reasoning under known conditions. They do not measure real sensor loading or retrieval quality. Review them separately from the project cases.

The expanded runner builds one shared reference packet per case before invoking the models. It includes both releases' metrics, measurement checks, diagnostics, release comparison and a fixed retrieval query. The two architectures may still retrieve different documents. The evaluator is an LLM and uses the same engineering functions as the agents. A shared implementation error can be missed. Do not rank the expanded scores directly against the original three-case scores because reference coverage and the mix of tasks changed.

The runner writes a new benchmark_expanded_*.json after preparing the reference calls and updates it after each attempt. A file with complete set to false is partial. An interrupted run can still be analyzed. Rerunning starts a new file and can incur new charges. Save your data version, model settings and code revision alongside results before publishing any comparisons.
