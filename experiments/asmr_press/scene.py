"""HYDRAULIC PRESS vs OBJECTS (ASMR levels). Same workshop and hero as experiments/asmr_ball.

  python experiments/asmr_press/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]"""
import sys, os, math, random, argparse, json, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
BALL = os.path.join(HERE, "..", "asmr_ball")
sys.path.insert(0, BALL); sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import scene as base
sys.path.remove(BALL)
_spec = importlib.util.spec_from_file_location("press_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
import bpy, bmesh
from mathutils import Vector
import build as Bd
from build import mat, box, cyl, hexcol, empty
import kit as K

FPS = T.FPS; TZ = T.TZ; BZ = T.BASE_Z
CHAR_X, CHAR_Y = 2.55, 1.2
link, key_vis = base.link, base.key_vis


def fr(t):
    return int(round(t * FPS)) + 1


def sphere(name, r, material, seg=24, parent=None):
    o = bpy.data.objects.new(name, bpy.data.meshes.new(name)); link(o)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r); bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth = True
    o.data.materials.append(material)
    if parent: o.parent = parent
    return o


UP_MAX = 0.9
CLAY_W = 2.45      # pancake radius = 0.4 * 2.45: just past the plate rim (0.95)


def bits(ctx, name, n, t0, origin, material, rnd, size=(0.04, 0.09), speed=(1.5, 4.0), up=(0.0, 0.8), cube=False, emit_end=None):
    """Ballistic fragments / droplets from `origin` at time t0; they land on the base or the table and stay a moment."""
    for k in range(n):
        s = rnd.uniform(*size)
        if cube:
            o = box(f"{name}{k}", (s * 2, s * 1.6, s * 0.5), (0, 0, 0), None, material=material)
        else:
            o = sphere(f"{name}{k}", s, material, seg=8)
        o.visible_shadow = False
        a = rnd.uniform(0, 6.283); sp = rnd.uniform(*speed); vz = min(rnd.uniform(*up), UP_MAX)      # squeezed out sideways from under the plate, never over it
        x0, y0, z0 = origin
        zl = TZ + s * 0.5
        tl = (vz + math.sqrt(vz * vz + 2 * 9.8 * max(0.0, z0 - zl))) / 9.8
        fa = fr(t0); fb = fr(t0 + tl + 1.6)
        key_vis(o, fa, fb)
        rot = (rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-9, 9))
        for f in range(fa, fb + 1):
            u = min((f - fa) / FPS, tl)
            o.location = (x0 + sp * u * math.cos(a), y0 + sp * u * math.sin(a) * 0.8 - 0.1 * u, max(zl, z0 + vz * u - 4.9 * u * u))
            o.rotation_euler = tuple(c * u for c in rot)
            o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)


def splat(name, t0, t1, r_max, material, z, t_grow=0.5):
    o = cyl(name, 1.0, 0.012, (0, 0, z), material, n=28)
    key_vis(o, fr(t0), fr(t1))
    for f in range(fr(t0), fr(t0 + t_grow) + 2):
        u = min(1.0, (f - fr(t0)) / (t_grow * FPS)); s = max(0.01, r_max * (1 - (1 - u) ** 2))
        o.scale = (s, s * 0.9, 1); o.keyframe_insert("scale", frame=f)
    return o


