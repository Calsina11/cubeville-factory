"""A/B test of narrator voices on one full story -> out/voice/<name>.mp3 (+ timeline check)"""
import os, sys, json, subprocess, shutil, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio
story = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
configs = [("E_gemini_Puck_completa", "Puck", "1.10"),
           ("F_gemini_Fenrir_completa", "Fenrir", "1.10")]
for n, (name, voice, speed) in enumerate(configs):
    if n: time.sleep(30)
    audio.GEM_VOICE = voice; audio.GEM_SPEED = float(speed)
    wd = os.path.join(out, "_" + name)
    try:
        nar, tl, total = audio.narrate(story, wd, backend="gemini")
        subprocess.run(["ffmpeg", "-y", "-i", nar, "-b:a", "128k", os.path.join(out, name + ".mp3")],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"[voice] {name}: {total:.1f}s ok")
        for seg in tl[:4]:
            print("   ", seg["start"], seg["speech_end"], " ".join(f"{w['w'] if isinstance(w, dict) and 'w' in w else w}" for w in seg["words"][:3]))
    except Exception as e:
        print(f"[voice] {name}: FAILED {e}")
    shutil.rmtree(wd, ignore_errors=True)
