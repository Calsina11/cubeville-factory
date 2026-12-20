"""Shared scene helpers for the 20-25 s "something happens" Shorts (experiments/short_*).

Nothing is keyframed: every short has apply(ctx, t) that poses actors, props and the camera for video time t.
Actors wrap the factory's own blocky character (engine/build.py): pose them with a few numbers (walk phase, arm
directions, head turn, face) instead of keyframes."""
import sys, os, math, random, argparse, json, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


GS = load("guns_scene", os.path.join(HERE, "asmr_guns", "scene.py"))      # guns, muzzle flash, small mesh helpers
import bpy
from mathutils import Vector, Euler, Matrix
import build as Bd
from build import mat, box, cyl, sphere, empty, hexcol, Batch, tex_mat, shade
import kit as K

base = GS.base; link = base.link
show, smooth, set_tree, inst, ico = GS.show, GS.smooth, GS.set_tree, GS.inst, GS.ico
PI = math.pi; G = 18.0


def lerp(a, b, u): return a + (b - a) * u
def clamp(u, lo=0.0, hi=1.0): return max(lo, min(hi, u))
def ramp(t, t0, t1): return clamp((t - t0) / max(1e-6, t1 - t0))
def ease(t, t0, t1): return smooth(ramp(t, t0, t1))
def vlerp(a, b, u): return Vector(a) * (1 - u) + Vector(b) * u


def bounce(u, n=2.0, k=0.35):
    """0 -> 1 with a springy overshoot (things that pop in)."""
    if u <= 0: return 0.0
    if u >= 1: return 1.0
    return 1 - math.exp(-5 * u) * math.cos(n * 2 * PI * u) * (1 - u) ** k


def path(points, u):
    """Position along a polyline (constant speed), u in 0..1. Returns (Vector, heading angle about Z)."""
    pts = [Vector(p) for p in points]; seg = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
    tot = sum(seg); d = clamp(u) * tot
    for i, s in enumerate(seg):
        if d <= s or i == len(seg) - 1:
            q = pts[i] + (pts[i + 1] - pts[i]) * (d / s if s > 1e-6 else 0.0); dv = pts[i + 1] - pts[i]
            return q, math.atan2(dv.x, -dv.y)      # yaw so that the character (who faces -Y at yaw 0) looks along dv
        d -= s
    return pts[-1], 0.0


FACES = ("happy", "grin", "smug", "shock", "scared", "angry", "laugh", "neutral", "squeeze", "calm", "sad")


