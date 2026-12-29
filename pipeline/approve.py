"""Poll Telegram for ✅/❌ taps; schedule approved videos on YouTube Shorts via Upload-Post.

Runs every ~10 minutes from GitHub Actions. Needs TELEGRAM_BOT_TOKEN, UPLOAD_POST_API_KEY, GITHUB_TOKEN, GITHUB_REPOSITORY.
"""
import os, sys, json, io, zipfile, datetime, tempfile, requests
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QDIR = os.path.join(ROOT, "state", "queue")
CONFIG = json.load(open(os.path.join(ROOT, "config.json")))
TZ = ZoneInfo(CONFIG["post_timezone"])


def gh(path, **kw):
    r = requests.get(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}",
                     headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"},
                     timeout=120, **kw)
    r.raise_for_status(); return r


def fetch_item(item):
    """The finished mp4 of a queue item: the run's artifact, or (item["src"] = {"branch", "path"}) a file kept in a branch."""
    src = item.get("src")
    if not src: return fetch_video(item["run_id"], item.get("src_idx", item["idx"]))
    import subprocess
    br = src.get("branch", "ci-results")
    # one file through the API (a full fetch of ci-results is gigabytes and hung the job on 16-dic)
    path = os.path.join(tempfile.mkdtemp(), "video.mp4")
    r = requests.get(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/contents/{src['path']}?ref={br}",
                     headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github.raw"}, timeout=600)
    r.raise_for_status()
    open(path, "wb").write(r.content)
    if os.path.getsize(path) < 500_000: raise RuntimeError(f"video not found in {br}: {src['path']}")
    return path


def fetch_video(run_id, idx):
    arts = gh(f"actions/runs/{run_id}/artifacts?per_page=100").json()["artifacts"]
    art = next(a for a in arts if a["name"] == f"video-{idx}")
    z = zipfile.ZipFile(io.BytesIO(gh(f"actions/artifacts/{art['id']}/zip").content))
    name = next(n for n in z.namelist() if n.endswith(".mp4") and not n.endswith("_tg.mp4"))
    path = os.path.join(tempfile.mkdtemp(), "video.mp4"); open(path, "wb").write(z.read(name))
    return path


def retime(video, target):
    """Owner's order (16-dic): a video a little over 85 s is sped up to `target` seconds (picture + voice, same pitch)."""
    import subprocess, shutil
    if not shutil.which("ffmpeg"):
        subprocess.run("sudo apt-get update -qq; sudo apt-get install -y -qq ffmpeg >/dev/null", shell=True)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video]))
    f = dur / float(target)
    if not 1.0 < f <= 1.12: return video      # only small speed-ups; anything else is left untouched
    out = video.replace(".mp4", "_rt.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-filter_complex", f"[0:v]setpts=PTS/{f:.5f}[v];[0:a]atempo={f:.5f}[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
    new = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out]))
    print(f"[retime] {dur:.1f}s -> {new:.1f}s (x{f:.3f})", flush=True)
    return out


def next_slot(q):
    """Next free posting slot (local times from config), at least 20 minutes from now."""
    taken = {i.get("scheduled") for i in q["items"].values() if i.get("scheduled")}
    now = datetime.datetime.now(TZ) + datetime.timedelta(minutes=20)
    day = now.date()
    for _ in range(30):
        for hhmm in CONFIG["post_slots"]:
            h, m = map(int, hhmm.split(":"))
            t = datetime.datetime(day.year, day.month, day.day, h, m, tzinfo=TZ)
            if t > now and t.strftime("%Y-%m-%dT%H:%M:%S") not in taken:
                return t
        day += datetime.timedelta(days=1)
    return now + datetime.timedelta(hours=1)


_profile = None
_connected = []


def platforms():
    """Platforms from config that are actually connected in the Upload-Post profile."""
    profile()
    return [p for p in CONFIG.get("platforms", ["youtube"]) if p in _connected] or ["youtube"]


def profile():
    """Configured Upload-Post profile, or (auto) the first profile with YouTube connected."""
    global _profile
    if _profile: return _profile
    want = CONFIG.get("upload_post_profile", "auto")
    r = requests.get("https://api.upload-post.com/api/uploadposts/users",
                     headers={"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}"}, timeout=60).json()
    profs = r.get("profiles", [])
    names = [p.get("username") for p in profs]
    if want != "auto" and want in names:
        _profile = want
    else:
        yt = [p.get("username") for p in profs if (p.get("social_accounts") or {}).get("youtube")]
        if not yt: raise RuntimeError("No Upload-Post profile has YouTube connected")
        _profile = yt[0]
    prof = next(p for p in profs if p.get("username") == _profile)
    _connected[:] = [k for k, v in (prof.get("social_accounts") or {}).items() if v]
    return _profile


