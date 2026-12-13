"""Director: turns one shot description (JSON) into rendered frames.

Usage:  python director.py shot.json OUT_DIR [--preview]
shot.json = {"set", "time", "frames", "fps", "seed", "hero": {...}, "crowd": {...}, "camera", "move", "fx": [...]}
"""
import sys, os, json, math, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Euler
import textures as T
from build import setup_scene, character, set_expr, prop, box, empty, mat, hexcol, plane
from sets import SETS, emissive
from actions import ACTIONS

FPS = 24

# ---------------------------------------------------------------- looks
SKINS = ["#F6C27E", "#E9B07A", "#C98B5A", "#8D5A3B", "#FAD4A6", "#B87A4B"]
SHIRTS = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#F4A7C0", "#3FB6A8", "#FF8C3A", "#C8323C", "#2E2E3A", "#FFFFFF"]
PANTS = ["#2F4A7A", "#3A3A48", "#5A3A1E", "#2E2E3A", "#4A6FA5", "#6B6B6B"]
HAIRS = ["#2B1B12", "#5A3A1E", "#E0B43A", "#1E1E22", "#B5541E", "#D9D9D9"]
PATTERNS = [None, None, "stripes", "dots", "stars", "checker"]

HERO = dict(skin="#F6C27E", shirt="#2F5BD3", pants="#2F5BD3", hat="#2F5BD3", hat_style="beanie",
            pattern=("stars", "#2F5BD3", "#FFD43B"), logo=False)


def hero_look_for(seed):
    """A different narrator outfit for every story (same within the story)."""
    rnd = random.Random(seed)
    shirt = rnd.choice(SHIRTS); accent = rnd.choice([c for c in SHIRTS if c != shirt])
    pk = rnd.choice([None, "stripes", "dots", "stars", "checker"])
    return dict(skin=rnd.choice(SKINS), shirt=shirt, pants=rnd.choice(PANTS), hat=rnd.choice(SHIRTS),
                hat_style=rnd.choice(["beanie", "cap", "hair", "hair", "none"]), hair=rnd.choice(HAIRS),
                pattern=[pk, shirt, accent] if pk else None, logo=False)


def npc_look(rnd, hats="random", festive=False):
    shirt = rnd.choice(SHIRTS)
    accent = rnd.choice([c for c in SHIRTS if c != shirt])
    pk = rnd.choice(PATTERNS + (["knit", "knit"] if festive else []))
    hat_style = {"party": "party", "none": rnd.choice(["hair", "none"]), "random": rnd.choice(["hair", "hair", "cap", "beanie", "none"])}.get(hats, "hair")
    if festive and rnd.random() < 0.4: hat_style = "party"
    return dict(skin=rnd.choice(SKINS), shirt=shirt, pants=rnd.choice(PANTS), hat=rnd.choice(SHIRTS),
                hat_style=hat_style, hair=rnd.choice(HAIRS), pattern=(pk, shirt, accent) if pk else None)


def make_char(name, look, loc, expr, seed=0):
    pat = None
    if look.get("pattern"):
        k, base, acc = look["pattern"]
        pat = T.save(T.pattern(k, base, acc, seed=seed), f"pat_{k}_{base[1:]}_{acc[1:]}_{seed % 5}")
    logo = T.save(T.chest_logo("cubeville"), "logo_cubeville") if look.get("logo") else None
    return character(name, loc=loc, skin=look["skin"], shirt=look["shirt"], pants=look["pants"], hat=look.get("hat", "#E8553A"),
                     hat_style=look.get("hat_style", "hair"), hair=look.get("hair", "#2B1B12"), pattern=pat, logo=logo, expr=expr)


WALKABLE = ("ground", "road", "stripe", "walk_", "floor", "rug", "mat", "path", "stage", "bleach", "step", "skirting",
            "back", "left", "right", "ceiling", "backdrop", "banner", "board", "window", "poster", "sign", "mirror", "fx", "flower", "chalk", "screenglow")


