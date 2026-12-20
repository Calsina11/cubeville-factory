"""Post pass for 6 WEAPONS vs WATERMELONS: juice mist / gun smoke / dust / fire / black smoke from the projected puffs,
bloom, HUD, mux with sound.

  python experiments/asmr_melons/post.py FRAMES_DIR AUDIO.wav OUT.mp4 [--only f1,f2 --stills DIR]"""
import os, sys, json, argparse, subprocess, importlib.util
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "asmr_ball"))
import post as P
_spec = importlib.util.spec_from_file_location("melons_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
W, H, FPS = P.W, P.H, T.FPS
text, pop = P.text, P.pop
GOLD = (255, 212, 59); DARK = (20, 16, 24, 215); RED = (255, 70, 50); WHITE = (255, 255, 255); MELON = (120, 230, 120); PINK = (255, 120, 140)
GUN_COL = [(255, 255, 255), (214, 222, 235), (255, 190, 120), (255, 150, 90), (255, 100, 70), (255, 60, 50)]
SHORT = ["9 mm", ".50 AE", "SMG", "AK-47", ".50 BMG", "BAZOOKA"]
PUFF = {"d": ((214, 184, 138), 0.9), "g": ((176, 172, 168), 0.9), "k": ((38, 34, 34), 1.0), "j": ((226, 48, 70), 1.0), "f": ((255, 150, 40), 1.0)}


def spray(img, puffs):
    if not puffs: return img
    a = np.asarray(img, np.float32)
    for kind in ("d", "k", "g", "j", "f"):
        ps = [p for p in puffs if p[4] == kind]
        if not ps: continue
        A = np.zeros((H, W), np.float32); col, gain = PUFF[kind]
        for x, y, rad, al, _, dist in ps:
            cx, cy = x * W, y * H; sig = max(5.0, rad * W * 0.55); R = int(sig * 3)
            x0, x1 = int(max(0, cx - R)), int(min(W, cx + R)); y0, y1 = int(max(0, cy - R)), int(min(H, cy + R))
            if x1 <= x0 or y1 <= y0: continue
            xs = np.arange(x0, x1, dtype=np.float32) - cx; ys = np.arange(y0, y1, dtype=np.float32) - cy
            A[y0:y1, x0:x1] += np.exp(-(ys[:, None] ** 2 + xs[None, :] ** 2) / (2 * sig * sig)) * al * gain
        A = (1 - np.exp(-A * 1.5))[..., None]
        if kind == "f": a = a + np.array(col, np.float32) * A * 0.9      # fire adds light
        else: a = a * (1 - A) + np.array(col, np.float32) * A
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def rocket_icon(d, x0, yc):
    pts = [(x0, yc - 6), (x0 + 150, yc - 6), (x0 + 175, yc - 24), (x0 + 250, yc - 24), (x0 + 330, yc), (x0 + 250, yc + 24), (x0 + 175, yc + 24), (x0 + 150, yc + 6), (x0, yc + 6)]
    d.line(pts + [pts[0]], fill=(20, 16, 24), width=12, joint="curve"); d.polygon(pts, fill=(96, 122, 60))
    for s in (-1, 1): d.polygon([(x0, yc), (x0 + 44, yc), (x0 - 4, yc + s * 30)], fill=(40, 44, 38))
    d.rectangle((x0 + 196, yc - 24, x0 + 212, yc + 24), fill=(224, 32, 42))


def hud(img, tv):
    """tv = video time. The cold open (first T.COLD s) shows the title over the explosion."""
    cold = tv < T.COLD; t = T.remap(tv)
    st = T.state(t); L = st["L"]; p = st["phase"]; d = ImageDraw.Draw(img); lvl = L["i"] + 1; col = GUN_COL[L["i"]]
    tease = p == "Z"
    cw, gp = 162, 10; x0 = (W - 6 * cw - 5 * gp) / 2
    for j, Lj in enumerate(T.TL):
        xa = x0 + j * (cw + gp); cur = (j == L["i"]) and not (tease or cold); past = (not (tease or cold)) and (j < L["i"] or (cur and p in ("D", "E", "W")))
        hot = (tease or cold) and j == 5
        fill = GOLD if cur else ((34, 92, 60, 235) if past else ((200, 30, 30, 240) if hot and int(tv * 6) % 2 == 0 else (20, 16, 24, 215)))
        d.rounded_rectangle((xa, 70, xa + cw, 166), radius=22, fill=fill, outline=WHITE if (cur or hot) else None, width=4)
        text(d, (xa + cw / 2, 96), SHORT[j], 30 if j < 5 else 27, fill=(20, 16, 24) if cur else (WHITE if (past or hot) else (150, 150, 160)), stroke=0)
        num = "ALL" if (past and Lj["n"] == T.NB) else (str(Lj["n"]) if past else (str(st["done"]) if cur else ("?" if j == 5 else str(j + 1))))
        text(d, (xa + cw / 2, 136), num, 44 if num != "ALL" else 36, fill=(20, 16, 24) if cur else (GOLD if (past or hot) else (110, 110, 120)), stroke=0, path=P.NUM)

    def cap(t0, t1, line1, line2=None, c1=WHITE, c2=WHITE, y=0.76, s1=92, s2=66):
        if t0 <= t < t1:
            s = pop(min(1, (t - t0) / 0.25))
            text(d, (W / 2, H * y), line1, int(s1 * s), fill=c1, stroke=10)
            if line2: text(d, (W / 2, H * y + s1 + 10), line2, int(s2 * s), fill=c2, stroke=9)
    if cold:
        s = pop(min(1, (tv + 0.12) / 0.3))
        text(d, (W / 2, H * 0.70), "6 WEAPONS", int(132 * s), fill=RED, stroke=int(13 * s))
        text(d, (W / 2, H * 0.70 + 124), "vs WATERMELONS", int(92 * s), fill=WHITE, stroke=int(12 * s))
        return img
    if tease:
        s = pop(min(1, (tv - T.COLD) / 0.3))
        text(d, (W / 2, H * 0.22), "LAST LEVEL", int(96 * s), fill=WHITE, stroke=int(11 * s))
        text(d, (W / 2, H * 0.22 + 120), "BAZOOKA", int(160 * s), fill=RED, stroke=int(14 * s))
        text(d, (W / 2, H * 0.80), "BUT FIRST...", int(84 * s), fill=GOLD, stroke=int(11 * s))
        return img
    text(d, (W / 2, 232), L["name"], 100 if len(L["name"]) < 13 else 84, fill=col, stroke=12)
    d.rounded_rectangle((52, 318, 452, 470), radius=28, fill=DARK)
    text(d, (252, 352), "CALIBER", 40, fill=(255, 190, 120), stroke=0); text(d, (252, 420), L["cal"], 62 if len(L["cal"]) < 10 else 52, stroke=0, path=P.NUM)
    bk = T.GUN_BULLET[L["gun"]]
    if bk:      # the bullet, drawn from its real measurements: same scale on every level (5 px per mm)
        Bk = T.BULLETS[bk]; pr = T.bullet_profile(Bk); sc = 5.0; bx0 = 66 + Bk["L"] * sc; byc = 522
        pts = [(bx0 + z * sc, byc - r * sc) for r, z in pr] + [(bx0 + z * sc, byc + r * sc) for r, z in reversed(pr)]
        d.polygon(pts, fill=(20, 16, 24)); d.line(pts + [pts[0]], fill=(20, 16, 24), width=12, joint="curve")
        d.polygon(pts, fill=(206, 122, 62))
        top = [(bx0 + z * sc, byc - r * sc * 0.55) for r, z in pr] + [(bx0 + z * sc, byc - r * sc * 0.9) for r, z in reversed(pr)]
        d.polygon(top, fill=(240, 176, 120))
        text(d, (bx0 + 16, byc), f"{Bk['D']:.1f} x {Bk['L']:.0f} mm".replace(".0 x", " x"), 34, fill=WHITE, stroke=6, anchor="lm", path=P.NUM)
    else:
        rocket_icon(d, 70, 530); text(d, (424, 530), "85 x 950 mm", 34, fill=WHITE, stroke=6, anchor="lm", path=P.NUM)
    d.rounded_rectangle((W - 412, 318, W - 52, 470), radius=28, fill=DARK)
    text(d, (W - 232, 352), "MELONS", 40, fill=MELON, stroke=0)
    text(d, (W - 232, 420), f"{st['done']}/{T.NB}", 80, fill=GOLD if st["done"] else WHITE, stroke=0, path=P.NUM)
    px = W - 232
    if p == "C":
        d.rounded_rectangle((px - 180, 490, px + 180, 554), radius=30, fill=(20, 16, 24, 220))
        if int(t * 3) % 2 == 0: d.ellipse((px - 160, 510, px - 136, 534), fill=RED)
        text(d, (px + 16, 524), "SLOW MOTION", 40, fill=WHITE, stroke=0)
    elif p == "B":
        d.rounded_rectangle((px - 180, 490, px + 180, 554), radius=30, fill=(20, 16, 24, 220))
        text(d, (px, 524), "REAL SPEED", 42, fill=GOLD, stroke=0)
    if p == "A":
        s = pop(min(1, (t - L["t0"]) / 0.4))
        text(d, (W / 2, H * 0.73), f"LEVEL {lvl}", int(150 * s), fill=GOLD, stroke=int(14 * s))
        text(d, (W / 2, H * 0.73 + 128), L["cal"], int(84 * s), fill=col, stroke=int(11 * s))
    n = L["n"]
    if L["final"]:
        cap(L["hboom"] + 0.5, L["hboom"] + 2.6, "BOOM", c1=RED, s1=190, y=0.80)
        cap(L["hboom"] + 2.6, L["te"], "12 OUT OF 12", "...AND THE TABLE", c1=GOLD, c2=WHITE, s1=110, y=0.78)
        cap(L["tw"] + 0.3, L["t1"], "BAZOOKA WINS", "WHAT DO WE BLOW UP NEXT?", c1=GOLD, c2=WHITE, y=0.47, s1=116, s2=66)
    else:
        if p == "C":      # what each hit did, as it happens
            words = dict(hole="HOLE", crack="CRACK!", burst="BURST!")
            for k in range(n):
                cap(L["hit"][k] + 0.05, L["hit"][k] + min(0.75, L["dt"] * 0.95), words[T.MODE[L["dmg"][k]]], c1=(PINK if L["dmg"][k] == "H" else (GOLD if L["dmg"][k] == "C" else RED)), s1=100, y=0.80)
        if L["stop"] is not None: cap(L["hit"][n] + 0.25, L["te"], f"STOPPED IN MELON {n + 1}", c1=GOLD, s1=70)
        else: cap(L["hit"][T.NB - 1] + 0.3, L["te"], "12 OUT OF 12", c1=GOLD, s1=110)
        cap(L["tr"], L["t1"], f"{n} MELONS", f"{L['word']}  ·  {L['mps']} m/s", c1=GOLD, s1=130)
    return img


def flash_at(tv):
    """White flash: the cut out of the cold open, into slow motion, the muzzle, and the rocket going off."""
    if tv < T.COLD: return 0.9 * max(0.0, 1 - (T.COLD - tv) / 0.1) if T.COLD - tv < 0.1 else 0.0
    if tv - T.COLD < 0.12: return 0.9 * (1 - (tv - T.COLD) / 0.12)
    t = tv; L = T.level_at(t); a = 0.0
    if abs(t - L["ts"]) < 0.14: a = max(a, 0.85 * (1 - abs(t - L["ts"]) / 0.14))
    if 0 <= t - L["fire"] < 0.07: a = max(a, 0.22 * L["kick"] + 0.1)
    if L["final"]:
        if 0 <= t - L["boom"] < 0.14: a = max(a, 0.95 * (1 - (t - L["boom"]) / 0.14))
        if 0 <= t - L["hboom"] < 0.16: a = max(a, 0.9 * (1 - (t - L["hboom"]) / 0.16))
    return a


def frame(src, f):
    tv = (f - 1) / FPS
    img = Image.open(os.path.join(src, f"f{f:05d}.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)
    jp = os.path.join(src, f"f{f:05d}.json")
    pf = json.load(open(jp)) if os.path.exists(jp) else []
    bl = P.bloom(img)
    if T.state(T.remap(tv))["boom"] is not None: bl = Image.blend(img, bl, 0.3)      # a fireball this big would bleach the whole frame
    img = spray(bl, pf)
    a = flash_at(tv)
    if a > 0: img = Image.blend(img, Image.new("RGB", img.size, (255, 255, 255)), a)
    img = img.convert("RGBA"); ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); hud(ov, tv)
    return Image.alpha_composite(img, ov).convert("RGB")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("frames"); ap.add_argument("audio"); ap.add_argument("out")
    ap.add_argument("--only"); ap.add_argument("--stills"); ap.add_argument("--crf", default="17")
    a = ap.parse_args()
    if a.only:
        os.makedirs(a.stills, exist_ok=True)
        for f in (int(x) for x in a.only.split(",")): frame(a.frames, f).save(os.path.join(a.stills, f"p{f:05d}.jpg"), quality=90)
        return
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", a.audio, "-c:v", "libx264", "-preset", "medium", "-crf", a.crf, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE); last = None
    for f in range(1, T.FRAMES + 1):
        if os.path.exists(os.path.join(a.frames, f"f{f:05d}.jpg")): last = f
        p.stdin.write(frame(a.frames, last if last else 1).tobytes())
        if f % 200 == 0: print("post", f, "/", T.FRAMES, flush=True)
    p.stdin.close(); p.wait()


if __name__ == "__main__":
    main()
