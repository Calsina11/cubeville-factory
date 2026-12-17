"""Send a finished video to Telegram with Approve / Discard buttons and queue it as pending.

python pipeline/notify.py VIDEO.mp4 STORY.json RUN_ID INDEX
"""
import os, sys, json, subprocess, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QDIR = os.path.join(ROOT, "state", "queue")


# 17-dic: the outcome kind is shown to the owner, so his ✅/❌ also tell which endings he likes (state/queue keeps it).
ENDING_ES = {"win": "gana", "backfire": "le sale el tiro por la culata", "glorious_fail": "fracaso glorioso",
             "culprit": "el narrador era la causa", "upstaged": "otro le roba el final", "draw": "empate absurdo"}

def tg_copy(src, dst):
    """Telegram bots may upload max 50 MB: send a lighter 720p copy, keep the full one for YouTube."""
    subprocess.run(["ffmpeg", "-y", "-i", src, "-vf", "scale=720:1280", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "26", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", dst],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dst


def _narrator_look(story):
    """The outfit plan.py gave the narrator (same seed), so a Part 2 can dress him the same."""
    if isinstance(story.get("narrator_look"), dict): return story["narrator_look"]
    try:
        import zlib
        from plan import _hero_look
        return _hero_look(zlib.crc32(story.get("id", "x").encode()) % 10_000)
    except Exception:
        return None

def main():
    video, story_path, run_id, idx = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    story = json.load(open(story_path))
    st = tg.load_state()
    small = tg_copy(video, video.replace(".mp4", "_tg.mp4"))
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video]))
    key = f"{run_id}:{idx}"
    # GOLDEN RULE (Bernat, 15-dic): nothing is published under 61 s or over 85 s. The video is still sent to Telegram so the
    # owner sees it, but it is queued as "too_short"/"too_long": no button, no auto-approval, never uploaded.
    bad = "too_short" if dur < 61.0 else ("too_long" if dur > 85.5 else None)
    cap = (f"🎬 <b>{story['youtube_title']}</b>\n"
           f"Regla: {story.get('rule', '')}\n⏱ {dur:.0f}s · #{idx}"
           + (f" · {story.get('structure') or '?'} / final: {ENDING_ES.get(story.get('ending_type'), story.get('ending_type'))}" if story.get("ending_type") else ""))
    if bad: cap += f"\n\n⛔ <b>No se publica</b>: dura {dur:.0f}s y la regla es 61-85s."
    msg = tg.send_video(st, small, cap, buttons=None if bad else [[{"text": "✅ Publicar", "callback_data": f"ok|{key}"},
                                                  {"text": "❌ Descartar", "callback_data": f"no|{key}"}]])
    item = {"status": bad or "pending", "duration": round(dur, 1), "layout": story.get("layout"), "runner_style": story.get("runner_style"), "tease": bool(story.get("tease")), "title_style": story.get("title_style"), "headline_mode": story.get("headline_mode") or "full", "ending_type": story.get("ending_type"), "model": story.get("model"), "run_id": run_id, "idx": idx, "story_id": story.get("id"),
                       "title": story["youtube_title"], "description": story.get("description", ""),
                       "tags": story.get("tags", []), "hashtags": story.get("hashtags", []),
                       "first_comment": story.get("first_comment", ""), "share_line": story.get("share_line"),
                       "structure": story.get("structure"), "mood": story.get("mood"),
                       "rule": story.get("rule", ""), "cast": story.get("cast") or {}, "narrator_look": _narrator_look(story), "part": story.get("part", 1), "message_id": msg["message_id"], "caption": cap,
                       "created": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z"}
    os.makedirs(QDIR, exist_ok=True)
    json.dump(item, open(os.path.join(QDIR, f"{run_id}-{idx}.json"), "w"), indent=1)
    print("[notify] sent", key)


if __name__ == "__main__":
    main()
