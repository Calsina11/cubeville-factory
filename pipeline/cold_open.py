#!/usr/bin/env python3
"""Cold open for a finished video (17-dic, "1k jail" study): puts ~1 s of its own craziest moment before frame 0, with
that moment's own sound, then cuts to the normal start ("show it in the first second, explain it later").
For videos without a narrator (ASMR levels: ball, press, guns...). Story videos use the flash-forward in assemble.py.

  python pipeline/cold_open.py in.mp4 out.mp4 --at 72.2 [--len 1.1] [--text "WAIT FOR THE .50 BMG"]
"""
import argparse, os, subprocess

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts", "LilitaOne-Regular.ttf")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--at", type=float, required=True, help="second where the craziest moment starts")
    ap.add_argument("--len", type=float, default=1.1, dest="n")
    ap.add_argument("--text", default="", help="optional big caption over the cold open")
    a = ap.parse_args()
    v = f"[0:v]trim={a.at}:{a.at + a.n},setpts=PTS-STARTPTS"
    if a.text:
        t = a.text.replace("\\", "").replace("'", "\u2019").replace(":", "\\:").replace("%", "\\%")
        v += (f",drawtext=fontfile='{FONT}':text='{t}':fontsize=h/22:fontcolor=white:borderw=h/240:bordercolor=black"
              f":x=(w-text_w)/2:y=h*0.80")
    fc = (f"{v}[cv];[0:a]atrim={a.at}:{a.at + a.n},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,afade=t=out:st={a.n - 0.05}:d=0.05[ca];"
          f"[0:a]afade=t=in:d=0.05[ma];[cv][ca][0:v][ma]concat=n=2:v=1:a=1[v][a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.src, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", a.dst], check=True)


if __name__ == "__main__":
    main()
