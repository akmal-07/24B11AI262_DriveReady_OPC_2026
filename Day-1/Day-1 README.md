# Day 1 — How LLMs work and your first API call

**Business chosen: MandiMitra (solo)**

MandiMitra is an agentic AI that sells farm produce for a single farmer/trader.
A buyer messages in Telugu or English, the agent answers the rate, checks stock
and takes the order. The order is only confirmed after the owner approves it.
Day 1 is the first brick: one API call that answers a buyer question from a
fixed set of facts, without inventing prices or delivery times.

## What I learned

- An LLM predicts the next token, in a loop — it does not look up answers.
- Tokens are the unit of cost and limits. Telugu usually needs more tokens
  than the same message in English.
- Temperature is the creativity dial: low (0.2) is focused for facts and
  prices, high (1.2) is varied for a tagline.
- A single API call has no memory — the code must resend the history.
- Hallucination is confident but wrong. The fix in Day 1 is facts in the
  system prompt + a rule: if it isn't in FACTS, say "I'll check with the owner."

## Implementation

- `task.py` uses Groq through the OpenAI-compatible client
  (`base_url="https://api.groq.com/openai/v1"`), model `openai/gpt-oss-120b`.
- The Groq API key is read from the environment variable `GROQ_API_KEY`.
  It is never hard-coded or committed.
- `SYSTEM` for MandiMitra has 5 facts and 3 rules (see `task.py`):
  tomato / onion / banana from farms near Tirupati–Chittoor, minimum order
  10 kg per crop, prices change daily by mandi, UPI on delivery for the demo,
  delivery/pickup only after owner confirmation. Never promise a delivery time
  or tomorrow's price.

## What `task.py` runs (the Day 1 "Your 10%" tasks, for MandiMitra)

1. **Your business** — asks 3 real customer questions:
   "Tomato 100 kg kavali, rate enti?", "Can I get onion tomorrow morning?",
   "Do you deliver to Tirupati?"
2. **Temperature** — tagline for MandiMitra 3 times at 0.2, then 3 times at 1.2.
3. **Hallucination** — FACTS removed, then "Do you deliver to Kakinada?"
   Shows why the FACTS + "I'll check with the owner" rule matters.
4. **No memory** — "My name is Ravi" in one call, "What is my name?" in a
   separate call, to show a call has no memory unless history is resent.
5. **Tokens** — same question in English and Telugu, comparing `prompt_tokens`.

## Before Day 2

The 10 questions customers ask this business most are listed at the end of
`task.py` (rate today/tomorrow, minimum order, stock, delivery areas,
delivery time, payment, quality/grade, bulk discount, change/cancel).
On Day 2 they become the system prompt, the memory test and the first test file.

## Run

```bash
export GROQ_API_KEY="your-key-here"
python task.py
```

## Repository

Official naming from the Drive Ready – OPC notice:
`24B11AI262_DriveReady_OPC_2026`, public, one folder per day, each folder
with task source code + this README. This folder is `Day-1/`.
