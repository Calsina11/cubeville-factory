"""Assembles the RAINBOW loop: exactly timeline.FRAMES rendered frames + the sound, both the same length, so the file loops clean.
No label: nothing on screen changes at the cut.

    python experiments/asmr_hoops/post.py FRAMES_DIR SOUND.wav OUT.mp4 [--loops 3]
"""
import os, sys, subprocess
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

W, H = 1080, 1920


def main():
    frames, wav, out = sys.argv[1:4]
    loops = int(sys.argv[sys.argv.index("--loops") + 1]) if "--loops" in sys.argv else 1      # several loops in a row: only to check the cut
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(T.FPS), "-i", "-", "-stream_loop", str(loops - 1), "-i", wav,
           "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", "%.6f" % (loops * T.DURATION), "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE); last = None; missing = 0
    for _ in range(loops):
        for f in range(1, T.FRAMES + 1):
            path = os.path.join(frames, f"f{f:05d}.jpg")
            if os.path.exists(path):
                im = Image.open(path).convert("RGB")
                if im.size != (W, H): im = im.resize((W, H), Image.LANCZOS)
                last = im
            else:
                missing += 1; im = last.copy() if last else Image.new("RGB", (W, H))
            p.stdin.write(im.tobytes())
    p.stdin.close(); p.wait(); print("frames", T.FRAMES, "missing", missing)


if __name__ == "__main__":
    main()
