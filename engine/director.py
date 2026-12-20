"""Director: turns one shot description (JSON) into rendered frames.

Usage:  python director.py shot.json OUT_DIR [--preview] [--still] [--frames A-B] [--audit] [--strip N]
shot.json = {"set", "time", "frames", "fps" (default 24), "seed", "hero": {...}, "crowd": {...}, "camera", "move", "fx": [...],
             optional: "start" (story time, keeps cyclic motion continuous across cuts), "hook" (first shot punch-in),
                       "speech" [[t0, t1], ...] word timings for the narrator's mouth, "hero_look", "festive"}

Order of work: set -> collision world -> hero (seat / lane / free spot) -> crowd spots -> camera (solved against the
world) -> animation with head tracking towards camera / hero -> props and effects -> render settings.
"""
import sys, os, json, math, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import textures as T
from build import setup_scene, character, prop, prop_n, box, cyl, sphere, mat, Batch, key_faces, HAIR_STYLES, PROP_KINDS, HEAD_PROPS
from sets import SETS, INDOOR, wants_mirror, mirror_set, _gear
import actions as AC
import camera as CAM
import collide as CO
import fx as FX
import gravity as GV

FPS = 24

# ---------------------------------------------------------------- looks
SKINS = ["#F6C27E", "#E9B07A", "#C98B5A", "#8D5A3B", "#FAD4A6", "#B87A4B"]
SHIRTS = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#F4A7C0", "#3FB6A8", "#FF8C3A", "#C8323C", "#2E2E3A", "#FFFFFF"]
PANTS = ["#2F4A7A", "#3A3A48", "#5A3A1E", "#2E2E3A", "#4A6FA5", "#6B6B6B"]
HAIRS = ["#2B1B12", "#5A3A1E", "#E0B43A", "#1E1E22", "#B5541E", "#D9D9D9"]
PATTERNS = [None, None, "stripes", "dots", "stars", "checker"]
HERO = dict(skin="#F6C27E", shirt="#2F5BD3", pants="#2F4A7A", hat="#2F5BD3", hat_style="beanie", pattern=("stars", "#2F5BD3", "#FFD43B"), logo=False)
TALKY = ("talk", "idle", "point", "shrug", "wave", "think", "nod", "no", "stare", "walk")
KINDS = {"person": (1.0, ()), "kid": (0.66, ()), "elder": (0.93, ("glasses",)), "robot": (1.0, ()), "baby": (0.42, ("baby",))}     # size, extras
NARROW_OK = ("idle", "sit", "clap", "phone", "nod", "think", "eat", "drink", "cry", "facepalm", "wave", "stare")


GIVE_PROPS = tuple(k for k in PROP_KINDS if k not in ("crown", "sunglasses", "headphones", "umbrella", "sign", "broom", "rod", "bigfish", "shark"))


def _sign_rects(cam, fr, sc):
    """On-screen rectangles of the readable set signs (objects with "cv_sign", real letters from sets._sign_text) at the
    frames `fr`: bounding box corners, grown 12 %, only when in front of the camera and closer than 70 m."""
    from bpy_extras.object_utils import world_to_camera_view
    signs = [o for o in sc.objects if o.get("cv_sign") and o.visible_get()]
    out = {f: [] for f in fr}
    if not signs: return out
    for f in fr:
        sc.frame_set(f); cpos = cam.matrix_world.translation
        for o in signs:
            M = o.matrix_world; pts_w = [M @ Vector(c_) for c_ in o.bound_box]
            if min((p_ - cpos).length for p_ in pts_w) > 70: continue
            pts = [world_to_camera_view(sc, cam, p_) for p_ in pts_w]
            if min(p_.z for p_ in pts) <= 0.05: continue
            x0, x1 = min(p_.x for p_ in pts), max(p_.x for p_ in pts); y0, y1 = min(p_.y for p_ in pts), max(p_.y for p_ in pts)
            if x1 < 0 or x0 > 1 or y1 < 0 or y0 > 1: continue
            gx, gy = (x1 - x0) * 0.06, (y1 - y0) * 0.06
            out[f].append((x0 - gx, y0 - gy, x1 + gx, y1 + gy))
    return out


def declutter_tags(lead, crowd, cam, close, frames):
    """Screen-space label decluttering (context-responsive labeling, Koeppel et al.): the hero's and companions' plates are
    always kept; bystanders' plates are placed greedily nearest-to-camera first and dropped when their on-screen rectangle
    would touch a plate already placed (wide park shot, 16-dec: crowd numbers piled up on the hero's) or when off screen.
    The rectangle comes from the same sizes fx.tag uses, projected at the first, middle and last frame.
    Readable set signs (16-dec, ci sun_hand: the "JULY" arch hidden behind a "COINS A DAY" plate) count as obstacles too:
    a bystander's plate over a sign is dropped; a lead plate is slid sideways or up (whichever covers the least sign and
    stays inside the frame, below the headline band) and the offset goes to fx.tag(shift=...).
    Returns (kept bystanders, number dropped, {index in lead: world shift})."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    fr = sorted({1, max(1, frames // 2), max(1, frames)})
    def rects(item, off=Vector((0, 0, 0))):
        rig, text, size, tall = item; text = str(text)[:13] or "?"
        s = (0.62 + 0.38 * min(1.0, size)) * (0.72 if close else 1.0)
        w = (0.34 * len(text) - 0.1 * text.count(",") + 0.5) * s + 0.2 * s; h = 0.82 * s + 0.12 * s
        dz = (2.08 if close else (2.95 if tall else 2.42)) * size
        out = []
        for f in fr:
            sc.frame_set(f)
            c = rig["neck"].matrix_world.translation + Vector((0, 0, dz)) + off
            m = cam.matrix_world; right = m.col[0].xyz.normalized(); up = Vector((0, 0, 1))
            pts = [world_to_camera_view(sc, cam, c + right * (sx * w / 2) + up * (sy * h / 2)) for sx in (-1, 1) for sy in (-1, 1)]
            if min(p_.z for p_ in pts) <= 0.05: out.append(None); continue
            xs = [p_.x for p_ in pts]; ys = [p_.y for p_ in pts]
            out.append((min(xs), min(ys), max(xs), max(ys), sum(p_.z for p_ in pts) / 4))
        return out
    def hit(a, b):
        return a and b and a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    def cover(rr, signs):          # share of the plate's area lying over signs, summed over the sampled frames
        tot = 0.0
        for f, a in zip(fr, rr):
            if not a: continue
            ar = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
            for b in signs.get(f, ()):
                ix = min(a[2], b[2]) - max(a[0], b[0]); iy = min(a[3], b[3]) - max(a[1], b[1])
                if ix > 0 and iy > 0: tot += ix * iy / ar
        return tot
    def inside(rr, ref):           # in frame and not deeper into the headline band (top 14 %) than the unshifted plate
        top = max([0.86] + [a[3] + 0.005 for a in ref if a])
        return all(a is None or (a[0] > 0.02 and a[2] < 0.98 and a[1] > 0.03 and a[3] < top) for a in rr)
    signs = _sign_rects(cam, fr, sc)
    if os.environ.get("CV_DBG_TAGS"): print("[tags] signs", {f: [tuple(round(v, 2) for v in r_) for r_ in signs[f]] for f in fr}, "lead", [[tuple(round(v, 2) for v in a[:4]) if a else None for a in rects(it)] for it in lead])
    shifts = {}; placed = []
    for k, it in enumerate(lead):
        rr = rects(it); best = (cover(rr, signs), 0, Vector((0, 0, 0)), rr)
        if best[0] > 0.02:
            rig, text, size, tall = it
            s = (0.62 + 0.38 * min(1.0, size)) * (0.72 if close else 1.0)
            w = (0.34 * len(str(text)[:13]) + 0.7) * s
            right = cam.matrix_world.col[0].xyz.normalized(); right.z = 0
            right = right.normalized() if right.length > 1e-6 else Vector((1, 0, 0))
            for n_, off in enumerate((right * w * 0.75, -right * w * 0.75, Vector((0, 0, 0.75 * s)), right * w * 1.05, -right * w * 1.05,
                                      right * w * 1.4, -right * w * 1.4, Vector((0, 0, 1.3 * s)))):
                r2 = rects(it, off)
                if not inside(r2, rr) or any(hit(a, b) for pl in placed for a, b in zip(r2, pl)): continue
                cv = cover(r2, signs)
                if cv + 0.01 * (n_ + 1) < best[0]: best = (cv, n_ + 1, off, r2)
            if best[1]: shifts[k] = tuple(best[2])
        placed.append(best[3])
    cand = []
    for it in crowd:
        rr = rects(it)
        if any(r_ is None or r_[2] < -0.02 or r_[0] > 1.02 or r_[3] < -0.02 or r_[1] > 1.02 for r_ in rr): continue
        cand.append((sum(r_[4] for r_ in rr) / len(rr), it, rr))
    kept = []
    for _, it, rr in sorted(cand, key=lambda t_: t_[0]):
        if any(hit(a, b) for pl in placed for a, b in zip(rr, pl)): continue
        if cover(rr, signs) > 0.02: continue
        placed.append(rr); kept.append(it)
    sc.frame_set(1)
    return kept, len(crowd) - len(kept), shifts


HEADLINE_LOW = 0.78     # captions.py: the 2-line hook headline spans 170-390 px of 1920 from the top = 0.80-0.91 of the height (y up)


def mark_spot(rig, cam, frames, tagged=False):
    """Neck-space spot for the "!"/"?" mark (fx.floaters) that keeps it on screen and BELOW the hook headline, which stays
    the whole video. 18-dic (ci sun_hand, flash-forward of a low shot): the "!" over the head sat right behind
    "20 MINUTES OF SUN" in the first frame of the video. Tries over the head, then beside it at head and shoulder height;
    the glyph's box (text size x MARK_H tall, +-0.3 size wide) is projected at the frames it is on screen (7..30)."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; size = 1.2 if tagged else 1.5; h = FX.MARK_H * size * 1.05; w = 0.32 * size
    fr = sorted({min(frames, 7), min(frames, 18), min(frames, 30)})
    spots = FX.MARK_SPOTS[1:] if tagged else FX.MARK_SPOTS
    best = None
    for k, s in enumerate(spots):
        bad = 0.0; box_ = [1.0, 1.0, 0.0, 0.0]
        for f in fr:
            sc.frame_set(f); M = rig["neck"].matrix_world
            pts = [world_to_camera_view(sc, cam, M @ Vector((s[0] + dx, s[1], s[2] + dz))) for dx in (-w, w) for dz in (0.0, h)]
            if min(p_.z for p_ in pts) <= 0.05: bad += 10; continue
            xs = [p_.x for p_ in pts]; ys = [p_.y for p_ in pts]
            box_ = [min(box_[0], min(xs)), min(box_[1], min(ys)), max(box_[2], max(xs)), max(box_[3], max(ys))]
            bad += max(0.0, max(ys) - HEADLINE_LOW) + max(0.0, 0.04 - min(xs)) + max(0.0, max(xs) - 0.96) + max(0.0, 0.08 - min(ys))
            if os.environ.get("CV_DBG_MARK"): print("[mark]", k, f, [round(v, 2) for v in (min(xs), max(xs), min(ys), max(ys))])
        if bad < 1e-4: best = (bad, k, s, box_); break
        if best is None or bad + 0.002 * k < best[0]: best = (bad + 0.002 * k, k, s, box_)
    sc.frame_set(1)
    MARK_RECT[0] = [round(v, 3) for v in best[3]] if best[3][2] > best[3][0] else None
    return tuple(best[2]), best[1], round(best[0], 3)


