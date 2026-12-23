import json
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from .state import MultiAgentState, SpecialistResult
from .investigation_graph import build_investigation_graph
from .prompts import ENGINEERING_AGENT_PROMPT, KNOWLEDGE_AGENT_PROMPT, REPORT_AGENT_PROMPT, MEMORY_CONTEXT_PROMPT

def run_specialist(
    graph,
    prompt: str,
    task: str,
    max_rounds: int,
) -> SpecialistResult:

    initial_state = {
        "messages": [
            SystemMessage(content=prompt),
            HumanMessage(content=task),
        ],
        "rounds": 0,
        "tool_calls_used": 0,
    }

    result = graph.invoke(
        initial_state,
        config={"recursion_limit": 2 * max_rounds + 2},
    )

    messages = result["messages"]

    # extracting evidence separately because the shared state preserves both the agent's interpretation and the original tool output, including the tool arguments and call ID. So, This will allow report generation to inspect the actual engineering evidence
    evidence = []
    tool_arguments = {}

    for message in messages:

        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                tool_arguments[call["id"]] = call["args"]

        elif isinstance(message, ToolMessage):
            evidence.append({
                "tool": message.name,
                "tool_call_id": message.tool_call_id,
                "arguments": tool_arguments.get(
                    message.tool_call_id, {}
                ),
                "result": message.content,
            })

    return {
        "summary": str(messages[-1].content),
        "evidence": evidence,
        "rounds": result["rounds"],
        "tool_calls_used": result["tool_calls_used"],
    }

# Building the specialized agents
# allocated a maximum of five engineering rounds and three knowledge rounds,and then one report generation call. These are adjustable execution limits, both specialists can use the same LLM while maintaining independent prompts, tools and conversation histories

def build_multi_agent_graph(llm, tools, checkpointer=None):

    engineering_tool_names = {
        "analyze_measurement",
        "extract_engineering_metrics",
        "compare_software_releases",
        "correlate_diagnostics",
    }

    engineering_tools = [
        tool for tool in tools
        if tool.name in engineering_tool_names
    ]

    knowledge_tools = [
        tool for tool in tools
        if tool.name == "search_engineering_knowledge"
    ]

    if not engineering_tools or not knowledge_tools:
        raise ValueError("Engineering and knowledge tools are required.")

    engineering_graph = build_investigation_graph(
        llm=llm,
        tools=engineering_tools,
        max_rounds=5,
        max_tool_calls=12,
    )

    knowledge_graph = build_investigation_graph(
        llm=llm,
        tools=knowledge_tools,
        max_rounds=3,
        max_tool_calls=8,
    )

    def supervisor_node(state: MultiAgentState):

        if state["engineering"] is None:
            return {"next_step": "engineering"}

        if state["knowledge"] is None:
            return {"next_step": "knowledge"}

        return {"next_step": "report"}

    # why [-3:]? : storing the complete conversation history while passing only the latest three completed investigation turns to the LLM. it can be edited later.
    def engineering_node(state: MultiAgentState):

        context = json.dumps({
            "query": state["query"],
            "recent_history": state.get("history", [])[-3:],
        }, indent=2, default=str)

        result = run_specialist(
            graph=engineering_graph,
            prompt=(ENGINEERING_AGENT_PROMPT + MEMORY_CONTEXT_PROMPT),
            task=context,
            max_rounds=5,
        )

        return {"engineering": result}


    def knowledge_node(state: MultiAgentState):

        context = json.dumps({
            "query": state["query"],
            "engineering": state["engineering"],
            "recent_history": state.get("history", [])[-3:],
        }, indent=2, default=str)

        result = run_specialist(
            graph=knowledge_graph,
            prompt=(KNOWLEDGE_AGENT_PROMPT + MEMORY_CONTEXT_PROMPT),
            task=context,
            max_rounds=3,
        )

        return {"knowledge": result}


    def report_node(state: MultiAgentState):

        context = json.dumps({
            "query": state["query"],
            "engineering": state["engineering"],
            "knowledge": state["knowledge"],
            "recent_history": state.get("history", [])[-3:],
        }, indent=2, default=str)

        response = llm.invoke([
            SystemMessage(content=(REPORT_AGENT_PROMPT + MEMORY_CONTEXT_PROMPT)),
            HumanMessage(content=context),
        ])

        if not response.content:
            raise RuntimeError("Empty investigation report.")

        report = str(response.content)

        return {
            "report": report,
            "history": [
                {
                    "query": state["query"],
                    "report": report,
                }
            ],
        }


    def route_supervisor(state: MultiAgentState):

        return state["next_step"]
    
    # now connecting graph

    graph = StateGraph(MultiAgentState)

    graph.add_node("supervisor", supervisor_node) 
    graph.add_node("engineering", engineering_node) 
    graph.add_node("knowledge", knowledge_node) 
    graph.add_node("report", report_node)

    graph.add_edge(START, "supervisor")

    graph.add_conditional_edges(
        "supervisor",
        route_supervisor,
        {
            "engineering": "engineering",
            "knowledge": "knowledge",
            "report": "report",
        }
    )

    graph.add_edge("engineering", "supervisor")
    graph.add_edge("knowledge", "supervisor")
    graph.add_edge("report", END)

    return graph.compile(checkpointer=checkpointer)


# Executing the multi agent workflow

def invoke_investigation_turn(
    graph,
    query: str,
    config=None,
) -> MultiAgentState:

    initial_state: MultiAgentState = {
        "query": query,
        "engineering": None,
        "knowledge": None,
        "next_step": "engineering",
        "report": "",
        "history": [],
    }

    return graph.invoke(initial_state, config=config)


def run_multi_agent_investigation(
    llm,
    tools,
    query: str,
) -> MultiAgentState:

    graph = build_multi_agent_graph(llm=llm, tools=tools)

    return invoke_investigation_turn(graph=graph, query=query)