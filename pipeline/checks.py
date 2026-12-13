"""Connectivity checks for CI (never prints secrets)."""
import os, json, requests, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
out = {}
for k in ("GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "UPLOAD_POST_API_KEY"):
    out[k] = "set" if os.environ.get(k) else "MISSING"
try:
    tok = os.environ["TELEGRAM_BOT_TOKEN"]
    me = requests.get(f"https://api.telegram.org/bot{tok}/getMe", timeout=30).json()
    out["telegram_bot"] = me.get("result", {}).get("username") if me.get("ok") else me
    up = requests.get(f"https://api.telegram.org/bot{tok}/getUpdates", timeout=30).json()
    chats = {u["message"]["chat"]["id"] for u in up.get("result", []) if "message" in u and u["message"]["chat"]["type"] == "private"}
    out["telegram_private_chats_seen"] = len(chats)
except Exception as e:
    out["telegram_error"] = str(e)[:300]
try:
    r = requests.get("https://api.upload-post.com/api/uploadposts/users",
                     headers={"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}"}, timeout=60)
    j = r.json()
    out["uploadpost_status"] = r.status_code
    out["uploadpost_plan"] = j.get("plan"); out["uploadpost_limit"] = j.get("limit")
    out["uploadpost_profiles"] = {p.get("username"): sorted(k for k, v in (p.get("social_accounts") or {}).items() if v)
                                  for p in j.get("profiles", [])}
except Exception as e:
    out["uploadpost_error"] = str(e)[:300]
print(json.dumps(out, indent=1))
