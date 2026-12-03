"""
MandiMitra (final) — Telegram front door + terminal fallback.

Two modes:
  1. Telegram (if TELEGRAM_BOT_TOKEN is set): long-polls getUpdates, sends
     every buyer message through the supervisor graph, and sends replies
     back on Telegram. When an order needs approval, the Risk Card is sent
     to the owner chat (OWNER_TELEGRAM_CHAT_ID, or the same chat if unset)
     and the bot waits for the owner's next "yes"/"no" message before
     resuming with Command(resume=...).
  2. Terminal (no token): the Day 8 terminal loop — type a message, answer
     yes/no at the interrupt. Useful for testing and for the demo recording.

Setup (Telegram): message @BotFather on Telegram, create a bot, copy its
token into .env as TELEGRAM_BOT_TOKEN (never commit .env). Start a chat
with your bot, send /start, and set OWNER_TELEGRAM_CHAT_ID to your chat id
(send a message, then open
https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getUpdates to see it).

    pip install -r requirements.txt
    python app.py
"""

import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.FileHandler("team.log"),
                              logging.StreamHandler()])

from graph import graph  # noqa: E402

log = logging.getLogger("team")
API = "https://api.telegram.org/bot{}"


def tg_call(token: str, method: str, payload: dict):
    """One Telegram Bot API call (plain urllib, no extra library)."""
    req = urllib.request.Request(
        f"{API.format(token)}/{method}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    http_timeout = int(payload.get("timeout", 20)) + 10
    try:
        with urllib.request.urlopen(req, timeout=http_timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Telegram HTTP {e.code} on {method}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"Telegram network error on {method}: {e.reason}") from None


def risk_card_text(card: dict) -> str:
    o, risk = card["order"], card["risk_card"]
    return (f"OWNER — approve this order?\n"
            f"{o['buyer_name']} · {o['qty']} kg {o['crop']} · {o['pickup_date']} · {o['pickup_place']}\n"
            f"Agreed Rs {risk['agreed_unit_price']}/kg "
            f"(target Rs {risk['target_price']}, floor Rs {risk['floor_price']})\n"
            f"Total Rs {risk['total']} · Margin above floor Rs {risk['margin_above_floor_inr']} · "
            f"Stock left {risk['stock_left_kg']} kg\n"
            "Reply yes / no.")


def handle_message(message: str, config: dict):
    """Run one message through the graph. Returns (reply, interrupt_card_or_None)."""
    try:
        result = graph.invoke({"message": message, "done": []}, config)
    except GraphRecursionError:
        return ("Sorry, that took longer than expected. The owner will reply personally.", None)
    except Exception as e:
        log.exception("error")
        return (f"Sorry, something went wrong. Please try again. (error: {e})", None)
    if "__interrupt__" in result:
        return (None, result["__interrupt__"][0].value)
    return (result.get("reply", ""), None)


def resume_approval(config: dict, answer: str):
    """Resume a paused graph with the owner's yes/no."""
    result = graph.invoke(Command(resume=answer), config)
    return result.get("reply", "")


def run_terminal() -> None:
    print("MandiMitra — terminal mode (no TELEGRAM_BOT_TOKEN set).")
    print("Type a customer message, or 'quit'. Example: I'm Ravi, 100 kg tomato for tomorrow, pickup Tirupati")
    while True:
        msg = input("\n> ").strip()
        if msg.lower() == "quit":
            break
        config = {"configurable": {"thread_id": str(uuid.uuid4())},
                  "recursion_limit": 15}
        reply, card = handle_message(msg, config)
        if card is not None:
            print("\n" + risk_card_text(card))
            reply = resume_approval(config, input("yes / no: "))
        print("Bot:", reply)


def _tg_send(token: str, chat_id: str, text: str) -> None:
    resp = tg_call(token, "sendMessage", {"chat_id": chat_id, "text": text})
    msg_id = resp.get("result", {}).get("message_id")
    log.info("tg_out chat=%s message_id=%s ok=%s text=%s",
             chat_id, msg_id, resp.get("ok"), text)


def run_telegram(token: str) -> None:
    owner_chat = os.environ.get("OWNER_TELEGRAM_CHAT_ID") or os.environ.get("OWNER_CHAT_ID", "")
    print("MandiMitra — Telegram mode. Listening for messages (Ctrl+C to stop).", flush=True)
    offset = 0
    pending = {}  # owner_chat_id -> (config, buyer_chat_id)
    while True:
        try:
            data = tg_call(token, "getUpdates", {"offset": offset, "timeout": 30})
        except Exception as e:
            log.warning("Telegram poll error: %s", e)
            time.sleep(5)
            continue
        for update in data.get("result", []):
            offset = update["update_id"] + 1
            message = update.get("message", {})
            chat_id = str(message.get("chat", {}).get("id", ""))
            text = (message.get("text") or "").strip()
            if not chat_id or not text:
                continue
            log.info("tg_in chat=%s text=%s", chat_id, text)
            try:
                # Owner answering a pending approval?
                if chat_id in pending and text.lower() in ("yes", "y", "no", "n"):
                    config, buyer_chat_id = pending.pop(chat_id)
                    reply = resume_approval(config, text)
                    _tg_send(token, buyer_chat_id, reply)
                    if buyer_chat_id != chat_id:
                        _tg_send(token, chat_id, reply)
                    continue
                config = {"configurable": {"thread_id": str(uuid.uuid4())},
                          "recursion_limit": 15}
                reply, card = handle_message(text, config)
                if card is not None:
                    target = owner_chat or chat_id
                    pending[target] = (config, chat_id)
                    _tg_send(token, target, risk_card_text(card))
                    if target != chat_id:
                        _tg_send(token, chat_id, "Order noted — please wait for owner approval.")
                elif reply:
                    _tg_send(token, chat_id, reply)
            except Exception as e:
                log.warning("Telegram handle/send error: %s", e)


def main() -> None:
    token = "" if "--terminal" in sys.argv else os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if token:
        run_telegram(token)
    else:
        run_terminal()


if __name__ == "__main__":
    main()
