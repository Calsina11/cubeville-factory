"""Blender scene for the RING TOWER video. Reads the baked simulation and renders frames.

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
    "teal":  dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.015, 0.16, 0.19), (0.006, 0.05, 0.07)), metal=(1.0, 0.70, 0.27)),
}
# ball of every level: colour, metallic, roughness
BALLS = [((0.66, 0.014, 0.008), 0.0, 0.14)] * 5        # always the same red ball: only the softness changes (owner, 22-dic)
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


def ball_mat(i):
    c, met, ro = BALLS[i]; m = bpy.data.materials.new(f"ball{i}"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*c, 1); b["Metallic"].default_value = met; b["Roughness"].default_value = ro
    if not met:
        b["Coat Weight"].default_value = 1.0; b["Coat Roughness"].default_value = 0.03
        b["Subsurface Weight"].default_value = 0.06; b["Subsurface Radius"].default_value = tuple(0.3 + x for x in c); b["Subsurface Scale"].default_value = 0.12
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


def tower(mar, mar2, gd):
    """Three gold rings held by arms from a marble slab behind them, and the gold cup on its pedestal: the shapes the simulation collides with."""
    BACK = 1.75
    for k, (zk, h) in enumerate(S.RINGS):
        bpy.ops.mesh.primitive_torus_add(major_radius=h + S.RING_B, minor_radius=S.RING_B, major_segments=128, minor_segments=40, location=(0, 0, zk))
        o = bpy.context.object; o.data.materials.append(gd); bpy.ops.object.shade_smooth()
        cyl(0.075, h + 2 * S.RING_B - 0.03, BACK, 0, zk, gd, 48)                                    # arm
        cyl(0.2, BACK - 0.09, BACK, 0, zk, gd, 64, 0.02)                                             # rosette on the slab
    extrude("slab", [(-1.0, -1.9), (1.0, -1.9), (1.0, 11.5), (-1.0, 11.5)], mar, 0.04, 0.16).location.y = BACK + 0.16
    for x in (-1.0, 1.0): extrude(f"edge{x}", [(x - 0.05, -1.9), (x + 0.05, -1.9), (x + 0.05, 11.5), (x - 0.05, 11.5)], gd, 0.01, 0.19).location.y = BACK + 0.16
    cz, cr, ct, rim = S.BOWL; a0 = math.asin((rim - cz) / (cr + ct)); a1 = math.asin((rim - cz) / (cr - ct))
    prof = [((cr + ct) * math.cos(a), cz + (cr + ct) * math.sin(a)) for a in np.linspace(-math.pi / 2 + 1e-3, a0, 40)]
    prof += [((cr - ct) * math.cos(a), cz + (cr - ct) * math.sin(a)) for a in np.linspace(a1, -math.pi / 2 + 1e-3, 40)]
    revolve("cup", prof, gd)
    bot = cz - cr - ct
    revolve("stem", [(0.0, bot - 0.5), (0.5, bot - 0.5), (0.5, bot - 0.42), (0.16, bot - 0.34), (0.13, bot - 0.1), (0.3, bot + 0.03), (0.0, bot + 0.03)], gd, 96)
    revolve("plinth", [(0.0, bot - 1.2), (1.0, bot - 1.2), (1.0, bot - 0.5), (0.0, bot - 0.5)], mar2, 96).modifiers.new("b", "BEVEL").width = 0.03


def frame_camera(z, cz):
    """z = 0: most of the tower, following the ball; z = 1: moved in on the ring that is squeezing the ball (cz = its height)."""
    co = bpy.context.scene.camera; z = z * z * (3 - 2 * z); m = 1.3 + (T.CFG["zoom"] - 1.3) * z
    tgt = Vector((0.0, 0, 3.9)).lerp(Vector((0.0, 0, cz + 0.05)), 0.6 + 0.4 * z); tgt.x = 1.42 / m; pitch, yaw, Dc = math.radians(17 + 3 * z), math.radians(9 - 5 * z), 24.2 / m
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()


def build(theme):
    clear(); th = THEMES[theme]; sc = bpy.context.scene
    gd = gold(th); mar = marble(th, 1.0, 3.0); mar2 = marble(th, 1.25, 11.0)
    tower(mar, mar2, gd); spin = []
    mats = [ball_mat(i) for i in range(5)]
    B = S.body_for(S.LEVELS[0]); ball = mesh_obj("ball", B.V0 + np.array([0, 0, 20.0]), B.F, mats[0])
    ss = ball.modifiers.new("s", "SUBSURF"); ss.levels = 2; ss.render_levels = 2
    # wall
    wm = bpy.data.materials.new("wall"); wm.use_nodes = True; nt = wm.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -6; mr.inputs["From Max"].default_value = 9; nt.links.new(sx.outputs["Z"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*th["wall"][1], 1); mx.inputs["B"].default_value = (*th["wall"][0], 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 5.2, 2), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(wm)
    # light: big soft key from the upper left, fill from the right, a strip behind for the gold
    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        d = Vector((0, 0, 3.2)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (-7, -9, 13), 9, 1700, (1.0, 0.97, 0.93))
    area("fill", (9, -10, 2), 10, 700, (0.90, 0.95, 1.0))
    area("top", (0, -2, 16), 6, 450)
    area("strip", (6.5, -4, 6), 1.2, 900, (1, 1, 1), 9)
    area("low", (-5, -12, -3), 8, 300, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Strength"].default_value = 0.35
    gr = w.node_tree.nodes.new("ShaderNodeTexGradient"); tcw = w.node_tree.nodes.new("ShaderNodeTexCoord"); mpw = w.node_tree.nodes.new("ShaderNodeMapping")
    mpw.inputs["Rotation"].default_value = (0, math.pi / 2, 0)
    w.node_tree.links.new(tcw.outputs["Generated"], mpw.inputs["Vector"]); w.node_tree.links.new(mpw.outputs["Vector"], gr.inputs["Vector"])
    rp = w.node_tree.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (0.9, 0.92, 1.0, 1); rp.color_ramp.elements[1].color = (0.10, 0.09, 0.08, 1)
    w.node_tree.links.new(gr.outputs["Fac"], rp.inputs["Fac"]); w.node_tree.links.new(rp.outputs["Color"], bg.inputs["Color"])
    # camera: a little from the right, so the depth of the machine shows
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    frame_camera(0, 4.0)
    return ball, spin, mats


def setup_render(res, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
    try:
        sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception as e:
        print("denoiser:", e)
    sc.cycles.max_bounces = 6; sc.cycles.glossy_bounces = 4; sc.cycles.diffuse_bounces = 2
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
    cap, spin, mats = build(a.theme); setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True); me = cap.data
    import time
    for f in frames:
        t0 = time.time()
        me.vertices.foreach_set("co", T.verts_at(C, f).astype(np.float32).ravel()); me.update()
        i, _ = T.round_at(f); t_m, zoom = T.pose_at(f); me.materials[0] = mats[i]
        frame_camera(zoom, T.ROUNDS[i]["stats"]["camz"][_])
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
