from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from langgraph.checkpoint.sqlite import SqliteSaver
from .multi_agent_graph import build_multi_agent_graph, invoke_investigation_turn

# uuid4 generates a unique session identifier
def create_session_id() -> str:
    return str(uuid4())

# Configures the LangGraph thread
def session_config(session_id: str) -> dict:

    return {
        "configurable": {
            "thread_id": session_id
        }
    }

# sqliteSaver: persists graph state in SQLite
# @contextmanager: manages the database connection lifecycle
# retain "multi" as the default in the existing multi-agent graph builder for compatibility with benchmarking code. The actual session interface now defaults to "single".
@contextmanager
def open_session_graph(llm, tools, db_path, architecture: str = "single"):

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with SqliteSaver.from_conn_string(str(db_path)) as checkpointer:

        graph = build_multi_agent_graph(llm=llm, tools=tools, checkpointer=checkpointer, architecture=architecture)

        yield graph


def run_session_turn(graph, session_id: str, query: str):

    return invoke_investigation_turn(graph=graph, query=query, config=session_config(session_id))

# graph.get_state(): Retrieves the latest saved session state
def get_session_history(graph, session_id: str):

    snapshot = graph.get_state(session_config(session_id))

    return snapshot.values.get("history", [])