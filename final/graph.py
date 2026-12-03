"""
MandiMitra (final) — supervisor graph.
Same structure as Day 8 (code rules first, model for judgement), with the
final Operations node (Sheets + Gmail). Compiled with an InMemorySaver
checkpointer — one thread per buyer/order.
"""

import json
import logging
from typing import Literal

from pydantic import BaseModel, Field
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from tools import llm
from agents import sales, marketing, owner_approval, operations, decline

log = logging.getLogger("team")


class TeamState(TypedDict, total=False):
    message: str      # written by caller; read by supervisor + sales
    reply: str        # written by workers; read by caller
    order: dict       # written by sales; read by owner_approval + operations
    risk_card: dict   # written by sales; read by owner_approval
    approved: bool    # written by owner_approval; read by after_approval
    invoice: str      # written by operations; read by caller
    post: str         # written by marketing; read by caller
    done: list        # written by every worker; read by supervisor
    next: str         # written by supervisor; read by route


class Decision(BaseModel):
    next: Literal["marketing", "sales", "operations", "FINISH"]
    reason: str = Field(description="One short reason")


SUPERVISOR_PROMPT = """You manage the MandiMitra team. Choose who works next.
- marketing: the OWNER asks for a post, offer or promotion text (messages starting "Owner:").
- sales: a CUSTOMER asks a question or wants to order.
- operations: a complete order exists (has_order is true) and hasn't been processed.
- FINISH: the request has been fully handled.
Each worker acts at most once per request."""

decider = llm.with_structured_output(Decision) if llm is not None else None


def supervisor(state: TeamState) -> dict:
    done = state.get("done", [])
    if "approved" in state:
        nxt, why = "FINISH", "order handled"
    elif "marketing" in done:
        nxt, why = "FINISH", "post drafted"
    elif "sales" in done and not state.get("order"):
        nxt, why = "FINISH", "customer answered"
    elif "sales" in done and state.get("order"):
        nxt, why = "operations", "complete order needs owner approval"
    elif decider is not None:
        summary = {"message": state["message"], "done": done,
                   "has_order": "order" in state}
        d = decider.invoke([("system", SUPERVISOR_PROMPT),
                            ("human", json.dumps(summary))])
        nxt, why = d.next, d.reason
    else:
        if state["message"].strip().lower().startswith("owner:"):
            nxt, why = "marketing", "owner asked for a post"
        else:
            nxt, why = "sales", "customer message"
    log.info("supervisor -> %s (%s)", nxt, why)
    return {"next": nxt}


def route(state: TeamState) -> str:
    return state["next"]


def after_approval(state: TeamState) -> str:
    return "operations" if state["approved"] else "decline"


builder = StateGraph(TeamState)
for name, fn in [("supervisor", supervisor), ("sales", sales),
                 ("marketing", marketing), ("owner_approval", owner_approval),
                 ("operations", operations), ("decline", decline)]:
    builder.add_node(name, fn)
builder.add_edge(START, "supervisor")
builder.add_conditional_edges("supervisor", route, {
    "sales": "sales", "marketing": "marketing",
    "operations": "owner_approval",  # operations ALWAYS goes through the owner
    "FINISH": END})
builder.add_conditional_edges("owner_approval", after_approval,
                              {"operations": "operations", "decline": "decline"})
for name in ["sales", "marketing", "operations", "decline"]:
    builder.add_edge(name, "supervisor")  # everyone reports back
graph = builder.compile(checkpointer=InMemorySaver())
