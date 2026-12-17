"""Collect views / likes / comments of our published videos from Upload-Post into knowledge/metrics.json.

Upload-Post per-post analytics (docs.upload-post.com/api/get-analytics, read 2026-12-14):
  GET https://api.upload-post.com/api/uploadposts/post-analytics/{request_id}  (Authorization: Apikey KEY)
  -> {"platforms": {"youtube": {"post_url", "post_metrics": {"views", "likes", "comments", ...}}, "instagram": {...}}}
Live endpoint limit: 100 requests / 5 min, so each video is refreshed at most every REFRESH_H hours and only while it
is younger than MAX_AGE_D days (Shorts get almost no new impressions after ~30 days). Never raises: metrics are
a nice-to-have and must not break the approval job that calls it.
"""
import os, json, glob, statistics, datetime as dt
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "knowledge", "metrics.json")
API = "https://api.upload-post.com/api/uploadposts/post-analytics/"
REFRESH_H, MAX_AGE_D, MAX_CALLS = 3, 35, 30   # up to 2 requests per video (live + /cached) < 100 / 5 min
KEEP = ("views", "likes", "comments", "shares", "saves", "reach", "favorites",
        # retention (docs read 2026-12-14): YouTube via the /cached variant once YouTube Analytics has the report,
        # Instagram Reels skip rate = % who swipe away in the first seconds (our hook metric)
        "average_view_duration_seconds", "average_view_percentage", "reels_skip_rate", "crossposted_views")


def _now():
    return dt.datetime.now(dt.timezone.utc)


def _load():
    try:
        d = json.load(open(OUT))
    except Exception:
        d = {}
    vids = {v.get("request_id") or v.get("story_id"): v for v in d.get("videos", [])}
    return d, vids


def _backfill_72h(v, tz):
    """Older videos: take the first history point at >= 72 h after publishing (views only)."""
    if v.get("at72h") or not v.get("published"): return
    try:
        pub = dt.datetime.fromisoformat(v["published"])
        pub = pub.replace(tzinfo=tz or dt.timezone.utc) if pub.tzinfo is None else pub
        for h in v.get("history") or []:
            age = (dt.datetime.fromisoformat(h["t"]) - pub).total_seconds() / 3600
            if age >= 72:
                v["at72h"] = {"age_h": round(age, 1), "from": "history", **{n: {"views": x} for n, x in h.items() if n != "t" and x is not None}}
                return
    except Exception as e:
        print("[metrics] 72h", v.get("request_id"), str(e)[:100])


def ab_summary(videos):
    """Median views at 72 h per A/B arm (tease, layout, structure) and platform, so the arms compare videos of the same age."""
    import statistics
    out = {}
    for key in ("tease", "layout", "structure", "title_style", "headline_mode", "ending_type"):
        arms = {}
        for v in videos:
            a = v.get("at72h")
            if not a or v.get(key) is None: continue
            for n in ("youtube", "instagram"):
                x = (a.get(n) or {})
                if x.get("views") is None: continue
                arm = arms.setdefault(f"{key}={v.get(key)}", {}).setdefault(n, {"views": [], "skip": []})
                arm["views"].append(x["views"])
                if x.get("reels_skip_rate") is not None: arm["skip"].append(x["reels_skip_rate"])
        for arm, plats in arms.items():
            out[arm] = {n: {"n": len(p["views"]), "median_views": statistics.median(p["views"]),
                            **({"median_skip": statistics.median(p["skip"])} if p["skip"] else {})} for n, p in plats.items()}
    return out


def outliers(videos, last=20):
    """17-dic (hemeroteca Amplify, 70 M Shorts; Tested for Creators): judge a video against the channel's OWN recent
    median, not raw views. outlier = views / median (floor 10) of up to the 20 previous videos (each at 72 h when known, else now),
    per platform; >= 2.4x = top 25 %, >= 7.4x = 'viral' (top 10 %). Needs 3 previous videos. Mutates `videos`."""
    def val(v, n):
        x = ((v.get("at72h") or {}).get(n) or {}).get("views")
        return x if x is not None else ((v.get("platforms") or {}).get(n) or {}).get("views")
    vs = sorted(videos, key=lambda v: v.get("published") or "")
    for i, v in enumerate(vs):
        o = {}
        for n in (v.get("platforms") or {}):
            cur = val(v, n)
            prev = [x for x in (val(u, n) for u in vs[max(0, i - last):i]) if x is not None]
            if cur is None or len(prev) < 3: continue
            med = max(10, statistics.median(prev))      # floor: a channel at ~0 views would give absurd ratios
            o[n] = round(cur / med, 2)
        if o: v["outlier"] = o
        else: v.pop("outlier", None)


