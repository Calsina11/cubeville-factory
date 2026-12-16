import math
"""Long-form (16:9) explainer builder: narrated slides + clips of our own Shorts.

  python longform/make.py longform/ep01.json out/long [--fake] [--stills]

--fake   no TTS: silent audio with estimated word timings (layout tests without network)
--stills write one JPG per scene (at 80 % of the scene) instead of the video
Every frame is drawn here (Pillow for text and panels, OpenCV for compositing); clips come from longform/clips.
"""
import os, sys, json, math, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
W, H, FPS = 1920, 1080, 30
FONT_D = os.path.join(ROOT, "assets", "fonts", "LilitaOne-Regular.ttf")
FONT_T = os.path.join(ROOT, "assets", "fonts", "TitanOne-Regular.ttf")
YEL, WHITE, INK, CYAN, PINK, GREEN = (255, 214, 64), (255, 255, 255), (16, 22, 48), (96, 220, 255), (255, 110, 150), (110, 230, 150)
_fc, _tc = {}, {}


def font(size, f=FONT_D):
    k = (size, f)
    if k not in _fc: _fc[k] = ImageFont.truetype(f, size)
    return _fc[k]


def text(txt, size, color=WHITE, f=FONT_D, stroke=0, maxw=None):
    """RGBA array of a (possibly wrapped) text block, cached."""
    k = (txt, size, color, f, stroke, maxw)
    if k in _tc: return _tc[k]
    fo = font(size, f); lines = [txt]
    if maxw:
        lines, cur = [], ""
        for w in txt.split():
            t = (cur + " " + w).strip()
            if fo.getlength(t) <= maxw or not cur: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
    lh = int(size * 1.18); wd = int(max(fo.getlength(l) for l in lines)) + 2 * stroke + 8
    im = Image.new("RGBA", (wd, lh * len(lines) + 2 * stroke + 8), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text((stroke + 4, stroke + 2 + i * lh), l, font=fo, fill=color + (255,), stroke_width=stroke, stroke_fill=INK + (255,))
    _tc[k] = np.array(im); return _tc[k]


def panel(w, h, r=28, color=(255, 255, 255), alpha=235, border=None):
    k = ("panel", w, h, r, color, alpha, border)
    if k in _tc: return _tc[k]
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), r, fill=color + (alpha,), outline=(border + (255,)) if border else None, width=4)
    _tc[k] = np.array(im); return _tc[k]


def blit(fr, rgba, x, y, a=1.0):
    if a <= 0.004: return
    x, y = int(x), int(y); h, w = rgba.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return
    src = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    al = (src[..., 3:4].astype(np.uint16) * int(a * 256)) >> 8
    dst = fr[y0:y1, x0:x1].astype(np.uint16)
    fr[y0:y1, x0:x1] = ((src[..., :3].astype(np.uint16) * al + dst * (255 - al)) // 255).astype(np.uint8)


def arrow(w, h, down=False):
    k = ("arrow", w, h, down)
    if k not in _tc:
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        pts = [(0, h * 0.3), (w * 0.5, h * 0.3), (w * 0.5, 0), (w, h * 0.5), (w * 0.5, h), (w * 0.5, h * 0.7), (0, h * 0.7)]
        if down: pts = [(y / h * w, x / w * h) for x, y in pts]
        d.polygon(pts, fill=(255, 255, 255, 255), outline=INK + (255,), width=4); _tc[k] = np.array(im)
    return _tc[k]


def ease(x): x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3
def back(x):
    x = min(1.0, max(0.0, x)); c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def pop(fr, rgba, x, y, t, t0, dur=0.38, dy=46):
    """Slide up + fade in from t0."""
    if t < t0: return
    e = ease((t - t0) / dur); blit(fr, rgba, x, y + dy * (1 - e), e)


THEMES = {      # Bernat 16-dic: "todo el rato el mismo fondo azul aburrido: más colores, cambio de pantalla". top, bottom, three glows
    "blue":   ((18, 26, 72), (30, 92, 190), ((70, 60, 190), (40, 170, 230), (120, 70, 200))),
    "purple": ((40, 14, 78), (128, 44, 170), ((200, 60, 190), (90, 60, 220), (240, 110, 160))),
    "green":  ((6, 48, 44), (22, 140, 104), ((40, 200, 140), (20, 120, 160), (150, 220, 90))),
    "orange": ((92, 30, 10), (226, 112, 26), ((250, 170, 40), (220, 70, 50), (255, 200, 90))),
    "red":    ((70, 8, 20), (190, 34, 52), ((240, 80, 70), (150, 20, 80), (255, 140, 90))),
    "dark":   ((10, 12, 18), (28, 34, 48), ((40, 70, 120), (20, 110, 100), (90, 50, 130))),
    "pink":   ((86, 16, 60), (224, 70, 140), ((255, 130, 170), (170, 60, 200), (255, 180, 120))),
    "teal":   ((6, 40, 64), (16, 132, 160), ((60, 210, 220), (30, 90, 190), (120, 230, 180))),
}
THEME_ORDER = ("blue", "purple", "green", "orange", "teal", "red", "dark", "pink")


def background(theme="blue"):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = yy / H; img = np.zeros((H, W, 3), np.float32)
    tp, bt, glows = THEMES.get(theme, THEMES["blue"])
    top, bot = np.array(tp, np.float32), np.array(bt, np.float32)
    img[:] = top * (1 - g[..., None]) + bot * g[..., None]
    for (cx, cy, r), col in zip(((300, 200, 520), (1650, 880, 620), (1500, 120, 380)), glows):
        d = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r)))
        img += d[..., None] * np.array(col, np.float32) * 0.45
    v = 1 - 0.35 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 2
    img = np.clip(img * v[..., None], 0, 255).astype(np.uint8)
    dots = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(dots)
    for gx in range(40, W, 60):
        for gy in range(40, H, 60): d.ellipse((gx - 2, gy - 2, gx + 2, gy + 2), fill=(255, 255, 255, 16))
    out = img.copy(); blit(out, np.array(dots), 0, 0); return out


