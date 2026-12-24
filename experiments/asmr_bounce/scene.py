"""Blender scene for the BOUNCY BALL MACHINE video. Reads the baked rounds (cache.json) and renders frames.

    python experiments/asmr_bounce/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
"""
import os, sys, math, argparse
import numpy as np
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim as S
import timeline as T

THEMES = {
    "violet": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.22, 0.05, 0.42), (0.07, 0.012, 0.16)), metal=(1.0, 0.70, 0.27)),
    "teal":   dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.015, 0.16, 0.19), (0.006, 0.05, 0.07)), metal=(1.0, 0.70, 0.27)),
    "royal":  dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.02, 0.10, 0.48), (0.006, 0.025, 0.16)), metal=(1.0, 0.70, 0.27)),
}
BALL = (0.78, 0.022, 0.012)          # the same red ball in every level: only the bounce changes (owner, 22-dic)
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



def ball_mat(th):
    """Glossy red rubber with a thin gold band, so the spin of the ball shows."""
    m = bpy.data.materials.new("ball"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; i = b.inputs
    i["Roughness"].default_value = 0.14; i["Coat Weight"].default_value = 1.0; i["Coat Roughness"].default_value = 0.03
    i["Subsurface Weight"].default_value = 0.06; i["Subsurface Radius"].default_value = tuple(0.3 + x for x in BALL); i["Subsurface Scale"].default_value = 0.12
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; nt.links.new(sx.outputs["X"], ab.inputs[0])
    lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = 0.055; nt.links.new(ab.outputs[0], lt.inputs[0])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*BALL, 1); mx.inputs["B"].default_value = (*th["metal"], 1)
    nt.links.new(lt.outputs[0], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], i["Base Color"]); nt.links.new(lt.outputs[0], i["Metallic"])
    return m


def slab(name, p, mar, gd):
    """A tilted marble tray (one "box" collider) with a gold line along its front."""
    _, cx, cz, hx, hz, a, f = p[:7]; ca, sa = math.cos(a), math.sin(a)
    def w(lx, lz): return (cx + lx * ca - lz * sa, cz + lx * sa + lz * ca)
    extrude(name, [w(-hx, -hz), w(hx, -hz), w(hx, hz), w(-hx, hz)], mar, f)
    extrude(name + "_line", [w(-hx + 0.1, -0.035), w(hx - 0.1, -0.035), w(hx - 0.1, 0.035), w(-hx + 0.1, 0.035)], gd, 0, DEPTH + 0.012)


def cup(gd, gd2, cx):
    """Gold cup, open towards the camera so the ball shows inside."""
    c = S.CUP; x0, x1 = cx - c["w"] / 2, cx + c["w"] / 2; t = c["t"]; z0 = c["z0"]; z1 = z0 + t + c["h"]
    extrude("cup", [(x0 - t, z0), (x1 + t, z0), (x1 + t, z1), (x1, z1), (x1, z0 + t), (x0, z0 + t), (x0, z1), (x0 - t, z1)], gd, 0.03, DEPTH * 0.92)
    extrude("cup_back", [(x0, z0 + t), (x1, z0 + t), (x1, z1 - 0.02), (x0, z1 - 0.02)], gd2, 0, 0.03).location.y = DEPTH * 0.92 - 0.03
    for s in (x0 - t - 0.05, x1 + 0.0):                       # rolled rim
        extrude("rim", [(s, z1 - 0.07), (s + t + 0.05, z1 - 0.07), (s + t + 0.05, z1 + 0.035), (s, z1 + 0.035)], gd, 0.03, DEPTH * 0.92 + 0.03)


def roller(R, gd, mar, i):
    x, z, r = R["x"], R["z"], R["r"]
    e = bpy.data.objects.new(f"spin{i}", None); bpy.context.scene.collection.objects.link(e); e.location = (x, 0, z)
    ps = [cyl(r, -DEPTH + 0.13, DEPTH, x, z, mar, 160), cyl(r, -DEPTH, -DEPTH + 0.13, x, z, gd, 160, 0.03), cyl(r * 0.78, -DEPTH - 0.02, -DEPTH + 0.1, x, z, mar, 128, 0.012), cyl(r * 0.26, -DEPTH - 0.09, -DEPTH + 0.1, x, z, gd, 64, 0.02)]
    for k in range(6):
        a = math.pi / 3 * k; ps.append(cyl(r * 0.105, -DEPTH - 0.045, -DEPTH + 0.1, x + r * 0.54 * math.cos(a), z + r * 0.54 * math.sin(a), gd, 48, 0.012))
    for p in ps:
        p.location.x -= x; p.location.z -= z; p.parent = e
    cyl(0.1, DEPTH, 5, x, z, gd, 48); return e


WIDE = dict(tgt=(0.0, 0.0, 3.25), dist=20.0, yaw=11.0)


