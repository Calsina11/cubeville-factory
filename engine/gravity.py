"""Gravity off ("In this town, gravity turns off at 6 PM", 17-dic).

A shot may carry "float": {...}. Everybody (and loose things) then hang in the air. The existing animation is not touched:
the lift, the sway and the tumble are keyed on the roots' DELTA transforms, on top of whatever the action bakes.

  "float": {
    "hero":  "tied" | "loose" | "ground" | {"mode": ..., "h": 3.2, "flip": true, "rise": [h0, h1]},
    "with":  same (all companions), or a list with one entry per companion
    "crowd": same (default: the hero's mode without rise/flip)
    "liftoff": 0.6        seconds into the shot at which gravity goes off (before it everybody stands on the ground)
    "junk": ["car", "bench", ...]   loose things floating around;   "junk_tied": true -> on ropes too
    "junk_n": 8           how many (cycled from the list)       "junk_far": true -> spread over a huge volume (sky set)
  }
  modes: tied   = hangs on a rope knotted to the belt and pegged to the ground (hovers at h)
         loose  = no rope: hovers at h; with "rise" climbs from h0 to h1 during the shot; with "liftoff" keeps accelerating up
         ground = stays on the floor (the rope lies slack)
"""
import math, random
import bpy
from mathutils import Euler, Vector
from build import Batch, empty, box, cyl, sphere, mat
import kit as K

BELT = 1.72          # belt height in the character's own frame (hips 1.6 + belt)
ROPE = "#D9B77A"


def _cfg(v, default=None):
    if v is None: v = default
    if v is None: return None
    if isinstance(v, str): v = {"mode": v}
    v = dict(v)
    if v.get("mode") not in ("tied", "loose", "ground"): v["mode"] = "tied"
    return v


def _smooth(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)