MARK_RECT = [None]      # screen box of the last placed "!"/"?" (x0, y0, x1, y1; 0..1, y up): goes into signs.json so the badge steps aside


def head_track(rig, cam, frames, step=2):
    """Screen box of the hero's head (+ hair/hat) every `step` frames: [[frame, x0, y0, x1, y1], ...] (0..1, y up), or
    [frame] when the head is behind the camera. assemble.tease_source uses it to keep the flash-forward (frame 0 of the
    video, under the hook headline) from hiding the hero's face behind the headline (18-dic, ci sun_hand: a `jump` in a
    `low` shot put the head right behind "20 MINUTES OF SUN")."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; out = []
    corners = [Vector((x, y, z)) for x in (-0.73, 0.73) for y in (-0.67, 0.67) for z in (0.02, 1.6)]
    for f in list(range(1, frames + 1, step)) + ([frames] if (frames - 1) % step else []):
        sc.frame_set(f); M = rig["neck"].matrix_world
        pts = [world_to_camera_view(sc, cam, M @ c_) for c_ in corners]
        if min(p_.z for p_ in pts) <= 0.05: out.append([f]); continue
        out.append([f] + [round(v, 3) for v in (min(p_.x for p_ in pts), min(p_.y for p_ in pts), max(p_.x for p_ in pts), max(p_.y for p_ in pts))])
    sc.frame_set(1)
    return out


def _key_hidden(root, hidden_from, hidden_until, frames):
    """Key render/viewport visibility of every mesh under a prop root: hidden on frames < hidden_until and >= hidden_from."""
    for o in [root] + list(root.children_recursive):
        if o.type != 'MESH': continue
        for f in sorted({1, max(1, min(frames, hidden_until)), max(1, min(frames, hidden_from))}):
            h = f < hidden_until or f >= hidden_from
            o.hide_render = h; o.hide_viewport = h
            o.keyframe_insert("hide_render", frame=f); o.keyframe_insert("hide_viewport", frame=f)


def chalk_hands(rig):
    """'Then Dot chalked our hands' (double_road): both mittens powdered white (a shell just over the skin block) with a few
    loose specks, so the climbers' hands read as chalked in a closeup."""
    m = mat("#F4F4EE", rough=1.0)
    for side in ("L", "R"):
        g = rig["hand" + side]
        box(f"{g.name}_chalk", (0.68, 0.74, 0.5), (0, 0.15, 0.07), None, g, 0.17, m)
        for k in range(3):
            box(f"{g.name}_speck{k}", (0.09, 0.09, 0.09), (0.36 * (1 if k % 2 else -1), 0.15 - 0.2 * k, 0.32 + 0.06 * k), None, g, 0.03, m)


THROW_YAW = 1.25


def fly_throw(rig, kind, src, track, t_off, frames, fps, ground, info, indoor=False):
    """`throw`: at the release frame the prop leaves the hand and flies on a real ballistic arc (fast, high, spinning) in the
    direction the thrower faces; if it comes down inside the shot it lands, hops once and rests. The hand copy disappears on
    that frame. A later camera angle of the same line (t_off past the release) starts with the hand already empty."""
    fs = 1 + int(round((AC.THROW_T - t_off) * fps))
    if fs <= 1: _key_hidden(src, 1, 10 ** 6, frames); info["throw"] = "thrown before this angle"; return
    if fs > frames: info["throw"] = "release after the cut"; return
    sc = bpy.context.scene; sc.frame_set(fs); bpy.context.view_layer.update()
    M = src.matrix_world.copy()
    dst = prop(kind, rig)
    for c in list(dst.constraints): dst.constraints.remove(c)
    dst.parent = None; dst.matrix_world = M; bpy.context.view_layer.update()
    _key_hidden(src, fs, 0, frames); _key_hidden(dst, 10 ** 6, fs, frames)
    yaw = track[min(frames, fs)][3]; fx, fy = math.sin(yaw), -math.cos(yaw)
    x0, y0, z0 = M.translation; r0 = dst.rotation_euler.copy()
    vh, vz, g, floor = 9.0, 14.0, 28.0, ground + 0.3     # a high lob: the arc stays in a medium frame for ~0.3 s
    if indoor: vh, vz = 10.0, 7.5                         # under a ceiling: a flat throw that lands in the room
    land = None; land_t = None
    tm = mat("#FFFFFF", emit=0.9)          # speed trail: 4 shrinking puffs on the path a few hundredths of a second behind
    trail = [sphere(f"throw_trail{k}", 0.13 - 0.022 * k, (0, 0, 0), tm) for k in range(4)]
    for o in trail: _key_hidden(o, 10 ** 6, fs + 1, frames)
    path = {}
    for f in range(fs, frames + 1):
        tau = (f - fs) / fps
        if land is None:
            x, y, z = x0 + fx * vh * tau, y0 + fy * vh * tau, z0 + vz * tau - 0.5 * g * tau * tau
            if z <= floor and tau > 0.1: land = (x, y); land_t = tau; z = floor
        if land is not None:          # one small hop forward, then it rests
            u = tau - land_t; hop = max(0.0, 2.2 * u - 0.5 * g * u * u) if u < 0.15 else 0.0
            k = min(u, 0.15) / 0.15
            x, y, z = land[0] + fx * 0.8 * k, land[1] + fy * 0.8 * k, floor + hop
        dst.location = (x, y, z); path[f] = (x, y, z, land is None)
        for k, o in enumerate(trail):
            q = path.get(f - k - 1)
            if q is None or not q[3]: o.scale = (0.0001,) * 3; o.location = (x, y, z)
            else: o.scale = (1.0, 1.0, 1.0); o.location = q[:3]
            o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f)
        spin = 14.0 * (tau if land is None else land_t)
        dst.rotation_euler = (r0.x + spin, r0.y + 0.4 * spin, r0.z)
        dst.keyframe_insert("location", frame=f); dst.keyframe_insert("rotation_euler", frame=f)
    sc.frame_set(1)
    info["throw"] = dict(release=fs, kind=kind, landed=None if land is None else round(land_t, 2))


def hand_over(src, dst, t_swap, frames, fps):
    """Hand-over of a prop between two characters: `src` (giver's copy) is visible until the swap frame, `dst` (receiver's
    copy) from then on. At the swap the receiver's copy starts exactly where the giver's was and glides into his grip over
    4 frames, so the object never jumps between the two hands."""
    if src is None or dst is None: return
    fs = 1 + int(round(t_swap * fps))
    if fs <= 1: _key_hidden(src, 1, 10 ** 6, frames); return                  # later camera angle: already handed over
    if fs > frames: _key_hidden(dst, 1, 10 ** 6, frames); return              # the shot ends before the hand-over
    _key_hidden(src, fs, 0, frames); _key_hidden(dst, 10 ** 6, fs, frames)
    sc = bpy.context.scene; sc.frame_set(fs); bpy.context.view_layer.update()
    loc0, rot0 = dst.location.copy(), dst.rotation_euler.copy()
    dst.matrix_world = src.matrix_world.copy(); bpy.context.view_layer.update()
    dst.keyframe_insert("location", frame=fs); dst.keyframe_insert("rotation_euler", frame=fs)
    dst.location = loc0; dst.rotation_euler = rot0
    dst.keyframe_insert("location", frame=min(frames, fs + 4)); dst.keyframe_insert("rotation_euler", frame=min(frames, fs + 4))
    sc.frame_set(1)


def wealth_look(level, rnd, look=None):
    """How rich or poor somebody LOOKS: 1 = top hat, white-and-gold suit, gold chain ... 4-5 = ordinary ... 7 = faded, patched clothes,
    8 = thin, pale, rags, barefoot. Returns (look, extras). Used for the tower floors and for any character with a "state"."""
    lk = dict(look or npc_look(rnd, "random", False)); lvl = max(1, min(8, int(level))); ex = []
    grey = lambda h, k: "#%02x%02x%02x" % tuple(int(int(h[i:i + 2], 16) * (1 - k) + 128 * k) for i in (1, 3, 5))
    pale = lambda h, k: "#%02x%02x%02x" % tuple(int(int(h[i:i + 2], 16) * (1 - k) + 205 * k) for i in (1, 3, 5))
    if lvl == 1: lk.update(shirt="#FFFFFF", pants="#F2E6C4", hat="#FFC93B", hat_style="tophat", pattern=None); ex = ["chain", "tie"]
    elif lvl == 2: lk.update(shirt=rnd.choice(("#6B3FA0", "#1F3A93")), pants="#2B2B3A", hat="#2B2B3A", hat_style="tophat", pattern=None); ex = ["chain"]
    elif lvl == 3: lk.update(pants="#2F4A7A", pattern=None); ex = ["tie"]
    elif lvl in (4, 5): pass
    elif lvl == 6: lk.update(shirt=grey(lk["shirt"], 0.45), pants=grey(lk["pants"], 0.4), pattern=None, hat_style="hair" if lk.get("hat_style") != "none" else "none")
    elif lvl == 7: lk.update(shirt=grey(lk["shirt"], 0.7), pants="#6B6258", pattern=None, hat_style="hair"); ex = ["patches"]
    else: lk.update(shirt="#8C857A", pants="#5E574E", pattern=None, hat_style="hair", skin=pale(lk["skin"], 0.38)); ex = ["patches", "thin"]
    if look and look.get("hat_style") == "beanie" and lvl >= 4: lk["hat_style"] = "beanie"; lk["hat"] = look.get("hat", lk.get("hat"))      # the narrator keeps his beanie: it is his face
    return lk, ex


CONDS = ("wet", "dirty", "cold", "hurt", "sleepy", "chef", "doctor", "police", "firefighter", "teacher", "lifeguard", "astronaut", "pale")


def _body_fp(f, body):
    """Footprint of a 'fat' body (build.BODY_SCALE): wider and deeper, same height."""
    if body != "fat": return f
    return (f[0] * 1.42, f[1] * 1.3) + tuple(f[2:])


