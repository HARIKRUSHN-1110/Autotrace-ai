from langgraph.graph import MessagesState
from typing import TypedDict, Literal, Annotated
import operator
# MessagesState is a built in LangGraph state that maintains the conversation and add new messages into it automatically
# e.g. after first enginerring tool execution, the state might contain list of messages of SystemMessage, HumanMessage, AIMessage, ToolMessage, no. of rounds, tool_calls_used 
class InvestigationState(MessagesState):
    rounds: int
    tool_calls_used: int

class InvestigationTurn(TypedDict):
    query: str
    report: str

# state for single agent results
class SpecialistResult(TypedDict):

    summary: str
    evidence: list[dict]
    rounds: int
    tool_calls_used: int

# state for multiple agents
# operator.add acts as a reducer for the history field. It appends new conversation turns to the existing list. LangGraph supports defining reducers through Annotated. 
# e.g. When the next investigation finishes, its question and report are appended to this list. The other state fields, such as engineering and knowledge, can be refreshed for each new investigation.
class MultiAgentState(TypedDict):

    query: str
    engineering: SpecialistResult | None
    knowledge: SpecialistResult | None
    next_step: Literal["engineering", "knowledge", "report"]
    report: str
    history: Annotated[list[InvestigationTurn], operator.add]
    
    structured_report: dict | None