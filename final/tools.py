"""
MandiMitra (final) — tools.
The Day 8 tools, upgraded for the capstone: ChromaDB is persistent
(data/chroma), orders are logged to Google Sheets when configured
(local CSV fallback otherwise), and invoices are sent by Gmail when
configured (invoice text file + console print otherwise).

No credentials in this file. Everything secret comes from the environment:
  GROQ_API_KEY, SHEET_ID, GOOGLE_CREDENTIALS_JSON,
  GMAIL_USER, GMAIL_APP_PASSWORD, TELEGRAM_BOT_TOKEN.
See .env.example. Never commit .env or credentials.json.

SAMPLE PRICES: target / floor are seeded sample prices, NOT live mandi prices.
"""

import csv
import os
import smtplib
from email.message import EmailMessage

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed: keys are read from the environment instead

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_DATA_DIR = os.path.join(_BASE_DIR, "data")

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

llm = None
if os.environ.get("GROQ_API_KEY"):
    try:
        from langchain_groq import ChatGroq
        llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)
    except Exception:
        llm = None

# --- ChromaDB (persistent, git-ignored) ---
_faq = None
try:
    import chromadb
    _client = chromadb.PersistentClient(path=os.path.join(_DATA_DIR, "chroma"))
    _faq = _client.get_or_create_collection(name="mandimitra_facts")
    _faq.upsert(ids=list(FACTS.keys()), documents=list(FACTS.values()))
except Exception:
    _faq = None


def calculate_price(crop: str, qty: int, bid=None) -> dict:
    """Deterministic pricing — plain Python, never the LLM (see Day-4)."""
    crop = crop.lower().strip()
    if crop not in CATALOGUE:
        return {"ok": False, "message": f"'{crop}' is not sold. We have: {', '.join(CATALOGUE)}."}
    if qty < MIN_ORDER_KG:
        return {"ok": False, "message": f"Minimum order is {MIN_ORDER_KG} kg per crop."}
    target, floor = CATALOGUE[crop], FLOOR[crop]
    if bid is None:
        return {"ok": True, "target": target, "floor": floor,
                "message": f"{qty} kg {crop} at Rs {target}/kg = Rs {target * qty} (sample price)."}
    if bid < floor:
        return {"ok": False, "target": target, "floor": floor,
                "message": f"Rs {bid}/kg is below the floor of Rs {floor}/kg for {crop}. "
                           "We cannot sell at that price — sorry, please check with the owner."}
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


def save_order(order: dict, path: str = "") -> str:
    """Log an APPROVED order to Google Sheets, or to the local CSV fallback.

    Sheets needs SHEET_ID + GOOGLE_CREDENTIALS_JSON in the environment.
    The fallback is printed, not hidden, so a demo without Sheets still
    has an auditable record.
    """
    path = path or os.path.join(_DATA_DIR, "orders.csv")
    sheet_id = os.environ.get("SHEET_ID")
    creds = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    if creds and not os.path.isabs(creds) and not os.path.exists(creds):
        repo_creds = os.path.join(os.path.dirname(_BASE_DIR), creds)
        if os.path.exists(repo_creds):
            creds = repo_creds
    if sheet_id and creds:
        try:
            import gspread
            from google.oauth2.service_account import Credentials
            scopes = ["https://www.googleapis.com/auth/spreadsheets"]
            gc = gspread.authorize(
                Credentials.from_service_account_file(creds, scopes=scopes))
            ws = gc.open_by_key(sheet_id).sheet1
            ws.append_row([order["buyer_name"], order["crop"], order["qty"],
                           order["agreed_unit_price"], order["floor_price"],
                           order["total"], order["pickup_date"],
                           order["pickup_place"]])
            return "Saved to Google Sheets."
        except Exception as e:
            print(f"Sheets failed ({e}); falling back to local CSV.")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "buyer_name", "crop", "qty", "agreed_unit_price", "floor_price",
            "total", "pickup_date", "pickup_place"])
        if is_new:
            writer.writeheader()
        writer.writerow({k: order[k] for k in writer.fieldnames})
    return f"Saved locally to {path} (Sheets not configured)."