class Plan:
    def __init__(self, spec, frames, fps, t0):
        fl = spec.get("float") or {}
        self.on = bool(fl); self.fl = fl; self.frames = frames; self.fps = fps; self.t0 = t0; self.dur = frames / fps
        self.liftoff = fl.get("liftoff")
        self.hero = _cfg(fl.get("hero"), "tied") if self.on else None
        cdef = None
        if self.hero: cdef = {"mode": self.hero["mode"] if self.hero["mode"] != "ground" else "tied"}
        self.crowd = _cfg(fl.get("crowd"), cdef) if self.on else None
        w = fl.get("with")
        self.withs = [_cfg(x, cdef) for x in w] if isinstance(w, list) else [_cfg(w, cdef)] * 2
        self.items = []      # (root, base, size, cfg, fn)

    def cfg_for(self, name):
        if not self.on: return None
        if name == "hero": return self.hero
        if name.startswith("with"):
            j = int(name[4:] or 0); return self.withs[min(j, len(self.withs) - 1)]
        if name.startswith("walker"): return None
        return self.crowd

    def fn(self, cfg, seed, size=1.0):
        """frame -> ((dx, dy, dz), (rx, ry, rz)) for one floater. Depends on story time, so the sway continues across cuts."""
        r = random.Random(seed * 7919 + 13)
        mode = cfg["mode"]
        h = cfg.get("h")
        h = r.uniform(float(h[0]), float(h[1])) if isinstance(h, (list, tuple)) else (float(h) if h is not None else r.uniform(2.3, 4.4))
        ph = [r.uniform(0, 6.28) for _ in range(6)]; sp = r.uniform(0.8, 1.25)
        flip = bool(cfg.get("flip")); rise = cfg.get("rise")
        tl0 = self.liftoff if cfg.get("liftoff", True) is not False else None
        if tl0 is not None: tl0 = float(tl0) + (r.uniform(0.0, 0.22) if cfg.get("stagger", True) else 0.0)
        amp = float(cfg.get("amp", 1.0)); P = Vector((0, 0, BELT * size))
        fps, t0, dur = self.fps, self.t0, self.dur

        def at(f):
            if mode == "ground": return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
            t = (f - 1) / fps; u = (t0 + t) * sp
            z = h; k = 1.0; kr = 1.0
            if rise: z = rise[0] + (rise[1] - rise[0]) * (t / max(dur, 1e-3))
            if tl0 is not None:
                tl = t - tl0
                if tl <= 0: k = kr = 0.0
                elif mode == "tied": k = 1 - math.exp(-3.4 * tl) * math.cos(6.5 * tl); kr = _smooth(tl / 0.7)      # shoots up, the rope snaps tight, bounces
                else: z = 7.0 * tl ** 1.7; kr = _smooth(tl / 0.6)                                                   # nothing holds him: keeps going
            bob = 0.2 * math.sin(u * 1.3 + ph[0]) * amp
            dx = 0.38 * math.sin(u * 0.7 + ph[1]) * amp * kr; dy = 0.22 * math.sin(u * 0.55 + ph[2]) * amp * kr
            rx = 0.15 * math.sin(u * 0.9 + ph[3]) * amp * kr; ry = 0.2 * math.sin(u * 0.75 + ph[4]) * amp * kr
            rz = 0.22 * math.sin(u * 0.4 + ph[5]) * amp * kr
            if cfg.get("tumble"): ry += float(cfg["tumble"]) * (t0 + t)
            if flip: ry += math.pi * kr      # upside down, still facing the camera
            R = Euler((rx, ry, rz)).to_matrix()
            off = P - R @ P                         # turn around the belt, not around the feet
            return (dx + off.x, dy + off.y, (z + bob * kr) * k + off.z * (k if not flip else 1.0)), (rx, ry, rz)
        return at

    def add(self, name, root, base, size, seed):
        cfg = self.cfg_for(name)
        if cfg is None: return None
        if name.startswith("npc") and isinstance(cfg.get("h"), (int, float)): cfg = dict(cfg, h=float(cfg["h"]) + random.Random(seed).uniform(-0.9, 0.9))
        fn = self.fn(cfg, seed, size)
        self.items.append((name, root, tuple(base), size, cfg, fn))
        return fn

    def bake(self):
        rope_m = mat(ROPE, rough=0.9); peg_m = mat("#7A4A22", rough=0.8)
        for name, root, base, size, cfg, fn in self.items:
            for f in range(1, self.frames + 1):
                d, r = fn(f)
                root.delta_location = d; root.delta_rotation_euler = r
                root.keyframe_insert("delta_location", frame=f); root.keyframe_insert("delta_rotation_euler", frame=f)
            if cfg["mode"] in ("tied", "ground") and cfg.get("rope", True):
                rr = random.Random(hash(name) % 9973 + int(base[0] * 31))
                knot = empty(name + "_knot", (0, 0.5, BELT - 0.05), root)
                box(name + "_ropebelt", (1.8, 0.96, 0.17), (0, 0, BELT - 0.02), None, root, 0.05, rope_m)
                box(name + "_ropeknot", (0.3, 0.2, 0.3), (0, 0.52, BELT - 0.02), None, root, 0.05, rope_m)
                peg = (base[0] + rr.uniform(-0.35, 0.35), base[1] + 0.95, base[2])
                box(name + "_peg", (0.22, 0.22, 0.55), (peg[0], peg[1], peg[2] + 0.2), None, None, 0.04, peg_m)
                rope(name + "_rope", (peg[0], peg[1], peg[2] + 0.42), knot, rope_m)
        if self.on and (self.fl.get("junk") or self.fl.get("junk_n")): self._junk()

    # ------------------------------------------------------------ loose things
    def _junk(self):
        fl = self.fl; kinds = list(fl.get("junk") or ["car", "bench", "ball", "mailbox", "trash", "crate"])
        n = int(fl.get("junk_n") or len(kinds)); tied = bool(fl.get("junk_tied")); far = bool(fl.get("junk_far"))
        r = random.Random(int(fl.get("junk_seed", 5)))
        hx, hy, hz = self.hero_base
        rope_m = mat(ROPE, rough=0.9); peg_m = mat("#7A4A22", rough=0.8)
        spots = fl.get("junk_at") or []; vrise = float(fl.get("junk_rise") or 0.0)
        for i in range(n):
            kind = kinds[i % len(kinds)]
            if i < len(spots): x, y, z = spots[i]; x += hx; y += hy; z += hz
            elif far:      # a third close around the hero (readable), the rest fading into the distance
                if i % 3 == 0: x = hx + r.choice((-1, 1)) * r.uniform(4.2, 11); y = hy + r.uniform(2.5, 13); z = hz + r.uniform(0.5, 9.5)
                else: x = hx + r.uniform(-30, 30); y = hy + r.uniform(12, 62); z = hz + r.uniform(-1.0, 17)
            else:
                side = -1 if i % 2 else 1
                x = hx + side * r.uniform(3.6, 12.5); y = hy + r.uniform(3.5, 15.0); z = hz + r.uniform(3.2, 9.5)
            root, c = thing(kind, f"junk{i}", r)
            ph = [r.uniform(0, 6.28) for _ in range(5)]; sp = r.uniform(0.7, 1.2)
            spin = r.uniform(-0.5, 0.5) if not tied and kind != "bird" else 0.0
            leash = bool(fl.get("leash")) and i == 0 and getattr(self, "hero_rig", None) is not None
            calm = 0.35 if (kind in ("bird", "dog") or leash) else 1.0
            tl0 = self.liftoff + r.uniform(0.0, 0.3) if self.liftoff is not None else None
            for f in range(1, self.frames + 1):
                t = (f - 1) / self.fps; u = (self.t0 + t) * sp; k = 1.0
                if tl0 is not None:
                    tl = t - tl0; k = 0.0 if tl <= 0 else 1 - math.exp(-3.0 * tl) * math.cos(5.5 * tl)
                root.location = (x + 0.4 * math.sin(u * 0.6 + ph[0]) * k + (2.2 * (t - self.dur / 2) if kind == "bird" else 0.0), y + 0.3 * math.sin(u * 0.5 + ph[1]) * k,
                                 hz + ((z - hz) + 0.3 * math.sin(u * 1.1 + ph[2])) * k + vrise * t)
                yaw = 0.0 if kind == "bird" else ((-0.5 + 0.2 * math.sin(u * 0.4)) if (kind == "dog" or leash) else ((ph[0] + 0.25 * u) if k else ph[0]))
                root.rotation_euler = ((0.3 * math.sin(u * 0.7 + ph[3]) * calm + spin * u * 0.6) * k, (0.35 * math.sin(u * 0.6 + ph[4]) * calm + spin * u) * k, yaw)
                root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
            if leash:      # held on a lead: from the hero's hand to the collar
                knot = empty(f"junk{i}_knot", (0.55, 0, 0.2), root)
                lr = rope(f"junk{i}_leash", (0, 0, 0), knot, mat("#E8553A", rough=0.6), w=0.07); lr.parent = self.hero_rig["handR"]; lr.location = (0, 0, -0.15)
            elif tied:
                knot = empty(f"junk{i}_knot", (0, 0, -c), root)
                box(f"junk{i}_peg", (0.26, 0.26, 0.6), (x, y, hz + 0.22), None, None, 0.04, peg_m)
                rope(f"junk{i}_rope", (x, y, hz + 0.45), knot, rope_m, w=0.09)


