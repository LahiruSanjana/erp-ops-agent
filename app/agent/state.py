from typing import Annotated,TypedDict
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    """Shared state passed between every node in the LangGraph agent."""

    messages: Annotated[list[AnyMessage], add_messages]

    actor_id: str
    actor_role: str
    thread_id: str

    pending_action: dict | None
    approval_status: str | None

    

 