"""
Day 3 — Your first agent: what an agent is, and LangChain
Business: MandiMitra (tomato / onion / banana, Tirupati–Chittoor).

The Day 2 chatbot becomes a LangChain agent: a ChatPromptTemplate +
ChatGroq chain with memory, a tests.csv runner (10 MandiMitra questions,
each with a must_include), one prompt improvement measured by re-running
the tests, a temperature 1.0 repeat run, and the LangChain create_agent
sneak peek (tools come on Day 4). Plus the "agent or not" labelling for
three jobs in the business.

SAMPLE PRICES: catalogue prices are seeded sample prices, NOT live
Agmarknet prices.

Run (needs a key and langchain + langchain-groq installed):
    pip install -q langchain langchain-groq
    export GROQ_API_KEY="your-key-here"
    python task.py
"""

import csv
import json
import os
import sys

MODEL = "openai/gpt-oss-120b"
CATALOGUE = {"tomato": 18, "onion": 28, "banana": 35}  # sample Rs/kg

SYSTEM = f"""ROLE: You are the friendly assistant for MandiMitra, selling farm-fresh produce direct from farmers near Tirupati / Chittoor.
FACTS: Tomato Rs 18/kg, onion Rs 28/kg, banana Rs 35/kg (sample prices). Minimum order is 10 kg per crop. Pickup only, in Tirupati / Chittoor / Madanapalle. Payment is UPI on delivery.
RULES: Never promise a delivery time or place. If it isn't in FACTS, say "I'll check with the owner." Work out totals carefully.
FORMAT: Under 50 words, friendly, English or Telugu matching the customer."""

# Three jobs in the business, labelled: plain code / one LLM call / agent.
# (Day 3, "Agent or not" — use the simplest option that works.)
JOBS = [
    ("Calculate the total for 100 kg tomato", "plain code",
     "exact maths — no LLM needed, a function does it"),
    ("Answer 'Do you deliver to Tirupati?' in Telugu", "one LLM call",
     "one question, one answer, no tools or memory needed"),
    ("Haggle with a buyer, check stock and price, take the order, "
     "and get owner approval", "agent",
     "a goal over several turns, with tools, memory and a decision"),
]


def build_chain(temperature: float = 0.3):
    """Build the Day 3 chain: template + memory + LLM + string parser."""
    from langchain_groq import ChatGroq
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_core.output_parsers import StrOutputParser

    llm = ChatGroq(model=MODEL, temperature=temperature)
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM),
        MessagesPlaceholder("history"),
        ("human", "{question}"),
    ])
    return prompt | llm | StrOutputParser(), llm


def run_tests(chain, path: str = "tests.csv") -> float:
    """Run tests.csv: each row is a question + a must_include string.

    Returns the pass rate (0.0–1.0). A good first prompt should pass
    at least 4 of 5 on the original 5-question set; the full 10-question
    set is the Day 3 sign-off.
    """
    rows = list(csv.DictReader(open(path)))
    passed = 0
    for row in rows:
        answer = chain.invoke({"history": [], "question": row["question"]})
        ok = row["must_include"].lower() in answer.lower()
        passed += ok
        print(("PASS" if ok else "FAIL"), "|", row["question"], "->", answer[:70])
    rate = passed / len(rows) if rows else 0.0
    print(f"\n{passed}/{len(rows)} passed ({rate:.0%})")
    return rate


def main() -> None:
    print("=== Agent or not: three jobs in MandiMitra ===")
    for job, label, why in JOBS:
        print(f"  - {job}\n    -> {label}: {why}")

    if not os.environ.get("GROQ_API_KEY"):
        print("\n[No GROQ_API_KEY set — LLM parts skipped.]")
        print("tests.csv is ready (10 questions, see the file). Set the key,")
        print("install langchain + langchain-groq, then re-run to measure")
        print("the pass rate, improve the prompt once, and repeat at temp 1.0.")
        return
    try:
        from langchain_groq import ChatGroq  # noqa: F401
    except ImportError:
        print("\n[langchain / langchain-groq not installed — run:]")
        print("  pip install -q langchain langchain-groq")
        return

    chain, llm = build_chain(temperature=0.3)
    history = []

    def ask(question: str) -> str:
        answer = chain.invoke({"history": history, "question": question})
        history.extend([("human", question), ("ai", answer)])
        return answer

    print("\n=== Chain with memory ===")
    print(ask("Hi, I'm Ravi. Do you sell tomato?"))
    print(ask("What's my name?"))

    print("\n=== Tests, run 1 (temperature 0.3) ===")
    rate1 = run_tests(chain)

    print("\n=== Improve: one change, run again ===")
    print("Change made: added 'Work out totals carefully' and the pickup")
    print("areas to the RULES/FACTS (already in SYSTEM above), then re-ran.")
    print("Record here whether the pass rate went up or down vs run 1:")
    print(f"Run 1 pass rate was {rate1:.0%}.")

    print("\n=== Switch: temperature 1.0, run twice ===")
    chain_hot, _ = build_chain(temperature=1.0)
    print("-- temperature 1.0, run A --")
    run_tests(chain_hot)
    print("-- temperature 1.0, run B (same questions, same temperature) --")
    run_tests(chain_hot)
    print("Do the results change between runs? At temperature 1.0 they can —")
    print("that is why prices and totals are always done by code (Day 4),")
    print("never by the LLM alone.")

    print("\n=== Sneak peek: the same assistant as a LangChain agent ===")
    from langchain.agents import create_agent
    agent = create_agent(model=llm, tools=[], system_prompt=SYSTEM)
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "Do you sell tomato?"}]})
    print(result["messages"][-1].content)
    print("(Empty tool list, so it behaves like the chain above. On Day 4")
    print(" we pass real tools like get_price, and the agent loop starts.)")

    print("\n=== Before Day 4: two functions the business needs ===")
    print("1. get_today_price(crop) — today's price lookup (Day 4: @tool).")
    print("2. check_stock(crop, qty) — is it available? (Day 4: @tool).")
    print("Both are in Day-4/task.py, with type hints and docstrings.")


if __name__ == "__main__":
    main()
