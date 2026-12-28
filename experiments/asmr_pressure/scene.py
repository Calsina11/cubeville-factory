"""Blender scene for the PRESSURE video. Everything that moves comes from timeline.state(); the balloons from balloon.py.

    python experiments/asmr_pressure/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
"""
import os, sys, math, argparse
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T
import balloon as B

THEMES = {
    "blue": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.012, 0.075, 0.36), (0.004, 0.022, 0.13)), metal=(1.0, 0.70, 0.27)),
    "teal": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.015, 0.16, 0.19), (0.006, 0.05, 0.07)), metal=(1.0, 0.70, 0.27)),
}
RUBBER = (0.62, 0.010, 0.008)
# a different kind of balloon in every level (owner, 28-dic): colour, metallic, roughness, coat, soap-film thickness in nm (0: none)
SKINS = [
    dict(color=RUBBER, metal=0.0, rough=0.20, coat=1.0, film=0),                      # red latex
    dict(color=(0.012, 0.012, 0.016), metal=0.0, rough=0.10, coat=1.0, film=0),       # glossy black
    dict(color=(0.80, 0.10, 0.42), metal=1.0, rough=0.17, coat=0.0, film=0),          # pink foil
    dict(color=(1.0, 0.72, 0.30), metal=1.0, rough=0.08, coat=0.0, film=0),            # mirror gold
]
DEPTH = 0.95
WALL_Y = 3.5
PX, PY = T.PUMP


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh_obj(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces]); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat: me.materials.append(mat)
    return ob


def gold(th, name="gold", rough=0.24):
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


def _unused_ball_mat(i):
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



def vcyl(r, z0, z1, x, y, mat, verts=96, bevel=0.0, parent=None):
    """Upright cylinder."""
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=z1 - z0, vertices=verts, location=(x, y, (z0 + z1) / 2))
    o = bpy.context.object; o.data.materials.append(mat); bpy.ops.object.shade_smooth()
    if bevel: bv = o.modifiers.new("b", "BEVEL"); bv.width = bevel; bv.segments = 4; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(40)
    o.modifiers.new("n", "WEIGHTED_NORMAL")
    if parent: o.parent = parent
    return o


def plain(name, color, rough=0.4, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*color, 1); b["Roughness"].default_value = rough; b["Metallic"].default_value = metal; return m


def rubber():
    m = bpy.data.materials.new("rubber"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*RUBBER, 1); b["Roughness"].default_value = 0.20
    b["Coat Weight"].default_value = 1.0; b["Coat Roughness"].default_value = 0.04
    b["Subsurface Weight"].default_value = 0.0; b["Subsurface Radius"].default_value = (1.0, 0.2, 0.2); b["Subsurface Scale"].default_value = 0.15
    return m


def stairs(mar, gd):
    """Three marble shelves that come out of the wall, each with a gold edge: the ball hops down them onto the pump."""
    for j, (x, z) in enumerate(T.STEPS):
        y0, y1 = PY - 0.62, WALL_Y + 0.2
        s = extrude(f"step{j}", [(x - 0.52, z - 0.20), (x + 0.46, z - 0.20), (x + 0.46, z), (x - 0.52, z)], mar, 0.03, (y1 - y0) / 2); s.location.y = (y0 + y1) / 2
        g = extrude(f"edge{j}", [(x - 0.535, z - 0.135), (x + 0.475, z - 0.135), (x + 0.475, z - 0.065), (x - 0.535, z - 0.065)], gd, 0, 0.012); g.location.y = y0 - 0.004


