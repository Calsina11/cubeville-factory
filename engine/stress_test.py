"""Collision / camera stress test (no rendering):  python engine/stress_test.py [N=120] [SEED=0] [--jobs 2]
Builds N random shots across every set, action, camera and crowd size and runs the geometric audit on each.
Prints every interpenetration (character/character, character/scenery, camera inside things) and every shot whose
camera could not find a clean position. Exit code 1 if anything intersects. Run it after touching sets, actions,
footprints or the camera."""
import sys, os, json, random, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))


def random_spec(rnd, i):
    sys.path.insert(0, HERE)
    SETS = ["street", "bleachers", "classroom", "bedroom", "park", "gym", "stage", "shop", "kitchen", "supermarket", "beach", "snow", "bus", "pool", "office", "city", "cafe", "tower", "floor", "hospital"]
    ACTS = ["idle", "talk", "walk", "run", "jump", "cheer", "dance", "huss", "lift", "point", "clap", "shrug", "facepalm", "shock", "sit", "study", "sleep", "fall",
            "spin", "wave", "stare", "laugh", "phone", "nod", "no", "think", "cry", "scared", "bow", "eat", "drink", "stomp", "pushup", "sneak", "swim"]
    CROWD = ["idle", "talk", "cheer", "clap", "laugh", "stare", "shock", "dance", "jump", "wave", "sit", "phone", "cry", "point", "nod", "lift", "scared", "stomp"]
    CAMS = ["closeup", "medium", "full", "wide", "low", "crowd", "ots", "top", "profile", "high", "dutch"]
    MOVES = ["push", "pull", "left", "right", "orbit", "shake", "static", "crane", "dive"]
    PROPS = [None, None, "phone", "book", "trophy", "pizza", "coffee", "money", "gift", "ball", "burger", "crown", "sunglasses", "headphones", "balloon", "icecream", "rock", "cat", "dog", "cake", "letter", "box", "candycane", "basket", "fish", "sardine", "bigfish", "shark", "rod",
             "microphone", "sign", "bag", "controller", "flower", "umbrella", "flashlight", "broom"]
    only = [x for x in os.environ.get("CV_STRESS_SETS", "").split(",") if x]      # e.g. CV_STRESS_SETS=street,beach
    if only: SETS = only
    s = dict(set=SETS[i % len(SETS)], time=rnd.choice(["day", "sunset", "night", "indoor"]), frames=rnd.choice([30, 44, 58]), fps=rnd.choice([24, 30]), seed=rnd.randint(0, 9999),
             set_seed=rnd.randint(0, 996), id=f"t{i:03d}", start=rnd.uniform(0, 60), hook=rnd.random() < 0.1,
             hero=dict(action=rnd.choice(ACTS), expr="happy", prop=rnd.choice(PROPS)),
             crowd=dict(count=rnd.choice([0, 0, 2, 4, 6, 10, 14]), action=rnd.choice(CROWD), expr="happy", prop=rnd.choice(PROPS + [None] * 20), hats=rnd.choice(["random", "party"])),
             camera=rnd.choice(CAMS), move=rnd.choice(MOVES), fx=rnd.sample(["confetti", "snow", "hearts", "sweat", "exclaim", "sparkles", "music", "rain", "giant"], rnd.choice([0, 0, 1])))
    if s["set"] == "floor": s["level"] = rnd.randint(1, 8)
    if rnd.random() < 0.35: s["hero"]["wealth"] = rnd.randint(1, 8)
    if s["hero"].get("prop") and rnd.random() < 0.4: s["hero"]["prop_n"] = rnd.randint(2, 6)
    if rnd.random() < 0.2: s["hero"]["action2"] = rnd.choice(["cheer", "shock", "laugh", "point", "talk"])
    if rnd.random() < 0.3: s["hero"]["expr2"] = rnd.choice(["laugh", "shock", "smug", "cry"])
    if rnd.random() < 0.5: s["speech"] = [[round(k * 0.35, 2), round(k * 0.35 + 0.28, 2)] for k in range(rnd.randint(1, 6))]
    if rnd.random() < 0.25: n = rnd.choice([2, 3]); s["part"] = [rnd.randrange(n), n]; s["act_t"] = rnd.uniform(0, 3)
    if rnd.random() < 0.3: s["hero"]["look"] = {"shirt": "#F4A7C0", "pants": "#3A3A48", "hat_style": rnd.choice(["hair", "cap", "beanie", "party", "none"]), "pattern": None, "logo": False}
    if rnd.random() < 0.2: s["festive"] = True
    if rnd.random() < 0.15: s["crowd"]["look_at"] = "camera"
    if rnd.random() < 0.4:
        s["with"] = [dict(kind=rnd.choice(["person", "kid", "elder", "robot"]), action=rnd.choice(CROWD), expr="happy", prop=rnd.choice(PROPS),
                          look={"shirt": "#3A6FE8", "hat_style": rnd.choice(["hair", "tophat", "veil", "chef", "cap"])}) for _ in range(rnd.choice([1, 2]))]
        if rnd.random() < 0.3: s["with"][0] = dict(narrator=True, action="idle", expr="happy")
        if rnd.random() < float(os.environ.get("CV_STRESS_INTERACT", "0.35")): s["interact"] = rnd.choice(["highfive", "shake", "give", "sidehug"])
    if rnd.random() < float(os.environ.get("CV_STRESS_COND", "0.25")): s["hero"]["cond"] = rnd.choice(["wet", "dirty", "cold", "hurt", "sleepy", "chef", "doctor", "police", "firefighter", "teacher", "lifeguard", "astronaut"])
    for w in s.get("with") or []:
        if rnd.random() < float(os.environ.get("CV_STRESS_COND", "0.25")): w["cond"] = rnd.choice(["wet", "dirty", "cold", "hurt", "sleepy", "chef", "doctor", "police", "firefighter", "teacher", "lifeguard", "astronaut"])
    if rnd.random() < 0.25: s["hero"]["kind"] = rnd.choice(["kid", "elder", "robot"])
    return s


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 120
    seed = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 0
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 2
    rnd = random.Random(seed); tmp = tempfile.mkdtemp(prefix="cv_stress_")
    specs = [random_spec(rnd, i) for i in range(n)]
    procs = []; bad = 0; costly = 0; crashed = 0; walkers = [0, 0]
    def reap(p, s, d):
        nonlocal bad, costly, crashed
        out = p.communicate()[0]
        try: r = json.load(open(os.path.join(d, "audit.json")))
        except Exception:
            crashed += 1; print(f"CRASH {s['id']} {s['set']} hero={s['hero']} crowd={s['crowd']['action']}x{s['crowd']['count']} cam={s['camera']}\n{out[-900:]}"); return
        tag = f"{s['id']} {s['set']}/{r['info']['time']} hero={s['hero']['action']}{'+' + s['hero']['action2'] if s['hero'].get('action2') else ''}({s['hero'].get('prop')}) crowd={s['crowd']['action']}x{r['info']['crowd']}/{s['crowd']['count']} cam={r['info']['camera']}"
        if r["found"]: bad += 1; print("HIT ", tag, r["found"][:6])
        elif r["info"]["camera"][2] > 0: costly += 1; print("CAM ", tag)
        if r["info"]["notes"]: print("note", tag, r["info"]["notes"])
        walkers[0] += r["info"].get("walkers", 0) or 0; walkers[1] += 1 if r["info"].get("walkers") else 0
    for i, s in enumerate(specs):
        d = os.path.join(tmp, s["id"]); os.makedirs(d); p = os.path.join(d, "spec.json"); json.dump(s, open(p, "w"))
        procs.append((subprocess.Popen([sys.executable, os.path.join(HERE, "director.py"), p, d, "--audit"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True), s, d))
        if len(procs) >= jobs: reap(*procs.pop(0))
    for pr in procs: reap(*pr)
    print(f"[stress] {n} shots: {bad} with intersections, {costly} with a compromised camera, {crashed} crashed, {walkers[0]} passers-by in {walkers[1]} shots  (specs in {tmp})")
    sys.exit(1 if (bad or crashed) else 0)


if __name__ == "__main__":
    main()
