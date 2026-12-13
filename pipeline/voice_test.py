"""A/B test of narrator voices on one story -> out/voice/<name>.mp3"""
import os, sys, json, subprocess, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio
story = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
story["lines"] = story["lines"][:9]           # ~25 s sample
configs = [("A_kokoro_actual", "kokoro", None, "1.22"),
           ("B_gemini_Puck", "gemini", "Puck", "1.10"),
           ("C_gemini_Fenrir", "gemini", "Fenrir", "1.10"),
           ("D_gemini_Puck_sin_acelerar", "gemini", "Puck", "1.0")]
for name, backend, voice, speed in configs:
    if voice: audio.GEM_VOICE = voice
    audio.SPEEDUP = float(speed)
    wd = os.path.join(out, "_" + name)
    try:
        nar, tl, total = audio.narrate(story, wd, backend=backend)
        subprocess.run(["ffmpeg", "-y", "-i", nar, "-b:a", "128k", os.path.join(out, name + ".mp3")],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"[voice] {name}: {total:.1f}s ok")
    except Exception as e:
        print(f"[voice] {name}: FAILED {e}")
    shutil.rmtree(wd, ignore_errors=True)
