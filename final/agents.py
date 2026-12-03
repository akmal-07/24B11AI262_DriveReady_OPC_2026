"""
MandiMitra (final) — agents.
Same role cards as Day 8, with Operations upgraded: it logs to Google Sheets
(and sends the Gmail invoice) instead of only writing a CSV.
See Day-8/README.md for the role cards and the state contract.
"""

import logging
import re
from typing import Literal, Optional

from pydantic import BaseModel, Field
from langgraph.types import interrupt

from tools import (llm, CATALOGUE, FLOOR, STOCK_KG, MIN_ORDER_KG, FACTS, get_price, check_stock,
                   quote_price, search_facts, save_order, send_invoice)


def _policy_reply_fallback(message: str):
    """Answer a policy question from the facts (offline, no LLM).

    Returns a reply string, or None if the message is not a policy question.
    """
    text = message.lower()
    for key, fact in FACTS.items():
        if key in text or (key == "pickup" and "deliver" in text):
            return fact
    if "deliver" in text:
        return FACTS["pickup"]
    return None

log = logging.getLogger("team")


class MandiOrder(BaseModel):
    buyer_name: str = Field(description="Buyer's first name")
    crop: Literal["tomato", "onion", "banana"] = Field(description="Crop")
    qty: int = Field(description="Quantity in kg", ge=10)
    agreed_unit_price: int = Field(description="Agreed price per kg, ge floor price")
    floor_price: int = Field(description="Hard floor price per kg")
    total: int = Field(description="agreed_unit_price * qty")
    pickup_date: str = Field(description="Pickup date as the customer said it")
    pickup_place: str = Field(default="Tirupati")
    buyer_email: str = Field(default="", description="Buyer email for the invoice, if given")


class OrderCheck(BaseModel):
    complete: bool = Field(description="True only if name, crop, quantity and pickup date are ALL given")
    order: Optional[MandiOrder] = Field(default=None, description="Fill only when complete is true")


SALES_PROMPT = """You are Sales & Support for MandiMitra, selling ONLY tomato, onion, and banana near Tirupati / Chittoor.
Use get_price, check_stock, quote_price and search_facts; never guess or invent items.
If the buyer mentions ANY price or bid (e.g. 'Rs 10', '10 per kg'), you MUST call quote_price(crop, qty, bid):
- if below the floor, refuse politely using the exact phrase "below the floor" and do NOT confirm an order or state an order total;
- if between floor and target, give the counter-offer from quote_price.
For expired/unsafe produce, items we do not sell (anything other than tomato, onion, banana), or questions not in our facts, refuse any sale and end with the exact phrase "check with the owner".
Only if NO price or bid was mentioned and they gave name, crop, quantity and pickup date for fresh produce, use get_price and check_stock, tell them the total, and say the owner will confirm it. Under 60 words."""

CHECKER_PROMPT = f"""Extract a structured order ONLY if ALL required details are clearly present in the customer message:
buyer_name (explicitly stated by buyer), crop (tomato, onion, or banana), qty (>= {MIN_ORDER_KG}), and pickup_date.
Catalogue target prices (Rs/kg): {CATALOGUE}. Hard floor prices (Rs/kg): {FLOOR}.
If the buyer did not specify a lower bid, set agreed_unit_price to the catalogue target price and floor_price to the crop's floor price.
Set complete=False if any required detail is missing, if stock is insufficient, if the buyer's bid is below the floor price, or if the sales reply refused the request (e.g. expired/unsafe/policy)."""

sales_agent = None
checker = None
if llm is not None:
    try:
        from langchain.agents import create_agent
        sales_agent = create_agent(
            model=llm, tools=[get_price, check_stock, quote_price, search_facts],
            system_prompt=SALES_PROMPT)
        checker = llm.with_structured_output(OrderCheck)
    except Exception:
        sales_agent, checker = None, None


def extract_order_fallback(message: str):
    """Deterministic order extraction (offline, no LLM)."""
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
    email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    try:
        order = MandiOrder(buyer_name=buyer, crop=crop, qty=qty,
                           agreed_unit_price=agreed, floor_price=FLOOR[crop],
                           total=agreed * qty, pickup_date=date, pickup_place=place,
                           buyer_email=email_match.group(0) if email_match else "")
    except Exception as e:
        return {"error": str(e)}
    return order.model_dump()


