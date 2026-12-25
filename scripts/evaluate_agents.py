# this module is for evaluating agents and most of code consisting of scripts/run_multi_agent_investigation.py

from pathlib import Path
from langchain_core.messages import AIMessage,ToolMessage
from autotraceai.measurement.dataset import MeasurementDataset
from autotraceai.analysis.test_result import TestVerdict
from autotraceai.analysis.diagnostics import load_diagnostic_events
from autotraceai.rag.vector_store import EngineeringVectorStore
from autotraceai.rag.retriever import EngineeringRetriever
from autotraceai.ai.llm import create_llm
from autotraceai.ai.tools import InvestigationRun,build_engineering_tools
# for running multi agent investigation graph 
from autotraceai.ai.multi_agent_graph import run_multi_agent_investigation

from autotraceai.ai.reports import save_report
import sys
import json
from uuid import uuid4
from autotraceai.ai.evaluation import run_benchmark, summarize_benchmark

def main():

    project_root = Path(__file__).resolve().parents[1]

    sample_path = project_root / "data/sample"

    baseline = InvestigationRun(
        dataset=MeasurementDataset.from_csv(sample_path / "aeb_baseline.csv"),
        test_id="AEB_001",
        scenario_id="stationary_obstacle",
        software_version="v1.0",
        configuration_id="config_A",
        verdict=TestVerdict.PASS,
    )

    candidate = InvestigationRun(
        dataset=MeasurementDataset.from_csv(sample_path / "aeb_candidate.csv"),
        test_id="AEB_001",
        scenario_id="stationary_obstacle",
        software_version="v2.0",
        configuration_id="config_A",
        verdict=TestVerdict.FAIL,
        diagnostics=load_diagnostic_events(sample_path / "candidate_diagnostics.csv"))

    vector_store = EngineeringVectorStore(database_path=project_root / "data/chroma_db")

    if vector_store.document_count == 0:

        raise RuntimeError("Knowledge base is empty. Run scripts/build_knowledge_base.py first.")

    retriever = EngineeringRetriever(vector_store)

    tools = build_engineering_tools(baseline=baseline, candidate=candidate, retriever=retriever)

    llm = create_llm()

    project_root = Path(__file__).resolve().parents[1]

    if "--expanded" in sys.argv:

        from expanded_benchmark import run_expanded

        run_expanded(llm=llm, tools=tools)

        return

    # evaluation starts from here
    cases_path = (project_root / "data" / "evaluation" / "cases.json")

    cases = json.loads(cases_path.read_text(encoding="utf-8"))

    benchmark = run_benchmark(llm=llm, tools=tools, cases=cases, repeats=1)
    summary = summarize_benchmark(benchmark["results"])

    benchmark["summary"] = summary

    print("\n--- Agent Evaluation Results ---")

    print(
        f"{'Metric':<30}"
        f"{'Single Agent':>18}"
        f"{'Multi-Agent':>18}"
    )

    print("-" * 66)

    for metric in summary["single"]:

        single = summary["single"][metric]
        multi = summary["multi"][metric]

        print(
            f"{metric:<30}"
            f"{str(single):>18}"
            f"{str(multi):>18}"
        )

    output_dir = (project_root / "data" / "evaluation" / "results")

    output_dir.mkdir( parents=True, exist_ok=True, )

    output_path = (output_dir / f"benchmark_{uuid4().hex}.json")

    output_path.write_text(
        json.dumps(benchmark, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    print("\nEvaluation saved:", output_path)


if __name__ == "__main__":
    main()