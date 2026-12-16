"""Post pass for ICE BALL vs HOT PAN: 2D steam, bloom, HUD (level, pan temperature, ice left, stopwatch), mux with sound.

  python experiments/asmr_pan/post.py FRAMES_DIR AUDIO.wav OUT.mp4 [--only f1,f2 --stills DIR]"""
import os, sys, json, argparse, subprocess, importlib.util
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "asmr_ball"))
import post as P            # steam(), bloom(), text(), pop(), fonts of the ball-vs-ice post
_spec = importlib.util.spec_from_file_location("pan_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
W, H, FPS = P.W, P.H, T.FPS
text, pop = P.text, P.pop
ICE = (190, 236, 255); GOLD = (255, 212, 59); DARK = (20, 16, 24, 215)


def pan_col(Tp):
    stops = [(20, (200, 206, 216)), (200, (255, 225, 170)), (300, (255, 170, 80)), (500, (255, 95, 40)), (1000, (255, 60, 30))]
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if Tp <= t1:
            u = max(0.0, (Tp - t0) / (t1 - t0)); return tuple(int(c0[i] + (c1[i] - c0[i]) * u) for i in range(3))
    return stops[-1][1]


def hud(img, t):
    r = T.round_at(t); d = ImageDraw.Draw(img); lvl = r["i"] + 1
    d.rounded_rectangle((W / 2 - 150, 92, W / 2 + 150, 160), radius=34, fill=(20, 16, 24))
    text(d, (W / 2, 128), f"LEVEL {lvl}/5", 46, fill=GOLD, stroke=0)
    Tp = T.pan_temp(r, t)
    text(d, (W / 2, 236), f"PAN {int(round(Tp / 10.0) * 10) if Tp < r['temp'] else r['temp']}°C", 104, fill=pan_col(Tp), stroke=12)
    left = int(round(100 * T.frac(r, t) ** 2)) if not r["floats"] else int(round(100 * T.frac(r, t)))
    if not r["floats"] and t >= r["end"]: left = 0
    sw = max(0.0, min(t, r["end"] if not r["floats"] else r["t1"]) - r["contact"])
    d.rounded_rectangle((52, 322, 412, 474), radius=28, fill=DARK)
    text(d, (232, 356), "ICE BALL", 40, fill=ICE, stroke=0); text(d, (232, 424), f"{left}%", 84, stroke=0, path=P.NUM)
    d.rounded_rectangle((W - 412, 322, W - 52, 474), radius=28, fill=DARK)
    text(d, (W - 232, 356), "TIME", 40, fill=(255, 190, 120), stroke=0); text(d, (W - 232, 424), f"{sw:.1f}s", 84, stroke=0, path=P.NUM)
    if r["i"] > 0 and 0 < t - r["t0"] < 1.1:
        s = pop(min(1, (t - r["t0"]) / 0.45))
        text(d, (W / 2, H * 0.62), f"LEVEL {lvl}", int(150 * s), fill=GOLD, stroke=int(14 * s))
    if t < 2.6:
        s = pop(min(1, t / 0.35))
        text(d, (W / 2, H * 0.62), "ICE BALL", int(124 * s), fill=ICE, stroke=int(13 * s))
        text(d, (W / 2, H * 0.62 + 130), "vs HOT PAN", int(112 * s), fill=(255, 120, 40), stroke=int(13 * s))

    def cap(t0, t1, line1, line2=None, c1=(255, 255, 255), c2=ICE, y=0.74, s1=84, s2=70):
        if t0 <= t < t1:
            s = pop(min(1, (t - t0) / 0.3))
            text(d, (W / 2, H * y), line1, int(s1 * s), fill=c1, stroke=10)
            if line2: text(d, (W / 2, H * y + s1 + 14), line2, int(s2 * s), fill=c2, stroke=9)
    if not r["floats"]:
        cap(r["end"], r["t1"], f"MELTED IN {r['melt']:.1f}s", c1=GOLD, s1=96)
    else:
        c = r["contact"]
        cap(c + 2.0, c + 6.5, "WAIT...", "IT'S NOT MELTING?!", c1=GOLD)
        cap(c + 7.5, c + 11.0, "IT FLOATS", "ON ITS OWN STEAM")
        cap(c + 11.5, c + 16.0, "LEIDENFROST EFFECT", "(yes, it's real)", c1=GOLD, s1=78)
        cap(r["end"] + 0.4, r["t1"], f"{r['melt']:.0f}s AND STILL THERE", "LEVEL 6: 2000°C?", c1=GOLD, c2=(255, 255, 255), y=0.72)
    return img


def frame(src, f):
    t = (f - 1) / FPS
    img = Image.open(os.path.join(src, f"f{f:05d}.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)
    jp = os.path.join(src, f"f{f:05d}.json")
    pf = json.load(open(jp)) if os.path.exists(jp) else []
    img = P.steam(P.bloom(img), pf).convert("RGBA")
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); hud(ov, t)
    return Image.alpha_composite(img, ov).convert("RGB")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("frames"); ap.add_argument("audio"); ap.add_argument("out")
    ap.add_argument("--only"); ap.add_argument("--stills")
    a = ap.parse_args()
    if a.only:
        os.makedirs(a.stills, exist_ok=True)
        for f in (int(x) for x in a.only.split(",")): frame(a.frames, f).save(os.path.join(a.stills, f"p{f:05d}.jpg"), quality=90)
        return
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", a.audio, "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE); last = None
    for f in range(1, T.FRAMES + 1):
        if os.path.exists(os.path.join(a.frames, f"f{f:05d}.jpg")): last = f
        p.stdin.write(frame(a.frames, last if last else 1).tobytes())
        if f % 200 == 0: print("post", f, "/", T.FRAMES, flush=True)
    p.stdin.close(); p.wait()


if __name__ == "__main__":
    main()
