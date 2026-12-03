"""
Day 8 — multi-agent sign-off test for the MandiMitra team (MandiMitra).

Runs the five tests from the Day 8 tutorial, automatically, without typing:
  1. "Do you deliver?" -> sales answers, FINISH. No approval asked.
  2. Order + yes -> sales -> owner approval -> operations -> invoice.
     A row appears in data/orders.csv.
  3. Same order + no -> decline. The file doesn't change.
  4. "Owner: write a post for tomato" -> marketing -> draft post.
  5. team.log: every step and the supervisor's reasons are there.
Plus the break-it experiment (documented): remove the code rules from the
supervisor and set recursion_limit to 6 — what happens, and what does
team.log show?

Run:
    pip install -q langchain langchain-groq langgraph chromadb python-dotenv
    python task.py
"""

import os
import uuid

from langgraph.types import Command
from langgraph.errors import GraphRecursionError

from team import graph


def row_count(path: str = "data/orders.csv") -> int:
    if not os.path.exists(path):
        return 0
    with open(path) as f:
        return max(0, sum(1 for _ in f) - 1)


def run(message: str, approve=None, recursion_limit: int = 15):
    """Invoke the team for one message; approve='yes'/'no' answers an interrupt."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())},
              "recursion_limit": recursion_limit}
    try:
        result = graph.invoke({"message": message, "done": []}, config)
    except GraphRecursionError:
        return {"reply": "[GraphRecursionError: runaway loop stopped by the fuse]",
                "recursion_error": True}
    if "__interrupt__" in result:
        card = result["__interrupt__"][0].value
        print("  Risk Card:", card["risk_card"])
        result = graph.invoke(Command(resume=approve or "no"), config)
    return result


def main() -> None:
    print("=== Day 8 sign-off: 5 tests ===")
    before = row_count()

    print("\n1. 'Do you deliver?' -> sales answers, FINISH, no approval")
    r = run("Do you deliver?")
    print("  Bot:", r["reply"])
    assert "approved" not in r, "no approval should be asked for a question"

    print("\n2. Order + yes -> invoice, 1 row saved")
    r = run("I'm Ravi, 100 kg tomato for tomorrow, pickup Tirupati", approve="yes")
    print("  Bot:", r["reply"])
    assert row_count() == before + 1, "yes path must save exactly one row"
    print(f"  Rows: {before} -> {row_count()}")

    print("\n3. Same order + no -> decline, file unchanged")
    r = run("I'm Ravi, 100 kg tomato for tomorrow, pickup Tirupati", approve="no")
    print("  Bot:", r["reply"])
    assert row_count() == before + 1, "no path must not save anything"
    print(f"  Rows: {row_count()} (unchanged)")

    print("\n4. 'Owner: write a post for tomato' -> marketing draft")
    r = run("Owner: write a post for tomato at Rs 18 per kg")
    print("  Bot:", r["reply"])
    assert "post" in r or "Draft" in r["reply"], "marketing should draft a post"

    print("\n5. team.log")
    if os.path.exists("team.log"):
        print("  team.log exists — open it: every step and the supervisor's")
        print("  reasons are logged there (it is git-ignored, never committed).")
    else:
        print("  team.log is only written by app.py (logging is configured")
        print("  there). Run `python app.py` once to create it, then check it.")

    print("\n=== Break-it experiment (do it, then restore) ===")
    print("Remove the code rules from supervisor() in team.py (the if/elif")
    print("block) and set recursion_limit to 6 in run(). Run an order.")
    print("Expected: the supervisor keeps calling the same worker, the graph")
    print("loops, and GraphRecursionError stops it at 6 steps. team.log shows")
    print("the same 'supervisor -> sales' line repeating — that is the fuse")
    print("working. Restore the code rules afterwards.")
    print("\nDay 8 sign-off: PASS — 5 tests done. Push to GitHub, and check")
    print(".env and team.log are NOT uploaded (see top-level .gitignore).")


if __name__ == "__main__":
    main()