def obstacles():
    """XY boxes (with height range) of everything a character must not stand inside."""
    from mathutils import Vector
    obs = []
    for o in bpy.data.objects:
        if o.type != 'MESH' or any(o.name.startswith(w) for w in WALKABLE): continue
        if o.parent and o.parent.name.startswith(("hero", "npc")): continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        xs = [v.x for v in bb]; ys = [v.y for v in bb]; zs = [v.z for v in bb]
        if max(zs) - min(zs) < 0.12: continue
        obs.append((min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
    return obs


def blocked(p, obs, others=(), pad=0.75, other_gap=1.9):
    x, y, z = p
    for (x0, x1, y0, y1, z0, z1) in obs:
        if z1 < z + 0.3 or z0 > z + 4.0: continue
        if x0 - pad < x < x1 + pad and y0 - pad < y < y1 + pad: return True
    return any((x - o[0]) ** 2 + (y - o[1]) ** 2 < other_gap ** 2 for o in others)


def free_spot(p, obs, others, rnd, tries=40):
    if not blocked(p, obs, others): return p
    for k in range(tries):
        r = 0.8 + k * 0.25; a = rnd.uniform(0, 6.283)
        q = (p[0] + r * math.cos(a), p[1] + abs(r * math.sin(a)) * 0.8, p[2])
        if not blocked(q, obs, others): return q
    return None


def face_towards(rig, target):
    x, y = rig["root"].location.x, rig["root"].location.y
    rig["root"].rotation_euler.z = math.atan2(target[0] - x, -(target[1] - y))


# ---------------------------------------------------------------- camera
def _look(cam, loc, target):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def camera_shot(sc, kind, move, H, anchors, crowd_c, frames, rnd):
    hx, hy, hz = H
    presets = {
        "closeup": ((0.4, -5.0, 3.9), (0, 0, 3.6), 30, 2.2),
        "medium":  ((0.9, -9.5, 3.9), (0, 0, 2.7), 28, 3.2),
        "full":    ((1.2, -14.0, 3.6), (0, 0, 2.4), 26, 4.5),
        "low":     ((0.9, -5.2, 0.9), (0, 0, 3.4), 22, 2.8),
        "top":     ((0.0, -3.5, 13.5), (0, 0, 1.0), 24, 5.0),
        "ots":     ((2.6, 6.0, 5.2), None, 28, 4.0),
    }
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    if kind == "wide":
        wt = anchors.get("wide_target", (0, 6, 2))
        if anchors.get("indoor"):
            loc = (wt[0] + 2.5, -4.2, 6.2); tgt = (wt[0], wt[1], 2.0); lens, fs = 16, 8.0
        else:
            loc = (wt[0] + 3, wt[1] - 22, wt[2] + 6.5); tgt = wt; lens, fs = 24, 8.0
    elif kind == "crowd" and crowd_c:
        cx, cy, cz = crowd_c
        if anchors.get("crowd_faces_away"):
            loc = (cx + 1, cy + 9, cz + 4.0); tgt = (cx, cy, cz + 2.8)
        else:
            loc = (cx + 1, cy - 9.5, cz + 3.6); tgt = (cx, cy, cz + 2.9)
        lens, fs = 28, 4.0
    else:
        kind = kind if kind in presets else "medium"
        off, toff, lens, fs = presets[kind]
        if kind == "top" and anchors.get("indoor"):
            off, lens = (0.0, -2.5, 7.2), 14
        loc = (hx + off[0], hy + off[1], hz + off[2])
        if kind == "ots":
            tgt = (crowd_c[0], crowd_c[1], crowd_c[2] + 2.6) if crowd_c else (hx, hy - 10, 2.5)
            if crowd_c and crowd_c[1] < hy:  # crowd in front of hero (stage): camera between hero and backdrop
                loc = (hx + 2.2, hy + 3.0, hz + 4.6)
        else:
            tgt = (hx + toff[0], hy + toff[1], hz + toff[2])
    cam.data.lens = lens
    cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = fs
    loc, tgt = Vector(loc), Vector(tgt)
    cam.data.dof.focus_distance = (tgt - loc).length
    d = (tgt - loc); side = d.cross(Vector((0, 0, 1))).normalized()
    for f in range(1, frames + 1, 2):
        p = (f - 1) / max(1, frames - 1); e = p * p * (3 - 2 * p)
        l = loc.copy(); t = tgt.copy()
        if move == "push": l = loc + d * 0.18 * e
        elif move == "pull": l = loc - d * 0.18 * e
        elif move == "left": l = loc + side * 1.4 * e; t = tgt + side * 0.6 * e
        elif move == "right": l = loc - side * 1.4 * e; t = tgt - side * 0.6 * e
        elif move == "orbit":
            a = (e - 0.5) * 0.35; r = l - tgt
            l = tgt + Vector((r.x * math.cos(a) - r.y * math.sin(a), r.x * math.sin(a) + r.y * math.cos(a), r.z))
        amp = 0.05 if move == "shake" else 0.012
        n = Vector((math.sin(f * 0.37 + 1) + math.sin(f * 0.91), math.sin(f * 0.53 + 2) + math.sin(f * 1.13), math.sin(f * 0.29) * 0.5)) * amp
        _look(cam, l + n, t)
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
    return cam


# ---------------------------------------------------------------- effects
def fx_fall(kind, frames, center, rnd, count=120):
    cols = {"confetti": ["#E8553A", "#FFD43B", "#3A6FE8", "#3BB273", "#8E5AC8", "#F4A7C0"], "money_rain": ["#3BB273", "#56C98A"],
            "snow": ["#FFFFFF"]}[kind]
    cx, cy, cz = center
    for i in range(count):
        size = (0.18, 0.02, 0.28) if kind == "confetti" else ((0.9, 0.02, 0.45) if kind == "money_rain" else (0.14, 0.14, 0.14))
        o = box("fx", size, (0, 0, 0), rnd.choice(cols))
        x, y = cx + rnd.uniform(-9, 9), cy + rnd.uniform(-5, 7)
        z0 = cz + rnd.uniform(5, 13); speed = rnd.uniform(1.8, 3.2) if kind != "snow" else rnd.uniform(0.8, 1.4)
        o.location = (x, y, z0); o.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))
        o.keyframe_insert("location", frame=1); o.keyframe_insert("rotation_euler", frame=1)
        dur = frames / FPS
        o.location = (x + rnd.uniform(-1, 1), y, z0 - speed * dur * 2.2)
        o.rotation_euler = (o.rotation_euler.x + rnd.uniform(4, 10), o.rotation_euler.y + rnd.uniform(3, 8), o.rotation_euler.z)
        o.keyframe_insert("location", frame=frames); o.keyframe_insert("rotation_euler", frame=frames)
        for fc in o.animation_data.action.fcurves if hasattr(o.animation_data.action, "fcurves") else []:
            for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'