def rope(name, a, target, material, w=0.075):
    """A straight rope from the fixed point `a` to the object `target` (follows it every frame: Stretch To)."""
    vs = [(-w / 2, 0, -w / 2), (w / 2, 0, -w / 2), (w / 2, 0, w / 2), (-w / 2, 0, w / 2), (-w / 2, 1, -w / 2), (w / 2, 1, -w / 2), (w / 2, 1, w / 2), (-w / 2, 1, w / 2)]
    fs = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update(); me.materials.append(material)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = a
    c = o.constraints.new("STRETCH_TO"); c.target = target; c.rest_length = 1.0; c.volume = 'NO_VOLUME'; c.keep_axis = 'PLANE_X'
    return o


def _dog(B, col="#C8935A", ear="#6B3A1E"):
    B.box((1.5, 0.7, 0.7), (0, 0, 0.95), col, 0.1, solid=False); B.box((0.75, 0.7, 0.7), (0.95, 0, 1.45), col, 0.1, solid=False)
    B.box((0.4, 0.4, 0.3), (1.4, 0, 1.3), "#F1DCC0", 0.05, solid=False); B.box((0.14, 0.16, 0.12), (1.6, 0, 1.4), "#1E1E24", 0.03, solid=False)
    for sy in (-1, 1):
        B.box((0.2, 0.12, 0.42), (0.8, sy * 0.36, 1.55), ear, 0.03, solid=False)
        B.box((0.1, 0.02, 0.12), (1.33, sy * 0.2, 1.6), "#1E1E24", 0, solid=False)
        for sx in (-0.5, 0.5): B.box((0.24, 0.22, 0.62), (sx, sy * 0.22, 0.32), col, 0.05, solid=False)
    B.box((0.5, 0.14, 0.14), (-0.95, 0, 1.3), ear, 0.04, rot=(0, -0.7, 0), solid=False)
    B.box((0.22, 0.74, 0.74), (0.55, 0, 1.2), "#E8553A", 0.03, solid=False)      # collar


