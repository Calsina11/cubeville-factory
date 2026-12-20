"""Turn story + narration timeline into a list of renderable shots (with frame counts)."""
import copy, random, re

import json as _json, os as _os
try:
    FPS = int(_json.load(open(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "config.json"))).get("fps", 24))
except Exception:
    FPS = 24
LEAD_FRAMES = 2  # picture cuts this many frames before the first word of each new line
MAX_SHOT = 2.4   # seconds; longer segments get split into extra angles (fast cutting like the trend)

ALT_CAM = {"closeup": "medium", "medium": "closeup", "full": "closeup", "wide": "medium", "low": "closeup",
           "crowd": "closeup", "ots": "crowd", "top": "medium", "profile": "closeup", "high": "medium", "dutch": "closeup"}
MOVES = ["push", "pull", "left", "right", "orbit", "push", "crane"]
TRAVEL = ("walk", "run", "sneak", "swim")
DIVE_SETS = ("city", "street", "park", "tower")
# 17-dic (backlog 16-dic, clock/seesaw): a story built on its own world set opens IN that world, never on the generic city.
# The dive lands in the set's plaza; any other first spot (far, the gears, a roof...) gets the punch-in instead.
WORLD_DIVE = {"seesaw": ("low",), "road": ("one",), "bridge": ("gate", "other"), "hill": ("foot", "chair", "hay"),
              "clock": ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")}      # outdoor town sets where landing in the main square still shows the place of the rule


def plan_shots(story, timeline, seed=0):
    rnd = random.Random(seed)
    shots = []
    for seg in timeline:
        line = story["lines"][seg["i"]]
        dur = seg["end"] - seg["start"]
        specs = [copy.deepcopy(s) for s in line.get("shots", [])] or [{"set": "street", "camera": "medium"}]
        # split long segments into more angles
        extra = 0
        while dur / len(specs) > MAX_SHOT:
            base = copy.deepcopy(specs[-1] if len(specs) % 2 else specs[0])
            crowd_n = int((base.get("crowd") or {}).get("count", 0) or 0)
            alt = ALT_CAM.get(base.get("camera", "medium"), "medium")
            # 1st extra angle: the classic alternate; later ones: a reaction shot of the crowd (if there is one), a low hero angle, a full shot
            seq = [alt, "crowd" if crowd_n >= 3 else "low", rnd.choice(("profile", "high", "dutch")), "full" if alt != "full" else "medium"]
            if base.get("with"): seq = ["profile" if base.get("camera") != "profile" and base.get("set") != "stage" else "low", "low", "full"]; base["with_in"] = False   # same people, new angle: no second pop-in
            base["camera"] = seq[extra % len(seq)]; extra += 1
            base["move"] = rnd.choice(MOVES)
            # 17-dic (CG Boost, "disconnected camera moves"): two sideways moves in a row keep the same screen direction,
            # so the slide reads as one continuous move through the cut instead of a bounce
            if base["move"] in ("left", "right") and specs[-1].get("move") in ("left", "right"): base["move"] = specs[-1]["move"]
            specs.append(base)
        # 18-dic (Ramdam 15-dic / NewEngen: "show the relaxed norm, then CUT on 'except me'"): a line with "except" after its
        # first words gets its picture cut exactly on that word -- the town first (crowd / wide), the hero from "except" on
        exc = _except_cut(seg, specs) if not seg.get("silence") and _os.environ.get("CV_EXCEPT_CUT", "1") != "0" else None
        if "except" in str(line.get("text", "")).lower():
            print(f"[plan] except-cut line {seg['i']}: {exc} (seg {seg['start']}-{seg['end']}, words {[(w.get('w'), w.get('start')) for w in seg.get('words', [])][:6]}, {len(specs)} shots)", flush=True)
        if exc is not None and len(specs) == 1 and seg["i"] > 0:      # never on line 1: the opening hook owns shot 1
            a_ = copy.deepcopy(specs[0]); crowd_n = int((a_.get("crowd") or {}).get("count", 0) or 0)
            # 18-dic 10h (backlog): "Everybody…" with 4 townsfolk showed ONE neighbour in the crowd shot. The town half of the
            # cut must read as EVERYBODY: >= EXC_CROWD extras doing the line's crowd action (or a happy idle), crowd framing.
            if _os.environ.get("CV_EXCEPT_CROWD", "1") != "0":
                c_ = a_.setdefault("crowd", {}); c_["count"] = max(crowd_n, EXC_CROWD)
                c_.setdefault("action", "idle"); c_.setdefault("expr", "happy"); crowd_n = c_["count"]
            a_["camera"] = "crowd" if crowd_n >= 3 else "wide"; a_["move"] = rnd.choice(("left", "right", "pull"))
            h_ = a_.get("hero") or {}; h_.pop("action2", None); h_.pop("expr2", None)
            if h_ and h_.get("action") not in TRAVEL + ("sit", "study", "sleep", "swim"): h_["action"] = "idle"      # the gesture lands on "except me"
            if not specs[0].get("with") or specs[0].get("camera") in ("wide", "crowd", "far", "top"): specs[0]["camera"] = "closeup"
            specs[0]["move"] = "push"; specs[0]["_exc"] = True
            if specs[0].get("with"): specs[0]["with_in"] = False      # the companions already popped in on the town shot
            specs.insert(0, a_)
        # order: keep the writer's shots first, extra angles interleaved
        n = len(specs); t = seg["start"]
        cuts = [seg["start"] + dur * k / n for k in range(n + 1)]
        if exc is not None and n >= 2:      # move the internal cut nearest to "except" onto it (2 frames early, like line cuts)
            j_ = min(range(1, n), key=lambda q: abs(cuts[q] - exc))
            lo_ = cuts[j_ - 1] + 0.36; hi_ = cuts[j_ + 1] - 0.38
            if lo_ <= exc <= hi_: cuts[j_] = exc
        for k, s in enumerate(specs):
            d = cuts[k + 1] - cuts[k]
            s.setdefault("time", "day"); s.setdefault("move", "push")
            s["festive"] = s.get("festive", story.get("festive", False))
            s["seed"] = rnd.randint(0, 10_000)
            s["set_seed"] = hash((story.get("id", ""), s.get("set"))) % 997  # same set looks identical within a story
            s["start"] = round(t, 3); s["dur"] = round(d, 3)
            # narrator mouth: word timings that fall inside this shot, relative to its start (the engine flaps the mouth on them)
            if not seg.get("silence"):
                s["speech"] = [[round(max(w["start"], t) - t, 3), round(min(w.get("end", w["start"] + 0.25), t + d) - t, 3)]
                               for w in seg.get("words", []) if w["start"] < t + d and w.get("end", w["start"] + 0.25) > t]
            if k > 0 and not s.pop("_exc", False):   # extra angle of the same line: do not replay one-shot gestures or the second action
                h = s.get("hero") or {}
                if h.get("action2"): h["action"] = h.pop("action2")
                if h.get("expr2"): h["expr"] = h.pop("expr2")
                same = (specs[k - 1].get("hero") or {}).get("action") == h.get("action") and specs[k - 1].get("set") == s.get("set")
                s["act_t"] = round(specs[k - 1].get("act_t", 0.0) + specs[k - 1]["dur"], 3) if same else 0.0
            acts = [(x.get("hero") or {}).get("action") for x in specs]
            if n > 1 and acts[0] in TRAVEL and len(set(acts)) == 1 and len({x.get("set") for x in specs}) == 1:
                s["part"] = [k, n]      # one continuous walk / run filmed from n angles: each shot covers its slice of the path
            s["_line"] = seg["i"]; s["_sil"] = bool(seg.get("silence"))
            fl = s.get("float")
            if isinstance(fl, dict):      # gravity off (engine/gravity.py): the lift-off happens ONCE, on its word; a climb is shared by the angles
                lo = fl.get("liftoff")
                if lo is not None:
                    if isinstance(lo, str):
                        key = re.sub(r"[^A-Z0-9]", "", lo.upper())
                        lo_abs = next((w["start"] for w in seg.get("words", []) if re.sub(r"[^A-Z0-9]", "", str(w.get("w", "")).upper()).startswith(key)), seg["start"] + dur * 0.5)
                    else: lo_abs = seg["start"] + float(lo)
                    fl["liftoff"] = round(lo_abs - t, 3)      # seconds from this shot's start (negative = already in the air)
                for who in ("hero", "with", "crowd"):
                    hc = fl.get(who)
                    if isinstance(hc, dict) and hc.get("rise") and n > 1:
                        a_, b_ = hc["rise"]; hc["rise"] = [round(a_ + (b_ - a_) * k / n, 2), round(a_ + (b_ - a_) * (k + 1) / n, 2)]
            shots.append(s); t += d
    # hook: never open on a slow wide establishing shot (retention cliff); vary the opening look every story
    # variety: the writer tends to repeat medium/closeup; never let three shots in a row share the same framing
    for j in range(2, len(shots)):
        if shots[j].get("camera") == shots[j - 1].get("camera") == shots[j - 2].get("camera") and not shots[j].get("with") \
                and (shots[j].get("hero") or {}).get("action") not in TRAVEL + ("swim", "sleep", "pushup"):
            shots[j]["camera"] = rnd.choice([c for c in ("profile", "high", "dutch", "low", "full") if c != shots[j]["camera"]])
    opening = "punch"
    if shots:
        opening = rnd.choice(("dive", "dive", "dive", "punch", "punch", "walk"))
        if _os.environ.get("CV_OPENING") in ("dive", "punch", "walk"): opening = _os.environ["CV_OPENING"]      # tests
        h0 = shots[0].get("hero") or {}
        if h0.get("action") in ("sit", "study", "sleep", "swim", "pushup") or shots[0].get("with"): opening = "punch"
        if shots[0].get("set") == "tower": opening = "dive"; shots[0].pop("with", None)      # the one-building town is always introduced from the sky
        w0 = WORLD_DIVE.get(shots[0].get("set"))
        if w0 is not None and opening == "dive" and shots[0].get("spot", w0[0]) not in w0: opening = "punch"
        if story.get("opening") in ("keep", "hold"): opening = "keep"      # the script's own first shot IS the hook (climax in frame 0)
    split = False
    world = shots and shots[0].get("set") in WORLD_DIVE
    if shots and opening == "dive" and shots[0].get("set") not in DIVE_SETS and not world:
        # 15-dic: the rule happens somewhere else (office, kitchen...): the dive over the town must not replace the place that
        # SHOWS the rule. Dive for ~1.6 s, then cut to the writer's own set for the rest of line 1 (or no dive if no room).
        same_line = len(shots) > 1 and shots[1].get("_line") == shots[0].get("_line")
        if same_line: split = True
        elif shots[0]["dur"] >= 2.0:
            orig = shots[0]; dd = round(min(1.6, orig["dur"] - 0.6), 3)
            dv = copy.deepcopy(orig); dv["dur"] = dd
            dv["speech"] = [[a, min(b, dd)] for a, b in orig.get("speech", []) if a < dd]
            orig["speech"] = [[round(max(0.0, a - dd), 3), round(b - dd, 3)] for a, b in orig.get("speech", []) if b > dd]
            orig["start"] = round(orig["start"] + dd, 3); orig["dur"] = round(orig["dur"] - dd, 3)
            orig["camera"] = rnd.choice(("closeup", "medium", "low")); orig["move"] = "push"; orig["with_in"] = False
            shots.insert(0, dv); split = True
        else: opening = "punch"
        h0 = shots[0].get("hero") or {}
    if shots and opening == "dive":
        # fly in from the sky over the whole town and land on the narrator in the main square
        s0 = shots[0]
        town = s0.get("set") if (s0.get("set") == "tower" or world) else "city"
        s0["set"] = town; s0["time"] = s0.get("time") if s0.get("time") in ("day", "sunset", "night") else "day"
        s0["camera"] = rnd.choice(("medium", "medium", "low", "full")); s0["move"] = "dive"
        if h0.get("action") in TRAVEL: h0["action"] = "talk"
        c0 = s0.setdefault("crowd", {}); c0["count"] = max(6, int(c0.get("count", 0) or 0)); c0.setdefault("action", "idle"); c0.setdefault("expr", "happy")
        s0.pop("whip_in", None)
        k = 1
        while not split and k < len(shots) and shots[k].get("_line") == s0.get("_line") and shots[k].get("set") != town:      # the rest of line 1 stays in the square
            shots[k]["set"] = town; shots[k]["time"] = s0["time"]; k += 1
    elif shots and opening == "walk":
        # the narrator walks up to the camera through the place while he states the rule
        s0 = shots[0]; s0["camera"] = rnd.choice(("medium", "profile", "full")); s0["move"] = "pull"
        if not s0.get("with"): s0["hero"] = dict(h0, action="walk"); s0["hero"].pop("action2", None)
        s0["hook"] = True
    elif shots and opening == "keep":
        shots[0]["hook"] = True
        if story.get("opening") == "hold":      # 18-dic (Bernat): frame 0 already IS the instant before the climax -> it must read with
            shots[0]["hook_k"] = 0.1            # no sound and no motion: a small punch-in instead of starting 55 % further away, no pop
    elif shots:
        intro = rnd.choice([("closeup", "push"), ("closeup", "orbit"), ("low", "push"), ("low", "orbit"),
                            ("medium", "left"), ("medium", "right"), ("top", "pull"), ("closeup", "shake")])
        shots[0]["camera"], shots[0]["move"] = intro
        if intro[0] == "top": shots[0]["camera"] = "top"
        if (shots[0].get("hero") or {}).get("action") in TRAVEL: shots[0]["camera"] = "medium"
        shots[0]["hook"] = True     # engine: fast punch-in + character pop on the very first frames
    if shots: shots[0]["opening"] = opening
    _loop_outro(story, shots, opening)
    # whip-pan transitions on a few line changes (not into the hook, not around a dramatic silence, never the final
    # punchline, which lands harder on a clean cut). Same direction on both sides of the cut -> one continuous swish.
    whips = [j for j in range(2, len(shots) - 1) if shots[j]["_line"] != shots[j - 1]["_line"]
             and not (shots[j]["_sil"] or shots[j - 1]["_sil"]) and min(shots[j]["dur"], shots[j - 1]["dur"]) >= 0.6]
    rnd.shuffle(whips); used = []
    for j in whips:
        if len(used) >= max(1, min(3, len(shots) // 9)): break
        if any(abs(j - u) < 4 for u in used): continue
        d = rnd.choice((-1, 1))
        # 17-dic: 1 of every 3 whips is a vertical whip-tilt (more variety; up when the next shot opens wide/high, down
        # otherwise). Never with a top-down camera (no 'up' to tilt to). CV_WHIP_TILT=0 off, =1 every whip (ci-test).
        wt = _os.environ.get("CV_WHIP_TILT", "")
        if wt != "0" and "top" not in (shots[j - 1].get("camera"), shots[j].get("camera")) and (wt == "1" or rnd.random() < 0.34):
            d = 2 if shots[j].get("camera") in ("wide", "high") else rnd.choice((2, -2))
        shots[j - 1]["whip_out"] = d; shots[j]["whip_in"] = d; used.append(j)
    # zoom-through transitions (14-dic): 1-2 other line changes get a punch-in zoom with radial blur through the cut
    # (assemble.py, render cost 0). Never next to a whip, the hook, a silence or the final punchline.
    zooms = [j for j in range(3, len(shots) - 2) if shots[j]["_line"] != shots[j - 1]["_line"]
             and not (shots[j]["_sil"] or shots[j - 1]["_sil"]) and min(shots[j]["dur"], shots[j - 1]["dur"]) >= 0.7
             and all(abs(j - u) >= 3 for u in used)]
    rnd.shuffle(zooms); zused = []
    for j in zooms:
        if len(zused) >= max(1, min(2, len(shots) // 14)): break
        if any(abs(j - u) < 5 for u in zused): continue
        shots[j - 1]["zoom_out"] = 1; shots[j]["zoom_in"] = 1; zused.append(j)
    # 15-dic: cut to the next line's picture 2 frames BEFORE its first word (atlabs breakdown of an "In this town" short:
    # cuts sit 0.06 s ahead of the word). The image leads the voice, so the change reads as motivated and snappy instead of
    # late. The time comes out of the pause at the end of the previous line, so total length and lip-sync are unchanged.
    lead = round(LEAD_FRAMES / FPS, 3)
    for j in range(1, len(shots)):
        a, b = shots[j - 1], shots[j]
        if a["_line"] == b["_line"] or a["_sil"] or b["_sil"] or a["dur"] < 0.6: continue
        a["dur"] = round(a["dur"] - lead, 3); b["dur"] = round(b["dur"] + lead, 3); b["start"] = round(b["start"] - lead, 3)
        if a.get("speech"): a["speech"] = [[s0, min(s1, a["dur"])] for s0, s1 in a["speech"] if s0 < a["dur"]]
        if b.get("speech"): b["speech"] = [[round(s0 + lead, 3), round(s1 + lead, 3)] for s0, s1 in b["speech"]]
        b["lead"] = lead
    _vertigo(story, shots)
    for s in shots: s.pop("_line", None); s.pop("_sil", None)
    # the narrator wears a different outfit in every story
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
    cn = ((story.get("cast") or {}).get("narrator") or {}).get("look")      # a hand-written script may dress the narrator itself: same outfit as hero AND as companion
    hl = story.get("narrator_look") if isinstance(story.get("narrator_look"), dict) else (dict(cn) if isinstance(cn, dict) and cn.get("shirt") else _hero_look(seed))      # a sequel keeps the narrator's outfit
    for s in shots: s["hero_look"] = hl; s["hero_seed"] = seed % 97 + 1
    # frames: accumulate rounding so total matches the audio exactly
    acc = 0.0; prev = 0
    for i, s in enumerate(shots):
        acc += s["dur"]; f = round(acc * FPS)
        s["frames"] = max(2, f - prev); prev = f
        s["id"] = f"s{i:03d}"; s["fps"] = FPS
    return shots


def _vertigo(story, shots):
    """18-dic (hemeroteca render_techniques: dolly zoom, Digital Production 13-nov-2026). ONE shot per video gets the
    'vertigo' move (camera.py: dolly in + lens out, the face holds its size while the town stretches behind it): the
    reveal. Candidates sit in the second half, before the final shot (that one owns the loop outro), are a face framing
    (closeup / medium / low; no whip into it) of a hero standing still for >= 0.7 s. Preference: a short reaction line (<= 4 words, the
    writer's REACTION BEAT), then the climax (second-to-last line), then the latest. CV_VERTIGO=0 off."""
    if _os.environ.get("CV_VERTIGO", "1") == "0" or len(shots) < 6: return
    lines = story.get("lines", []); last_l = max(s["_line"] for s in shots)
    def ok(j):
        s = shots[j]; h = s.get("hero") or {}
        return (s.get("camera") in ("closeup", "medium", "low") and s["dur"] >= 0.7 and not s["_sil"] and not s.get("hook")
                and not s.get("outro") and not s.get("whip_in") and not s.get("zoom_in") and not s.get("zoom_out") and "giant" not in (s.get("fx") or [])
                and h.get("action") not in TRAVEL + ("swim", "sleep", "pushup", "jump", "dance", "fall", "spin"))
    cands = [j for j in range(max(1, int(len(shots) * 0.45)), len(shots) - 1) if ok(j)]
    if not cands: print("[plan] vertigo: no candidate", flush=True); return
    def score(j):
        li = shots[j]["_line"]; txt = str((lines[li] if li < len(lines) else {}).get("text", ""))
        first = j == 0 or shots[j - 1]["_line"] != li
        # ci-test 50252628099: a 'low' angle has mostly sky behind the head -> the stretch barely shows; closeup / medium
        # keep the set's walls and houses in frame
        return ((len(txt.split()) <= 4 and li > 0) * 3 + (li == last_l - 1) * 2 + first * 1 + (shots[j].get("camera") != "low") * 1.5
                + shots[j]["dur"] * 0.5 + j / len(shots))
    j = max(cands, key=score); shots[j]["move"] = "vertigo"; shots[j]["vertigo"] = True
    print(f"[plan] vertigo on shot {j} (line {shots[j]['_line']}, {shots[j].get('camera')}, {shots[j]['dur']} s)", flush=True)


EXC_CROWD = 8      # extras on the town side of the 'except' cut


def _except_cut(seg, specs):
    """Time (s, timeline) to cut on the word "except" of this line, LEAD_FRAMES early, or None. Only when "except" is not the
    line's first word (else the line already cuts there) and the town gets >= 0.36 s, the hero >= 0.38 s (ci 50222799386: "Everybody..." lasted 0.5 s)."""
    import re as _re
    ws = seg.get("words") or []
    for i, w in enumerate(ws):
        if _re.sub(r"[^a-z]", "", str(w.get("w", "")).lower()) == "except" and i >= 1:
            t = max(w["start"] - LEAD_FRAMES / FPS, seg["start"] + 0.36)      # ci 50238737792: "Everybody..." = 0.46 s, cut at 0.39 s
            if w["start"] - seg["start"] >= 0.36 and seg["end"] - t >= 0.38: return round(t, 3)      # "except me" is short: a 12-frame punch
            return None
    return None


def _words(t):
    import re
    return set(w for w in re.findall(r"[a-z']+", (t or "").lower()) if len(w) > 2 and w not in ("the", "and", "this", "town", "everybody", "everyone"))


def _loop_outro(story, shots, opening):
    """17-dic (backlog 'bucle'; hemeroteca CapCut/Quarantine Zone: last frame = first frame -> the replay starts unnoticed).
    The last shot ends on the first frame's look: a dive-opened story flies back up into the sky ("rise"), a punch-in one plays
    the punch-in backwards ("back"). Only when it does not steal the punchline's picture:
      - echo: its last spoken line repeats the first one -> the last shot moves to the first shot's
        place (set/spot/time/crowd), keeping the hero's acting and companions of the punchline;
      - same place: the last shot is already where the video started (same set and spot)."""
    if len(shots) < 6 or _os.environ.get("CV_LOOP") == "0": return
    lines = [l for l in story.get("lines", []) if (l.get("text") or "").strip() and not l.get("silence")]
    if len(lines) < 4: return
    a, b = _words(lines[0]["text"]), _words(lines[-1]["text"])
    echo = bool(a) and len(a & b) / max(1, len(a | b)) >= 0.4      # the LAST line itself repeats line 1 (a 'loop' story whose
    # echo is the second-to-last line and ends on another punchline picture keeps that picture: ci-test 49934805514)
    first = shots[0]
    # 17-dic: a long last line is split into 2+ angles (MAX_SHOT) and its last angle is often < 1.5 s, which silently
    # dropped the loop (ci-test 49953402151: echo at the end, but no pull-back). Fold the last angle into the line's
    # previous shot, so the loop shot holds the whole final line.
    while (len(shots) > 2 and shots[-1].get("dur", 0) < 1.5 and shots[-2].get("_line") == shots[-1].get("_line")
           and not shots[-1].get("_sil") and len(shots) > 6):
        b = shots.pop(); a = shots[-1]
        if b.get("speech"): a["speech"] = (a.get("speech") or []) + [[round(s0 + a["dur"], 3), round(s1 + a["dur"], 3)] for s0, s1 in b["speech"]]
        a["dur"] = round(a["dur"] + b["dur"], 3)
    last = shots[-1]
    if last.get("dur", 0) < 1.5 or last.get("whip_in") or last.get("zoom_in"): return
    same = last.get("set") == first.get("set") and last.get("spot") == first.get("spot")
    if not (echo or same): return
    if echo and not same:
        if first.get("spot") == "far" or last.get("spot") == "far": return      # empty establishing shots never take the punchline
        for k in ("set", "spot", "time", "fog", "lit", "sun", "tilt", "setopt"):
            if k in first: last[k] = first[k]
            else: last.pop(k, None)
        last["set_seed"] = first.get("set_seed", last.get("set_seed"))
        if not last.get("with") and first.get("crowd"): last["crowd"] = copy.deepcopy(first["crowd"])
    if opening == "dive":
        last["outro"] = "rise"; last["camera"] = first.get("camera", "medium") if first.get("camera") in ("medium", "low", "full") else "medium"
        last["move"] = "push"
        h = last.get("hero") or {}
        if h.get("action") in TRAVEL: h["action"] = "talk"
    else:
        last["outro"] = "back"
        if echo and last.get("spot") != "far" and first.get("camera") in ("closeup", "low", "medium", "top"): last["camera"] = first["camera"]
    last["loop"] = "echo" if echo else "same"


def _hero_look(seed):
    rnd = random.Random(seed * 7 + 3)
    shirts = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#F4A7C0", "#3FB6A8", "#FF8C3A", "#C8323C", "#2E2E3A", "#FFFFFF"]
    shirt = rnd.choice(shirts); accent = rnd.choice([c for c in shirts if c != shirt])
    pk = rnd.choice([None, "stripes", "dots", "stars", "checker"])
    return dict(skin=rnd.choice(["#F6C27E", "#E9B07A", "#C98B5A", "#8D5A3B", "#FAD4A6", "#B87A4B"]), shirt=shirt,
                pants=rnd.choice(["#2F4A7A", "#3A3A48", "#5A3A1E", "#2E2E3A", "#4A6FA5", "#6B6B6B"]), hat=rnd.choice(shirts),
                hat_style=rnd.choice(["beanie", "cap", "hair", "hair", "none"]),
                hair=rnd.choice(["#2B1B12", "#5A3A1E", "#E0B43A", "#1E1E22", "#B5541E"]),
                pattern=[pk, shirt, accent] if pk else None, logo=False)


def shard(shots, k, n):
    """Greedy balance shots over n workers by frame count; returns shots for worker k."""
    loads = [0] * n; owner = {}
    for s in sorted(shots, key=lambda s: -s["frames"]):
        w = loads.index(min(loads)); loads[w] += s["frames"] + 60; owner[s["id"]] = w
    return [s for s in shots if owner[s["id"]] == k]
