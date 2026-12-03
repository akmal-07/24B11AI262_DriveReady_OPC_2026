# Day 8 — An AI workforce with a supervisor

**Business: MandiMitra** (tomato / onion / banana, Tirupati–Chittoor)

## What I learned

- Design from problems: pain points → groups → roles — diagnose before
  prescribing.
- Role cards: job, tools, reads, writes, approval, never — a cricket team sheet.
- State contract: one writer per important key — an attendance register.
- Project structure: tools → agents → team → app — labelled kitchen stations.
- Supervisor: decides who's next; everyone reports back — head chef /
  cricket captain.
- Deciding: code rules first, model for judgement — traffic signal + police
  officer.
- Recursion limit: stops runaway loops; catch the error politely — a fuse.
- Logging: every decision and reason, in a file — an aeroplane black box
  (`team.log`, git-ignored, never committed).

## Role cards (MandiMitra)

| Role | Job | Tools | Reads | Writes | Approval | Never |
|---|---|---|---|---|---|---|
| Marketing | Bring customers in: draft a short Telugu/English post or alert for a crop / mandi price | LLM only | message | post | Owner reviews the draft | Invent prices or offers the owner didn't give |
| Sales & Support | Talk to buyers, answer rate/stock, haggle with floor/counter rules, extract the order | get_price, check_stock, quote_price, search_facts | message | reply, order, risk_card | Owner approves the order | Confirm an order itself, or sell below the floor |
| Operations | Record and deliver: save the approved order, build the invoice | save_order | order | invoice, reply | Only runs after owner approval | Save or invoice before approval |

## State contract (`TeamState` in `team.py`)

`message` — caller writes, supervisor + sales read. `reply` — workers write,
caller reads. `order` — sales writes, owner_approval + operations read.
`risk_card` — sales writes, owner_approval reads. `approved` — owner_approval
writes, `after_approval` reads. `invoice` — operations writes, caller reads.
`post` — marketing writes, caller reads. `done` — every worker writes,
supervisor reads. `next` — supervisor writes, `route` reads.

## Implementation

- `tools.py` — catalogue, sample prices/floors/stock, the 12 MandiMitra facts
  in ChromaDB (in-memory here; `final/` uses a PersistentClient), deterministic
  `calculate_price()` (floor / counter / bundle), and the `@tool` wrappers
  `get_price`, `check_stock`, `quote_price`, `search_facts`. The LLM is
  created only if `GROQ_API_KEY` is set; without it the tools still work.
- `agents.py` — the three agents + `owner_approval` (interrupt with the Risk
  Card) + `operations` (save + invoice text) + `decline`. Sales uses a
  `create_agent` + a structured `OrderCheck` when the LLM is available, and
  the deterministic Day 7 extractor as an offline fallback.
- `team.py` — the supervisor. Code rules first: approved → FINISH; marketing
  done → FINISH; sales done without an order → FINISH; sales done with an
  order → operations (which always goes through `owner_approval`). Only
  then does the model decide. Everyone reports back to the supervisor.
  Compiled with `InMemorySaver()`.
- `app.py` — run the team from the terminal. `recursion_limit: 15`,
  `GraphRecursionError` caught politely, logging to `team.log` + console.
- `task.py` — the automated 5-test sign-off (see below).

## What `task.py` runs (the Day 8 "Your 50%" tasks)

1. **Your role cards** — the three cards above.
2. **Your contract** — `TeamState` with a comment on every key.
3. **Your team** — three agents + supervisor, code rules first.
4. **Break it on purpose** — remove the code rules from the supervisor and
   set `recursion_limit` to 6. Run an order. The supervisor loops on the
   same worker until the fuse (`GraphRecursionError`) stops it; `team.log`
   shows the repeated `supervisor -> sales` lines. Restore the rules after.
5. **Sign-off** — the five tests:
   1. "Do you deliver?" → sales answers, FINISH, no approval asked.
   2. Order + yes → sales → owner approval → operations → invoice; a row
      appears in `data/orders.csv`.
   3. Same order + no → decline; the file doesn't change.
   4. "Owner: write a post for tomato" → marketing → draft post.
   5. Open `team.log`: every step and the supervisor's reasons are there.

## Before Day 9 (capstone begins)

Create a Telegram account if you don't have one, and a project Gmail with
2-Step Verification on — tomorrow the team gets a real front door on
Telegram. The final agent (`final/`) is that capstone: the Day 8 team +
Telegram + Google Sheets + Gmail.

## Run

```bash
pip install -q langchain langchain-groq langgraph chromadb python-dotenv
export GROQ_API_KEY="your-key-here"
python task.py    # automated 5-test sign-off
python app.py     # interactive terminal version (writes team.log)
```

Check `.env` and `team.log` are NOT uploaded to GitHub.
