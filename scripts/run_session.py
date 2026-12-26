# this module is for running multi agent workflow only
# this file name renamed from 'run_multi_agent_investigation.py' to 'run_session.py' after setting the single agent architecture as default

from pathlib import Path
from langchain_core.messages import AIMessage,ToolMessage
from autotraceai.measurement.dataset import MeasurementDataset
from autotraceai.analysis.test_result import TestVerdict
from autotraceai.analysis.diagnostics import load_diagnostic_events
from autotraceai.rag.vector_store import EngineeringVectorStore
from autotraceai.rag.retriever import EngineeringRetriever
from autotraceai.ai.llm import create_llm
from autotraceai.ai.tools import InvestigationRun,build_engineering_tools
from autotraceai.ai.sessions import create_session_id, open_session_graph, run_session_turn, get_session_history
# for running multi agent investigation graph 
from autotraceai.ai.multi_agent_graph import run_multi_agent_investigation

from autotraceai.ai.reports import save_report
import argparse

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--architecture", choices=["single", "multi"], default="single")
    args = parser.parse_args()
    print("Agent architecture:", args.architecture)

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

    tools = build_engineering_tools(
        baseline=baseline,
        candidate=candidate,
        retriever=retriever,
    )

    llm = create_llm()

    print("\n--- AutoTrace AI ---")
    print("LLM-powered engineering investigation")

    db_path = (Path(__file__).resolve().parents[1] / "data" / "sessions" / "investigations.sqlite")

    session_id = input("Enter session ID or press Enter for a new session: ").strip()

    if not session_id:
        session_id = create_session_id()

    print("\nSession ID:", session_id)

    with open_session_graph(
        llm=llm,
        tools=tools,
        db_path=db_path,
        architecture=args.architecture,
    ) as graph:

        history = get_session_history(graph, session_id)

        print("Previous investigation turns:", len(history))

        while True:
            # it will repeatedly ask for Engineer: input
            query = input("\nEngineer: ").strip()

            if query.lower() == "exit":
                break

            if query == "/new":
                session_id = create_session_id()
                print("New session:", session_id)
                continue

            if query == "/history":
                history = get_session_history(graph, session_id)

                for index, turn in enumerate(history, start=1):
                    print(f"\nInvestigation {index}")
                    print("Query:", turn["query"])
                    print("Report:", turn["report"])

                continue

            if not query:
                continue

            # investigation failure will return control to the engineer instead of terminating the application
            try:

                result = run_session_turn(graph=graph, session_id=session_id, query=query)

            except Exception as exc:
                print(f"Investigation failed: {exc}")
                continue

            print("\n--- AutoTrace AI Report ---")
            print(result["report"])

            # saving report
            json_path, markdown_path = save_report(
                report_bundle=result["structured_report"],
                output_dir=db_path.parent.parent / "reports",
            )
            print("\nJSON report saved:", json_path)
            print("Markdown report saved:", markdown_path)


if __name__ == "__main__":
    main()