def cond_look(cond, look):
    """What happened to somebody / what they work as, seen on the body (VISUAL TRUTH): soaked, muddy, freezing, bandaged,
    in pyjamas; chef, doctor, police, firefighter, teacher, lifeguard, astronaut. Returns (look, extras) for build.character."""
    lk = dict(look); c = str(cond or "")
    dark = lambda h, k: "#%02x%02x%02x" % tuple(int(int(h[i:i + 2], 16) * k) for i in (1, 3, 5))
    def solid(h): return h if isinstance(h, str) and h.startswith("#") else "#888888"
    if c == "wet":
        lk.update(shirt=dark(solid(lk.get("shirt")), 0.68), pants=dark(solid(lk.get("pants")), 0.68), hair=dark(solid(lk.get("hair", "#5A3A1E")), 0.7), pattern=None)
        if lk.get("hat_style") in ("tophat", "party", "chef", "veil"): lk["hat_style"] = "hair"
        return lk, ["wet"]
    if c == "dirty": return lk, ["dirty"]
    if c == "cold":
        if lk.get("hat_style") not in ("beanie",): lk.update(hat_style="beanie", hat=lk.get("hat") or "#3A6FE8")
        return lk, ["cold", "scarf"]
    if c == "hurt": return lk, ["hurt"]
    if c == "sleepy":
        lk.update(shirt="#A9C8F0", pants="#A9C8F0", pattern=("stripes", "#A9C8F0", "#F4F7FF"), hat_style="nightcap", hat="#3A6FE8", sleeves="long")
        return lk, ["sleepy"]
    if c == "chef": lk.update(shirt="#FFFFFF", pants="#2E2E3A", pattern=None, hat_style="chef"); return lk, ["apron"]
    if c == "doctor": lk.update(shirt="#8FC9C3", pants="#8FC9C3", pattern=None, sleeves="short"); return lk, ["labcoat"]
    if c == "police": lk.update(shirt="#1F3A93", pants="#1B2340", pattern=None, hat_style="cap", hat="#1B2340", sleeves="short"); return lk, ["badge"]
    if c == "firefighter": lk.update(shirt="#D9A21B", pants="#D9A21B", pattern=None, hat_style="helmet", hat="#C0392B"); return lk, ["reflect"]
    if c == "teacher":      # cardigan over a shirt, glasses, lanyard with an ID card, a chalk-dusted pocket
        lk.update(shirt="#F2EEE3", pants="#4A4E5C", pattern=None, sleeves="long")
        if lk.get("hat_style") not in ("beanie", "hair"): lk["hat_style"] = "hair"      # no caps in class (the narrator keeps his beanie)
        return lk, ["glasses", "teacher"]
    if c == "lifeguard":    # red vest with a white cross, red shorts look, whistle on a cord, yellow cap, sun cream on the nose
        lk.update(shirt="#D7263D", pants="#D7263D", pattern=None, sleeves="short", hat_style="cap", hat="#FFD43B"); return lk, ["lifeguard"]
    if c == "astronaut":    # white suit, open-face helmet with the gold visor flipped up, chest control box, life-support pack
        lk.update(shirt="#EEF0F4", pants="#EEF0F4", pattern=None, sleeves="long", hat_style="space", hat="#F7F8FA"); return lk, ["space"]
    if c == "pale":         # guionista 16-dic (sun_hand): no sun, NOT poor -> only the skin goes pale and a touch grey; clothes and hat stay his
        sk = solid(lk.get("skin", "#F2C29B"))
        lk["skin"] = "#%02x%02x%02x" % tuple(int(int(sk[i:i + 2], 16) * 0.5 + v * 0.5) for i, v in ((1, 236), (3, 232), (5, 228)))
        return lk, []
    return lk, []


def npc_look(rnd, hats="random", festive=False):
    shirt = rnd.choice(SHIRTS); accent = rnd.choice([c for c in SHIRTS if c != shirt])
    pk = rnd.choice(PATTERNS + (["knit", "knit"] if festive else []))
    hat_style = {"party": "party", "none": rnd.choice(["hair", "none"]), "random": rnd.choice(["hair", "hair", "hair", "cap", "beanie", "none"])}.get(hats, "hair")
    if festive and rnd.random() < 0.4: hat_style = "party"
    return dict(skin=rnd.choice(SKINS), shirt=shirt, pants=rnd.choice(PANTS), hat=rnd.choice(SHIRTS), hat_style=hat_style, hair=rnd.choice(HAIRS),
                pattern=(pk, shirt, accent) if pk else None, sleeves=rnd.choice(("long", "long", "short")))


def make_char(name, look, loc, expr, seed=0, size=1.0, extras=(), kind="person"):
    pat = None
    if look.get("pattern"):
        k, base, acc = look["pattern"]
        pat = T.save(T.pattern(k, base, acc, seed=seed), f"pat_{k}_{base[1:]}_{acc[1:]}_{seed % 5}")
    logo = T.save(T.chest_logo("cubeville"), "logo_cubeville") if look.get("logo") else None
    return character(name, loc=loc, skin=look["skin"], shirt=look["shirt"], pants=look["pants"], hat=look.get("hat", "#E8553A"),
                     hat_style=look.get("hat_style", "hair"), hair=look.get("hair", "#2B1B12"), pattern=pat, logo=logo, expr=expr,
                     sleeves=look.get("sleeves", "long"), hair_style=look.get("hair_style"), variant=seed, size=size, extras=extras, kind="robot" if kind == "robot" else "person")


def barbell(rig):
    """Barbell held in both hands for the 'lift' action (rides on the right hand, centred on the body)."""
    from build import empty
    r = empty("barbell", (-1.2, -0.2, -0.05), rig["handR"])
    c = r.constraints.new("COPY_ROTATION"); c.target = rig["root"]
    cyl("bar", 0.07, 4.6, (0, 0, 0), mat("#B8BCC6", rough=0.3, metal=0.9), r, rot=(0, math.pi / 2, 0), n=10)
    for sx in (-2.0, -1.72, 1.72, 2.0):
        cyl("plate", 0.62 if abs(sx) < 1.9 else 0.5, 0.2, (sx, 0, 0), "#23232C" if abs(sx) < 1.9 else "#E8553A", r, rot=(0, math.pi / 2, 0), n=16)
    return r


def crowd_candidates(A, H, rnd):
    """Where bystanders may stand, best first: explicit `spots`, then a fine staggered grid over the set's `zone` rectangles.
    People right behind the hero are hidden by him, so the sides are filled first; nobody stands between hero and camera."""
    pts = list(A.get("spots", []))
    cand = []
    for (x0, x1, y0, y1, z) in A.get("zone", []):
        j = 0; y = y0
        while y <= y1 + 1e-6:
            x = x0 + (0.55 if j % 2 else 0.0)
            while x <= x1 + 1e-6:
                dx = abs(x - H[0]); dy = abs(y - H[1])
                score = dx * 0.75 + dy * 0.6 + (5.0 if dx < 2.6 else 0.0) + (1.5 if dx > 7.5 else 0.0) + rnd.uniform(0, 0.8)
                cand.append((score, (x, y, z))); x += 1.1
            y += 1.1; j += 1
    cand.sort(key=lambda c: c[0])
    return pts + [c[1] for c in cand]


def face_yaw(frm, to):
    return math.atan2(to[0] - frm[0], -(to[1] - frm[1]))


def set_time(set_name, t):
    if set_name in INDOOR: return {"day": "indoor", "indoor": "indoor", "sunset": "sunset", "night": "night"}.get(t, "indoor")
    if set_name == "stage": return "day" if t == "day" else "night"
    return {"indoor": "day"}.get(t, t if t in ("day", "sunset", "night") else "day")


# ---------------------------------------------------------------- render settings
def _split_layout():
    v = env_ = os.environ.get("CV_LAYOUT")
    if v: return v == "split"
    try: return json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json"))).get("layout") == "split"
    except Exception: return False


def set_resolution(sc, preview=False):
    """Output size. Called right after setup_scene too (18-dic): until render_settings ran, the scene was Blender's default
    1920x1080, so every screen-space test made while building the shot (declutter_tags, _sign_rects, mark_spot) projected
    through a LANDSCAPE frustum (AUTO fit gives the 36 mm to the width) instead of the 9:16 one that is rendered."""
    env = os.environ.get
    w, h = (360, 640) if preview else (720, 1280)
    if _split_layout(): w, h = (360, 320) if preview else (720, 640)     # split screen: story on the top half only (9:8)
    if env("CV_RES"): w = int(env("CV_RES")); h = w * 16 // 9
    sc.render.resolution_x, sc.render.resolution_y = w, h


def render_settings(sc, preview=False):
    env = os.environ.get
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = int(env("CV_SAMPLES", 3 if preview else 6))
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.05
    nb = int(env("CV_BOUNCES", 2))
    sc.cycles.max_bounces = nb; sc.cycles.diffuse_bounces = nb; sc.cycles.glossy_bounces = 1
    if env("CV_FASTGI", "REPLACE") != "0":   # after the first bounce, ambient occlusion replaces full GI: ~2x faster, same toy look
        sc.cycles.use_fast_gi = True; sc.cycles.fast_gi_method = env("CV_FASTGI", "REPLACE"); sc.cycles.ao_bounces_render = 1
        if sc.world: sc.world.light_settings.distance = 8.0; sc.world.light_settings.ao_factor = float(env("CV_AO", 1.0))
    sc.cycles.transparent_max_bounces = max(6, int(sc.get("cv_transp", 6)));   # fog cards (set_bridge) ask for more
    sc.cycles.transmission_bounces = 0; sc.cycles.volume_bounces = 0
    sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
    sc.cycles.sample_clamp_indirect = 3.0; sc.cycles.sample_clamp_direct = 12.0
    sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; sc.cycles.denoising_prefilter = 'FAST'
    sc.render.use_persistent_data = True
    # 17-dic 20h (iRender tips + own A/B, 4 sets x 4 frames x 2 runs at 720p): our scenes have few lights, so the light
    # tree only adds overhead: off = 8-17 % less time per frame, PSNR 34-41 dB vs on, same temporal flicker. CV_LIGHTTREE=1 restores it.
    sc.cycles.use_light_tree = env("CV_LIGHTTREE", "0") == "1"
    sc.render.use_motion_blur = env("CV_MBLUR", "1") == "1"; sc.render.motion_blur_shutter = 0.32
    set_resolution(sc, preview)
    sc.render.film_transparent = False
    sc.view_settings.view_transform = env("CV_VIEW", 'Standard'); sc.view_settings.look = env("CV_LOOK", 'None'); sc.view_settings.exposure = float(env("CV_EXPOSURE", 0))
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 94


# ---------------------------------------------------------------- main
RIM = {"day": (520, "#FFF1DC"), "sunset": (650, "#FFB878"), "night": (850, "#B8D2FF")}


