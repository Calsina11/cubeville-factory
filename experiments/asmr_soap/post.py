"""Post pass for the ball-vs-soap video (cold open aware: video frame -> story time via timeline.story): 2D steam from the projected 3D puffs, bloom on the glowing ball, and the HUD
(level, ice left, ball temperature, hook and ending captions). Then muxes with the sound.

  python experiments/asmr_soap/post.py FRAMES_DIR AUDIO.wav OUT.mp4 [--only f1,f2 --stills DIR]"""
import os, sys, json, math, argparse, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as TLm
from timeline import TL, FPS

W, H = 1080, 1920
FONTS = os.path.join(HERE, "..", "..", "assets", "fonts")
BIG = os.path.join(FONTS, "LuckiestGuy-Regular.ttf")
NUM = os.path.join(FONTS, "LilitaOne-Regular.ttf")
_fc = {}


def font(path, size):
    k = (path, size)
    if k not in _fc: _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]


def text(d, xy, s, size, fill=(255, 255, 255), stroke=10, anchor="mm", path=BIG, sc=(20, 16, 24)):
    if size < 6: return
    d.text(xy, s, font=font(path, size), fill=fill, stroke_width=stroke, stroke_fill=sc, anchor=anchor)


# ---------------------------------------------------------------- steam
_yy, _xx = None, None