def frame_camera(z, cx):
    """z = 0: the whole machine; z = 1: moved in on the cup."""
    co = bpy.context.scene.camera; z = z * z * (3 - 2 * z); m = 1 + (T.CFG["zoom"] - 1) * z
    mouth = S.CUP["z0"] + S.CUP["t"] + S.CUP["h"]
    tgt = Vector(WIDE["tgt"]).lerp(Vector((cx + 0.25, -0.2, mouth + 0.55)), z); pitch, yaw, Dc = math.radians(9 + 3 * z), math.radians(WIDE["yaw"] - 5 * z), WIDE["dist"] / m
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()


def build(theme):
    clear(); th = THEMES[theme]; sc = bpy.context.scene; cx = T.CFG.get("cup_x", S.CUP["x"])
    gd = gold(th); gd2 = gold(th, "gold_soft", 0.28); mar = marble(th, 1.0, 3.0); mar2 = marble(th, 1.25, 11.0)
    P = S.prims(cx)
    slab("tray1", P[0], mar, gd); slab("tray2", P[1], mar2, gd)
    spin = [(roller(R, gd, mar2, i), R["w"]) for i, R in enumerate((S.ROLL1, S.ROLL2))]
    for i, (x0, x1) in enumerate(((S.WALL_L - 1.6, S.WALL_L), (S.WALL_R, S.WALL_R + 1.6))):       # pillars
        extrude(f"pillar{i}", [(x0, -3), (x1, -3), (x1, 11), (x0, 11)], mar if i else mar2, 0.05, DEPTH + 0.25)
        e = x1 if i == 0 else x0; extrude(f"pillar_line{i}", [(e - 0.03, -3), (e + 0.03, -3), (e + 0.03, 11), (e - 0.03, 11)], gd, 0, DEPTH + 0.262)
    extrude("floor", [(-6, S.FLOOR - 1.5), (6, S.FLOOR - 1.5), (6, S.FLOOR), (-6, S.FLOOR)], mar, 0.05, DEPTH + 0.45)
    extrude("floor_line", [(-6, S.FLOOR - 0.16), (6, S.FLOOR - 0.16), (6, S.FLOOR - 0.10), (-6, S.FLOOR - 0.10)], gd, 0, DEPTH + 0.462)
    cup(gd, gd2, cx)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=S.R, segments=96, ring_count=48, location=(0, 0, 20)); ball = bpy.context.object
    bpy.ops.object.shade_smooth(); ball.data.materials.append(ball_mat(th)); ball.rotation_mode = "XYZ"
    # wall
    wm = bpy.data.materials.new("wall"); wm.use_nodes = True; nt = wm.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -6; mr.inputs["From Max"].default_value = 9; nt.links.new(sx.outputs["Z"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*th["wall"][1], 1); mx.inputs["B"].default_value = (*th["wall"][0], 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 4.6, 2), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(wm)
    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        d = Vector((0, 0, 3.2)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (-7, -9, 13), 9, 2600, (1.0, 0.97, 0.93))
    area("fill", (9, -10, 2), 10, 700, (0.90, 0.95, 1.0))
    area("top", (0, -2, 16), 6, 700)
    area("strip", (6.5, -4, 6), 1.2, 900, (1, 1, 1), 9)
    area("low", (-5, -12, -3), 8, 450, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Strength"].default_value = 0.35
    gr = w.node_tree.nodes.new("ShaderNodeTexGradient"); tcw = w.node_tree.nodes.new("ShaderNodeTexCoord"); mpw = w.node_tree.nodes.new("ShaderNodeMapping")
    mpw.inputs["Rotation"].default_value = (0, math.pi / 2, 0)
    w.node_tree.links.new(tcw.outputs["Generated"], mpw.inputs["Vector"]); w.node_tree.links.new(mpw.outputs["Vector"], gr.inputs["Vector"])
    rp = w.node_tree.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (0.9, 0.92, 1.0, 1); rp.color_ramp.elements[1].color = (0.10, 0.09, 0.08, 1)
    w.node_tree.links.new(gr.outputs["Fac"], rp.inputs["Fac"]); w.node_tree.links.new(rp.outputs["Color"], bg.inputs["Color"])
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    frame_camera(0, cx)
    return ball, spin, cx


def ball_matrix(p):
    """Spin about the depth axis, then squash along the contact normal (volume kept), resting on the surface it touches."""
    n = Vector((p["nx"], 0.0, p["nz"])); s = max(0.45, p["sn"]); q = 1 / math.sqrt(s)
    sq = Matrix.Identity(3) * q + (s - q) * Matrix([[n.x * n.x, 0, n.x * n.z], [0, 0, 0], [n.x * n.z, 0, n.z * n.z]])
    M = (sq @ Matrix.Rotation(-p["th"], 3, "Y")).to_4x4()
    M.translation = Vector((p["x"], 0, p["z"])) + n * (S.R * (1 - s) if s < 1 else 0.0)
    return M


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
    ball, spin, cx = build(a.theme); setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True)
    import time
    for f in frames:
        t0 = time.time(); p = T.pose_at(f)
        ball.matrix_world = ball_matrix(p)
        for ob, w in spin: ob.rotation_euler.y = -w * p["t"]
        frame_camera(p["zoom"], cx)
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