def ig_caption(item, max_tags=5):
    """Instagram caption: <= 5 targeted hashtags (Instagram's cap since 19-dic-2025, generic ones like #fyp/#viral
    don't help) and a 'send this to…' line, because sends weigh more than likes in Reels ranking."""
    import re
    body = re.sub(r"\s*#\w+", "", item.get("description", "")).strip()
    generic = {"#shorts", "#fyp", "#viral", "#funny", "#cartoon", "#animation", "#storytime"}
    tags = [h for h in item.get("hashtags", []) if h.lower() not in generic and h.lower() != "#inthistown"]
    if item.get("no_series_tag"): tags, share = tags[:max_tags], item.get("share_line") or "Send this to a friend who needs to see it 👀"      # ASMR shorts: nothing of the "In this town" series
    else:
        tags = (tags[:max_tags - 1] + ["#inthistown"] + (["#animation", "#storytime"] if len(tags) < 2 else []))[:max_tags]
        share = item.get("share_line") or "Send this to a friend who would survive in this town 👀"
    return (item["title"].strip() + "\n\n" + body + "\n\n" + share + "\n\n" + " ".join(tags)).strip()[:2150]


def upload(item, video, when, only=None):
    plats = [p for p in platforms() if (only is None or p in only)]
    if not plats: raise RuntimeError(f"none of {only} is connected in Upload-Post")
    title = item["title"].strip()
    # hashtags in the title: every block-town Short measured on 15-dic (350 views in hours on tiny channels, up to 17 M) carries the genre
    # tag in the TITLE; ours go "#shorts #roblox + 1 topic tag" (hashtags = [#shorts, #inthistown, #roblox, topic...]).
    for h in ["#shorts"] + [h for h in item.get("hashtags", []) if h != "#shorts"][1:3]:
        if h.lower() not in title.lower() and len(title) + len(h) + 1 <= 100: title += " " + h
    data = [("user", profile())] + [("platform[]", p) for p in plats] + [
            ("title", title[:100]), ("description", item["description"][:4900]),
            ("privacyStatus", "public"), ("selfDeclaredMadeForKids", "false"), ("containsSyntheticMedia", "true"),
            ("categoryId", "24"), ("defaultLanguage", "en"), ("defaultAudioLanguage", "en"),
            ("scheduled_date", when.strftime("%Y-%m-%dT%H:%M:%S")), ("timezone", CONFIG["post_timezone"]),
            ("async_upload", "true"), ("request_id", f"cubeville-{item['run_id']}-{item['idx']}{'-' + '-'.join(plats) if only else ''}{'-r' + str(item['resend']) if item.get('resend') else ''}")]
    if item.get("first_comment"):
        data.append(("first_comment", item["first_comment"][:300]))
    if "instagram" in plats:
        data += [("instagram_description", ig_caption(item)),
                 ("media_type", "REELS"), ("share_to_feed", "true"), ("is_ai_generated", "true")]
    for t in item.get("tags", [])[:10]:
        data.append(("tags[]", t))
    with open(video, "rb") as f:
        files = {"video": ("video.mp4", f, "video/mp4")}
        # 19-dic (owner): a cover with the peak moment. Upload-Post takes 'thumbnail' on the upload itself (docs: api/youtube-thumbnail).
        th = item.get("thumbnail")
        if th and os.path.exists(th): files["thumbnail"] = ("cover.jpg", open(th, "rb").read(), "image/jpeg")
        r = requests.post("https://api.upload-post.com/api/upload",
                          headers={"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}",
                                   "Idempotency-Key": f"cubeville-{item['run_id']}-{item['idx']}{'-' + '-'.join(plats) if only else ''}{'-r' + str(item['resend']) if item.get('resend') else ''}"},
                          data=data, files=files, timeout=600)
    try: j = r.json()
    except Exception: j = {"raw": r.text[:500]}
    if r.status_code >= 300 or j.get("success") is False:
        raise RuntimeError(f"upload-post {r.status_code}: {json.dumps(j)[:600]}")
    return j


