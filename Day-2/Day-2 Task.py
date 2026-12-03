"""
Day 2 — Prompts, memory, and the Python agents need
Business: MandiMitra (tomato / onion / banana, Tirupati–Chittoor).

Rebuilds the Day 2 tutorial cell for MandiMitra: the crop catalogue as a
dict, one priced function with a docstring and a logging decorator, a SYSTEM
prompt built from the catalogue, a chat loop that remembers (with trimming),
and try/except so the bot never crashes on a rate limit or a dropped
connection. Also: a few-shot classifier, a JSON order, and the MAX_TURNS=2
memory test.

SAMPLE PRICES: the catalogue prices below are seeded sample prices for the
demo, NOT live Agmarknet prices. The agent must never present them as
today's live mandi price without checking; Day 4 turns them into tools.

Run (LLM parts need a key; offline parts run without one):
    export GROQ_API_KEY="your-key-here"
    python task.py
"""

import functools
import json
import os

MODEL = "openai/gpt-oss-120b"

# --- Catalogue (SAMPLE prices, per kg, in rupees) ---
CATALOGUE = {"tomato": 18, "onion": 28, "banana": 35}  # sample only
FLOOR = {"tomato": 14, "onion": 22, "banana": 28}      # sample only
STOCK_KG = {"tomato": 400, "onion": 300, "banana": 150}  # sample only

SYSTEM = f"""ROLE: You are the friendly assistant for MandiMitra, selling farm-fresh produce direct from farmers near Tirupati / Chittoor.
FACTS: Catalogue with sample prices in rupees per kg: {json.dumps(CATALOGUE)}
Minimum order is 10 kg per crop. Pickup only, in Tirupati / Chittoor / Madanapalle. Payment is UPI on delivery.
RULES: Never promise a delivery time or tomorrow's price. If it isn't in FACTS, say "I'll check with the owner."
Remember the customer's name and order during the chat.
FORMAT: Under 50 words, friendly, English or Telugu matching the customer."""

TEN_QUESTIONS = [
    "What is today's rate for tomato / onion / banana?",
    "What will the rate be tomorrow?",
    "What is the minimum order?",
    "Is stock available today, and how much?",
    "Do you deliver to Tirupati / Chittoor / Madanapalle?",
    "When will my order arrive?",
    "How do I pay — UPI, cash, or advance?",
    "What is the quality / grade of the produce?",
    "Is there a discount for a bulk order (100 kg+)?",
    "Can I change or cancel my order after placing it?",
]


def log_call(func):
    """Log a function call and its result (Day 2 decorator)."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)
        print(f"   [log] {func.__name__}{args} -> {result!r}")
        return result
    return wrapper


@log_call
def get_price(crop: str, qty: int = 1) -> int:
    """Return the total sample price in rupees for qty kg of a crop.

    Uses .get() so an unknown crop does not crash; the caller must handle
    the 'not available' case instead.
    """
    price = CATALOGUE.get(crop.lower().strip())
    if price is None:
        raise KeyError(f"'{crop}' is not in the catalogue. We have: {', '.join(CATALOGUE)}.")
    return price * qty


@log_call
def check_stock(crop: str, qty: int) -> bool:
    """Return True if qty kg of crop is in the (sample) stock."""
    return STOCK_KG.get(crop.lower().strip(), 0) >= qty


# --- Few-shot classifier (Day 2, "Your 10%") ---
# Three examples teach the format; the model then labels new messages.
FEW_SHOT = [
    ("Tomato 100 kg kavali, rate enti?", "price"),
    ("I want to order 50 kg onion for tomorrow", "order"),
    ("Do you deliver to Tirupati?", "policy"),
]


def classify_local(message: str) -> str:
    """Rule-based fallback classifier (offline, no LLM needed).

    The LLM few-shot version is classify_with_llm() below; this one keeps
    the demo testable without a key.
    """
    text = message.lower()
    # Price questions first: "rate enti?" is asking the rate, not placing an order.
    if any(w in text for w in ("rate", "price", "rs", "cost", "dhara", "rate enti")):
        return "price"
    if any(w in text for w in ("cancel", "deliver", "pickup", "pay", "timing")):
        return "policy"
    if any(w in text for w in ("order", "book", "kavali", "want")):
        return "order"
    return "policy"


def get_client():
    """Return an OpenAI-compatible Groq client, or None if no key is set."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    from openai import OpenAI
    return OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")


