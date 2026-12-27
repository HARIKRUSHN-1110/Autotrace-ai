import json
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from .state import MultiAgentState, SpecialistResult
from .investigation_graph import build_investigation_graph
from .prompts import ENGINEERING_AGENT_PROMPT, KNOWLEDGE_AGENT_PROMPT, REPORT_AGENT_PROMPT, MEMORY_CONTEXT_PROMPT, ENGINEERING_SYSTEM_PROMPT

from .reports import extract_tool_evidence, generate_structured_report, render_markdown

# ==========================================
# Engineering tool selection instructions
# ==========================================

TOOL_SELECTION_PROMPT = """

You are an automotive engineering investigation assistant.

Before answering, identify every engineering task
requested by the user.

Select all relevant tools available to you.

TOOL SELECTION RULES

1. analyze_measurement

Use this tool when the user asks about:

- Available signals
- Signal names
- Sample counts
- Recording duration
- Measurement units
- Recording overview


2. extract_engineering_metrics

Use this tool when the user asks about:

- AEB activation timestamp
- AEB deactivation timestamp
- AEB active duration
- Minimum TTC
- TTC at activation
- Vehicle speed at activation
- Vehicle speed at deactivation
- Speed reduction
- Average acceleration
- Braking performance
- Engineering metrics


3. correlate_diagnostics

Use this tool when the user asks about:

- Diagnostic events
- ECU faults
- Warning messages
- Sensor failures
- Diagnostic timing
- Fault correlation


4. compare_software_releases

Use this tool for supported release comparisons:

- Software regressions
- Test verdict changes
- PASS to FAIL transitions
- Software improvements
- Baseline versus candidate test results


5. search_engineering_knowledge

Use this tool when the user asks about:

- Engineering requirements
- Technical specifications
- Uploaded PDF documents
- Diagnostic definitions
- Requirement compliance


MULTIPLE TOOL EXECUTION

A single question may require multiple tools.

For example, if the user requests available signals,
minimum TTC and speed reduction, execute both:

- analyze_measurement
- extract_engineering_metrics

Do not stop after the first successful tool call
if other requested information is still missing.

Use the appropriate release argument for each tool.
Only request evidence from available recordings.


EVIDENCE RULES

- Retrieve available engineering metrics before answering.
- Never invent measurement values.
- Never invent signal units.
- Do not recommend calculations that an available
  engineering tool can already perform.
- Do not assume a short recording prevents metric
  extraction without checking the extracted metrics.
- Do not claim that diagnostics are absent unless
  the available evidence establishes this.
- Distinguish general engineering knowledge from
  documented requirements.
- Never claim requirement compliance without
  supporting requirements and measurement evidence.
- Explain unavailable information honestly.
- Distinguish temporal correlation from causation.


FINAL SELF-CHECK

Before producing the final answer, verify:

1. Have I addressed every part of the question?
2. Have I executed all relevant available tools?
3. Is every numerical finding supported by evidence?
4. Are my limitations supported by evidence?

If relevant evidence is missing and an available
tool can retrieve it, execute that tool before answering.

"""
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

    evidence = extract_tool_evidence(messages)

    return {
        "summary": str(messages[-1].content),
        "evidence": evidence,
        "rounds": result["rounds"],
        "tool_calls_used": result["tool_calls_used"],
    }
# Building the specialized agents
# allocated a maximum of five engineering rounds and three knowledge rounds,and then one report generation call. These are adjustable execution limits, both specialists can use the same LLM while maintaining independent prompts, tools and conversation histories
# after evaluation, decided to go with default single agent architecture, by passing 'multi' argument explicitly as below
# Optional multi-agent mode: python scripts/run_session.py --architecture multi
def build_multi_agent_graph(llm, tools, checkpointer=None, architecture: str = "multi"):

    if architecture not in ("single", "multi"):
        raise ValueError("Invalid architecture.")

    tools = list(tools)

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

    # The single-agent mode receives all available tools. The multi-agent mode retains separate tool access.

    if architecture == "single":

        engineering_tools = tools

    elif not engineering_tools or not knowledge_tools:

        raise ValueError( "Engineering and knowledge tools are required." )

    engineering_rounds = (8 if architecture == "single" else 5)

    engineering_graph = build_investigation_graph(
        llm=llm,
        tools=engineering_tools,
        max_rounds=engineering_rounds,
        max_tool_calls=(20 if architecture == "single" else 12),
    )

    knowledge_graph = None

    if architecture == "multi":

        knowledge_graph = build_investigation_graph(llm=llm, tools=knowledge_tools, max_rounds=3, max_tool_calls=8)


    # In single agent mode, the supervisor skips the separate knowledge agent
    def supervisor_node(state: MultiAgentState):

        if state["engineering"] is None:

            return {"next_step": "engineering"}

        if (architecture == "multi" and state["knowledge"] is None):

            return {"next_step": "knowledge"}

        return {"next_step": "report"}

    # why [-3:]? : storing the complete conversation history while passing only the latest three completed investigation turns to the LLM. it can be edited later.
    def engineering_node(state: MultiAgentState):

        context = json.dumps({
            "query": state["query"],
            "recent_history": state.get("history", [])[-3:],
        }, indent=2, default=str)

        prompt = (
            ENGINEERING_SYSTEM_PROMPT
            if architecture == "single"
            else ENGINEERING_AGENT_PROMPT
        )
        
        # This is where application selects the instructions for the engineering agent based on the architecture. Consequently, both single agent and multi agent investigations receive the improved engineering instructions.
        # agent still independently decides which tools to execute
        prompt = prompt + "\n\n" + TOOL_SELECTION_PROMPT

        result = run_specialist(
            graph=engineering_graph,
            prompt=prompt + MEMORY_CONTEXT_PROMPT,
            task=context,
            max_rounds=engineering_rounds,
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

        engineering = state["engineering"]
        knowledge = state["knowledge"]

        evidence = engineering["evidence"] + (knowledge["evidence"] if knowledge else [])

        context = {"recent_history": state.get("history", [])[-3:]}

        if architecture == "single":

            context["agent_summary"] = engineering["summary"]

        else:

            context["engineering_summary"] = engineering["summary"]
            context["knowledge_summary"] = knowledge["summary"]

        structured_report = generate_structured_report(
            llm=llm,
            query=state["query"],
            evidence=evidence,
            context=context,
        )
        # render_markdown(): imported from reports.py for human readable report
        markdown_report = render_markdown(structured_report)

        return {
            "structured_report": structured_report,
            "report": markdown_report,
            "history": [
                {
                    "query": state["query"],
                    "report": markdown_report,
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
        "structured_report": None
    }

    return graph.invoke(initial_state, config=config)


def run_multi_agent_investigation(
    llm,
    tools,
    query: str,
) -> MultiAgentState:

    graph = build_multi_agent_graph(llm=llm, tools=tools)

    return invoke_investigation_turn(graph=graph, query=query)