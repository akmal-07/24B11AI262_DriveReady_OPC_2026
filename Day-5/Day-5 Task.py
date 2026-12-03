"""
Day 5 — Memory and RAG: an agent that remembers and looks things up
Business: MandiMitra (tomato / onion / banana, Tirupati–Chittoor).

The Day 4 agent + the 18 facts in facts.txt loaded into ChromaDB, one fact
per chunk, a search_facts tool, and a checkpointer so each buyer has their
own thread. The agent answers policy questions ONLY from what RAG returns;
if the answer is not there it must say "I'll check with the owner."

ChromaDB note: this file uses an in-memory Chroma client (chromadb.Client)
for the Day 5 tutorial, matching the college file. The final agent uses a
PersistentClient at data/chroma (see final/tools.py). The chroma_db /
data/chroma folder is git-ignored and is never committed.

Run (needs a key + chromadb for the agent part; facts loading needs chromadb):
    pip install -q chromadb langchain langchain-groq
    export GROQ_API_KEY="your-key-here"
    python task.py
"""

import os

MODEL = "openai/gpt-oss-120b"
CATALOGUE = {"tomato": 18, "onion": 28, "banana": 35}  # sample Rs/kg
FLOOR = {"tomato": 14, "onion": 22, "banana": 28}      # sample Rs/kg
STOCK_KG = {"tomato": 400, "onion": 300, "banana": 150}


def load_facts(path: str = "facts.txt") -> list:
    """Load the 15–20 facts, one fact per line/chunk."""
    facts = [line.strip() for line in open(path) if line.strip()]
    return facts


def build_collection(facts: list):
    """Create an in-memory Chroma collection with one fact per chunk."""
    import chromadb
    client = chromadb.Client()
    col = client.get_or_create_collection(name="mandimitra_facts")
    col.upsert(ids=[f"fact-{i}" for i in range(len(facts))],
               documents=facts)
    print(f"{col.count()} facts stored in ChromaDB")
    return col


def main() -> None:
    facts = load_facts()
    print(f"Loaded {len(facts)} facts from facts.txt")
    try:
        col = build_collection(facts)
    except ImportError:
        print("[chromadb not installed — run: pip install -q chromadb]")
        return

    print("\n=== RAG check (offline, no LLM) ===")
    print(col.query(query_texts=["Can I cancel my order?"], n_results=2)["documents"][0])
    print(col.query(query_texts=["Do you deliver to my house?"], n_results=2)["documents"][0])

    if not os.environ.get("GROQ_API_KEY"):
        print("\n[No GROQ_API_KEY — agent part skipped. RAG search above ran offline.]")
        print("Set the key and re-run for the agent with memory + RAG, the")
        print("two-thread test, and the break-it test.")
        return
    try:
        from langchain_groq import ChatGroq
        from langchain.agents import create_agent
        from langchain.tools import tool
        from langgraph.checkpoint.memory import InMemorySaver
    except ImportError:
        print("\n[langchain / langchain-groq not installed.]")
        return

    @tool
    def search_facts(question: str) -> str:
        """Search MandiMitra's policies and FAQs: pickup, payment, cancellation, floor price, counter-offers, bundles, grading, stock, bulk orders, owner approval, mandis. Use for any policy question, not for prices or stock."""
        results = col.query(query_texts=[question], n_results=3)
        return "\n".join(results["documents"][0])

    @tool
    def get_price(crop: str, qty: int = 1) -> str:
        """Get today's sample price in rupees for qty kg of a crop (tomato, onion or banana). Use for any price question; never guess prices."""
        price = CATALOGUE.get(crop.lower().strip())
        if price is None:
            return f"'{crop}' is not sold. We have: {', '.join(CATALOGUE)}."
        return f"{qty} kg {crop} at Rs {price}/kg = Rs {price * qty} (sample price)."

    @tool
    def check_stock(crop: str, qty: int) -> str:
        """Check whether qty kg of a crop is in stock. Use before promising an order."""
        left = STOCK_KG.get(crop.lower().strip(), 0)
        return (f"Yes — {left} kg in stock." if qty <= left
                else f"Only {left} kg in stock; {qty} kg is not available.")

    llm = ChatGroq(model=MODEL, temperature=0.2)
    system = """ROLE: You are the friendly assistant for MandiMitra.
RULES: Use get_price for prices and check_stock for stock; never guess them.
For any policy question, use search_facts and answer ONLY from what it returns.
If the answer isn't there, say "I'll check with the owner."
FORMAT: Under 60 words, friendly, English or Telugu matching the customer."""
    agent = create_agent(model=llm, tools=[get_price, check_stock, search_facts],
                         system_prompt=system, checkpointer=InMemorySaver())

    def chat(thread_id: str, text: str) -> str:
        config = {"configurable": {"thread_id": thread_id}}
        try:
            result = agent.invoke({"messages": [{"role": "user", "content": text}]}, config)
            return result["messages"][-1].content
        except Exception as e:
            print("Agent error:", e)
            return "Sorry, I'm a little busy. Please try again in a minute."

    print("\n=== Memory + RAG together (thread 'ravi') ===")
    print(chat("ravi", "Hi, I'm Ravi. Do you deliver? My order is about Rs 1,800."))
    print(chat("ravi", "Can I cancel tomorrow morning if I pick up tomorrow evening?"))
    print(chat("ravi", "What's my name, and do I have to pay in advance?"))

    print("\n=== Two threads: 'sravani' must not remember Ravi ===")
    print(chat("sravani", "What is my name?"))
    print("(If it answers Ravi, the threads are leaking. It should say it")
    print(" does not know, or ask for the name.)")

    print("\n=== Break it: ask something the facts don't cover ===")
    print(chat("ravi", "Do you sell biryani?"))
    print("(Correct: 'I'll check with the owner' — not an invented answer.)")

    print("\n=== Sign-off: run the Day 3 tests again ===")
    print("Run Day-3/task.py run_tests() with a fresh thread per question.")
    print("Aim for at least 80% pass. Add these Day 5 questions to tests.csv:")
    print("  Do you deliver?, pickup only | Can I cancel?, 12 hours |")
    print("  Can I pay by UPI?, UPI | Do you sell biryani?, check with the owner")


if __name__ == "__main__":
    main()