def build_invoice(order: dict) -> str:
    return (f"INVOICE · MandiMitra\n"
            f"Buyer: {order['buyer_name']}\n"
            f"Order: {order['qty']} kg {order['crop']} @ Rs {order['agreed_unit_price']}/kg "
            f"(floor Rs {order['floor_price']}/kg)\n"
            f"Total: Rs {order['total']}\n"
            f"Pickup: {order['pickup_date']}, {order['pickup_place']} (pickup only)\n"
            "Payment: UPI on delivery at pickup.\n"
            "Thank you for buying direct from the farm.")


def send_invoice(order: dict, buyer_email: str = "") -> str:
    """Send the invoice by Gmail (SMTP + app password), or save it locally.

    Gmail needs GMAIL_USER + GMAIL_APP_PASSWORD (app password from a project
    Gmail with 2-Step Verification on) and a buyer email address. Without
    them, the invoice is saved to data/invoice-<buyer>-<crop>.txt and printed,
    so the demo still shows the exact invoice text.
    """
    invoice = build_invoice(order)
    user = os.environ.get("GMAIL_USER")
    app_pw = os.environ.get("GMAIL_APP_PASSWORD")
    if user and app_pw and buyer_email:
        try:
            msg = EmailMessage()
            msg["From"] = user
            msg["To"] = buyer_email
            msg["Subject"] = f"MandiMitra invoice — {order['qty']} kg {order['crop']} (Rs {order['total']})"
            msg.set_content(invoice)
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
                smtp.login(user, app_pw)
                smtp.send_message(msg)
            return f"Invoice sent by Gmail to {buyer_email}."
        except Exception as e:
            print(f"Gmail failed ({e}); saving the invoice locally instead.")
    os.makedirs(_DATA_DIR, exist_ok=True)
    path = os.path.join(_DATA_DIR, f"invoice-{order['buyer_name'].lower()}-{order['crop']}.txt")
    with open(path, "w") as f:
        f.write(invoice)
    reason = "no buyer email provided" if (user and app_pw) else "Gmail not configured"
    return f"Invoice saved to {path} ({reason}). Invoice text:\n{invoice}"


# --- @tool wrappers ---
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
    def quote_price(crop: str, qty: int, bid: int) -> str:
        """Price a buyer's bid deterministically: refuse below the floor, counter between floor and target, accept at/above target. Use for any haggling; never invent a price."""
        return calculate_price(crop, qty, bid)["message"]

    @tool
    def search_facts(question: str) -> str:
        """Search MandiMitra's policies and FAQs: pickup, payment, cancellation, floor price, counter-offers, bundles, grading, stock, bulk orders, owner approval, mandis. Use for any policy question, not for prices or stock."""
        if _faq is not None:
            results = _faq.query(query_texts=[question], n_results=3)
            return "\n".join(results["documents"][0])
        hits = [v for k, v in FACTS.items() if k in question.lower()]
        return "\n".join(hits) if hits else "No matching fact found. I'll check with the owner."

except ImportError:
    def get_price(crop: str, qty: int = 1) -> str:  # type: ignore
        return calculate_price(crop, qty)["message"]

    def check_stock(crop: str, qty: int) -> str:  # type: ignore
        left = STOCK_KG.get(crop.lower().strip(), 0)
        return f"{left} kg in stock."

    def quote_price(crop: str, qty: int, bid: int) -> str:  # type: ignore
        return calculate_price(crop, qty, bid)["message"]

    def search_facts(question: str) -> str:  # type: ignore
        hits = [v for k, v in FACTS.items() if k in question.lower()]
        return "\n".join(hits) if hits else "No matching fact found. I'll check with the owner."
