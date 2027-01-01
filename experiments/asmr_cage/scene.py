"""Blender scene for the CAGE video (glass ball, marble stairs, breathing cage of gold rods). Reads the baked simulation and renders frames.

    python experiments/asmr_rings/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
"""
import os, sys, math, argparse
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim as S
import timeline as T

THEMES = {
    "coral": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.62, 0.10, 0.06), (0.28, 0.035, 0.03)), metal=(1.0, 0.70, 0.27)),
    "azure": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.02, 0.20, 0.55), (0.006, 0.05, 0.20)), metal=(1.0, 0.70, 0.27)),
    "plum":  dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.30, 0.03, 0.34), (0.09, 0.01, 0.13)), metal=(1.0, 0.70, 0.27)),
    "navy":  dict(m1=(0.82, 0.80, 0.77), m2=(0.68, 0.65, 0.62), vein=(0.50, 0.33, 0.14), wall=((0.035, 0.10, 0.26), (0.008, 0.02, 0.07)), metal=(1.0, 0.70, 0.27)),
    "teal":  dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.015, 0.16, 0.19), (0.006, 0.05, 0.07)), metal=(1.0, 0.70, 0.27)),
}
DEPTH = 0.95


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh_obj(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces]); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat: me.materials.append(mat)
    return ob


def gold(th, name="gold", rough=0.07):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*th["metal"], 1); b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    return m