def collect():
    key = os.environ.get("UPLOAD_POST_API_KEY")
    if not key: print("[metrics] no UPLOAD_POST_API_KEY"); return
    d, vids = _load()
    calls = 0
    tz = None
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(json.load(open(os.path.join(ROOT, "config.json")))["post_timezone"])
    except Exception:
        pass
    for f in sorted(glob.glob(os.path.join(ROOT, "state", "queue", "*.json"))):
        try:
            it = json.load(open(f))
            rid = (it.get("upload_response") or {}).get("request_id")
            if it.get("status") != "scheduled" or not rid or not it.get("scheduled"): continue
            when = dt.datetime.fromisoformat(it["scheduled"])
            when = when.replace(tzinfo=tz or dt.timezone.utc) if when.tzinfo is None else when
            age_h = (_now() - when).total_seconds() / 3600
            if age_h < 1 or age_h > MAX_AGE_D * 24: continue
            v = vids.setdefault(rid, {})
            last = v.get("fetched_at")
            if last and (_now() - dt.datetime.fromisoformat(last)).total_seconds() < REFRESH_H * 3600: continue
            if calls >= MAX_CALLS: break
            calls += 1
            r = requests.get(API + rid, headers={"Authorization": f"Apikey {key}"}, timeout=60)
            v.update(request_id=rid, story_id=it.get("story_id"), title=it.get("title"), published=it["scheduled"],
                     structure=it.get("structure"), fetched_at=_now().isoformat(timespec="seconds"))
            if r.status_code != 200:
                v["error"] = f"HTTP {r.status_code}: {r.text[:120]}"; continue
            v.pop("error", None)
            plats = {}
            for name, p in (r.json().get("platforms") or {}).items():
                m = (p or {}).get("post_metrics") or {}
                plats[name] = {k: m.get(k) for k in KEEP if m.get(k) is not None}
                if p.get("post_url"): plats[name]["url"] = p["post_url"]
            if not (plats.get("youtube") or {}).get("average_view_percentage"):
                try:   # the cached report carries YouTube retention when available; never fatal
                    rc = requests.get(API + rid + "/cached", headers={"Authorization": f"Apikey {key}"}, timeout=60)
                    if rc.status_code == 200:
                        for name, p in (rc.json().get("platforms") or {}).items():
                            m = (p or {}).get("post_metrics") or {}
                            for k in KEEP[7:]:
                                if m.get(k) is not None: plats.setdefault(name, {})[k] = m[k]
                except Exception as e:
                    print("[metrics] cached", rid, str(e)[:100])
            v["platforms"] = plats
            v["mood"] = it.get("mood")
            for k_ in ("layout", "runner_style", "tease", "title_style", "headline_mode", "ending_type", "duration", "model"):
                if it.get(k_) is not None: v[k_] = it.get(k_)
            v.setdefault("history", []).append({"t": v["fetched_at"], **{n: x.get("views") for n, x in plats.items()}})
            v["history"] = v["history"][-40:]
            if age_h >= 72 and not v.get("at72h"):   # 16-dic (hemeroteca, Agentio/vidIQ): ~70 % of the views arrive in 72 h -> compare videos at the same age
                v["at72h"] = {"age_h": round(age_h, 1), **{n: {k: x.get(k) for k in ("views", "likes", "comments", "reels_skip_rate") if x.get(k) is not None} for n, x in plats.items()}}
        except Exception as e:
            print("[metrics] skip", os.path.basename(f), str(e)[:150])
    videos = sorted(vids.values(), key=lambda v: v.get("published") or "", reverse=True)
    for v in videos:
        _backfill_72h(v, tz)
    try:
        outliers(videos)
    except Exception as e:
        print("[metrics] outliers", str(e)[:120])
    try:
        d["ab_72h"] = ab_summary(videos)
    except Exception as e:
        print("[metrics] ab_72h", str(e)[:120])
    tot = {}
    for v in videos:
        for n, x in (v.get("platforms") or {}).items():
            tot[n] = tot.get(n, 0) + (x.get("views") or 0)
    d.update(updated=_now().isoformat(timespec="seconds"), source="Upload-Post post-analytics", total_views=tot, videos=videos)
    json.dump(d, open(OUT, "w"), indent=1, ensure_ascii=False)
    print(f"[metrics] {calls} API calls, {len(videos)} videos, total views {tot}")


if __name__ == "__main__":
    collect()
