# this module is for graph generation

from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

from .state import InvestigationState
from .prompts import ENGINEERING_SYSTEM_PROMPT

# LangGraph orchestration
def build_investigation_graph(
    llm,
    tools,
    max_rounds: int = 8,
    max_tool_calls: int = 20,
):
    if max_rounds < 1:
        raise ValueError("max_rounds must be positive.")

    if max_tool_calls < 0:
        raise ValueError("max_tool_calls cannot be negative.")

    llm_with_tools = llm.bind_tools(tools)

    # Node 1: Investigation agent
    def agent_node(state: InvestigationState):

        response = llm_with_tools.invoke(state["messages"])

        if not isinstance(response, AIMessage):
            raise ValueError("Expected an AIMessage.")

        if response.invalid_tool_calls:
            raise ValueError("Invalid tool calls received.")

        rounds = state["rounds"] + 1

        total_calls = (state["tool_calls_used"] + len(response.tool_calls))

        if total_calls > max_tool_calls:
            raise RuntimeError("Maximum tool call limit reached.")

        if response.tool_calls and rounds >= max_rounds:
            raise RuntimeError("No remaining model round to process tool results.")

        return {
            "messages": [response],
            "rounds": rounds,
            "tool_calls_used": total_calls,
        }

    # Conditional routing
    def route_after_agent(state: InvestigationState) -> Literal["tools", "finish"]:

        last_message = state["messages"][-1]

        if last_message.tool_calls:
            return "tools"

        return "finish"

    # Initialize graph
    graph = StateGraph(InvestigationState)

    # Register nodes
    graph.add_node("agent", agent_node)

    graph.add_node(
        "tools",
        ToolNode(tools, handle_tool_errors=False)
    )

    # Define execution flow
    graph.add_edge(START, "agent")

    graph.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "finish": END,
        },
    )

    graph.add_edge("tools", "agent")

    return graph.compile()

# Implementing the single-agent investigation runner
# it is only used for single agent like for testing as well
def run_investigation(
    llm,
    tools,
    query: str,
    max_rounds: int = 8,
    max_tool_calls: int = 20,
) -> InvestigationState:

    graph = build_investigation_graph(
        llm=llm,
        tools=tools,
        max_rounds=max_rounds,
        max_tool_calls=max_tool_calls,
    )

    initial_state = {
        "messages": [
            SystemMessage(content=ENGINEERING_SYSTEM_PROMPT),
            HumanMessage(content=query),
        ],
        "rounds": 0,
        "tool_calls_used": 0,
    }

    return graph.invoke(
        initial_state,
        config={"recursion_limit": 2 * max_rounds + 2},
    )