def _bird(B):
    B.box((0.9, 0.45, 0.4), (0, 0, 0.5), "#3A3F4A", 0.1, solid=False); B.box((0.42, 0.4, 0.4), (0.55, 0, 0.72), "#3A3F4A", 0.1, solid=False)
    B.box((0.3, 0.16, 0.12), (0.88, 0, 0.68), "#FFB23B", 0.03, solid=False); B.box((0.4, 0.3, 0.1), (-0.6, 0, 0.55), "#2A2A33", 0.03, solid=False)
    for sy in (-1, 1):
        B.box((0.55, 1.1, 0.08), (0, sy * 0.72, 0.72), "#4A5060", 0.03, rot=(sy * 0.45, 0, 0), solid=False)
        B.box((0.08, 0.02, 0.1), (0.72, sy * 0.21, 0.8), "#FFFFFF", 0, solid=False)


def _bike(B, col="#E8553A"):
    for sx in (-1, 1):
        B.cyl(0.62, 0.1, (sx * 0.95, 0, 0.62), "#1E1E24", rot=(math.pi / 2, 0, 0), solid=False); B.cyl(0.5, 0.12, (sx * 0.95, 0, 0.62), "#C9CED6", rot=(math.pi / 2, 0, 0), solid=False)
    B.box((1.9, 0.1, 0.1), (0, 0, 0.95), col, 0.03, solid=False); B.box((1.1, 0.1, 0.1), (-0.4, 0, 0.8), col, 0.03, rot=(0, 0.6, 0), solid=False)
    B.box((0.1, 0.1, 0.9), (0.85, 0, 1.1), col, 0.03, rot=(0, -0.25, 0), solid=False); B.box((0.1, 0.9, 0.1), (0.75, 0, 1.55), "#2A2A33", 0.03, solid=False)
    B.box((0.5, 0.24, 0.12), (-0.45, 0, 1.25), "#2A2A33", 0.04, solid=False); B.box((0.08, 0.08, 0.4), (-0.45, 0, 1.05), col, 0, solid=False)


def _piano(B):
    blk = mat("#17171C", rough=0.2, coat=0.6)
    B.box((3.0, 1.2, 2.4), (0, 0.2, 1.2), blk, 0.07, solid=False); B.box((3.0, 0.7, 0.25), (0, -0.7, 1.35), blk, 0.05, solid=False)
    B.box((2.7, 0.5, 0.06), (0, -0.75, 1.5), "#FFFFFF", 0, solid=False)
    for k in range(13): B.box((0.09, 0.3, 0.05), (-1.2 + k * 0.2, -0.66, 1.55), "#17171C", 0, solid=False)
    for sx in (-1.35, 1.35): B.box((0.2, 0.6, 1.3), (sx, -0.7, 0.65), blk, 0.04, solid=False)