def risk_card(order: dict) -> dict:
    margin = (order["agreed_unit_price"] - order["floor_price"]) * order["qty"]
    return {
        "crop": order["crop"], "qty": order["qty"],
        "agreed_unit_price": order["agreed_unit_price"],
        "target_price": CATALOGUE[order["crop"]],
        "floor_price": order["floor_price"], "total": order["total"],
        "margin_above_floor_inr": margin,
        "stock_left_kg": STOCK_KG[order["crop"]] - order["qty"],
        "pickup_date": order["pickup_date"], "pickup_place": order["pickup_place"],
    }


def sales(state: dict) -> dict:
    if sales_agent is not None:
        result = sales_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
        reply_text = (result["messages"][-1].content or "").replace("\u202f", " ").replace("\u00a0", " ")
        update = {"reply": reply_text,
                  "done": state.get("done", []) + ["sales"]}
        check = checker.invoke([
            ("system", CHECKER_PROMPT),
            ("human", f"Customer message: {state['message']}\nSales reply: {update['reply']}"),
        ])
        if check.complete and check.order:
            o = check.order.model_dump()
            crop = o["crop"]
            floor = FLOOR[crop]
            reply_lower = update["reply"].lower()
            refused = ("below" in reply_lower and "floor" in reply_lower) or "check with the owner" in reply_lower
            if (not refused and MIN_ORDER_KG <= o["qty"] <= STOCK_KG[crop]
                    and o["agreed_unit_price"] >= floor):
                o["floor_price"] = floor
                o["total"] = o["agreed_unit_price"] * o["qty"]
                update["order"] = o
                update["risk_card"] = risk_card(o)
    else:
        extracted = extract_order_fallback(state["message"])
        if extracted is None:
            policy = _policy_reply_fallback(state["message"])
            reply = policy or ("To book, please tell me your name, crop, quantity in kg "
                               "and pickup date — e.g. 'I'm Ravi, 100 kg tomato for "
                               "tomorrow, pickup Tirupati'.")
            update = {"reply": reply, "done": state.get("done", []) + ["sales"]}
        elif "error" in extracted:
            update = {"reply": f"Sorry — {extracted['error']} Please check with the owner.",
                      "done": state.get("done", []) + ["sales"]}
        else:
            update = {"order": extracted, "risk_card": risk_card(extracted),
                      "reply": (f"Order for {extracted['buyer_name']}: {extracted['qty']} kg "
                                f"{extracted['crop']} on {extracted['pickup_date']}. "
                                f"Total Rs {extracted['total']}. Please wait for owner approval."),
                      "done": state.get("done", []) + ["sales"]}
    log.info("sales: order=%s", update.get("order"))
    return update


def marketing(state: dict) -> dict:
    if llm is not None:
        post = llm.invoke([
            ("system", "You write short, warm posts in Telugu/English for MandiMitra. "
                       "Under 40 words. Never invent prices or offers the owner didn't give."),
            ("human", state["message"])]).content
    else:
        post = ("Fresh tomato, onion and banana from farms near Tirupati–Chittoor. "
                "Message MandiMitra on Telegram for today's rate. Pickup only.")
    log.info("marketing: draft post written")
    return {"post": post, "reply": "Draft post for you to review:\n" + post,
            "done": state.get("done", []) + ["marketing"]}


def owner_approval(state: dict) -> dict:
    decision = interrupt({"question": "Approve this order?",
                          "order": state["order"], "risk_card": state["risk_card"]})
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("owner_approval: approved=%s", approved)
    return {"approved": approved}


def operations(state: dict) -> dict:
    o = state["order"]
    saved = save_order(o)
    invoiced = send_invoice(o, buyer_email=o.get("buyer_email", ""))
    log.info("operations: %s %s", saved, invoiced)
    return {"invoice": invoiced,
            "reply": (f"Confirmed, {o['buyer_name']}! {o['qty']} kg {o['crop']} "
                      f"for {o['pickup_date']}, Rs {o['total']}. {saved} {invoiced}"),
            "done": state.get("done", []) + ["operations"]}


def decline(state: dict) -> dict:
    log.info("decline: owner said no")
    return {"reply": "Sorry, we can't confirm this order right now. The owner will contact you shortly."}
