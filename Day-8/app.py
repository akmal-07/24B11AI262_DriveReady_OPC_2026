"""
Day 8 — run the MandiMitra team from the terminal.

    python app.py

Type a customer message, or start with 'Owner:' for owner requests.
'quit' to stop. Every step and the supervisor's reasons are logged to
team.log (which is git-ignored — never commit it).
"""

import logging
import uuid

from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.FileHandler("team.log"),
                              logging.StreamHandler()])

from team import graph  # noqa: E402  (import after logging is configured)

print("Type a customer message, or start with 'Owner:' for owner requests. 'quit' to stop.")


def main() -> None:
    while True:
        msg = input("\n> ").strip()
        if msg.lower() == "quit":
            break
        config = {"configurable": {"thread_id": str(uuid.uuid4())},
                  "recursion_limit": 15}
        try:
            result = graph.invoke({"message": msg, "done": []}, config)
            if "__interrupt__" in result:
                card = result["__interrupt__"][0].value
                o, risk = card["order"], card["risk_card"]
                print(f"\nOWNER, approve? {o['buyer_name']} · {o['qty']} kg {o['crop']} · "
                      f"{o['pickup_date']} · Rs {o['total']}")
                print(f"  Agreed Rs {risk['agreed_unit_price']}/kg "
                      f"(target Rs {risk['target_price']}, floor Rs {risk['floor_price']}) · "
                      f"Margin above floor Rs {risk['margin_above_floor_inr']} · "
                      f"Stock left {risk['stock_left_kg']} kg")
                result = graph.invoke(Command(resume=input("yes / no: ")), config)
            print("Bot:", result["reply"])
        except GraphRecursionError:
            print("Bot: Sorry, that took longer than expected. The owner will reply personally.")
        except Exception as e:
            logging.getLogger("team").exception("error")
            print("Bot: Sorry, something went wrong. Please try again.")
            print("   (error:", e, ")")


if __name__ == "__main__":
    main()
