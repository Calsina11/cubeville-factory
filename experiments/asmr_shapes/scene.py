"""Blender scene for the SHAPES loop: a polished black marble ball rolls down a white marble runway through gold hoops,
each with a rubber membrane and a hole that gets smaller; the last one is tiny and the ball has to stretch it open.
The camera and the lights ride with the ball and the world repeats every period, so frame FRAMES + 1 would be frame 1.

    python experiments/asmr_hoops/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
"""
import os, sys, math, argparse
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim as S
import timeline as T
import shapes as SH

THEMES = {
    "teal": dict(m1=(0.82, 0.80, 0.77), m2=(0.68, 0.65, 0.62), vein=(0.50, 0.33, 0.14), bg=((0.0, 0.30, 0.36), (0.0, 0.035, 0.055)), metal=(1.0, 0.70, 0.27),
                 rubber=((0.62, 0.012, 0.035), (1.0, 0.50, 0.55)), ball=((0.012, 0.012, 0.016), (0.05, 0.05, 0.06), (1.0, 0.62, 0.18))),
    "plum": dict(m1=(0.82, 0.80, 0.77), m2=(0.68, 0.65, 0.62), vein=(0.50, 0.33, 0.14), bg=((0.36, 0.05, 0.42), (0.07, 0.008, 0.11)), metal=(1.0, 0.70, 0.27),
                 rubber=((0.0, 0.40, 0.31), (0.36, 0.92, 0.76)), ball=((0.012, 0.012, 0.016), (0.05, 0.05, 0.06), (1.0, 0.62, 0.18))),
}
KA = 180                     # points around a membrane
HOOP_R, HOOP_T = S.RH + 0.085, 0.09
HALF_W, THICK = 1.85, 0.75   # runway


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



def box(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.0):
    V = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = mesh_obj(name, V, F, mat, smooth=False)
    if bevel:
        bv = ob.modifiers.new("b", "BEVEL"); bv.width = bevel; bv.segments = 4
        ob.data.polygons.foreach_set("use_smooth", [True] * 6); ob.modifiers.new("n", "WEIGHTED_NORMAL")
    return ob


ANG = np.linspace(0, 2 * math.pi, KA, endpoint=False)
OFF = {}                     # per hoop: (rest radius of each node, how far the outline of its hole pushes each node out at every angle)


def set_shapes():
    s = S.Sheets(T.CFG["rest"]); s.settle(1.0)
    for k, kind in enumerate(T.CFG["shapes"]):
        r0 = s.r[k].astype(np.float64); h = r0[0]; o = SH.outline(kind, ANG)
        OFF[k] = (r0, h * (o[None, :] - 1) * ((S.RH - r0) / (S.RH - h))[:, None] ** 1.5)


def sheet_verts(px, x, r, k):
    """A membrane is its chain (x, r) turned around the axis of its hoop (along the track, at the height of the centre of the ball).
    The hole keeps its outline where the rubber is not pushed out: radius = max(simulated, outline at rest), rounded off."""
    r0, off = OFF[k]; d = np.maximum(r.astype(np.float64) - r0, 0.0)[:, None]
    rv = r[:, None] + np.maximum(off - d, 0.0)
    V = np.empty((len(x), KA, 3), np.float32)
    V[:, :, 0] = (px + x)[:, None]; V[:, :, 1] = rv * np.cos(ANG)[None, :]; V[:, :, 2] = S.R + rv * np.sin(ANG)[None, :]
    return V.reshape(-1, 3)


def sheet_stretch(k, x, r, L, rm):
    """How much each node is stretched (area), for the colour: rubber goes pale where it is thin."""
    lm = np.hypot(np.diff(x), np.diff(r)) / L; lc = 0.5 * (r[1:] + r[:-1]) / rm; s = lm * lc
    n = np.empty(len(x), np.float32); n[1:-1] = 0.5 * (s[1:] + s[:-1]); n[0] = s[0]; n[-1] = s[-1]
    return np.repeat(n, KA)


