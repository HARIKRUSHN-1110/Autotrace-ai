from langgraph.graph import MessagesState

# MessagesState is a built in LangGraph state that maintains the conversation and add new messages into it automatically
# e.g. after first enginerring tool execution, the state might contain list of messages of SystemMessage, HumanMessage, AIMessage, ToolMessage, no. of rounds, tool_calls_used 
class InvestigationState(MessagesState):
    rounds: int
    tool_calls_used: int