def fx_float(kind, frames, rig, rnd):
    """Rising zzz / hearts / sweat drops around the hero's head."""
    n = rig["neck"]
    for i in range(3 if kind != "sweat" else 4):
        if kind == "zzz":
            bpy.ops.object.text_add(location=(0, 0, 0)); o = bpy.context.active_object
            o.data.body = "Z"; o.data.extrude = 0.05; o.data.size = 0.6 + 0.2 * i
            o.data.materials.append(mat("#FFFFFF")); o.rotation_euler.x = math.pi / 2
            start = Vector((0.9 + 0.3 * i, -0.4, 1.2 + 0.5 * i)); end = start + Vector((0.6, 0, 1.6))
        elif kind == "hearts":
            o = box("heart", (0.35, 0.1, 0.35), (0, 0, 0), "#FF4D6D", bevel=0.12)
            o.rotation_euler.y = math.pi / 4
            start = Vector((rnd.uniform(-0.8, 0.8), -0.5, 1.2)); end = start + Vector((rnd.uniform(-0.5, 0.5), 0, 2.0))
        else:  # sweat
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1); o = bpy.context.active_object
            o.scale.z = 1.5; o.data.materials.append(mat("#7FD3F5"))
            s = 1 if i % 2 else -1
            start = Vector((0.6 * s, -0.4, 1.0)); end = start + Vector((0.9 * s, -0.2, -0.4))
        o.parent = n
        delay = i * 8
        o.location = start; o.scale = (0.01, 0.01, 0.01) if kind != "sweat" else o.scale
        o.keyframe_insert("location", frame=1 + delay); o.keyframe_insert("scale", frame=1 + delay)
        o.scale = (1, 1, 1) if kind != "sweat" else (1, 1, 1.5)
        o.keyframe_insert("scale", frame=6 + delay)
        o.location = end; o.keyframe_insert("location", frame=min(frames, 30 + delay))


