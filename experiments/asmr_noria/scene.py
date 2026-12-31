"""Blender scene for the NORIA loop: a white marble and gold wheel, seen from the front, turns for ever. A black marble ball rolls
at the bottom of its rim; orange rubber pillows fixed to the hub sweep past, each one tighter, and drag the ball up the wheel
until it squeezes under. One turn of the wheel = the whole video, so frame FRAMES + 1 would be frame 1.

    python experiments/asmr_noria/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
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
    "blue": dict(m1=(0.84, 0.82, 0.79), m2=(0.70, 0.67, 0.64), vein=(0.50, 0.33, 0.14), bg=((0.03, 0.16, 0.72), (0.004, 0.02, 0.16)), metal=(1.0, 0.70, 0.27),
                 rubber=(0.90, 0.09, 0.005), ball=((0.012, 0.012, 0.016), (0.05, 0.05, 0.06), (1.0, 0.62, 0.18))),
}
W = 1.0                      # half depth of a pillow
NZ = 25                      # points across a pillow
RAIL_Y, RAIL_T = 0.55, 0.12
RAIL_R = S.RC + math.sqrt((S.R + RAIL_T) ** 2 - RAIL_Y ** 2)
BACK_Y = 1.3
VIEW_W = 10.4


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


def lathe(name, prof, mat, seg=128, loc=(0, 0, 0)):
    """Closed profile [(r, z)] turned around the vertical axis."""
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False); n = len(prof)
    V = [(r * math.cos(t), r * math.sin(t), z) for r, z in prof for t in a]
    F = [(i * seg + j, i * seg + (j + 1) % seg, ((i + 1) % n) * seg + (j + 1) % seg, ((i + 1) % n) * seg + j) for i in range(n) for j in range(seg)]
    ob = mesh_obj(name, V, F, mat); ob.location = loc
    ob.modifiers.new("e", "EDGE_SPLIT").split_angle = math.radians(40); return ob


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


def rubber(th):
    m = bpy.data.materials.new("rubber"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*th["rubber"], 1)
    b.inputs["Roughness"].default_value = 0.22; b.inputs["Coat Weight"].default_value = 0.5; b.inputs["Coat Roughness"].default_value = 0.08
    b.inputs["Subsurface Weight"].default_value = 0.12; b.inputs["Subsurface Radius"].default_value = (0.6, 0.25, 0.1); b.inputs["Subsurface Scale"].default_value = 0.4
    return m


_u = np.linspace(-math.pi / 2, math.pi / 2, NZ); _YD = W * np.sin(_u); _HZ = np.cos(_u) ** 0.4


def pillow_verts(x, y, gate, ball=None):
    """A pillow is its 2D chain swept across the wheel, squashed towards the hub at its two sides. Coordinates of the wheel
    (X right, Y depth, Z up at wheel angle 0). `ball` = centre of the ball there: nothing may poke into it."""
    c, s = math.cos(-gate), math.sin(-gate); X = c * x - s * y; Z = s * x + c * y
    r = np.hypot(X, Z); ux, uz = X / r, Z / r
    rr = S.RH - 0.02 + (r[:, None] - S.RH + 0.02) * _HZ[None, :]
    V = np.empty((len(x), NZ, 3), np.float32)
    V[:, :, 0] = rr * ux[:, None]; V[:, :, 1] = _YD[None, :]; V[:, :, 2] = rr * uz[:, None]
    if ball is not None:
        d = V - np.asarray(ball, np.float32)[None, None, :]; n = np.sqrt((d * d).sum(2)); lim = S.R + 0.012; inside = n < lim
        if inside.any(): V[inside] += d[inside] * ((lim - n[inside]) / n[inside])[:, None]
    return V.reshape(-1, 3)


def torus(R_, r_, y, mat, seg=256):
    bpy.ops.mesh.primitive_torus_add(major_radius=R_, minor_radius=r_, major_segments=seg, minor_segments=20, location=(0, y, 0), rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object; o.data.materials.append(mat); bpy.ops.object.shade_smooth(); return o


def ylathe(name, prof, mat, seg=192):
    """Closed profile [(radius, y)] turned around the axle of the wheel."""
    o = lathe(name, [(r, -y) for r, y in prof], mat, seg); o.rotation_euler = (math.pi / 2, 0, 0); return o


def smooth_loop(v, sec):
    """Low-pass of a track that repeats (FRAMES samples): the camera follows the ball softly and still loops."""
    f = np.fft.rfftfreq(len(v), 1 / T.FPS); return np.fft.irfft(np.fft.rfft(v) * np.exp(-0.5 * (f * 2 * math.pi * sec) ** 2), len(v))


def build(theme):
    clear(); th = THEMES[theme]; sc = bpy.context.scene
    gd = gold(th); gs = gold(th, "satin", 0.3); mar = marble(th, 0.55, 3.0); rub = rubber(th)
    bth = dict(th); bth["m1"], bth["m2"], bth["vein"] = th["ball"]
    bm = marble(bth, 1.5, 7.0); bb = bm.node_tree.nodes["Principled BSDF"]; bb.inputs["Roughness"].default_value = 0.08; bb.inputs["Coat Weight"].default_value = 1.0; bb.inputs["Coat Roughness"].default_value = 0.02
    wheel = bpy.data.objects.new("wheel", None); sc.collection.objects.link(wheel)
    parts = []
    for s in (-1, 1): parts.append(torus(RAIL_R, RAIL_T, s * RAIL_Y, gd))                  # the two rails the ball rolls on
    bv = 0.05; Ro = RAIL_R + 0.55
    parts.append(ylathe("back", [(0.0, BACK_Y), (Ro - bv, BACK_Y), (Ro, BACK_Y + bv), (Ro, BACK_Y + 0.45), (0.0, BACK_Y + 0.45)], mar))        # marble disc behind: its veins show the wheel turning
    parts.append(ylathe("band", [(RAIL_R + 0.02, -0.95), (RAIL_R + 0.30, -0.95), (RAIL_R + 0.30, BACK_Y + 0.02), (RAIL_R + 0.02, BACK_Y + 0.02)], gs))   # satin gold band round the rim, outside the rails
    parts.append(torus(Ro, 0.09, BACK_Y, gd))
    hb = 0.08; hf = -1.12
    parts.append(ylathe("hub", [(0.0, hf), (S.RH - 0.04 - hb, hf), (S.RH - 0.04, hf + hb), (S.RH - 0.04, BACK_Y + 0.02), (0.0, BACK_Y + 0.02)], mar))
    parts.append(torus(S.RH - 0.42, 0.10, hf, gd)); parts.append(torus(1.55, 0.10, hf, gd))
    parts.append(ylathe("cap", [(0.0, hf - 0.42), (0.5, hf - 0.38), (0.95, hf - 0.24), (1.2, hf - 0.02), (1.2, hf + 0.05), (0.0, hf + 0.05)], gd))
    for k in range(12):                                                                      # gold studs on the hub face and pegs between the rails
        a = k * math.pi / 6
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, segments=32, ring_count=16, location=(2.85 * math.sin(a), hf + 0.02, -2.85 * math.cos(a))); o = bpy.context.object; o.data.materials.append(gd); bpy.ops.object.shade_smooth(); parts.append(o)
    for k in range(36):
        a = (k + 0.5) * math.pi / 18; rr = RAIL_R + 0.16
        bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=2 * RAIL_Y, vertices=20, location=(rr * math.sin(a), 0, -rr * math.cos(a)), rotation=(math.pi / 2, 0, 0)); o = bpy.context.object; o.data.materials.append(gd); bpy.ops.object.shade_smooth(); parts.append(o)
    C = T.load_cache(); pillows = []
    F = [(i * NZ + j, (i + 1) * NZ + j, (i + 1) * NZ + j + 1, i * NZ + j + 1) for i in range(S.N) for j in range(NZ - 1)]
    for k, g in enumerate(T.GATES):
        ob = mesh_obj(f"pillow{k}", pillow_verts(C["x"][0, k], C["y"][0, k], g), F, rub)
        ss = ob.modifiers.new("ss", "SUBSURF"); ss.levels = 1; ss.render_levels = 1
        pillows.append(ob); parts.append(ob)
        # gold clamps where the pillow is fixed on the hub
        for e in (0, -1):
            x, y = float(C["x"][0, k, e]), float(C["y"][0, k, e]); c, s = math.cos(-g), math.sin(-g); X, Z = c * x - s * y, s * x + c * y; f = (S.RH + 0.02) / math.hypot(X, Z)
            bpy.ops.mesh.primitive_cylinder_add(radius=0.09, depth=2 * W + 0.1, vertices=24, location=(X * f, 0, Z * f), rotation=(math.pi / 2, 0, 0)); o = bpy.context.object; o.data.materials.append(gd); bpy.ops.object.shade_smooth(); parts.append(o)
    for o in parts: o.parent = wheel
    bpy.ops.mesh.primitive_uv_sphere_add(radius=S.R, segments=128, ring_count=64, location=(0, 0, 0)); ball = bpy.context.object; ball.data.materials.append(bm); bpy.ops.object.shade_smooth()
    ball.rotation_mode = "QUATERNION"
    rig = bpy.data.objects.new("rig", None); sc.collection.objects.link(rig)
    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.parent = rig
        d = Vector((0, 0, 0)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (7, -15, 11), 12, 5200, (1.0, 0.97, 0.93))
    area("fill", (-13, -11, -2), 13, 2000, (0.90, 0.95, 1.0))
    area("top", (0, -6, 16), 10, 1600)
    area("strip", (9, -12, 0), 1.2, 2200, (1, 1, 1), 16)
    area("low", (2, -13, -12), 12, 1800, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; N = nt.nodes; L = nt.links
    bg = N["Background"]; out = N["World Output"]
    tcw = N.new("ShaderNodeTexCoord"); sx = N.new("ShaderNodeSeparateXYZ"); L.new(tcw.outputs["Window"], sx.inputs[0])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = 0.9; mr.interpolation_type = "SMOOTHSTEP"; L.new(sx.outputs["Y"], mr.inputs["Value"])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*th["bg"][1], 1); mx.inputs["B"].default_value = (*th["bg"][0], 1); L.new(mr.outputs["Result"], mx.inputs["Factor"])
    seen = N.new("ShaderNodeBackground"); L.new(mx.outputs["Result"], seen.inputs["Color"]); seen.inputs["Strength"].default_value = 1.0
    sg = N.new("ShaderNodeSeparateXYZ"); L.new(tcw.outputs["Generated"], sg.inputs[0])
    mr2 = N.new("ShaderNodeMapRange"); mr2.inputs["From Min"].default_value = -0.6; mr2.inputs["From Max"].default_value = 1.0; L.new(sg.outputs["Z"], mr2.inputs["Value"])
    mx2 = N.new("ShaderNodeMix"); mx2.data_type = "RGBA"; mx2.inputs["A"].default_value = (0.08, 0.10, 0.18, 1); mx2.inputs["B"].default_value = (0.9, 0.93, 1.0, 1); L.new(mr2.outputs["Result"], mx2.inputs["Factor"])
    L.new(mx2.outputs["Result"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.5
    lp = N.new("ShaderNodeLightPath"); mix = N.new("ShaderNodeMixShader"); L.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); L.new(bg.outputs[0], mix.inputs[1]); L.new(seen.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; co.parent = rig
    cam.lens = 85; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    Dc = VIEW_W * 16 / 9 * cam.lens / 36; pitch = math.radians(5)
    co.location = Vector((0, -Dc * math.cos(pitch), Dc * math.sin(pitch))); co.rotation_euler = (-co.location).to_track_quat("-Z", "Y").to_euler()
    # where the camera looks: it follows the ball softly
    bx = S.RC * np.sin(C["phi"]); bz = -S.RC * np.cos(C["phi"])
    cx = 0.48 * smooth_loop(bx, 0.35); cz = -1.9 + 0.42 * (smooth_loop(bz, 0.35) + S.RC)
    return wheel, ball, pillows, rig, C, (cx, cz)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--frames"); ap.add_argument("--list"); ap.add_argument("--res", type=int, default=1080)
    ap.add_argument("--samples", type=int, default=48); ap.add_argument("--theme", default=T.CFG["theme"])
    a = ap.parse_args()
    frames = [int(x) for x in a.list.split(",")] if a.list else list(range(int(a.frames.split("-")[0]), int(a.frames.split("-")[1]) + 1))
    wheel, ball, pillows, rig, C, (cx, cz) = build(a.theme); setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True)
    import time
    from mathutils import Quaternion
    base = Quaternion((1, 0.3, 0.2), 0.9)
    for f in frames:
        t0 = time.time(); i = (f - 1) % T.FRAMES
        wa = float(C["wheel"][i]); ph = float(C["phi"][i]); wheel.rotation_euler = (0, -wa, 0)
        bw = Vector((S.RC * math.sin(ph), 0, -S.RC * math.cos(ph))); ball.location = bw
        ball.rotation_quaternion = Quaternion((0, 1, 0), -float(C["spin"][i])) @ base
        c, s = math.cos(-wa), math.sin(-wa); bl = (c * bw.x - s * bw.z, 0.0, s * bw.x + c * bw.z)       # the ball in the coordinates of the wheel
        for k, ob in enumerate(pillows):
            ob.data.vertices.foreach_set("co", pillow_verts(C["x"][i, k], C["y"][i, k], T.GATES[k], bl).ravel()); ob.data.update()
        rig.location = (float(cx[i]), 0, float(cz[i]))
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
