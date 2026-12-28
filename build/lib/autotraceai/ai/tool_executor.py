import json
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from .prompts import ENGINEERING_SYSTEM_PROMPT

# Workflow of tool calling
# --------------------------------------------------------------------
# e.g. tool_registry = {
#       "analyze_measurement": analyze_measurement,
#       "correlate_diagnostics": correlate_diagnostics,
#       "search_engineering_knowledge": search_engineering_knowledge}

# so when LLM requests a tool, it returns a dictionary like this:
#    tool_call = {
#    "name": "correlate_diagnostics",
#    "args": {"release": "candidate"},
#    "id": "call_001"}

# access its values using dictionary keys:
#   tool_name = tool_call["name"]
#   arguments = tool_call["args"]
#   call_id = tool_call["id"]

# and then:
#   selected_tool = tool_registry[tool_name]
#   result = selected_tool.invoke(arguments)
# ---------------------------------------------------------------------

# This below function is for the execution of single tool:
#   - finding the requested tool in our registered tools
#   - executing it with the provided arguments
#   - handling execution failures
#   - returning its result with the correct tool call ID
def execute_tool_call(
    tool_call: dict,
    tool_registry: dict,
) -> ToolMessage:

    tool_name = tool_call["name"]

    arguments = tool_call["args"]

    call_id = tool_call["id"]

    if tool_name not in tool_registry:

        return ToolMessage(
            content=json.dumps({"status": "error", 
                                "message": "Requested tool is unavailable."}),
            tool_call_id=call_id,
            name=tool_name,
        )

    selected_tool = tool_registry[tool_name]

    try:
        # actual execution happens
        result = selected_tool.invoke(arguments)

        if not isinstance(result, str):

            result = json.dumps(
                result,
                ensure_ascii=False,
                allow_nan=False,
            )

    except Exception as error:

        result = json.dumps({
            "status": "error",
            "error_type": type(error).__name__,
            "message": "Tool execution failed.",
        })

    return ToolMessage(
        content=result,
        tool_call_id=call_id,
        name=tool_name,
    )

# LangChain returns an AIMessage object containing attributes such as:
#       -response.content
#       -response.tool_callsresponse.
#       -invalid_tool_calls
#       -response.response_metadata
def run_tool_calling(
    llm,
    tools,
    query: str,
    max_rounds: int = 8,
    max_tool_calls: int = 20,
) -> list:

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Investigation query cannot be empty.")

    if max_rounds <= 0 or max_tool_calls <= 0:
        raise ValueError("Execution limits must be positive.")

    tool_registry = { 
        registered_tool.name: registered_tool
        for registered_tool in tools
    }

    llm_with_tools = llm.bind_tools(tools)

    messages = [
        SystemMessage(content=ENGINEERING_SYSTEM_PROMPT),
        HumanMessage(content=query),
    ]

    executed_calls = 0

    for round_number in range(max_rounds):

        # Step 1: Send conversation to the LLM
        response = llm_with_tools.invoke(messages)

        if not isinstance(response, AIMessage):
            raise TypeError("Expected an AIMessage from the LLM.")

        if response.invalid_tool_calls:
            raise RuntimeError("The LLM generated malformed tool calls.")

        # Step 2: Preserve the LLM response
        messages.append(response)

        # Step 3: Stop when no tools are requested
        # response.tool_calls is a built in attribute of LangChain AIMessage class
        if not response.tool_calls:
            return messages

        if (executed_calls + len(response.tool_calls) > max_tool_calls):
            raise RuntimeError("Maximum tool call limit reached.")

        # Step 4: Execute requested tools
        for tool_call in response.tool_calls:

            tool_message = execute_tool_call(
                tool_call=tool_call,
                tool_registry=tool_registry,
            )

            messages.append(tool_message)

            executed_calls += 1

    raise RuntimeError("Maximum LLM investigation rounds reached.")