"""Blender scene for the CLOTH video (a sheet with 1 ... 1,000,000 faces falls on a gold ball). Reads the baked caches.

    python experiments/asmr_cloth/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 16]
"""
import os, sys, math, argparse
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

TH = dict(m1=(0.012, 0.012, 0.014), m2=(0.04, 0.04, 0.045), vein=(0.95, 0.80, 0.45), wall=((0.085, 0.08, 0.085), (0.018, 0.017, 0.02)), metal=(1.0, 0.70, 0.27))
CLOTH = (0.50, 0.004, 0.018)          # the same red at every level (owner, 22-dic: never change the colour between levels)


def gold(name="gold", rough=0.07):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*TH["metal"], 1); b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    return m


def satin(name, col, k=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (col[0] * k, col[1] * k, col[2] * k, 1); b.inputs["Roughness"].default_value = 0.38
    b.inputs["Sheen Weight"].default_value = 0.12; b.inputs["Sheen Roughness"].default_value = 0.4
    b.inputs["Coat Weight"].default_value = 0.15; b.inputs["Coat Roughness"].default_value = 0.2
    return m


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = open(os.path.join(HERE, "..", "asmr_capsule", "scene.py")).read()        # marble recipe of the capsule video
    a = src.index("def marble("); b = src.index("def lathe("); ns = {"bpy": bpy}; exec(src[a:b], ns)
    sc = bpy.context.scene; gd = gold(); mar = ns["marble"](TH, 0.85, 3.0)
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, T.FLOOR)); bpy.context.object.data.materials.append(mar)
    for r in (0.75, 1.5):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.012, major_segments=128, minor_segments=12, location=(0, 0, T.FLOOR + 0.002)); bpy.context.object.data.materials.append(gd); bpy.ops.object.shade_smooth()
    # ball on a thin stand
    bpy.ops.mesh.primitive_uv_sphere_add(radius=T.RB, segments=128, ring_count=64, location=(0, 0, T.BALL_Z)); bpy.context.object.data.materials.append(gold("ballgold", 0.09)); bpy.ops.object.shade_smooth()
    h = T.BALL_Z - T.RB - T.FLOOR
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=h + 0.1, vertices=40, location=(0, 0, T.FLOOR + h / 2 + 0.05)); bpy.context.object.data.materials.append(gd); bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=0.05, vertices=96, location=(0, 0, T.FLOOR + 0.025)); bpy.context.object.data.materials.append(gd)
    wm = bpy.data.materials.new("wall"); wm.use_nodes = True; nt = wm.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -9; mr.inputs["From Max"].default_value = 3; nt.links.new(sx.outputs["Y"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*TH["wall"][1], 1); mx.inputs["B"].default_value = (*TH["wall"][0], 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 3.0, 2), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(wm)

    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        d = Vector((0, 0, -0.2)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (-3.5, -4.5, 5.5), 4.5, 380, (1.0, 0.97, 0.93))
    area("fill", (4.5, -5, 0.2), 5, 200, (0.90, 0.95, 1.0))
    area("top", (0, -1, 6.5), 3, 60)
    area("strip", (3.2, -2, 1.2), 0.6, 260, (1, 1, 1), 4.5)
    area("low", (-2.5, -6, -1.2), 4, 90, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Strength"].default_value = 0.35
    gr = w.node_tree.nodes.new("ShaderNodeTexGradient"); tcw = w.node_tree.nodes.new("ShaderNodeTexCoord"); mpw = w.node_tree.nodes.new("ShaderNodeMapping")
    mpw.inputs["Rotation"].default_value = (0, math.pi / 2, 0)
    w.node_tree.links.new(tcw.outputs["Generated"], mpw.inputs["Vector"]); w.node_tree.links.new(mpw.outputs["Vector"], gr.inputs["Vector"])
    rp = w.node_tree.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (0.9, 0.92, 1.0, 1); rp.color_ramp.elements[1].color = (0.10, 0.09, 0.08, 1)
    w.node_tree.links.new(gr.outputs["Fac"], rp.inputs["Fac"]); w.node_tree.links.new(rp.outputs["Color"], bg.inputs["Color"])
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    tgt = Vector((0.0, 0, 0.22)); pitch = math.radians(15); Dc = 11.4
    co.location = tgt + Vector((0, -Dc * math.cos(pitch), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()


class Sheet:
    def __init__(self):
        self.i = None; self.obs = []; self.mat = satin("cloth", CLOTH); self.line = satin("lines", CLOTH, 0.10)

    def show(self, i, k):
        V, F = T.verts(i, k); lv = T.LEVELS[i]
        if i != self.i:
            for o in self.obs: me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
            self.obs = []; n = lv["grid"]; coarse = n <= 16
            for kind in (("face", "wire") if coarse else ("face",)):
                me = bpy.data.meshes.new(kind); me.from_pydata(V.tolist(), [], F.tolist()); me.update()
                ob = bpy.data.objects.new(kind, me); bpy.context.scene.collection.objects.link(ob); self.obs.append(ob)
                if kind == "wire":                      # the grid lines, so every face can be counted
                    me.materials.append(self.line); wf = ob.modifiers.new("w", "WIREFRAME"); wf.thickness = 0.03; wf.use_replace = True
                    continue
                me.materials.append(self.mat)
                if coarse:                      # every panel is drawn as the same bilinear patch the solver collides, so the ball never shows through a fold
                    if n <= 8:
                        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
                        ss = ob.modifiers.new("ss", "SUBSURF"); ss.subdivision_type = "SIMPLE"; ss.levels = 3; ss.render_levels = 3
                        es = ob.modifiers.new("e", "EDGE_SPLIT"); es.split_angle = math.radians(12)
                    so = ob.modifiers.new("s", "SOLIDIFY"); so.thickness = 0.02; so.offset = 0
                else:
                    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
                    if lv.get("subsurf"):
                        ss = ob.modifiers.new("ss", "SUBSURF"); ss.levels = lv["subsurf"]; ss.render_levels = lv["subsurf"]
                    so = ob.modifiers.new("s", "SOLIDIFY"); so.thickness = 0.006; so.offset = 0
            self.i = i
        else:
            for ob in self.obs: ob.data.vertices.foreach_set("co", V.ravel()); ob.data.update()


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
    ap.add_argument("--samples", type=int, default=16)
    a = ap.parse_args()
    frames = [int(x) for x in a.list.split(",")] if a.list else list(range(int(a.frames.split("-")[0]), int(a.frames.split("-")[1]) + 1))
    build(); setup_render(a.res, a.samples); sh = Sheet()
    os.makedirs(a.out, exist_ok=True)
    import time
    for f in frames:
        t0 = time.time(); i, k = T.round_at(f)
        if not os.path.exists(os.path.join(HERE, f"cache_{i}.npz")): continue
        sh.show(i, k)
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
