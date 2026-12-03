"""
Day 4 — Tools, structured output, and Google Sheets
Business: MandiMitra (tomato / onion / banana, Tirupati–Chittoor).

The two Day 3 homework functions become @tool s, plus the ShelfZero
mechanics adopted into MandiMitra: a deterministic calculate_price() with
a hard floor price, and a counter-offer (with a bundle) when a buyer's bid
is below target but above the floor. The LLM never invents a price — it
must call the tools. A Pydantic Order is the one record, tested on messy
messages with with_structured_output, and log_order() saves it to Google
Sheets when credentials are configured, or to a local CSV fallback
(data/orders.csv) when they are not, so the code runs in the demo.

SAMPLE PRICES: target / floor prices below are seeded sample prices,
NOT live Agmarknet prices. The floor is the hard minimum the owner set;
below it, the agent must refuse politely, never sell.

Run (needs a key for the agent part; tools + Pydantic run offline):
    pip install -q langchain langchain-groq gspread google-auth
    export GROQ_API_KEY="your-key-here"
    # Optional, for real Sheets logging:
    #   export SHEET_ID="your-google-sheet-id"
    #   export GOOGLE_CREDENTIALS_JSON="path/to/credentials.json"  (never commit this file)
    python task.py
"""

import csv
import os
from typing import Optional

from pydantic import BaseModel, Field

MODEL = "openai/gpt-oss-120b"

# --- Catalogue: target and floor price per kg (Rs). SAMPLE only. ---
CATALOGUE = {"tomato": 18, "onion": 28, "banana": 35}
FLOOR = {"tomato": 14, "onion": 22, "banana": 28}
STOCK_KG = {"tomato": 400, "onion": 300, "banana": 150}
MIN_ORDER_KG = 10
PICKUP_PLACES = ["Tirupati", "Chittoor", "Madanapalle"]


class Order(BaseModel):
    """One MandiMitra order — the record that crosses from Sales to Operations."""
    buyer_name: str = Field(description="Buyer's first name")
    crop: str = Field(description="Crop: tomato, onion or banana")
    qty: int = Field(description="Quantity in kg", ge=MIN_ORDER_KG)
    agreed_unit_price: int = Field(description="Agreed price per kg in rupees, ge floor price")
    floor_price: int = Field(description="Hard floor price per kg in rupees")
    total: int = Field(description="agreed_unit_price * qty")
    pickup_date: str = Field(description="Pickup date as the customer said it")
    pickup_place: str = Field(default="Tirupati",
                              description="Pickup place: Tirupati, Chittoor or Madanapalle")


def _norm(crop: str) -> str:
    return crop.lower().strip()


def calculate_price(crop: str, qty: int, bid: Optional[int] = None) -> dict:
    """Deterministic pricing — plain Python, never the LLM.

    Returns a dict with target, floor, counter-offer and bundle.
    Rules: bid below floor -> refuse. Bid at/above target -> target price.
    Bid between floor and target -> counter at the midpoint, and if the
    order is 50+ kg of tomato, offer a bundle: 20 kg onion at floor price.
    """
    crop = _norm(crop)
    if crop not in CATALOGUE:
        return {"ok": False, "message": f"'{crop}' is not sold. We have: {', '.join(CATALOGUE)}."}
    if qty < MIN_ORDER_KG:
        return {"ok": False, "message": f"Minimum order is {MIN_ORDER_KG} kg per crop."}
    target, floor = CATALOGUE[crop], FLOOR[crop]
    if bid is None:
        return {"ok": True, "crop": crop, "qty": qty, "target": target,
                "floor": floor, "total_target": target * qty,
                "message": f"{qty} kg {crop} at Rs {target}/kg = Rs {target * qty} (target price)."}
    if bid < floor:
        return {"ok": False, "crop": crop, "qty": qty, "target": target,
                "floor": floor,
                "message": f"Rs {bid}/kg is below our floor of Rs {floor}/kg for {crop}. "
                           "We cannot sell at that price — sorry, please check with the owner."}
    if bid >= target:
        return {"ok": True, "crop": crop, "qty": qty, "target": target,
                "floor": floor, "agreed": target, "total": target * qty,
                "message": f"Agreed at Rs {target}/kg: {qty} kg {crop} = Rs {target * qty}."}
    counter = (bid + target) // 2
    bundle = None
    if crop == "tomato" and qty >= 50:
        bundle = {"crop": "onion", "qty": 20, "unit_price": FLOOR["onion"],
                  "total": 20 * FLOOR["onion"]}
    return {"ok": True, "crop": crop, "qty": qty, "target": target,
            "floor": floor, "counter": counter, "counter_total": counter * qty,
            "bundle": bundle,
            "message": (f"Rs {bid}/kg is below our target of Rs {target}/kg. "
                        f"We can do Rs {counter}/kg"
                        + (f" if you also take 20 kg onion at Rs {FLOOR['onion']}/kg."
                           if bundle else "."))}


