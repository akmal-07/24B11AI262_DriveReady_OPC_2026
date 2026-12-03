# Day 7 — VS Code, hand-offs, and owner approval

**Business: MandiMitra** (tomato / onion / banana, Tirupati–Chittoor).
First offline lab day — move out of Colab into VS Code as a real project folder.

## What I learned

- Colab → VS Code: a real folder, terminal, `.env` — practice kitchen → your
  own shop.
- venv and secrets: own libraries; `.gitignore` *before* the first commit —
  pencil box and locker key. `.env` is never on GitHub (check it on GitHub
  after pushing).
- Splitting agents: different tools, rules, permissions or a human in
  between — hiring a second person.
- Hand-off: one node writes a checked key; the next reads it — relay baton.
  Here the hand-off is the Pydantic `MandiOrder`.
- Checkpoints: state saved after every step, by `thread_id` — saving a
  video game.
- Human in the loop: approve money, customer messages, the irreversible —
  CA prepares, you sign. `interrupt` / `Command(resume=...)`: pause with a
  question; continue with the answer — a file on the manager's desk.
- Approval graph: no path to saving except through approval — a cheque with
  a signature box.

## Implementation

- `graph.py` — the four-node graph, adapted from the college Day 7 /
  Drive bakery template: `sales` → `owner_approval` (interrupt) →
  `operations` / `decline`, compiled with `InMemorySaver()`.
  - **Roles (one sentence each).** Sales & Support talks to the buyer,
    answers rate/stock, haggles with the floor/counter rules, and extracts
    the order. Operations, after owner approval only, records the order
    and (in Day 8 / `final/`) sends the invoice.
  - **Hand-off.** `MandiOrder` (Pydantic): buyer_name, crop, qty (≥ 10 kg),
    agreed_unit_price (≥ floor), floor_price, total, pickup_date,
    pickup_place. `extract_order()` is the deterministic extractor used
    when no API key is set; the full LLM Sales agent is in `final/agents.py`.
  - **Risk Card.** The interrupt carries the order plus a Risk Card:
    agreed price vs target vs floor, margin above the floor in Rs
    (`(agreed − floor) × qty` — margin above the floor, not profit after
    costs), and stock left after this order.
  - **Operations.** `save_order()` appends to `data/orders.csv` — and is
    called only in the `operations` node, never before the interrupt.
- `app.py` — run it from the terminal (`python app.py`). One thread per
  order (`uuid` thread_id). On interrupt it prints the Risk Card and asks
  "Approve? yes / no", then resumes with `Command(resume=...)`.
- `task.py` — automated sign-off: yes path saves exactly 1 row, no path
  saves 0 rows, and bad orders ("3 donuts", Rs 10/kg tomato below the
  Rs 14 floor) are stopped by Pydantic before the owner is asked.
- `.env.example` — copy to `.env` and fill in your own keys. The real
  `.env` is git-ignored (see the top-level `.gitignore`) and must never be
  committed. No `.env`, `credentials.json`, `venv/` or `__pycache__/` in
  this folder.

## What `task.py` runs (the Day 7 "Your 50%" tasks)

1. **Your project** — folder, `.gitignore`, `.env` (example only), `.venv`;
   push to GitHub and check `.env` is *not* there.
2. **Your split** — one sentence each for the two roles (above).
3. **Your hand-off** — the Pydantic model that crosses between them.
4. **Your approval** — the four-node graph, both the yes and the no path tested.
5. **Break it on purpose** — move `save_order` above `interrupt()`, approve
   once, count the rows, explain what happened, then move it back. (The
   order is saved before the owner answers, so a "no" still leaves a row.)

Test it like the owner: send "I'm Ravi, 100 kg tomato for tomorrow" and
answer yes — check `data/orders.csv`. Send another and answer no — the file
must not change. Then send "3 donuts for Friday" — the Pydantic check
should stop it before the owner is even asked.

## Before Day 8

One-line jobs for three roles: Marketing (brings customers in), Sales &
Support (talks to them), Operations (records and delivers). Tomorrow they
become three agents under one supervisor. Those role cards are in
`Day-8/README.md`.

## Run

```bash
pip install -q langgraph pydantic python-dotenv
python task.py    # automated yes / no / Pydantic sign-off
python app.py     # interactive terminal version
```
