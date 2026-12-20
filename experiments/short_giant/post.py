"""Post pass for DON'T WAKE HIM (captions, puffs, flashes, the noise bar, mux). See experiments/shortpost.py."""
import os, sys, math, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortpost as SP
from PIL import ImageDraw
_spec = importlib.util.spec_from_file_location("giant_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
W, H = SP.W, SP.H


def _mix(a, b, u): return tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))


def bar(img, t):
    """The noise bar: green and short while he is quiet, red and full when the giant is about to wake up."""
    v = T.noise(t); d = ImageDraw.Draw(img); full = v >= 0.99
    sx = int(10 * math.sin(t * 70)) if full else (int(4 * math.sin(t * 60)) if v > 0.7 else 0)
    x0, x1, y0, y1 = int(W * 0.2) + sx, int(W * 0.86) + sx, int(H * 0.088), int(H * 0.088) + 58
    d.rounded_rectangle((x0 - 9, y0 - 9, x1 + 9, y1 + 9), 38, fill=(20, 16, 24, 255))
    d.rounded_rectangle((x0, y0, x1, y1), 29, fill=(70, 66, 80, 255))
    col = _mix((110, 225, 120), (255, 212, 59), v / 0.5) if v < 0.5 else _mix((255, 212, 59), (255, 60, 45), (v - 0.5) / 0.5)
    w = max(58, int((x1 - x0) * max(v, 0.0)))
    if v > 0.005: d.rounded_rectangle((x0, y0, x0 + w, y1), 29, fill=col + (255,))
    SP.text(d, (int(W * 0.11) + sx, (y0 + y1) // 2 + 2), "Zzz" if not full else "!!!", 62, fill=(255, 255, 255) if not full else (255, 70, 50), stroke=8)


T.overlay = bar
if __name__ == "__main__":
    SP.main(T)