def build(args):
    sc = Bd.setup_scene(); random.seed(3)
    base.build_set(sc)
    rig = base.build_hero(sc); rig["root"].location = (CHAR_X, CHAR_Y, 0)
    rnd = random.Random(8)
    ctx = dict(rig=rig, puffs=[])
    F_END = T.FRAMES + 1
    last = T.TL[-1]
    # ---- the press
    steel = mat("#C7302B", rough=0.4, metal=0.5); dark = mat("#2A2C33", rough=0.45, metal=0.7); chrome = mat("#C9CED6", rough=0.18, metal=1.0)
    box("press_foot", (3.6, 2.2, 0.22), (0, 0, TZ + 0.11), None, material=dark, bevel=0.04)
    cyl("press_base", 1.05, 0.1, (0, 0, BZ - 0.05), chrome, n=40)
    H = 4.3
    for sx in (-1, 1): box(f"col{sx}", (0.34, 0.5, H), (sx * 1.55, 0.25, TZ + H / 2), None, material=steel, bevel=0.04)
    beam = empty("beam", (0, 0.25, TZ + H))
    box("beam_box", (3.8, 0.7, 0.55), (0, 0, 0.2), None, beam, 0.05, steel)
    cyl("cyl_body", 0.42, 1.3, (0, -0.25, -0.5), dark, beam, n=24)
    plate = empty("plate", (0, 0, BZ + T.PLATE_UP))
    cyl("plate_disc", 0.95, 0.22, (0, 0, 0.11), chrome, plate, n=40)
    rod = cyl("rod", 0.16, 1.0, (0, 0, 0.72), chrome, plate, n=16)      # scaled in z so it always reaches the cylinder
    # gauge + big red button on a small console at the hero's side
    box("console", (0.9, 0.7, 0.5), (2.35, -0.55, TZ + 0.25), None, material=dark, bevel=0.05)
    btn = cyl("button", 0.22, 0.14, (2.35, -0.6, TZ + 0.57), mat("#FF2D2D", rough=0.3, emit=0.6), n=20)
    lamp_m = mat("#FF3020", emit=0.0); lamp_m.name = "alarm"
    lamp = sphere("alarm", 0.2, lamp_m, 14); lamp.location = (0, -0.15, TZ + H + 0.75)
    alarm_l = K._light("POINT", "alarml", (0, -0.6, TZ + H + 0.6), energy=0, color="#FF3020", shadow_soft_size=0.4)
    cyl_top_z = TZ + H - 0.5 - 0.65
    for f in range(1, F_END + 1):
        t = (f - 1) / FPS; r = T.round_at(t)
        g = T.gap(r, t)
        shake = 0.0; tilt = 0.0
        if r["wins"] and t > r["touch"]:
            s = min(1.0, (t - r["touch"]) / (r["t_pop"] - r["touch"]))
            shake = 0.012 * s ** 2 if t < r["t_pop"] else 0.0
            if t >= r["t_pop"]: tilt = 0.16 * min(1.0, (t - r["t_pop"]) / 0.12)
        jx = shake * math.sin(f * 2.9); jy = shake * math.cos(f * 3.7)
        plate.location = (jx, jy, BZ + g); plate.rotation_euler = (0, tilt, 0)
        plate.keyframe_insert("location", frame=f); plate.keyframe_insert("rotation_euler", frame=f)
        rod.scale = (1, 1, max(0.05, cyl_top_z - (BZ + g) - 0.22) + 0.6); rod.location = (0, 0, 0.22 + rod.scale.z / 2)
        rod.keyframe_insert("scale", frame=f); rod.keyframe_insert("location", frame=f)
        beam.location = (jx * 2, 0.25, TZ + H + (0.05 * math.sin(f * 2.1) * (shake / 0.012) if shake else 0.0))
        beam.rotation_euler = (0, -tilt * 0.5, 0)
        beam.keyframe_insert("location", frame=f); beam.keyframe_insert("rotation_euler", frame=f)
        # alarm lamp in the diamond round: blinks faster and faster, stays on after the break
        on = 0.0
        if r["wins"] and t > r["touch"] + 3.0:
            s = (t - r["touch"] - 3.0); on = 1.0 if (t >= r["t_pop"] or math.sin(s * s * 1.6) > 0) else 0.0
        lamp_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 12 * on
        lamp_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
        alarm_l.data.energy = 260 * on; alarm_l.data.keyframe_insert("energy", frame=f)
        # button dips when pressed
        btn.location.z = TZ + 0.57 - (0.07 if abs(t - r["start"]) < 0.12 else 0.0); btn.keyframe_insert("location", frame=f)
    # ---- the five objects
    for r in T.TL:
        i = r["i"]; f0, f1 = fr(r["t0"]), fr(r["t1"]); h = r["h"]; name = r["name"]
        root = empty(f"obj{i}", (0, 0, BZ))
        juice = None
        if name == "CLAY BALL":      # plasticine: squashes into a fat pancake with a wavy edge and stays there
            m = mat("#8A3FC0", rough=0.55); o = sphere("clay", h / 2, m, 32, root); o.location.z = h / 2
            lobes = []
            for k in range(26):
                a = k * 6.283 / 26 + rnd.uniform(-0.2, 0.2)
                lb = sphere(f"lobe{k}", 1.0, m, 14); lobes.append((lb, a, rnd.uniform(0.13, 0.21), rnd.uniform(0.82, 1.0)))
                key_vis(lb, fr(r["touch"]), f1)
            for f in range(fr(r["touch"]), f1 + 1):
                t = (f - 1) / FPS; s = max(0.02, T.squash(r, t)); w = min(CLAY_W, 1 / math.sqrt(s)); grow = max(0.0, min(1.0, (1 - s) / 0.55))
                half = h * s / 2
                for lb, a, rad, off in lobes:      # the edge of the pancake: fat lobes that ooze out past the plate rim and bulge up around it
                    R = (h / 2) * w * (0.80 + 0.28 * off * grow)
                    out = max(0.0, min(1.0, (R - 0.9) / 0.15))
                    zs = max(0.012, min(rad * grow, half) * (1 - out) + rad * 0.7 * grow * out)
                    lb.location = (R * math.cos(a), R * math.sin(a), BZ + (half * (1 - out) + zs * out))
                    lb.scale = (rad * grow + 0.001, rad * grow + 0.001, zs)
                    lb.keyframe_insert("location", frame=f); lb.keyframe_insert("scale", frame=f)
        elif name == "EGG":
            m = mat("#F4E9D8", rough=0.35); o = sphere("egg", 0.5, m, 28, root); o.scale = (0.56, 0.56, h); o.location.z = h / 2
            bits(ctx, "shell", 22, r["t_pop"], (0, 0, BZ + 0.2), m, rnd, cube=True, size=(0.05, 0.1), speed=(1.0, 3.2), up=(0.0, 0.8))
            white = mat("#F2F0E6", rough=0.08, coat=1.0); yolk = mat("#FFB81C", rough=0.12, coat=1.0)
            splat("ewhite", r["t_pop"], r["t1"], 0.92, white, BZ + 0.006, 0.9); splat("eyolk", r["t_pop"] + 0.1, r["t1"], 0.42, yolk, BZ + 0.014, 0.7)
            bits(ctx, "ey", 10, r["t_pop"], (0, 0, BZ + 0.15), yolk, rnd, speed=(1.0, 3.0), up=(0.0, 0.8))
        elif name == "SODA CAN":
            red = mat("#E0202A", rough=0.25, metal=0.6); alu = mat("#C9CED6", rough=0.2, metal=1.0)
            cyl("can_body", 0.3, h * 0.96, (0, 0, h * 0.5), red, root, n=24)
            cyl("can_band", 0.305, h * 0.2, (0, 0, h * 0.5), mat("#FFFFFF", rough=0.3, metal=0.3), root, n=24)
            cyl("can_top", 0.27, 0.04, (0, 0, h - 0.02), alu, root, n=24); cyl("can_bot", 0.27, 0.04, (0, 0, 0.02), alu, root, n=24)
            soda = mat("#5A2E12", rough=0.08, coat=1.0)
            for k in range(4): bits(ctx, f"soda{k}", 16, r["t_pop"] + k * 0.25, (0, 0, BZ + 0.22), soda, rnd, size=(0.03, 0.06), speed=(1.5, 4.0), up=(0.0, 0.8))
            splat("sodap", r["t_pop"], r["t1"], 0.95, soda, BZ + 0.006, 2.5)
        elif name == "GOLF BALL":
            m = mat("#F7F7F2", rough=0.3, coat=0.5); o = sphere("golf", h / 2, m, 28, root); o.location.z = h / 2
            bits(ctx, "gb", 30, r["t_pop"], (0, 0, BZ + 0.14), m, rnd, cube=True, size=(0.05, 0.11), speed=(2.5, 7.0), up=(0.0, 0.8))
            bits(ctx, "gcore", 14, r["t_pop"], (0, 0, BZ + 0.14), mat("#2F6FD6", rough=0.5), rnd, size=(0.05, 0.09), speed=(2.0, 6.0), up=(0.0, 0.8))
        else:   # DIAMOND: brilliant cut (toy), glowing faintly so it reads on a phone
            dm = bpy.data.materials.new("diamond"); dm.use_nodes = True; b = dm.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = hexcol("#BFF3FF"); b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 2.2
            b.inputs["Roughness"].default_value = 0.02; b.inputs["Emission Color"].default_value = hexcol("#9FE8FF"); b.inputs["Emission Strength"].default_value = 0.35
            cyl("dia_low", 0.02, h * 0.62, (0, 0, h * 0.31), dm, root, r2=0.42, n=8)
            cyl("dia_top", 0.42, h * 0.38, (0, 0, h * 0.81), dm, root, r2=0.24, n=8)
            for o in root.children: o.visible_shadow = False
            cyl("dia_stand", 0.16, 0.1, (0, 0, 0.05), mat("#2A2C33", rough=0.4, metal=0.8), root, n=16)
            K._light("POINT", "dial", (0, -0.9, BZ + 0.6), energy=40, color="#BFEFFF", shadow_soft_size=0.3)
            sp = mat("#FFD27A", emit=30.0); sp.name = "spark"
            t = r["touch"] + 2.0
            while t < r["t_pop"]:
                s = (t - r["touch"]) / (r["t_pop"] - r["touch"])
                bits(ctx, f"spk{int(t * 100)}", 3 + int(6 * s), t, (0, 0, BZ + h), sp, rnd, size=(0.012, 0.025), speed=(2.0, 6.0), up=(0.0, 0.8))
                t += rnd.uniform(0.25, 0.9) * (1.2 - s)
            bits(ctx, "spkbig", 60, r["t_pop"], (0, 0, BZ + h), sp, rnd, size=(0.015, 0.035), speed=(2.0, 8.0), up=(0.0, 0.8))
            bits(ctx, "bolt", 8, r["t_pop"], (0, 0.2, TZ + 4.0), mat("#8E95A3", rough=0.3, metal=1.0), rnd, cube=True, size=(0.05, 0.08), speed=(1.5, 4.0), up=(0.0, 0.8))
            # smoke from the burst cylinder
            t = r["t_pop"]
            while t < r["t1"]:
                ctx["puffs"].append(dict(kind="smoke", t0=t, life=rnd.uniform(1.4, 2.4), p0=(rnd.uniform(-0.3, 0.3), 0.0, TZ + 3.2 + rnd.uniform(-0.4, 0.4)),
                                         v=(rnd.uniform(-0.4, 0.4), rnd.uniform(-0.3, 0.0), rnd.uniform(0.5, 1.2)), s0=0.15, s1=rnd.uniform(0.6, 1.0),
                                         a=rnd.uniform(0.3, 0.55) * max(0.25, 1 - (t - r["t_pop"]) / 6.0), ph=rnd.uniform(0, 6.28)))
                t += rnd.uniform(0.04, 0.1)
        vis_end = F_END + 1 if r["wins"] else f1
        for o in [root] + list(root.children): key_vis(o, f0, vis_end)
        if not r["wins"]:
            for f in range(f0, f1 + 1):
                t = (f - 1) / FPS; s = max(0.02, T.squash(r, t))
                if name == "GOLF BALL" and t >= r["t_pop"]: s = 0.02
                w = min(CLAY_W if name == "CLAY BALL" else 2.3, 1 / math.sqrt(s)) if name != "SODA CAN" else min(1.5, 1 + (1 - s) * 0.55)
                if name == "EGG" and t >= r["t_pop"]: w = min(w, 1.6)
                root.scale = (w, w, s); root.keyframe_insert("scale", frame=f)
            if name == "GOLF BALL":      # gone after the pop: only fragments
                for o in list(root.children): key_vis(o, f0, fr(r["t_pop"]))
    hero(ctx, sc); cameras(ctx, sc)
    return sc, ctx