def steam(img, puffs):
    if not puffs: return img
    A = np.zeros((H, W), np.float32)
    for x, y, rad, al, kind, dist in puffs:
        if kind == "b": continue
        cx, cy = x * W, y * H; sig = max(6.0, rad * W * 0.55)
        R = int(sig * 3)
        x0, x1 = int(max(0, cx - R)), int(min(W, cx + R)); y0, y1 = int(max(0, cy - R)), int(min(H, cy + R))
        if x1 <= x0 or y1 <= y0: continue
        xs = np.arange(x0, x1, dtype=np.float32) - cx; ys = np.arange(y0, y1, dtype=np.float32) - cy
        g = np.exp(-(ys[:, None] ** 2 + xs[None, :] ** 2) / (2 * sig * sig))
        A[y0:y1, x0:x1] += g * al * (1.0 if kind == "s" else 1.2)
    A = 1 - np.exp(-A * 1.6)      # soft saturation instead of hard clipping
    a = np.asarray(img, np.float32)
    col = np.array([238, 242, 248], np.float32)
    out = a * (1 - A[..., None]) + col * A[..., None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def soap_bubbles(img, puffs):
    """Soap bubbles: thin iridescent ring, faint fill, two highlights; a little burst when they pop."""
    bs = [p for p in puffs if p[4] == "b"]
    if not bs: return img
    S = 2
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for x, y, rad, al, kind, dist in sorted(bs, key=lambda p: -p[5]):
        cx, cy, r = x * W, y * H, max(5.0, rad * W)
        if al < 0:      # pop
            for k in range(8):
                a = k * math.pi / 4 + cx
                d.line((cx + math.cos(a) * r * 0.7, cy + math.sin(a) * r * 0.7, cx + math.cos(a) * r * 1.25, cy + math.sin(a) * r * 1.25), fill=(255, 255, 255, 230), width=max(2, int(r * 0.09)))
            continue
        w = max(2, int(r * 0.075))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(215, 240, 255, 26), outline=(255, 255, 255, 215), width=w)
        d.arc((cx - r + w, cy - r + w, cx + r - w, cy + r - w), 200, 320, fill=(255, 140, 220, 190), width=w)
        d.arc((cx - r + w, cy - r + w, cx + r - w, cy + r - w), 20, 130, fill=(120, 235, 255, 190), width=w)
        d.arc((cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62), 205, 250, fill=(255, 255, 255, 235), width=max(2, int(r * 0.13)))
        d.ellipse((cx + r * 0.32, cy + r * 0.38, cx + r * 0.46, cy + r * 0.52), fill=(255, 255, 255, 200))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def bloom(img):
    small = img.resize((W // 4, H // 4), Image.BILINEAR)
    a = np.asarray(small, np.float32)
    lum = a.max(axis=2)
    m = np.clip((lum - 215) / 40, 0, 1)[..., None]
    hi = Image.fromarray((a * m).astype(np.uint8)).filter(ImageFilter.GaussianBlur(10))
    hi2 = hi.filter(ImageFilter.GaussianBlur(24))
    b = (np.asarray(hi, np.float32) * 0.35 + np.asarray(hi2, np.float32) * 0.45)
    b = np.asarray(Image.fromarray(np.clip(b, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32)
    o = np.asarray(img, np.float32)
    return Image.fromarray(np.clip(o + b * (1 - o / 400), 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- HUD
def temp_col(T):
    stops = [(20, (170, 176, 186)), (400, (200, 80, 60)), (600, (255, 70, 30)), (800, (255, 150, 30)), (1000, (255, 235, 150))]
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if T <= t1:
            u = max(0.0, (T - t0) / (t1 - t0)); return tuple(int(c0[i] + (c1[i] - c0[i]) * u) for i in range(3))
    return stops[-1][1]


def pop(u):
    """0..1 -> scale with overshoot."""
    if u <= 0: return 0.0
    if u >= 1: return 1.0
    return 1 + 0.25 * math.sin(u * math.pi) * (1 - u) * 2 - (1 - u) ** 3


def hud(img, t, cold=False, tv=0.0):
    r = TLm.round_at(t)
    d = ImageDraw.Draw(img)
    n = r["n"]
    if cold:     # frame 0 of the video: the climax, with the whole premise in one line
        s = 0.9 + 0.1 * pop(min(1, (tv + 0.12) / 0.3))
        text(d, (W / 2, 250), "1000°C BALL", int(128 * s), fill=(255, 150, 40), stroke=int(14 * s))
        text(d, (W / 2, 392), "vs 30 SOAP BARS", int(104 * s), fill=(255, 255, 255), stroke=int(13 * s))
        return img
    # top banner
    lvl = r["i"] + 1
    d.rounded_rectangle((W / 2 - 150, 92, W / 2 + 150, 160), radius=34, fill=(20, 16, 24))
    text(d, (W / 2, 128), f"LEVEL {lvl}/5", 46, fill=(255, 212, 59), stroke=0)
    text(d, (W / 2, 232), f"{n} SOAP BAR" + ("S" if n > 1 else ""), 98, fill=(255, 170, 215), stroke=12)
    # bars left (left) and temperature (right)
    left = n - int(math.floor(TLm.depth(r, t) + 1e-6))
    T = TLm.temp(r, t)
    d.rounded_rectangle((52, 318, 412, 470), radius=28, fill=(20, 16, 24, 210))
    text(d, (232, 352), "BARS LEFT", 40, fill=(255, 170, 215), stroke=0)
    text(d, (232, 420), str(left), 84, fill=(255, 255, 255), stroke=0, path=NUM)
    d.rounded_rectangle((W - 412, 318, W - 52, 470), radius=28, fill=(20, 16, 24, 210))
    text(d, (W - 232, 352), "BALL", 40, fill=(255, 190, 120), stroke=0)
    text(d, (W - 232, 420), f"{int(round(T))}°C", 84, fill=temp_col(T), stroke=0, path=NUM)
    # inside view tag while the tower is cut open
    m0, m1 = r["contact"] - 0.12, (r["sink_end"] - 0.3 if r["through"] else r["sink_end"] + 2.0)
    if m0 <= t < m1:
        d.rounded_rectangle((W / 2 - 150, 500, W / 2 + 150, 556), radius=28, fill=(255, 255, 255, 225))
        text(d, (W / 2, 530), "INSIDE VIEW", 36, fill=(20, 16, 24), stroke=0)
    # round start pop
    u = (t - r["t0"]) / 0.45
    if 0 < t - r["t0"] < 1.1:
        s = pop(min(1, u)); fade = min(1.0, (1.1 - (t - r["t0"])) / 0.25)
        if s > 0.05 and fade > 0:
            text(d, (W / 2, H * 0.6), f"LEVEL {lvl}", int(150 * s), fill=(255, 212, 59), stroke=int(14 * s))
    # through the table
    if r["through"] and r["sink_end"] + 0.3 < t < r["floor"] + 0.7:
        uu = (t - r["sink_end"] - 0.3) / 0.3
        msg = "IT'S BURNING THE TABLE" if t < r["burn_end"] else "STRAIGHT THROUGH!"
        text(d, (W / 2, H * 0.74), msg, int(78 * pop(min(1, uu))), fill=(255, 255, 255), stroke=10)
    # ending
    if not r["through"]:
        if r["sink_end"] + 0.6 < t < r["t1"] - TLm.TUNNEL_SHOT:
            uu = (t - r["sink_end"] - 0.6) / 0.35
            text(d, (W / 2, H * 0.70), "IT STOPPED!", int(120 * pop(min(1, uu))), fill=(255, 212, 59), stroke=13)
            text(d, (W / 2, H * 0.70 + 120), f"{n - r['melt_n']} BARS LEFT", int(84 * pop(min(1, uu))), fill=(255, 170, 215), stroke=10)
        if t > r["t1"] - 2.3:
            uu = (t - (r["t1"] - 2.3)) / 0.35
            text(d, (W / 2, H * 0.84), "LEVEL 6: 50 BARS?", int(80 * pop(min(1, uu))), fill=(255, 255, 255), stroke=10)
    return img


def frame(src, f):
    t, cold = TLm.story_f(f)
    img = Image.open(os.path.join(src, f"f{f:05d}.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)
    jp = os.path.join(src, f"f{f:05d}.json")
    pf = json.load(open(jp)) if os.path.exists(jp) else []
    img = bloom(img)
    img = steam(img, pf)
    img = soap_bubbles(img, pf)
    img = img.convert("RGBA"); ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    hud(ov, t, cold, (f - 1) / FPS)
    img = Image.alpha_composite(img, ov).convert("RGB")
    return img


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("frames"); ap.add_argument("audio"); ap.add_argument("out")
    ap.add_argument("--only"); ap.add_argument("--stills")
    a = ap.parse_args()
    if a.only:
        os.makedirs(a.stills, exist_ok=True)
        for f in (int(x) for x in a.only.split(",")):
            frame(a.frames, f).save(os.path.join(a.stills, f"p{f:05d}.jpg"), quality=90)
        return
    n = TLm.FRAMES
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", a.audio, "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last = None
    for f in range(1, n + 1):
        if os.path.exists(os.path.join(a.frames, f"f{f:05d}.jpg")): last = f
        img = frame(a.frames, last if last else 1)
        p.stdin.write(img.tobytes())
        if f % 200 == 0: print("post", f, "/", n, flush=True)
    p.stdin.close(); p.wait()


if __name__ == "__main__":
    main()
