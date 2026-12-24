"""Assembles the BOUNCY BALL MACHINE video: rendered frames + the bounce label + sound.

    python experiments/asmr_balls/post.py FRAMES_DIR SOUND.wav OUT.mp4 [--only 1,200,900 OUTDIR]
"""
import os, sys, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

W, H = 1080, 1920
CX, CY = T.CFG["label_x"], T.CFG["label_y"]      # centre of the label block: the empty upper corner (right by default)
_cache = {}


def _font(name, size, weight):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    return f


def label(i):
    """RGBA image of the label of round i: the percentage in a serif, a hairline, BOUNCY in spaced capitals."""
    if i in _cache: return _cache[i]
    name = T.ROUNDS[i]["name"]; pct, word = name.split(" ")
    im = Image.new("RGBA", (640, 460), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f1 = _font("PlayfairDisplay.ttf", 196, 560); f2 = _font("Cinzel.ttf", 62, 500)
    d.text((320, 150), pct, font=f1, anchor="mm", fill=(255, 255, 255, 255))
    d.rectangle([320 - 120, 268, 320 + 120, 270], fill=(255, 214, 130, 255))
    track = 30; ws = [d.textlength(ch, font=f2) for ch in word]; x = 320 - (sum(ws) + track * (len(word) - 1)) / 2
    for ch, w in zip(word, ws):
        d.text((x, 325), ch, font=f2, anchor="lm", fill=(255, 255, 255, 255)); x += w + track
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); a = im.split()[3].filter(ImageFilter.GaussianBlur(10))
    sh.putalpha(a.point(lambda v: int(v * 0.45))); sh2 = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh2.paste(sh, (0, 6))
    im = Image.alpha_composite(sh2, im); k = T.CFG["label_scale"]
    _cache[i] = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS); return _cache[i]


GOAL_FRAMES = 92
GOAL_X, GOAL_Y = T.CFG.get("goal_x", 262), T.CFG.get("goal_y", 1560)       # tip of the arrow: just above the cup in the wide shot


def _shadow(im, blur=8, k=0.5):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.putalpha(im.split()[3].filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * k)))
    sh2 = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh2.paste(sh, (0, 5)); return Image.alpha_composite(sh2, im)


def _spaced(d, text, font, cx, y, track, fill):
    ws = [d.textlength(ch, font=font) for ch in text]; x = cx - (sum(ws) + track * (len(text) - 1)) / 2
    for ch, w in zip(text, ws):
        d.text((x, y), ch, font=font, anchor="lm", fill=fill); x += w + track


def question():
    """The question of the video, small and gold under the label, all the time: what the ball is trying to do."""
    if "q" not in _cache:
        im = Image.new("RGBA", (620, 70), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        _spaced(d, T.CFG.get("question", "CAN IT LAND IN THE GOLD?"), _font("Cinzel.ttf", 30, 600), 310, 35, 5, (255, 214, 130, 255)); _cache["q"] = _shadow(im, 6, 0.6)
    return _cache["q"]


def goal():
    if "g" not in _cache:
        im = Image.new("RGBA", (300, 190), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        _spaced(d, "GOAL", _font("Cinzel.ttf", 54, 700), 150, 45, 12, (255, 255, 255, 255))
        d.polygon([(150, 172), (104, 104), (196, 104)], fill=(255, 214, 130, 255)); _cache["g"] = _shadow(im)
    return _cache["g"]


def compose(frame, f):
    i, k = T.round_at(f); lab = label(i)
    t = k / T.FPS
    if t < 0.30 and i > 0:                         # the first label is there from frame 1
        u = t / 0.30; s = 1 - 0.12 * (1 - u) ** 3; alpha = min(1.0, u * 2.2)       # gentle fade and settle
        lab = lab.resize((max(2, int(lab.width * s)), max(2, int(lab.height * s))), Image.BICUBIC)
        if alpha < 1: lab.putalpha(lab.split()[3].point(lambda v: int(v * alpha)))
    frame.paste(lab, (CX - lab.width // 2, CY - lab.height // 2), lab)
    q = question(); frame.paste(q, (CX - q.width // 2, CY + int(205 * T.CFG["label_scale"]) - q.height // 2), q)
    if i == 0 and f <= GOAL_FRAMES:                # first second and a half: an arrow shows where the ball has to end up
        u = f / T.FPS; a = min(1.0, u / 0.15, (GOAL_FRAMES / T.FPS - u) / 0.25); g = goal()
        if a < 1: g = g.copy(); g.putalpha(g.split()[3].point(lambda v: int(v * max(a, 0))))
        frame.paste(g, (GOAL_X - g.width // 2, GOAL_Y - g.height + int(14 * math.sin(u * 2 * math.pi * 2.2))), g)
    return frame


def main():
    frames, wav, out = sys.argv[1:4]
    if "--only" in sys.argv:
        j = sys.argv.index("--only"); os.makedirs(sys.argv[j + 2], exist_ok=True)
        for f in [int(x) for x in sys.argv[j + 1].split(",")]:
            im = Image.open(os.path.join(frames, f"f{f:05d}.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)
            compose(im, f).save(os.path.join(sys.argv[j + 2], f"p{f:05d}.jpg"), quality=92)
        return
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(T.FPS), "-i", "-", "-i", wav,
           "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE); last = None; missing = 0
    for f in range(1, T.FRAMES + 1):
        path = os.path.join(frames, f"f{f:05d}.jpg")
        if os.path.exists(path):
            im = Image.open(path).convert("RGB")
            if im.size != (W, H): im = im.resize((W, H), Image.LANCZOS)
            last = im
        else:
            missing += 1; im = last.copy() if last else Image.new("RGB", (W, H))
        p.stdin.write(compose(im.copy(), f).tobytes())
    p.stdin.close(); p.wait(); print("frames", T.FRAMES, "missing", missing)


if __name__ == "__main__":
    main()
