"""ICE BALL vs HOT PAN (ASMR levels). Same workshop and hero as experiments/asmr_ball; frames rendered one by one.

  python experiments/asmr_pan/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]"""
import sys, os, math, random, argparse, json, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
BALL = os.path.join(HERE, "..", "asmr_ball")
sys.path.insert(0, BALL); sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import scene as base            # the ball-vs-ice scene: workshop, hero, tongs, steam projection, render settings
sys.path.remove(BALL)
_spec = importlib.util.spec_from_file_location("pan_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
import bpy, bmesh
from mathutils import Vector
import build as Bd
from build import mat, box, cyl, hexcol
import kit as K

FPS = T.FPS; TZ = T.TZ; PAN_Z = T.PAN_Z; PAN_R = T.PAN_R; R0 = T.R0
CHAR_X, CHAR_Y = 1.75, 1.95
link, key_vis = base.link, base.key_vis


def fr(t):
    return int(round(t * FPS)) + 1


def glow_mat(name, color, rough=0.5, metal=0.8):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol(color); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    bb = nt.nodes.new("ShaderNodeBlackbody"); bb.name = "bb"; bb.inputs[0].default_value = 900
    nt.links.new(bb.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.0
    return m


def ring_wall(name, r0, r1, z0, z1, material, seg=48):
    """Hollow cylinder wall (pan rim)."""
    vs, fs = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg; c, s = math.cos(a), math.sin(a)
        vs += [(r0 * c, r0 * s, z0), (r1 * c, r1 * s, z0), (r1 * c, r1 * s, z1), (r0 * c, r0 * s, z1)]
    for i in range(seg):
        j = (i + 1) % seg; a, b = 4 * i, 4 * j
        fs += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1), (a + 2, a + 3, b + 3, b + 2), (a + 3, a, b, b + 3)]
    o = base.mesh_obj(name, vs, fs, material, smooth=False)
    return o


def uv_sphere(name, r, material, seg=32):
    o = bpy.data.objects.new(name, bpy.data.meshes.new(name)); link(o)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r); bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth = True
    o.data.materials.append(material)
    return o