def char_rim(sc, roots, track, cam_at, frames, tm, indoor, info):
    """Edge light for the cast only (Cycles light linking): an area light behind the hero, opposite the lens and a bit to
    the side, that lights ONLY the hero and his companions. At night or on a busy set the block silhouette no longer melts
    into the background (1/4-size review 16-dic: purple narrator on a navy sky). No shadows, so walls never block it;
    the set, the crowd and the sky are untouched, cost ~0. It follows hero and camera every 3 frames."""
    objs = []
    for r in roots:
        objs += [o for o in [r] + list(r.children_recursive) if o.type == "MESH"]
    if not objs or not track: return
    coll = bpy.data.collections.new("cv_rim_cast")
    for o in objs:
        try: coll.objects.link(o)
        except Exception: pass
    e, col = RIM.get(tm if tm in RIM else "day")
    d = bpy.data.lights.new("cast_rim", "AREA"); d.energy = e; d.size = 1.6; d.color = tuple(int(col[i:i + 2], 16) / 255 for i in (1, 3, 5))
    try: d.use_shadow = False
    except Exception: pass
    L = bpy.data.objects.new("cast_rim", d); sc.collection.objects.link(L)
    for a_ in ("visible_camera", "visible_glossy", "visible_transmission", "visible_volume_scatter"):      # the lamp itself never shows
        try: setattr(L, a_, False)
        except Exception: pass
    L.light_linking.receiver_collection = coll
    side = 1 if (hash(tuple(round(v, 1) for v in cam_at(1))) & 1) else -1
    for f in list(range(1, frames + 1, 3)) + [frames]:
        hx, hy, hz_ = track[min(frames, max(1, f))][:3]; head = Vector((hx, hy, hz_ + CAM.HEAD))
        c = Vector(cam_at(f)); v = Vector((hx - c.x, hy - c.y, 0.0))
        v = v.normalized() if v.length > 1e-3 else Vector((0, 1, 0))
        sd = Vector((-v.y, v.x, 0.0)) * side
        L.location = head + v * 3.2 + sd * 2.0 + Vector((0, 0, 2.2))
        L.rotation_euler = (head - L.location).to_track_quat("-Z", "Y").to_euler()
        L.keyframe_insert("location", frame=f); L.keyframe_insert("rotation_euler", frame=f)
    info["rim"] = round(e)


