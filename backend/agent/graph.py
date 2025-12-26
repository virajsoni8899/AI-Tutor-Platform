# backend/agent/graph.py
from typing import List, Any, Optional
import traceback
from langgraph.graph import StateGraph, END
from langchain_core.messages import SystemMessage
from dataclasses import dataclass, field
from backend.agent.class_agent import build_class_agent, ALLOWED_CLASSES
from backend.agent.tools import run_prefixed_tools_if_any

@dataclass
class ConvState:
    user_text: str
    user_class: str
    history: List = field(default_factory=list)  # LC messages
    routed_class: str = "Class 6"

    # Declare fields so LangGraph preserves them
    agent_init_error: str = ""
    chain: Optional[Any] = None

def manager_node(state: ConvState) -> ConvState:
    routed = state.user_class if state.user_class in ALLOWED_CLASSES else "Class 6"
    text = (state.user_text or "").lower()
    for k, v in {
        "integral": "Class 11",
        "derivative": "Class 11",
        "calculus": "Class 11",
        "quantum": "Class 12",
        "complex number": "Class 10",
        "trigonometry": "Class 10",
    }.items():
        if k in text:
            routed = v
            break
    state.routed_class = routed
    return state

def maybe_tool_node(state: ConvState) -> ConvState:
    # Runs small prefix tools (calc:, convert:, time:, wiki:, search:) and adds system notes
    notes = run_prefixed_tools_if_any(state.user_text or "")
    for n in notes:
        state.history.append(SystemMessage(content=n))
    return state

def class_agent_node(state: ConvState) -> ConvState:
    try:
        state.chain = build_class_agent(state.routed_class)
    except Exception as e:
        state.agent_init_error = f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=1)}"
    return state

def build_graph():
    g = StateGraph(ConvState)
    g.add_node("manager", manager_node)
    g.add_node("maybe_tool", maybe_tool_node)
    g.add_node("class_agent", class_agent_node)
    g.set_entry_point("manager")
    g.add_edge("manager", "maybe_tool")
    g.add_edge("maybe_tool", "class_agent")
    g.add_edge("class_agent", END)
    return g.compile()