def build(args):
    sc = Bd.setup_scene(); random.seed(2)
    base.build_set(sc)
    rig = base.build_hero(sc)
    rig["root"].location = (CHAR_X, CHAR_Y, 0)
    rnd = random.Random(5)
    ctx = dict(rig=rig, puffs=[])
    F_END = T.FRAMES + 1
    # ---- burner + pan
    dark = mat("#2A2C33", rough=0.45, metal=0.7)
    box("stove", (2.3, 2.3, 0.34), (0, 0, TZ + 0.17), None, material=dark, bevel=0.05)
    box("knob", (0.3, 0.12, 0.2), (0.6, -1.2, TZ + 0.17), "#C8323C", bevel=0.04)
    for k in range(4):   # pan supports
        a = k * math.pi / 2 + math.pi / 4
        box(f"sup{k}", (0.12, 0.5, 0.16), (0.8 * math.cos(a), 0.8 * math.sin(a), TZ + 0.42), None, material=dark, rot=(0, 0, a + math.pi / 2))
    flame_m = mat("#3A8BFF", emit=6.0); flame_m.name = "flame"
    flames = []
    for k in range(14):
        a = 2 * math.pi * k / 14
        f = cyl(f"flame{k}", 0.09, 0.3, (0.62 * math.cos(a), 0.62 * math.sin(a), TZ + 0.36), flame_m, r2=0.01, n=8)
        flames.append(f)
    pan_m = glow_mat("pan", "#26272B", rough=0.55, metal=0.85)
    cyl("pan_base", PAN_R + 0.12, 0.1, (0, 0, PAN_Z - 0.05), pan_m, n=48)
    rim = ring_wall("pan_rim", PAN_R, PAN_R + 0.12, PAN_Z - 0.1, PAN_Z + 0.34, pan_m)
    box("pan_handle", (1.9, 0.26, 0.12), (-(PAN_R + 1.0), 0.0, PAN_Z + 0.26), None, material=mat("#1B1C20", rough=0.6), bevel=0.04)
    pan_glow = K._light("POINT", "panglow", (0, 0, PAN_Z + 0.5), energy=0, color="#FF7A2A", shadow_soft_size=1.2)
    bsdf = pan_m.node_tree.nodes["Principled BSDF"]; bb = pan_m.node_tree.nodes["bb"]
    fb = flame_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f in range(1, F_END + 1):
        t = (f - 1) / FPS; r = T.round_at(t)
        Tp = T.pan_temp(r, t)
        k = max(0.0, min(1.0, (Tp - 330) / 670))
        bb.inputs[0].default_value = 900 + Tp * 0.38; bb.inputs[0].keyframe_insert("default_value", frame=f)     # shifted warmer so 500°C already reads as red-hot
        bsdf.inputs["Emission Strength"].default_value = 0.75 * k ** 1.9; bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
        pan_glow.data.energy = 260 * k ** 1.8; pan_glow.data.keyframe_insert("energy", frame=f)
        if f % 2 == 1:
            fl = 0.5 + 1.4 * (Tp / 1000) ** 0.6
            for i, o in enumerate(flames):
                s = fl * (0.85 + 0.3 * math.sin(f * 1.7 + i * 2.1))
                o.scale = (1 + 0.3 * fl, 1 + 0.3 * fl, s); o.keyframe_insert("scale", frame=f)
    # ---- per round: ice ball, puddle, spit droplets, steam
    ice = base.ice_mat(); water = mat("#BFE6FF", rough=0.04, coat=1.0)
    tongs = base.tongs_obj(); ctx["tongs"] = tongs
    ctx["rounds"] = []
    for r in T.TL:
        i = r["i"]; f0, f1 = fr(r["t0"]), fr(r["t1"])
        ball = uv_sphere(f"ice{i}", R0, ice); ball.visible_shadow = False
        pud = cyl(f"pud{i}", 1.0, 0.014, (0, 0, PAN_Z + 0.007), water, n=40)
        last = i == len(T.TL) - 1
        key_vis(ball, f0, F_END + 1 if last else fr(r["end"]) + 1); key_vis(pud, f0, f1)
        for f in range(f0, f1 + 1):
            t = (f - 1) / FPS
            x, y, z, s = T.ball(r, t)
            s = max(0.02, s)
            ball.location = (x, y, z); ball.scale = (s, s, s * (1.0 if (t < r["contact"] or r["floats"]) else 0.86))
            ball.rotation_euler = (t * (3.0 if r["floats"] else 0.3), 0, t * (2.2 if r["floats"] else 0.2))
            for p in ("location", "scale", "rotation_euler"): ball.keyframe_insert(p, frame=f)
            pr = max(0.001, T.puddle(r, t))
            pud.location = (x * 0.5, y * 0.5, PAN_Z + 0.007); pud.scale = (pr, pr * 0.92, 1)
            pud.keyframe_insert("location", frame=f); pud.keyframe_insert("scale", frame=f)
        # spitting droplets (melting rounds) / racing Leidenfrost droplets (level 5)
        if not r["floats"]:
            t = r["contact"]; n = 0
            while t < r["end"] + 0.6 and n < 160:
                h = T.heat(r, t)
                rate = 2 + 38 * h * (r["temp"] / 500) ** 1.2
                t += rnd.expovariate(rate)
                bx, by, bz, bs = T.ball(r, t)
                a = rnd.uniform(0, 6.283); sp = rnd.uniform(0.8, 2.0) * (0.6 + r["temp"] / 600); vz = rnd.uniform(1.6, 3.6) * (0.6 + r["temp"] / 700)
                d = uv_sphere("drop", rnd.uniform(0.03, 0.065), water, seg=10); d.visible_shadow = False
                life = 2 * vz / 9.8
                fa, fb_ = fr(t), fr(t + life) + 1
                key_vis(d, fa, fb_ + 1)
                rr0 = R0 * bs * 0.8
                for f in range(fa, fb_ + 1):
                    u = (f - fa) / FPS
                    d.location = (bx + (rr0 + sp * u) * math.cos(a), by + (rr0 + sp * u) * math.sin(a), PAN_Z + 0.05 + max(0.0, vz * u - 4.9 * u * u))
                    d.keyframe_insert("location", frame=f)
                n += 1
        else:
            for k in range(9):
                d = uv_sphere(f"leid{k}", rnd.uniform(0.07, 0.12), water, seg=12); d.visible_shadow = False
                ta = r["contact"] + 0.8 + k * 1.5
                key_vis(d, fr(ta), F_END + 1)
                rad = rnd.uniform(0.5, PAN_R - 0.2); w = rnd.uniform(1.5, 3.2) * rnd.choice((-1, 1)); ph = rnd.uniform(0, 6.283)
                for f in range(fr(ta), F_END + 1):
                    t = (f - 1) / FPS; s = t - ta
                    rr = rad * (0.75 + 0.25 * math.sin(s * 1.3 + k))
                    d.location = (rr * math.cos(ph + w * s), rr * math.sin(ph + w * s), PAN_Z + d.dimensions.z * 0.5 + 0.03 + 0.015 * math.sin(s * 11 + k))
                    d.keyframe_insert("location", frame=f)
        # steam
        t = r["contact"]
        while t < r["t1"]:
            h = T.heat(r, t)
            rate = 2 + 20 * h + (14 if t - r["contact"] < 0.3 else 0)
            t += 1.0 / rate * rnd.uniform(0.6, 1.4)
            if h <= 0.01: continue
            bx, by, bz, bs = T.ball(r, t)
            if not r["floats"] and t > r["end"]: bx, by = bx * 0.5, by * 0.5
            a = rnd.uniform(0, 6.283); rr = R0 * max(bs, 0.3) * rnd.uniform(0.3, 1.0)
            ctx["puffs"].append(dict(kind="steam", t0=t, life=rnd.uniform(1.0, 2.0),
                                     p0=(bx + rr * math.cos(a), by + rr * math.sin(a), PAN_Z + 0.08),
                                     v=(rnd.uniform(-0.3, 0.3), rnd.uniform(-0.25, 0.1), rnd.uniform(0.8, 1.6)),
                                     s0=rnd.uniform(0.1, 0.16), s1=rnd.uniform(0.45, 0.85) * (0.7 + 0.5 * h),
                                     a=rnd.uniform(0.25, 0.5) * (0.35 + 0.65 * h), ph=rnd.uniform(0, 6.28)))
        ctx["rounds"].append(dict(r=r, ball=ball))
    hero(ctx, sc)
    cameras(ctx, sc)
    return sc, ctx


