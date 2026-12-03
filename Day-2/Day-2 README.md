# Day 2 — Prompts, memory, and the Python agents need

**Business: MandiMitra** (tomato / onion / banana, Tirupati–Chittoor)

## What I learned

- Messages have roles: `system` = instructions, `user` = the person,
  `assistant` = the model's replies. A system prompt is Role · Facts · Rules · Format.
- Few-shot: a few worked examples fix the output format.
- JSON output: ask for fields, then `json.loads()` inside `try/except` — never
  trust the model's text as a dict.
- Memory by hand: append every turn, send the history, trim old turns
  (`MAX_TURNS`). With `MAX_TURNS = 2` the bot forgets your name after three turns.
- Dicts and JSON: `key → value`; `.get()` doesn't crash on a missing crop.
- Functions: one job, type hints, docstring. Decorators wrap a function
  (`@log_call` logs every price call). `try/except`: catch specific errors
  (`RateLimitError`, `APIConnectionError`) and reply politely — never
  `except: pass`, which swallows errors silently.

## Implementation

- `task.py` rebuilds the Day 2 tutorial cell for MandiMitra.
- Catalogue as a dict: tomato / onion / banana with **sample** prices per kg
  (Rs 18 / 28 / 35) and a floor price per kg (Rs 14 / 22 / 28). Sample only —
  not live Agmarknet prices.
- `get_price(crop, qty)` — one function with a docstring, wrapped in
  `@log_call`. `check_stock(crop, qty)` checks the sample stock.
- `SYSTEM` is built from the catalogue with `json.dumps(CATALOGUE)`.
- `chat()` keeps `history`, trims to `MAX_TURNS = 8`, catches rate-limit and
  connection errors.
- Few-shot classifier: 3 examples (price / order / policy) plus an offline
  rule-based fallback `classify_local()` so the classifier is testable
  without an API key.
- `order_as_json()` returns the order as JSON and parses it back with
  `json.loads()` in `try/except`.

## What `task.py` runs (the Day 2 "Your 10%" tasks)

1. **Prompt parts** — delete the RULES lines and ask "Can you deliver in
   1 hour?", then put them back and ask again (needs a key).
2. **Few-shot** — classifier with 3 examples, tested on 5 new messages.
3. **JSON** — order as JSON with name, crop, qty, pickup_date, parsed back.
4. **Memory** — `MAX_TURNS = 2` test: name, three turns, then "What is my name?"
5. **Your business** — catalogue as a dict, one function with a docstring,
   its own SYSTEM prompt (all in this file).

Test it like a customer: say your name, ask for 100 kg tomato for tomorrow,
ask the price, then ask "what did I order?" — it should remember the name
and the order and never promise a delivery time.

## Before Day 3

Bring the 10 customer questions (listed at the end of `task.py`) and the
catalogue dict. On Day 3 the chatbot becomes an *agent* (LangChain), and on
Day 4 the functions become tools it can call by itself.

## Run

```bash
export GROQ_API_KEY="your-key-here"
python task.py
```

Without a key, the offline parts (pricing, stock, classifier, JSON) still run;
the LLM chat and memory tests are skipped with a message.
