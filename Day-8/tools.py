"""
Day 8 — tools for the MandiMitra team (adapted from the college Day 8 file).

Catalogue, prices, stock, facts (ChromaDB RAG), deterministic pricing with
floor + counter-offer + bundle, and save_order(). The LLM is created only
if GROQ_API_KEY is set; without it the tools still work offline and the
agents fall back to deterministic replies (see agents.py).

SAMPLE PRICES: target / floor are seeded sample prices, NOT live mandi prices.
"""

import csv
import os

try:
    from dotenv import load_dotenv
    load_dotenv()  # reads GROQ_API_KEY from .env (never committed)
except ImportError:
    pass  # python-dotenv not installed: keys are read from the environment instead

CATALOGUE = {"tomato": 18, "onion": 28, "banana": 35}  # sample Rs/kg
FLOOR = {"tomato": 14, "onion": 22, "banana": 28}      # sample Rs/kg
STOCK_KG = {"tomato": 400, "onion": 300, "banana": 150}
MIN_ORDER_KG = 10

FACTS = {
    "pickup": "Pickup only — Tirupati, Chittoor or Madanapalle, Monday to Saturday 7 am to 12 pm. We do not deliver.",
    "payment": "Payment is UPI on delivery at pickup. Orders above Rs 5,000 need a 50% advance by UPI.",
    "cancellation": "Cancellation is free up to 12 hours before pickup. After that, the advance is not refunded.",
    "floor": "The hard floor price is the lowest the owner will sell at. Below the floor, the agent must refuse politely.",
    "counter": "A bid between the floor and the target price gets a counter-offer at the midpoint price.",
    "bundle": "For 50 kg or more of tomato, the agent may offer a bundle: 20 kg onion at the floor price.",
    "grading": "Tomato is graded by eye at pickup: ripe red, firm, no soft spots. The buyer checks the crates at pickup.",
    "stock": "Stock is counted every morning after harvest. If stock runs out, the agent must say so and offer the next day.",
    "bulk": "Bulk orders of 100 kg or more need the owner's approval before the price is confirmed.",
    "approval": "The owner approves every order before it is saved or invoiced. Nothing is confirmed without approval.",
    "mandis": "The mandis we track are Madanapalle, Tirupati and Chittoor. MandiPredict gives a 7-day price forecast.",
    "minimum": "Minimum order is 10 kg per crop.",
}

# --- LLM (only if a key is set; tools work without it) ---
llm = None
if os.environ.get("GROQ_API_KEY"):
    try:
        from langchain_groq import ChatGroq
        llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)
    except Exception:
        llm = None

# --- ChromaDB facts (in-memory here; final/ uses a PersistentClient) ---
_faq = None
try:
    import chromadb
    _client = chromadb.Client()
    _faq = _client.get_or_create_collection(name="mandimitra_facts")
    _faq.upsert(ids=list(FACTS.keys()), documents=list(FACTS.values()))
except Exception:
    _faq = None


def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one APPROVED order to the orders file."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "buyer_name", "crop", "qty", "agreed_unit_price", "floor_price",
            "total", "pickup_date", "pickup_place"])
        if is_new:
            writer.writeheader()
        writer.writerow({k: order[k] for k in writer.fieldnames})


def calculate_price(crop: str, qty: int, bid=None) -> dict:
    """Deterministic pricing (see Day-4/task.py for the full rules)."""
    crop = crop.lower().strip()
    if crop not in CATALOGUE:
        return {"ok": False, "message": f"'{crop}' is not sold."}
    target, floor = CATALOGUE[crop], FLOOR[crop]
    if bid is None:
        return {"ok": True, "target": target, "floor": floor,
                "message": f"{qty} kg {crop} at Rs {target}/kg = Rs {target * qty} (sample price)."}
    if bid < floor:
        return {"ok": False, "target": target, "floor": floor,
                "message": f"Rs {bid}/kg is below our floor of Rs {floor}/kg for {crop}."}
    if bid >= target:
        return {"ok": True, "target": target, "floor": floor, "agreed": target,
                "total": target * qty,
                "message": f"Agreed at Rs {target}/kg: {qty} kg {crop} = Rs {target * qty}."}
    counter = (bid + target) // 2
    bundle = ({"crop": "onion", "qty": 20, "unit_price": FLOOR["onion"]}
              if crop == "tomato" and qty >= 50 else None)
    return {"ok": True, "target": target, "floor": floor, "counter": counter,
            "counter_total": counter * qty, "bundle": bundle,
            "message": (f"Rs {bid}/kg is below our target of Rs {target}/kg. "
                        f"We can do Rs {counter}/kg"
                        + (" if you also take 20 kg onion at floor price." if bundle else "."))}


# --- @tool wrappers (Day 4–5 tools, reused by the team) ---
try:
    from langchain.tools import tool

    @tool
    def get_price(crop: str, qty: int = 1) -> str:
        """Get today's sample price in rupees for qty kg of a crop (tomato, onion or banana). Use for any price question; never guess prices."""
        return calculate_price(crop, qty)["message"]

    @tool
    def check_stock(crop: str, qty: int) -> str:
        """Check whether qty kg of a crop is in stock. Use before promising an order."""
        left = STOCK_KG.get(crop.lower().strip(), 0)
        return (f"Yes — {left} kg in stock." if qty <= left
                else f"Only {left} kg in stock; {qty} kg is not available.")

    @tool
    def search_facts(question: str) -> str:
        """Search MandiMitra's policies and FAQs: pickup, payment, cancellation, floor price, counter-offers, bundles, grading, stock, bulk orders, owner approval, mandis. Use for any policy question, not for prices or stock."""
        if _faq is not None:
            results = _faq.query(query_texts=[question], n_results=3)
            return "\n".join(results["documents"][0])
        # Offline fallback: keyword match over the facts dict.
        hits = [v for k, v in FACTS.items() if k in question.lower()]
        return "\n".join(hits) if hits else "No matching fact found. I'll check with the owner."

    @tool
    def quote_price(crop: str, qty: int, bid: int) -> str:
        """Price a buyer's bid deterministically: refuse below the floor, counter between floor and target, accept at/above target. Use for any haggling; never invent a price."""
        return calculate_price(crop, qty, bid)["message"]

except ImportError:  # langchain not installed: tools are still importable as plain functions
    def get_price(crop: str, qty: int = 1) -> str:  # type: ignore
        return calculate_price(crop, qty)["message"]

    def check_stock(crop: str, qty: int) -> str:  # type: ignore
        left = STOCK_KG.get(crop.lower().strip(), 0)
        return f"{left} kg in stock."

    def search_facts(question: str) -> str:  # type: ignore
        hits = [v for k, v in FACTS.items() if k in question.lower()]
        return "\n".join(hits) if hits else "No matching fact found. I'll check with the owner."

    def quote_price(crop: str, qty: int, bid: int) -> str:  # type: ignore
        return calculate_price(crop, qty, bid)["message"]
