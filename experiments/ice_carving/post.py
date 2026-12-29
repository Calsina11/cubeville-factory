"""Assembles the ice-carving short: rendered frames + sound, upscaled to 1080x1920 with a little film grain.

    python experiments/ice_carving/post.py FRAMES_DIR SOUND.wav OUT.mp4
"""
import os, sys, subprocess, shutil, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timeline as T


def main(frames, wav, out):
    names = sorted(f for f in os.listdir(frames) if f.endswith('.jpg'))
    have = {int(n.split('.')[0]) for n in names}
    step = int(os.environ.get('STEP', 1))                       # previews rendered every STEP-th frame
    tmp = tempfile.mkdtemp(); last = None; k = 0
    for f in range(1, T.FRAMES + 1, step):                      # a missing frame repeats the previous one
        if f in have: last = os.path.join(frames, f"{f:05d}.jpg")
        if last is None: continue
        k += 1; os.symlink(os.path.abspath(last), os.path.join(tmp, f"{k:05d}.jpg"))
    print("frames", len(have), "of", T.FRAMES)
    vf = "scale=1080:1920:flags=lanczos,noise=alls=3:allf=t,eq=contrast=1.04:saturation=0.96,format=yuv420p"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(T.FPS / step), "-i", os.path.join(tmp, "%05d.jpg"), "-i", wav,
                    "-vf", vf, "-r", str(T.FPS), "-c:v", "libx264", "-crf", "19", "-maxrate", "14M", "-bufsize", "28M", "-preset", "slow", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    shutil.rmtree(tmp)


if __name__ == '__main__':
    main(*sys.argv[1:4])
