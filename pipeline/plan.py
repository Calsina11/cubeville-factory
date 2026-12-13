"""Turn story + narration timeline into a list of renderable shots (with frame counts)."""
import copy, random

FPS = 24
MAX_SHOT = 2.4   # seconds; longer segments get split into extra angles (fast cutting like the trend)

ALT_CAM = {"closeup": "medium", "medium": "closeup", "full": "closeup", "wide": "medium", "low": "closeup",
           "crowd": "closeup", "ots": "crowd", "top": "medium"}
MOVES = ["push", "pull", "left", "right", "orbit", "push"]


def plan_shots(story, timeline, seed=0):
    rnd = random.Random(seed)
    shots = []
    for seg in timeline:
        line = story["lines"][seg["i"]]
        dur = seg["end"] - seg["start"]
        specs = [copy.deepcopy(s) for s in line.get("shots", [])] or [{"set": "street", "camera": "medium"}]
        # split long segments into more angles
        while dur / len(specs) > MAX_SHOT:
            base = copy.deepcopy(specs[-1] if len(specs) % 2 else specs[0])
            base["camera"] = ALT_CAM.get(base.get("camera", "medium"), "medium")
            base["move"] = rnd.choice(MOVES)
            specs.append(base)
        # order: keep the writer's shots first, extra angles interleaved
        n = len(specs); t = seg["start"]
        for k, s in enumerate(specs):
            d = dur / n
            s.setdefault("time", "day"); s.setdefault("move", "push")
            s["festive"] = s.get("festive", story.get("festive", False))
            s["seed"] = rnd.randint(0, 10_000)
            s["set_seed"] = hash((story.get("id", ""), s.get("set"))) % 997  # same set looks identical within a story
            s["start"] = round(t, 3); s["dur"] = round(d, 3)
            shots.append(s); t += d
    # hook: never open on a wide establishing shot (retention cliff); start close and moving
    if shots and shots[0].get("camera") in ("wide", "full", "top", "crowd"):
        shots[0]["camera"] = "closeup" if shots[0].get("crowd", {}).get("count", 0) < 6 else "medium"
        shots[0]["move"] = "push"
    # frames: accumulate rounding so total matches the audio exactly
    acc = 0.0; prev = 0
    for i, s in enumerate(shots):
        acc += s["dur"]; f = round(acc * FPS)
        s["frames"] = max(2, f - prev); prev = f
        s["id"] = f"s{i:03d}"; s["fps"] = FPS
    return shots


def shard(shots, k, n):
    """Greedy balance shots over n workers by frame count; returns shots for worker k."""
    loads = [0] * n; owner = {}
    for s in sorted(shots, key=lambda s: -s["frames"]):
        w = loads.index(min(loads)); loads[w] += s["frames"] + 60; owner[s["id"]] = w
    return [s for s in shots if owner[s["id"]] == k]