def hero(ctx, sc):
    rig = ctx["rig"]; tongs = ctx["tongs"]; neck = rig["neck"]; root = rig["root"]
    shR, shL = rig["armR"], rig["armL"]
    bpy.context.view_layer.update()
    offR = shR.matrix_world.translation.x - root.matrix_world.translation.x
    arm, other, off_x, hand = (shR, shL, offR, rig["handR"]) if offR < 0 else (shL, shR, shL.matrix_world.translation.x - root.matrix_world.translation.x, rig["handL"])
    face = {}
    for rd in ctx["rounds"]:
        r = rd["r"]; f0, f1 = fr(r["t0"]), fr(r["t1"])
        for f in range(f0, f1 + 1):
            t = (f - 1) / FPS
            shw = Vector((CHAR_X + off_x, CHAR_Y, 3.1))
            bx, by, bz, bs = T.ball(r, min(t, r["release"]))
            d = (Vector((bx, by, bz + R0)) - shw).normalized()
            th, ph = base.arm_angles(d)
            if t > r["release"] + 0.05:
                u = min(1.0, (t - r["release"] - 0.05) / 0.6); u = u * u * (3 - 2 * u)
                th, ph = th * (1 - u) + (-0.5) * u, ph * (1 - u)
            arm.rotation_euler = (th, 0, ph); arm.keyframe_insert("rotation_euler", frame=f)
            other.rotation_euler = (-0.2, 0, 0); other.keyframe_insert("rotation_euler", frame=f)
            x, y, z, s = T.ball(r, t)
            hv = Vector((x, y, z)) - Vector((CHAR_X, CHAR_Y, 4.3))
            pitch = math.atan2(-hv.z, math.hypot(hv.x, hv.y)) * 0.8; yaw = math.atan2(hv.x, -hv.y) * 0.7
            neck.rotation_euler = (max(-0.2, min(0.55, pitch)), 0, max(-0.7, min(0.7, yaw))); neck.keyframe_insert("rotation_euler", frame=f)
            if t < r["contact"]: e = "grin" if r["i"] < 4 else "smug"
            elif r["floats"]: e = "shock" if (t - r["contact"]) < 6 or t > r["end"] else "laugh"
            elif t < r["end"]: e = "shock" if (t - r["contact"]) < 0.7 and r["i"] >= 2 else "happy"
            else: e = "laugh" if r["i"] >= 2 else "happy"
            face[f] = e
    Bd.key_faces(rig, face, 1, T.FRAMES + 1)
    for rd in ctx["rounds"]:
        r = rd["r"]; f0, f1 = fr(r["t0"]), fr(r["t1"]); L = 1.0
        f_hide = min(f1, fr(r["release"]) + 30)
        for f in range(f0, f_hide):
            t = (f - 1) / FPS
            sc.frame_set(f)
            hw = hand.matrix_world.translation.copy()
            if t <= r["release"]:
                bx, by, bz, bs = T.ball(r, t)
                dv = Vector((bx, by, bz)) - hw; L = dv.length + R0 * 0.3; dirn = dv.normalized()
            else:
                dirn = ((hw - arm.matrix_world.translation) .normalized() + Vector((0, -0.3, 0.2))).normalized()
            tongs.location = hw; tongs.rotation_euler = dirn.to_track_quat('-Z', 'Y').to_euler(); tongs.scale = (1.6, 1.6, L)
            for p in ("location", "rotation_euler", "scale"): tongs.keyframe_insert(p, frame=f)
        tongs.hide_render = False; tongs.keyframe_insert("hide_render", frame=f0)
        tongs.hide_render = True; tongs.keyframe_insert("hide_render", frame=f_hide)


