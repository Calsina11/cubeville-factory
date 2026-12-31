"""Quick 2D look at the bake: python dbg.py out.png f1,f2,...   (or  python dbg.py out.mp4 all)"""
import sys, math, subprocess, numpy as np
from PIL import Image, ImageDraw
import timeline as T, sim as S
C = T.load_cache(); sc = 22; W = 380


def frame(f):
    im = Image.new("RGB", (W, W), "white"); d = ImageDraw.Draw(im); c = W // 2; i = (f - 1) % T.FRAMES
    P = lambda x, y: (c + x * sc, c - y * sc)
    for rr in (S.RW, S.RH): d.ellipse([c - rr * sc, c - rr * sc, c + rr * sc, c + rr * sc], outline="gray")
    for k, g in enumerate(T.GATES):
        a = C["wheel"][i] - g; ca, sa = math.cos(a), math.sin(a); x, y = C["x"][i, k], C["y"][i, k]
        d.line([P(ca * u - sa * v, sa * u + ca * v) for u, v in zip(x, y)], fill="teal", width=2)
    ph = C["phi"][i]; bx, by = S.RC * math.sin(ph), -S.RC * math.cos(ph)
    d.ellipse([*P(bx - 1, by + 1), *P(bx + 1, by - 1)], outline="black", width=2); s = C["spin"][i]
    d.line([P(bx, by), P(bx + math.sin(s), by + math.cos(s))], fill="black"); d.text((3, 3), str(f), fill="red"); return im


if sys.argv[2] == "all":
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{W}", "-r", "60", "-i", "-", "-pix_fmt", "yuv420p", sys.argv[1]], stdin=subprocess.PIPE)
    for _ in range(2):
        for f in range(1, T.FRAMES + 1): p.stdin.write(frame(f).tobytes())
    p.stdin.close(); p.wait()
else:
    fs = [int(v) for v in sys.argv[2].split(",")]; im = Image.new("RGB", (W * len(fs), W))
    for n, f in enumerate(fs): im.paste(frame(f), (n * W, 0))
    im.save(sys.argv[1])
