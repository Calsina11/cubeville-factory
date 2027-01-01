"""Blender scene for the SOFT CAPSULE video. Reads the baked simulation (cache.npz) and renders frames.

    python experiments/asmr_capsule/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 48] [--theme emerald]
"""
import os, sys, math, argparse
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim as S
import timeline as T
T.apply_geom(S)

THEMES = {   # marble base pair, vein colour, wall colour (top, bottom), metal colour
    "emerald": dict(m1=(0.004, 0.042, 0.028), m2=(0.012, 0.10, 0.062), vein=(0.80, 0.84, 0.70), wall=((0.58, 0.52, 0.44), (0.24, 0.21, 0.17)), metal=(1.0, 0.70, 0.27)),
    "carrara": dict(m1=(0.80, 0.80, 0.79), m2=(0.62, 0.63, 0.64), vein=(0.10, 0.11, 0.13), wall=((0.55, 0.56, 0.58), (0.33, 0.34, 0.36)), metal=(1.0, 0.70, 0.27)),
    "nero":    dict(m1=(0.012, 0.012, 0.014), m2=(0.04, 0.04, 0.045), vein=(0.95, 0.80, 0.45), wall=((0.50, 0.46, 0.42), (0.28, 0.25, 0.23)), metal=(1.0, 0.70, 0.27)),
    "rosa":    dict(m1=(0.80, 0.42, 0.40), m2=(0.62, 0.25, 0.26), vein=(0.98, 0.92, 0.88), wall=((0.62, 0.50, 0.48), (0.40, 0.30, 0.30)), metal=(1.0, 0.70, 0.27)),
    "azul":    dict(m1=(0.006, 0.02, 0.11), m2=(0.015, 0.05, 0.20), vein=(0.95, 0.84, 0.55), wall=((0.42, 0.46, 0.54), (0.22, 0.25, 0.32)), metal=(1.0, 0.70, 0.27)),
}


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


def lathe(name, prof, mats, seg=128):
    """prof: list of (r, z, material index of the segment that starts here)."""
    V = []; F = []; idx = []
    for (r, z, _) in prof:
        for j in range(seg):
            t = 2 * math.pi * j / seg; V.append((r * math.cos(t), r * math.sin(t), z))
    for k in range(len(prof) - 1):
        for j in range(seg):
            a = k * seg + j; b = k * seg + (j + 1) % seg; F.append((a, a + seg, b + seg, b)); idx.append(prof[k][2])
    ob = mesh_obj(name, V, F)
    for m in mats: ob.data.materials.append(m)
    ob.data.polygons.foreach_set("material_index", idx)
    return ob


def pedestal(mar, gd):
    R, Hh, D, f = S.HOLE_R, S.PED_H, S.HOLE_D, S.FIL
    prof = [(0.0, -D, 1), (R - 0.05, -D, 1)]
    for i in range(7):                                    # socket floor corner
        a = math.radians(-90 + 90 * i / 6); prof.append((R - 0.05 + 0.05 * math.cos(a), -D + 0.05 + 0.05 * math.sin(a), 1))
    prof.append((R, -f, 1))
    a1 = math.pi / 2 + S.SLOPE
    for i in range(1, 13):                                # rim fillet (gold lip)
        a = math.pi + (a1 - math.pi) * i / 12; prof.append((R + f + f * math.cos(a), -f + f * math.sin(a), 1))
    r0, z0 = prof[-1][0], prof[-1][1]; tan = math.tan(S.SLOPE)
    lip = r0 + 0.10
    prof.append((lip, z0 - (lip - r0) * tan, 0))
    ro = S.PED_R - 0.05; zo = z0 - (ro - r0) * tan
    prof.append((ro, zo, 0))
    for i in range(1, 9):                                 # outer edge
        a = a1 + (0 - a1) * i / 8; prof.append((ro + 0.05 * (math.cos(a) - math.cos(a1)), zo + 0.05 * (math.sin(a) - math.sin(a1)), 0))
    re, ze = prof[-1][0], prof[-1][1]
    for (za, zb, mi) in [(ze, ze - 0.42, 0), (ze - 0.42, ze - 0.56, 1), (ze - 0.56, -Hh, 0)]:
        prof[-1] = (prof[-1][0], prof[-1][1], mi); prof.append((re + (0.012 if mi == 1 else 0), za - 0.0001, mi)); prof.append((re + (0.012 if mi == 1 else 0), zb, mi)); prof.append((re, zb, mi))
    ob = lathe("pedestal", prof, [mar, gd]); ob.location.x = S.PED_X; return ob


