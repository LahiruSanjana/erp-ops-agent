import os
from dotenv import load_dotenv
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agent.state import AgentState
from app.mcp_server.read_tools import (
    check_inventory as check_inventory_data,
    get_work_order as get_work_order_data,
    list_urgent_work_orders as list_urgent_work_orders_data,
    search_parts as search_parts_data,
)
from app.mcp_server.write_tools import (
    create_purchase_requisition as execute_purchase_requisition,
)

load_dotenv()


# --- 1. LLM-facing tool wrappers ---
# Read tools can be wrapped directly.
@tool
def get_work_order(wo_id: str) -> dict | None:
    """Get a work order by ID."""
    return get_work_order_data(wo_id)

@tool
def list_urgent_work_orders(site_code: str, limit: int = 10) -> list[dict]:
    """List urgent work orders for a given site."""
    return list_urgent_work_orders_data(site_code, limit)

@tool
def check_inventory(sku: str) -> dict| None:
    """Check inventory for a given SKU."""
    return check_inventory_data(sku)

@tool
def search_parts(query: str, limit: int = 10) -> list[dict]:
    """Search for parts by name."""
    return search_parts_data(query, limit)

@tool
def create_purchase_requisition(wo_id: str, sku: str, quantity: int, idempotency_key: str) -> dict:
    """Propose a purchase requisition to reorder a part for a work order."""
    return { "wo_id": wo_id, "sku": sku, "quantity": quantity, "idempotency_key": idempotency_key }

TOOLS = [
    get_work_order,
    list_urgent_work_orders,
    check_inventory,
    search_parts,
    create_purchase_requisition,
]

TOOLS_BY_NAME = {tool.name: tool for tool in TOOLS}

llm = ChatGroq(
    model=os.environ.get("GROQ_MODEL"),
    api_key=os.environ.get("GROQ_API_KEY"),
    temperature=float(os.environ.get("GROQ_TEMPERATURE", 0.0)),
).bind_tools(TOOLS)

def agent_node(state: AgentState) -> dict:
    response = llm.invoke(state["messages"])
    return {"messages": [response]}

def tool_node(state: AgentState) -> dict:
    last_message = state["messages"][-1]
    tool_message = []
    pending_action = None

    for tool_calls in last_message.tool_calls:
        name = tool_calls["name"]
        args = tool_calls["args"]

        if name == "create_purchase_requisition":
            result = execute_purchase_requisition(
                wo_id=args["wo_id"],
                sku=args["sku"],
                quantity=args["quantity"],
                idempotency_key=args["idempotency_key"],
                requested_by=state["actor_id"],
                actor_role=state["actor_role"],
                thread_id=state["thread_id"],
            )

            if isinstance(result, dict) and result.get("requires_approval"):
                pending_action = result
        else:
            result = TOOLS_BY_NAME[name].invoke(args)

        tool_message.append(ToolMessage(content=str(result), tool_call_id=tool_calls["id"], name=name))

    return {"messages": tool_message, "pending_action": pending_action}

def hitl_approval_gate(state: AgentState) -> dict:
    """Pause execution and wait for human approval on high-value ($500+) requisitions."""

    decision = interrupt(
        {
            "message": "High-value purchase requisition requires manager approval.",
            "pending_action": state["pending_action"],
        }
    )

    return {"approval_status": decision, "pending_action": None}

def route_after_agent(state: AgentState) -> str:
    """Route to the appropriate next node based on the last message."""
    last_message = state["messages"][-1]

    if getattr(last_message, "tool_calls", None):
        return "tool_node"
    return END

def route_after_tool(state: AgentState) -> str:
    """Route to the appropriate next node based on the last message."""
    if state.get("pending_action") is not None:
        return "hitl_approval_gate"
    return "agent_node"

def build_graph(checkpointer: PostgresSaver):
    builder = StateGraph(AgentState)
    builder.add_node("agent_node", agent_node)
    builder.add_node("tool_node", tool_node)
    builder.add_node("hitl_approval_gate", hitl_approval_gate)

    builder.add_edge(START, "agent_node")
    builder.add_conditional_edges("agent_node", route_after_agent, ["tool_node", END])
    builder.add_conditional_edges("tool_node", route_after_tool, ["hitl_approval_gate", "agent_node"])
    builder.add_edge("hitl_approval_gate", "agent_node")

    return builder.compile(checkpointer=checkpointer)