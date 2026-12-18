"""Join rendered shots, captions, narration, music and sfx into the final 1080x1920 MP4."""
import os, re, sys, glob, subprocess, json, random
from audio import music, sfx_whoosh, sfx_boom, sfx_ding, sfx_punch, sfx_foley, sfx_swell, sfx_slide, sfx_coin, _dur
from layout import split as _split

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "assets", "fonts")


RUNNER_DIR = os.path.join(ROOT, "assets", "runner")


def _runner_seed(clip):
    import re
    m = re.search(r"_s(\d+)", os.path.basename(clip))
    return int(m.group(1)) if m else None


def runner_hud(pieces, total, out_ass):
    """Coin counter over the gameplay (Subway-style dopamine): a gold coin + the running total, +1 with a small pop exactly
    when a coin of the clip on screen is collected (frames from engine/runner_plan.py, the same plan that rendered the
    clip). The total keeps climbing across the hard cuts, as if it were one long run. Top-left of the bottom half: clear of
    the caption on the seam, the level badges (centre) and the platforms' buttons (right edge and bottom)."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "engine"))
    from runner_plan import coin_frames, stop_frames
    times = []; resets = []
    for (clip, t0, off, seg) in pieces:
        sd = _runner_seed(clip)
        if sd is None: continue
        for f in coin_frames(sd, 90):
            tc = (f - 1) / 30.0
            if off <= tc < off + seg: times.append(t0 + tc - off)
        for (_f0, f1) in stop_frames(sd, 90):      # the run restarts: the counter goes back to 0
            tc = (f1 - 1) / 30.0
            if off <= tc < off + seg: resets.append(t0 + tc - off)
    times = sorted(t for t in times if t < total); resets = sorted(t for t in resets if t < total)
    def ts(t):
        t = max(0.0, t); return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"
    font = "Luckiest Guy"
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 960
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Num,{font},76,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,2,0,1,7,4,4,0,0,0,1
Style: Coin,{font},10,&H003CC9FF,&H003CC9FF,&H00106BA8,&H78000000,0,0,0,0,100,100,0,0,1,5,4,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    circle = "m 0 -30 b 17 -30 30 -17 30 0 b 30 17 17 30 0 30 b -17 30 -30 17 -30 0 b -30 -17 -17 -30 0 -30"
    inner = "m 0 -17 b 9 -17 17 -9 17 0 b 17 9 9 17 0 17 b -9 17 -17 9 -17 0 b -17 -9 -9 -17 0 -17"
    ev.append(f"Dialogue: 0,{ts(0)},{ts(total)},Coin,,0,0,0,,{{\\an7\\pos(78,158)\\p1}}{circle}{{\\p0}}")
    ev.append(f"Dialogue: 1,{ts(0)},{ts(total)},Coin,,0,0,0,,{{\\an7\\pos(78,158)\\bord0\\shad0\\1c&H1FA6F0&\\p1}}{inner}{{\\p0}}")
    marks = [0.0] + times + [total]
    for i in range(len(marks) - 1):
        a, b = marks[i], marks[i + 1]
        if b - a < 0.005: continue
        pop = r"\t(0,110,\fscx118\fscy118)\t(110,220,\fscx100\fscy100)" if i > 0 else ""
        ev.append(f"Dialogue: 2,{ts(a)},{ts(b)},Num,,0,0,0,,{{\\an4\\pos(124,160){pop}}}{i}")
    open(out_ass, "w").write(hdr + "\n".join(ev) + "\n")
    return len(times)


def runner_bottom(total, seed, workdir):
    """Bottom half of the split screen: endless-runner gameplay cut from the clip library (assets/runner/*.mp4,
    rendered by engine/runner.py). Random 4-9 s pieces from random clips and offsets, hard-cut together, so no two
    videos show the same run. Returns (1080x960 silent MP4, coin-counter .ass or None), or (None, None) if there is no
    library."""
    clips = sorted(glob.glob(os.path.join(RUNNER_DIR, "*.mp4")))
    if not clips: return None, None
    sys.path.insert(0, os.path.join(ROOT, "engine"))
    from runner_plan import style_of
    want = os.environ.get("CV_RUNNER_STYLE")      # one kind of run per video (perfect / crash / police / nocoins / caught): an A/B test
    mine = [c for c in clips if _runner_seed(c) is not None and style_of(_runner_seed(c)) == want] if want else []
    styled = bool(mine)
    if styled: clips = mine
    rnd = random.Random(seed * 31 + 7)
    durs = {c: _dur(c) for c in clips}
    d = os.path.join(workdir, "runner"); os.makedirs(d, exist_ok=True)
    parts, pieces, t, last = [], [], 0.0, None
    while t < total + 0.5:
        c = rnd.choice([x for x in clips if x != last] or clips); last = c
        lo_, hi_ = (10.0, 18.0) if styled and want != "perfect" else (4.0, 9.0)      # long enough to see the trip, the chase or the restart
        seg = min(rnd.uniform(lo_, hi_), total + 0.6 - t) if total + 0.6 - t > 2.5 else total + 0.6 - t
        seg = max(seg, 1.0)
        off = rnd.uniform(0, max(0.0, durs[c] - seg - 0.1))
        out = os.path.join(d, f"p{len(parts):03d}.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{off:.3f}", "-i", c, "-t", f"{seg:.3f}", "-an",
                        "-vf", "scale=1080:960:flags=lanczos,fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", out], check=True)
        parts.append(out); pieces.append((c, t, off, seg)); t += seg
    lst = os.path.join(d, "list.txt")
    open(lst, "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    out = os.path.join(d, "bottom.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out], check=True)
    hud = os.path.join(d, "hud.ass")
    try:
        n = runner_hud(pieces, total, hud); print(f"[assemble] runner: {len(pieces)} pieces, {n} coins on the counter")
    except Exception as e:
        print(f"[assemble] WARNING coin counter skipped: {e}"); hud = None
    return out, hud


def _smear(src, dst, amt, vertical=False):
    """Motion smear for whip-pan frames: box blur along x (up to ~9 % of the width), or along y for a whip-tilt
    (up to ~6 % of the height, about the same number of pixels)."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32)
    if vertical: a = a.transpose(1, 0, 2)
    r = max(1, int(a.shape[1] * (0.06 if vertical else 0.09) * amt))
    p = np.pad(a, ((0, 0), (r + 1, r), (0, 0)), mode="edge")
    c = np.cumsum(p, axis=1)
    out = (c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)
    out = out[:, :a.shape[1]]
    if vertical: out = out.transpose(1, 0, 2)
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(dst, quality=94)


TILT_CAMS = ("wide", "high")       # establishing / high-angle shots get the miniature ("toy town") look


def _tilt(src, dst, centre=0.53, sharp=0.17, ramp=0.30, sigma=0.011, sat=1.07):
    """Fake tilt-shift (miniature faking): a sharp horizontal band around `centre` (fraction of the height), blur that
    grows towards the top and bottom edges, slightly richer colour. Wide and high shots of the blocky town then read as
    a toy diorama. Blur radius = sigma * height (~8 px at 720p); the band covers the characters in those framings."""
    import numpy as np
    from PIL import Image, ImageFilter, ImageEnhance
    im = Image.open(src).convert("RGB"); w, h = im.size
    bl = im.filter(ImageFilter.GaussianBlur(max(1.0, sigma * h)))
    y = (np.arange(h, dtype=np.float32) / h - centre)
    d = np.clip((np.abs(y) - sharp) / ramp, 0.0, 1.0); m = d * d * (3 - 2 * d)        # smoothstep: sharp band -> full blur
    a = np.asarray(im, dtype=np.float32); b = np.asarray(bl, dtype=np.float32)
    out = a + (b - a) * m[:, None, None]
    o = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    if sat != 1.0: o = ImageEnhance.Color(o).enhance(sat)
    o.save(dst, quality=94)


def _impact(src, dst, z, dx, dy):
    """Impact punch on a key word: quick zoom-in (z > 1) plus a few pixels of shake, same frame size."""
    from PIL import Image
    im = Image.open(src).convert("RGB"); w, h = im.size
    cw, ch = w / z, h / z
    x0 = min(max((w - cw) / 2 + dx, 0), w - cw); y0 = min(max((h - ch) / 2 + dy, 0), h - ch)
    im.resize((w, h), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch)).save(dst, quality=94)


def _zoomblur(src, dst, z, blur):
    """Zoom-through transition frame: centre zoom z (>= 1) plus a radial zoom blur (average of copies scaled up to
    z * (1 + 0.12 * blur)), so the punch-in reads as speed, not as a crop."""
    import numpy as np
    from PIL import Image
    im = Image.open(src).convert("RGB"); w, h = im.size
    n = 1 if blur < 0.05 else 8
    acc = None
    for k in range(n):
        zz = z * (1 + 0.12 * blur * k / max(1, n - 1))
        cw, ch = w / zz, h / zz
        a = np.asarray(im.resize((w, h), Image.BILINEAR if n > 1 else Image.BICUBIC,
                                 box=((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2)), dtype=np.float32)
        acc = a if acc is None else acc + a
    Image.fromarray(np.clip(acc / n, 0, 255).astype(np.uint8)).save(dst, quality=94)


def zoom_at(i, F, s, ZF):
    """(zoom, blur) for frame i of F in shot s on a zoom-through cut, or None. Out: ease-in 1 -> 1.45 over the
    last ZF frames; in: starts at 1.45 and eases out to 1 over the first ZF+2 frames (fast-in, soft landing)."""
    if s.get("zoom_out") and i >= F - ZF:
        p = (i - (F - ZF) + 1) / ZF
        return 1 + 0.45 * p ** 2.2, p ** 1.5
    ZI = ZF + 2
    if s.get("zoom_in") and i < ZI:
        p = 1 - i / ZI
        return 1 + 0.45 * p ** 2.4, p ** 1.8
    return None


def _motion(frames, R=4):
    """Per-frame LOCAL motion energy of a rendered shot (what the characters do, not what the camera does), measured on
    small greyscale thumbnails (JPEG draft decode). e[i] = change from frame i-1 to i (e[0] = 0).
    17-dic 20h: the raw frame difference ranked a slow pan or an orbit around a talking hero above a jump (local test:
    pan 2.6 / orbit 5.0 / jump 4.1). Now frame i-1 is first aligned to frame i by the best integer shift (|dx|,|dy| <= R
    thumbnail px: pans, tracking, crane), then the residual is averaged per block and the median block (uniform change:
    zoom, light, leftover camera) is subtracted from the mean of the top 25 % blocks -> pan 4.1 / orbit 10.6 / jump 13.8.
    CV_TEASE_MOTION=raw = the old measure."""
    import numpy as np
    from PIL import Image
    raw = os.environ.get("CV_TEASE_MOTION") == "raw"
    prev = None; out = []
    for f in frames:
        im = Image.open(f); im.draft("L", (im.width // 8, im.height // 8))
        a = np.asarray(im.convert("L").resize((90, 160)), dtype=np.float32)
        if prev is None: out.append(0.0)
        elif raw: out.append(float(np.abs(a - prev).mean()))
        else:
            ref = prev[R:160 - R, R:90 - R]; best = None
            for dy in range(-R, R + 1):
                for dx in range(-R, R + 1):
                    d = np.abs(a[R + dy:160 - R + dy, R + dx:90 - R + dx] - ref)
                    m = float(d.mean())
                    if best is None or m < best[0]: best = (m, d)
            bl = np.sort(best[1][:150, :80].reshape(10, 15, 8, 10).mean(axis=(1, 3)).ravel())
            out.append(float(max(0.0, bl[-len(bl) // 4:].mean() - bl[len(bl) // 2])))
        prev = a
    return out

HEADLINE_BAND = (1 - 390 / 1920, 1 - 170 / 1920)      # captions.py: the 2-line hook headline, 170-390 px from the top (y up)


def _head_hidden(path, n_frames, s=None):
    """Per rendered frame: True when the hero's head sits behind the hook headline (director head.json: [frame, x0, y0,
    x1, y1] every 2 frames, y up). 'Behind' = at least 40 % of the head box (cap included)'s height inside the headline band while the
    head is on screen. Frames are matched by index (renders are f_0001.. from frame 1). [] when there is no head.json
    (older renders / CV_HEAD_TRACK=0) -> no penalty. 18-dic ci sun_hand: the flash-forward picked a `jump` in a `low`
    shot and frame 0 of the video showed the head right behind "20 MINUTES OF SUN"."""
    if os.environ.get("CV_TEASE_HEAD") == "0": return []
    try: tr = json.load(open(path))
    except Exception: return []
    lo, hi = HEADLINE_BAND; flag = {}
    for r in tr:
        if len(r) < 5: flag[r[0]] = False; continue
        f, x0, y0, x1, y1 = r[:5]
        on = x1 > 0.04 and x0 < 0.96 and y1 > 0 and y0 < 1
        inside = max(0.0, min(y1, hi) - max(y0, lo)) / max(1e-3, y1 - y0)
        flag[f] = on and inside >= 0.4
    if not flag: return []
    keys = sorted(flag); out = []
    F = float((s or {}).get("frames") or n_frames)
    for i in range(n_frames):
        f = 1 + i * F / max(1, n_frames); k = min(keys, key=lambda q: abs(q - f)); out.append(flag[k])
    return out


def tease_source(shots, timeline, renders_dir, n):
    """Flash-forward hook: the first second shows n frames of the most striking moment of the second half -- never the
    last line, so the punchline is not spoiled -- before the video rewinds into shot 1.
    17-dic (Clean Capture, 46 animated Shorts > 60 M views: the picture already moves in the first second in 43 of 46
    and story/character videos open on a face; Tested for Creators: "put the craziest moment in the first second"):
    candidates are the shots between 45 % of the video and the middle of the second-to-last line; each n-frame window is
    scored by real on-screen motion (frame differences), + foley beats of the hero's action (falls, jumps, slaps) inside
    the window, x0.55 for faceless shots (far / wide / crowd / hidden hero), small bonus nearer the climax. Before, it took
    the middle of the shot under the second-to-last line, often a calm talking shot. CV_TEASE_PICK=last = old rule.
    Returns the frame paths, or None if there is no usable shot."""
    if len(timeline) < 4 or len(shots) < 4: return None
    t = (timeline[-2]["start"] + timeline[-2]["speech_end"]) / 2
    total = max(1e-3, timeline[-1].get("speech_end", t))
    cands = [s for s in shots[2:] if s["start"] <= t]

    def faceless(s):
        return s.get("spot") == "far" or s.get("camera") in ("wide", "crowd") or bool((s.get("hero") or {}).get("hide"))
    pool = list(reversed(cands or shots[2:]))
    if os.environ.get("CV_TEASE_PICK") != "last":
        late = [s for s in pool if s["start"] >= 0.45 * total] or pool[:6]
        best = None
        for s in late:
            fr = sorted(glob.glob(os.path.join(renders_dir, s["id"], "f_*.jpg")))
            if len(fr) < n: continue
            try: e = _motion(fr)
            except Exception as ex:
                print("[assemble] tease motion skipped:", ex); break
            fps = len(fr) / max(1e-3, float(s.get("frames") or len(fr))) * float(s.get("fps") or 24)
            try: beats = [b[0] for b in json.load(open(os.path.join(renders_dir, s["id"], "sfx.json")))]
            except Exception: beats = []
            hidden = _head_hidden(os.path.join(renders_dir, s["id"], "head.json"), len(fr), s)
            # the engine's whip-pan / zoom-through frames at the shot edges are camera blur, not action: skip them, and
            # clip one-frame spikes (a pop, a flash) to 3x the shot's median so steady action wins over a single jump
            med = sorted(e)[len(e) // 2] or 0.1; e = [min(x, 3 * med) for x in e]
            lo = 6 if (s.get("whip_in") or s.get("zoom_in")) else 0
            hi = len(fr) - (6 if (s.get("whip_out") or s.get("zoom_out")) else 0)
            for a in range(lo, hi - n + 1, 2):
                m = sum(e[a + 1:a + n]) / max(1, n - 1)
                hit = sum(1 for bt in beats if a / fps <= bt < (a + n) / fps and bt > 0)
                sc = (m + (1.5 if os.environ.get("CV_TEASE_MOTION") == "raw" else 3.5) * min(hit, 2)) * (0.55 if faceless(s) else 1.0) * (1 + 0.15 * s["start"] / total)
                hd = sum(hidden[a:a + n]) / n if hidden else 0.0
                sc *= 1 - 0.8 * hd          # the hero's head behind the hook headline in the video's first second
                if best is None or sc > best[0]: best = (sc, s["id"], fr[a:a + n], m, hit, hd)
        if best:
            print(f"[assemble] flash-forward from {best[1]} (motion {best[3]:.1f}, {best[4]} foley beats, head under headline {best[5]:.0%}, score {best[0]:.1f})")
            return best[2]
    for s in [s for s in pool if not faceless(s)] + [s for s in pool if faceless(s)]:
        fr = sorted(glob.glob(os.path.join(renders_dir, s["id"], "f_*.jpg")))
        if len(fr) >= n:
            a = (len(fr) - n) // 2
            return fr[a:a + n]
    return None


def impact_times(story, timeline, gap=1.4, t_min=0.8):
    """One 'hit' per line on its first emphasised word (the yellow caption word): t of the word start.
    Skips the first 0.8 s (the hook punch-in already hits there) and keeps hits >= 1.4 s apart."""
    import re
    out = []
    for seg in timeline:
        if seg.get("silence"): continue
        line = story["lines"][seg["i"]] if seg["i"] < len(story["lines"]) else {}
        emph = {re.sub(r"[^A-Z0-9]", "", e.upper()) for e in line.get("emph", [])} - {""}
        for w in seg["words"]:
            key = re.sub(r"[^A-Z0-9]", "", w["w"].upper())
            if key and (key in emph or any(len(e) > 2 and len(key) > 2 and (key.startswith(e) or e.startswith(key)) for e in emph)):
                t = w["start"]
                if t >= t_min and (not out or t - out[-1] >= gap): out.append(t)
                break
    return out


def final_hit_time(story, timeline):
    """The punchline 'slam': first emphasised word of the last spoken line (or its last word). None if too short."""
    import re
    segs = [s for s in timeline if not s.get("silence") and s.get("words")]
    if len(segs) < 3: return None
    seg = segs[-1]
    line = story["lines"][seg["i"]] if seg["i"] < len(story["lines"]) else {}
    emph = {re.sub(r"[^A-Z0-9]", "", e.upper()) for e in line.get("emph", [])} - {""}
    for w in seg["words"]:
        key = re.sub(r"[^A-Z0-9]", "", w["w"].upper())
        if key and (key in emph or any(len(e) > 2 and len(key) > 2 and (key.startswith(e) or e.startswith(key)) for e in emph)):
            return w["start"]
    return seg["words"][-1]["start"]


def _impact_at(t, hits, dur=0.32, final=None):
    """(zoom, shake_x, shake_y) at time t: 2-frame snap in, then an eased decay; shake = two non-multiple sines.
    The final punchline gets a bigger, longer slam (13 % zoom, 13 px shake, 0.55 s) easing out slowly."""
    import math
    if final is not None and 0 <= t - final < 0.55:
        d = t - final
        env = min(1.0, d / 0.05) if d < 0.05 else 1 - ((d - 0.05) / 0.5) ** 0.7
        sh = 13.0 * (1 - d / 0.55) ** 2
        return 1 + 0.13 * env, sh * math.sin(d * 67.0), sh * 0.7 * math.sin(d * 109.0 + 0.7)
    for ti in hits:
        d = t - ti
        if 0 <= d < dur:
            env = min(1.0, d / 0.06) if d < 0.06 else (1 - (d - 0.06) / (dur - 0.06)) ** 2
            sh = 7.0 * (1 - d / dur) ** 1.5
            return 1 + 0.075 * env, sh * math.sin(d * 71.0), sh * 0.6 * math.sin(d * 113.0 + 1.3)
    return None


SFX_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sfx")


def world_sounds(shots, fps):
    """Real (CC0) recordings placed by rule from what is on screen: rain under rain, a crowd under a cheering or panicking
    crowd, a pop when somebody appears, a splash in the water, a rumble for the giant. The synth whooshes/thumps are the
    punctuation of the edit; these give the world a sound. Returns (time, file, gain, max_seconds)."""
    f = lambda n: os.path.join(SFX_DIR, n + ".ogg")
    if not os.path.exists(f("pop")): return []
    out = []; last = {}
    def add(name, t, gain, dur=None, gap=0.0):
        if t - last.get(name, -99) < gap: return
        last[name] = t; out.append((max(0.0, t), f(name), gain, dur))
    for s in shots:
        t = float(s.get("start", 0)); d = float(s.get("dur") or (s.get("frames") or 0) / float(fps or 30)); fx = s.get("fx") or []
        crowd = s.get("crowd") or {}; hero = s.get("hero") or {}; n = crowd.get("count") or 0
        if "rain" in fx: add("rain_light", t, 0.30, d)
        if "giant" in fx: add("thunder", t, 0.45, min(d, 3.5), gap=3.0)
        if n >= 5 and (crowd.get("action") in ("cheer", "clap", "jump", "dance") or "confetti" in fx): add("crowd_cheer", t, 0.22, min(d, 4.5), gap=5.0)
        elif n >= 5 and crowd.get("expr") in ("scared", "shock") and (s.get("move") == "shake" or crowd.get("action") in ("run", "scared")):
            add("crowd_panic", t, 0.20, min(d, 4.0), gap=5.0)
        if hero.get("action") == "swim": add("splash", t, 0.35, min(d, 2.0), gap=4.0)
        if s.get("with") and s.get("with_in", True):
            for j in range(min(2, len(s["with"]))): add("pop", t + 0.1 + 0.2 * j, 0.5)      # same instants as the pop-in animation
    return out


FOLEY_GAIN = {"step": 0.16, "stomp": 0.34, "land": 0.3, "thud": 0.62, "jump": 0.3, "crunch": 0.42, "gulp": 0.4, "slap": 0.55, "tap": 0.3, "swish": 0.35, "coin": 0.34}


def action_sounds(shots, renders_dir, workdir, avoid=()):
    """Foley on the verb (Clico/CG Boost, hemeroteca 17-dic): the director writes, per shot, the instants where the hero's
    action makes a sound (sfx.json: landing of a fall, each bite, the slap of a high five, footsteps...). Placed at shot
    start + t; dropped within 0.12 s of an edit hit (`avoid`) so two sounds never pile on one frame. CV_FOLEY=0 = off."""
    if os.environ.get("CV_FOLEY", "1") == "0": return []
    out = []; files = {}
    for s in shots:
        try: beats = json.load(open(os.path.join(renders_dir, s["id"], "sfx.json")))
        except Exception: continue
        t0 = float(s.get("start", 0)); n_step = 0
        for t, kind in beats:
            if kind not in FOLEY_GAIN: continue
            T = t0 + float(t)
            if any(abs(T - a) < 0.12 for a in avoid): continue
            if kind == "step":
                n_step += 1
                if n_step > 6: continue
            if kind not in files: files[kind] = (sfx_coin(os.path.join(workdir, "foley_coin.wav")) if kind == "coin" else sfx_foley(kind, os.path.join(workdir, f"foley_{kind}.wav")))
            out.append((T, files[kind], FOLEY_GAIN[kind], None))
    if out: print(f"[assemble] foley: {len(out)} hits ({', '.join(sorted(set(k for k in files)))})")
    return out



WORD_SFX = {"slide": ("slide", 0.55), "slid": ("slide", 0.55), "sliding": ("slide", 0.55), "slides": ("slide", 0.55),
            "coin": ("coin", 0.3), "coins": ("coin", 0.3)}


def word_sounds(timeline, workdir, seed=0):
    """18-dic: some lines ARE a sound ("We heard it land. Then slide.") and some words name a small object the eye misses
    (a coin): the narrated word gets its sound on the exact word (slide: a long stone scrape; coin: clinks, at most 3 per
    video and never two within 4 s). CV_WORD_SFX=0 turns it off."""
    if os.environ.get("CV_WORD_SFX", "1") == "0": return []
    out = []; last = {}; n = {}; files = {}
    for seg in timeline:
        if seg.get("silence"): continue
        for w in seg.get("words") or []:
            k = re.sub(r"[^a-z]", "", str(w.get("w", "")).lower())
            if k not in WORD_SFX: continue
            kind, g = WORD_SFX[k]; t = float(w.get("start", seg["start"]))
            if kind == "coin" and (n.get(kind, 0) >= 3 or t - last.get(kind, -99) < 4.0): continue
            if kind == "slide" and t - last.get(kind, -99) < 2.5: continue
            if kind not in files:
                files[kind] = (sfx_slide if kind == "slide" else sfx_coin)(os.path.join(workdir, f"word_{kind}.wav"), seed=seed)
            out.append((t, files[kind], g)); last[kind] = t; n[kind] = n.get(kind, 0) + 1
    if out: print(f"[assemble] word sounds: {[(round(t, 2), os.path.basename(p)) for t, p, g in out]}", flush=True)
    return out


def assemble(story, shots, timeline, narration, renders_dir, ass_path, out_mp4, workdir, seed=0):
    rnd = random.Random(seed)
    seq = os.path.join(workdir, "seq"); os.makedirs(seq, exist_ok=True)
    for f in glob.glob(os.path.join(seq, "*.jpg")): os.remove(f)
    k = 0; last = None
    hits = impact_times(story, timeline) if timeline else []
    fin = final_hit_time(story, timeline) if timeline else None
    if fin is not None: hits = [h for h in hits if abs(h - fin) > 0.9]      # the punchline slam replaces a nearby normal hit
    fps_i = int((shots[0].get("fps") if shots else 0) or 24); WF = max(3, round(fps_i * 0.14))   # = engine camera.whip_frames
    ZF = max(3, round(fps_i * 0.17))      # zoom-through: frames before the cut (after it: ZF + 2)
    missing = [s["id"] for s in shots if not glob.glob(os.path.join(renders_dir, s["id"], "f_*.jpg"))]
    if len(missing) > max(2, len(shots) // 5):
        raise RuntimeError(f"too many missing shots: {missing}")
    # Flash-forward length (frames); the last 4 smear like a rewind into shot 1. 17-dic ("1k jail" study): 0.42 s was a
    # blink nobody could read with the sound off -> a full second of the climax, "explain it later". CUBE_TEASE_S overrides.
    TN = max(6, round(fps_i * float(os.environ.get("CUBE_TEASE_S", "1.0"))))
    tease = None
    tz = os.environ.get("CUBE_TEASE", "1")      # 0 = never, force = always (ci-test), else the story's A/B flag
    if (story.get("tease") or tz == "force") and tz != "0" and shots and shots[0]["frames"] > TN + 8:
        tease = tease_source(shots, timeline, renders_dir, TN)
        print(f"[assemble] flash-forward hook: {'%d frames' % TN if tease else 'no climax shot, skipped'}")
    for si, s in enumerate(shots):
        frames = sorted(glob.glob(os.path.join(renders_dir, s["id"], "f_*.jpg")))
        if not frames:  # a shot failed to render: hold a neighbouring frame instead of losing the video
            nxt = next((sorted(glob.glob(os.path.join(renders_dir, o["id"], "f_*.jpg"))) for o in shots
                        if glob.glob(os.path.join(renders_dir, o["id"], "f_*.jpg"))), None)
            frames = [last] if last else nxt[:1]
            print(f"[assemble] WARNING shot {s['id']} missing, holding a frame")
        frames = (frames + [frames[-1]] * s["frames"])[: s["frames"]]
        F = len(frames)
        tilt = s.get("camera") in TILT_CAMS and os.environ.get("CUBE_TILT", "1") != "0"
        if tilt:      # miniature look baked into a copy of the shot's frames (whips / zooms / hits then work on top of it)
            td = os.path.join(workdir, "tilt", s["id"]); os.makedirs(td, exist_ok=True); done = {}
            for j, fr in enumerate(frames):
                if fr not in done:
                    done[fr] = os.path.join(td, os.path.basename(fr)); _tilt(fr, done[fr])
                frames[j] = done[fr]
        for i, fr in enumerate(frames):
            k += 1; dst = os.path.join(seq, f"{k:06d}.jpg")
            if si == 0 and tease and i < TN:          # flash-forward: climax frames, slight push-in, rewind smear at the end
                r = i - (TN - 4)
                if r >= 0: _smear(tease[i], dst, ((r + 1) / 4) ** 1.5)
                else: _impact(tease[i], dst, 1.06 + 0.012 * i / TN, 0, 0)
                continue
            amt = 0.0     # whip-pan smear strength: ramps up into the cut and back down after it
            if si == 0 and tease and i < TN + 3: amt = (1 - (i - TN + 1) / 4) ** 2     # ...and lands in shot 1
            vert = False
            if s.get("whip_out") and i >= F - WF: amt = ((i - (F - WF) + 1) / WF) ** 2; vert = abs(s["whip_out"]) == 2
            if s.get("whip_in") and i < WF: amt = max(amt, (1 - i / WF) ** 2); vert = vert or abs(s["whip_in"]) == 2
            zm = zoom_at(i, F, s, ZF) if amt <= 0.05 else None
            hit = _impact_at((k - 1) / fps_i, hits, final=fin) if amt <= 0.05 and not zm else None
            if amt > 0.05: _smear(fr, dst, amt, vertical=vert)
            elif zm and zm[0] > 1.003: _zoomblur(fr, dst, *zm)
            elif hit: _impact(fr, dst, *hit)
            else: os.symlink(os.path.abspath(fr), dst)
        last = frames[-1]
    total = _dur(narration)
    # music with drop-outs on 'silence' lines
    sil = [(seg["speech_end"], seg["speech_end"] + seg["pause"]) for seg in timeline if seg.get("silence")]
    # comedic drop: the music cuts ~0.5 s before the final punchline and only comes back after it lands
    if len(timeline) > 2 and not timeline[-1].get("silence"):
        last = timeline[-1]
        sil.append((max(timeline[-2]["start"] + 0.3, last["start"] - 0.5), last["speech_end"] + 0.35))
    # 17-dic 22h: key instants of the edit that the music's strong beats should land on (audio.beat_offset): the hook
    # thump, every whip/zoom cut (where the swish peaks), the impact punches and, lighter, plain cuts
    t_hook = TN / fps_i if tease else 0.36
    beat_hits = [(t_hook, 3.0)] + [(s["start"], 1.5 if (s.get("whip_in") or s.get("zoom_in")) else 0.5) for s in shots[1:]] + \
                [(t, 1.0) for t in hits]          # + the impact punches on key words
    mus = music(total + 0.6, os.path.join(workdir, "music.wav"), seed=seed, silences=sil, mood=story.get("mood"), hits=beat_hits)
    wh = sfx_whoosh(os.path.join(workdir, "whoosh.wav"), seed); bo = sfx_boom(os.path.join(workdir, "boom.wav"))
    di = sfx_ding(os.path.join(workdir, "ding.wav"))
    cuts = [s["start"] for s in shots[1:]]
    whip_t = [s["start"] for s in shots[1:] if s.get("whip_in")]
    events = [(t, wh, 0.35) for t in cuts if t not in whip_t and rnd.random() < 0.35]
    events += [(max(0.0, t - WF / fps_i), wh, 0.55) for t in whip_t]     # every whip-pan gets its swish
    zoom_t = [s["start"] for s in shots[1:] if s.get("zoom_in")]
    events = [e for e in events if e[0] not in zoom_t]
    events += [(max(0.0, t - ZF / fps_i), wh, 0.6) for t in zoom_t]      # zoom-through: swish into the cut...
    events += [(t, os.path.join(workdir, "punch.wav"), 0.45) for t in zoom_t]   # ...and a soft thump as it lands
    events.append((0.0, wh, 0.5))      # sound hook: whoosh under the camera punch-in of the very first shot...
    t_land = TN / fps_i if tease else 0.36      # with the flash-forward the thump lands on the rewind into shot 1
    events.append((t_land, sfx_punch(os.path.join(workdir, "punch.wav")), 0.7))   # ...and a low thump when it lands
    if tease: events.append((max(0.0, t_land - 0.16), wh, 0.6))                   # rewind swish
    pu2 = os.path.join(workdir, "punch.wav")
    for s in shots:      # 18-dic: the dolly-zoom reveal (plan._vertigo) swells in as the background stretches away
        if s.get("vertigo") and os.environ.get("CV_VERTIGO_SFX", "1") != "0":
            vd = max(0.5, min(1.3, s.get("dur", 1.0) * 0.85))
            events.append((s["start"], sfx_swell(os.path.join(workdir, "swell.wav"), vd, seed), 0.38))
    events += [(t, pu2, 0.32) for t in hits]     # soft thump under every impact punch (key word)
    if fin is not None:                          # punchline slam: deep boom + thump, in the music drop-out
        events += [(fin, bo, 0.75), (fin, pu2, 0.6)]
    from captions import badge_land_times
    events += [(t, di, 0.42) for t in badge_land_times(story, timeline)]     # level-up ding when a badge number lands
    for seg in timeline:
        if seg.get("silence"):
            events.append((seg["start"], bo, 0.9)); events.append((seg["speech_end"] + 0.05, di, 0.5))
    events += word_sounds(timeline, workdir, seed)
    events = [(t, p, g, None) for t, p, g in events]
    events += world_sounds(shots, fps_i)
    events += action_sounds(shots, renders_dir, workdir, avoid=[e[0] for e in events])
    fps = str(int((shots[0].get("fps") if shots else 0) or 24))
    inputs = ["-framerate", fps, "-i", os.path.join(seq, "%06d.jpg"), "-i", narration, "-i", mus]
    for t, p, g, d in events: inputs += ["-i", p]
    af = ["[1:a]volume=1.0,asplit=2[nar][key]", "[2:a]volume=0.32[mus0]",
          "[mus0][key]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=250[mus]"]
    mixl = "[nar][mus]"
    for i, (t, p, g, d) in enumerate(events):
        ms = int(t * 1000)
        cut = f"atrim=0:{d:.2f},afade=t=out:st={max(0.0, d - 0.25):.2f}:d=0.25," if d else ""      # world sounds last as long as their shot
        af.append(f"[{3 + i}:a]aresample=44100,aformat=channel_layouts=stereo,{cut}adelay={ms}|{ms},volume={g}[e{i}]"); mixl += f"[e{i}]"
    af.append(f"{mixl}amix=inputs={2 + len(events)}:normalize=0:dropout_transition=0,alimiter=limit=0.95,"
              f"loudnorm=I=-14:TP=-1.0:LRA=11[aout]")
    ass = ass_path.replace(":", r"\:")
    # 720p render -> 1080p, light sharpening, soft bloom on the highlights (blurred quarter-size copy screened back in RGB),
    # then grade + vignette and captions. The bloom costs ~nothing and makes lamps, skies and screens glow.
    bottom, hud = runner_bottom(total + 0.4, seed, workdir) if _split() else (None, None)
    TH = 960 if _split() else 1920          # split screen: the story fills the top half, gameplay the bottom half
    vf = (f"scale=1080:{TH}:flags=lanczos,unsharp=5:5:0.45:3:3:0.0,format=gbrp,split[base][hl];"
          f"[hl]scale=270:{TH // 4},curves=all='0/0 0.6/0 1/1',gblur=sigma=8,scale=1080:{TH}:flags=bilinear[glow];"
          f"[base][glow]blend=all_mode=screen:all_opacity=0.35,"
          f"eq=saturation=1.14:contrast=1.05:gamma=1.0,vignette=angle=0.38")
    subs = f"ass='{ass}':fontsdir='{FONTS}',format=yuv420p"
    if bottom:
        inputs += ["-i", bottom]; bi = 3 + len(events)
        hud_f = (",ass='" + hud.replace(":", r"\:") + f"':fontsdir='{FONTS}'") if hud else ""
        vgraph = (f"[0:v]{vf},format=yuv420p[top];[{bi}:v]eq=saturation=1.08:contrast=1.03{hud_f},format=yuv420p[bot];"
                  f"[top][bot]vstack=inputs=2,drawbox=x=0:y=957:w=1080:h=6:color=black@0.85:t=fill,{subs}[vout]")
    elif _split():      # split render but no gameplay library: blurred, darkened copy of the story fills the bottom half
        print("[assemble] WARNING no runner clips found: blurred bottom half")
        vf = vf.replace("1080:960", "1080:960")
        vgraph = (f"[0:v]{vf},format=yuv420p,split[top][b0];[b0]vflip,gblur=sigma=30,eq=brightness=-0.18[bot];"
                  f"[top][bot]vstack=inputs=2,{subs}[vout]")
    else:
        vgraph = f"[0:v]{vf},{subs}[vout]"
    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(af) + f";{vgraph}",
           "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart",
           "-t", f"{total + 0.4:.2f}", out_mp4]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    peak_guard(out_mp4)
    return out_mp4


def audio_peak_db(path):
    """Highest decoded sample peak (dBFS, any channel) of a file's audio track, or None."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "astats=measure_perchannel=none:measure_overall=Peak_level",
                        "-f", "null", "-"], capture_output=True, text=True)
    vals = [float(m) for m in re.findall(r"Peak level dB:\s*(-?[\d.]+|-inf)", r.stderr) if m != "-inf"]
    return max(vals) if vals else None


def peak_guard(out_mp4, ceiling=-1.0, tol=0.3):
    """Clipping guard on the FINAL file. Single-pass loudnorm (dynamic) + the AAC encoder can overshoot its TP target:
    the 17-dic ci-test decoded at +1.9 dBFS with ~2,700 samples > 1.0 (audible crackle on phones, and platforms re-encode
    on top). If the decoded peak is above `ceiling` + `tol`, the audio alone is re-encoded with a fixed gain drop and a
    hard limiter (video stream copied, ~2 s). CV_PEAK_GUARD=0 turns it off."""
    if os.environ.get("CV_PEAK_GUARD", "1") == "0": return None
    pk = audio_peak_db(out_mp4)
    if pk is None or pk <= ceiling + tol:
        print(f"[assemble] audio peak {pk} dBFS (ok)"); return pk
    src, after, gain = out_mp4 + ".src.mp4", pk, 0.0
    os.replace(out_mp4, src)
    for gain in (0.0, -1.0, -2.0):          # limiter alone keeps the loudness; only if AAC still overshoots, drop the gain a bit
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:v", "-map", "0:a", "-c:v", "copy",
                        "-af", f"volume={gain:.1f}dB,alimiter=limit={10 ** ((ceiling - 0.5) / 20):.3f}:attack=1:release=60:level=disabled",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", out_mp4], check=True)
        after = audio_peak_db(out_mp4)
        if after is None or after <= ceiling + tol: break
    os.remove(src)
    print(f"[assemble] audio peak {pk:.2f} dBFS -> {after} dBFS (guard: limiter {ceiling - 0.5:.1f} dBFS, gain {gain:+.1f} dB)")
    return after
