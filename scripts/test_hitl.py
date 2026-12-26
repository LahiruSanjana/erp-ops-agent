from langgraph.types import Command

thread_id = "test-thread-1"
import os

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command

from app.agent.graph import build_graph

load_dotenv()

with PostgresSaver.from_conn_string(os.environ["DATABASE_URL"]) as checkpointer:
  checkpointer.setup()
  graph = build_graph(checkpointer)

  thread_id = "hitl-thread-1"
  config = {"configurable": {"thread_id": thread_id}}

  initial_state = {
      "messages": [
          HumanMessage(
              content=(
                  "Create a purchase requisition for work order WO-00001, "
                  "SKU SKU-0001, quantity 5, idempotency key hitl-test-001."
              )
          )
      ],
      "actor_id": "eng-01",
      "actor_role": "ENGINEER",
      "thread_id": thread_id,
      "pending_action": None,
      "approval_status": None,
  }

  # 1. First invoke: should pause at hitl_approval_gate
  print("--- 1. Invoking graph (expecting interrupt) ---")
  result = graph.invoke(initial_state, config=config)
  print("Interrupt payload:", result.get("__interrupt__"))

  # 2. Second invoke: resume with manager approval
  print("\n--- 2. Resuming graph with APPROVED ---")
  resumed = graph.invoke(Command(resume="APPROVED"), config=config)
  print("Approval status:", resumed.get("approval_status"))
  print("Final message:", resumed["messages"][-1].content)