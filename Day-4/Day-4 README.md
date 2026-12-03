# Day 4 — Tools, structured output, and Google Sheets

**Business: MandiMitra** (tomato / onion / banana, Tirupati–Chittoor)

## What I learned

- Tools are functions for live facts, actions and exact work — the phone and
  register for the exam student. Function calling: the model asks, your code
  runs, the result goes back as a message (waiter and kitchen).
- Good tools: `snake_case` name, type hints, docstring that says when to use
  them. A tool renamed `tool1` with docstring "does stuff" is not picked
  correctly — that is the break-it test.
- `create_agent`: model + tools + prompt; the trace shows every step.
- Rate limits: 429 = slow down; own key, small tests, `try/except`.
- Pydantic: fields + types + rules; it rejects bad data like a deposit slip
  checked at the counter.
- Google Sheets: `append_row` = one order, one row. `log_order`: check →
  total → save → confirm, only when complete.

## Implementation

- `task.py` turns the two Day 3 homework functions into `@tool`s:
  `get_price_tool` (today's sample price) and `check_stock_tool`, plus
  `log_order_tool`.
- Deterministic pricing lives in plain Python, never in the LLM:
  `calculate_price(crop, qty, bid)` in `task.py`. Target / floor per kg
  (**sample**: tomato 18/14, onion 28/22, banana 35/28). Bid below floor →
  refuse. Bid between floor and target → counter at the midpoint, and for
  50+ kg tomato also offer a bundle (20 kg onion at floor price). Bid at or
  above target → target price. This is the ShelfZero bargaining mechanism,
  adopted into MandiMitra.
- `Order` (Pydantic): buyer_name, crop, qty (≥ 10 kg minimum), 
  agreed_unit_price (≥ floor), floor_price, total, pickup_date, pickup_place.
  `make_order()` validates and raises `ValueError` on a bad crop or a price
  below the floor. Tested on 5 messy messages in `main()` (wrong case,
  unknown crop, below-floor price).
- `log_order()`: saves to Google Sheets when `SHEET_ID` and
  `GOOGLE_CREDENTIALS_JSON` are set in the environment (the credentials file
  is never committed). Otherwise it falls back to `data/orders.csv` so the
  demo runs without Sheets credentials — the fallback is printed, not hidden.
- The agent uses the tools with a SYSTEM prompt that says: always use the
  tools for prices and stock, never guess; only log when name, crop,
  quantity, agreed price and pickup date are all present; read the order
  back with the total.

## What `task.py` runs (the Day 4 "Your 30%" tasks)

1. **Your tools** — the two homework functions as `@tool`s, with clear docstrings.
2. **Your record** — Pydantic `Order`, tested on 5 messy messages.
3. **Your sheet** — a sheet + a `log_…` tool that saves the record
   (Sheets when configured, CSV fallback otherwise).
4. **Break it** — rename a tool to `tool1` / "does stuff" and see the agent
   fail to pick it; change it back.
5. **Read the trace** — `pretty_print()` the history for one question and
   count the tool calls and model calls.

## Before Day 5

Write 15–20 facts about MandiMitra (policies, timings, pickup areas, FAQs)
in a text file — they are in `Day-5/facts.txt`. Tomorrow the agent learns
to search them (RAG) instead of carrying them all in the prompt.

## Run

```bash
pip install -q langchain langchain-groq gspread google-auth
export GROQ_API_KEY="your-key-here"
python task.py
```

Tools and Pydantic run offline without a key; the agent trace needs the key.
