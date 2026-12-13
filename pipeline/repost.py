"""Publish already-approved videos on extra platforms (e.g. Instagram added later).

Reads state/repost.json: {"queue": [{"key": "RUNID:IDX", "platforms": ["instagram"]}], "done": [...]}
"""
import os, sys, json, datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import approve, tg

ROOT = approve.ROOT
F = os.path.join(ROOT, "state", "repost.json")


def main():
    rp = json.load(open(F)) if os.path.exists(F) else {"queue": [], "done": []}
    st = tg.load_state(); left = []
    for job in rp["queue"]:
        run_id, idx = job["key"].split(":")
        item = json.load(open(os.path.join(approve.QDIR, f"{run_id}-{idx}.json")))
        try:
            video = approve.fetch_video(run_id, idx)
            tz = approve.TZ
            when = None
            if item.get("scheduled"):
                when = datetime.datetime.fromisoformat(item["scheduled"]).replace(tzinfo=tz)
            if not when or when < datetime.datetime.now(tz) + datetime.timedelta(minutes=15):
                when = datetime.datetime.now(tz) + datetime.timedelta(minutes=20)
            res = approve.upload(item, video, when, only=job["platforms"])
            job.update(result={k: res.get(k) for k in ("success", "request_id", "job_id")},
                       scheduled=when.strftime("%Y-%m-%dT%H:%M:%S"))
            rp["done"].append(job)
            local = when.astimezone(ZoneInfo("Europe/Madrid"))
            try: tg.send(st, f"📸 «{item['title'][:60]}» programado también en {', '.join(job['platforms'])} para el {local:%d/%m %H:%M}")
            except Exception as e: print("[repost] tg", e)
            print("[repost] ok", job["key"], job["platforms"])
        except Exception as e:
            job["error"] = str(e)[:400]; left.append(job); print("[repost] error", job["key"], e)
    rp["queue"] = left
    json.dump(rp, open(F, "w"), indent=1)


if __name__ == "__main__":
    main()
