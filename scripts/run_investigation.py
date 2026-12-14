from pathlib import Path

from langchain_core.messages import AIMessage,ToolMessage
from autotraceai.measurement.dataset import MeasurementDataset
from autotraceai.analysis.test_result import TestVerdict
from autotraceai.analysis.diagnostics import load_diagnostic_events
from autotraceai.rag.vector_store import EngineeringVectorStore
from autotraceai.rag.retriever import EngineeringRetriever
from autotraceai.ai.llm import create_llm
from autotraceai.ai.tools import InvestigationRun,build_engineering_tools
from autotraceai.ai.tool_executor import run_tool_calling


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

    tools = build_engineering_tools(
        baseline=baseline,
        candidate=candidate,
        retriever=retriever,
    )

    llm = create_llm()

    print("\n--- AutoTrace AI ---")
    print("LLM-powered engineering investigation")

    query = input("\nEnter your investigation query: ")

    messages = run_tool_calling(
        llm=llm,
        tools=tools,
        query=query,
    )

    print("\n--- Tool Execution Trace ---")

    for message in messages:

        if isinstance(message, AIMessage):

            for call in message.tool_calls:

                print(f"\nRequested tool: {call['name']}")

                print(f"Arguments: {call['args']}")

        elif isinstance(message, ToolMessage):

            print(f"Result received: {message.name}")

    print("\n--- Final Investigation Report ---")

    print(messages[-1].content)


if __name__ == "__main__":
    main()