def main():
    st = tg.load_state()
    q = {"items": {}}
    os.makedirs(QDIR, exist_ok=True)
    for fn in os.listdir(QDIR):
        if fn.endswith(".json"):
            it = json.load(open(os.path.join(QDIR, fn))); q["items"][f"{it['run_id']}:{it['idx']}"] = it
    ask(st, q); move(q)
    ups = tg.updates(st)
    for u in ups:
        msg = u.get("message")
        if msg and msg.get("text", "").strip().lower() in ("/estado", "estado", "/status"):
            pend = [i for i in q["items"].values() if i["status"] == "pending"]
            sch = sorted([i for i in q["items"].values() if i["status"] == "scheduled"], key=lambda i: i["scheduled"])
            lines = [f"⏳ Pendientes de revisar: {len(pend)}", f"📅 Programados: {len(sch)}"]
            lines += [f"  · {i['scheduled'][5:16].replace('T', ' ')} — {i['title'][:45]}" for i in sch[-8:]]
            tg.send(st, "\n".join(lines))
        cb = u.get("callback_query")
        if not cb: continue
        try:
            action, key = cb["data"].split("|", 1)
        except ValueError:
            continue
        item = q["items"].get(key)
        if not item:  # the video may have been queued after this job started: refresh from main once
            os.system(f"cd {ROOT} && git pull -q --rebase origin main >/dev/null 2>&1")
            p = os.path.join(QDIR, key.replace(":", "-") + ".json")
            if os.path.exists(p): item = q["items"][key] = json.load(open(p))
        if not item or item["status"] not in ("pending", "error"):
            tg.answer(cb["id"], "Ya estaba gestionado"); continue
        chat = cb["message"]["chat"]["id"]; mid = cb["message"]["message_id"]
        if action == "no":
            item["status"] = "discarded"; tg.answer(cb["id"], "Descartado")
            tg.edit_caption(chat, mid, item["caption"] + "\n\n❌ <b>Descartado</b>")
            continue
        tg.answer(cb["id"], "Subiendo a YouTube…")
        try:
            video = fetch_item(item)
            if item.get("retime"): video = retime(video, item["retime"])
            when = next_slot(q)
            if item.get("slot"):      # hour agreed in chat, if it is still ahead
                w2 = datetime.datetime.fromisoformat(item["slot"]).replace(tzinfo=TZ)
                if w2 > datetime.datetime.now(TZ) + datetime.timedelta(minutes=12): when = w2
            res = upload(item, video, when, only=item.get("only"))
            item.update(status="scheduled", scheduled=when.strftime("%Y-%m-%dT%H:%M:%S"), platforms=item.get("only") or platforms(),
                        upload_response={k: res.get(k) for k in ("request_id", "job_id", "post_id", "success")})
            local = when.astimezone(ZoneInfo("Europe/Madrid"))
            where = " + ".join({"youtube": "YouTube", "instagram": "Instagram", "tiktok": "TikTok"}.get(p, p) for p in (item.get("only") or platforms()))
            tg.edit_caption(chat, mid, item["caption"] + f"\n\n✅ <b>Programado</b> en {where} para el {local:%d/%m a las %H:%M} (hora España)")
        except Exception as e:
            item["status"] = "error"; item["error"] = str(e)[:500]
            tg.edit_caption(chat, mid, item["caption"] + f"\n\n⚠️ Error al subir: {str(e)[:200]}\nPulsa ✅ otra vez más tarde.")
            tg._api("editMessageReplyMarkup", chat_id=chat, message_id=mid,
                    reply_markup={"inline_keyboard": [[{"text": "✅ Reintentar", "callback_data": f"ok|{key}"},
                                                       {"text": "❌ Descartar", "callback_data": f"no|{key}"}]]})
            print("[approve] error", e)
    autoapprove(st, q)
    for it in q["items"].values():
        json.dump(it, open(os.path.join(QDIR, f"{it['run_id']}-{it['idx']}.json"), "w"), indent=1)
    tg.save_state(st)
    print(f"[approve] processed {len(ups)} updates")


def ask(st, q):
    """Items with status "ask" (written by a Claude session on the owner's order): the video is sent to Telegram again with
    ✅/❌ and waits as "pending" - e.g. a finished video that must go to another platform/channel, only with his OK."""
    import subprocess, shutil
    for key, item in q["items"].items():
        if item.get("status") != "ask": continue
        try:
            if not shutil.which("ffmpeg"):
                subprocess.run("sudo apt-get update -qq; sudo apt-get install -y -qq ffmpeg >/dev/null", shell=True)
            video = fetch_item(item)
            small = video.replace(".mp4", "_tg.mp4")
            subprocess.run(["ffmpeg", "-y", "-i", video, "-vf", "scale=720:1280", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
                            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", small], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            msg = tg.send_video(st, small, item["caption"], buttons=[[{"text": "✅ Publicar", "callback_data": f"ok|{key}"},
                                                                     {"text": "❌ Descartar", "callback_data": f"no|{key}"}]])
            item.update(status="pending", message_id=msg["message_id"]); print("[ask] sent", key, flush=True)
        except Exception as e:
            item["ask_error"] = str(e)[:300]; print("[ask] error", key, e, flush=True)


