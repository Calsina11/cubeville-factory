"""Post pass for HYDRAULIC PRESS vs OBJECTS: smoke, bloom, HUD (level, object, force, crushed %), mux with sound.

  python experiments/asmr_press/post.py FRAMES_DIR AUDIO.wav OUT.mp4 [--only f1,f2 --stills DIR]"""
import os, sys, json, argparse, subprocess, importlib.util
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "asmr_ball"))
import post as P
_spec = importlib.util.spec_from_file_location("press_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
W, H, FPS = P.W, P.H, T.FPS
text, pop = P.text, P.pop
GOLD = (255, 212, 59); DARK = (20, 16, 24, 215); RED = (255, 70, 50); WHITE = (255, 255, 255)
OBJ_COL = {"CLAY BALL": (190, 130, 230), "EGG": (255, 240, 215), "SODA CAN": (255, 90, 90), "GOLF BALL": (240, 245, 255), "DIAMOND": (150, 235, 255)}
POP = {"CLAY BALL": "SQUISH!", "EGG": "CRACK!", "SODA CAN": "PSSSHT!", "GOLF BALL": "POP!"}


def hud(img, t):
    r = T.round_at(t); d = ImageDraw.Draw(img); lvl = r["i"] + 1
    d.rounded_rectangle((W / 2 - 150, 92, W / 2 + 150, 160), radius=34, fill=(20, 16, 24))
    text(d, (W / 2, 128), f"LEVEL {lvl}/5", 46, fill=GOLD, stroke=0)
    text(d, (W / 2, 236), r["name"], 108, fill=OBJ_COL[r["name"]], stroke=12)
    F = T.force(r, t)
    broke = r["wins"] and t >= r["t_pop"]
    fs = "0 kg" if broke else (f"{F:,.0f} kg" if F >= 10 else f"{F:.1f} kg")
    limit = r["wins"] and F > 0.8 * r["force"]
    d.rounded_rectangle((52, 322, 452, 474), radius=28, fill=DARK)
    text(d, (252, 356), "FORCE", 40, fill=(255, 190, 120), stroke=0)
    text(d, (252, 424), fs, 76, fill=RED if (limit and int(t * 6) % 2 == 0) else WHITE, stroke=0, path=P.NUM)
    cr = 0 if r["wins"] else int(round(100 * (1 - T.squash(r, t)) / (1 - r["final"])))
    d.rounded_rectangle((W - 412, 322, W - 52, 474), radius=28, fill=DARK)
    text(d, (W - 232, 356), "CRUSHED", 40, fill=(190, 236, 255), stroke=0); text(d, (W - 232, 424), f"{max(0, min(100, cr))}%", 84, stroke=0, path=P.NUM)
    if r["i"] > 0 and 0 < t - r["t0"] < 1.1:
        s = pop(min(1, (t - r["t0"]) / 0.45))
        text(d, (W / 2, H * 0.72), f"LEVEL {lvl}", int(150 * s), fill=GOLD, stroke=int(14 * s))
    if t < 2.4:
        s = pop(min(1, t / 0.35))
        text(d, (W / 2, H * 0.70), "HYDRAULIC PRESS", int(100 * s), fill=RED, stroke=int(12 * s))
        text(d, (W / 2, H * 0.70 + 118), "vs 5 OBJECTS", int(100 * s), fill=WHITE, stroke=int(12 * s))

    def cap(t0, t1, line1, line2=None, c1=WHITE, c2=(190, 236, 255), y=0.76, s1=92, s2=70):
        if t0 <= t < t1:
            s = pop(min(1, (t - t0) / 0.25))
            text(d, (W / 2, H * y), line1, int(s1 * s), fill=c1, stroke=10)
            if line2: text(d, (W / 2, H * y + s1 + 14), line2, int(s2 * s), fill=c2, stroke=9)
    if not r["wins"]:
        cap(r["t_pop"], r["t_pop"] + 1.3, POP[r["name"]], c1=GOLD, s1=130)
        cap(r["end"] + 0.1, r["t1"], f"CRUSHED WITH {r['force']:,} kg", s1=72)
    else:
        c = r["touch"]
        cap(c + 2.0, c + 5.0, "IT'S NOT MOVING...", c1=GOLD, s1=84)
        cap(c + 5.5, c + 8.0, "MORE POWER", c1=WHITE)
        if c + 8.3 <= t < r["t_pop"] and int(t * 5) % 2 == 0: cap(c + 8.3, r["t_pop"], "PRESS LIMIT!", c1=RED, s1=120)
        cap(r["t_pop"] + 0.2, r["t_pop"] + 3.4, "THE PRESS BROKE", "DIAMOND: 0 SCRATCHES", c1=GOLD, y=0.72)
        cap(r["t_pop"] + 3.6, r["t1"], "DIAMOND WINS", "LEVEL 6: BIGGER PRESS?", c1=OBJ_COL["DIAMOND"], c2=WHITE, y=0.72, s1=110)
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
