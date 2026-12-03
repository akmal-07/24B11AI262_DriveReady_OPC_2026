"""
Day 7 — VS Code, hand-offs, and owner approval (MandiMitra graph).

Sales & Support talks to the customer, Operations records the order, and
the owner approves in between — nothing is saved or invoiced without a yes.
Adapted from the college Day 7 / Drive bakery template:
Sales -> owner_approval (interrupt) -> Operations / decline, with a
MemorySaver/InMemorySaver checkpointer and one thread per order.

Risk Card (ShelfZero mechanism, adopted into MandiMitra): the interrupt
carries the order plus agreed price vs floor, margin above the floor in Rs,
and stock left after this order, so the owner makes a real decision.
Margin here = (agreed - floor) * qty, i.e. the amount above the hard floor —
not profit after costs, which we do not know.

SAMPLE PRICES: target / floor are seeded sample prices, NOT live mandi prices.
"""

import csv
import os
import re

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from typing_extensions import TypedDict
from pydantic import BaseModel, Field

CATALOGUE = {"tomato": 18, "onion": 28, "banana": 35}  # sample Rs/kg
FLOOR = {"tomato": 14, "onion": 22, "banana": 28}      # sample Rs/kg
STOCK_KG = {"tomato": 400, "onion": 300, "banana": 150}


class MandiOrder(BaseModel):
    """The Pydantic model that crosses the hand-off from Sales to Operations."""
    buyer_name: str = Field(description="Buyer's first name")
    crop: str = Field(description="Crop: tomato, onion or banana")
    qty: int = Field(description="Quantity in kg", ge=10)
    agreed_unit_price: int = Field(description="Agreed price per kg, ge floor price")
    floor_price: int = Field(description="Hard floor price per kg")
    total: int = Field(description="agreed_unit_price * qty")
    pickup_date: str = Field(description="Pickup date as the customer said it")
    pickup_place: str = Field(default="Tirupati")


class MandiState(TypedDict, total=False):
    message: str        # written by caller; read by sales
    order: dict         # written by sales; read by owner_approval + operations
    approved: bool      # written by owner_approval; read by after_approval
    reply: str          # written by operations / decline; read by caller
    risk_card: dict     # written by sales; read by owner_approval


def extract_order(message: str):
    """Extract an order from a plain message (offline fallback).

    The full Sales agent (LLM + tools) is in final/agents.py; this
    deterministic extractor keeps Day 7 testable without an API key and
    is what the graph uses when no key is set. Returns a MandiOrder
    dict, or None if the message is not a complete order.
    """
    text = message.lower()
    crop = next((c for c in CATALOGUE if c in text), None)
    if crop is None:
        return None
    qty_match = re.search(r"(\d+)\s*kg", text)
    if not qty_match:
        return None
    qty = int(qty_match.group(1))
    name_match = re.search(r"(?:i'?m|my name is|name)\s+([a-z]+)", text)
    buyer = name_match.group(1).capitalize() if name_match else "Buyer"
    price_match = re.search(r"rs\s*(\d+)", text)
    agreed = int(price_match.group(1)) if price_match else CATALOGUE[crop]
    if agreed < FLOOR[crop]:
        return {"error": f"Rs {agreed}/kg is below the floor of Rs {FLOOR[crop]}/kg for {crop}."}
    date = "tomorrow" if "tomorrow" in text or "repu" in text else "today"
    place = next((p for p in ("Tirupati", "Chittoor", "Madanapalle")
                  if p.lower() in text), "Tirupati")
    try:
        order = MandiOrder(buyer_name=buyer, crop=crop, qty=qty,
                           agreed_unit_price=agreed, floor_price=FLOOR[crop],
                           total=agreed * qty, pickup_date=date,
                           pickup_place=place)
    except Exception as e:
        return {"error": str(e)}
    return order.model_dump()


def risk_card(order: dict) -> dict:
    """Build the Owner Risk Card for an order (deterministic)."""
    margin = (order["agreed_unit_price"] - order["floor_price"]) * order["qty"]
    stock_left = STOCK_KG[order["crop"]] - order["qty"]
    return {
        "crop": order["crop"], "qty": order["qty"],
        "agreed_unit_price": order["agreed_unit_price"],
        "target_price": CATALOGUE[order["crop"]],
        "floor_price": order["floor_price"],
        "total": order["total"],
        "margin_above_floor_inr": margin,
        "stock_left_kg": stock_left,
        "pickup_date": order["pickup_date"],
        "pickup_place": order["pickup_place"],
    }


def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one APPROVED order to the orders file. Call only after approval."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "buyer_name", "crop", "qty", "agreed_unit_price", "floor_price",
            "total", "pickup_date", "pickup_place"])
        if is_new:
            writer.writeheader()
        writer.writerow({k: order[k] for k in writer.fieldnames})


def sales(state: MandiState) -> dict:
    """Sales & Support: talk to the customer, extract the order, build the Risk Card."""
    result = extract_order(state["message"])
    if result is None:
        return {"reply": ("To book, please tell me your name, crop, quantity in kg "
                          "and pickup date — e.g. 'I'm Ravi, 100 kg tomato for "
                          "tomorrow, pickup Tirupati'.")}
    if "error" in result:
        return {"reply": f"Sorry — {result['error']} Please check with the owner."}
    return {"order": result, "risk_card": risk_card(result),
            "reply": (f"Order for {result['buyer_name']}: {result['qty']} kg "
                      f"{result['crop']} on {result['pickup_date']}. "
                      f"Total Rs {result['total']}. Please wait for owner approval.")}


def owner_approval(state: MandiState) -> dict:
    """Pause and ask the owner. The interrupt carries the Risk Card."""
    decision = interrupt({"question": "Approve this order?",
                          "order": state["order"], "risk_card": state["risk_card"]})
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def operations(state: MandiState) -> dict:
    """Operations: save ONLY after a yes, then confirm."""
    o = state["order"]
    save_order(o)
    return {"reply": (f"Confirmed, {o['buyer_name']}! {o['qty']} kg {o['crop']} "
                      f"for {o['pickup_date']}, Rs {o['total']}. "
                      "Pickup at " + o["pickup_place"] + ". Payment UPI on delivery.")}


def decline(state: MandiState) -> dict:
    return {"reply": "Sorry, we can't confirm this order right now. The owner will contact you shortly."}


def after_approval(state: MandiState) -> str:
    return "operations" if state["approved"] else "decline"


builder = StateGraph(MandiState)
builder.add_node("sales", sales)
builder.add_node("owner_approval", owner_approval)
builder.add_node("operations", operations)
builder.add_node("decline", decline)
builder.add_edge(START, "sales")
builder.add_edge("sales", "owner_approval")
builder.add_conditional_edges("owner_approval", after_approval,
                              {"operations": "operations", "decline": "decline"})
builder.add_edge("operations", END)
builder.add_edge("decline", END)
graph = builder.compile(checkpointer=InMemorySaver())
