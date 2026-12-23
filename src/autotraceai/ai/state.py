from langgraph.graph import MessagesState
from typing import TypedDict, Literal
# MessagesState is a built in LangGraph state that maintains the conversation and add new messages into it automatically
# e.g. after first enginerring tool execution, the state might contain list of messages of SystemMessage, HumanMessage, AIMessage, ToolMessage, no. of rounds, tool_calls_used 
class InvestigationState(MessagesState):
    rounds: int
    tool_calls_used: int

# state for single agent results
class SpecialistResult(TypedDict):

    summary: str
    evidence: list[dict]
    rounds: int
    tool_calls_used: int

# state for multiple agents
class MultiAgentState(TypedDict):

    query: str
    engineering: SpecialistResult | None
    knowledge: SpecialistResult | None
    next_step: Literal[
        "engineering",
        "knowledge",
        "report"
    ]
    report: str