def hero(ctx, sc):
    rig = ctx["rig"]; neck = rig["neck"]; root = rig["root"]
    shR, shL = rig["armR"], rig["armL"]
    bpy.context.view_layer.update()
    offR = shR.matrix_world.translation.x - root.matrix_world.translation.x
    arm, other, off_x = (shR, shL, offR) if offR < 0 else (shL, shR, shL.matrix_world.translation.x - root.matrix_world.translation.x)
    face = {}
    btn = Vector((2.35, -0.6, TZ + 0.75))
    for r in T.TL:
        for f in range(fr(r["t0"]), fr(r["t1"]) + 1):
            t = (f - 1) / FPS
            shw = Vector((CHAR_X + off_x, CHAR_Y, 3.1))
            th0, ph0 = base.arm_angles((btn - shw).normalized())
            u = max(0.0, 1 - abs(t - r["start"]) / 0.55); u = u * u * (3 - 2 * u)       # reach for the button, press, come back
            arm.rotation_euler = (-0.3 * (1 - u) + th0 * u, 0, ph0 * u); arm.keyframe_insert("rotation_euler", frame=f)
            cover = 1.0 if (r["wins"] and t >= r["t_pop"] - 0.1) else 0.0
            other.rotation_euler = (-0.2 - 2.3 * cover, 0, 0); other.keyframe_insert("rotation_euler", frame=f)
            hv = Vector((0, 0, T.BASE_Z + T.gap(r, t) * 0.5)) - Vector((CHAR_X, CHAR_Y, 4.3))
            pitch = math.atan2(-hv.z, math.hypot(hv.x, hv.y)) * 0.8; yaw = math.atan2(hv.x, -hv.y) * 0.75
            neck.rotation_euler = (max(-0.2, min(0.5, pitch)), 0, max(-0.9, min(0.9, yaw))); neck.keyframe_insert("rotation_euler", frame=f)
            if t < r["touch"]: e = "grin" if not r["wins"] else "smug"
            elif r["wins"]: e = "smug" if t < r["touch"] + 4 else ("shock" if t < r["t_pop"] + 3.5 else "squeeze")
            elif t < r["t_pop"]: e = "happy"
            elif t < r["t_pop"] + 0.9: e = "squeeze" if r["i"] >= 1 else "laugh"
            else: e = "laugh"
            face[f] = e
    Bd.key_faces(rig, face, 1, T.FRAMES + 1)