class Actor:
    """One blocky character. Faces -Y at yaw 0. All pose calls are absolute (call them every frame)."""

    def __init__(self, name, loc=(0, 0, 0), yaw=0.0, faces=("happy", "shock"), **look):
        self.rig = Bd.character(name, loc, **look); r = self.rig
        r["root"].rotation_mode = 'XYZ'
        self.name = name; self.size = look.get("size", 1.0)
        self.faces = {n: Bd.face_plane(r, n) for n in faces}
        for o in r["root"].children_recursive:
            if o.name.endswith("_hshield"): o.hide_render = True      # the firefighter helmet without its badge = an army helmet
        self.helmet = [o for o in r["neck"].children if o.name.endswith(("_helm", "_hbrim"))]
        for o in self.helmet: o["rest"] = tuple(o.location)
        self.gun = None; self.vis = True
        self.place(loc, yaw); self.pose(); self.face(faces[0])

    def visible(self, v):
        if v != self.vis:
            self.vis = v; set_tree(self.rig["root"], v)
            if v: self.face(self._face)
        return v

    def face(self, name):
        self._face = name
        for n, p in self.rig["faces"].items(): show(p, self.vis and n == name)

    def place(self, loc, yaw=0.0, lean=0.0, roll=0.0, z=0.0):
        r = self.rig["root"]; r.location = (loc[0], loc[1], (loc[2] if len(loc) > 2 else 0.0) + z); r.rotation_euler = (lean, roll, yaw)

    def pose(self, walk=None, amp=0.6, armL=None, armR=None, head=(0.0, 0.0), twist=0.0, bob=0.0, crouch=0.0, bend=0.0):
        """walk: phase in cycles (None = standing). armL/armR: direction (x, y, z) in the body frame (-Y = forward),
        None = hanging (swinging when walking). head = (pitch, yaw). crouch: 0..1 (knees fold, body drops)."""
        r = self.rig; s = math.sin(2 * PI * walk) if walk is not None else 0.0
        r["legL"].rotation_euler = (amp * s - 1.2 * crouch, 0, 0); r["legR"].rotation_euler = (-amp * s - 1.2 * crouch, 0, 0)
        for k, sg in (("footL", 1), ("footR", -1)): r[k].rotation_euler = (-sg * amp * s + 1.2 * crouch, 0, 0)
        r["hips"].location.z = 1.6 + (bob * abs(math.cos(2 * PI * walk)) * 0.18 if walk is not None else 0.0) - 0.55 * crouch
        r["torso"].rotation_euler = (bend, 0, twist)
        for side, d, sg in (("L", armL, -1), ("R", armR, 1)):
            if d is None: r["arm" + side].rotation_euler = (sg * amp * 0.8 * s, 0, 0)
            else:
                th, ph = base.arm_angles(Vector(d).normalized()); r["arm" + side].rotation_euler = (th, 0, ph)
        r["neck"].rotation_euler = (head[0], 0, head[1])

    def hold_gun(self, kind="ak"):
        g, muz, port, front = GS.build_gun(kind, self.rig["root"]); self.gun = dict(o=g, muz=muz, front=front, kind=kind)
        return self

    def aim(self, recoil=0.0, up=0.0, lowered=0.0):
        """Shoulder the long gun (body turned 0.85 rad like the range hero). recoil 0..1, lowered 0..1 = gun down."""
        r = self.rig; yaw = 0.85; g = self.gun["o"]
        grip = Vector((0.42, -0.42 + 0.3 * recoil + 0.2 * lowered, 3.16 - 0.9 * lowered))
        g.location = grip; g.rotation_euler = (-up - 0.25 * recoil + 0.9 * lowered, 0, 0)
        r["torso"].rotation_euler = (0.06 * recoil, 0, yaw)
        GS.arm_to(r, "R", grip, yaw)
        fr = Vector((0, self.gun["front"] or -0.6, 0.02)); fr.rotate(Euler(g.rotation_euler)); GS.arm_to(r, "L", grip + fr, yaw)
        r["neck"].rotation_euler = (0.04, 0.1, -yaw)

    def muzzle(self):
        return self.gun["o"].matrix_world @ Vector((0, self.gun["muz"], 0.14))

    def helmet_off(self, tau, v=(0.8, -1.5, 6.0), spin=7.0):
        """The helmet flies off (tau seconds ago; None = on the head)."""
        for o in self.helmet:
            rest = Vector(o["rest"])
            if tau is None or tau < 0: o.location = rest; o.rotation_euler = (0, 0, 0); continue
            tt = min(tau, 1.2); o.location = rest + Vector((v[0] * tt, v[1] * tt, v[2] * tt - 0.5 * G * tt * tt)); o.rotation_euler = (spin * tt, 2 * tt, 0)
            if tau > 1.2: show(o, False)


def soldier(name, team, loc, yaw, k=0, gun="ak", faces=("angry", "shock", "scared", "laugh", "happy"), **kw):
    col = dict(blue=("#2F6FD6", "#27406E", "#2456B0"), red=("#D83A34", "#6E2723", "#B8261F"))[team]
    skin = ("#F6C27E", "#E9B07A", "#C68A55", "#8D5A3A", "#F2CFA4")[k % 5]
    a = Actor(name, loc, yaw, faces=faces, skin=skin, shirt=col[0], pants=col[1], hat=col[2], hat_style="helmet", hair="#3A2A1E", shoes="#2E2E3A", variant=k, **kw)
    if gun: a.hold_gun(gun)
    a.team = team; a.k = k
    return a


def fly(p0, v, tau, floor=0.0, g=G):
    """Ballistic position at local time tau; rests on the floor once it lands. Returns (pos, landed, air time)."""
    a = 0.5 * g; b = -v[2]; c = floor - p0[2]
    disc = b * b - 4 * a * c; tl = (-b + math.sqrt(disc)) / (2 * a) if disc > 0 else 0.0
    tt = min(tau, tl) if tl > 0 else 0.0
    return Vector((p0[0] + v[0] * tt, p0[1] + v[1] * tt, max(floor, p0[2] + v[2] * tt - 0.5 * g * tt * tt))), tau >= tl, tt


def fire_mat():
    """Fireball blobs: the object's colour glows, its alpha is how hot it still is."""
    m = bpy.data.materials.new("fire"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Lk = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); oi = N.new("ShaderNodeObjectInfo")
    em = N.new("ShaderNodeEmission"); mu = N.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = 1.0
    Lk.new(oi.outputs["Alpha"], mu.inputs[0]); Lk.new(mu.outputs[0], em.inputs["Strength"]); Lk.new(oi.outputs["Color"], em.inputs["Color"])
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (0.02, 0.018, 0.018, 1)
    ad = N.new("ShaderNodeAddShader"); Lk.new(em.outputs[0], ad.inputs[0]); Lk.new(df.outputs[0], ad.inputs[1]); Lk.new(ad.outputs[0], out.inputs["Surface"])
    return m


