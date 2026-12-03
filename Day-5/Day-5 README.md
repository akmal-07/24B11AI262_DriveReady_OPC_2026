# Day 5 — Memory and RAG: an agent that remembers and looks things up

**Business: MandiMitra** (tomato / onion / banana, Tirupati–Chittoor)

## What I learned

- Three kinds of memory: conversation (history), customer (thread), knowledge
  (facts). Notepad, register, policy file.
- Threads: checkpointer + one `thread_id` per conversation (email threads).
  Two buyers must not remember each other.
- Not everything in the prompt: search first, send only what's relevant —
  an index, not the whole library.
- Embeddings: text → numbers; similar meaning, nearby numbers.
- Vector database: store texts, find the closest by meaning — a librarian
  who knows every book.
- Chunking: one idea per chunk.
- RAG: retrieve → augment → generate; "not found" is allowed — open-book
  exam, no bluffing. If the answer isn't in the facts, say
  "I'll check with the owner."
- Sign-off: brain, instructions, tools, memory, knowledge, tests — an
  employee after probation. Aim for at least 80% on the tests.

## Implementation

- `facts.txt`: 18 MandiMitra facts (pickup only, pickup hours, 10 kg minimum,
  UPI on delivery, 50% advance above Rs 5,000, 12-hour free cancellation,
  daily mandi prices, floor price, counter-offers, tomato bundle, grading
  at pickup, bag/box sizes, morning stock count, bulk orders need approval,
  owner approves every order, mandis tracked, Telugu words, "check with the
  owner" rule).
- `task.py` loads them into ChromaDB, one fact per chunk
  (`upsert(ids=[...], documents=facts)`), and prints the count.
- `search_facts(question)` tool: queries ChromaDB (`n_results=3`) and returns
  the matching facts. Its docstring lists the topics it covers.
- The agent is the Day 4 agent + `search_facts`, with an
  `InMemorySaver()` checkpointer. `chat(thread_id, text)` passes
  `{"configurable": {"thread_id": thread_id}}`.
- This folder uses an in-memory Chroma client for the Day 5 tutorial, as in
  the college file. The final agent uses a `PersistentClient` at
  `data/chroma` (see `final/tools.py`); that folder is git-ignored.

## What `task.py` runs (the Day 5 "Your 30%" tasks)

1. **Your knowledge** — 18 facts in ChromaDB, one fact per chunk.
2. **Your search tool** — `search_facts` with a docstring listing its topics.
3. **Your agent** — Day 4 agent + search tool + checkpointer, tested with
   two thread_ids (`ravi` and `sravani`).
4. **Break it** — ask something the facts don't cover ("Do you sell
   biryani?"). It must say it will check, not make something up.
5. **Sign-off** — run all the tests and write the pass rate. Aim for 80%+.

Test it like a customer: ask a policy question in your own words (not the
FAQ's words), ask something not in the FAQs, and ask a follow-up that
depends on your previous message. Then switch `thread_id` and check the
agent doesn't remember the other customer.

## Before Day 6

Draw, on paper, the steps MandiMitra follows for one customer request
(question → answer, or order → check → save → confirm). Day 6 turns that
drawing into a LangGraph workflow.

## Run

```bash
pip install -q chromadb langchain langchain-groq
export GROQ_API_KEY="your-key-here"
python task.py
```

RAG search runs offline with only `chromadb`; the agent needs the key.
