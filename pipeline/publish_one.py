"""One-off publish of a finished video that lives in the ci-results branch (owner-requested uploads only).

  python pipeline/publish_one.py publish/job.json

job.json: {"video": "<run_id>/…/file.mp4" (path inside ci-results), "kind": "long" | "short", "platforms": ["youtube"],
           "title": …, "description": …, "tags": […], "hashtags": […], "first_comment": …, "request_id": …}
"long" = normal 16:9 YouTube video, published right away. "short" = same call as the daily Shorts (approve.upload).
"""
import os, sys, json, subprocess, datetime, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import approve


def main():
    job = json.load(open(sys.argv[1])); os.makedirs("out", exist_ok=True); video = "out/publish.mp4"
    if job.get("kind") == "cancel":      # stop a scheduled post that must not go out (owner's order)
        hd = {"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}"}
        r = requests.get("https://api.upload-post.com/api/uploadposts/schedule", headers=hd, timeout=60)
        print("[cancel] schedule list", r.status_code, r.text[:3000], flush=True)
        try: jobs = r.json(); jobs = jobs.get("scheduled_posts") or jobs.get("jobs") or jobs.get("data") or (jobs if isinstance(jobs, list) else [])
        except Exception: jobs = []
        hit = [j for j in jobs if isinstance(j, dict) and job.get("match") and (job["match"].lower() in json.dumps(j).lower())]
        print("[cancel] matches", len(hit), [(j.get("job_id"), j.get("scheduled_date"), str(j.get("title"))[:50]) for j in hit], flush=True)
        for j in jobs:
            if isinstance(j, dict): print("[cancel] listed", j.get("job_id"), j.get("scheduled_date"), j.get("platforms"), str(j.get("title"))[:70], "| src", j.get("source_filename"), flush=True)
        if job.get("platform"):      # every scheduled post that would go to this platform (owner changes the YouTube account, 16-dic)
            hit += [j for j in jobs if isinstance(j, dict) and job["platform"] in (j.get("platforms") or []) and j not in hit]
        hit += [{"job_id": x} for x in job.get("job_ids", []) if x not in {str(j.get("job_id")) for j in hit}]      # exact ids from state/queue
        for j in hit:
            if j.get("job_id"):
                d = requests.delete("https://api.upload-post.com/api/uploadposts/schedule/" + str(j["job_id"]), headers=hd, timeout=60)
                print("[cancel] delete", j["job_id"], d.status_code, d.text[:300], flush=True)
        return
    if job.get("kind") == "stats":       # views / likes / retention of several finished uploads
        hd = {"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}"}
        for rid in job["request_ids"]:
            r = requests.get("https://api.upload-post.com/api/uploadposts/post-analytics/" + rid, headers=hd, timeout=60)
            try: y = r.json()["platforms"]["youtube"]; print("[status]", rid, y.get("post_url"), json.dumps(y.get("post_metrics")), flush=True)
            except Exception: print("[status]", rid, r.status_code, r.text[:400], flush=True)
        return
    if job.get("kind") == "status":      # what happened to an earlier upload?
        hd = {"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}"}
        for url in ("https://api.upload-post.com/api/uploadposts/status?request_id=" + job["request_id"],
                    "https://api.upload-post.com/api/uploadposts/status?job_id=" + str(job.get("job_id", "")),
                    "https://api.upload-post.com/api/uploadposts/post-analytics/" + job["request_id"]):
            try:
                r = requests.get(url, headers=hd, timeout=60); print("[status]", url.split("/api/")[1][:60], r.status_code, r.text[:6000], flush=True)
            except Exception as e: print("[status] error", e)
        return
    for x in job.get("cancel_ids", []):      # replace an earlier scheduled post of the same video (owner's order)
        d = requests.delete("https://api.upload-post.com/api/uploadposts/schedule/" + str(x), headers={"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}"}, timeout=60)
        print("[cancel] delete", x, d.status_code, d.text[:300], flush=True)
    br = job.get("branch", "ci-results")      # where the finished mp4 lives (ci-results, or asmr-assets for the ASMR experiments)
    subprocess.run(["git", "fetch", "-q", "origin", f"+refs/heads/{br}:refs/remotes/origin/{br}"], check=True)
    with open(video, "wb") as f:
        subprocess.run(["git", "show", f"origin/{br}:" + job["video"]], stdout=f, check=True)
    print("[publish] video", job["video"], os.path.getsize(video), "bytes", flush=True)
    if job.get("kind") == "short":
        item = {"title": job["title"], "description": job["description"], "hashtags": job.get("hashtags", []), "tags": job.get("tags", []),
                "first_comment": job.get("first_comment"), "share_line": job.get("share_line"), "no_series_tag": job.get("no_series_tag"), "run_id": job["request_id"], "idx": 1,
                "thumbnail": job.get("thumbnail")}      # path of a cover image inside this branch (e.g. publish/cover.jpg)
        when = datetime.datetime.now(approve.TZ) + datetime.timedelta(minutes=20)
        if job.get("when"):      # owner chose the hour: "YYYY-MM-DDTHH:MM" in the posting time zone (config post_timezone)
            when = datetime.datetime.fromisoformat(job["when"]).replace(tzinfo=approve.TZ)
            soon = datetime.datetime.now(approve.TZ) + datetime.timedelta(minutes=3)
            if job.get("late_ok") and when < soon: when = soon.replace(second=0, microsecond=0) + datetime.timedelta(minutes=1)      # the runners were busy: publish right away
            elif when < datetime.datetime.now(approve.TZ) + datetime.timedelta(minutes=10) and not job.get("late_ok"): raise SystemExit("[publish] 'when' is in the past: " + job["when"])
        print(json.dumps(approve.upload(item, video, when, only=job.get("platforms")))[:800]); return
    data = [("user", approve.profile()), ("platform[]", "youtube"), ("title", job["title"][:100]), ("description", job["description"][:4900]),
            ("privacyStatus", "public"), ("selfDeclaredMadeForKids", "false"), ("categoryId", "27"),
            ("defaultLanguage", "en"), ("defaultAudioLanguage", "en"), ("async_upload", "true"), ("request_id", job["request_id"])]
    if job.get("scheduled_date"): data += [("scheduled_date", job["scheduled_date"]), ("timezone", job.get("timezone", "Europe/Madrid"))]
    for t in job.get("tags", [])[:15]: data.append(("tags[]", t))
    with open(video, "rb") as f:
        r = requests.post("https://api.upload-post.com/api/upload",
                          headers={"Authorization": f"Apikey {os.environ['UPLOAD_POST_API_KEY']}", "Idempotency-Key": job["request_id"]},
                          data=data, files={"video": ("video.mp4", f, "video/mp4")}, timeout=900)
    try: j = r.json()
    except Exception: j = {"raw": r.text[:500]}
    print("[publish]", r.status_code, json.dumps(j)[:800], flush=True)
    if r.status_code >= 300 or j.get("success") is False: raise SystemExit(1)


if __name__ == "__main__":
    main()
