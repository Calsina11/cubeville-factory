"""Blender scene for the VACUUM video. Reads the baked simulation and renders frames.

    python experiments/asmr_balls/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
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
    "violet": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.22, 0.05, 0.42), (0.07, 0.012, 0.16)), metal=(1.0, 0.70, 0.27)),
    "royal": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.02, 0.10, 0.48), (0.006, 0.025, 0.16)), metal=(1.0, 0.70, 0.27)),
    "teal":  dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.015, 0.16, 0.19), (0.006, 0.05, 0.07)), metal=(1.0, 0.70, 0.27)),
}
# ball of every level: colour, metallic, roughness
BALLS = [((0.78, 0.022, 0.012), 0.0, 0.14)] * 5        # always the same red ball: only the softness changes (owner, 22-dic)
DEPTH = 2.0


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


def funnel(mar, gd):
    """The two marble walls of the funnel and the tube, with a gold lip on top and a gold ring at the outlet."""
    (w0, z0), (w1, z1), (w2, z2) = S.PROFILE
    for k, sd in enumerate((-1, 1)):
        p = S.wall_poly(sd); extrude(f"wall{k}", p if sd > 0 else p[::-1], mar, 0.05)
        q = [(S.CX + sd * (w0 - 0.02), z0), (S.CX + sd * (w0 + S.WALL * 0.9 + 0.02), z0), (S.CX + sd * (w0 + S.WALL * 0.9 + 0.02), z0 + 0.07), (S.CX + sd * (w0 - 0.02), z0 + 0.07)]
        extrude(f"lip{k}", q if sd > 0 else q[::-1], gd, 0.015, DEPTH + 0.03)
        q = [(S.CX + sd * (w2 - 0.0), z2 - 0.07), (S.CX + sd * (w2 + S.WALL * 0.8 + 0.03), z2 - 0.07), (S.CX + sd * (w2 + S.WALL * 0.8 + 0.03), z2), (S.CX + sd * (w2 - 0.0), z2)]
        extrude(f"ring{k}", q if sd > 0 else q[::-1], gd, 0.015, DEPTH + 0.03)
        a, b = (w1 + S.WALL * 0.55, z1 - 0.25), (w2 + S.WALL * 0.45, z2 + 0.25); t = 0.03       # gold line down the front of the tube
        q = [(S.CX + sd * (a[0] - t), a[1]), (S.CX + sd * (b[0] - t), b[1]), (S.CX + sd * (b[0] + t), b[1]), (S.CX + sd * (a[0] + t), a[1])]
        extrude(f"line{k}", q if sd < 0 else q[::-1], gd, 0, DEPTH + 0.012)


def fan(gd, mar):
    """The turbine that sucks: a marble drum with a gold rotor on its face, and a gold pipe up to the tube."""
    x, z, r = S.FAN
    cyl(r, -DEPTH + 0.5, DEPTH, x, z, mar, 128, 0.03); cyl(r * 1.06, -DEPTH + 0.42, -DEPTH + 0.5, x, z, gd, 128, 0.02)
    e = bpy.data.objects.new("fan", None); bpy.context.scene.collection.objects.link(e); e.location = (x, 0, z)
    ps = [cyl(r * 0.22, -DEPTH + 0.2, -DEPTH + 0.45, x, z, gd, 64, 0.03)]
    for k in range(6):
        a = math.pi / 3 * k; ca, sa = math.cos(a), math.sin(a)
        def w(lx, lz): return (x + lx * ca - lz * sa, z + lx * sa + lz * ca)
        ps.append(extrude(f"blade{k}", [w(r * 0.18, -0.05), w(r * 0.92, -0.16), w(r * 0.92, 0.10), w(r * 0.18, 0.05)], gd, 0.01, 0.05))
    for p in ps[1:]:
        for v in p.data.vertices: v.co.y += -DEPTH + 0.33
    for p in ps:
        p.location.x -= x; p.location.z -= z; p.parent = e
        if p is not ps[0]:
            for v in p.data.vertices: pass
    (w2, z2) = S.PROFILE[-1]; x0 = S.CX + w2 + S.WALL * 0.8
    extrude("pipe", [(x0 - 0.05, z2 + 0.25), (x - 0.16, z2 + 0.25), (x - 0.16, z + r * 0.9), (x + 0.16, z + r * 0.9), (x + 0.16, z2 + 0.57), (x0 - 0.05, z2 + 0.57)][::-1], gd, 0.03, 0.42)
    return e


def slide(mar, gd):
    (cx, cz), r, t, (a0, a1) = S.ARC_C, S.ARC_R, S.ARC_T, S.ARC_A; aa = np.linspace(a0, a1, 64)
    def arc(r0, r1):
        return [(cx + r1 * math.cos(a), cz + r1 * math.sin(a)) for a in aa] + [(cx + r0 * math.cos(a), cz + r0 * math.sin(a)) for a in aa[::-1]]
    extrude("slide", arc(r, r + t), mar, 0.05); extrude("slide_line", arc(r + t * 0.42, r + t * 0.62), gd, 0, DEPTH + 0.012)
    for a in (math.radians(-80), math.radians(-42)):
        cyl(0.09, 0.5, 5, cx + (r + t / 2) * math.cos(a), cz + (r + t / 2) * math.sin(a), gd, 48)


def frame_camera(z, gap=None):
    """z = 0: the whole machine; z = 1: moved in on the gap between the rollers."""
    co = bpy.context.scene.camera; z = max(z, T.CFG.get('min_zoom', 0.0)); z = z * z * (3 - 2 * z); m = 1 + (T.CFG["zoom"] - 1) * z
    tgt = Vector((0.2, 0, 3.95)).lerp(Vector((S.CX, -0.2, 3.9)), z); pitch, yaw, Dc = math.radians(10), math.radians(13 - 11 * z), 31.0 / m
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()


def build(theme):
    clear(); th = THEMES[theme]; sc = bpy.context.scene
    gd = gold(th); mar = marble(th, 1.0, 3.0); mar2 = marble(th, 1.25, 11.0)
    funnel(mar, gd); slide(mar2, gd)
    spin = [(fan(gd, mar2), 1)]
    mats = [ball_mat(i) for i in range(5)]
    B = S.body_for(S.LEVELS[0]); ball = mesh_obj("ball", B.V0 + np.array([0, 0, 20.0]), B.F, mats[0])
    ss = ball.modifiers.new("s", "SUBSURF"); ss.levels = 2; ss.render_levels = 2
    # wall
    wm = bpy.data.materials.new("wall"); wm.use_nodes = True; nt = wm.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -6; mr.inputs["From Max"].default_value = 9; nt.links.new(sx.outputs["Z"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*th["wall"][1], 1); mx.inputs["B"].default_value = (*th["wall"][0], 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 4.6, 2), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(wm)
    # light: big soft key from the upper left, fill from the right, a strip behind for the gold
    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        d = Vector((0, 0, 3.2)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (-7, -9, 13), 9, 2600, (1.0, 0.97, 0.93))
    area("fill", (9, -10, 2), 10, 700, (0.90, 0.95, 1.0))
    area("top", (0, -2, 16), 6, 700)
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
    cam.lens = 100; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    frame_camera(0)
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
        for ob, s in spin: ob.rotation_euler.y = -s * S.FAN_W * t_m
        frame_camera(zoom)
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