def cameras(ctx, sc):
    def cam(name, lens):
        c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); link(c); c.data.lens = lens
        c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 24 * 16 / 9; c.data.sensor_width = 24; c.data.dof.use_dof = True
        return c
    W = cam("camW", 32); M = cam("camM", 55)
    W.data.dof.aperture_fstop = 4.0; M.data.dof.aperture_fstop = 2.4
    ctx["cams"] = dict(W=W, M=M); sched = []
    for r in T.TL:
        sched += [(r["t0"], "W"), (r["touch"] - 0.25, "M")]
        if r["wins"]: sched += [(r["touch"] + 5.0, "W"), (r["touch"] + 7.5, "M"), (r["t_pop"] + 0.9, "W")]
        else: sched.append((r["end"] + T.HOLD * 0.75, "W"))
    ctx["sched"] = sorted(sched)
    for f in range(1, T.FRAMES + 2):
        t = (f - 1) / FPS; r = T.round_at(t)
        u = (t - r["t0"]) / (r["t1"] - r["t0"])
        dist = 9.4 - 0.7 * u
        W.location = (1.3, -dist, TZ + 2.9); K.aim(W, (0.75, 0.3, TZ + 2.05)); W.data.dof.focus_distance = dist
        g = T.gap(r, min(t, r["end"] + T.HOLD)) if not r["wins"] else r["h"]
        zf = T.BASE_Z + max(0.12, min(g, 1.2) * 0.5)
        push = 0.5 * min(1.0, max(0.0, (t - r["touch"]) / max(0.1, r["crush"])))
        sh = 0.0
        if r["wins"] and r["touch"] < t < r["t_pop"] + 0.4: sh = 0.01 * ((t - r["touch"]) / (r["t_pop"] - r["touch"])) ** 2
        M.location = (-0.6 + sh * math.sin(f * 3.1), -(2.3 + 1.7 * r["h"]) + push * r["h"], zf + 0.32 + 0.2 * r["h"] + sh * math.cos(f * 4.3)); K.aim(M, (0, 0, zf)); M.data.dof.focus_distance = (Vector((0, -0.3, zf)) - M.location).length
        for c in (W, M):
            c.keyframe_insert("location", frame=f); c.keyframe_insert("rotation_euler", frame=f); c.data.dof.keyframe_insert("focus_distance", frame=f)


def cam_at(ctx, t):
    cur = "W"
    for ts, c in ctx["sched"]:
        if t >= ts: cur = c
    return ctx["cams"][cur]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--frames", default=None)
    ap.add_argument("--list", default=None); ap.add_argument("--res", type=int, default=720)
    ap.add_argument("--samples", type=int, default=10); ap.add_argument("--step", type=int, default=1)
    a = ap.parse_args(argv); os.makedirs(a.out, exist_ok=True)
    sc, ctx = build(a)
    base.render_settings(sc, a.res, a.samples)
    if a.list: frames = [int(x) for x in a.list.split(",")]
    elif a.frames:
        lo, hi = (int(x) for x in a.frames.split("-")); frames = list(range(lo, hi + 1, a.step))
    else: frames = list(range(1, T.FRAMES + 1, a.step))
    import time
    for f in frames:
        t0 = time.time()
        sc.frame_set(f); sc.camera = cam_at(ctx, (f - 1) / FPS)
        json.dump(base.project_puffs(sc, sc.camera, ctx, (f - 1) / FPS), open(os.path.join(a.out, f"f{f:05d}.json"), "w"))
        sc.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