def cameras(ctx, sc):
    def cam(name, lens):
        c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); link(c); c.data.lens = lens
        c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 24 * 16 / 9; c.data.sensor_width = 24
        c.data.dof.use_dof = True
        return c
    W = cam("camW", 32); M = cam("camM", 50); Tp = cam("camT", 29)
    W.data.dof.aperture_fstop = 4.0; M.data.dof.aperture_fstop = 2.2; Tp.data.dof.aperture_fstop = 4.0
    ctx["cams"] = dict(W=W, M=M, T=Tp)
    sched = []
    for rd in ctx["rounds"]:
        r = rd["r"]
        sched.append((r["t0"], "W")); sched.append((r["contact"] - 0.15, "M"))
        if r["floats"]:
            c = r["contact"]
            sched += [(c + 3.2, "T"), (c + 7.5, "M"), (c + 11.0, "T"), (c + 14.5, "M"), (r["end"] + 0.6, "W")]
        else:
            if r["melt"] > 7: sched.append((r["contact"] + r["melt"] * 0.45, "T")); sched.append((r["contact"] + r["melt"] * 0.75, "M"))
    ctx["sched"] = sorted(sched)
    for f in range(1, T.FRAMES + 2):
        t = (f - 1) / FPS; r = T.round_at(t)
        x, y, z, s = T.ball(r, max(t, r["contact"]) if t > r["release"] else t)
        u = (t - r["t0"]) / (r["t1"] - r["t0"])
        dist = 7.6 - 0.8 * u
        W.location = (0.9 + 0.9, -dist, PAN_Z + 2.3); K.aim(W, (0.75, 0.5, PAN_Z + 0.9)); W.data.dof.focus_distance = dist
        fx, fy = x * 0.6, y * 0.6
        M.location = (fx - 1.5, -3.9, PAN_Z + 1.75); K.aim(M, (fx, fy, PAN_Z + 0.22)); M.data.dof.focus_distance = (Vector((x, y, PAN_Z + 0.2)) - M.location).length
        Tp.location = (0.0, -2.2, PAN_Z + 5.0); K.aim(Tp, (0, 0.12, PAN_Z)); Tp.data.dof.focus_distance = 5.5
        for c in (W, M, Tp):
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