def rubber(th):
    m = bpy.data.materials.new("rubber"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "stretch"
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 1.3; mr.inputs["From Max"].default_value = 9.0; mr.interpolation_type = "SMOOTHSTEP"
    nt.links.new(at.outputs["Fac"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*th["rubber"][0], 1); mx.inputs["B"].default_value = (*th["rubber"][1], 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.26; b.inputs["Coat Weight"].default_value = 0.35; b.inputs["Coat Roughness"].default_value = 0.12
    b.inputs["Subsurface Weight"].default_value = 0.25; b.inputs["Subsurface Radius"].default_value = (0.25, 0.4, 0.3); b.inputs["Subsurface Scale"].default_value = 0.3
    return m


def build(theme):
    clear(); th = THEMES[theme]; sc = bpy.context.scene; P = T.PERIOD
    gd = gold(th); mar = marble(th, 0.55, 3.0); rub = rubber(th)
    bth = dict(th); bth["m1"], bth["m2"], bth["vein"] = th["ball"]
    bm = marble(bth, 1.5, 7.0); bb = bm.node_tree.nodes["Principled BSDF"]; bb.inputs["Roughness"].default_value = 0.08; bb.inputs["Coat Weight"].default_value = 1.0; bb.inputs["Coat Roughness"].default_value = 0.02
    # runway: one slab per period, the joint hidden under the gold threshold of the first hoop
    x0 = T.PLANES[0]
    for n in (-1, 0, 1):
        box(f"slab{n}", x0 + n * P, x0 + (n + 1) * P, -HALF_W, HALF_W, -THICK, 0.0, mar)
    for s in (-1, 1):
        box("trim", x0 - P, x0 + 2 * P, s * HALF_W - 0.07, s * HALF_W + 0.05, -0.16, 0.03, gd, 0.02)
        box("line", x0 - P, x0 + 2 * P, s * (HALF_W - 0.34) - 0.025, s * (HALF_W - 0.34) + 0.025, -0.05, 0.004, gd)
    box("under", x0 - P, x0 + 2 * P, -HALF_W + 0.03, HALF_W - 0.03, -THICK - 0.07, -THICK + 0.01, gd)
    sheets = {}; F = [(i * KA + j, i * KA + (j + 1) % KA, (i + 1) * KA + (j + 1) % KA, (i + 1) * KA + j) for i in range(S.N) for j in range(KA)]
    set_shapes(); rest = S.Sheets(T.CFG["rest"]); C = T.load_cache(); rx, rr = C["x"][0], C["r"][0]
    yy = math.sqrt(HOOP_R ** 2 - S.R ** 2)
    for n in (-1, 0, 1):
        for k, p in enumerate(T.PLANES):
            px = p + n * P
            bpy.ops.mesh.primitive_torus_add(major_radius=HOOP_R, minor_radius=HOOP_T, major_segments=160, minor_segments=24, location=(px, 0, S.R), rotation=(0, math.pi / 2, 0))
            o = bpy.context.object; o.data.materials.append(gd); bpy.ops.object.shade_smooth()
            bpy.ops.mesh.primitive_torus_add(major_radius=S.RH - 0.03, minor_radius=0.035, major_segments=160, minor_segments=16, location=(px, 0, S.R), rotation=(0, math.pi / 2, 0))
            o = bpy.context.object; o.data.materials.append(gd); bpy.ops.object.shade_smooth()
            box("thresh", px - 0.13, px + 0.13, -HALF_W + 0.07, HALF_W - 0.07, -0.05, 0.012, gd, 0.008)
            for s in (-1, 1):
                bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=0.09, vertices=48, location=(px, s * yy, 0.045)); o = bpy.context.object; o.data.materials.append(gd); bpy.ops.object.shade_smooth()
                bv = o.modifiers.new("b", "BEVEL"); bv.width = 0.02; bv.segments = 3; bv.limit_method = "ANGLE"
            ob = mesh_obj(f"sheet{n}_{k}", sheet_verts(px, rx[k], rr[k], k), F, rub)
            ob.data.attributes.new("stretch", "FLOAT", "POINT").data.foreach_set("value", sheet_stretch(k, rx[k], rr[k], rest.L[k], rest.rm[k]))
            so = ob.modifiers.new("s", "SOLIDIFY"); so.thickness = 0.05; so.offset = 0
            ss = ob.modifiers.new("ss", "SUBSURF"); ss.levels = 1; ss.render_levels = 1
            sheets[(n, k)] = ob
    bpy.ops.mesh.primitive_uv_sphere_add(radius=S.R, segments=128, ring_count=64, location=(0, 0, S.R)); ball = bpy.context.object; ball.data.materials.append(bm); bpy.ops.object.shade_smooth()
    # camera and lights ride on a rig that follows the ball
    rig = bpy.data.objects.new("rig", None); sc.collection.objects.link(rig)
    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.parent = rig
        d = Vector((0, 0, 1.2)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (3, -10, 12), 9, 2100, (1.0, 0.97, 0.93))
    area("fill", (12, -4, 3), 10, 700, (0.90, 0.95, 1.0))
    area("top", (-1, 1, 14), 7, 600)
    area("back", (-8, 9, 6), 8, 900, (1.0, 0.9, 0.95))
    area("strip", (7, -7, 5), 1.0, 900, (1, 1, 1), 9)
    area("low", (5, -11, -3), 8, 700, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; N = nt.nodes; L = nt.links
    bg = N["Background"]; out = N["World Output"]
    # what the camera sees behind: a vertical gradient of the theme colour (it does not depend on where the rig is: it loops)
    tcw = N.new("ShaderNodeTexCoord"); sx = N.new("ShaderNodeSeparateXYZ"); L.new(tcw.outputs["Generated"], sx.inputs[0])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -0.62; mr.inputs["From Max"].default_value = -0.12; mr.interpolation_type = "SMOOTHSTEP"; L.new(sx.outputs["Z"], mr.inputs["Value"])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*th["bg"][1], 1); mx.inputs["B"].default_value = (*th["bg"][0], 1); L.new(mr.outputs["Result"], mx.inputs["Factor"])
    seen = N.new("ShaderNodeBackground"); L.new(mx.outputs["Result"], seen.inputs["Color"]); seen.inputs["Strength"].default_value = 1.0
    # what lights and mirrors the scene: a soft studio
    mr2 = N.new("ShaderNodeMapRange"); mr2.inputs["From Min"].default_value = -0.3; mr2.inputs["From Max"].default_value = 1.0; L.new(sx.outputs["Z"], mr2.inputs["Value"])
    mx2 = N.new("ShaderNodeMix"); mx2.data_type = "RGBA"; mx2.inputs["A"].default_value = (0.10, 0.07, 0.12, 1); mx2.inputs["B"].default_value = (0.9, 0.92, 1.0, 1); L.new(mr2.outputs["Result"], mx2.inputs["Factor"])
    L.new(mx2.outputs["Result"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.45
    lp = N.new("ShaderNodeLightPath"); mix = N.new("ShaderNodeMixShader"); L.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); L.new(bg.outputs[0], mix.inputs[1]); L.new(seen.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; co.parent = rig
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    tgt = Vector(T.CFG["cam_target"]); pitch, yaw, Dc = math.radians(T.CFG["cam_pitch"]), math.radians(T.CFG["cam_yaw"]), T.CFG["cam_dist"]
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    return ball, sheets, rig, rest, C


def setup_render(res, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
    try:
        sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception as e:
        print("denoiser:", e)
    sc.cycles.max_bounces = 8; sc.cycles.glossy_bounces = 5; sc.cycles.diffuse_bounces = 2; sc.cycles.transmission_bounces = 2; sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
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
    ball, sheets, rig, rest, C = build(a.theme); setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True)
    import time
    for f in frames:
        t0 = time.time(); i = (f - 1) % T.FRAMES; t = i / T.FPS
        bx = float(T.ball_x(t)); ball.location.x = bx; ball.rotation_euler = (0, bx / S.R, 0); rig.location.x = float(T.cam_x(t)[0])
        for (n, k), ob in sheets.items():
            if n == 1: continue                                            # the hoops of the next period are still at rest
            j = i if n == 0 else i + T.FRAMES; x, r = C["x"][j, k], C["r"][j, k]
            ob.data.vertices.foreach_set("co", sheet_verts(T.PLANES[k] + n * T.PERIOD, x, r, k).ravel())
            ob.data.attributes["stretch"].data.foreach_set("value", sheet_stretch(k, x, r, rest.L[k], rest.rm[k])); ob.data.update()
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
