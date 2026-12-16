"""Run one story through the factory.

  python pipeline/run_story.py prepare STORY.json WORKDIR [--tts kokoro|espeak]
  python pipeline/run_story.py render  WORKDIR --shard K/N [--preview]
  python pipeline/run_story.py assemble WORKDIR OUT.mp4
  python pipeline/run_story.py all STORY.json WORKDIR OUT.mp4 [--preview] [--tts ...]
"""
import sys, os, json, subprocess, time, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _story_layout():
    """Per-story layout ("layout": split | full in the story json). It must be in the environment BEFORE captions / assemble /
    the director import their layout constants; every phase of one story runs in its own process."""
    try:
        p = sys.argv[2] if sys.argv[1] in ("prepare", "all") else os.path.join(sys.argv[2], "story.json")
        st = json.load(open(p)); lay = st.get("layout")
        if lay in ("split", "full") and not os.environ.get("CV_LAYOUT"): os.environ["CV_LAYOUT"] = lay
        if st.get("runner_style") and not os.environ.get("CV_RUNNER_STYLE"): os.environ["CV_RUNNER_STYLE"] = st["runner_style"]
    except Exception: pass


_story_layout()
from audio import narrate
from plan import plan_shots, shard
from captions import build_ass
from assemble import assemble

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRECTOR = os.path.join(ROOT, "engine", "director.py")


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def prepare(story_path, wd, tts="espeak"):
    story = json.load(open(story_path)); os.makedirs(wd, exist_ok=True)
    json.dump(story, open(os.path.join(wd, "story.json"), "w"), indent=1)
    nar, timeline, total = narrate(story, os.path.join(wd, "audio"), backend=tts)
    # GOLDEN RULE (Bernat): every video lasts 61-85 s, and notify.py never uploads one outside it. 16-dic: a story that lands
    # a little outside (55-61 s or 85-95 s) is re-narrated a bit slower/faster to land inside instead of being thrown away.
    if 55.0 <= total < 61.5 or 84.5 < total <= 95.0:
        import audio as _au
        f = total / (63.0 if total < 61.5 else 83.0)
        _au.SPEEDUP *= f; _au.GEM_SPEED *= f
        print(f"[prepare] narration {total:.1f}s is outside 61-85 s: re-narrating at x{f:.3f}", flush=True)
        try:
            nar, timeline, total = narrate(story, os.path.join(wd, "audio"), backend=tts)
        except Exception as e:
            print("[prepare] re-narration failed, keeping the first one:", e)
    import zlib
    shots = plan_shots(story, timeline, seed=zlib.crc32(story.get("id", "x").encode()) % 10_000)
    json.dump(shots, open(os.path.join(wd, "shots.json"), "w"), indent=1)
    build_ass(timeline, story, os.path.join(wd, "captions.ass"))
    print(f"[prepare] {len(story['lines'])} lines, {len(shots)} shots, {total:.1f}s, {sum(s['frames'] for s in shots)} frames")


def render(wd, k=0, n=1, preview=False):
    shots = json.load(open(os.path.join(wd, "shots.json")))
    mine = shard(shots, k, n)
    os.makedirs(os.path.join(wd, "renders"), exist_ok=True)
    print(f"[render] shard {k}/{n}: {len(mine)} shots, {sum(s['frames'] for s in mine)} frames on {cpu_model()}", flush=True)
    t_all = time.time(); f_all = 0
    for s in mine:
        out = os.path.join(wd, "renders", s["id"])
        if os.path.exists(out) and len([f for f in os.listdir(out) if f.endswith(".jpg")]) >= s["frames"]:
            continue
        p = os.path.join(wd, "renders", s["id"] + ".json"); json.dump(s, open(p, "w"))
        t = time.time()
        ok = False
        for attempt, prev in enumerate((preview, True)):  # 2nd attempt: lighter preview settings
            cmd = [sys.executable, DIRECTOR, p, out] + (["--preview"] if prev else [])
            try:
                r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   timeout=max(900, s["frames"] * 22))
                if r.returncode == 0: ok = True; break
                print(r.stdout[-2500:])
            except subprocess.TimeoutExpired:
                print(f"[render] {s['id']} timed out (attempt {attempt + 1})")
        if not ok:
            print(f"[render] {s['id']} FAILED - assemble will hold the neighbouring frames")
            continue
        print(f"[render] {s['id']} {s['set']}/{s.get('camera')} {s['frames']}f in {time.time() - t:.0f}s", flush=True)
        f_all += s["frames"]
    if f_all: print(f"[render] shard {k}/{n}: {(time.time() - t_all) / f_all:.2f} s/frame", flush=True)


def cpu_model():
    """Runner CPU (the same shots take 3.7 s/frame on one GitHub runner and 7.5 on another: log it to compare)."""
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"): return line.split(":", 1)[1].strip() + f" x{os.cpu_count()}"
    except Exception: pass
    return f"? x{os.cpu_count()}"


def do_assemble(wd, out):
    story = json.load(open(os.path.join(wd, "story.json")))
    shots = json.load(open(os.path.join(wd, "shots.json")))
    timeline = json.load(open(os.path.join(wd, "audio", "timeline.json")))
    try:      # rebuild the captions now that the renders exist: badges step aside from readable set signs (signs.json)
        build_ass(timeline, story, os.path.join(wd, "captions.ass"), shots=shots, renders_dir=os.path.join(wd, "renders"))
    except Exception as e:
        print("[assemble] captions rebuild skipped:", e)
    assemble(story, shots, timeline, os.path.join(wd, "audio", "narration.wav"), os.path.join(wd, "renders"),
             os.path.join(wd, "captions.ass"), out, wd, seed=zlib.crc32(story.get("id", "x").encode()) % 10_000)
    print("[assemble] ->", out)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "prepare":
        prepare(sys.argv[2], sys.argv[3], arg("--tts", "espeak"))
    elif cmd == "render":
        k, n = map(int, arg("--shard", "0/1").split("/"))
        render(sys.argv[2], k, n, "--preview" in sys.argv)
    elif cmd == "assemble":
        do_assemble(sys.argv[2], sys.argv[3])
    elif cmd == "all":
        prepare(sys.argv[2], sys.argv[3], arg("--tts", "espeak"))
        render(sys.argv[3], 0, 1, "--preview" in sys.argv)
        do_assemble(sys.argv[3], sys.argv[4])