class Clips:
    def __init__(self): self.caps, self.masks = {}, {}
    def frame(self, name, t, w, h):
        if name not in self.caps:
            c = cv2.VideoCapture(os.path.join(HERE, "clips", name + ".mp4")); fr = []
            while True:
                ok, f = c.read()
                if not ok: break
                fr.append(f)
            self.caps[name] = fr
        fr = self.caps[name]
        if not fr: return None
        f = fr[int(t * 30) % len(fr)]
        return cv2.cvtColor(cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
    def card(self, fr, name, t, x, y, w, h, a=1.0):
        img = self.frame(name, t, w, h)
        if img is None: return
        k = (w, h)
        if k not in self.masks:
            m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 34, fill=255)
            sh = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((40, 48, w + 40, h + 48), 34, fill=(0, 0, 20, 150))
            ring = Image.new("RGBA", (w + 12, h + 12), (0, 0, 0, 0)); ImageDraw.Draw(ring).rounded_rectangle((0, 0, w + 11, h + 11), 40, fill=(255, 255, 255, 255))
            self.masks[k] = (np.array(m), np.array(sh.filter(ImageFilter.GaussianBlur(18))), np.array(ring))
        m, sh, ring = self.masks[k]
        blit(fr, sh, x - 40, y - 40, a); blit(fr, ring, x - 6, y - 6, a)
        blit(fr, np.dstack([img, m]), x, y, a)


CL = Clips()


def cues(sc, n):
    """When each of n items appears: on the line starts when they fit, else spread over the scene."""
    ls = sc["line_t"]
    if n <= len(ls) - 1: return [ls[i + 1] for i in range(n)]
    if n == len(ls): return list(ls)
    a, b = sc["t0"] + 0.6, sc["t0"] + (sc["t1"] - sc["t0"]) * 0.8
    return [a + (b - a) * i / max(1, n - 1) for i in range(n)]


