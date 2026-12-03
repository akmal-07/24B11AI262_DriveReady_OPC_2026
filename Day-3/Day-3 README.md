# Day 3 — Your first agent: what an agent is, and LangChain

**Business: MandiMitra** (tomato / onion / banana, Tirupati–Chittoor)

## What I learned

- Chatbot vs agent: a chatbot *answers*, an agent *acts to reach a goal*.
  Receptionist vs personal assistant.
- An agent has four parts: brain (LLM), instructions (system prompt), tools,
  memory.
- The agent loop: think → act → observe → repeat.
- Three levels: fixed rules → creates → creates and acts (calculator, writer,
  intern). Use the simplest option that works — don't hire a manager to
  switch on a fan.
- LangChain is one interface for many models + building blocks.
  Template + chain: blanks in `{ }`; `prompt | llm | parser`.
- Tests: real questions + `must_include`; re-run after every change.
  Good tests check the things that would cost the owner money if wrong
  (e.g. a same-day order must include the 24-hour / check-with-owner rule).

## Implementation

- `task.py` builds the Day 3 chain: `ChatPromptTemplate` with a
  `MessagesPlaceholder("history")`, `ChatGroq(model="openai/gpt-oss-120b",
  temperature=0.3)`, and `StrOutputParser`. `chain = prompt | llm | parser`.
- `tests.csv` turns the Day 1 ten customer questions into tests, each with
  a `must_include` string. Note: two rows deliberately expect
  "check with the owner" — for questions the FACTS do not answer (same-day
  delivery, stock for a specific quantity, changing an order), the correct
  answer is to check with the owner, not to invent one.
- `run_tests()` runs every row with a fresh (empty) history, checks
  `must_include`, and prints the pass rate.
- The "Improve" step: one change to the prompt (totals + pickup areas),
  then re-run and note whether the pass rate went up or down.
- The "Switch" step: temperature 1.0, run the tests twice — results can
  change between runs, which is why prices are always done by code (Day 4).
- Sneak peek: the same assistant as a LangChain `create_agent` with an
  empty tool list — it behaves like the chain. Real tools come on Day 4.
- "Agent or not": three MandiMitra jobs labelled in `task.py` — total
  calculation is plain code, a one-off Telugu question is one LLM call,
  haggling + stock + order + approval is an agent.

## What `task.py` runs (the Day 3 "Your 30%" tasks)

1. **Your business** — SYSTEM rewritten for MandiMitra.
2. **Your tests** — `tests.csv` (10 questions), pass rate printed.
3. **Improve** — change one thing in the prompt, run again, note the change.
4. **Switch** — temperature 1.0, run twice, note whether results change.
5. **Agent or not** — three jobs labelled plain code / one LLM call / agent.

Test it like a customer: ask about tomato, a same-day order, delivery to
your town, and the price of 100 kg tomato. A good first prompt should pass
at least 4 of 5 on the original-style questions.

## Before Day 4

Two Python functions the business needs, with type hints and docstrings:
`get_today_price(crop)` and `check_stock(crop, qty)`. Both are in
`Day-4/task.py`, where they become the agent's `@tool`s.

## Run

```bash
pip install -q langchain langchain-groq
export GROQ_API_KEY="your-key-here"
python task.py
```

Prices in the SYSTEM prompt and `tests.csv` are **sample** prices, not live
Agmarknet prices.
