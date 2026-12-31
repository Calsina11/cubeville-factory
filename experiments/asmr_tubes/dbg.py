"""Quick 2D look at the bake: python dbg.py out.png f1,f2,..."""
import sys, numpy as np
from PIL import Image, ImageDraw
import timeline as T, sim as S
C = T.load_cache(); fs = [int(v) for v in sys.argv[2].split(",")]; sc = 22; W = 150; H = 900
im = Image.new("RGB", (W * len(fs), H), "white"); d = ImageDraw.Draw(im)
for n, f in enumerate(fs):
    t = (f - 1) / T.FPS; bx = float(T.ball_x(t)); cx = n * W + W // 2; top = bx - 20
    for per in (0, -1):
        j = f - 1 + (T.FRAMES if per else 0)
        for k, p in enumerate(T.PLANES):
            x = C["x"][j, k] + p + per * T.PERIOD; r = C["r"][j, k]
            for s in (-1, 1): d.line([(cx + s * rr * sc, (xx - top) * sc) for xx, rr in zip(x, r)], fill="teal", width=2)
    d.ellipse([cx - sc, (bx - top - 1) * sc, cx + sc, (bx - top + 1) * sc], outline="black", width=2); d.text((n * W + 3, 3), str(f), fill="red")
im.save(sys.argv[1])