def build_shot(spec):
    seed = spec.get("seed", 0); rnd = random.Random(seed)
    frames = int(spec["frames"]); fps = int(spec.get("fps") or FPS); dur = frames / fps
    sc_fps = fps
    t0 = float(spec.get("start", 0.0))
    sc = setup_scene(); sc.render.fps = sc_fps
    if os.environ.get("CV_EARLY_RES", "1") != "0": set_resolution(sc)      # screen-space checks below need the real 9:16 frame
    try: bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    except Exception: pass
    sc.frame_start, sc.frame_end = 1, frames
    set_name = spec.get("set", "street") if spec.get("set") in SETS else "street"
    tm = set_time(set_name, spec.get("time", "day"))
    hs = dict(spec.get("hero", {}) or {}); cs = dict(spec.get("crowd", {}) or {})
    GP = GV.Plan(spec, frames, fps, t0)      # "float": gravity is off in this shot (engine/gravity.py)
    act = hs.get("action", "idle") if hs.get("action") in AC.POSES else "idle"
    act2 = hs.get("action2") if hs.get("action2") in AC.POSES and hs.get("action2") not in AC.TRAVEL + ("sit", "study", "sleep", "swim", "pushup", "fall") else None

    B = Batch()
    before = set(bpy.data.objects)
    set_seed = spec.get("set_seed", seed)
    A = SETS[set_name](sc, B, time=tm, seed=set_seed, opts=dict(hero_sits=act in ("sit", "study"), traffic=act not in AC.TRAVEL and not GP.on, level=spec.get("level"), climb=spec.get("climb"), spot=spec.get("spot"), fog=spec.get("fog"),
                                                                    six=bool(spec.get("float")), sun=spec.get("sun"), lit=spec.get("lit"), wheat=spec.get("wheat"), jam=spec.get("jam"), tilt=spec.get("tilt"), stampede=spec.get("stampede"), extra=spec.get("setopt")))
    if spec.get("mirror", wants_mirror(set_name, set_seed)):       # half of the layouts left<->right (variety between stories)
        mirror_set(B, A, [o for o in bpy.data.objects if o not in before])
    B.flush(set_name)
    festive = spec.get("festive", False) or A.get("festive", False)
    W = CO.World(B.obs, A.get("bounds"))
    H = tuple(A["hero"]); hz = H[2]
    info = dict(set=set_name, time=tm, notes=[], mirror=bool(A.get("mirror")))

    # ---------------- hero placement
    kw = {}; hero_yaw = 0.0; allow = set(); travel = False; seated = False
    if act in ("sit", "study"):
        if A.get("hero_seat"):
            sx, sy, sz, syaw, sh = A["hero_seat"]; H = (sx, sy, sz); hero_yaw = syaw; kw["seat_h"] = sh; seated = True; allow |= {"hero_seat", "desk", "seat"}
        else: act = "think" if act == "study" else "idle"
    if act == "sleep":
        if A.get("bed"): kw["bed"] = A["bed"]; allow |= set(A["bed"].get("tags", ()))
        else: act = "idle"
    if act == "swim":
        if A.get("swim"): kw["water_z"] = A.get("water_z", 0.0); allow.add("water")
        else: act = "wave"
    if act in AC.TRAVEL:
        lanes = A.get("swim") if act == "swim" else A.get("lanes")
        lane = lanes[0] if lanes else None
        speed = {"walk": 3.1, "run": 7.6, "sneak": 1.7, "swim": 2.4}[act]
        if lane:
            x0, y0, x1, y1 = lane; LL = math.hypot(x1 - x0, y1 - y0); ux, uy = (x0 - x1) / LL, (y0 - y1) / LL
            part = spec.get("part") or [0, 1]; k_, n_ = int(part[0]), max(1, int(part[1]))
            L = min(LL, speed * dur * n_) / n_                       # this shot's slice of the whole trip
            end = (x1 + ux * L * (n_ - 1 - k_), y1 + uy * L * (n_ - 1 - k_)); x1, y1 = end
            start = (x1 + ux * L, y1 + uy * L)
            foot = AC.footprint(act, prop=hs.get("prop") if hs.get("prop") in PROP_KINDS else None)
            while act != "swim" and L > 2.5 and not W.path_free(start, end, hz, foot, ignore=allow):
                L -= 0.8; start = (x1 + ux * L, y1 + uy * L)                 # shorten the run until its whole sweep is clear
            if act != "swim" and not W.path_free(start, end, hz, foot, ignore=allow):
                info["notes"].append("lane blocked -> idle"); act = "idle"
            else:
                kw["start"] = start; kw["end"] = end; travel = True
                if act != "swim": W.add_path("hero", start, end, hz, foot)
                H = (end[0], end[1], hz)
        else: act = "idle"
    if act in ("fall", "pushup") and not seated:
        ok = None
        for dyaw in (0.0, 0.5, -0.5, 1.0, -1.0, math.pi):
            if W.free(H[0], H[1], hz, dyaw, AC.footprint(act)): ok = dyaw; break
        if ok is None:
            info["notes"].append(f"{act}: no room -> {'shock' if act == 'fall' else 'huss'}"); act = "shock" if act == "fall" else "huss"
        else: hero_yaw = ok
    if act in ("fall", "pushup", "sleep", "swim") and hs.get("prop") in AC.PROP_PAD: hs.pop("prop")     # nobody falls or swims holding an umbrella
    hprop = hs.get("prop") if hs.get("prop") in PROP_KINDS else None
    if act == "dig": hprop = "shovel"
    if act == "throw": hprop = hprop if hprop in AC.THROWABLE else "pebble"; hs["prop"] = hprop; hs["prop_n"] = 1
    def hero_foot(tight):
        f = AC.footprint(act, tight=tight, seated=False, prop=hprop)
        if act2: f = tuple(max(a, b) for a, b in zip(f, AC.footprint(act2, tight=tight, prop=hprop)))
        return _body_fp(f, hs.get("body"))
    ots_turn = (spec.get("camera") == "ots" and int(cs.get("count", 0) or 0) > 0 and not A.get("audience_front") and not seated
                and not travel and act not in ("sleep", "swim", "fall", "pushup"))
    if ots_turn: hero_yaw = math.pi      # over-the-shoulder: the hero turns to face the crowd behind him, the camera looks past his back
    if act == "throw" and not seated and not ots_turn and os.environ.get("CV_THROW_FLY", "1") != "0":     # throws three-quarter to the lens (face
        side = 1 if rnd.random() < 0.5 else -1                                                              # the lens): the arc crosses the frame
        for sgn in (side, -side):
            if W.free(H[0], H[1], hz, sgn * THROW_YAW, AC.footprint("throw")): side = sgn; break
        hero_yaw = side * THROW_YAW
    if act in AC.TRAVEL + ("sit", "study", "sleep", "swim", "pushup", "fall"): act2 = None
    # ---------------- two-character interaction ("interact": highfive | shake with the first "with" character): the pair turn to
    # each other (3/4 to camera, upstage hands) and the companion is placed so that both hands meet at full reach
    inter = spec.get("interact") if (spec.get("interact") in AC.CONTACT or spec.get("interact") in AC.HUG_PAIR) and spec.get("interact") not in AC.GIVE_PAIR.values() else None; inter_c = None
    gprop = None
    if inter in AC.GIVE_PAIR:       # hand-over: the object travels from the hero's active hand to the partner's (small hand props only)
        gprop = hprop if hprop in GIVE_PROPS else "gift"
    wl0 = [x for x in (spec.get("with") or []) if isinstance(x, dict)]
    if inter and wl0 and not travel and not seated and not ots_turn and act not in ("sleep", "swim", "pushup", "fall", "sit", "study"):
        k0 = wl0[0].get("kind") if wl0[0].get("kind") in KINDS else "person"; hk0 = hs.get("kind") if hs.get("kind") in KINDS else "person"
        s_h, s_c = KINDS[hk0][0], KINDS[k0][0]
        if inter in AC.HUG_PAIR and abs(s_h - s_c) <= 0.08:
            # side hug: both face the camera side by side, the partner HUG_OFF in front so the hero's arm goes behind his back
            def _w(v, yaw): return (v[0] * math.cos(yaw) - v[1] * math.sin(yaw), v[0] * math.sin(yaw) + v[1] * math.cos(yaw), v[2])
            dx, fy = AC.HUG_OFF
            hats = {(wl0[0].get("look") or {}).get("hat_style"), (hs.get("look") or {}).get("hat_style"), (spec.get("hero_look") or {}).get("hat_style")}
            if "veil" in hats: fy += 0.3      # a bridal veil hangs well behind the head
            if hats & {"tophat", "veil"}: dx += 0.35      # wide brims / veils: heads further apart side to side (they turn to the lens)
            fh = AC.footprint(inter, tight=True); fc = tuple(v * max(0.75, s_c) for v in AC.footprint(AC.HUG_PAIR[inter], tight=True))
            for sd, ox, oy in [(sd, sd * k, ky) for (k, ky) in ((-1.15, 0.0), (0.0, 0.0), (-2.3, 0.0), (1.0, 0.0), (-1.15, 1.0), (-3.4, 0.0), (0.0, 1.2)) for sd in rnd.sample((1, -1), 2)]:
                yh = hero_yaw if abs(hero_yaw) < 0.6 else 0.0
                hx, hy = H[0] + ox, H[1] + oy
                o = _w((sd * dx * s_h, -fy * s_h, 0.0), yh); cx, cy = hx + o[0], hy + o[1]
                if W.free(hx, hy, hz, yh, fh) and W.free(cx, cy, hz, yh, fc):
                    act = inter; act2 = None; hero_yaw = yh; hprop = None; H = (hx, hy, hz)
                    inter_c = dict(pos=(cx, cy, hz), yaw=yh, mirror=sd > 0, hmirror=sd < 0, kind=k0); break
        elif inter in AC.CONTACT and abs(s_h - s_c) <= 0.08:
            PHI = math.pi / 2 - 0.5
            def _w(v, yaw): return (v[0] * math.cos(yaw) - v[1] * math.sin(yaw), v[0] * math.sin(yaw) + v[1] * math.cos(yaw), v[2])
            gx, gy = AC.CONTACT_GAP[inter]
            fi = AC.footprint(inter, tight=True, prop=gprop)
            for sd, ox, oy in [(sd, sd * k, ky) for (k, ky) in ((0.0, 0.0), (-1.2, 0.0), (-2.3, 0.0), (1.0, 0.0), (-1.2, 1.0), (-3.4, 0.0), (0.0, 1.2)) for sd in rnd.sample((1, -1), 2)]:
                yh, yc = sd * PHI, -sd * PHI; mh, mc = sd < 0, sd > 0
                hx, hy = H[0] + ox, H[1] + oy
                wh = _w(AC.contact_hand(inter, mh, s_h), yh); wc = _w(AC.contact_hand(inter, mc, s_c), yc)
                cx, cy = hx + wh[0] + sd * gx - wc[0], hy + wh[1] + gy - wc[1]
                if W.free(hx, hy, hz, yh, fi) and W.free(cx, cy, hz, yc, tuple(v * max(0.75, s_c) for v in fi)):
                    act = inter; act2 = None; hero_yaw = yh; hprop = gprop; H = (hx, hy, hz)
                    inter_c = dict(pos=(cx, cy, hz), yaw=yc, mirror=mc, hmirror=mh, kind=k0); break
        if inter_c is None: info["notes"].append(f"{inter}: no room")
    info["interact"] = inter if inter_c else None
    has_with = bool(spec.get("with")) and not travel
    has_tight = has_with and act not in ("fall", "spin", "dance"); foot = hero_foot(has_tight); hero_tight = has_tight      # sharing the frame with other characters: arms go up-forward, not sideways
    if not travel and act not in ("sleep", "swim"):
        if seated: foot = (foot[0], 1.0, 0.9)
        elif not W.free(H[0], H[1], hz, hero_yaw, foot):
            if W.free(H[0], H[1], hz, hero_yaw, hero_foot(True)): foot = hero_foot(True); hero_tight = True
            else:
                q = W.find_spot(H[0], H[1], hz, hero_yaw, foot, rnd) or W.find_spot(H[0], H[1], hz, hero_yaw, hero_foot(True), rnd)
                if q: H = q
                else: info["notes"].append("hero spot crowded")
                if not W.free(H[0], H[1], hz, hero_yaw, foot): foot = hero_foot(True); hero_tight = True
        W.add("hero", H[0], H[1], hz, hero_yaw, foot)

    look_d = dict(HERO); look_d.update(spec.get("hero_look") or {}); look_d.update(hs.get("look", {}) or {})
    custom_look = bool(hs.get("look")) or hs.get("kind") in ("robot", "kid", "elder", "baby")
    hkind = hs.get("kind") if hs.get("kind") in KINDS else "person"
    if hkind == "elder": look_d["hair"] = "#D9D9D9"
    if hkind == "baby": look_d["hat_style"] = "hair"; look_d["pattern"] = None
    import zlib
    hseed = int(spec.get("hero_seed", 1)) if not custom_look else zlib.crc32(json.dumps(hs.get("look"), sort_keys=True).encode()) % 97   # other townspeople get their own hair / shoes
    hex_ = list(KINDS[hkind][1])
    if hs.get("resident"):      # an anonymous neighbour of that floor, always the same one for the same floor
        look_d = dict(HERO); look_d.update(npc_look(random.Random(4000 + int(hs["resident"])), "random", False)); hseed = 40 + int(hs["resident"]); custom_look = True
    if hs.get("wealth") and hkind != "robot":
        look_d, wx = wealth_look(hs["wealth"], random.Random(seed + 5), look_d); hex_ += wx
    if hs.get("cond") in CONDS and hkind != "robot":
        look_d, wx = cond_look(hs["cond"], look_d); hex_ = [e for e in hex_ if not (e == "scarf" and "scarf" in wx)] + wx
    if hs.get("body") in ("fat", "slim") and hkind != "robot": hex_ = [e for e in hex_ if e != "thin"] + [hs["body"]]
    hero = make_char("hero", look_d, H, hs.get("expr", "happy"), seed=hseed, size=KINDS[hkind][0], extras=hex_, kind=hkind)
    hero["root"].rotation_euler.z = hero_yaw
    hfn = GP.add("hero", hero["root"], H, KINDS[hkind][0], 1)
    tag_req = []      # (rig, text, size, tall): numbers floating over heads, made once the camera exists
    tag_switch = None
    crowd_tag_req = []      # bystanders' numbers: dropped if they would overlap a more important plate on screen
    if hs.get("tag") and not A.get("hide_hero"): tag_req.append((hero, hs["tag"], KINDS[hkind][0] * (1.5 if hkind == "baby" else 1.0), look_d.get("hat_style") in ("tophat", "chef", "party", "veil", "helmet", "space")))
    head_drop = (1 - KINDS[hkind][0]) * CAM.HEAD       # a kid's face is lower: the camera and everybody's eyes follow

    # ---------------- companions: the other characters this line talks about stand next to the hero ("with")
    comps = []
    if not travel and act not in ("sleep", "swim", "pushup", "fall") and not ots_turn:
        slots = [(sx * dx, dy) for (dx, dy) in ((3.5, 0.5), (4.2, 0.4), (4.9, 0.6), (3.6, -1.0), (5.6, 0.9), (4.6, -1.8), (4.0, 1.8), (6.4, 0.6), (5.2, 2.4)) for sx in (-1, 1)]
        first = rnd.choice((-1, 1))
        for j, w in enumerate([x for x in (spec.get("with") or []) if isinstance(x, dict)][:2]):
            if j == 0 and inter_c:
                ft = tuple(v * max(0.75, KINDS[inter_c["kind"]][0]) for v in AC.footprint(AC.HUG_PAIR.get(inter, inter), tight=True))
                W.add("with0", inter_c["pos"][0], inter_c["pos"][1], hz, inter_c["yaw"], ft)
                comps.append(dict(pos=inter_c["pos"], yaw=inter_c["yaw"], action=AC.GIVE_PAIR.get(inter, AC.HUG_PAIR.get(inter, inter)), prop=None, kind=inter_c["kind"], spec=w, mirror=inter_c["mirror"])); continue
            wa = w.get("action") if w.get("action") in AC.POSES and w.get("action") not in AC.TRAVEL + ("sleep", "swim", "pushup", "fall", "sit", "study", "spin") else "idle"
            wp = w.get("prop") if w.get("prop") in PROP_KINDS else None
            wk = w.get("kind") if w.get("kind") in KINDS else "person"
            ft = _body_fp(tuple(v * max(0.75, KINDS[wk][0]) for v in AC.footprint(wa, tight=True, prop=wp)), w.get("body")); want = first if j == 0 else -first
            for (dx, dy, turn) in [(q[0], q[1], t_) for t_ in (0.4, 0.0) for q in sorted(slots, key=lambda q: (q[0] * want < 0, slots.index(q)))]:
                x, y = H[0] + dx, H[1] + dy
                yaw = max(-turn, min(turn, face_yaw((x, y), (H[0], H[1]))))
                if W.free(x, y, hz, yaw, ft, pad=0.12):
                    W.add(f"with{j}", x, y, hz, yaw, ft); comps.append(dict(pos=(x, y, hz), yaw=yaw, action=wa, prop=wp, kind=wk, spec=w)); break
            else:
                info["notes"].append(f"no room for companion {j}")
    info["with"] = len(comps)
    group = None
    if comps:
        xs = [H[0]] + [c["pos"][0] for c in comps]; ys = [H[1]] + [c["pos"][1] for c in comps]
        cx = (min(xs) + max(xs)) / 2
        group = (cx - H[0], (sum(ys) / len(ys) - H[1]) * 0.5, (max(xs) - min(xs)) + 5.4)

    # predicted hero track (for camera + crowd look-at) before anything is baked
    def hero_at(f):
        if travel:
            s = min(1.0, (f - 1) / max(1, frames - 1)); a, b = kw["start"], kw["end"]
            return (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s, hz if act != "swim" else kw["water_z"] + 0.3 - CAM.HEAD)
        if act == "sleep": return (A["bed"]["pos"][0] + (-3.9 if A.get("mirror") else 3.9), A["bed"]["pos"][1], A["bed"]["pos"][2] + 0.5 - CAM.HEAD)
        if act == "pushup": return (H[0] + math.sin(hero_yaw) * 2.4, H[1] - math.cos(hero_yaw) * 2.4, hz + 1.5 - CAM.HEAD)
        return (H[0], H[1], H[2] - head_drop)
    if hfn:      # floating hero: the camera follows his head wherever the lift takes it
        _ha = hero_at
        def hero_at(f):
            b = _ha(f); d = GV.head_shift(hfn, f, CAM.HEAD - head_drop); return (b[0] + d[0], b[1] + d[1], b[2] + d[2])
    pred = {f: hero_at(f) + (0.0,) for f in range(1, frames + 1)}
    hero_head = lambda f: (pred[f][0], pred[f][1], pred[f][2] + CAM.HEAD)

    # ---------------- passers-by (background extras strolling across, reserved before the crowd so nobody stands in their way)
    walkers = []
    n_walk = int(spec.get("walkers", -1))
    if n_walk < 0: n_walk = rnd.choice((0, 1, 1, 2)) if A.get("strolls") and frames >= 20 and not A.get("narrow") else 0
    if GP.on: n_walk = 0
    if n_walk:
        wfoot = AC.footprint("walk")
        strolls = list(A.get("strolls", [])); rnd.shuffle(strolls)
        for (wy, wx0, wx1, wz) in strolls * 2:
            if len(walkers) >= n_walk: break
            sp = min(rnd.uniform(2.1, 2.9), (wx1 - wx0 - 0.5) / max(dur, 0.1)); L = sp * dur; d = rnd.choice((-1, 1))
            if sp < 1.3: continue      # stroll too short for this shot: nobody would walk that slowly
            for _ in range(8):
                mid = rnd.uniform(max(wx0 + L / 2, -9.0), min(wx1 - L / 2, 9.0)) if wx1 - wx0 > L + 1 else (wx0 + wx1) / 2
                a, b = (mid - d * L / 2, wy), (mid + d * L / 2, wy)
                if W.path_free(a, b, wz, wfoot, pad=0.15):
                    W.add_path(f"walker{len(walkers)}", a, b, wz, wfoot); walkers.append((a, b, wz)); break
    info["walkers"] = len(walkers)

    # ---------------- crowd placement (positions only)
    n_req = max(0, min(int(cs.get("count", 0) or 0), 26 if GP.on else 16))
    ca = cs.get("action", "idle") if cs.get("action") in AC.POSES else "idle"
    if ca in AC.TRAVEL + ("sleep", "fall", "spin", "pushup", "swim", "study"): ca = "cheer" if ca == "spin" else "idle"
    crowd = []      # dicts: pos, yaw, action, seat
    if n_req:
        seats = list(A.get("seats", []))
        if seats and ca in AC.SEATED_OK:
            for (x, y, z, yaw, sh) in seats:
                if len(crowd) >= n_req: break
                if seated and abs(x - H[0]) < 1.0 and abs(y - H[1]) < 1.0: continue
                a = AC.crowd_variant(ca, rnd) if ca not in ("sit",) else "sit"
                if a not in AC.SEATED_OK: a = ca
                if A.get("narrow") and a not in NARROW_OK: a = "sit"
                sf = (AC.footprint(a, tight=True)[0] if a != "sit" else 1.7, 1.0, 0.9)
                if not W.free(x, y, z, yaw, sf, pad=0.05, ignore=("seat", "desk", "hero_seat")): continue
                crowd.append(dict(pos=(x, y, z), yaw=yaw, action=a, seat=sh)); W.add(f"npc{len(crowd) - 1}", x, y, z, yaw, sf)
        front = bool(A.get("audience_front"))
        for (x, y, z) in crowd_candidates(A, H, rnd):
            if len(crowd) >= n_req: break
            a = AC.crowd_variant(ca, rnd)
            if A.get("narrow") and a not in NARROW_OK: a = "idle"
            cprop = "shovel" if a == "dig" else (cs.get("prop") if cs.get("prop") in PROP_KINDS else None)
            ft = AC.footprint(a, tight=True, prop=cprop)
            yaw = face_yaw((x, y), (H[0], H[1]))
            if not front: yaw = max(-0.95, min(0.95, yaw)) if abs(yaw) < 2.2 else max(-0.5, min(0.5, AC._wrap(yaw - math.pi) * -0.4))
            if cs.get("look_at") == "camera" and not front: yaw *= 0.3
            if a == "dig": yaw = rnd.uniform(-0.75, 0.75)       # diggers work their own patch: the blade never reaches toward the hero
            q = (x, y, z) if W.free(x, y, z, yaw, ft, pad=0.15) else None
            if q is None:
                a = "idle"; ft = AC.footprint(a, tight=True, prop=cprop)     # try a calmer reaction that needs less room
                q = (x, y, z) if W.free(x, y, z, yaw, ft, pad=0.15) else None
            if q is None: continue
            crowd.append(dict(pos=q, yaw=yaw, action=a, seat=None)); W.add(f"npc{len(crowd) - 1}", q[0], q[1], q[2], yaw, ft)
    crowd_pts = [c["pos"] for c in crowd]
    if crowd: info["crowd_acts"] = {a: sum(1 for c in crowd if c["action"] == a) for a in sorted({c["action"] for c in crowd})}
    if GP.on and GP.crowd and GP.crowd["mode"] != "ground" and GP.liftoff is None:
        ch_ = GP.crowd.get("h"); ch_ = sum(ch_) / 2 if isinstance(ch_, (list, tuple)) else float(ch_ or 3.2)
        crowd_pts = [(p_[0], p_[1], p_[2] + ch_) for p_ in crowd_pts]
    info["crowd"] = len(crowd)

    # ---------------- camera
    kind = spec.get("camera", "medium"); move = spec.get("move", "push")
    if act == "swim" and kind != "wide": kind = "top"
    if act == "pushup" and kind in ("top", "ots", "crowd", "full", "low"): kind = "medium"
    if kind == "ots" and not (ots_turn or A.get("audience_front")): kind = "medium"
    if inter_c and kind not in ("medium", "full", "low", "wide", "high"): kind = "full" if kind in ("profile", "dutch") else "medium"     # both faces + the hands in frame
    if comps and kind in ("crowd", "ots", "top"): kind = "medium"
    if "giant" in (spec.get("fx") or []) and spec.get("set") not in INDOOR and kind not in ("wide", "low", "full", "crowd"): kind = "wide"      # the giant only fits in an open frame
    if seated and kind == "low": kind = "dutch"      # a seated hero has a desk/table (laptop, cups) in front: from the floor the lens only sees its underside
    if kind == "high" and spec.get("set") in INDOOR: kind = "full"      # no room above the heads under a ceiling      # the line is about these characters: keep them on screen
    if A.get("force_kind"): kind = A["force_kind"]      # set_bridge "far": the establishing shot is always the wide one
    cp = CAM.plan(kind, move, A, W, pred, crowd_pts, frames, rnd, fps, group=group, hook=bool(spec.get("hook")), hook_k=float(spec.get("hook_k") or 0.55), travel=travel, narrow=bool(A.get("narrow")), floor=hz, swim=(act == "swim"),
                  whip_in=int(spec.get("whip_in", 0) or 0), whip_out=int(spec.get("whip_out", 0) or 0), outro=spec.get("outro"),
                  head_down=act in ("study", "phone", "cry", "facepalm", "huss", "bow", "dig"))
    cam_pos = CAM.positions(cp)
    if A.get("hide_hero"):      # an establishing shot of the place with nobody in it (set_hill spot "far")
        for o in bpy.data.objects:
            q = o; own = False
            while q is not None and not own: own = q.name.startswith("hero"); q = q.parent
            if own:
                if "face" in o.name or o.type == "MESH" and o.animation_data and not o.children:      # face planes blink by keyframing their visibility
                    try: o.animation_data_clear()
                    except Exception: pass
                o.scale = (0.0001, 0.0001, 0.0001)
                o.hide_render = True; o.hide_viewport = True
    cam_at = lambda f: cam_pos[min(len(cam_pos), max(1, f)) - 1]
    if comps:      # group shot: nobody from the crowd may stand between the lens and the people the line is about
        gx, gy = H[0] + group[0], H[1] + group[1]
        for c in crowd:
            for cpos in (cam_pos[0], cam_pos[-1]):
                dx, dy = gx - cpos[0], gy - cpos[1]; L = math.hypot(dx, dy) or 1.0
                px, py = c["pos"][0] - cpos[0], c["pos"][1] - cpos[1]
                al = (px * dx + py * dy) / L; perp = abs(px * dy - py * dx) / L
                if 0 < al < L - 1.6 and perp < 1.1 + 0.2 * al: c["hidden"] = True
    info["camera"] = (cp["kind"], cp["move"], round(cp["cost"], 1))
    if spec.get("outro"): info["outro"] = cp.get("outro")      # which loop outro survived the collision check (None = dropped)

    # ---------------- hero animation
    hero_look_w = 0.0 if act in ("sleep", "swim", "pushup", "study") else (0.9 if cp["kind"] not in ("ots", "crowd", "profile") else 0.5)
    hero_look = cam_at
    if cp["kind"] == "ots" and crowd_pts:      # he looks at the people he is facing
        cc = (sum(p[0] for p in crowd_pts) / len(crowd_pts), sum(p[1] for p in crowd_pts) / len(crowd_pts), crowd_pts[0][2] + CAM.HEAD)
        hero_look = lambda f: cc
    if inter_c and inter in AC.HUG_PAIR:      # side hug = photo pose: both look at the lens (a head turned to the partner would hit the arm)
        hero_look = cam_at; hero_look_w = 0.9
    elif inter_c:       # they look at each other until just after the slap / the shake, then at the camera
        t_sw = max(1, int(round((0.75 - float(spec.get("act_t", 0.0))) * fps)))
        ch = inter_c["pos"]; s_c = KINDS[inter_c["kind"]][0]
        def hero_look(f, ch=ch, s_c=s_c):      # between the partner and the lens: a full profile would hide the face
            if f >= t_sw: return cam_at(f)
            c_ = cam_at(f); p_ = (ch[0], ch[1], ch[2] + CAM.HEAD * s_c); return tuple(a + 0.35 * (b - a) for a, b in zip(p_, c_))
        hero_look_w = 0.9
    speech = spec.get("speech") if (not custom_look and act in TALKY) else None
    track = AC.animate(hero, act, 1, frames, fps, seed=seed, vary=0.0, t0=t0, action2=act2, look=hero_look, look_w=hero_look_w, speech=speech,
                       base=H, base_yaw=hero_yaw, pop=bool(spec.get("hook")) and not spec.get("hook_k"), tight=hero_tight, mirror=bool(inter_c and inter_c["hmirror"]),
                       t_off=float(spec.get("act_t", 0.0)) if act in AC.ONE_SHOT else 0.0, **kw)
    if not A.get("hide_hero"):      # foley on the verb: the edit drops a hit on the exact frame of the landing / bite / slap / step
        sw_ = dur * 0.5 if act2 else dur
        bts = AC.sfx_beats(act, dur, t0, float(spec.get("act_t", 0.0)), kw, hi=min(dur, sw_ + 0.14))
        if act2: bts += AC.sfx_beats(act2, dur, t0, 0.0, kw, lo=sw_, shift=sw_)
        if hs.get("tag") and hs.get("tag2") and frames >= 12:      # 18-dic: the plate changes number on the jump (apex of the first hop) with a coin clink
            jt = [t for t, k in bts if k == "jump"]
            sw_t = (jt[0] + 0.25) if jt else dur * 0.5
            tag_switch = max(2, min(frames - 3, int(round(sw_t * fps)) + 1)); bts = bts + [(round((tag_switch - 1) / fps, 3), "coin")]
            info["tag_switch"] = tag_switch
        info["sfx"] = bts
    key_faces(hero, AC.face_track(hs.get("expr", "happy"), 1, frames, fps, seed=seed, expr2=hs.get("expr2"), speech=speech,
                                  talk=(act == "talk" and not speech and not custom_look) or (custom_look and act == "talk"),
                                  glance=0.0 if act in ("sleep", "cry") else (0.45 if hs.get("expr", "happy") in ("smug", "neutral", "angry", "shock", "scared") else 0.2)), 1, frames)
    pr = hs.get("prop") if not inter_c else None
    if act == "dig" and os.environ.get("CV_DIG_SHOVEL", "1") != "0": pr = "shovel"     # both hands are on the shaft: nothing else fits
    if act == "lift" and not pr: barbell(hero)
    elif pr in PROP_KINDS:
        hand_prop = prop_n(pr, hero, hs["prop_n"]) if int(hs.get("prop_n") or 1) > 1 and pr not in HEAD_PROPS and pr not in AC.PROP_PAD else prop(pr, hero)
        if act == "throw" and hand_prop is not None and os.environ.get("CV_THROW_FLY", "1") != "0":
            fly_throw(hero, pr, hand_prop, track, float(spec.get("act_t", 0.0)), frames, fps, hz, info, indoor=set_name in INDOOR)
    give_from = prop(gprop, hero, side="L" if inter_c["hmirror"] else "R") if (inter_c and gprop) else None
    chalky = (spec.get("setopt") or {}).get("hands") == "chalk" and os.environ.get("CV_CHALK_HANDS", "1") != "0"
    if chalky: chalk_hands(hero)

    chars = {"hero": hero["root"]}; allow_map = {"hero": allow}
    # ---------------- companions animation (they pop in one after another, look at the hero and at the camera)
    for j, c in enumerate(comps):
        w = c["spec"]; lk = dict(HERO); lk.update(npc_look(random.Random(seed * 3 + j + 7), "random", False)); lk.update(w.get("look") or {})
        if w.get("narrator"): lk = dict(HERO); lk.update(spec.get("hero_look") or {})
        if c["kind"] == "elder": lk["hair"] = "#D9D9D9"
        if c["kind"] == "baby": lk["hat_style"] = "hair"; lk["pattern"] = None
        wex = list(KINDS[c["kind"]][1])
        if w.get("wealth") and c["kind"] != "robot": lk, wx_ = wealth_look(w["wealth"], random.Random(seed * 3 + j + 9), lk); wex += wx_
        if w.get("cond") in CONDS and c["kind"] != "robot": lk, wx_ = cond_look(w["cond"], lk); wex = [e for e in wex if e not in wx_] + wx_
        if w.get("body") in ("fat", "slim") and c["kind"] != "robot": wex = [e for e in wex if e != "thin"] + [w["body"]]
        import zlib as _z
        r = make_char(f"with{j}", lk, c["pos"], w.get("expr", "happy"),
                      seed=int(spec.get("hero_seed", 1)) if w.get("narrator") else _z.crc32(json.dumps(w.get("look") or j, sort_keys=True).encode()) % 97,
                      size=KINDS[c["kind"]][0], extras=wex, kind=c["kind"])
        r["root"].rotation_euler.z = c["yaw"]
        GP.add(f"with{j}", r["root"], c["pos"], KINDS[c["kind"]][0], 100 + j)
        if w.get("tag"): tag_req.append((r, w["tag"], KINDS[c["kind"]][0] * (1.5 if c["kind"] == "baby" else 1.0), lk.get("hat_style") in ("tophat", "chef", "party", "veil", "helmet", "space")))
        sw_f = rnd.randint(frames // 3, max(frames // 3 + 1, 2 * frames // 3))
        def wlook(f, sw_f=sw_f, j=j):
            if (f < sw_f) == (j % 2 == 0): return cam_at(f)
            hx, hy, hzz = track[min(frames, max(1, f))][:3]; return (hx, hy, hzz + CAM.HEAD - head_drop)
        if c["action"] in AC.CONTACT or c["action"] in AC.HUG_PAIR.values():      # interaction partner: same timing as the hero, no pop-in, eyes on the hero then the camera
            t_sw = max(1, int(round((0.75 - float(spec.get("act_t", 0.0))) * fps)))
            def wlook(f, t_sw=t_sw):
                if f >= t_sw: return cam_at(f)
                hx, hy, hzz = track[min(frames, max(1, f))][:3]; p_ = (hx, hy, hzz + CAM.HEAD - head_drop); c_ = cam_at(f)
                return tuple(a + 0.35 * (b - a) for a, b in zip(p_, c_))
            if c["action"] in AC.HUG_PAIR.values(): wlook = cam_at
            AC.animate(r, c["action"], 1, frames, fps, seed=seed * 17 + j, vary=0.0, t0=t0, look=wlook, look_w=0.6 if c["action"] in AC.HUG_PAIR.values() else 0.9, base=c["pos"], base_yaw=c["yaw"], tight=True,
                       mirror=c.get("mirror", False), t_off=float(spec.get("act_t", 0.0)), lag=0.11 if c["action"] in ("highfive", "shake") else 0.0)
        else:
            AC.animate(r, c["action"], 1, frames, fps, seed=seed * 17 + j, vary=0.6, t0=t0, look=wlook, look_w=0.85, base=c["pos"], base_yaw=c["yaw"], tight=True,
                       var=rnd.randint(0, 11), delay=0.15 * (j + 1) if c["action"] in AC.ONE_SHOT else 0.0,
                       appear=(0.1 + 0.2 * j) if spec.get("with_in", True) and frames > 14 else None)
        key_faces(r, AC.face_track(w.get("expr", "happy"), 1, frames, fps, seed=seed * 5 + j, expr2=w.get("expr2"), talk=c["action"] == "talk"), 1, frames)
        if c["action"] == "dig" and os.environ.get("CV_DIG_SHOVEL", "1") != "0": prop("shovel", r)
        elif c["prop"]: prop(c["prop"], r)
        if give_from is not None and j == 0:
            hand_over(give_from, prop(gprop, r, side="L" if c.get("mirror") else "R"), AC.CONTACT_T + 0.06 - float(spec.get("act_t", 0.0)), frames, fps)
        chars[f"with{j}"] = r["root"]; allow_map[f"with{j}"] = set()
        if chalky: chalk_hands(r)

    # ---------------- crowd animation
    for i, c in enumerate(crowd):
        if c.get("hidden"): continue
        lk = npc_look(rnd, cs.get("hats", "random"), festive)
        expr = cs.get("expr", "happy")
        if cs.get("mixed_expr") or rnd.random() < 0.25:
            near = {"happy": ("happy", "grin", "laugh"), "laugh": ("laugh", "grin", "happy"), "shock": ("shock", "scared", "shock"), "sad": ("sad", "cry", "neutral"),
                    "angry": ("angry", "neutral", "angry"), "neutral": ("neutral", "calm", "smug"), "calm": ("calm", "happy", "neutral"), "grin": ("grin", "smug", "happy")}
            expr = rnd.choice(near.get(expr, (expr,)))
        ex = [e for e, pr_ in (("glasses", 0.16), ("backpack", 0.3 if set_name in ("classroom", "street", "bus", "park") else 0.0),
                               ("scarf", 0.6 if set_name == "snow" else (0.25 if festive else 0.0))) if rnd.random() < pr_]
        if c["seat"]: ex = [e for e in ex if e != "backpack"]
        if set_name == "floor" and spec.get("level"):      # the neighbours of a floor look as rich or as poor as their floor
            lk, wx_ = wealth_look(spec["level"], rnd, lk); ex = [e for e in ex if e != "backpack"] + wx_
        c_sz = 1.0 if c["seat"] else rnd.uniform(0.88, 1.03)
        if cs.get("size"): c_sz *= max(0.4, min(1.0, float(cs["size"])))      # a crowd of children
        r = make_char(f"npc{i}", lk, c["pos"], expr, seed=rnd.randint(0, 9999), size=c_sz, extras=ex)
        ctags = cs.get("tags")
        near_cam = min(math.hypot(q[0] - c["pos"][0], q[1] - c["pos"][1]) for q in cam_pos[::4] + [cam_pos[-1]])
        if ctags and near_cam > 7.5:      # everybody in this town wears a number (not the ones brushing the lens: a giant tag would fill the frame)
            tv = ctags[i % len(ctags)] if isinstance(ctags, list) else random.Random(seed * 41 + i).choice(FX.TAG_NUMS)
            crowd_tag_req.append((r, tv, c_sz, lk.get("hat_style") in ("tophat", "chef", "party", "veil", "helmet", "space")))
        r["root"].rotation_euler.z = c["yaw"]
        GP.add(f"npc{i}", r["root"], c["pos"], c_sz, seed * 3 + i * 17 + 5)
        glance = rnd.random() < 0.3; g0 = rnd.randint(4, max(5, frames - 8)); g1 = g0 + rnd.randint(8, 16)
        offs = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.2, 0.3))
        def look(f, glance=glance, g0=g0, g1=g1, offs=offs):
            if glance and g0 <= f <= g1: return cam_at(f)
            hx, hy, hzz = track[min(frames, max(1, f - 3))][:3]
            return (hx + offs[0], hy, hzz + CAM.HEAD + offs[1])
        if cs.get("look_at") == "camera": look = cam_at
        delay = rnd.uniform(0.0, 0.42) if c["action"] in AC.CROWD_MIX or c["action"] in AC.ONE_SHOT else 0.0
        AC.animate(r, c["action"], 1, frames, fps, seed=seed * 31 + i, vary=1.0, t0=t0, delay=delay if dur > 1.0 else delay * 0.4, mirror=rnd.random() < 0.5,
                   look=look, look_w=0.85 if c["action"] not in ("phone", "cry", "facepalm") else 0.2, base=c["pos"], base_yaw=c["yaw"],
                   var=rnd.randint(0, 11), seated=c["seat"], seat_h=c["seat"] or 1.35, tight=True)
        key_faces(r, AC.face_track(expr, 1, frames, fps, seed=seed * 7 + i, talk=c["action"] == "talk", glance=0.0 if glance else 0.5), 1, frames)
        if c["action"] == "dig" and os.environ.get("CV_DIG_SHOVEL", "1") != "0": prop("shovel", r)
        elif cs.get("prop") in PROP_KINDS and c["action"] not in ("clap", "phone", "facepalm", "cry", "think", "lift") \
                and not (c["seat"] and cs["prop"] in AC.PROP_PAD): prop(cs["prop"], r)     # no umbrellas / signs for people sitting in rows
        elif c["action"] == "phone": prop("phone", r)
        chars[f"npc{i}"] = r["root"]; allow_map[f"npc{i}"] = {"seat", "desk"} if c["seat"] else set()

    for i, (a, b, wz) in enumerate(walkers):
        lk = npc_look(rnd, "random", festive)
        r = make_char(f"walker{i}", lk, (a[0], a[1], wz), rnd.choice(("happy", "neutral", "calm", "grin")), seed=rnd.randint(0, 9999), size=rnd.uniform(0.9, 1.02),
                      extras=[e for e, pr_ in (("glasses", 0.2), ("backpack", 0.3), ("scarf", 0.6 if set_name == "snow" else 0.0)) if rnd.random() < pr_])
        wlook = (lambda f, i=i: cam_at(f)) if rnd.random() < 0.35 else None      # some glance at the camera as they pass
        AC.animate(r, "walk", 1, frames, fps, seed=seed * 53 + i, vary=1.0, t0=t0, start=a, end=b, base=(a[0], a[1], wz), look=wlook, look_w=0.6)
        key_faces(r, AC.face_track("happy", 1, frames, fps, seed=seed * 11 + i), 1, frames)
        chars[f"walker{i}"] = r["root"]; allow_map[f"walker{i}"] = set()

    cam = CAM.build(sc, cp, focus_fn=hero_head if cp["kind"] not in ("crowd", "wide") else None)
    if not A.get("hide_hero") and os.environ.get("CV_RIM", "1") != "0":
        char_rim(sc, [chars[k] for k in chars if k == "hero" or k.startswith("with")], track, cam_at, frames, tm, set_name in INDOOR, info)
    tag_shift = {}
    if crowd_tag_req or tag_req:
        kept_, dropped_, tag_shift = declutter_tags(tag_req, crowd_tag_req, cam, cp["kind"] in ("closeup", "low"), frames)
        if crowd_tag_req: info["tags_dropped"] = dropped_
        if tag_shift: info["tags_shifted"] = len(tag_shift)
        tag_req = tag_req + kept_
    for k_, (rig_, txt_, sz_, tall_) in enumerate(tag_req):
        two = rig_ is hero and tag_switch and hs.get("tag2")
        FX.tag(rig_, txt_, cam, size=sz_, frames=frames, fps=fps, seed=seed * 13 + k_, tall=tall_, close=cp["kind"] in ("closeup", "low"),
               shift=tag_shift.get(k_, (0.0, 0.0, 0.0)), text2=hs.get("tag2") if two else None, switch=tag_switch if two else None)
    info["tags"] = len(tag_req)

    # ---------------- effects
    fxs = list(spec.get("fx", []) or [])
    if act in ("shock", "scared") and "exclaim" not in fxs and not custom_look and frames >= 16: fxs.append("exclaim")
    if act in AC.HUG_PAIR: fxs = ["hearts" if f in FX.FLOATING else f for f in fxs if f not in ("exclaim", "question")]    # the partner's head is next to his: hearts float up between them
    ceil = A["bounds"][4] + 0.6 if A.get("bounds") else None
    for fx in fxs:
        if fx in FX.FALLING: FX.fall(fx, frames, (H[0], H[1], hz), rnd, fps, t0=t0, ceiling=ceil, area=(9, 7) if not A.get("narrow") else (3.5, 8))
        elif fx in ("exclaim", "question"):
            tg_ = any(t_[0] is hero for t_ in tag_req); sp_ = None
            if os.environ.get("CV_MARK_SPOT", "1") != "0":
                try: sp_, k_, bad_ = mark_spot(hero, cam, frames, tg_); info["mark"] = (k_, bad_)
                except Exception as e: print("[director] mark_spot skipped:", e)
            FX.floaters(fx, frames, hero, rnd, fps, tagged=tg_, spot=sp_)
        elif fx in FX.FLOATING: FX.floaters(fx, frames, hero, rnd, fps, tagged=any(t_[0] is hero for t_ in tag_req))
    if "giant" in fxs and spec.get("set") not in INDOOR:      # the town lives in a terrarium: a giant looks in through the glass behind the skyline
        gl = dict(skin="#F6C27E", shirt="#E8553A", pants="#2F4A7A", hat="#2B1B12", hat_style="hair", hair="#5A3A1E")
        G = make_char("giant", gl, (H[0] + 16, H[1] + 100, hz - 52), "happy", seed=3, size=22.0)
        key_faces(G, AC.face_track("happy", 1, frames, fps, seed=77), 1, frames)
        g = G["root"]; g.rotation_euler = (-0.2, 0, 0)
        for f in range(1, frames + 1, 3):
            t = (f - 1) / fps
            g.location = (H[0] + 16 + math.sin(t * 0.9) * 3.0, H[1] + 100 - min(1.0, t / 1.2) * 8, hz - 52 + min(1.0, t / 1.2) * 14 + math.sin(t * 1.7) * 0.8)
            g.keyframe_insert("location", frame=f)
        gm = mat("#BFE9FF", rough=0.05)
        try:
            bs = gm.node_tree.nodes.get("Principled BSDF"); bs.inputs["Alpha"].default_value = 0.10
        except Exception: pass
        box("glass", (420, 0.6, 260), (H[0], H[1] + 66, hz + 120), None, material=gm)
        for gx in (-170, -85, 85, 170): box("glassbar", (2.2, 1.4, 260), (H[0] + gx, H[1] + 65, hz + 120), "#DDE6EE")
        box("glassrail", (420, 1.4, 2.2), (H[0], H[1] + 65, hz + 70), "#DDE6EE")
    for amb in A.get("ambient", []):
        if amb == "snow" and "snow" in fxs: continue
        FX.ambient(amb, frames, (H[0], H[1], hz), random.Random(spec.get("set_seed", seed)), fps, t0=t0, bounds=A.get("bounds"))
    if A.get("traffic"): FX.traffic(A["traffic"], frames, fps, t0)
    if A.get("spin"): FX.spinners(A["spin"], frames, fps, t0, maker=(_gear if A.get("spin_maker") == "gear" else None))      # set_clock "gears": the twelve gears turn
    if GP.on:
        GP.hero_base = H; GP.hero_rig = hero; GP.bake(); info["float"] = len(GP.items)
        if GP.liftoff is not None and 0.0 <= float(GP.liftoff) < dur - 0.05:      # everybody leaves the ground: one swish on that frame
            info["sfx"] = sorted(list(info.get("sfx") or []) + [(round(float(GP.liftoff), 3), "swish")])
    sc["cv_info"] = json.dumps(info)
    return sc, dict(chars=chars, obs=B.obs, allow=allow_map, info=info, cam=cam, world=W, track=track, hero=hero)