MAX_TURNS = 8
history = [{"role": "system", "content": SYSTEM}]


def chat(client, user_text: str) -> str:
    """One chat turn: append, trim to MAX_TURNS, call the model, remember."""
    from openai import RateLimitError, APIConnectionError
    history.append({"role": "user", "content": user_text})
    recent = [history[0]] + history[1:][-MAX_TURNS:]
    try:
        response = client.chat.completions.create(
            model=MODEL, messages=recent, temperature=0.3)
        reply = response.choices[0].message.content
    except RateLimitError:
        reply = "We're a little busy. Please try again in a minute."
    except APIConnectionError:
        reply = "I can't reach the server right now. Please try again shortly."
    history.append({"role": "assistant", "content": reply})
    return reply


def order_as_json(name: str, crop: str, qty: int, pickup_date: str) -> str:
    """Return the order as a JSON string; json.loads() it inside try/except."""
    order = {"name": name, "crop": crop.lower().strip(), "qty": qty,
             "pickup_date": pickup_date}
    text = json.dumps(order)
    try:
        back = json.loads(text)
    except json.JSONDecodeError:
        return "Could not read that order as JSON. Please send it again."
    return f"Order JSON: {text}  (parsed back: {back})"


def main() -> None:
    print("=== 1. Catalogue + priced function (offline) ===")
    print("Total for 100 kg tomato (sample): Rs", get_price("tomato", 100))
    print("Total for 6 kg banana (sample): Rs", get_price("banana", 6))
    print("100 kg tomato in stock?", check_stock("tomato", 100))
    try:
        get_price("donut", 2)
    except KeyError as e:
        print("Unknown crop handled, no crash:", e)

    print("\n=== 2. Few-shot classifier (offline fallback) ===")
    for msg, expected in FEW_SHOT:
        print(f"  {msg!r} -> {classify_local(msg)} (example label: {expected})")
    for msg in ["What is onion rate today?", "Book 20 kg banana for tomorrow",
                "Can I cancel my order?"]:
        print(f"  {msg!r} -> {classify_local(msg)}")

    print("\n=== 3. JSON order (offline) ===")
    print(order_as_json("Ravi", "Tomato", 100, "tomorrow"))

    client = get_client()
    if client is None:
        print("\n[No GROQ_API_KEY set — LLM parts skipped. "
              "Set it and re-run for the chat + memory tests.]")
        print("\n=== 4. MAX_TURNS=2 memory test (needs LLM) ===")
        print("Set MAX_TURNS = 2, tell it your name, chat for three turns, "
              "then ask your name. With only 2 turns kept, the name is "
              "trimmed away and the bot forgets it. With MAX_TURNS = 8 "
              "above, it remembers.")
        print("\n=== 5. Prompt parts test (needs LLM) ===")
        print("Delete the RULES lines and ask 'Can you deliver in 1 hour?' — "
              "it may promise a time. Put them back and ask again — it must "
              "refuse to promise a time.")
        return

    print("\n=== 4. Chat that remembers (MAX_TURNS = 8) ===")
    print("You: Hi, I'm Ravi. I want 100 kg tomato for tomorrow.")
    print("Bot:", chat(client, "Hi, I'm Ravi. I want 100 kg tomato for tomorrow."))
    print("You: What is the price for that?")
    print("Bot:", chat(client, "What is the price for that?"))
    print("You: What did I order?")
    print("Bot:", chat(client, "What did I order?"))
    print("It should remember the name Ravi and the 100 kg tomato order.")

    print("\n=== 5. MAX_TURNS = 2 memory test ===")
    global MAX_TURNS, history
    MAX_TURNS = 2
    history = [{"role": "system", "content": SYSTEM}]
    chat(client, "My name is Ravi")
    chat(client, "What is the tomato rate?")
    chat(client, "What is the onion rate?")
    print("You: What is my name?")
    print("Bot:", chat(client, "What is my name?"))
    print("With MAX_TURNS = 2 the name was trimmed away, so the bot forgets it.")

    print("\n=== Before Day 3: catalogue + 10 questions ===")
    print("Catalogue (dict):", CATALOGUE)
    for i, q in enumerate(TEN_QUESTIONS, 1):
        print(f"{i}. {q}")


if __name__ == "__main__":
    main()
