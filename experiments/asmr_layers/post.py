"""Assembles the LAYERS video: rendered frames + the label with the number of layers + sound.

    python experiments/asmr_layers/post.py FRAMES_DIR SOUND.wav OUT.mp4 [--only 1,200,900 OUTDIR]
"""
import os, sys, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

W, H = 1080, 1920
CX, CY = 285, 300            # centre of the label block: the empty upper left corner (the ball comes down the middle)
MAXW = 480
_cache = {}


def _font(name, size, weight):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    return f


def label(i):
    """RGBA image of the label of round i: the number in a serif, a hairline, LAYERS in spaced capitals."""
    if i in _cache: return _cache[i]
    num = T.ROUNDS[i]["name"]; word = "LAYER" if num == "1" else "LAYERS"
    im = Image.new("RGBA", (520, 440), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    size = 190
    while size > 60 and d.textlength(num, font=_font("PlayfairDisplay.ttf", size, 560)) > MAXW: size -= 4
    f1 = _font("PlayfairDisplay.ttf", size, 560); f2 = _font("Cinzel.ttf", 54, 500)
    d.text((260, 150), num, font=f1, anchor="mm", fill=(255, 255, 255, 255))
    y = 150 + int(size * 0.62)
    d.rectangle([260 - 110, y, 260 + 110, y + 2], fill=(255, 214, 130, 255))
    track = 24; ws = [d.textlength(ch, font=f2) for ch in word]; x = 260 - (sum(ws) + track * (len(word) - 1)) / 2
    for ch, w in zip(word, ws):
        d.text((x, y + 52), ch, font=f2, anchor="lm", fill=(255, 255, 255, 255)); x += w + track
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); a = im.split()[3].filter(ImageFilter.GaussianBlur(10))
    sh.putalpha(a.point(lambda v: int(v * 0.55))); sh2 = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh2.paste(sh, (0, 6))
    _cache[i] = Image.alpha_composite(sh2, im); return _cache[i]


def compose(frame, f):
    i, k = T.round_at(f); lab = label(i)
    t = k / T.FPS
    if t < 0.25 and i > 0:                         # the first label is there from frame 1
        u = t / 0.25; s = 1.18 - 0.18 * (1 - (1 - u) ** 3); alpha = min(1.0, u * 2.5)       # pops in a little larger and settles
        lab = lab.resize((max(2, int(lab.width * s)), max(2, int(lab.height * s))), Image.BICUBIC)
        if alpha < 1: lab.putalpha(lab.split()[3].point(lambda v: int(v * alpha)))
    frame.paste(lab, (CX - lab.width // 2, CY - lab.height // 2), lab)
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