def run_audit(sc, ctx, frames):
    fs = sorted(set([1, frames] + [1 + int(k * (frames - 1) / 5) for k in range(1, 5)]))
    found = CO.audit(sc, ctx["chars"], ctx["obs"], fs, allow=ctx["allow"])
    cam = ctx["cam"]; W = ctx["world"]
    for f in fs:
        sc.frame_set(f)
        p = tuple(cam.matrix_world.translation)
        ins = W.point_inside(p, 0.3)
        if ins: found.append((f, "camera", ins, 0.3))
        for n, r in ctx["chars"].items():
            c = r.matrix_world.translation
            if math.hypot(p[0] - c.x, p[1] - c.y) < 1.4 and c.z - 0.3 < p[2] < c.z + 5.0: found.append((f, "camera", n, 1.4))
    return found


def main():
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]
    preview = "--preview" in sys.argv
    only = None
    if "--frames" in sys.argv:  # e.g. --frames 1-48  (render a sub-range, for parallel jobs)
        a, b = sys.argv[sys.argv.index("--frames") + 1].split("-"); only = (int(a), int(b))
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    try:
        sc, ctx = build_shot(spec)
    except Exception:
        # Safety net for production: never lose a shot to an unexpected combination. Log it and shoot a plain version
        # (same set, time, length and look; hero idle, no crowd, no effects) so the video still has its frames.
        import traceback
        print(f"[director] ERROR building {spec.get('id', '?')}, falling back to a plain shot:\n{traceback.format_exc()}", flush=True)
        if "--audit" in sys.argv: raise
        plain = {k: spec[k] for k in ("set", "time", "frames", "fps", "seed", "set_seed", "hero_look", "hero_seed", "id", "start", "festive", "whip_in", "whip_out") if k in spec}
        plain.update(hero={"action": "idle", "expr": (spec.get("hero") or {}).get("expr", "happy")}, crowd={"count": 0}, camera="medium", move="push")
        try:
            sc, ctx = build_shot(plain)
        except Exception:
            print(f"[director] ERROR again ({traceback.format_exc().splitlines()[-1]}): using the street set", flush=True)
            plain["set"] = "street"; plain["time"] = "day"
            sc, ctx = build_shot(plain)
    render_settings(sc, preview)
    print(f"[director] built {spec.get('id', '?')} in {time.time() - t0:.1f}s {ctx['info']}")
    if "--audit" in sys.argv:
        found = run_audit(sc, ctx, int(spec["frames"]))
        print(f"[audit] {spec.get('id', '?')} {len(found)} intersections {found[:12]}")
        json.dump(dict(id=spec.get("id"), info=ctx["info"], found=found), open(os.path.join(out, "audit.json"), "w"))
        if "--still" not in sys.argv and "--strip" not in sys.argv: return
    if only: sc.frame_start, sc.frame_end = only
    try:      # foley beats of the hero's action (shot seconds) for assemble.action_sounds
        json.dump(ctx["info"].get("sfx", []), open(os.path.join(out, "sfx.json"), "w"))
    except Exception as e:
        print("[director] sfx.json skipped:", e)
    try:      # readable set signs on screen (frames 1 and middle; x right, y up, 0..1): the badge in captions.py steps aside
        os.makedirs(out, exist_ok=True)
        fm = max(1, int(spec["frames"]) // 2); sr = _sign_rects(ctx["cam"], [1, fm], sc)
        rects_ = [list(map(lambda v: round(v, 3), r_)) for f_ in (1, fm) for r_ in sr[f_]]
        if MARK_RECT[0] and ctx["info"].get("mark"):
            rects_.append(MARK_RECT[0])        # the "!"/"?" beside the head: the badge steps aside from it too (18-dic backlog)
        json.dump(rects_, open(os.path.join(out, "signs.json"), "w"))
        sc.frame_set(1)
    except Exception as e:
        print("[director] signs.json skipped:", e)
    try:      # hero head on screen per frame: the flash-forward hook avoids windows where it sits behind the headline
        if ctx.get("hero") and os.environ.get("CV_HEAD_TRACK", "1") != "0":
            json.dump(head_track(ctx["hero"], ctx["cam"], int(spec["frames"])), open(os.path.join(out, "head.json"), "w"))
    except Exception as e:
        print("[director] head.json skipped:", e)
    if "--strip" in sys.argv:       # N evenly spaced stills (to eyeball the motion)
        n = int(sys.argv[sys.argv.index("--strip") + 1]); F = int(spec["frames"])
        for k in range(n):
            f = 1 + round(k * (F - 1) / max(1, n - 1)); sc.frame_set(f)
            sc.render.filepath = os.path.join(out, f"strip_{k:02d}.jpg"); bpy.ops.render.render(write_still=True)
    elif "--still" in sys.argv:
        f = max(1, int(spec["frames"]) // 2)
        if "--at" in sys.argv: f = int(sys.argv[sys.argv.index("--at") + 1])
        sc.frame_set(f)
        sc.render.filepath = os.path.join(out, "still.jpg"); bpy.ops.render.render(write_still=True)
    else:
        sc.render.filepath = os.path.join(out, "f_")
        bpy.ops.render.render(animation=True)
    print(f"[director] {spec.get('id', '?')} done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
