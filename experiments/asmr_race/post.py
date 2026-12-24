"""Assembles the BALL RACE video: rendered frames + the title card at the top + sound.

    python experiments/asmr_race/post.py FRAMES_DIR SOUND.wav OUT.mp4 [--only 1,200,900 OUTDIR]
"""
import os, sys, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

W, H = 1080, 1920
COL = [(255, 196, 30), (150, 70, 235)]
_lab = []


def _font(name, size, weight):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    return f


def label():
    """Two coloured dots with VS between them and WHO WINS? underneath, on a soft dark plate."""
    if _lab: return _lab[0]
    im = Image.new("RGBA", (W, 330), (0, 0, 0, 0)); d = ImageDraw.Draw(im); cx = W // 2
    d.rounded_rectangle([cx - 330, 24, cx + 330, 296], 60, fill=(6, 30, 36, 170))
    f1 = _font("PlayfairDisplay.ttf", 92, 620); f2 = _font("Cinzel.ttf", 58, 600)
    for sg, c in ((-1, COL[0]), (1, COL[1])):
        x = cx + sg * 190; d.ellipse([x - 58, 110 - 58, x + 58, 110 + 58], fill=c + (255,), outline=(255, 255, 255, 255), width=5)
        d.ellipse([x - 30, 110 - 40, x - 6, 110 - 16], fill=(255, 255, 255, 120))
    d.text((cx, 104), "VS", font=f1, anchor="mm", fill=(255, 255, 255, 255))
    d.rectangle([cx - 150, 186, cx + 150, 188], fill=(255, 214, 130, 255))
    word = "WHO WINS?"; track = 12; ws = [d.textlength(ch, font=f2) for ch in word]; x = cx - (sum(ws) + track * (len(word) - 1)) / 2
    for ch, w in zip(word, ws):
        d.text((x, 240), ch, font=f2, anchor="lm", fill=(255, 255, 255, 255)); x += w + track
    _lab.append(im); return im


def compose(frame, f):
    lab = label(); y = 150; a = 1.0 - min(1.0, T.C["zoom"][f - 1] * 1.6)       # the card leaves when the camera closes in on the finish
    if a <= 0: return frame
    if a < 1: lab = lab.copy(); lab.putalpha(lab.split()[3].point(lambda v: int(v * a)))
    frame.paste(lab, (0, y), lab)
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
