"""Blender scene for the BELT LIFT video. Reads the baked simulation and renders frames.

    python experiments/asmr_lift/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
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
    "blue": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.012, 0.075, 0.36), (0.004, 0.022, 0.13)), metal=(1.0, 0.70, 0.27)),
    "green": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.012, 0.22, 0.095), (0.004, 0.075, 0.036)), metal=(1.0, 0.70, 0.27)),
    "violet": dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.11, 0.045, 0.30), (0.035, 0.012, 0.12)), metal=(1.0, 0.70, 0.27)),
    "teal":  dict(m1=(0.80, 0.77, 0.73), m2=(0.66, 0.62, 0.58), vein=(0.62, 0.36, 0.12), wall=((0.015, 0.16, 0.19), (0.006, 0.05, 0.07)), metal=(1.0, 0.70, 0.27)),
}
# ball of every level: colour, metallic, roughness
BALLS = [((0.78, 0.018, 0.012), 0.0, 0.14)] * 5        # always the same red ball: only the softness changes (owner, 22-dic)
DEPTH = 0.95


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


def stairs(mar, gd):
    s = S.STEPS; top = [(s[0][0], s[0][2])]
    for i, (a, b, h) in enumerate(s):
        top.append((b, h))
        if i + 1 < len(s): top.append((b, s[i + 1][2]))
    poly = [(s[0][0], S.STEP_BOT), (s[-1][1], S.STEP_BOT)] + top[::-1]
    extrude("stairs", poly, mar, S.FIL)
    for i, (a, b, h) in enumerate(s):                       # gold inlay on the front of every step
        x0 = max(a, -3.6) + (0.1 if i else 0); extrude(f"inlay{i}", [(x0, h - 0.27), (b - 0.12, h - 0.27), (b - 0.12, h - 0.21), (x0, h - 0.21)], gd, 0, DEPTH + 0.012)
    extrude("base", [(s[0][0], S.STEP_BOT - 0.07), (s[-1][1] + 0.03, S.STEP_BOT - 0.07), (s[-1][1] + 0.03, S.STEP_BOT), (s[0][0], S.STEP_BOT)], gd, 0.015, DEPTH + 0.03)


def cup(gd):
    (cx, cz), r, t, (a0, a1) = S.CUP_C, S.CUP_R, S.CUP_T, S.CUP_A; aa = np.linspace(a0, a1, 96)
    extrude("cup", [(cx + (r + t) * math.cos(a), cz + (r + t) * math.sin(a)) for a in aa] + [(cx + r * math.cos(a), cz + r * math.sin(a)) for a in aa[::-1]], gd, 0.05)
    cyl(0.12, 0.5, 5, cx, cz - r - t / 2, gd, 48)


def block(mar, gd):
    """The marble block on the right of the shaft, with the same gold lines as the stairs."""
    x0, x1, z0, z1 = S.WALL; extrude("block", [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], mar, S.FIL)
    for h in (z1, z1 - 0.75): extrude("block_line", [(x0 + 0.1, h - 0.27), (x1 - 0.1, h - 0.27), (x1 - 0.1, h - 0.21), (x0 + 0.1, h - 0.21)], gd, 0, DEPTH + 0.012)
    extrude("block_base", [(x0 - 0.03, z0 - 0.07), (x1 + 0.03, z0 - 0.07), (x1 + 0.03, z0), (x0 - 0.03, z0)], gd, 0.015, DEPTH + 0.03)


def piston(gd, gc, mar):
    """Gold piston: a head, a column with rings and a wide marble collar. Its origin is the middle of the head's top."""
    e = bpy.data.objects.new("piston", None); bpy.context.scene.collection.objects.link(e); xm = sum(S.PIS_X) / 2; w = (S.PIS_X[1] - S.PIS_X[0]) / 2; wc = (S.COL_X[1] - S.COL_X[0]) / 2
    bar = lambda n, h, z1, z0, mat, d, bv: extrude(n, [(-h, z0), (h, z0), (h, z1), (-h, z1)], mat, bv, d)
    ps = [bar("head", w, 0, -0.30, gc, DEPTH - 0.04, 0.06), bar("column", w - 0.08, -0.28, -S.COL_D, mar, DEPTH - 0.12, 0.03), bar("collar", wc, -S.COL_D, -S.COL_D - 0.30, gc, DEPTH - 0.04, 0.05), bar("rod", wc - 0.12, -S.COL_D - 0.28, -9, mar, DEPTH - 0.14, 0.03)]
    ps += [bar("ring", w - 0.03, -0.28 - q, -0.36 - q, gd, DEPTH - 0.08, 0.02) for q in (0.40, 0.80)]
    for p in ps: p.parent = e
    e.location.x = xm; return e


def slab(outline, y0, y1, mat, bevel):
    o = extrude("slab", outline, mat, bevel, (y1 - y0) / 2); o.location.y = (y0 + y1) / 2; return o