def get_today_price(crop: str, qty: int = 1) -> str:
    """Return today's sample price for a crop (deterministic, offline)."""
    result = calculate_price(crop, qty)
    return result["message"]


def check_stock(crop: str, qty: int) -> str:
    """Return whether qty kg of a crop is in the (sample) stock."""
    crop = _norm(crop)
    if crop not in STOCK_KG:
        return f"'{crop}' is not sold. We have: {', '.join(STOCK_KG)}."
    left = STOCK_KG[crop]
    if qty <= left:
        return f"Yes — {left} kg {crop} in stock, {qty} kg is available."
    return f"Only {left} kg {crop} in stock; {qty} kg is not available."


def _save_local(order: Order) -> str:
    """Fallback when Google Sheets is not configured: append to data/orders.csv."""
    os.makedirs("data", exist_ok=True)
    path = "data/orders.csv"
    is_new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "buyer_name", "crop", "qty", "agreed_unit_price", "floor_price",
            "total", "pickup_date", "pickup_place"])
        if is_new:
            writer.writeheader()
        writer.writerow(order.model_dump())
    return f"Saved locally to {path} (Sheets not configured)."


def log_order(order: Order) -> str:
    """Save a confirmed order to Google Sheets, or to the local CSV fallback.

    Only call this AFTER the owner has approved (Day 7). Sheets needs
    SHEET_ID and GOOGLE_CREDENTIALS_JSON set in the environment; the
    credentials file itself is never committed.
    """
    sheet_id = os.environ.get("SHEET_ID")
    creds = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    if not sheet_id or not creds:
        return _save_local(order)
    try:
        import gspread
        from google.oauth2.service_account import Credentials
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        gc = gspread.authorize(
            Credentials.from_service_account_file(creds, scopes=scopes))
        ws = gc.open_by_key(sheet_id).sheet1
        ws.append_row([order.buyer_name, order.crop, order.qty,
                       order.agreed_unit_price, order.floor_price,
                       order.total, order.pickup_date, order.pickup_place])
        return "Saved to Google Sheets."
    except Exception as e:  # Sheets failed: do not lose the order, fall back
        return f"Sheets failed ({e}); " + _save_local(order)


def make_order(buyer_name: str, crop: str, qty: int, agreed: int,
               pickup_date: str, pickup_place: str = "Tirupati") -> Order:
    """Build and validate an Order; raises ValueError on bad data."""
    crop = _norm(crop)
    if crop not in CATALOGUE:
        raise ValueError(f"Unknown crop: {crop}")
    if agreed < FLOOR[crop]:
        raise ValueError(
            f"Agreed price Rs {agreed}/kg is below the floor of Rs {FLOOR[crop]}/kg.")
    return Order(buyer_name=buyer_name, crop=crop, qty=qty,
                 agreed_unit_price=agreed, floor_price=FLOOR[crop],
                 total=agreed * qty, pickup_date=pickup_date,
                 pickup_place=pickup_place)


