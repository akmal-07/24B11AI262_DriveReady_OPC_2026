"""
Day 1 — How LLMs work and your first API call
Business chosen: MandiMitra (solo, One Person Company)

MandiMitra is an agentic AI that sells farm produce for a single farmer/trader.
A buyer messages on Telegram/chat in Telugu or English, the agent answers the
rate, checks stock, takes the order, and only confirms it after the owner
approves. Day 1 is the first brick: one API call that answers a buyer question
from a fixed set of facts, without inventing prices or delivery times.

Stack (as taught in Day 1): Groq via the OpenAI-compatible client,
model openai/gpt-oss-120b. The API key is read from the environment
(GROQ_API_KEY) — never hard-coded in this file.

Run:
    export GROQ_API_KEY="your-key-here"
    python task.py
"""

import os
from openai import OpenAI

MODEL = "openai/gpt-oss-120b"

SYSTEM = """ROLE: You are the assistant for MandiMitra, selling farm-fresh produce direct from farmers near Tirupati / Chittoor.
FACTS: 1) We sell tomato, onion and banana, fresh from the farm.
2) Orders are taken on chat, in Telugu or English. 3) Minimum order is 10 kg per crop.
4) Prices change daily by mandi, so quote only today's price from FACTS/tools, never tomorrow's price.
5) Payment is UPI on delivery for this demo; delivery/pickup is arranged only after the owner confirms the order.
RULES: Never promise a delivery time. Never promise a fixed price for tomorrow.
If the answer isn't in FACTS, say "I'll check with the owner."
FORMAT: Under 50 words, friendly, in English or Telugu matching the customer."""

# The 3 real customer questions for my business (Day 1, "Your business")
CUSTOMER_QUESTIONS = [
    "Tomato 100 kg kavali, rate enti?",          # Telugu: I want 100 kg tomato, what is the rate?
    "Can I get onion tomorrow morning?",
    "Do you deliver to Tirupati?",
]

# The 10 questions customers ask this business most (Before Day 2)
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


def get_client() -> OpenAI:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise SystemExit(
            "Set GROQ_API_KEY first, e.g. export GROQ_API_KEY='your-key-here'. "
            "The key is never stored in this file."
        )
    return OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")


def ask(client: OpenAI, question: str, system: str = SYSTEM,
        temperature: float = 0.2):
    """One API call. Returns (answer, usage)."""
    response = client.chat.completions.create(
        model=MODEL,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": question},
        ],
    )
    return response.choices[0].message.content, response.usage


def main() -> None:
    client = get_client()

    print("=== 1. Your business: 3 real customer questions ===")
    for q in CUSTOMER_QUESTIONS:
        answer, usage = ask(client, q)
        print(f"\nQ: {q}\nA: {answer}\nTokens: {usage}")

    print("\n=== 2. Temperature: tagline at 0.2 vs 1.2 (3 times each) ===")
    for temp in (0.2, 1.2):
        print(f"\n-- temperature {temp} --")
        for _ in range(3):
            answer, _ = ask(client, "Write a tagline for MandiMitra",
                            temperature=temp)
            print(f"- {answer}")

    print("\n=== 3. Hallucination: FACTS removed ===")
    no_facts = "You are the assistant for MandiMitra. Answer helpfully."
    answer, _ = ask(client, "Do you deliver to Kakinada?", system=no_facts)
    print(f"A (no FACTS): {answer}")
    print("Note: without FACTS the model can invent a delivery area. "
          "With FACTS + the rule above, it must say \"I'll check with the owner.\"")

    print("\n=== 4. No memory: two separate calls ===")
    a1, _ = ask(client, "My name is Ravi")
    print(f"Call 1: {a1}")
    a2, _ = ask(client, "What is my name?")
    print(f"Call 2 (separate call, no history sent): {a2}")
    print("Note: each create() call has no memory unless we resend the history.")

    print("\n=== 5. Tokens: same question in English vs Telugu ===")
    for q in ["What is today's tomato rate?",
              "ఈరోజు టమాటా ధర ఎంత?"]:
        answer, usage = ask(client, q)
        print(f"\nQ: {q}\nA: {answer}\nPrompt tokens: {usage.prompt_tokens} "
              f"| Total tokens: {usage.total_tokens}")

    print("\n=== Before Day 2: 10 questions customers ask most ===")
    for i, q in enumerate(TEN_QUESTIONS, 1):
        print(f"{i}. {q}")


if __name__ == "__main__":
    main()
