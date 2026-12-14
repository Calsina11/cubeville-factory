"""Send a finished video to Telegram with Approve / Discard buttons and queue it as pending.

python pipeline/notify.py VIDEO.mp4 STORY.json RUN_ID INDEX
"""
import os, sys, json, subprocess, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QDIR = os.path.join(ROOT, "state", "queue")


def tg_copy(src, dst):
    """Telegram bots may upload max 50 MB: send a lighter 720p copy, keep the full one for YouTube."""
    subprocess.run(["ffmpeg", "-y", "-i", src, "-vf", "scale=720:1280", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "26", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", dst],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dst


def main():
    video, story_path, run_id, idx = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    story = json.load(open(story_path))
    st = tg.load_state()
    small = tg_copy(video, video.replace(".mp4", "_tg.mp4"))
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video]))
    key = f"{run_id}:{idx}"
    cap = (f"🎬 <b>{story['youtube_title']}</b>\n"
           f"Regla: {story.get('rule', '')}\n⏱ {dur:.0f}s · #{idx}")
    msg = tg.send_video(st, small, cap, buttons=[[{"text": "✅ Publicar", "callback_data": f"ok|{key}"},
                                                  {"text": "❌ Descartar", "callback_data": f"no|{key}"}]])
    item = {"status": "pending", "run_id": run_id, "idx": idx, "story_id": story.get("id"),
                       "title": story["youtube_title"], "description": story.get("description", ""),
                       "tags": story.get("tags", []), "hashtags": story.get("hashtags", []),
                       "first_comment": story.get("first_comment", ""), "share_line": story.get("share_line"),
                       "structure": story.get("structure"), "mood": story.get("mood"), "message_id": msg["message_id"], "caption": cap,
                       "created": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z"}
    os.makedirs(QDIR, exist_ok=True)
    json.dump(item, open(os.path.join(QDIR, f"{run_id}-{idx}.json"), "w"), indent=1)
    print("[notify] sent", key)


if __name__ == "__main__":
    main()