def main() -> None:
    print("=== 1. Tools (offline, deterministic) ===")
    print(get_today_price("tomato", 100))
    print(check_stock("tomato", 100))
    print(check_stock("tomato", 999))
    print(calculate_price("tomato", 100, bid=12)["message"])   # below floor: refuse
    print(calculate_price("tomato", 100, bid=16)["message"])   # counter + bundle
    print(calculate_price("tomato", 100, bid=20)["message"])   # at/above target

    print("\n=== 2. Pydantic Order on 5 messy messages ===")
    messy = [
        ("Ravi", "Tomato", 100, 18, "tomorrow", "Tirupati"),
        ("sravani", "ONION", 50, 25, "tomorrow", "Chittoor"),
        ("Kiran", "banana", 10, 35, "tomorrow", "Madanapalle"),
        ("Ravi", "donut", 5, 100, "tomorrow", "Tirupati"),   # bad crop
        ("Ravi", "tomato", 100, 10, "tomorrow", "Tirupati"),  # below floor
    ]
    for name, crop, qty, price, date, place in messy:
        try:
            order = make_order(name, crop, qty, price, date, place)
            print(f"  OK   {order.model_dump()}")
            print("       ->", log_order(order))
        except Exception as e:
            print(f"  REJECT {name} {crop} {qty}kg @ Rs {price}: {e}")

    print("\n=== 3. Break-it test (do this, then change it back) ===")
    print("Rename get_today_price to 'tool1' with docstring 'does stuff'.")
    print("Does the agent still pick it correctly? It should not — a good")
    print("tool needs a snake_case name and a docstring that says when to")
    print("use it. That is why the @tool docstrings above are specific.")

    if not os.environ.get("GROQ_API_KEY"):
        print("\n[No GROQ_API_KEY — agent part skipped. Tools + Pydantic above")
        print(" ran offline. Set the key and re-run for the agent trace.]")
        return
    try:
        from langchain_groq import ChatGroq
        from langchain.agents import create_agent
        from langchain.tools import tool
    except ImportError:
        print("\n[langchain / langchain-groq not installed.]")
        return

    @tool
    def get_price_tool(crop: str, qty: int = 1) -> str:
        """Get today's sample price in rupees for qty kg of a crop (tomato, onion or banana). Use for any price question; never guess prices."""
        return get_today_price(crop, qty)

    @tool
    def check_stock_tool(crop: str, qty: int) -> str:
        """Check whether qty kg of a crop is in stock. Use before promising an order."""
        return check_stock(crop, qty)

    @tool
    def log_order_tool(buyer_name: str, crop: str, qty: int, agreed_unit_price: int,
                       pickup_date: str, pickup_place: str = "Tirupati") -> str:
        """Save a confirmed order. Use only when the buyer has given name, crop, quantity, agreed price and pickup date. Do not use before owner approval in the real flow (Day 7)."""
        try:
            return log_order(make_order(buyer_name, crop, qty, agreed_unit_price,
                                        pickup_date, pickup_place))
        except Exception as e:
            return f"Could not save the order: {e}. Ask the buyer to correct it."

    llm = ChatGroq(model=MODEL, temperature=0.2)
    system = """ROLE: You are the friendly order assistant for MandiMitra.
FACTS: Pickup only, in Tirupati / Chittoor / Madanapalle. Payment is UPI on delivery.
RULES: Always use get_price_tool for prices and check_stock_tool for stock; never guess them.
Before log_order_tool, make sure you have name, crop, quantity, agreed price and pickup date; ask if missing.
After saving, read the order back with the total.
FORMAT: Under 60 words, friendly, English or Telugu matching the customer."""
    agent = create_agent(model=llm, tools=[get_price_tool, check_stock_tool,
                                           log_order_tool], system_prompt=system)
    history = []

    def chat(text: str) -> str:
        nonlocal history
        try:
            result = agent.invoke({"messages": history + [{"role": "user", "content": text}]})
            history = result["messages"]
            return history[-1].content
        except Exception as e:
            print("Agent error:", e)
            return "Sorry, I'm a little busy. Please try again in a minute."

    print("\n=== 4. Agent trace ===")
    print(chat("Are tomato and onion in stock? How much is 100 kg tomato?"))
    print(chat("I'm Ravi. Please book 100 kg tomato at Rs 18/kg for tomorrow, pickup Tirupati."))
    print("\nTrace (question -> tool calls -> tool results -> answers):")
    for m in history:
        m.pretty_print()
    print("\nTest it like a customer: ask for a 'donut' (not sold), order")
    print("without a date, and order 5 kg (below the 10 kg minimum). In each")
    print("case the agent should ask or explain, and nothing wrong should")
    print("appear in the sheet / CSV. Add these as new rows in Day-3 tests.csv.")


if __name__ == "__main__":
    main()
