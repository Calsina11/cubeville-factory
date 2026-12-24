"""Blender scene for the BALL RACE video. Reads cache.json and renders frames.

    python experiments/asmr_race/scene.py OUT --frames 1-90 [--list 1,50,300] [--res 1080] [--samples 24]
"""
import os, sys, math, argparse, importlib.util
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim as S
import timeline as T

_spec = importlib.util.spec_from_file_location("balls_scene", os.path.join(HERE, "..", "asmr_balls", "scene.py"))     # marble, gold, extrude, cyl
B = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(B)
sys.modules["timeline"] = T

DEPTH = 0.55
BALLS = [((0.90, 0.48, 0.0), (0.98, 0.98, 0.95)), ((0.16, 0.0, 0.52), (0.98, 0.98, 0.95))]        # yellow, purple; each with a white band
LIGHT_Z = 3.2


def stadium(a, b, r, n=14):
    a = np.array(a, float); b = np.array(b, float); d = b - a; L = np.linalg.norm(d); ang = math.atan2(d[1], d[0]) if L > 0 else 0.0
    pts = [b + r * np.array([math.cos(ang + t), math.sin(ang + t)]) for t in np.linspace(-math.pi / 2, math.pi / 2, n)]
    pts += [a + r * np.array([math.cos(ang + t), math.sin(ang + t)]) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, n)]
    return [tuple(p) for p in pts]


_n = [0]


def bar(name, a, b, r, mat, depth=DEPTH):
    _n[0] += 1                                     # every bar a hair deeper than the last: overlapping bars never share a face
    return B.extrude(name, stadium(a, b, r), mat, 0.03, depth + 0.004 * (_n[0] % 7))


