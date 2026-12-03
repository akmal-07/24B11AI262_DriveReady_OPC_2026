"""
Day 7 — run the approval graph from the terminal (MandiMitra).

    python app.py

Type a customer message (or 'quit'). When an order is complete, the graph
pauses with an interrupt and prints the Owner Risk Card; answer yes / no.
Only a yes saves the order to data/orders.csv.
"""

import uuid

from langgraph.types import Command

from graph import graph


def main() -> None:
    print("MandiMitra — Day 7 approval graph. Type a customer message, or 'quit'.")
    print("Example: I'm Ravi, 100 kg tomato for tomorrow, pickup Tirupati")
    while True:
        msg = input("\nCustomer (or 'quit'): ").strip()
        if msg.lower() == "quit":
            break
        config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        try:
            result = graph.invoke({"message": msg}, config)
            if "__interrupt__" in result:
                card = result["__interrupt__"][0].value
                order, risk = card["order"], card["risk_card"]
                print("\n--- OWNER RISK CARD ---")
                print(f"{order['buyer_name']} · {order['qty']} kg {order['crop']} · "
                      f"{order['pickup_date']} · {order['pickup_place']}")
                print(f"Agreed Rs {risk['agreed_unit_price']}/kg "
                      f"(target Rs {risk['target_price']}, floor Rs {risk['floor_price']})")
                print(f"Total Rs {risk['total']} · Margin above floor Rs {risk['margin_above_floor_inr']} · "
                      f"Stock left {risk['stock_left_kg']} kg")
                answer = input("Approve? yes / no: ")
                result = graph.invoke(Command(resume=answer), config)
            print("Bot:", result["reply"])
        except Exception as e:
            print("Bot: Sorry, I couldn't read that order. "
                  "Please send name, crop, quantity and pickup date.")
            print("   (error:", e, ")")


if __name__ == "__main__":
    main()
