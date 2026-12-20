"""Shared post pass for the 20-25 s Shorts: 2D puffs (dust, smoke, fire), bloom, white flashes, the big captions, mux.

  python experiments/<short>/post.py FRAMES_DIR AUDIO.wav OUT.mp4 [--only f1,f2 --stills DIR]"""
import os, sys, json, argparse, subprocess
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "asmr_ball"))
import post as P
W, H = P.W, P.H
text, pop = P.text, P.pop
PUFF = {"d": ((205, 176, 132), 0.9), "g": ((190, 186, 180), 0.9), "k": ((38, 34, 34), 1.0), "f": ((255, 150, 40), 1.0), "w": ((250, 250, 252), 1.0), "c": ((255, 120, 190), 1.0)}


def spray(img, puffs):
    if not puffs: return img
    a = np.asarray(img, np.float32)
    for kind in ("d", "k", "g", "w", "c", "f"):
        ps = [p for p in puffs if p[4] == kind and p[2] < 0.3]
        if not ps: continue
        A = np.zeros((H, W), np.float32); col, gain = PUFF[kind]
        for x, y, rad, al, _, dist in ps:
            cx, cy = x * W, y * H; sig = max(5.0, rad * W * 0.55); R = int(sig * 3)
            x0, x1 = int(max(0, cx - R)), int(min(W, cx + R)); y0, y1 = int(max(0, cy - R)), int(min(H, cy + R))
            if x1 <= x0 or y1 <= y0: continue
            xs = np.arange(x0, x1, dtype=np.float32) - cx; ys = np.arange(y0, y1, dtype=np.float32) - cy
            A[y0:y1, x0:x1] += np.exp(-(ys[:, None] ** 2 + xs[None, :] ** 2) / (2 * sig * sig)) * al * gain
        A = (1 - np.exp(-A * 1.5))[..., None]
        if kind == "f": a = a + np.array(col, np.float32) * A * 0.9
        else: a = a * (1 - A) + np.array(col, np.float32) * A
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def captions(img, T, t):
    d = ImageDraw.Draw(img)
    for c in T.CAPS:
        t0, t1, l1, l2, col, y = c[:6]
        if not (t0 <= t < t1): continue
        s = 1.0 if t0 <= 0 else pop(min(1.0, (t - t0 + 0.05) / 0.2)); big = c[6] if len(c) > 6 else (230 if len(l1) <= 2 else (150 if len(l1) <= 8 else (118 if len(l1) <= 13 else 96)))
        text(d, (W / 2, H * y), l1, int(big * s), fill=col, stroke=int(13 * s))
        if l2: text(d, (W / 2, H * y + big * 0.62 + 52), l2, int((80 if len(l2) <= 16 else 68) * s), fill=(255, 255, 255), stroke=int(11 * s))
    return img


def frame(T, src, f):
    t = (f - 1) / T.FPS
    img = Image.open(os.path.join(src, f"f{f:05d}.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)
    jp = os.path.join(src, f"f{f:05d}.json"); pf = json.load(open(jp)) if os.path.exists(jp) else []
    img = spray(Image.blend(img, P.bloom(img), 0.6), pf)
    a = max([fl[2] * max(0.0, 1 - abs(t - fl[0]) / fl[1]) for fl in getattr(T, "FLASHES", [])] + [0.0])
    if a > 0: img = Image.blend(img, Image.new("RGB", img.size, (255, 255, 255)), min(0.95, a))
    img = img.convert("RGBA"); ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    if hasattr(T, "overlay"): T.overlay(ov, t)      # the short's own HUD (e.g. a noise bar), under the captions
    captions(ov, T, t)
    return Image.alpha_composite(img, ov).convert("RGB")


def main(T):
    ap = argparse.ArgumentParser(); ap.add_argument("frames"); ap.add_argument("audio"); ap.add_argument("out")
    ap.add_argument("--only"); ap.add_argument("--stills"); ap.add_argument("--crf", default="17")
    a = ap.parse_args()
    if a.only:
        os.makedirs(a.stills, exist_ok=True)
        for f in (int(x) for x in a.only.split(",")): frame(T, a.frames, f).save(os.path.join(a.stills, f"p{f:05d}.jpg"), quality=90)
        return
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(T.FPS), "-i", "-",
           "-i", a.audio, "-c:v", "libx264", "-preset", "medium", "-crf", a.crf, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE); last = None
    for f in range(1, T.FRAMES + 1):
        if os.path.exists(os.path.join(a.frames, f"f{f:05d}.jpg")): last = f
        p.stdin.write(frame(T, a.frames, last if last else 1).tobytes())
        if f % 150 == 0: print("post", f, "/", T.FRAMES, flush=True)
    p.stdin.close(); p.wait()