def pump(mar, mar2, gd, gc):
    """Marble drum with gold bands, two nozzles and a pressure gauge; on top, a spring plunger with a dished seat for the ball."""
    R, H = T.DRUM_R, T.DRUM_H
    vcyl(R + 0.10, 0, 0.12, PX, PY, gd, 128, 0.03); vcyl(R, 0.1, H - 0.08, PX, PY, mar, 128); vcyl(R + 0.05, H - 0.10, H, PX, PY, gd, 128, 0.025)
    vcyl(R + 0.012, 1.26, 1.30, PX, PY, gd, 128); vcyl(0.24, H, H + 0.14, PX, PY, gd, 64, 0.02)
    for side in (-1, 1):                                    # nozzles: the necks of the balloons go over them
        o, d, e = B.axis(side); c = Vector(o) - Vector(d) * 0.12
        for r, l, k in ((0.20, 0.12, -0.02), (0.105, 0.36, 0.10), (0.15, 0.05, 0.26)):
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=l, vertices=48, location=c + Vector(d) * k, rotation=(math.pi / 2, 0, side * B.PHI))
            n = bpy.context.object; n.data.materials.append(gd); bpy.ops.object.shade_smooth(); n.modifiers.new("n", "WEIGHTED_NORMAL")
    # gauge, facing the camera
    gy, gz = PY - R - 0.05, 0.98; face = plain("dial", (0.92, 0.90, 0.85), 0.35); red = plain("dial_red", (0.75, 0.02, 0.015), 0.35); dark = plain("needle", (0.02, 0.02, 0.025), 0.3)
    cyl(0.33, gy - 0.03, gy + 0.2, PX, gz, gd, 64, 0.02); cyl(0.275, gy - 0.04, gy, PX, gz, face, 64)
    w = [(0.0, 0.0)] + [(0.27 * math.sin(a), 0.27 * math.cos(a)) for a in np.radians(np.linspace(125, 55, 12))]                # the red end of the scale
    wd = extrude("dial_redzone", [(PX + x, gz + z) for x, z in w], red, 0, 0.004); wd.location.y = gy - 0.044
    cyl(0.17, gy - 0.052, gy - 0.04, PX, gz, face, 48)
    nd = bpy.data.objects.new("needle", None); bpy.context.scene.collection.objects.link(nd); nd.location = (PX, gy - 0.062, gz)
    n = extrude("needle_bar", [(-0.018, -0.05), (0.018, -0.05), (0.006, 0.24), (-0.006, 0.24)], dark, 0, 0.006); n.parent = nd
    cyl(0.045, gy - 0.085, gy - 0.05, PX, gz, gd, 32, 0.008)
    # plunger: seat + rod move together; the spring is rebuilt every frame
    pl = bpy.data.objects.new("plunger", None); bpy.context.scene.collection.objects.link(pl); pl.location = (PX, PY, T.SEAT0)
    vcyl(0.44, -0.09, -0.02, 0, 0, gd, 96, 0.02, pl); vcyl(0.075, -1.3, -0.05, 0, 0, gc, 32, 0.0, pl)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.40, minor_radius=0.05, major_segments=96, minor_segments=16, location=(0, 0, -0.02)); tr = bpy.context.object
    tr.data.materials.append(gd); bpy.ops.object.shade_smooth(); tr.parent = pl
    turns, seg, tube = 5.5, 28, 8; n = int(turns * seg) + 1
    F = [(j * tube + i, j * tube + (i + 1) % tube, (j + 1) * tube + (i + 1) % tube, (j + 1) * tube + i) for j in range(n - 1) for i in range(tube)]
    sp = mesh_obj("spring", np.zeros((n * tube, 3)), F, gc); sp.location = (PX, PY, 0)
    return pl, nd, sp, (turns, seg, tube)


def spring_verts(z0, z1, shape, r=0.19, wire=0.03):
    turns, seg, tube = shape; n = int(turns * seg) + 1; u = np.arange(n) / (n - 1); a = 2 * math.pi * turns * u
    c = np.stack([r * np.cos(a), r * np.sin(a), z0 + (z1 - z0) * u], 1); rad = np.stack([np.cos(a), np.sin(a), np.zeros(n)], 1); up = np.array([0, 0, 1.0])
    th = 2 * math.pi * np.arange(tube) / tube
    return (c[:, None, :] + wire * (np.cos(th)[None, :, None] * rad[:, None, :] + np.sin(th)[None, :, None] * up)).reshape(-1, 3).astype(np.float32)


def frame_camera(s):
    """Close on the stairs and the pump while the ball comes down; it pulls back and looks lower as the balloons grow."""
    co = bpy.context.scene.camera; g = min(s["grow"], 1.2); z = g ** 1.5 if g < 1 else 1 + (g - 1) * 0.5
    land = T.smooth((s["t"] - T.T_LAND + 0.45) / 0.6)                            # the eye goes from the stairs to the pump
    tgt = Vector((-1.15, PY, 3.0)).lerp(Vector((0.0, 0.9, 1.9)), land).lerp(Vector((0.0, -0.9, 1.5)), min(z, 1.0))
    Dc = 17.5 + 1.5 * land + 6.0 * z; pitch, yaw = math.radians(21 + 7 * min(z, 1)), math.radians(9 - 6 * min(z, 1))
    if s["shake"]: tgt += Vector((0.10 * math.sin(91 * s["t"]), 0, 0.12 * math.cos(77 * s["t"]))) * s["shake"]
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()


