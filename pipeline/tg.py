"""Tiny Telegram Bot API client (no dependencies beyond requests)."""
import os, json, time, requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state", "telegram.json")


def _api(method, **kw):
    tok = os.environ["TELEGRAM_BOT_TOKEN"]
    files = kw.pop("files", None)
    for attempt in range(4):      # api.telegram.org sometimes resets the TLS handshake (approve run 49553416179): retry with backoff
        try:
            if files:
                for f in files.values():
                    if hasattr(f, "seek"): f.seek(0)
            r = requests.post(f"https://api.telegram.org/bot{tok}/{method}", data=kw if files else None,
                              json=None if files else kw, files=files, timeout=300)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(5 * (attempt + 1) ** 2); continue
            break
        except (requests.ConnectionError, requests.Timeout) as e:
            if attempt == 3: raise
            print(f"[tg] {method}: {type(e).__name__}, retry {attempt + 1}/3", flush=True); time.sleep(5 * (attempt + 1) ** 2)
    j = r.json()
    if not j.get("ok"):
        raise RuntimeError(f"telegram {method}: {j}")
    return j["result"]


def load_state():
    return json.load(open(STATE)) if os.path.exists(STATE) else {"chat_id": None, "offset": 0}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True); json.dump(st, open(STATE, "w"), indent=1)


def updates(st):
    res = _api("getUpdates", offset=st.get("offset", 0), timeout=0, allowed_updates=["message", "callback_query"])
    for u in res:
        st["offset"] = u["update_id"] + 1
        msg = u.get("message")
        if msg and msg.get("chat", {}).get("type") == "private" and not st.get("chat_id"):
            st["chat_id"] = msg["chat"]["id"]
    return res


def chat_id(st):
    if not st.get("chat_id"):  # newest saved state on main (approve.py may have learned the chat already)
        try:
            import subprocess
            subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "main"], cwd=ROOT, check=True)
            remote = json.loads(subprocess.check_output(["git", "show", "FETCH_HEAD:state/telegram.json"], cwd=ROOT))
            if remote.get("chat_id"): st["chat_id"] = remote["chat_id"]
        except Exception as e:
            print("[tg] could not read state from main:", e)
    if not st.get("chat_id"):
        updates(st)
    if not st.get("chat_id"):
        raise RuntimeError("No chat yet: open the bot in Telegram and send it any message (e.g. 'hola').")
    return st["chat_id"]


def send(st, text, **kw):
    return _api("sendMessage", chat_id=chat_id(st), text=text, **kw)


def send_video(st, path, caption, buttons=None):
    kw = {"chat_id": str(chat_id(st)), "caption": caption[:1000], "supports_streaming": "true", "parse_mode": "HTML"}
    if buttons:
        kw["reply_markup"] = json.dumps({"inline_keyboard": buttons})
    with open(path, "rb") as f:
        return _api("sendVideo", files={"video": f}, **kw)


def answer(cb_id, text=""):
    try: _api("answerCallbackQuery", callback_query_id=cb_id, text=text)
    except Exception as e: print("[tg] answer failed", e)


def edit_caption(chat, msg_id, caption):
    try: _api("editMessageCaption", chat_id=chat, message_id=msg_id, caption=caption[:1000], parse_mode="HTML",
              reply_markup={"inline_keyboard": []})
    except Exception as e: print("[tg] edit failed", e)
