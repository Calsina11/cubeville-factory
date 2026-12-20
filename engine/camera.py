"""Camera work for Cubeville shots.

The 9:16 frame carries a headline on the top ~21% and captions around 66-73% of the height, so the subject's face is
framed at ~38-42% from the top. Every shot type is tried at several angles / heights / distances and the first candidate
that (a) stays inside the room, (b) is not inside or right next to anything and (c) has a clear line of sight to the
subject wins - the camera never looks through furniture, walls or bystanders.

Moves are eased (no linear starts/stops), travelling characters get a tracking camera, wide shots get a crane move and
the first shot of a video opens with a fast punch-in (the scroll-stopping hook).
"""
import bpy, math
from mathutils import Vector, Matrix

HEAD = 3.95        # head centre above the character root
ASPECT = 9 / 16


def _split():
    import os, json
    v = os.environ.get("CV_LAYOUT")
    if v: return v == "split"
    try: return json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json"))).get("layout") == "split"
    except Exception: return False


# Sensor (mm) that Blender's AUTO fit maps to each axis. Full 9:16: the 36 mm goes to the height. Split screen (720x640,
# story on the top half): the 36 mm goes to the WIDTH, so the same lens showed 1.78x more width, 0.89x the height and the
# characters came out tiny on the half screen (checked 15-dic: cafe medium / park full / city wide). SPLIT_ZOOM tightens
# each kind of shot back to a readable size; frame_h/min_d use the real sensor so the composition (head height, groups
# fitting the width) stays right.
SPLIT = _split()
SENS_V = 36.0 * 640 / 720 if SPLIT else 36.0
SENS_H = 36.0 if SPLIT else 36.0 * ASPECT
SPLIT_ZOOM = {"closeup": 1.1, "medium": 1.35, "full": 1.45, "low": 1.2, "top": 1.3, "profile": 1.35, "high": 1.4, "dutch": 1.3,
              "wide": 1.3, "crowd": 1.3, "ots": 1.25} if SPLIT else {}


def _ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def _back(x, s=1.6): x = max(0.0, min(1.0, x)) - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2


#        distance, lens, head position in frame (0 = top), f-stop, base height above root, azimuth spread
KINDS = {
    "closeup": (7.0, 32, 0.44, 2.0, 3.9, 0.42),
    "medium":  (9.2, 28, 0.44, 2.8, 3.3, 0.5),
    "full":    (13.5, 26, 0.46, 4.0, 3.0, 0.5),
    "low":     (5.8, 22, 0.38, 2.8, 0.9, 0.5),
    "top":     (7.5, 24, 0.50, 4.0, 11.0, 0.6),
    "profile": (10.0, 28, 0.44, 2.8, 3.3, 0.0),     # side view (the set is seen lengthwise)
    "high":    (13.0, 24, 0.52, 5.6, 9.5, 0.6),     # high three-quarter angle looking down: shows the floor and the people around
    "dutch":   (8.6, 26, 0.44, 2.8, 2.4, 0.5),      # tilted, slightly low: tension / comedy beats
}


def whip_frames(fps):
    """Frames each side of a whip-pan cut (~0.14 s). pipeline/assemble.py uses the same number for the smear."""
    return max(3, round(fps * 0.14))


def frame_h(dist, lens):
    return dist * SENS_V / lens


class Solver:
    def __init__(self, world, anchors, hero_xyz, crowd_pts):
        self.w = world; self.A = anchors; self.hero = hero_xyz; self.crowd = crowd_pts
        self.bounds = anchors.get("bounds")

    def clamp(self, p):
        if not self.bounds: return Vector((p.x, p.y, max(p.z, getattr(self, "floor", 0.0) + 0.7)))
        x0, x1, y0, y1, z1 = self.bounds
        return Vector((min(max(p.x, x0), x1), min(max(p.y, y0), y1), min(max(p.z, 0.7), z1)))

    def cost(self, p, targets, skip=("hero",), near=2.3):
        """0 = perfect. Penalises being outside the room, inside/near things, and blocked sight lines."""
        c = 0.0
        q = self.clamp(p)
        c += (q - p).length * 3.0
        if self.w.point_inside(p, 0.55): c += 10
        if p.z < getattr(self, "floor", 0.0) + 0.5: c += 10
        for (cx, cy, cz) in self.crowd:
            d = math.hypot(p.x - cx, p.y - cy)
            if d < near and cz - 0.5 < p.z < cz + 6.6: c += 8 * (near - d) / near * 2.3
        hx, hy, hz = self.hero
        dh_ = math.hypot(p.x - hx, p.y - hy)
        if dh_ < 2.5 and hz - 0.5 < p.z < hz + 6.0: c += 8 * (2.6 - dh_)
        for t in targets:
            if self.w.segment_blocked(tuple(p), t, skip=skip + ("seat", "hero_seat", "desk"), radius=0.12): c += 6
        return c