class Boom:
    """A cartoon explosion at `c`: hot blobs that swell, rise and cool, a light, debris, and 2D puffs for the post pass."""

    def __init__(self, c, n=22, size=1.0, seed=3, debris=26, debris_cols=("#3B332C", "#A6733F", "#B7A27A")):
        self.c = Vector(c); g = random.Random(seed); fm = fire_mat(); self.size = size; self.blobs = []; self.deb = []
        for j in range(n):
            o = ico(f"boom{seed}_{j}", 1.0, fm, sub=3, bump=0.07, seed=j); o.visible_shadow = False
            o.rotation_euler = (g.uniform(0, 6), g.uniform(0, 6), g.uniform(0, 6))
            off = Vector((g.uniform(-1.6, 1.6), g.uniform(-1.6, 1.6), g.uniform(-0.4, 1.8))) * size if j else Vector((0, 0, 0.6 * size))
            self.blobs.append(dict(o=o, off=off, R=(g.uniform(1.0, 1.9) if j else 2.6) * size, d0=g.uniform(0, 0.05) if j else 0.0, rise=g.uniform(2.0, 5.0) * size,
                                   life=g.uniform(0.5, 0.9), cool=g.uniform(0.25, 0.7), dr=Vector((g.uniform(-1, 1), g.uniform(-1, 1), 0)) * size))
        for j in range(debris):
            o = box(f"deb{seed}_{j}", (g.uniform(0.12, 0.4), g.uniform(0.12, 0.6), g.uniform(0.08, 0.2)), (0, 0, -9), None, None, 0.0, mat(debris_cols[j % len(debris_cols)], rough=0.9)); o.visible_shadow = False
            a = g.uniform(0, 2 * PI); sp = g.uniform(3, 12) * size
            self.deb.append(dict(o=o, p0=self.c + Vector((g.uniform(-1, 1), g.uniform(-1, 1), 0.3)), v=(sp * math.cos(a), sp * math.sin(a), g.uniform(8, 19) * math.sqrt(size)), w=(g.uniform(-14, 14), g.uniform(-14, 14), g.uniform(-14, 14))))
        self.light = K._light("POINT", f"booml{seed}", tuple(self.c), energy=0, color="#FFB050", shadow_soft_size=2.0)
        self.rnd = [dict(a=g.uniform(0, 2 * PI), sp=g.uniform(0.6, 1.3), d0=g.uniform(0, 0.05), life=g.uniform(0.6, 1.4), z=g.uniform(0.2, 1.0), rise=g.uniform(2.5, 6.0), s=g.uniform(0.9, 2.0)) for _ in range(40)]
        self.apply(None, [])

    def apply(self, tau, puffs):
        on = tau is not None and tau >= 0; self.light.data.energy = 0
        for bd in self.blobs:
            o = bd["o"]; a = (tau - bd["d0"]) if on else -1
            vis = 0 <= a < bd["life"] * 1.5 and math.exp(-a / bd["cool"]) > 0.1
            show(o, vis)
            if not vis: continue
            grow = 1 - math.exp(-a / 0.04); h = math.exp(-a / bd["cool"]); fade = min(1.0, max(0.0, (h - 0.1) / 0.25))
            r = bd["R"] * grow * (1 + 0.5 * a) * (0.15 + 0.85 * fade)
            o.scale = (r, r, r * 1.05); o.location = self.c + bd["off"] * (0.5 + 0.5 * grow) + Vector((bd["dr"].x * a, bd["dr"].y * a, bd["rise"] * a * (0.4 + 0.6 * min(1.0, a / 0.3))))
            if h > 0.6: col = (1.0, 0.36 + 0.2 * (h - 0.6) / 0.4, 0.03 + 0.07 * (h - 0.6) / 0.4)
            elif h > 0.25: u = (h - 0.25) / 0.35; col = (0.95, 0.16 + 0.2 * u, 0.02 + 0.01 * u)
            else: u = h / 0.25; col = (0.8, 0.06 + 0.1 * u, 0.02)
            o.color = (col[0], col[1], col[2], max(0.05, min(1.0, (h - 0.1) / 0.2)))
        for dd in self.deb:
            v = on and tau > 0.01; show(dd["o"], v)
            if v:
                p, rest, tr = fly(dd["p0"], dd["v"], tau - 0.01, 0.08); dd["o"].location = p; dd["o"].rotation_euler = (dd["w"][0] * tr, dd["w"][1] * tr, dd["w"][2] * tr)
        if not on: return
        if tau < 0.6: self.light.data.energy = 6000 * self.size * math.exp(-tau / 0.06); self.light.location = self.c + Vector((0, 0, 1.5 + 4 * tau))
        for pf in self.rnd:
            u = (tau - pf["d0"]) / pf["life"]
            if 0 < u < 1:      # the dust ring that runs along the ground
                r = 9.0 * self.size * pf["sp"] * (1 - (1 - u) ** 2.2)
                puffs.append((self.c + Vector((r * math.cos(pf["a"]), r * math.sin(pf["a"]), pf["z"] * 0.6 + 0.5 * u)), 0.4 + 0.9 * u ** 0.6, 0.10 * min(1, u / 0.08) * (1 - u) ** 1.1, "d"))
            a = tau - pf["d0"] * 6      # black smoke that keeps rising
            if a > 0:
                al = 0.22 * min(1.0, a / 0.15) * math.exp(-max(0.0, a - 1.2) / 2.5)
                puffs.append((self.c + Vector((math.cos(pf["a"]) * pf["sp"] * 1.6 * self.size, math.sin(pf["a"]) * pf["sp"] * 1.6 * self.size, 0.8 + pf["rise"] * (a ** 0.7) * 1.8)), pf["s"] * self.size * (0.4 + 0.5 * min(1.5, a)), al, "k"))
        if tau < 0.35:
            g = random.Random(12)
            for j in range(24):
                life = g.uniform(0.08, 0.3); a = g.uniform(0, 2 * PI); el = g.uniform(0.1, 1.3); sp = g.uniform(8, 24) * self.size; u = tau / life
                if u < 1: puffs.append((self.c + Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))) * sp * life * (1 - (1 - u) ** 2), 0.2 + 0.4 * u, 0.3 * (1 - u), "f"))


