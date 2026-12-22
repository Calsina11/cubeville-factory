"""Blender scene for the SOFT CLASH video. Reads the baked simulation (cache.npz) and renders frames.

    python experiments/asmr_clash/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24] [--theme candy]
"""
import os, sys, math, argparse
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim as S
import timeline as T

THEMES = {   # ball colours (left, right), track, trim metal, wall (top, bottom)
    "candy": dict(left=(0.012, 0.10, 0.80), right=(0.80, 0.012, 0.02), track=(0.92, 0.90, 0.86), trim=(1.0, 0.70, 0.27),
                  wall=((0.80, 0.74, 0.64), (0.42, 0.37, 0.31)), plinth=(0.20, 0.18, 0.16)),
    "night": dict(left=(0.012, 0.10, 0.80), right=(0.80, 0.012, 0.02), track=(0.012, 0.012, 0.014), trim=(1.0, 0.70, 0.27),
                  wall=((0.86, 0.72, 0.54), (0.46, 0.33, 0.23)), plinth=(0.03, 0.03, 0.03)),
}
TH = 0.26                  # thickness of the half-pipe
CAM = dict(target=(0.0, 0.0, 3.05), pitch=11.0, yaw=16.0, dist=20.6, lens=70)


def mesh_obj(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces]); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat: me.materials.append(mat)
    return ob


def glossy(name, col, rough=0.10, metallic=0.0, coat=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Metallic"].default_value = metallic; b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.04
    return m


def pipe_profile(off, n=40):
    """Points (x, z) of the half-pipe section, offset outwards by off (0 = the surface the balls touch)."""
    cx = S.HW - S.RC; r = S.RC + off; P = [(-(S.HW + off), S.WT)]
    for i in range(n + 1):
        a = math.pi + (math.pi / 2) * i / n; P.append((-cx + r * math.cos(a), S.RC + r * math.sin(a)))
    for i in range(n + 1):
        a = 1.5 * math.pi + (math.pi / 2) * i / n; P.append((cx + r * math.cos(a), S.RC + r * math.sin(a)))
    P.append((S.HW + off, S.WT)); return P


def half_pipe(mat, trim):
    inner = pipe_profile(0.0); outer = pipe_profile(TH); n = len(inner); W = S.TW
    V = [(x, -W, z) for x, z in inner] + [(x, -W, z) for x, z in outer] + [(x, W, z) for x, z in inner] + [(x, W, z) for x, z in outer]
    F = []
    for i in range(n - 1):
        F.append((i, i + 1, 2 * n + i + 1, 2 * n + i))                    # inner surface
        F.append((n + i, 3 * n + i, 3 * n + i + 1, n + i + 1))            # outer surface
        F.append((i, n + i, n + i + 1, i + 1))                            # front
        F.append((2 * n + i, 2 * n + i + 1, 3 * n + i + 1, 3 * n + i))    # back
    F.append((0, 2 * n, 3 * n, n)); F.append((n - 1, 2 * n - 1, 4 * n - 1, 3 * n - 1))      # the two lips
    ob = mesh_obj("pipe", V, F, mat, smooth=False)
    bv = ob.modifiers.new("b", "BEVEL"); bv.width = 0.035; bv.segments = 3; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(50)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    ob.modifiers.new("n", "WEIGHTED_NORMAL")
    # thin metal bands on the front and back edges
    for ysign in (-1, 1):
        Pm = pipe_profile(TH / 2); t = 0.035; Vb = []; Fb = []
        for (x, z), (xo, zo) in zip(pipe_profile(TH / 2 - t), pipe_profile(TH / 2 + t)):
            Vb += [(x, ysign * (W + 0.012), z), (xo, ysign * (W + 0.012), zo)]
        for i in range(len(Pm) - 1): Fb.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) if ysign < 0 else (2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        mesh_obj("band", Vb, Fb, trim, smooth=False)
    return ob


def build(theme="candy"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    th = THEMES[theme]; sc = bpy.context.scene
    trim = glossy("trim", th["trim"], 0.08, 1.0, 0.0)
    half_pipe(glossy("track", th["track"], 0.12), trim)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -TH - 3.0)); pl = bpy.context.object; pl.scale = (2.4, 2 * S.TW - 0.5, 6.0)
    pl.data.materials.append(glossy("plinth", th["plinth"], 0.25, 0.0, 0.3))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -TH - 0.03)); st = bpy.context.object; st.scale = (2.46, 2 * S.TW - 0.44, 0.06); st.data.materials.append(trim)
    # the two balls: the right one is simulated, the left one is its mirror image
    B = S.body_for(S.LEVELS[1]); far = np.array([0, 0, 30.0])
    right = mesh_obj("right", B.V0 + far, B.F, glossy("red", th["right"], 0.13))
    left = mesh_obj("left", (B.V0 + far) * np.array([-1, 1, 1]), [f[::-1] for f in B.F], glossy("blue", th["left"], 0.13))
    for ob in (right, left):
        ss = ob.modifiers.new("s", "SUBSURF"); ss.levels = 2; ss.render_levels = 2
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
        d = Vector((0, 0, 2.6)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return o
    area("key", (-7, -9, 13), 9, 2600, (1.0, 0.97, 0.93))
    area("fill", (9, -10, 2), 10, 800, (0.90, 0.95, 1.0))
    area("top", (0, -2, 16), 6, 800)
    area("strip", (6.5, -4, 6), 1.2, 700, (1, 1, 1), 9)
    area("low", (-5, -12, -3), 8, 300, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Strength"].default_value = 0.4
    gr = w.node_tree.nodes.new("ShaderNodeTexGradient"); tcw = w.node_tree.nodes.new("ShaderNodeTexCoord"); mpw = w.node_tree.nodes.new("ShaderNodeMapping")
    mpw.inputs["Rotation"].default_value = (0, math.pi / 2, 0)
    w.node_tree.links.new(tcw.outputs["Generated"], mpw.inputs["Vector"]); w.node_tree.links.new(mpw.outputs["Vector"], gr.inputs["Vector"])
    rp = w.node_tree.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (0.9, 0.92, 1.0, 1); rp.color_ramp.elements[1].color = (0.10, 0.09, 0.08, 1)
    w.node_tree.links.new(gr.outputs["Fac"], rp.inputs["Fac"]); w.node_tree.links.new(rp.outputs["Color"], bg.inputs["Color"])
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = CAM["lens"]; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    tgt = Vector(CAM["target"]); pitch = math.radians(CAM["pitch"]); yaw = math.radians(CAM["yaw"]); Dc = CAM["dist"]
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    return right, left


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
    ap.add_argument("--samples", type=int, default=24); ap.add_argument("--theme", default="night"); ap.add_argument("--yaw", type=float)
    a = ap.parse_args()
    if a.yaw is not None: CAM["yaw"] = a.yaw
    frames = [int(x) for x in a.list.split(",")] if a.list else list(range(int(a.frames.split("-")[0]), int(a.frames.split("-")[1]) + 1))
    C = T.load_cache()
    right, left = build(a.theme); setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True)
    import time
    for f in frames:
        t0 = time.time()
        V = T.verts_at(C, f)
        right.data.vertices.foreach_set("co", V.ravel()); right.data.update()
        left.data.vertices.foreach_set("co", (V * np.array([-1, 1, 1], np.float32)).ravel()); left.data.update()
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
