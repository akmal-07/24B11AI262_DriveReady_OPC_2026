# MandiMitra — 2-minute demo script

## Setup before recording
- `final/` running (`python app.py`) with Telegram mode on, or terminal mode
  if Telegram is not ready. Have the Google Sheet and the project Gmail
  inbox open in two tabs, ready to show.
- Seeded demo data only: tomato 400 kg, onion 300 kg, banana 150 kg;
  sample prices tomato Rs 18/kg (floor Rs 14), onion Rs 28/kg, banana Rs 35/kg.
- One phone as the buyer, one as the owner (or two Telegram chats).

## Script (about 2 minutes)

**0:00–0:15 — the problem, one sentence**
"A tomato farmer near Tirupati harvests in the morning, has crates to sell
today, and no staff — buyers message him in Telugu all day, haggle, and
disappear while he is in the field."

**0:15–0:45 — the haggle (live Telegram, in Telugu)**
Buyer (on Telegram): "Tomato 100 kg kavali, rate enti?"
Agent answers the rate and stock. Buyer: "Rs 15/kg ista?"
Agent counters — Rs 16/kg, and because it is 100 kg of tomato, it offers
the bundle: 20 kg onion at floor price. Buyer agrees.
Say, while it happens: "The price is not invented by the AI — it comes
from a Python pricing tool with a hard floor price."

**0:45–1:15 — owner approval (the Risk Card)**
Show the owner's phone: the Risk Card arrives — agreed Rs 16/kg vs target
Rs 18 and floor Rs 14, total, margin above the floor in rupees, stock left
after this order, pickup date. Owner taps yes.
Say: "Nothing is saved or invoiced before the owner says yes."

**1:15–1:45 — the proof**
Show the Google Sheet: the new row appears. Show the Gmail inbox: the
invoice arrives (buyer, crop, quantity, rate, total, pickup date, UPI on
delivery). Show the buyer's phone: "Confirmed, Ravi! 100 kg tomato for
tomorrow, Rs 1,600."

**1:45–2:00 — close**
"What it does: it sells for one farmer, in Telugu, end to end. How it
works: a LangGraph supervisor team — Marketing, Sales, Operations — with
deterministic pricing tools, ChromaDB facts, and an owner approval gate.
What is next: live Agmarknet prices instead of sample prices, and more
farmers on the same team."

## If something goes wrong live
Keep recording. Fall back to the terminal mode (`python app.py` in
`final/`, no Telegram token needed) and run the same order there — the
Risk Card, the CSV row and the invoice text file are the same proof.
Do not debug on camera.
