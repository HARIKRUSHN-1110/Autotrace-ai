import json
import pytest
from unittest.mock import Mock
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from autotraceai.measurement.signal import Signal
from autotraceai.measurement.dataset import MeasurementDataset
from autotraceai.analysis.test_result import TestVerdict
from autotraceai.rag.retriever import RetrievedKnowledge
from autotraceai.ai.tools import InvestigationRun, build_engineering_tools
from autotraceai.ai.tool_executor import execute_tool_call,run_tool_calling


def make_dataset(delayed=False):

    timestamps = [ 0.0, 0.1, 0.2, 0.3, 0.4, 0.5 ]

    states = (
        ["OFF", "OFF", "ON", "ON", "OFF", "OFF"]
        if delayed
        else ["OFF", "ON", "ON", "ON", "OFF", "OFF"]
    )

    speeds = (
        [50, 50, 50, 49, 48, 47]
        if delayed
        else [50, 50, 49, 48, 47, 46]
    )

    ttc = (
        [3.0, 2.0, 1.5, 0.3, 0.5, 0.8]
        if delayed
        else [3.0, 2.0, 1.5, 0.8, 1.0, 1.2]
    )

    return MeasurementDataset(
        timestamps=timestamps,
        signals={
            "vehicle_speed": Signal("vehicle_speed", timestamps, speeds, unit="km/h"),
            "ttc": Signal("ttc", timestamps, ttc, unit="s"),
            "aeb_state": Signal("aeb_state", timestamps, states),
        },
    )


@pytest.fixture
def engineering_tools():

    baseline = InvestigationRun(
        dataset=make_dataset(),
        test_id="AEB_001",
        scenario_id="stationary_obstacle",
        software_version="v1.0",
        configuration_id="config_A",
        verdict=TestVerdict.PASS,
    )

    candidate = InvestigationRun(
        dataset=make_dataset(delayed=True),
        test_id="AEB_001",
        scenario_id="stationary_obstacle",
        software_version="v2.0",
        configuration_id="config_A",
        verdict=TestVerdict.FAIL,
    )

    retriever = Mock()

    retriever.retrieve.return_value = [
        RetrievedKnowledge(
            chunk_id="radar_0",
            source="radar.md",
            content="Investigate radar communication latency.",
            distance=0.1,
        )
    ]

    tools = build_engineering_tools(baseline, candidate, retriever)

    return {
        item.name: item
        for item in tools
    }


# Test engineering tool wrappers

def test_tool_registration(engineering_tools):

    assert set(engineering_tools) == {
        "analyze_measurement",
        "extract_engineering_metrics",
        "compare_software_releases",
        "correlate_diagnostics",
        "search_engineering_knowledge",
    }


def test_regression_tool(engineering_tools):

    selected_tool = engineering_tools["compare_software_releases"]

    result = json.loads(selected_tool.invoke({}))

    assert result["regression_count"] == 1
    assert result["significant_change_count"] == 3


def test_metrics_tool(engineering_tools):

    selected_tool = engineering_tools["extract_engineering_metrics"]

    result = json.loads(
        selected_tool.invoke({
            "release": "candidate"
        })
    )

    assert result["event_count"] == 1

    assert result["events"][0]["event"][
        "activation_timestamp"
    ] == pytest.approx(0.2)


def test_diagnostics_unavailable(engineering_tools):

    selected_tool = engineering_tools["correlate_diagnostics"]

    result = json.loads(
        selected_tool.invoke({
            "release": "baseline"
        })
    )

    assert result["status"] == ("diagnostic_log_unavailable")


def test_knowledge_tool(engineering_tools):

    selected_tool = engineering_tools["search_engineering_knowledge"]

    result = json.loads(
        selected_tool.invoke({
            "query": "Radar timeout",
            "top_k": 1,
        })
    )

    assert result["retrieved_chunks"][0][ "source" ] == "radar.md"


def test_invalid_release(engineering_tools):

    selected_tool = engineering_tools["extract_engineering_metrics"]

    with pytest.raises(ValueError):

        selected_tool.invoke({"release": "unknown"})


def test_quality_tool(engineering_tools):

    selected_tool = engineering_tools["analyze_measurement"]

    result = json.loads(
        selected_tool.invoke({
            "release": "candidate"
        })
    )

    assert result["analysis_type"] == ("physical_range_validation")
    assert len(result["signal_results"]) == 2
    assert "relative_distance" in result["skipped_signals"]

# Test LLM tool execution
@tool
def example_tool(value: int) -> str:
    """Return twice the supplied integer."""
    return str(value * 2)

def test_execute_tool_call():

    result = execute_tool_call(
        tool_call={
            "name": "example_tool",
            "args": {"value": 5},
            "id": "call_001",
        },
        tool_registry={"example_tool": example_tool},
    )

    assert isinstance(result, ToolMessage)

    assert result.content == "10"

    assert result.tool_call_id == "call_001"


def test_unknown_tool_call():

    result = execute_tool_call(
        tool_call={
            "name": "unknown_tool",
            "args": {},
            "id": "call_002",
        },
        tool_registry={}
    )

    content = json.loads(result.content)

    assert content["status"] == "error"

    assert result.tool_call_id == "call_002"


def test_invalid_tool_arguments():

    result = execute_tool_call(
        tool_call={
            "name": "example_tool",
            "args": {},
            "id": "call_003"
        },
        tool_registry={"example_tool": example_tool},
    )

    assert json.loads(result.content)["status"] == "error"


def test_complete_tool_calling_loop():

    llm = Mock()

    bound_model = Mock()

    llm.bind_tools.return_value = bound_model

    bound_model.invoke.side_effect = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "example_tool",
                    "args": {"value": 5},
                    "id": "call_001",
                }
            ],
        ),

        AIMessage(content="The calculated result is 10."),
    ]

    messages = run_tool_calling(
        llm=llm,
        tools=[example_tool],
        query="Calculate twice the value of 5.",
    )

    assert len(messages) == 5
    assert isinstance(messages[3], ToolMessage)
    assert messages[3].content == "10"
    assert messages[-1].content == ("The calculated result is 10.")
    assert bound_model.invoke.call_count == 2


def test_maximum_rounds():

    llm = Mock()

    llm.bind_tools.return_value.invoke.return_value = (
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "example_tool",
                    "args": {"value": 5},
                    "id": "call_001",
                }
            ],
        )
    )

    with pytest.raises(RuntimeError, match="Maximum LLM investigation rounds"):

        run_tool_calling(
            llm=llm,
            tools=[example_tool],
            query="Calculate a value",
            max_rounds=1,
        )


def test_maximum_tool_calls():

    llm = Mock()

    llm.bind_tools.return_value.invoke.return_value = (
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "example_tool",
                    "args": {"value": 5},
                    "id": "call_001",
                },
                {
                    "name": "example_tool",
                    "args": {"value": 7},
                    "id": "call_002",
                },
            ],
        )
    )

    with pytest.raises(RuntimeError, match="Maximum tool call limit"):

        run_tool_calling(
            llm=llm,
            tools=[example_tool],
            query="Calculate two values",
            max_tool_calls=1,
        )