class Belt:
    """Endless striped belt (gold and marble) around two pulleys, with a marble plate and spinning hubs in front."""
    THICK, SUB = 0.12, 8

    def __init__(self, up, lo, s, gd, mar, mar2, i):
        self.up, self.lo, self.s = np.array(up), np.array(lo), s; r = S.BELT_R; d = self.up - self.lo; self.H = np.hypot(*d); self.u = d / self.H; self.n = np.array([self.u[1], -self.u[0]])
        self.L = 2 * self.H + 2 * math.pi * r; k = 2 * round(self.L / 0.62); self.N = k * self.SUB; self.q = np.arange(self.N) / self.N * self.L
        F = []; M = []
        for j in range(self.N):
            j1 = (j + 1) % self.N
            for a in range(4):
                b = (a + 1) % 4; F.append((4 * j + a, 4 * j + b, 4 * j1 + b, 4 * j1 + a)); M.append((j // self.SUB) % 2)
        self.ob = mesh_obj(f"belt{i}", self.verts(0.0), F, None, False); me = self.ob.data; me.materials.append(gd); me.materials.append(mar); me.polygons.foreach_set("material_index", M); me.update()
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        stad = lambda q: [tuple(self.path(np.array([t]), q)[0][0]) for t in np.linspace(0, 1, 120, endpoint=False) * (2 * self.H + 2 * math.pi * q)]
        P = stad(r - self.THICK); area = sum(P[k][0] * P[(k + 1) % 120][1] - P[(k + 1) % 120][0] * P[k][1] for k in range(120))
        slab(P if area > 0 else P[::-1], -DEPTH + 0.05, DEPTH - 0.02, mar2, 0.0)
        self.hubs = []
        for k, c in enumerate((up, lo)):
            e = bpy.data.objects.new(f"hub{i}{k}", None); bpy.context.scene.collection.objects.link(e); e.location = (c[0], 0, c[1])
            ps = [cyl(0.25, -DEPTH - 0.04, -DEPTH + 0.1, 0, 0, gd, 64, 0.02), cyl(0.18, -DEPTH - 0.055, -DEPTH, 0, 0, mar2, 64, 0.01), cyl(0.06, -DEPTH - 0.10, -DEPTH, 0, 0, gd, 32, 0.015)]
            ps += [cyl(0.026, -DEPTH - 0.075, -DEPTH, 0.12 * math.cos(math.pi / 2 * a), 0.12 * math.sin(math.pi / 2 * a), gd, 24) for a in range(4)]
            for p in ps: p.parent = e
            self.hubs.append(e); cyl(0.12, DEPTH - 0.05, 5, c[0], c[1], gd, 48)

    def path(self, q, r):
        """Points at arc length q on the outline of radius r, and the outward normals."""
        H, u, n = self.H, self.u, self.n; q = q % (2 * H + 2 * math.pi * r); A = math.pi * r; P = np.zeros((len(q), 2)); Q = np.zeros((len(q), 2))
        m = q < H; P[m] = self.lo + u * q[m, None] + n * r; Q[m] = n
        m = (q >= H) & (q < H + A); a = (q[m] - H) / r; Q[m] = n * np.cos(a)[:, None] + u * np.sin(a)[:, None]; P[m] = self.up + r * Q[m]
        m = (q >= H + A) & (q < 2 * H + A); P[m] = self.up - u * (q[m] - H - A)[:, None] - n * r; Q[m] = -n
        m = q >= 2 * H + A; a = (q[m] - 2 * H - A) / r; Q[m] = -n * np.cos(a)[:, None] - u * np.sin(a)[:, None]; P[m] = self.lo + r * Q[m]
        return P, Q

    def verts(self, t):
        # the path climbs on the right side: for the left belt that is the channel side, where the belt has to go down (the lift runs it with negative time: up)
        P, Q = self.path(self.q + self.s * S.BELT_V * t, S.BELT_R); I = P - Q * self.THICK; V = np.zeros((self.N, 4, 3)); D = DEPTH
        for a, (R_, y) in enumerate(((P, -D), (P, D), (I, D), (I, -D))): V[:, a, 0] = R_[:, 0]; V[:, a, 1] = y; V[:, a, 2] = R_[:, 1]
        return V.reshape(-1, 3)

    def pose(self, t):
        me = self.ob.data; me.vertices.foreach_set("co", self.verts(t).astype(np.float32).ravel()); me.update()
        for e in self.hubs: e.rotation_euler.y = -self.s * S.BELT_V / S.BELT_R * t


def frame_camera(z, look):
    """z = 0: the whole machine; z = 1: moved in on the ball between the belts, at height look."""
    co = bpy.context.scene.camera; z = z * z * (3 - 2 * z); m = 1 + (T.CFG["zoom"] - 1) * z
    tgt = Vector((0.04, 0, 2.95)).lerp(Vector((S.CX + 0.05, -0.2, look + 0.1)), z); pitch, yaw, Dc = math.radians(8), math.radians(11 - 8 * z), 22.6 / m
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()


def build(theme):
    clear(); th = THEMES[theme]; sc = bpy.context.scene
    gd = gold(th); mar = marble(th, 1.0, 3.0); mar2 = marble(th, 1.25, 11.0)
    gc = gold(th, "gold_cup", 0.35); gc.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.35      # it faces the dark wall: pure metal looks brown
    stairs(mar, gd); block(mar2, gd); cup(gc); pis = piston(gd, gc, mar2); spin = [Belt(u, l, s, gd, mar, mar2, i) for i, (u, l, s) in enumerate(S.belts())]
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
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    frame_camera(0, 0)
    return ball, spin, pis, mats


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
    C = T.load_cache()
    cap, spin, pis, mats = build(a.theme); setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True); me = cap.data
    import time
    for f in frames:
        t0 = time.time()
        me.vertices.foreach_set("co", T.verts_at(C, f).astype(np.float32).ravel()); me.update()
        i, _ = T.round_at(f); t_m, zoom, look, zp = T.pose_at(f); me.materials[0] = mats[i]
        for q in spin: q.pose(-t_m)
        pis.location.z = zp
        frame_camera(zoom, look)
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
