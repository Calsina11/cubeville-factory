"""Blender scene for the LAYERS video (a gold ball against 1 ... 1,000,000 elastic layers). Reads the baked simulation.

    python experiments/asmr_layers/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
"""
import os, sys, math, argparse
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim as S
import timeline as T

TH = dict(m1=(0.012, 0.012, 0.014), m2=(0.04, 0.04, 0.045), vein=(0.95, 0.80, 0.45), wall=((0.085, 0.08, 0.085), (0.018, 0.017, 0.02)), metal=(1.0, 0.70, 0.27))

# colour of the top sheet of every stack
COLORS = {1: (0.90, 0.03, 0.22), 4: (0.95, 0.16, 0.02), 16: (0.95, 0.50, 0.0), 64: (0.03, 0.55, 0.12), 256: (0.0, 0.30, 0.85), 1000: (0.22, 0.05, 0.75), 1000000: (0.85, 0.85, 0.90)}
RAINBOW = [(0.90, 0.03, 0.22), (0.95, 0.16, 0.02), (0.95, 0.50, 0.0), (0.03, 0.55, 0.12), (0.0, 0.30, 0.85), (0.22, 0.05, 0.75)]


def mesh_obj(name, verts, faces, mats=(), smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(verts).tolist(), [], np.asarray(faces).tolist()); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    for m in mats: me.materials.append(m)
    return ob


def gold(name="gold", rough=0.07):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*TH["metal"], 1); b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    return m


def rubber(name, col, rough=0.20):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = 0.5; b.inputs["Coat Roughness"].default_value = 0.08
    b.inputs["Subsurface Weight"].default_value = 0.0
    return m


