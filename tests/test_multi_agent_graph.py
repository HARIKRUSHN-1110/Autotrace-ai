from unittest.mock import Mock
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from autotraceai.ai.multi_agent_graph import run_multi_agent_investigation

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

    llm.invoke.return_value = AIMessage(content="Combined AEB investigation report.")

    result = run_multi_agent_investigation(
        llm=llm,
        tools=[
            compare_software_releases,
            search_engineering_knowledge,
        ],
        query="Investigate AEB_001.",
    )

    assert result["engineering"] is not None
    assert result["knowledge"] is not None

    assert result["engineering"]["tool_calls_used"] == 1
    assert result["knowledge"]["tool_calls_used"] == 1

    assert result["report"] == ("Combined AEB investigation report.")
    report_messages = llm.invoke.call_args.args[0]

    assert "AEB_001: PASS -> FAIL" in report_messages[-1].content

    assert "timely AEB activation" in report_messages[-1].content