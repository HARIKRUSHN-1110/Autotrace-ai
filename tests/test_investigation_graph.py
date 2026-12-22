from unittest.mock import Mock

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from autotraceai.ai.investigation_graph import run_investigation


def test_investigation_workflow():

    @tool
    def compare_releases() -> str:
        """Compare baseline and candidate test verdicts."""
        return "AEB_001: PASS -> FAIL"

    llm = Mock()

    llm.bind_tools.return_value = llm

    llm.invoke.side_effect = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "compare_releases",
                    "args": {},
                    "id": "call_001",
                }
            ],
        ),
        AIMessage(content="AEB_001 regression detected."),
    ]

    result = run_investigation(
        llm=llm,
        tools=[compare_releases],
        query="Investigate AEB_001.",
    )

    assert result["rounds"] == 2
    assert result["tool_calls_used"] == 1
    assert isinstance(result["messages"][-2], ToolMessage)
    assert result["messages"][-2].content == ("AEB_001: PASS -> FAIL")
    assert result["messages"][-1].content == ("AEB_001 regression detected.")