def stripes(name, thick, bands, rough=0.28):
    """Cut edge of a thick stack: thin horizontal sheets in rainbow order, `bands` repeats over the thickness."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); sx = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sx.inputs[0])
    mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = -bands / thick; L.new(sx.outputs["Z"], mu.inputs[0])
    fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"; L.new(mu.outputs[0], fr.inputs[0])
    rp = N.new("ShaderNodeValToRGB"); rp.color_ramp.interpolation = "CONSTANT"; e = rp.color_ramp.elements
    e[0].position = 0; e[0].color = (*RAINBOW[0], 1); e[1].position = 1 / 6; e[1].color = (*RAINBOW[1], 1)
    for i in range(2, 6): x = e.new(i / 6); x.color = (*RAINBOW[i], 1)
    L.new(fr.outputs[0], rp.inputs["Fac"]); L.new(rp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough; b.inputs["Coat Weight"].default_value = 0.35; b.inputs["Coat Roughness"].default_value = 0.1
    return m


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # marble from the capsule video (same node recipe), without importing its simulation
    src = open(os.path.join(HERE, "..", "asmr_capsule", "scene.py")).read()
    a = src.index("def marble("); b = src.index("def lathe("); ns = {"bpy": bpy}; exec(src[a:b], ns)
    marble = ns["marble"]
    sc = bpy.context.scene; gd = gold()
    mar = marble(TH, 0.85, 3.0)
    # floor slab with a gold inlay under the ring
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, S.FLOOR)); bpy.context.object.data.materials.append(mar)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.62, minor_radius=0.012, major_segments=128, minor_segments=12, location=(0, 0, S.FLOOR + 0.002)); bpy.context.object.data.materials.append(gd); bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_torus_add(major_radius=1.25, minor_radius=0.012, major_segments=128, minor_segments=12, location=(0, 0, S.FLOOR + 0.002)); bpy.context.object.data.materials.append(gd); bpy.ops.object.shade_smooth()
    # ring that clamps the layers, on two rods from the wall
    bpy.ops.mesh.primitive_torus_add(major_radius=S.R + 0.035, minor_radius=0.06, major_segments=160, minor_segments=40, location=(0, 0, 0.0))
    ring = bpy.context.object; ring.data.materials.append(gd); bpy.ops.object.shade_smooth()
    for sx_ in (-0.62, 0.62):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=3, vertices=40, location=(sx_, S.R * 0.8 + 1.5, 0), rotation=(math.pi / 2, 0, 0))
        rod = bpy.context.object; rod.data.materials.append(gd); bpy.ops.object.shade_smooth()
    # ball
    bpy.ops.mesh.primitive_uv_sphere_add(radius=S.RB, segments=96, ring_count=48, location=(0, 0, 5)); ball = bpy.context.object
    ball.data.materials.append(gold("ballgold", 0.09)); bpy.ops.object.shade_smooth()
    # wall
    wm = bpy.data.materials.new("wall"); wm.use_nodes = True; nt = wm.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -9; mr.inputs["From Max"].default_value = 3; nt.links.new(sx.outputs["Y"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*TH["wall"][1], 1); mx.inputs["B"].default_value = (*TH["wall"][0], 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 2.6, 2), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(wm)

    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        d = Vector((0, 0, -0.4)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (-3.5, -4.5, 5.5), 4.5, 400, (1.0, 0.97, 0.93))
    area("fill", (4.5, -5, 0.2), 5, 190, (0.90, 0.95, 1.0))
    area("top", (0, -1, 6.5), 3, 70)
    area("strip", (3.2, -2, 1.2), 0.6, 260, (1, 1, 1), 4.5)
    area("low", (-2.5, -6, -2.2), 4, 80, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Strength"].default_value = 0.35
    gr = w.node_tree.nodes.new("ShaderNodeTexGradient"); tcw = w.node_tree.nodes.new("ShaderNodeTexCoord"); mpw = w.node_tree.nodes.new("ShaderNodeMapping")
    mpw.inputs["Rotation"].default_value = (0, math.pi / 2, 0)
    w.node_tree.links.new(tcw.outputs["Generated"], mpw.inputs["Vector"]); w.node_tree.links.new(mpw.outputs["Vector"], gr.inputs["Vector"])
    rp = w.node_tree.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (0.9, 0.92, 1.0, 1); rp.color_ramp.elements[1].color = (0.10, 0.09, 0.08, 1)
    w.node_tree.links.new(gr.outputs["Fac"], rp.inputs["Fac"]); w.node_tree.links.new(rp.outputs["Color"], bg.inputs["Color"])
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    tgt = Vector((0.0, 0, -0.50)); pitch = math.radians(13); Dc = 10.4
    co.location = tgt + Vector((0, -Dc * math.cos(pitch), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    return ball


class Stack:
    """The mesh of the layers of one round; rebuilt when faces tear, otherwise only the vertices move."""
    def __init__(self, C):
        self.C = C; self.F = C["F"]; self.nrim = int(C["nrim"]); self.ob = None; self.key = None; self.mats = {}

    def materials(self, i):
        if i not in self.mats:
            r = T.ROUNDS[i]; n = r["n"]
            top = rubber(f"top{n}", COLORS[n], 0.16 if n == 1 else 0.22)
            if n >= 1000: edge = stripes(f"edge{n}", r["thick"], 5 if n == 1000 else 13)      # visible sheets on the cut side of the thick stacks
            else: edge = rubber(f"edge{n}", tuple(c * 0.45 for c in COLORS[n]), 0.4)
            self.mats[i] = [top, edge]
        return self.mats[i]

    def show(self, i, k):
        r = T.ROUNDS[i]; V = self.C[f"v{i}"][k].astype(np.float32) / T.QUANT; fb = self.C[f"fb{i}"]
        alive = (fb < 0) | (fb > k); key = (i, int(alive.sum()))
        thick = r["thick"]; block = r["n"] >= 1000
        if block:                                         # a solid striped drum under the simulated top surface
            nv = len(V); rim = np.arange(nv - self.nrim, nv)
            V = np.vstack([V, np.c_[V[rim, :2], np.full(self.nrim, -thick)], [[0, 0, -thick]]])
        if key != self.key:
            if self.ob: me = self.ob.data; bpy.data.objects.remove(self.ob); bpy.data.meshes.remove(me)
            F = self.F[alive]
            if block:
                nv = len(V) - self.nrim - 1; rim = np.arange(nv - self.nrim, nv); nxt = np.roll(rim, -1)
                side = [(a, a + self.nrim, b + self.nrim) for a, b in zip(rim, nxt)] + [(a, b + self.nrim, b) for a, b in zip(rim, nxt)]
                bot = [(a + self.nrim, len(V) - 1, b + self.nrim) for a, b in zip(rim, nxt)]
                self.ob = mesh_obj("stack", V, np.vstack([F, side, bot]), self.materials(i))
                mi = np.zeros(len(F) + len(side) + len(bot), np.int32); mi[len(F):] = 1
                self.ob.data.polygons.foreach_set("material_index", mi)
                sm = np.ones(len(mi), bool); self.ob.data.polygons.foreach_set("use_smooth", sm)
                es = self.ob.modifiers.new("e", "EDGE_SPLIT"); es.split_angle = math.radians(50)
            else:
                self.ob = mesh_obj("stack", V, F, self.materials(i))
                so = self.ob.modifiers.new("s", "SOLIDIFY"); so.thickness = thick; so.offset = -1; so.material_offset_rim = 1; so.use_rim = True; so.use_even_offset = False
            self.key = key
        else:
            self.ob.data.vertices.foreach_set("co", V.ravel()); self.ob.data.update()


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
    ap.add_argument("--samples", type=int, default=24)
    a = ap.parse_args()
    frames = [int(x) for x in a.list.split(",")] if a.list else list(range(int(a.frames.split("-")[0]), int(a.frames.split("-")[1]) + 1))
    C = T.load_cache()
    ball = build(); setup_render(a.res, a.samples); st = Stack(C)
    os.makedirs(a.out, exist_ok=True)
    import time
    for f in frames:
        t0 = time.time(); i, k = T.round_at(f)
        st.show(i, k); ball.location = tuple(float(x) for x in C[f"b{i}"][k])
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
