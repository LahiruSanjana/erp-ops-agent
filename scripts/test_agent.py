import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.postgres import PostgresSaver
from app.agent.graph import build_graph

load_dotenv()

with PostgresSaver.from_conn_string(os.environ.get("DATABASE_URL")) as checkpointer:
    checkpointer.setup()

    graph = build_graph(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "test-thread-1"}}
    initial_state = {
        "messages": [
            HumanMessage(content="Check inventory for SKU-0001 and tell me if it needs reorder.")
        ],
        "actor_id": "eng-01",
        "actor_role": "ENGINEER",
        "thread_id": "test-thread-1",
        "pending_action": None,
        "approval_status": None,
    }
    result = graph.invoke(initial_state, config=config)

    print(result["messages"][-1].content)