def wedge(w, mar, gd, i):
    xt, zt = w["tip"]; d = w["dir"]; Lx = S.WEDGE_LEN; Wy = S.WEDGE_W
    P = [(xt, zt), (xt, zt - S.WEDGE_T), (xt - d * Lx, zt - S.WEDGE_T), (xt - d * Lx, zt + Lx * math.tan(w["a"]))]
    V = [(x, -Wy, z) for x, z in P] + [(x, Wy, z) for x, z in P]
    F = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    if d < 0: F = [f[::-1] for f in F]
    ob = mesh_obj(f"wedge{i}", V, F, mar, smooth=False)
    bv = ob.modifiers.new("b", "BEVEL"); bv.width = 0.03; bv.segments = 3
    ob.data.polygons.foreach_set("use_smooth", [True] * 6)
    ob.modifiers.new("n", "WEIGHTED_NORMAL")
    # thin gold strip along the lower edge + the rod that holds the wedge to the wall
    zc = zt - S.WEDGE_T - 0.03
    bpy.ops.mesh.primitive_cube_add(size=1, location=(xt - d * Lx / 2, 0, zc)); st = bpy.context.object; st.scale = (Lx + 0.02, 2 * Wy + 0.04, 0.05); st.data.materials.append(gd)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=5, vertices=48, location=(xt - d * Lx * 0.62, Wy + 2.4, zt + 0.25), rotation=(math.pi / 2, 0, 0))
    rod = bpy.context.object; rod.data.materials.append(gd); bpy.ops.object.shade_smooth()
    return ob


def build(theme="emerald"):
    clear()
    th = THEMES[theme]; sc = bpy.context.scene
    gd = gold(th); mar = marble(th, 1.0, 3.0); mar2 = marble(th, 1.25, 11.0)
    pedestal(mar, gd)
    for i, w in enumerate(S.WEDGES): wedge(w, mar2, gd, i)
    bpy.ops.mesh.primitive_torus_add(major_radius=S.RING_R, minor_radius=S.RING_r, major_segments=128, minor_segments=40, location=tuple(S.RING_C))
    ring = bpy.context.object; ring.data.materials.append(gd); bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(radius=0.09, depth=5, vertices=48, location=(S.RING_C[0], S.RING_R + 2.5, S.RING_C[2]), rotation=(math.pi / 2, 0, 0))
    rod = bpy.context.object; rod.data.materials.append(gd); bpy.ops.object.shade_smooth()
    # capsule
    B = S.body_for(S.LEVELS[0])
    cap = mesh_obj("capsule", B.V0 + np.array([0, 0, 20.0]), B.F, gold(th, "capgold", 0.06))
    ss = cap.modifiers.new("s", "SUBSURF"); ss.levels = 2; ss.render_levels = 2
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
    # camera
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    tgt = Vector((0.0, 0, 3.45)); pitch = math.radians(11); Dc = 19.2
    co.location = tgt + Vector((0, -Dc * math.cos(pitch), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    return cap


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
    ap.add_argument("--samples", type=int, default=48); ap.add_argument("--theme", default=T.THEME); ap.add_argument("--cache", default=os.path.join(T.VDIR, "cache.npz"))
    a = ap.parse_args()
    frames = [int(x) for x in a.list.split(",")] if a.list else list(range(int(a.frames.split("-")[0]), int(a.frames.split("-")[1]) + 1))
    C = T.load_cache(a.cache)
    cap = build(a.theme); setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True); me = cap.data
    import time
    for f in frames:
        t0 = time.time()
        me.vertices.foreach_set("co", T.verts_at(C, f).astype(np.float32).ravel()); me.update()
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