def item_row(fr, t, t0, x, y, txt, w=980, num=None, hot=False, size=46):
    if t < t0: return
    p = panel(w, 84, 24, (255, 255, 255) if not hot else YEL, 240)
    pop(fr, p, x, y, t, t0)
    e = ease((t - t0) / 0.38); oy = 46 * (1 - e)
    tx = x + 28
    if num is not None:
        c = panel(60, 60, 30, INK, 255); blit(fr, c, x + 14, y + 12 + oy, e)
        n = text(str(num), 40, YEL); blit(fr, n, x + 44 - n.shape[1] // 2, y + 18 + oy, e); tx = x + 92
    blit(fr, text(txt, size, INK, maxw=w - (tx - x) - 20), tx, y + 14 + oy, e)


def draw_scene(fr, sc, t):
    v = sc["visual"]; ty = v["type"]; t0 = sc["t0"]; lt = sc["line_t"]; rel = t - t0
    if ty == "number":
        e = ease(rel / 1.6); val = int(v["value"] * e)
        blit(fr, text(f"{val:,}", 168, YEL, stroke=8), 100, 270)
        pop(fr, text(v.get("suffix", "").strip().upper(), 96, WHITE, stroke=6), 120, 480, t, t0 + 0.5)
        pop(fr, text(v["label"], 40, (205, 222, 255)), 124, 600, t, t0 + 0.9)
        nt = v.get("notes") or ["0 ANIMATORS. 0 FRAMES BY HAND.", "CLAUDE WROTE THE CODE: 10 VIDEOS A DAY", "FREE GUIDE IN THE DESCRIPTION"]
        at = v.get("notes_at") or [2, 3, 4]
        notes = [(at[k], nt[k], (PINK, CYAN, GREEN)[k % 3]) for k in range(min(len(nt), len(at)))]
        for li, s, col in notes:
            if li < len(lt): pop(fr, text(s, 46, col, stroke=5), 120, 690 + (li - 2) * 80, t, lt[li])
        for i, c in enumerate(v["clips"]):
            st = t0 + 0.15 + 0.22 * i
            if t >= st:
                e2 = back((t - st) / 0.45); cw, ch = 236, 420
                CL.card(fr, c, rel, 1120 + i * 256, 250 + (i % 2) * 110 + (1 - e2) * 120, cw, ch, min(1.0, (t - st) / 0.25))
    elif ty == "math":
        blit(fr, text(sc["chapter"].upper(), 84, WHITE, stroke=6), 110, 150)
        cs = cues(sc, len(v["rows"]))
        for i, (a, b, c) in enumerate(v["rows"]):
            y = 330 + i * 200
            if t < cs[i]: continue
            pop(fr, panel(1700, 164, 30, (255, 255, 255), 238), 110, y, t, cs[i])
            e = ease((t - cs[i]) / 0.38); oy = 46 * (1 - e)
            blit(fr, text(a, 58, INK), 150, y + 46 + oy, e)
            bb = text(b, 84, (224, 60, 90) if i < 2 else (20, 140, 90)); blit(fr, bb, 700, y + 32 + oy, e)
            blit(fr, text(c, 38, (90, 100, 130)), 1470, y + 62 + oy, e)
    elif ty in ("clipside", "steps", "bullets"):
        clip = v.get("clip"); lw = 1040 if clip else 1500
        blit(fr, text(v["title"], 78, WHITE, stroke=6, maxw=lw + 100), 110, 140)
        items = v["items"]; cs = cues(sc, len(items)); now = max([i for i in range(len(items)) if t >= cs[i]] or [-1])
        gap = min(108, 720 // max(1, len(items)))
        for i, it in enumerate(items):
            item_row(fr, t, cs[i], 110, 290 + i * gap, it, w=lw, num=(i + 1) if ty == "steps" else None, hot=(i == now), size=42 if len(it) > 44 else 46)
        if clip:
            ct = (t - lt[-1]) if v.get("restart_last") and t >= lt[-1] else rel
            e2 = back(rel / 0.5); CL.card(fr, clip, ct, 1330, 150 + (1 - e2) * 100, 432, 768, min(1.0, rel / 0.3))
    elif ty == "versus":
        blit(fr, text(sc["chapter"].upper(), 72, WHITE, stroke=6), 110, 130)
        for side, key, x, col, st in ((0, "left", 110, (255, 226, 230), lt[min(1, len(lt) - 1)]), (1, "right", 760, (222, 255, 232), lt[min(2, len(lt) - 1)])):
            if t < st: continue
            rows = v[key]; pop(fr, panel(610, 640, 34, col, 242), x, 270, t, st)
            e = ease((t - st) / 0.38); oy = 46 * (1 - e)
            blit(fr, text(rows[0], 54, (200, 40, 70) if side == 0 else (16, 130, 80), maxw=550), x + 34, 300 + oy, e)
            for i, r in enumerate(rows[1:]):
                pop(fr, panel(26, 26, 13, (224, 60, 90) if side == 0 else (30, 170, 100), 255), x + 34, 456 + i * 140, t, st + 0.35 + 0.3 * i)
                pop(fr, text(r, 40, INK, maxw=500), x + 76, 440 + i * 140, t, st + 0.35 + 0.3 * i)
        e2 = back(rel / 0.5); CL.card(fr, v["clip"], rel, 1440, 230 + (1 - e2) * 100, 380, 676, min(1.0, rel / 0.3))
    elif ty == "chat":
        fr[:] = (250, 249, 245); fr[:96] = (232, 228, 218)      # the whole screen IS the chat window (16-dic: "que eso sea lo que se vea en la pantalla")
        blit(fr, panel(1500, 720, 36, (255, 255, 255), 255, border=(225, 220, 208)), 210, 215)
        blit(fr, panel(1500, 78, 36, (240, 236, 226), 255), 210, 215)
        blit(fr, text("Claude", 40, (60, 50, 40), FONT_T), 250, 231)
        blit(fr, text("chat recreated for this video", 26, (130, 120, 110)), 1330, 241)
        st = lt[min(1, len(lt) - 1)]
        if t >= st:
            n = int(len(v["prompt"]) * min(1.0, (t - st) / 2.6)); msg = v["prompt"][:n]
            if msg.strip():
                tb = text(msg, 38, WHITE, maxw=980); bw = min(1060, tb.shape[1] + 60)
                blit(fr, panel(bw, tb.shape[0] + 44, 30, (60, 90, 200), 255), 1680 - bw, 318)
                blit(fr, tb, 1680 - bw + 28, 336)
        st2 = lt[min(2, len(lt) - 1)]
        for i, r in enumerate(v["reply"]):
            pop(fr, text(r, 40 if i else 44, INK if i else (190, 90, 40), maxw=1300), 270, 520 + i * 66, t, st2 + 0.45 * i, dy=24)
    elif ty == "flow":
        blit(fr, text(v["title"], 84, WHITE, stroke=6), 110, 140)
        nodes = v["nodes"]; cs = cues(sc, len(nodes)); now = max([i for i in range(len(nodes)) if t >= cs[i]] or [-1])
        for i, nme in enumerate(nodes):
            cx = 110 + (i % 3) * 590; cy = 340 + (i // 3) * 300
            if t < cs[i]: continue
            pop(fr, panel(520, 210, 34, YEL if i == now else (255, 255, 255), 244), cx, cy, t, cs[i])
            e = ease((t - cs[i]) / 0.38); oy = 46 * (1 - e)
            blit(fr, text(str(i + 1), 60, (60, 90, 200)), cx + 28, cy + 18 + oy, e)
            blit(fr, text(nme, 46, INK, maxw=450), cx + 28, cy + 92 + oy, e)
            if i % 3 != 2 and i + 1 < len(nodes): blit(fr, arrow(54, 60), cx + 528, cy + 76 + oy, e)
    elif ty == "cta":
        pulse = 1 + 0.03 * math.sin(rel * 5)
        blit(fr, text(v["title"].upper(), 92, YEL, stroke=8, maxw=820), 110, 170)
        cs = cues(sc, len(v["items"]))
        for i, it in enumerate(v["items"]): item_row(fr, t, min(cs[i], t0 + 1.2 + 0.5 * i), 110, 470 + i * 108, it, w=760, num=i + 1)
        blit(fr, arrow(110, 110, down=True), 440, 815 + int(18 * math.sin(rel * 6)))
        for i, c in enumerate(v["clips"]): CL.card(fr, c, rel, 1040 + i * 280 + int(6 * math.sin(rel * 2 + i)), 210 + (i % 2) * 80, 256, 455)


def chrome(fr, sc, t, total):
    if sc["chapter"] and sc["visual"]["type"] not in ("math", "versus", "chat"):
        tb = text(sc["chapter"].upper(), 30, INK); p = panel(tb.shape[1] + 44, 54, 27, YEL, 255)
        blit(fr, p, 110, 60); blit(fr, tb, 130, 68)
    blit(fr, text("CUBEVILLE", 34, WHITE, FONT_T), 1660, 56, 0.85)
    fr[H - 10:H, :int(W * t / total)] = YEL


def caption(fr, words, t):
    """Lower-third phrase, current word in yellow."""
    cur = None
    for i, w in enumerate(words):
        if w["start"] <= t < w["end_hold"]: cur = i; break
    if cur is None: return
    g0 = words[cur]["group"]; grp = [w for w in words if w["group"] == g0]
    parts = [text(w["w"].upper(), 54, YEL if w is words[cur] else WHITE, stroke=6) for w in grp]
    tw = sum(p.shape[1] for p in parts) + 10 * (len(parts) - 1); x = (W - tw) // 2
    for p in parts: blit(fr, p, x, 968); x += p.shape[1] + 10


def narration(ep, out, fake):
    """Returns (wav, scenes with t0/t1/line_t, words)."""
    os.makedirs(out, exist_ok=True); t = 0.0; words = []; wavs = []
    for k, sc in enumerate(ep["scenes"]):
        wd = os.path.join(out, f"tts_{k:02d}"); os.makedirs(wd, exist_ok=True)
        if fake:
            tl = []; tt = 0.0
            for ln in sc["lines"]:
                ws = ln.split(); ww = [{"w": w, "start": tt + j * 0.3, "end": tt + j * 0.3 + 0.27} for j, w in enumerate(ws)]
                tl.append({"start": tt, "words": ww}); tt += 0.3 * len(ws) + 0.35
            dur = tt; wav = os.path.join(wd, "narration.wav")
            with wave.open(wav, "w") as wf: wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(44100); wf.writeframes(b"\x00" * 4 * int(44100 * dur))
        else:
            import audio
            audio.GEM_SPEED = 1.0; audio.GEM_PITCH = 1.0; audio.SPEEDUP = 1.0      # explainer voice: natural speed (the Shorts narrator is sped up)
            story = {"lines": [{"text": ln, "delivery": sc.get("delivery") or "clear and upbeat"} for ln in sc["lines"]]}      # 16-dic: tone/pace change per scene
            nw = sum(len(ln.split()) for ln in sc["lines"])
            import time
            if k: time.sleep(float(os.environ.get("LONG_TTS_GAP", "25")))      # one call per scene, spaced out: the TTS quota is per minute
            for attempt in range(2):       # the TTS sometimes reads its own stage directions aloud: reject takes with extra words
                wav, tl, dur = audio.narrate(story, wd, backend=os.environ.get("TTS_BACKEND", "gemini"))
                full = os.path.join(wd, "gemini_full.wav")
                try: heard = len(audio._whisper_words(full)) if os.path.exists(full) else nw
                except Exception: heard = nw
                print(f"[long] scene {sc['id']}: {heard} words heard / {nw} script (take {attempt + 1})", flush=True)
                if heard <= nw * 1.08 + 2: break
        sc["t0"] = t; sc["line_t"] = [t + seg["start"] for seg in tl]
        for seg in tl:
            for w in seg["words"]: words.append({"w": w["w"], "start": t + w["start"], "end": t + w["end"]})
        t += dur + 0.25; sc["t1"] = t; wavs.append((wav, dur + 0.25))
    g = 0; n = 0
    for i, w in enumerate(words):                      # caption groups: up to 4 words, break on punctuation or a gap
        w["group"] = g; n += 1
        nxt = words[i + 1] if i + 1 < len(words) else None
        w["end_hold"] = min(nxt["start"], w["end"] + 0.6) if nxt else w["end"] + 0.6
        if n >= 4 or w["w"][-1] in ".,!?:" or (nxt and nxt["start"] - w["end"] > 0.35): g += 1; n = 0
    lst = os.path.join(out, "concat.txt")
    with open(lst, "w") as f:
        for wav, d in wavs:
            p = wav.replace(".wav", "_pad.wav")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", "apad", "-t", f"{d:.3f}", "-ar", "44100", "-ac", "2", p], check=True)
            f.write(f"file '{os.path.abspath(p)}'\n")
    full = os.path.join(out, "narration.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, full], check=True)
    return full, t, words


def main():
    ep = json.load(open(sys.argv[1])); out = sys.argv[2]; fake = "--fake" in sys.argv; stills = "--stills" in sys.argv
    nar, total, words = narration(ep, out, fake)
    json.dump({"total": total, "scenes": [{k: s[k] for k in ("id", "t0", "t1", "line_t")} for s in ep["scenes"]], "words": words}, open(os.path.join(out, "timeline.json"), "w"), indent=1)
    print(f"[long] narration {total:.1f}s, {len(words)} words", flush=True)
    scenes = ep["scenes"]; bgs = {}
    for i, s_ in enumerate(scenes): s_["_bg"] = s_["visual"].get("bg") or THEME_ORDER[i % len(THEME_ORDER)]
    clipsbg = Clips()

    def scene_bg(sc, t):
        th = sc["_bg"]
        if th.startswith("clip:"):      # the clip itself, blown up and blurred, is the screen: a real change of picture, not a new tint
            f = clipsbg.frame(th[5:], t - sc["t0"], W // 8, H // 8)
            if f is not None:
                f = cv2.GaussianBlur(f, (0, 0), 3); f = cv2.resize(f, (W, H), interpolation=cv2.INTER_LINEAR)
                return (f.astype(np.uint16) * 150 // 256).astype(np.uint8)
            th = "dark"
        if th not in bgs: bgs[th] = background(th)
        dx = int(60 * math.sin(t * 0.35)) ; dy = int(34 * math.cos(t * 0.27))      # the glows drift: the screen is never still
        return np.roll(np.roll(bgs[th], dx, axis=1), dy, axis=0)

    def punch(fr, z):      # zoom into the centre by factor z (1.0 = nothing)
        if z <= 1.002: return fr
        w2, h2 = int(W / z), int(H / z); x0, y0 = (W - w2) // 2, (H - h2) // 2
        return cv2.resize(fr[y0:y0 + h2, x0:x0 + w2], (W, H), interpolation=cv2.INTER_LINEAR)

    def frame(t):
        sc = next((s for s in scenes if s["t0"] <= t < s["t1"]), scenes[-1]); fr = scene_bg(sc, t)
        draw_scene(fr, sc, t); chrome(fr, sc, t, total); caption(fr, words, t)
        k = t - sc["t0"]; idx = scenes.index(sc)
        kl = min([t - x for x in sc.get("line_t", []) if 0 <= t - x] or [9.0])      # seconds since the current line started
        if 0.02 < kl < 0.22 and k > 0.3: fr = punch(fr, 1.0 + 0.035 * (1 - kl / 0.22))      # a small punch-in on every new sentence: a "cut" without leaving the scene
        if k < 0.28 and sc is not scenes[0]:
            a = 1 - k / 0.28; kind = idx % 3
            if kind == 0:      # white flash
                fr[:] = (fr.astype(np.uint16) * int(256 * (1 - 0.6 * a)) // 256 + int(255 * 0.6 * a)).clip(0, 255).astype(np.uint8)
            elif kind == 1:    # zoom punch from 1.18
                fr = punch(fr, 1.0 + 0.18 * a * a)
            else:              # a yellow bar sweeps across
                x = int(W * (1 - a)); x0 = max(0, x - 260); fr[:, x0:x] = YEL; fr[:, min(W, x):] = (fr[:, min(W, x):].astype(np.uint16) * 90 // 256).astype(np.uint8)
        return fr

    if stills:
        for s in scenes:
            Image.fromarray(frame(s["t0"] + (float(os.environ["LONG_STILL_AT"]) if os.environ.get("LONG_STILL_AT") else (s["t1"] - s["t0"]) * 0.85))).save(os.path.join(out, f"still_{s['id']}.jpg"), quality=88)
        return
    mus = os.path.join(out, "music.wav"); extra = []
    try:
        import audio
        audio.music(total + 1.0, mus, seed=7, mood="chill")
        wh = audio.sfx_whoosh(os.path.join(out, "whoosh.wav"), 3)
        extra = [(s["t0"], wh, 0.35) for s in scenes[1:]]
    except Exception as e:
        print("[long] no music:", e); mus = None
    silent = os.path.join(out, "video_silent.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    n = int(total * FPS)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
        if i % 900 == 0: print(f"[long] frame {i}/{n}", flush=True)
    p.stdin.close(); p.wait()
    inputs = ["-i", silent, "-i", nar]; af = ["[1:a]volume=1.0,asplit=2[nar][key]"]; mix = "[nar]"; k = 2
    if mus:
        inputs += ["-i", mus]; af += [f"[{k}:a]volume=0.16[m0]", "[m0][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[mus]"]; mix += "[mus]"; k += 1
    else: af[0] = "[1:a]volume=1.0[nar]"
    for j, (t, f, g) in enumerate(extra):
        ms = int(t * 1000); inputs += ["-i", f]; af.append(f"[{k}:a]adelay={ms}|{ms},volume={g}[e{j}]"); mix += f"[e{j}]"; k += 1
    cnt = mix.count("[")
    af.append(f"{mix}amix=inputs={cnt}:normalize=0:dropout_transition=0,alimiter=limit=0.95,loudnorm=I=-15:TP=-1.0:LRA=11[aout]")
    final = os.path.join(out, "longform.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(af), "-map", "0:v", "-map", "[aout]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", final], check=True)
    print("[long] done", final, flush=True)


if __name__ == "__main__":
    main()
