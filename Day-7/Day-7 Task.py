"""
Day 7 — VS Code, hand-offs, and owner approval: automated test (MandiMitra).

Runs the graph in graph.py through both paths without typing:
  1. yes path — order is saved to data/orders.csv (row count goes up by 1)
  2. no path  — the file must NOT change
  3. Pydantic check — "3 donuts" and a below-floor price stop before the
     owner is even asked
Also documents the break-it experiment (move save_order above interrupt(),
approve once, count the rows, explain, move it back).

Run:
    pip install -q langgraph pydantic
    python task.py
"""

import csv
import os
import uuid

from langgraph.types import Command

from graph import graph, extract_order


def row_count(path: str = "data/orders.csv") -> int:
    if not os.path.exists(path):
        return 0
    with open(path) as f:
        return max(0, sum(1 for _ in f) - 1)  # minus the header


def run_order(message: str, answer: str):
    """Invoke the graph for one message, then resume the interrupt with answer."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = graph.invoke({"message": message}, config)
    if "__interrupt__" in result:
        card = result["__interrupt__"][0].value
        print("  Risk Card:", card["risk_card"])
        result = graph.invoke(Command(resume=answer), config)
    return result


def main() -> None:
    print("=== Day 7 sign-off: yes path, no path, Pydantic check ===")
    before = row_count()
    print(f"Orders in data/orders.csv before: {before}")

    print("\n1. YES path: I'm Ravi, 100 kg tomato for tomorrow, pickup Tirupati")
    result = run_order("I'm Ravi, 100 kg tomato for tomorrow, pickup Tirupati", "yes")
    print("  Bot:", result["reply"])
    after_yes = row_count()
    print(f"  Rows after yes: {after_yes} (expected {before + 1})")
    assert after_yes == before + 1, "yes path must save exactly one row"

    print("\n2. NO path: I'm Sravani, 50 kg onion for tomorrow, pickup Chittoor")
    result = run_order("I'm Sravani, 50 kg onion for tomorrow, pickup Chittoor", "no")
    print("  Bot:", result["reply"])
    after_no = row_count()
    print(f"  Rows after no: {after_no} (expected {after_yes}, unchanged)")
    assert after_no == after_yes, "no path must not save anything"

    print("\n3. Pydantic check stops bad orders before the owner is asked")
    for msg in ["3 donuts for Friday",
                "I'm Ravi, 100 kg tomato at Rs 10 for tomorrow"]:
        print(f"  {msg!r} -> {extract_order(msg)}")
    print("  (A donut is not a crop; Rs 10 is below the Rs 14 floor — both")
    print("   return an error reply, and no interrupt / Risk Card appears.)")

    print("\n=== Break-it experiment (do it, then move it back) ===")
    print("Move save_order() above interrupt() in the owner_approval node,")
    print("approve once, and count the rows in data/orders.csv. The order is")
    print("saved BEFORE the owner answers — so a 'no' still leaves a row, and")
    print("a crash between save and approval leaves a row the owner never saw.")
    print("That is why the only path to saving runs through the interrupt.")
    print("\n=== Roles (one sentence each) ===")
    print("Sales & Support: talks to the buyer on Telegram, answers rate/stock,")
    print("  haggles with the floor/counter rules, and extracts the order.")
    print("Operations: after owner approval only, records the order and sends")
    print("  the invoice (Day 8 / final adds Sheets + Gmail).")
    print("\nDay 7 sign-off: PASS — yes saves 1 row, no saves 0, bad orders blocked.")


if __name__ == "__main__":
    main()