def marble(th, scale=1.0, seed=0.0):
    m = bpy.data.materials.new("marble"); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (seed, seed * 1.7, seed * 0.6)
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    # domain warp
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.9; nz.inputs["Detail"].default_value = 5; nz.inputs["Roughness"].default_value = 0.6
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])
    sc = N.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs["Scale"].default_value = 1.1
    L.new(nz.outputs["Color"], sc.inputs[0])
    add = N.new("ShaderNodeVectorMath"); add.operation = "ADD"; L.new(mp.outputs["Vector"], add.inputs[0]); L.new(sc.outputs["Vector"], add.inputs[1])

    def veins(s, width, rnd):
        v = N.new("ShaderNodeTexVoronoi"); v.feature = "DISTANCE_TO_EDGE"; v.inputs["Scale"].default_value = s; v.inputs["Randomness"].default_value = rnd
        L.new(add.outputs["Vector"], v.inputs["Vector"])
        r = N.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; r.inputs["From Min"].default_value = 0.0; r.inputs["From Max"].default_value = width
        r.inputs["To Min"].default_value = 1.0; r.inputs["To Max"].default_value = 0.0
        L.new(v.outputs["Distance"], r.inputs["Value"]); return r.outputs["Result"]
    v1 = veins(0.7, 0.022, 1.0); v2 = veins(1.7, 0.012, 1.0)
    # veins fade in and out along their length
    fz = N.new("ShaderNodeTexNoise"); fz.inputs["Scale"].default_value = 1.6; fz.inputs["Detail"].default_value = 2
    L.new(mp.outputs["Vector"], fz.inputs["Vector"])
    fr = N.new("ShaderNodeMapRange"); fr.inputs["From Min"].default_value = 0.38; fr.inputs["From Max"].default_value = 0.62; L.new(fz.outputs["Fac"], fr.inputs["Value"])
    m2 = N.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; L.new(v2, m2.inputs[0]); L.new(fr.outputs["Result"], m2.inputs[1])
    m2b = N.new("ShaderNodeMath"); m2b.operation = "MULTIPLY"; m2b.inputs[1].default_value = 0.55; L.new(m2.outputs[0], m2b.inputs[0])
    vmax = N.new("ShaderNodeMath"); vmax.operation = "MAXIMUM"; L.new(v1, vmax.inputs[0]); L.new(m2b.outputs[0], vmax.inputs[1])
    # cloudy base
    cl = N.new("ShaderNodeTexNoise"); cl.inputs["Scale"].default_value = 1.3; cl.inputs["Detail"].default_value = 8; cl.inputs["Roughness"].default_value = 0.7
    L.new(add.outputs["Vector"], cl.inputs["Vector"])
    cr = N.new("ShaderNodeMapRange"); cr.inputs["From Min"].default_value = 0.3; cr.inputs["From Max"].default_value = 0.7; L.new(cl.outputs["Fac"], cr.inputs["Value"])
    base = N.new("ShaderNodeMix"); base.data_type = "RGBA"; base.inputs["A"].default_value = (*th["m1"], 1); base.inputs["B"].default_value = (*th["m2"], 1)
    L.new(cr.outputs["Result"], base.inputs["Factor"])
    col = N.new("ShaderNodeMix"); col.data_type = "RGBA"; col.inputs["B"].default_value = (*th["vein"], 1)
    L.new(base.outputs["Result"], col.inputs["A"]); L.new(vmax.outputs[0], col.inputs["Factor"])
    L.new(col.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.16
    b.inputs["Coat Weight"].default_value = 0.6; b.inputs["Coat Roughness"].default_value = 0.05
    b.inputs["IOR"].default_value = 1.5
    return m


def extrude(name, poly, mat, bevel=0.0, depth=DEPTH):
    """Prism from a closed counter-clockwise outline in (x, z)."""
    n = len(poly); V = [(x, -depth, z) for x, z in poly] + [(x, depth, z) for x, z in poly]
    F = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    ob = mesh_obj(name, V, F, mat)
    if bevel:
        bv = ob.modifiers.new("b", "BEVEL"); bv.width = bevel; bv.segments = 4; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(40)
    ob.modifiers.new("n", "WEIGHTED_NORMAL"); return ob


def cyl(r, y0, y1, x, z, mat, verts=128, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=y1 - y0, vertices=verts, location=(x, (y0 + y1) / 2, z), rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object; o.data.materials.append(mat); bpy.ops.object.shade_smooth()
    if bevel: bv = o.modifiers.new("b", "BEVEL"); bv.width = bevel; bv.segments = 4; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(40)
    o.modifiers.new("n", "WEIGHTED_NORMAL"); return o


def revolve(name, prof, mat, n=128):
    """Solid of revolution around the vertical axis from a closed outline in (r, z)."""
    m = len(prof); V = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for k in range(n) for r, z in prof]
    F = [(k * m + i, ((k + 1) % n) * m + i, ((k + 1) % n) * m + (i + 1) % m, k * m + (i + 1) % m) for k in range(n) for i in range(m)]
    ob = mesh_obj(name, V, F, mat); ob.modifiers.new("n", "WEIGHTED_NORMAL"); return ob


NR, RM, RK, ROD = 12, 56, 10, 0.036          # rods of the cage, points along each, points around, thickness


def rod_verts(t):
    """Vertices of the rods of the cage at machine time t: each follows the breathing radius and the twist of the simulation."""
    z = np.linspace(-0.05, S.CAGE_H, RM); u = np.clip(z / S.CAGE_H, 0, 1); rho = S.cage_radius(np.clip(z, 0, S.CAGE_H), t); tw = S.cage_twist(u, t)
    out = []
    for k in range(NR):
        th = 2 * math.pi * k / NR + tw * (1 if k % 2 == 0 else 1); c = np.stack([rho * np.cos(th), rho * np.sin(th), z], 1)
        tg = np.gradient(c, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True)
        er = np.stack([np.cos(th), np.sin(th), np.zeros(RM)], 1); n = er - (er * tg).sum(1, keepdims=True) * tg; n /= np.linalg.norm(n, axis=1, keepdims=True); bn = np.cross(tg, n)
        a = np.linspace(0, 2 * math.pi, RK, endpoint=False)
        rr = np.full(RM, ROD); rr[-1] = ROD * 0.55; rr[-2] = ROD * 0.9
        ring = c[:, None] + rr[:, None, None] * (np.cos(a)[None, :, None] * n[:, None] + np.sin(a)[None, :, None] * bn[:, None])
        out.append(ring.reshape(-1, 3))
    return np.concatenate(out)


def machine(mar, mar2, gd, dark):
    """Staircase, pedestal with its hole and the cage: the shapes the simulation collides with."""
    BACK = 5.0
    pts = [(S.STEPS[0][0], S.STEP_BOT)] + [(S.STEPS[-1][1], S.STEP_BOT)]
    for (x0, x1, h) in reversed(S.STEPS): pts += [(x1, h), (x0, h)]
    # each tread is its own block, like the simulation
    for i, (x0, x1, h) in enumerate(S.STEPS):
        extrude(f"step{i}", [(x0, S.STEP_BOT), (x1 + (0.1 if i < len(S.STEPS) - 1 else 0), S.STEP_BOT), (x1 + (0.1 if i < len(S.STEPS) - 1 else 0), h), (x0, h)], mar, S.FIL)
        cyl(0.07, DEPTH - 0.02, BACK, (x0 + x1) / 2, S.STEP_BOT + 0.3, gd, 32)
    for x in (S.STEPS[0][0] + 0.5,): pass
    extrude("stair_edge", [(S.STEPS[0][0], S.STEP_BOT - 0.09), (S.STEPS[-1][1], S.STEP_BOT - 0.09), (S.STEPS[-1][1], S.STEP_BOT), (S.STEPS[0][0], S.STEP_BOT)], gd, 0.02, DEPTH + 0.03)
    ped = revolve("pedestal", [(S.HOLE + 0.4, -7.0), (S.PED_R, -7.0), (S.PED_R, 0.0), (S.HOLE, 0.0), (S.HOLE, -0.07), (S.HOLE + 0.4, -0.12)], mar2, 160)
    bv = ped.modifiers.new("b", "BEVEL"); bv.width = 0.05; bv.segments = 5; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(40)
    ped.modifiers.move(1, 0)
    for R_, r_, z_ in ((S.CAGE_BASE, 0.05, 0.012), (S.HOLE + 0.035, 0.035, 0.0), (S.PED_R - 0.22, 0.03, 0.0)):
        bpy.ops.mesh.primitive_torus_add(major_radius=R_, minor_radius=r_, major_segments=128, minor_segments=24, location=(0, 0, z_))
        o = bpy.context.object; o.data.materials.append(gd); bpy.ops.object.shade_smooth()
    revolve("pit", [(0.0, -3.6), (S.HOLE + 0.39, -3.6), (S.HOLE + 0.39, -0.1), (S.HOLE + 0.38, -0.1), (S.HOLE + 0.38, -3.59), (0.0, -3.59)], dark, 64)       # the inside of the hole: black
    F = []
    for k in range(NR):
        o = k * RM * RK
        F += [(o + i * RK + j, o + i * RK + (j + 1) % RK, o + (i + 1) * RK + (j + 1) % RK, o + (i + 1) * RK + j) for i in range(RM - 1) for j in range(RK)]
        F.append(tuple(o + (RM - 1) * RK + j for j in range(RK)))
    return mesh_obj("cage", rod_verts(0.0), F, gd)


def glass_mat():
    """Clear glass with a breath of blue; its shadow lets the light through instead of being a black blob."""
    m = bpy.data.materials.new("glass"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; out = nt.nodes["Material Output"]
    b.inputs["Base Color"].default_value = (0.93, 0.98, 1.0, 1); b.inputs["Roughness"].default_value = 0.0; b.inputs["IOR"].default_value = 1.42
    b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["Coat Weight"].default_value = 0.5; b.inputs["Coat Roughness"].default_value = 0.02
    lp = nt.nodes.new("ShaderNodeLightPath"); tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (0.62, 0.72, 0.80, 1)
    mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"]); return m


CAM_WIDE, CAM_NEAR = Vector((-1.5, 0, 3.3)), Vector((0.0, 0, 1.55))


def frame_camera(z):
    """z = 0: the whole machine; z = 1: moved in on the cage."""
    co = bpy.context.scene.camera; z = z * z * (3 - 2 * z); m = 1 + (T.CFG["zoom"] - 1) * z
    tgt = CAM_WIDE.lerp(CAM_NEAR, z); pitch, yaw, Dc = math.radians(19 + 4 * z), math.radians(7), 28.5 / m
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()


def build(theme):
    clear(); th = THEMES[theme]; sc = bpy.context.scene
    gd = gold(th); mar = marble(th, 1.0, 3.0); mar2 = marble(th, 0.8, 11.0)
    dark = bpy.data.materials.new("dark"); dark.use_nodes = True; dark.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.004, 0.004, 0.006, 1)
    cage = machine(mar, mar2, gd, dark)
    B = S.body_for(S.LEVELS[0]); ball = mesh_obj("ball", B.V0 + np.array([0, 0, 20.0]), B.F, glass_mat())
    ss = ball.modifiers.new("s", "SUBSURF"); ss.levels = 2; ss.render_levels = 2
    # wall
    wm = bpy.data.materials.new("wall"); wm.use_nodes = True; nt = wm.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -6; mr.inputs["From Max"].default_value = 9; nt.links.new(sx.outputs["Z"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*th["wall"][1], 1); mx.inputs["B"].default_value = (*th["wall"][0], 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 5.2, 2), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(wm)
    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        d = Vector((0, 0, 3.2)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (-7, -9, 13), 9, 1900, (1.0, 0.97, 0.93))
    area("fill", (9, -10, 2), 10, 800, (0.90, 0.95, 1.0))
    area("top", (0, -2, 16), 6, 500)
    area("strip", (6.5, -4, 6), 1.2, 1100, (1, 1, 1), 9)
    area("strip2", (-6.5, -3, 3), 1.0, 700, (1, 1, 1), 8)
    area("low", (-5, -12, -3), 8, 300, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Strength"].default_value = 0.4
    gr = w.node_tree.nodes.new("ShaderNodeTexGradient"); tcw = w.node_tree.nodes.new("ShaderNodeTexCoord"); mpw = w.node_tree.nodes.new("ShaderNodeMapping")
    mpw.inputs["Rotation"].default_value = (0, math.pi / 2, 0)
    w.node_tree.links.new(tcw.outputs["Generated"], mpw.inputs["Vector"]); w.node_tree.links.new(mpw.outputs["Vector"], gr.inputs["Vector"])
    rp = w.node_tree.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (0.9, 0.92, 1.0, 1); rp.color_ramp.elements[1].color = (0.10, 0.09, 0.08, 1)
    w.node_tree.links.new(gr.outputs["Fac"], rp.inputs["Fac"]); w.node_tree.links.new(rp.outputs["Color"], bg.inputs["Color"])
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    frame_camera(0)
    return ball, cage


def setup_render(res, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
    try:
        sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception as e:
        print("denoiser:", e)
    sc.cycles.max_bounces = 12; sc.cycles.glossy_bounces = 6; sc.cycles.diffuse_bounces = 2; sc.cycles.transmission_bounces = 10; sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
    sc.render.resolution_x = res; sc.render.resolution_y = res * 16 // 9; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 95
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.threads_mode = "AUTO"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--frames"); ap.add_argument("--list"); ap.add_argument("--res", type=int, default=1080)
    ap.add_argument("--samples", type=int, default=48); ap.add_argument("--theme", default=T.CFG["theme"])
    a = ap.parse_args()
    frames = [int(x) for x in a.list.split(",")] if a.list else list(range(int(a.frames.split("-")[0]), int(a.frames.split("-")[1]) + 1))
    C = T.load_cache()
    ball, cage = build(a.theme); setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True); me = ball.data
    import time
    for f in frames:
        t0 = time.time()
        me.vertices.foreach_set("co", T.verts_at(C, f).astype(np.float32).ravel()); me.update()
        cage.data.vertices.foreach_set("co", rod_verts(T.sim_time_at(f)).astype(np.float32).ravel()); cage.data.update()
        frame_camera(T.pose_at(f)[1])
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