def dust(puffs, pos, tau, n=6, r=1.0, life=0.5, seed=0, kind="d", a=0.3, up=1.0):
    """A little burst of dust at pos (tau = seconds since it happened)."""
    if tau is None or tau < 0 or tau > life: return
    g = random.Random(seed); u = tau / life
    for j in range(n):
        an = g.uniform(0, 2 * PI); d = g.uniform(0.3, 1.0) * r
        puffs.append((Vector(pos) + Vector((math.cos(an) * d * (0.3 + u), math.sin(an) * d * (0.3 + u), 0.2 + up * u * g.uniform(0.3, 1.0))), 0.18 * r + 0.5 * r * u, a * (1 - u) ** 1.2, kind))


def make_cam(name="cam", lens=30, fstop=4.0):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); link(c); c.data.lens = lens
    c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 24 * 16 / 9; c.data.sensor_width = 24
    c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fstop; c.data.clip_end = 600
    return c


def set_cam(c, pos, tgt, lens=30, fstop=4.0, shake=None, roll=0.0):
    pos = Vector(pos); tgt = Vector(tgt)
    if shake: pos = pos + shake; tgt = tgt + shake * 0.6
    c.location = pos; K.aim(c, tgt); c.data.lens = lens; c.data.dof.aperture_fstop = fstop; c.data.dof.focus_distance = (tgt - pos).length
    if roll: c.rotation_euler.rotate_axis('Z', roll)


def shake_vec(tau, amp=0.2, decay=0.25):
    if tau is None or tau < 0 or tau > decay * 5: return None
    a = amp * math.exp(-tau / decay); return Vector((a * math.sin(tau * 95), a * 0.4 * math.sin(tau * 61 + 2), a * math.sin(tau * 71 + 1)))


def run(T, build, apply, argv=None):
    """Common main(): OUT [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10] [--engine cycles|eevee]"""
    argv = argv or (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--frames", default=None); ap.add_argument("--list", default=None)
    ap.add_argument("--res", type=int, default=720); ap.add_argument("--samples", type=int, default=10); ap.add_argument("--step", type=int, default=1)
    a = ap.parse_args(argv); os.makedirs(a.out, exist_ok=True)
    sc, ctx = build()
    base.render_settings(sc, a.res, a.samples)
    if a.list: frames = [int(x) for x in a.list.split(",") if x]
    elif a.frames:
        lo, hi = (int(x) for x in a.frames.split("-")); frames = list(range(lo, hi + 1, a.step))
    else: frames = list(range(1, T.FRAMES + 1, a.step))
    import time
    for f in frames:
        if f > T.FRAMES: continue
        t0 = time.time(); t = (f - 1) / T.FPS
        cam, puffs = apply(ctx, t); sc.camera = cam
        bpy.context.view_layer.update()
        json.dump(GS.project(sc, cam, puffs), open(os.path.join(a.out, f"f{f:05d}.json"), "w"))
        sc.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)
