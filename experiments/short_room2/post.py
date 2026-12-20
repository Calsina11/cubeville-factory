"""Post pass for WHO SURVIVES ROOM 2? (captions, puffs, flashes, the scoreboard, mux). See experiments/shortpost.py."""
import os, sys, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortpost as SP
from PIL import ImageDraw
_spec = importlib.util.spec_from_file_location("room2_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
W, H = SP.W, SP.H


def board(img, t):
    """Four name chips at the top; a name is greyed and crossed out when its cube is out."""
    d = ImageDraw.Draw(img); cw = 236; gap = 14; x0 = (W - 4 * cw - 3 * gap) // 2; y0 = int(H * 0.082); y1 = y0 + 78
    for k, name in enumerate(T.NAMES):
        out = T.OUT_AT[k] is not None and t >= T.OUT_AT[k]; x = x0 + k * (cw + gap)
        win = k == 3 and t >= T.Z_THERE
        d.rounded_rectangle((x - 6, y0 - 6, x + cw + 6, y1 + 6), 26, fill=(255, 212, 59, 255) if win else (20, 16, 24, 255))
        d.rounded_rectangle((x, y0, x + cw, y1), 20, fill=((92, 88, 100) if out else T.COLS[k]) + (255,))
        SP.text(d, (x + cw // 2, (y0 + y1) // 2 + 3), name, 50, fill=(170, 166, 176) if out else (255, 255, 255), stroke=6)
        if out: d.line((x + 14, y1 - 14, x + cw - 14, y0 + 14), fill=(255, 60, 45, 255), width=12)


T.overlay = board
if __name__ == "__main__":
    SP.main(T)
