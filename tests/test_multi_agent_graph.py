from unittest.mock import Mock
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from autotraceai.ai.multi_agent_graph import run_multi_agent_investigation
from autotraceai.ai.reports import InvestigationReport, ReportItem

def test_multi_agent_investigation():

    @tool
    def compare_software_releases() -> str:
        """Compare software test verdicts."""
        return "AEB_001: PASS -> FAIL"

    @tool
    def search_engineering_knowledge(query: str) -> str:
        """Retrieve relevant engineering knowledge."""
        return "Synthetic requirement: timely AEB activation."

    engineering_llm = Mock()

    engineering_llm.invoke.side_effect = [
        AIMessage(
            content="",
            tool_calls=[{
                "name": "compare_software_releases",
                "args": {},
                "id": "engineering_001",
            }],
        ),
        AIMessage(content="AEB_001 regression detected."),
    ]

    knowledge_llm = Mock()

    knowledge_llm.invoke.side_effect = [
        AIMessage(
            content="",
            tool_calls=[{
                "name": "search_engineering_knowledge",
                "args": {"query": "AEB activation"},
                "id": "knowledge_001",
            }],
        ),
        AIMessage(content="Relevant AEB knowledge retrieved."),
    ]

    llm = Mock()

    llm.bind_tools.side_effect = [engineering_llm, knowledge_llm]

    report_model = Mock()

    # new implementation with structured output replacing old, which will be now returend as 'InvestigationReport'
    llm.with_structured_output.return_value = report_model

    report_model.invoke.return_value = InvestigationReport(

        summary = ReportItem(text="AEB_001 regression detected.", evidence_refs=["E01"]),
        confirmed_findings = [ReportItem(text="AEB_001 changed from PASS to FAIL.", evidence_refs=["E01"])],
        relevant_requirements = [ReportItem(text="Timely AEB activation is required.", evidence_refs=["E02"])],
        possible_causes=[],
        recommended_checks=[],
        limitations=["Synthetic test scenario."]

    )

    result = run_multi_agent_investigation(
        llm=llm,
        tools=[compare_software_releases, search_engineering_knowledge],
        query="Investigate AEB_001.",
    )

    assert result["engineering"] is not None
    assert result["knowledge"] is not None

    assert result["engineering"]["tool_calls_used"] == 1
    assert result["knowledge"]["tool_calls_used"] == 1

    assert "AEB_001 regression detected." in result["report"]
    assert result["structured_report"] is not None
    report_messages = report_model.invoke.call_args.args[0]

    assert "AEB_001: PASS -> FAIL" in report_messages[-1].content

    assert "timely AEB activation" in report_messages[-1].content