def _sock(B, col):
    B.box((0.36, 0.36, 0.8), (0, 0, 0.6), col, 0.1, solid=False); B.box((0.7, 0.36, 0.34), (0.2, 0, 0.17), col, 0.1, solid=False)
    B.box((0.4, 0.4, 0.18), (0, 0, 0.95), "#FFFFFF", 0.05, solid=False)


def _ball(B, r=0.55):
    B.sphere(r, (0, 0, r), mat("#FFFFFF", rough=0.5), n=14, solid=False)
    for a, e in ((0, 0), (1.26, 0.5), (2.51, -0.4), (3.77, 0.6), (5.03, -0.5), (0.6, 1.3), (3.5, -1.3)):
        B.sphere(r * 0.3, (r * 0.86 * math.cos(a) * math.cos(e), r * 0.86 * math.sin(a) * math.cos(e), r + r * 0.86 * math.sin(e)), "#1E1E24", n=8, solid=False)


def thing(kind, name, r):
    """One loose object built around its own centre. Returns (root empty, half height)."""
    B = Batch(); c = 0.8
    pal = K.PAL
    if kind == "car": K.car(B, (0, 0, 0), pal[r.randrange(6)]); c = 1.1
    elif kind == "oldcar": K.car(B, (0, 0, 0), "#D9C27A"); B.box((1.2, 2.2, 0.12), (-2.0, 0, 1.3), "#8A5A33", 0.03, solid=False); c = 1.1
    elif kind == "bench": K.bench(B, (0, 0, 0)); c = 0.7
    elif kind == "mailbox": K.mailbox(B, (0, 0, 0), pal[r.randrange(6)]); c = 0.9
    elif kind == "trash": K.trash_can(B, (0, 0, 0)); c = 0.7
    elif kind == "hydrant": K.hydrant(B, (0, 0, 0)); c = 0.6
    elif kind == "crate": K.crate(B, (0, 0, 0), 1.0, rnd=r); c = 0.5
    elif kind == "sofa": K.sofa(B, (0, 0, 0), color=pal[r.randrange(6)]); c = 0.9
    elif kind == "chair": K.chair(B, (0, 0, 0)); c = 0.9
    elif kind == "plant": K.plant(B, (0, 0, 0), 1.2); c = 0.8
    elif kind == "gift": K.gift(B, (0, 0, 0), 1.3); c = 0.5
    elif kind == "umbrella": K.umbrella(B, (0, 0, 0), pal[r.randrange(6)]); c = 1.5
    elif kind == "dog": _dog(B); c = 1.0
    elif kind == "bird": _bird(B); c = 0.6
    elif kind == "loop":      # an empty rope belt: whoever wore it is gone
        m = mat(ROPE, rough=0.9)
        for sy in (-0.48, 0.48): B.box((1.8, 0.14, 0.26), (0, sy, 0.1), m, 0.03, solid=False)
        for sx in (-0.9, 0.9): B.box((0.14, 1.06, 0.26), (sx, 0, 0.1), m, 0.03, solid=False)
        B.box((1.5, 1.4, 0.5), (0, 0, 2.6), "#6B6B6B", 0.14, solid=False); B.box((1.5, 0.7, 0.14), (0, -0.95, 2.42), "#6B6B6B", 0.05, solid=False)      # his cap, still floating where his head was
        c = 0.1
    elif kind == "bike": _bike(B, pal[r.randrange(6)]); c = 0.9
    elif kind == "piano": _piano(B); c = 1.2
    elif kind == "sock": _sock(B, pal[r.randrange(6)]); c = 0.5
    else: _ball(B); c = 0.55
    root = empty(name, (0, 0, 0))
    for o in B.flush(name):
        o.parent = root; o.location = (0, 0, -c)
    return root, c


def head_shift(fn, f, head):
    """How far the head (at `head` above the root) moves because of the float at frame f."""
    d, r = fn(f)
    v = Euler(r).to_matrix() @ Vector((0, 0, head))
    return (d[0] + v.x, d[1] + v.y, d[2] + v.z - head)
