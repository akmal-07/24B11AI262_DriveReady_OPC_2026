"""
Day 6 — Workflows, planning, and LangGraph
Business: MandiMitra (tomato / onion / banana, Tirupati–Chittoor).

The paper drawing becomes a LangGraph workflow. MandiState is a TypedDict
(one shared job card; nodes return only what they change). A classifier
with Literal intents routes each message: "order" (wants to buy), "price"
(asks the rate / stock), "policy" (pickup, payment, cancellation), "other"
(greetings / unrelated). Two focused agents handle price/policy and orders;
the graph has 4 nodes + 1 conditional edge, is drawn (mermaid text is
printed; draw_mermaid_png needs internet), and every path is tested with
streamed output.

Note: this graph has no conversation memory yet — each message is handled
on its own. Day 7 adds a checkpointer, so it remembers each customer and
can pause for the owner's approval.

Run (needs a key for the LLM classifier/agents; routing logic is offline):
    pip install -q langchain langchain-groq langgraph
    export GROQ_API_KEY="your-key-here"
    python task.py
"""

import os
from typing import Literal

from typing_extensions import TypedDict
from pydantic import BaseModel, Field

MODEL = "openai/gpt-oss-120b"
CATALOGUE = {"tomato": 18, "onion": 28, "banana": 35}  # sample Rs/kg
FLOOR = {"tomato": 14, "onion": 22, "banana": 28}      # sample Rs/kg
STOCK_KG = {"tomato": 400, "onion": 300, "banana": 150}


class MandiState(TypedDict, total=False):
    """Shared state. Comment: who writes it, who reads it.
    message: written by the caller (app / test); read by classify.
    intent:  written by classify; read by route.
    reply:   written by price / policy / order / other; read by the caller.
    order:   written by take_order when an order is complete; read by Day 7 approval.
    """
    message: str
    intent: str
    reply: str
    order: dict


class Intent(BaseModel):
    intent: Literal["order", "price", "policy", "other"] = Field(
        description="order = wants to buy or book produce; "
                    "price = asks the rate or stock; "
                    "policy = asks pickup, payment or cancellation; "
                    "other = greetings or anything unrelated to MandiMitra")


def classify_local(message: str) -> str:
    """Offline router (no LLM): used when no key is set, and as a fallback."""
    text = message.lower()
    # Price questions first: "rate enti?" is asking the rate, not ordering.
    if any(w in text for w in ("rate", "price", "rs", "stock", "dhara", "rate enti")):
        return "price"
    if any(w in text for w in ("deliver", "pickup", "pay", "cancel", "upi", "timing")):
        return "policy"
    if any(w in text for w in ("book", "order", "kavali", "buy", "want", "give me")):
        return "order"
    return "other"


def _price_reply(message: str) -> str:
    for crop in CATALOGUE:
        if crop in message.lower():
            return (f"{crop}: Rs {CATALOGUE[crop]}/kg (sample price), "
                    f"{STOCK_KG[crop]} kg in stock. Minimum order 10 kg. "
                    "Pickup only, Tirupati / Chittoor / Madanapalle.")
    return ("Tomato Rs 18/kg, onion Rs 28/kg, banana Rs 35/kg (sample prices). "
            "Minimum order 10 kg per crop. Pickup only.")


def _policy_reply(message: str) -> str:
    text = message.lower()
    if "cancel" in text:
        return "Cancellation is free up to 12 hours before pickup. After that, the advance is not refunded."
    if "pay" in text or "upi" in text:
        return "Payment is UPI on delivery at pickup. Orders above Rs 5,000 need a 50% advance by UPI."
    if "pickup" in text or "deliver" in text:
        return "Pickup only — Tirupati, Chittoor or Madanapalle, Monday to Saturday 7 am to 12 pm. We do not deliver."
    return "Pickup only, UPI on delivery, free cancellation up to 12 hours before pickup. What would you like to know?"


def build_graph(llm=None):
    """Build the LangGraph workflow. llm=None -> offline replies, no LLM calls."""
    from langgraph.graph import StateGraph, START, END

    classifier = llm.with_structured_output(Intent) if llm is not None else None

    def classify(state: MandiState) -> dict:
        if classifier is not None:
            return {"intent": classifier.invoke(state["message"]).intent}
        return {"intent": classify_local(state["message"])}

    def answer_price(state: MandiState) -> dict:
        return {"reply": _price_reply(state["message"])}

    def answer_policy(state: MandiState) -> dict:
        return {"reply": _policy_reply(state["message"])}

    def take_order(state: MandiState) -> dict:
        # Day 6: order-taking is a stub that asks for the missing details.
        # Day 7 turns it into the full Sales node with Pydantic extraction.
        return {"reply": ("To book, please tell me your name, crop, quantity in kg "
                          "and pickup date — e.g. 'I'm Ravi, 100 kg tomato for "
                          "tomorrow, pickup Tirupati'.")}

    def other(state: MandiState) -> dict:
        return {"reply": "Hello from MandiMitra! I can help with crop prices, stock, orders and pickup policies."}

    def route(state: MandiState) -> str:
        return state["intent"]

    builder = StateGraph(MandiState)
    builder.add_node("classify", classify)
    builder.add_node("price", answer_price)
    builder.add_node("policy", answer_policy)
    builder.add_node("order", take_order)
    builder.add_node("other", other)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges("classify", route,
                                  {"order": "order", "price": "price",
                                   "policy": "policy", "other": "other"})
    builder.add_edge("price", END)
    builder.add_edge("policy", END)
    builder.add_edge("order", END)
    builder.add_edge("other", END)
    return builder.compile()


def main() -> None:
    print("=== Paper drawing -> workflow ===")
    print("  question -> classify (diamond) -> price / policy / order / other")
    print("  order -> [Day 7: owner approval] -> save -> confirm")
    print("  Nodes: classify, price, policy, order, other (4 + classify = 5 nodes,")
    print("  1 conditional edge from classify).")

    llm = None
    if os.environ.get("GROQ_API_KEY"):
        try:
            from langchain_groq import ChatGroq
            llm = ChatGroq(model=MODEL, temperature=0.2)
            print("\n[LLM classifier active.]")
        except ImportError:
            print("\n[langchain-groq not installed — offline router used.]")
    else:
        print("\n[No GROQ_API_KEY — offline router used. Set the key for the LLM classifier.]")

    graph = build_graph(llm)

    print("\n=== Test every path (streamed output) ===")
    tests = [
        ("Do you deliver to my area?", "policy"),
        ("What is the tomato rate today?", "price"),
        ("I'm Ravi, book 100 kg tomato for tomorrow", "order"),
        ("Good morning!", "other"),
        ("I want to know if you can give me 100 kg tomato by tomorrow", "order or price?"),
        ("Tomato 100 kg kavali, rate enti?", "price"),
    ]
    for msg, expected in tests:
        print(f"\nCustomer: {msg}   (expected: {expected})")
        for step in graph.stream({"message": msg}, stream_mode="updates"):
            print("  ", step)
    print("\nHard messages: 'I want to know if you can give me 100 kg tomato by")
    print("tomorrow' can be a question or an order. If one is routed wrongly,")
    print("improve the Field(description=...) in Intent or add a few-shot")
    print("example (Day 2). The offline router above is a fallback only.")
    print("\nBefore Day 7: install Python + VS Code, open this repo there, and")
    print("list where the owner must say yes: before an order is saved, before")
    print("an invoice is sent, and before a below-target price is confirmed.")


if __name__ == "__main__":
    main()
