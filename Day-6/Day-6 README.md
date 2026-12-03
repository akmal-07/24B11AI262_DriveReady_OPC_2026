# Day 6 — Workflows, planning, and LangGraph

**Business: MandiMitra** (tomato / onion / banana, Tirupati–Chittoor)

## What I learned

- Workflow vs agent: you fix the path vs the model chooses it — train vs
  auto-rickshaw.
- Planning: CoT, ReAct, Plan-and-Execute — show working, taste as you cook.
- Plain router: classify once, then if/else — hospital reception.
- State: one shared dict; nodes return only what they change — a job card
  at a service centre.
- Nodes and edges: steps and arrows, START to END, then compile — a metro map.
- Conditional edges: a function picks the next node — traffic police at a
  junction.
- Draw and stream: picture of the graph; one update per step — ball-by-ball
  replay.
- Agents in a workflow: the workflow routes, focused agents handle — college
  office departments.

## Implementation

- `task.py` turns the paper drawing into a LangGraph workflow.
- `MandiState` (TypedDict): `message` (caller writes, classify reads),
  `intent` (classify writes, route reads), `reply` (price/policy/order/other
  write, caller reads), `order` (take_order writes, Day 7 approval reads).
- `Intent` (Pydantic, `Literal["order", "price", "policy", "other"]`):
  order = wants to buy, price = rate/stock, policy = pickup/payment/
  cancellation, other = greetings/unrelated. The `Field(description=...)`
  is what the classifier actually reads.
- Router: `classify` uses `llm.with_structured_output(Intent)` when a key
  is set; `classify_local()` is the offline fallback (and the fallback if
  the LLM is unavailable).
- Nodes: `classify`, `price`, `policy`, `order`, `other` — 5 nodes, 1
  conditional edge from `classify`. Price/policy answers are deterministic
  (sample prices, stock, facts from Day 5) so they cannot be hallucinated.
- `take_order` on Day 6 is a stub that asks for name, crop, quantity and
  pickup date. Day 7 turns it into the full Sales node with Pydantic
  extraction.
- `graph.stream(..., stream_mode="updates")` prints one update per step,
  so every path can be checked.

## What `task.py` runs (the Day 6 "Your 50%" tasks)

1. **Draw first** — the workflow, decisions as diamonds (in the docstring /
   `main()` printout).
2. **Your state** — `MandiState` TypedDict with a comment on every key.
3. **Your router** — classifier with `Literal` intents, graph with 5 nodes
   and 1 conditional edge.
4. **See it** — the graph structure is printed; compare it with the paper
   drawing and fix any arrow that's different.
5. **Test every path** — at least one real message down each branch, with
   streamed output saved in the run (including the hard ones: "I want to
   know if you can give me 100 kg tomato by tomorrow" and the Telugu-English
   mix "Tomato 100 kg kavali, rate enti?").

This graph has no conversation memory yet: each message is handled on its
own. Day 7 adds a checkpointer, so it remembers each customer and can pause
for the owner's approval.

## Before Day 7

Day 7 is the first offline lab day, in VS Code. Install Python and VS Code,
open this repo there. List where the owner must say yes: before an order is
saved, before an invoice is sent, and before a below-target price is
confirmed.

## Run

```bash
pip install -q langchain langchain-groq langgraph
export GROQ_API_KEY="your-key-here"
python task.py
```

Without a key, the offline router runs the same graph end to end.