def ball_mat(i):
    c, band = BALLS[i]; m = bpy.data.materials.new(f"ball{i}"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"].inputs
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; nt.links.new(sx.outputs["X"], ab.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.085; mr.inputs["From Max"].default_value = 0.095; nt.links.new(ab.outputs[0], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*band, 1); mx.inputs["B"].default_value = (*c, 1)
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"]); nt.links.new(mx.outputs["Result"], b["Base Color"])
    b["Roughness"].default_value = 0.14; b["Coat Weight"].default_value = 1.0; b["Coat Roughness"].default_value = 0.03
    return m


def frame_camera(cz, wide, zoom):
    co = bpy.context.scene.camera; m = (1 + 0.75 * zoom) / (1 + 0.16 * wide)
    tgt = Vector((0.0, 0, cz)); pitch, yaw, Dc = math.radians(5), math.radians(7 * (1 - zoom)), 20.6 / m
    co.location = tgt + Vector((Dc * math.cos(pitch) * math.sin(yaw), -Dc * math.cos(pitch) * math.cos(yaw), Dc * math.sin(pitch)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()


def build(theme):
    B.clear(); th = B.THEMES[theme]; sc = bpy.context.scene
    gd = B.gold(th); mar = B.marble(th, 1.0, 3.0); mar2 = B.marble(th, 1.25, 11.0)
    top, bot = 5.0, S.CUP_Z - 5.0
    for sg in (-1, 1):                                               # side walls with a gold edge
        x0 = sg * (S.WALL + 0.02); x1 = sg * (S.WALL + 0.9); a, b_ = min(x0, x1), max(x0, x1)
        B.extrude(f"wall{sg}", [(a, bot), (b_, bot), (b_, top), (a, top)], mar, 0.03, DEPTH)
        B.extrude(f"edge{sg}", [(x0 - 0.02, bot), (x0 + 0.02, bot), (x0 + 0.02, top), (x0 - 0.02, top)], gd, 0, DEPTH + 0.015)
    for i, (x, z) in enumerate(S.pegs()):
        B.cyl(S.PEG_R, -DEPTH, DEPTH + 0.3, x, z, gd, 48, 0.02)
    for i, (a, b_) in enumerate(S.LEDGES + S.RAMPS): bar(f"bar{i}", a, b_, S.BAR_R, mar2 if i % 2 else mar)
    for i, (a, b_) in enumerate(S.FUNNEL): bar(f"fun{i}", a, b_, S.BAR_R, mar)
    for i, (a, b_) in enumerate(S.CUP): bar(f"cup{i}", a, b_, S.BAR_R, gd)
    spin = []
    for i, (x, z, n, L, w, ph) in enumerate(S.WHEELS):
        e = bpy.data.objects.new(f"wheel{i}", None); sc.collection.objects.link(e); e.location = (x, 0, z)
        ps = [bar(f"arm{i}{k}", (0, 0), (L * math.cos(2 * math.pi * k / n), L * math.sin(2 * math.pi * k / n)), S.BAR_R, mar2) for k in range(n)]
        hub = B.cyl(0.30, -DEPTH - 0.04, DEPTH + 0.04, 0, 0, gd, 64, 0.03); hub.location = (0, 0, 0)
        for p in ps + [hub]: p.parent = e
        B.cyl(0.10, DEPTH, 1.2, x, z, gd, 32); spin.append(("w", i, e))
    for i, (x, z, L, A, Tp, ph) in enumerate(S.ROCKERS):
        e = bpy.data.objects.new(f"rock{i}", None); sc.collection.objects.link(e); e.location = (x, 0, z)
        p = bar(f"rocker{i}", (-L, 0), (L, 0), S.BAR_R, gd); hub = B.cyl(0.20, -DEPTH - 0.04, DEPTH + 0.04, 0, 0, mar, 48, 0.02); hub.location = (0, 0, 0)
        p.parent = e; hub.parent = e; B.cyl(0.08, DEPTH, 1.2, x, z, gd, 32); spin.append(("r", i, e))
    balls = []
    for i in range(2):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=S.R, segments=64, ring_count=32, location=(0, 0, 0)); o = bpy.context.object
        bpy.ops.object.shade_smooth(); o.data.materials.append(ball_mat(i)); balls.append(o)
    # back wall
    wm = bpy.data.materials.new("wall"); wm.use_nodes = True; nt = wm.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*[(p + q) / 2 for p, q in zip(*th["wall"])], 1); b.inputs["Roughness"].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, DEPTH + 0.3, (top + bot) / 2), rotation=(math.pi / 2, 0, 0)); o = bpy.context.object; o.scale = (40, top - bot + 30, 1)
    o.data.materials.append(wm)
    lights = []
    def area(name, loc, size, power, color=(1, 1, 1), sizey=None):
        l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color
        if sizey: l.shape = "RECTANGLE"; l.size_y = sizey
        o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
        d = Vector((0, 0, LIGHT_Z)) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); lights.append((o, loc[2]))
    area("key", (-7, -9, 13), 9, 2600, (1.0, 0.97, 0.93))
    area("fill", (9, -10, 2), 10, 800, (0.90, 0.95, 1.0))
    area("front", (0, -14, 4), 8, 500)
    area("strip", (6.5, -4, 6), 1.2, 900, (1, 1, 1), 9)
    area("low", (-5, -12, -3), 8, 400, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Strength"].default_value = 0.45; bg.inputs["Color"].default_value = (0.75, 0.78, 0.85, 1)
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36
    return balls, spin, lights


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--frames"); ap.add_argument("--list"); ap.add_argument("--res", type=int, default=1080)
    ap.add_argument("--samples", type=int, default=24); ap.add_argument("--theme", default=T.CFG["theme"])
    a = ap.parse_args()
    frames = [int(x) for x in a.list.split(",")] if a.list else list(range(int(a.frames.split("-")[0]), int(a.frames.split("-")[1]) + 1))
    C = T.C; balls, spin, lights = build(a.theme); B.setup_render(a.res, a.samples)
    os.makedirs(a.out, exist_ok=True)
    import time
    for f in frames:
        if f > T.FRAMES: break
        t0 = time.time(); k = f - 1; t = C["t"][k]
        for i, o in enumerate(balls):
            x, z = C["P"][k][i]; o.location = (x, 0, z); o.rotation_euler = (0, -C["TH"][k][i], 0)
        for kind, i, e in spin:
            e.rotation_euler.y = -(S.wheel_angle(i, t)[0] if kind == "w" else S.rocker_angle(i, t)[0])
        cz = C["cam_z"][k]; frame_camera(cz, C["wide"][k], C["zoom"][k])
        for o, z0 in lights: o.location.z = z0 + cz - LIGHT_Z
        bpy.context.scene.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
