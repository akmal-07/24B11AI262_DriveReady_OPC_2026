# 24B11AI262_DriveReady_OPC_2026 — MandiMitra

**One Person Company – AI Agents Workshop, Aditya University DoTT (23 Nov – 5 Dec 2026)**

**MandiMitra — one farmer, one phone, one AI team that sells for him.**

A tomato / onion / banana farmer-trader near Tirupati–Chittoor harvests in
the morning, has crates to sell today, and has no staff. Buyers message in
Telugu/English, ask the rate, haggle, ask about stock, then disappear. He is
in the field and cannot answer all day, and if he takes the first offer he
may sell low at the wrong mandi.

MandiMitra is a Telugu/English Telegram agent that sells for him. Not a price
dashboard — it closes the order: it answers the rate, checks stock, haggles
with a floor price and counter-offers (with bundles), takes the order, gets
the owner's one-tap approval on a Risk Card, then logs the order to Google
Sheets and sends the invoice by Gmail.

## Core flow

1. Buyer on Telegram: "Tomato 100 kg kavali, rate enti?"
2. Sales agent answers in Telugu, calling deterministic tools (`get_price`,
   `check_stock`, `quote_price`). The LLM never invents a price.
3. Buyer haggles. Below the floor: refused. Between floor and target:
   counter at the midpoint (+ a 20 kg onion bundle for 50+ kg tomato).
4. Buyer agrees → Pydantic order → owner approval (LangGraph interrupt)
   with a Risk Card (agreed vs target vs floor, margin in Rs, stock left,
   pickup date).
5. On approval → Operations logs to Google Sheets + Gmail invoice → buyer
   gets confirmation. On rejection → decline, nothing is saved.

## Repo structure

```
24B11AI262_DriveReady_OPC_2026/
├── README.md            # this file
├── .gitignore           # .env, credentials.json, venv/, __pycache__/, chroma_db/, team.log
├── DEMO_SCRIPT.md       # 2-minute demo script
├── Day-1/               # LLMs + first API call (MandiMitra SYSTEM, 5 facts, 3 rules)
├── Day-2/               # Prompts, memory, Python (catalogue, get_price, classifier, JSON)
├── Day-3/               # First LangChain agent + tests.csv (10 questions)
├── Day-4/               # Tools, Pydantic Order, Sheets log (floor / counter / bundle)
├── Day-5/               # Memory + RAG (18 facts in ChromaDB, checkpointer, 2 threads)
├── Day-6/               # LangGraph workflow (TypedDict, router, 5 nodes, conditional edge)
├── Day-7/               # VS Code, hand-offs, owner approval (yes/no paths, Risk Card)
├── Day-8/               # Supervisor team (Marketing, Sales, Operations, team.log, 5 tests)
└── final/               # The full MandiMitra agent (Telegram + Sheets + Gmail)
    ├── tools.py  agents.py  graph.py  app.py
    ├── requirements.txt  README.md  .env.example
    ├── tests/test.csv    # adversarial tests (lowball, injection, expired)
    └── data/orders.csv   # orders file (header only to start)
```

Each `Day-N/` folder has task code + a `README.md` describing the task and
its implementation, as the Drive Ready – OPC notice requires.

## Stack

Groq + LangChain ChatGroq (`openai/gpt-oss-120b` for Days 1–3,
`llama-3.3-70b-versatile` for the Day 7–8 graph as in the college template),
LangGraph, ChromaDB + all-MiniLM-L6-v2, Pydantic, TypedDict, python-dotenv,
Google Sheets, Gmail, Telegram. API keys come from environment variables
only — never in code or in this repo.

## What is real vs stubbed

- **Real:** Telegram bot, LangGraph supervisor, MemorySaver, interrupt,
  `team.log`, ChromaDB RAG, deterministic pricing/floor tools, Pydantic
  order, Sheets log, Gmail invoice, `tests.csv`.
- **Seeded / stubbed:** crop catalogue with **sample** prices (tomato 18/14,
  onion 28/22, banana 35/28 Rs/kg target/floor) and 12–18 mandi facts —
  labelled sample, not a live Agmarknet feed. Payment is UPI on delivery
  (no payment webhook). Transport is pickup only. MandiPredict's 7-day
  forecast is reused as a tool input, not retrained.

## Run the final agent

```bash
cd final
pip install -r requirements.txt
cp .env.example .env   # fill in your own values — never commit .env
python app.py          # terminal mode, or Telegram mode with TELEGRAM_BOT_TOKEN
```

See `final/README.md` for the full setup table, and `DEMO_SCRIPT.md` for
the 2-minute demo.

## Never commit

`.env`, `credentials.json`, `venv/`, `__pycache__/`, `*.pyc`, `chroma_db/`,
`data/chroma/`, `team.log`. They are all in `.gitignore` — check on GitHub
after pushing that none of them are there.