# ---------------------------------------------------------------- render settings
def render_settings(sc, preview=False):
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 3 if preview else 6
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.05
    sc.cycles.max_bounces = 2; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 1
    sc.cycles.transparent_max_bounces = 6; sc.cycles.transmission_bounces = 0; sc.cycles.volume_bounces = 0
    sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; sc.cycles.denoising_prefilter = 'FAST'
    sc.render.use_persistent_data = True
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.35
    sc.render.resolution_x, sc.render.resolution_y = (360, 640) if preview else (540, 960)
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 94
    sc.render.fps = FPS


# ---------------------------------------------------------------- main
def build_shot(spec):
    seed = spec.get("seed", 0); rnd = random.Random(seed)
    frames = int(spec["frames"])
    sc = setup_scene()
    set_name = spec.get("set", "street") if spec.get("set") in SETS else "street"
    anchors = SETS[set_name](sc, time=spec.get("time", "day"), seed=spec.get("set_seed", seed))
    sc.frame_start, sc.frame_end = 1, frames
    festive = spec.get("festive", False)

    # the hero's own desk only exists when he is sitting at it
    if anchors.get("hero_desk") and (spec.get("hero") or {}).get("action") not in ("sit", "study"):
        for root in anchors["hero_desk"]:
            for o in [root] + list(root.children_recursive):
                bpy.data.objects.remove(o, do_unlink=True)
    # hero
    H = tuple(anchors["hero"])
    hs = spec.get("hero", {}) or {}
    look = dict(HERO); look.update(spec.get("hero_look") or {}); look.update(hs.get("look", {}))
    hero = make_char("hero", look, H, hs.get("expr", "happy"), seed=1)
    face_towards(hero, (H[0], H[1] - 10))
    if hs.get("prop"):
        pr = prop(hs["prop"], hero)
        if pr is not None and hs.get("action") in ("cheer", "jump", "dance", "spin", "wave") and pr.parent == hero["handR"]:
            pr.rotation_euler.x += math.pi  # arm is raised: keep the prop upright
    act = ACTIONS.get(hs.get("action", "idle"), ACTIONS["idle"])
    kw = {}
    if hs.get("action") in ("sit", "study"):
        if "desk_chair" in anchors:
            dc = anchors["desk_chair"]; hero["root"].location = (dc[0], dc[1], 0); hero["root"].rotation_euler.z = 0
            H = (dc[0], dc[1], 0)
    if hs.get("action") == "sleep" and "bed" in anchors: kw["bed"] = anchors["bed"]
    if hs.get("action") in ("walk", "run"):
        L = 4 if hs["action"] == "walk" else 8
        obs0 = obstacles()
        path_ok = all(not blocked((H[0], H[1] + L * t / 10, H[2]), obs0, pad=0.6) for t in range(11))
        if path_ok:
            kw["start"] = (H[0], H[1] + L); kw["end"] = (H[0], H[1] - 1)
        else:
            kw["start"] = (H[0] - L, H[1]); kw["end"] = (H[0] + 0.5, H[1])
    act(hero, 1, frames, FPS, phase=0.0, **kw)
    if hs.get("expr2"):
        set_expr(hero, hs.get("expr", "happy"), 1); set_expr(hero, hs["expr2"], max(2, frames // 2))

    # crowd
    cs = spec.get("crowd", {}) or {}
    n = max(0, min(int(cs.get("count", 0)), len(anchors["crowd"])))
    pts = list(anchors["crowd"]); rnd.shuffle(pts)
    if anchors.get("seated"):
        pts.sort(key=lambda p: p[1])
    crowd_c = None
    if n:
        obs = obstacles(); placed = [H]; ok = []
        for p in pts:
            q = free_spot(p, obs, placed, rnd) if not anchors.get("seated") else p
            if q is None: continue
            ok.append(q); placed.append(q)
            if len(ok) >= n: break
        pts = ok; n = len(pts)
    if n:
        crowd_c = (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)
        for i, p in enumerate(pts):
            lk = npc_look(rnd, cs.get("hats", "random"), festive)
            expr = cs.get("expr", "happy")
            if cs.get("mixed_expr"): expr = rnd.choice(["happy", "laugh", "grin", "shock", "calm"])
            r = make_char(f"npc{i}", lk, p, expr, seed=i)
            if anchors.get("crowd_faces_away"): face_towards(r, (H[0], H[1]))
            else: face_towards(r, (H[0], H[1] - 6) if cs.get("look_at") != "camera" else (p[0], p[1] - 10))
            ca = cs.get("action", "idle")
            if anchors.get("seated") and ca in ("idle", "stare", "talk", "laugh", "phone"): ca = "sit" if ca != "phone" else "phone"
            if anchors.get("seated") and ca in ("sit", "study"):
                r["root"].rotation_euler.z = math.pi * 0 + math.atan2(0, 1)  # face the board (+Y is board) -> back to camera
                r["root"].rotation_euler.z = math.pi
            if cs.get("prop"):
                pr = prop(cs["prop"], r)
                if pr is not None and ca in ("cheer", "jump", "dance", "spin", "wave") and pr.parent == r["handR"]:
                    pr.rotation_euler.x += math.pi
            ACTIONS.get(ca, ACTIONS["idle"])(r, 1, frames, FPS, phase=rnd.uniform(0, 3))

    # camera
    camera_shot(sc, spec.get("camera", "medium"), spec.get("move", "push"), H, anchors, crowd_c, frames, rnd)

    # fx
    for fx in spec.get("fx", []) or []:
        if fx in ("confetti", "money_rain", "snow"): fx_fall(fx, frames, H, rnd)
        elif fx in ("zzz", "hearts", "sweat"): fx_float(fx, frames, hero, rnd)
    return sc


def main():
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]
    preview = "--preview" in sys.argv
    only = None
    if "--frames" in sys.argv:  # e.g. --frames 1-48  (render a sub-range, for parallel jobs)
        a, b = sys.argv[sys.argv.index("--frames") + 1].split("-"); only = (int(a), int(b))
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    sc = build_shot(spec)
    render_settings(sc, preview)
    if only: sc.frame_start, sc.frame_end = only
    if "--still" in sys.argv:
        sc.frame_set(max(1, int(spec["frames"]) // 2))
        sc.render.filepath = os.path.join(out, "still.jpg"); bpy.ops.render.render(write_still=True)
    else:
        sc.render.filepath = os.path.join(out, "f_")
        bpy.ops.render.render(animation=True)
    print(f"[director] {spec.get('id', '?')} done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