def build(theme):
    clear(); th = THEMES[theme]; sc = bpy.context.scene
    gd = gold(th); mar = marble(th, 1.0, 3.0); mar2 = marble(th, 0.55, 11.0)
    gc = gold(th, "gold_soft", 0.35); gc.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.6
    stairs(mar, gd); pl, nd, sp, shp = pump(mar, mar2, gd, gc)
    steel = plain("steel", (0.86, 0.87, 0.90), 0.07, 1.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=T.BALL_R, segments=64, ring_count=32); ball = bpy.context.object; ball.data.materials.append(steel); bpy.ops.object.shade_smooth()
    rb = rubber(); F = B.faces(); bal = []
    for side in (-1, 1):
        o = mesh_obj(f"balloon{side}", B.shape(0, side), F, rb); ss = o.modifiers.new("s", "SUBSURF"); ss.levels = 1; ss.render_levels = 1; bal.append(o)
    # table: one big slab of marble
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, WALL_Y - 40, 0)); bpy.context.object.data.materials.append(mar2)
    # wall
    wm = bpy.data.materials.new("wall"); wm.use_nodes = True; nt = wm.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -30; mr.inputs["From Max"].default_value = -18; nt.links.new(sx.outputs["Y"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*th["wall"][1], 1); mx.inputs["B"].default_value = (*th["wall"][0], 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, WALL_Y, 10), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(wm)
    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        d = Vector((0, 0, 1.5)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (-8, -9, 13), 9, 1900, (1.0, 0.97, 0.93))
    area("fill", (9, -10, 4), 10, 450, (0.90, 0.95, 1.0))
    area("top", (0, -3, 16), 7, 500)
    area("strip", (6.5, -6, 7), 1.2, 700, (1, 1, 1), 9)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Strength"].default_value = 0.22; bg.inputs["Color"].default_value = (0.75, 0.80, 1.0, 1)
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    return dict(ball=ball, bal=bal, pl=pl, nd=nd, sp=sp, shp=shp, rb=rb, F=F)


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
    sc.render.use_persistent_data = True                 # the machine does not change between frames
    sc.render.threads_mode = "AUTO"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--frames"); ap.add_argument("--list"); ap.add_argument("--res", type=int, default=1080)
    ap.add_argument("--samples", type=int, default=48); ap.add_argument("--theme", default=T.CFG["theme"])
    a = ap.parse_args()
    frames = [int(x) for x in a.list.split(",")] if a.list else list(range(int(a.frames.split("-")[0]), int(a.frames.split("-")[1]) + 1))
    o = build(a.theme); setup_render(a.res, a.samples); os.makedirs(a.out, exist_ok=True)
    # the burst: scraps of both balloons in one mesh, and the limp rag each one leaves on its nozzle
    lv = T.LEVELS[-1]; tp = T.pop_time(len(T.LEVELS) - 1); scr = [B.Scraps(B.shape(lv["a_pop"], s, tp, 1.0), s) for s in (-1, 1)]
    Fs = list(scr[0].F) + [tuple(v + scr[0].n for v in f) for f in scr[1].F]
    so = mesh_obj("scraps", np.zeros((scr[0].n + scr[1].n, 3)), Fs, o["rb"]); so.modifiers.new("s", "SOLIDIFY").thickness = 0.012
    bcol = o["rb"].node_tree.nodes["Principled BSDF"].inputs
    import time
    for f in frames:
        t0 = time.time(); i, k = T.round_at(f); s = T.state(i, k)
        o["ball"].location = (PX + s["ball"][0], PY, s["ball"][1]); seat = T.SEAT0 - T.STROKE * s["depth"]; o["pl"].location.z = seat
        o["sp"].data.vertices.foreach_set("co", spring_verts(T.DRUM_H + 0.14, seat - 0.09, o["shp"]).ravel()); o["sp"].data.update()
        o["nd"].rotation_euler.y = math.radians(-125 + 250 * min(s["needle"], 1.03))
        for ob, side in zip(o["bal"], (-1, 1)):
            V = B.shape(0.0, side, length=0.62) if s["popped"] else B.shape(s["a"], side, s["t"], s["tremble"])
            ob.data.vertices.foreach_set("co", V.ravel()); ob.data.update()
        so.hide_render = not s["popped"]
        if s["popped"]: so.data.vertices.foreach_set("co", np.concatenate([q.at(s["tau"]) for q in scr]).ravel()); so.data.update()
        st = 0.0 if s["popped"] else T.smooth((s["a"] - 0.3) / 0.9)             # stretched rubber is lighter and lets more light through
        sk = SKINS[i]; c = sk["color"]; lt = 0.0 if sk["metal"] else st
        bcol["Base Color"].default_value = (min(1, c[0] + 0.12 * lt), c[1] + 0.02 * lt, c[2] + 0.02 * lt, 1); bcol["Subsurface Weight"].default_value = 0.10 * lt * (c[0] > 0.3)
        bcol["Metallic"].default_value = sk["metal"]; bcol["Roughness"].default_value = sk["rough"]; bcol["Coat Weight"].default_value = sk["coat"]
        bcol["Thin Film Thickness"].default_value = sk["film"] * (1 - 0.25 * st); bcol["Thin Film IOR"].default_value = 1.33
        frame_camera(s)
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