def _basis(az):
    """Unit vectors for a camera standing at azimuth az around the subject (0 = straight in front, i.e. on the -Y side)."""
    return Vector((math.sin(az), -math.cos(az), 0.0)), Vector((math.cos(az), math.sin(az), 0.0))


def _ease_in3(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x) * x


def plan(kind, move, anchors, world, hero_track, crowd_pts, frames, rnd, fps=24, hook=False, hook_k=0.55, travel=False, narrow=False, head_down=False, floor=0.0, swim=False, whip_in=0, whip_out=0,
         group=None, outro=None):
    """group = (dx, dy, width): the hero has companions; frame the whole group (centre offset from the hero, width to fit).
    outro = "rise" (last shot of a dive-opened story: the camera flies back up into the sky it came from) | "back" (the hook's
    punch-in played backwards: ends far and low like frame 0 of the video) -> the last frame matches the first one (loop)."""
    # Returns per-frame camera states [(pos, target, roll, lens)], f-stop and the focus point.
    f_end = max(hero_track); f_mid = (1 + f_end) // 2
    H0 = Vector(hero_track[1][:3]); H1 = Vector(hero_track[f_end][:3]); Hm = Vector(hero_track[f_mid][:3])
    S = Solver(world, anchors, tuple(H1), crowd_pts); S.floor = floor
    indoor = bool(anchors.get("indoor")); front_aud = bool(anchors.get("audience_front"))
    crowd_c = None
    if crowd_pts:
        n = min(len(crowd_pts), 6)
        crowd_c = Vector((sum(p[0] for p in crowd_pts[:n]) / n, sum(p[1] for p in crowd_pts[:n]) / n, sum(p[2] for p in crowd_pts[:n]) / n))
    if kind in ("crowd", "ots") and crowd_c is None: kind = "medium"
    if kind not in KINDS and kind not in ("wide", "crowd", "ots"): kind = "medium"
    if travel and kind in ("closeup", "ots", "crowd"): kind = "medium"
    subj = H1 if travel else Hm
    head = subj + Vector((0, 0, HEAD))
    side_pref = rnd.choice((-1, 1))
    cands = []      # (pos, target, lens, fstop)

    if kind in KINDS:
        if group and kind == "closeup": kind = "medium"
        dist, lens, v, fs, h, spread = KINDS[kind]
        lens *= SPLIT_ZOOM.get(kind, 1.0)
        min_d = 0.0
        if group:
            subj = subj + Vector((group[0], group[1], 0)); head = subj + Vector((0, 0, HEAD))
            min_d = group[2] * lens / SENS_H * (1.0 if kind != "profile" else 0.6)
            dist = max(dist, min_d); fs = max(fs, 4.0)
            if kind != "profile": spread *= 0.3          # people side by side: stay frontal so nobody hides anybody
            v += 0.07                                    # a group is framed a little lower: less empty floor
            if move in ("left", "right", "orbit"): move = "push"
        if narrow: spread *= 0.35
        if indoor and kind == "top": h, dist = min(h, (S.bounds[4] if S.bounds else 7.5) - 3.95 + 3.4), 5.5
        if head_down and kind in ("closeup", "medium", "full"): h = 2.3; dist += 1.2   # face is tilted down (studying, phone): look up at it
        if swim: h, dist = 6.5, 6.5
        a0 = rnd.uniform(0.12, spread) * side_pref if spread > 0 else 0.0
        azs = (a0, -a0, a0 * 0.4, 0.0, -a0 * 0.4)
        if kind == "profile": p0 = rnd.uniform(1.0, 1.3) * side_pref; azs = (p0, -p0, p0 * 0.8, -p0 * 0.8, p0 * 0.6, -p0 * 0.6)
        if narrow and kind == "profile": azs = (0.3 * side_pref, -0.3 * side_pref, 0.0)
        for ds in (1.0, 0.82, 0.66, 0.5):
            for az in azs:
                for dh in ((0.0, 1.2, 2.4, 3.8) if kind != "low" else (0.0, 0.5, 1.8)):
                    d = max(dist * ds, min_d); out, _ = _basis(az)
                    horiz = math.sqrt(max(d * d - max(0.0, h + dh - HEAD) ** 2, (d * 0.45) ** 2)) if kind == "top" else d
                    pos = Vector((subj.x, subj.y, subj.z)) + out * horiz + Vector((0, 0, h + dh))
                    tgt = head - Vector((0, 0, (0.5 - v) * frame_h(d, lens)))
                    if kind == "low": tgt = head - Vector((0, 0, 0.9))
                    cands.append((pos, tgt, lens, fs))
    elif kind == "wide":
        wt = Vector(anchors.get("wide", (subj.x, subj.y + 5, 2.5)))
        tgt = (wt + Vector((subj.x, subj.y, subj.z + 2.6))) / 2
        if indoor:
            x0, x1, y0, y1, z1 = S.bounds
            tgt = tgt + Vector((0, 0, 0.9))
            for dy in (0.0, 3.0, 6.0):
                for sx in (side_pref, -side_pref, 0):
                    pos = Vector((subj.x + sx * min(3.5, (x1 - x0) * 0.2), min(subj.y - 9.0, y0 + 2 + dy) if y0 + 2 + dy < subj.y - 6 else subj.y - 8.0, min(3.6, z1 - 0.6)))
                    cands.append((pos, tgt, 20 if not narrow else 16, 8.0))
        else:
            for up in (0.0, 2.6, 5.0):      # rise above anybody standing between the lens and the subject
                for d in (17.0, 14.0, 11.0):
                    for sx in (side_pref, -side_pref, 0):
                        cands.append((Vector((tgt.x + sx * 3.5, subj.y - d, subj.z + 4.6 + d * 0.1 + up)), tgt, 22, 8.0))
    elif kind == "crowd":
        # reaction shot: the camera stands beside the hero (who stays out of frame) and looks at the crowd's faces
        tgt = crowd_c + Vector((0, 0, 3.1))
        to_c = Vector((crowd_c.x - subj.x, crowd_c.y - subj.y, 0)); L = to_c.length or 1.0
        fwd = to_c / L; sidev = Vector((-fwd.y, fwd.x, 0))
        for sx in (side_pref * 3.1, -side_pref * 3.1, side_pref * 4.2, -side_pref * 4.2):
            for back in (1.0, 2.6, 4.2, -0.6, 6.0):
                for hh in (4.0, 5.0, 3.2):
                    cands.append((Vector((subj.x, subj.y, crowd_c.z)) - fwd * back + sidev * sx + Vector((0, 0, hh + (subj.z - crowd_c.z if front_aud else 0))), tgt, 26, 3.4))
    elif kind == "ots":
        if front_aud:   # performer's view: over the hero's shoulder at the audience
            tgt = crowd_c + Vector((0, -2.0, 0.6))
            for sx in (side_pref * 2.6, -side_pref * 2.6):
                for d in (3.6, 4.8):
                    cands.append((subj + Vector((sx, d, 5.6)), tgt, 24, 4.0))
        else:           # the hero has turned to face the crowd: look past his back at their faces
            tgt = crowd_c + Vector((0, 1.5, 1.4))
            for sx in (side_pref * 2.8, -side_pref * 2.8):
                for d in (7.5, 9.0, 6.0):
                    cands.append((subj + Vector((sx, -d, 6.3)), tgt, 30, 4.0))
        for az in (0.3 * side_pref, -0.3 * side_pref):   # fallback: plain medium
            out, _ = _basis(az); cands.append((subj + out * 9.2 + Vector((0, 0, 4.1)), head - Vector((0, 0, 1.6)), 28, 2.8))

    # ---- choose the first clean candidate
    chest = tuple(subj + Vector((0, 0, 2.5)))
    sight = [tuple(head), chest] if kind not in ("crowd", "wide") else ([tuple(crowd_c + Vector((0, 0, 3.6)))] if kind == "crowd" else [tuple(head)])
    if kind == "wide" and front_aud: sight.append(tuple(subj + Vector((0, 0, 0.4))))     # see the whole performer over the audience
    skip = ("hero", "npc", "with") if kind == "crowd" else ("hero", "with")
    best = None; best_c = 1e9
    for (pos, tgt, lens, fs) in cands:
        c = S.cost(pos, sight, skip=skip, near=3.4 if (group and kind in KINDS) else 4.4 if kind == "crowd" else (5.0 if kind == "wide" else 2.3))
        if travel: c += S.cost(pos + (H0 - H1) * 0.85, [tuple(H0 + Vector((0, 0, HEAD)))]) * 0.5
        if c < best_c: best, best_c = (pos, tgt, lens, fs), c
        if c == 0: break
    pos, tgt, lens, fs = best
    if kind not in KINDS: lens *= SPLIT_ZOOM.get(kind, 1.0)      # wide / crowd / ots: fixed lenses above
    pos = S.clamp(pos)

    # ---- animate
    view = (tgt - pos); dist = view.length; vdir = view / dist
    sidev = vdir.cross(Vector((0, 0, 1))); sidev = sidev.normalized() if sidev.length > 1e-4 else Vector((1, 0, 0))
    if move in (None, "", "auto"): move = "crane" if kind == "wide" else "push"
    if kind == "wide" and move in ("push", "static"): move = "crane"
    amt = 0.55 if (indoor and kind == "wide") else 1.0
    n = max(1, frames - 1)
    shake = anchors.get("shake", 0.0)
    WF = whip_frames(fps)
    if frames < 2 * WF + 3: whip_in = whip_out = 0      # too short to whip both ends cleanly
    upv = sidev.cross(vdir); upv = upv.normalized() if upv.length > 1e-4 else Vector((0, 0, 1))
    va = max(0.0, min(0.5, 1 - 15.0 / lens))     # vertigo: share of the distance to travel (lens never below 15 mm)
    if move == "vertigo" and (travel or hook or va < 0.25): move = "push"

    def _whip_vec(w):
        if abs(w) == 2: return upv * (0.85 if w > 0 else -0.85)      # a tilt needs less travel to read as a swish
        return sidev * w

    def make_states(move, outro=outro):
        states = []
        for f in range(1, frames + 1):
            p = (f - 1) / n; e = _ease(p); t = (f - 1) / fps
            l = pos.copy(); tg = tgt.copy(); roll = 0.0; ln = lens
            if travel:
                hp = Vector(hero_track[min(f, f_end)][:3]); off = hp - H1
                l += off * 0.85; tg += off
            if move == "push": l += vdir * dist * (0.09 if kind in ("closeup", "low") else 0.16) * e
            elif move == "pull": l -= vdir * dist * 0.14 * e
            elif move == "left": l += sidev * 1.5 * amt * (e - 0.5); tg += sidev * 0.5 * amt * (e - 0.5)
            elif move == "right": l -= sidev * 1.5 * amt * (e - 0.5); tg -= sidev * 0.5 * amt * (e - 0.5)
            elif move == "orbit":
                a = (e - 0.5) * 0.4 * amt * side_pref; r = l - tg
                l = tg + Vector((r.x * math.cos(a) - r.y * math.sin(a), r.x * math.sin(a) + r.y * math.cos(a), r.z))
            elif move == "crane":
                l += Vector((0, 0, 1.0)) * (1.6 * amt * (0.5 - e)) + sidev * 1.0 * amt * (e - 0.5) * side_pref + vdir * dist * 0.08 * e
            elif move == "shake":
                l += vdir * dist * 0.1 * _back(min(1.0, t / 0.25))
            elif move == "vertigo":
                # 18-dic (hemeroteca Digital Production 13-nov-2026, dolly zoom): dolly IN towards the face while the lens
                # widens by the same ratio -> the face keeps its size and the town behind it stretches away. Used once per
                # video on the reveal (plan.py). Settles in <= 1.3 s, then holds. Render cost 0.
                Tv = max(0.5, min(1.3, (frames - 1) / fps * 0.85)); ev = _ease(min(1.0, t / Tv))
                l += vdir * dist * va * ev; ln = lens * (1 - va * ev)
            if kind == "dutch": roll += 0.13 * side_pref
            if move == "dive":      # opening: drop out of the sky along the avenue and land on the framing (fast at first, soft landing)
                T = max(0.5, min(1.35, (frames / fps) * 0.8))
                k = (1 - min(1.0, t / T)) ** 3
                l = l + (Vector((pos.x * 0.3 + side_pref * 2.0, pos.y - 84.0, pos.z + 52.0)) - pos) * k
                roll += 0.12 * k * side_pref
            if hook:      # punch-in: start far and low, land with a small overshoot in ~0.4 s, then keep creeping in
                k = 1 - _back(min(1.0, t / 0.42), 1.9)
                l -= vdir * dist * hook_k * k; l.z -= 0.9 * (hook_k / 0.55) * k; roll = 0.09 * (hook_k / 0.55) * k * side_pref
                l += vdir * dist * 0.03 * e
            if outro == "rise" and anchors.get("dive"):      # mirror of the dive: ease out of the framing, then up and away
                T = max(0.6, min(1.2, (frames / fps) * 0.5)); D = (frames - 1) / fps
                k = (max(0.0, t - (D - T)) / T) ** 3
                l = l + (Vector((pos.x * 0.3 + side_pref * 2.0, pos.y - 84.0, pos.z + 52.0)) - pos) * k
                roll += 0.12 * k * side_pref
            elif outro and outro.startswith("back"):     # the hook's punch-in in reverse over the last ~0.5 s
                # "back" = full reverse (0.55 of the distance, like the hook); "back:0.3" = a shorter pull for tight rooms;
                # "back:up" = rise instead of retreating (interiors where pulling back would go through a wall / desks)
                D = (frames - 1) / fps; k = _ease_in3(max(0.0, t - (D - 0.5)) / 0.5)
                sc_ = outro.partition(":")[2]
                if sc_ == "up":
                    l -= vdir * dist * 0.12 * k; l.z += 1.1 * k
                else:
                    r_ = float(sc_ or 0.55); l -= vdir * dist * r_ * k; l.z -= 0.9 * (r_ / 0.55) * k
                roll += 0.09 * k * side_pref
            # whip-pan transition: the aim accelerates sideways off the subject in the last frames (whip_out) and the next
            # shot arrives from the same direction, decelerating onto its subject (whip_in). Motion blur + the smear added
            # in assemble turn it into one continuous swish across the cut. Only the aim moves, so it never hits anything.
            # +-1 = sideways pan; +-2 = vertical tilt (17-dic, backlog: whip variant), +2 = up, -2 = down.
            if whip_out and f > frames - WF:
                k = ((f - (frames - WF)) / WF) ** 2; tg += _whip_vec(whip_out) * dist * 1.15 * k
            if whip_in and f <= WF:
                k = (1 - (f - 1) / WF) ** 2; tg -= _whip_vec(whip_in) * dist * 1.15 * k
            amp = (0.05 if move == "shake" else 0.014) + 0.02 * shake
            dec = math.exp(-t * 1.6) if move == "shake" else 1.0
            nz = Vector((math.sin(t * 8.9 + 1) + math.sin(t * 21.8), math.sin(t * 12.7 + 2) + math.sin(t * 27.1), (math.sin(t * 7.0) + math.sin(t * 17.3 + 1)) * 0.7))
            l += nz * amp * (0.35 + 0.65 * dec) * (2.2 if move == "shake" else 1.0)
            if move == "shake": roll += 0.012 * math.sin(t * 31) * dec
            l = S.clamp(l)
            states.append((l, tg, roll, ln))
        return states

    if move == "dive" and not anchors.get("dive"): move = "push"
    if outro == "rise" and not anchors.get("dive"): outro = "back"
    # 17-dic: the loop outro used to be dropped whole when pulling back hit the room (ci-test 49953402151, classroom: the
    # last 0.5 s stayed tight and the loop did not close). Before giving up, try shorter pulls and a vertical lift.
    outs = [outro] + (["back:0.35", "back:0.2", "back:up"] if outro == "back" else []) + ([None] if outro else [])
    tries = [(mv, oo) for oo in outs for mv in (move, "push", "static")]
    for mv, oo in tries:          # a sideways move (or the loop outro) that would brush a wall / shelf falls back to a safer one
        states = make_states(mv, oo)
        if not any(world.point_inside(tuple(st[0]), 0.4, min_h=4.0) for st in states): move = mv; outro = oo; break
    lift = max(world.lift_needed(tuple(st[0]), 0.45) for st in states)      # never let a move dip into a platform / piece of furniture
    if lift > 0: states = [(S.clamp(l + Vector((0, 0, lift))), tg, roll, ln) for (l, tg, roll, ln) in states]
    return dict(states=states, fstop=fs, kind=kind, move=move, cost=best_c, outro=outro)


def build(sc, cam_plan, focus_fn=None):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = cam_plan["fstop"]
    cam.data.clip_start = 0.3; cam.data.clip_end = 600
    for i, (l, tg, roll, lens) in enumerate(cam_plan["states"]):
        f = i + 1
        cam.location = l
        q = (tg - l).to_track_quat('-Z', 'Y')
        if roll: q = q @ Matrix.Rotation(roll, 4, 'Z').to_quaternion()
        e = q.to_euler('XYZ', cam.rotation_euler) if i else q.to_euler()
        cam.rotation_euler = e; cam.data.lens = lens
        fp = focus_fn(f) if focus_fn else tg
        cam.data.dof.focus_distance = max(1.0, (Vector(fp) - l).length)
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
        cam.data.keyframe_insert("lens", frame=f); cam.data.dof.keyframe_insert("focus_distance", frame=f)
    return cam


def positions(cam_plan):
    return [tuple(s[0]) for s in cam_plan["states"]]