def move(q):
    """Items with status "move" (owner asked in chat for another hour): the scheduled Upload-Post job is cancelled and the
    video is scheduled again at item["slot"] ("YYYY-MM-DDTHH:MM" in post_timezone), same platforms as before."""
    hd = {"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}"}
    for key, item in q["items"].items():
        if item.get("status") != "move": continue
        try:
            old = (item.get("upload_response") or {}).get("job_id")
            if old:
                d = requests.delete("https://api.upload-post.com/api/uploadposts/schedule/" + str(old), headers=hd, timeout=60)
                print("[move] cancel", old, d.status_code, d.text[:200], flush=True)
                if d.status_code >= 300: raise RuntimeError(f"cancel failed {d.status_code}")
            video = fetch_item(item)
            if item.get("retime"): video = retime(video, item["retime"])
            when = datetime.datetime.fromisoformat(item["slot"]).replace(tzinfo=TZ)
            item["resend"] = int(item.get("resend") or 0) + 1
            res = upload(item, video, when, only=item.get("only"))
            item.update(status="scheduled", scheduled=when.strftime("%Y-%m-%dT%H:%M:%S"),
                        upload_response={k: res.get(k) for k in ("request_id", "job_id", "post_id", "success")})
            print(f"[move] {key} -> {when}", flush=True)
        except Exception as e:
            item["status"] = "error"; item["error"] = str(e)[:500]; print("[move] error", key, e, flush=True)


def autoapprove(st, q):
    """Bernat can authorise in chat to publish pending videos without Telegram: state/autoapprove.json
    {"until": "<UTC ISO>", "by": "..."} -> every PENDING item is scheduled as if ✅ was tapped, until that time."""
    import datetime as dt
    p = os.path.join(ROOT, "state", "autoapprove.json")
    if not os.path.exists(p): return
    cfg = json.load(open(p))
    until = dt.datetime.fromisoformat(cfg["until"].replace("Z", "+00:00"))
    if dt.datetime.now(dt.timezone.utc) > until: return
    chat = tg.chat_id(st)
    for key, item in q["items"].items():
        if item["status"] != "pending": continue
        try:
            video = fetch_item(item)
            if item.get("retime"): video = retime(video, item["retime"])
            when = next_slot(q)
            if item.get("slot"):      # owner picked the hour in chat: "YYYY-MM-DDTHH:MM" in post_timezone
                when = datetime.datetime.fromisoformat(item["slot"]).replace(tzinfo=TZ)
            res = upload(item, video, when, only=item.get("only"))
            item.update(status="scheduled", scheduled=when.strftime("%Y-%m-%dT%H:%M:%S"), platforms=item.get("only") or platforms(),
                        auto_approved=cfg.get("by", "chat"),
                        upload_response={k: res.get(k) for k in ("request_id", "job_id", "post_id", "success")})
            local = when.astimezone(ZoneInfo("Europe/Madrid"))
            note = f"\n\n✅ <b>Autoaprobado</b> (lo autorizaste en el chat) · programado {local:%d/%m %H:%M} (hora España)"
            try:
                if item.get("message_id"): tg.edit_caption(chat, item["message_id"], item["caption"] + note)
            except Exception as e:
                print("[auto] caption edit failed", e)
            print(f"[auto] scheduled {key} at {when}")
        except Exception as e:
            item["status"] = "error"; item["error"] = str(e)[:500]; print("[auto] error", key, e)


def loop(minutes):
    """Poll Telegram for a while (right after videos are sent), saving state after every change."""
    import time, subprocess
    end = time.time() + minutes * 60
    while time.time() < end:
        # state was already pushed to main by save_state.sh: discard local copy and take the newest
        subprocess.run(["git", "reset", "-q", "--hard"], cwd=ROOT)
        subprocess.run(["git", "pull", "-q", "origin", "main"], cwd=ROOT)
        main()
        subprocess.run([os.path.join(ROOT, ".github", "scripts", "save_state.sh"), "approvals"], cwd=ROOT)
        pending = [f for f in os.listdir(QDIR) if f.endswith(".json") and json.load(open(os.path.join(QDIR, f)))["status"] in ("pending", "error")]
        if not pending:
            print("[approve] nothing pending, stopping"); return
        time.sleep(30)


if __name__ == "__main__":
    if "--loop" in sys.argv:
        loop(float(sys.argv[sys.argv.index("--loop") + 1]))
    else:
        main()
