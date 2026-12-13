"""Cubeville 3D engine: blocky characters + town props, rendered with Blender Workbench (no GPU)."""
import bpy, math
from mathutils import Vector

def hexcol(h, a=1.0):
    h = h.lstrip('#'); r, g, b = (int(h[i:i+2], 16) / 255 for i in (0, 2, 4))
    # sRGB -> linear
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), a)

_mats = {}
def mat(h):
    if h not in _mats:
        m = bpy.data.materials.new(h); m.diffuse_color = hexcol(h)
        m.roughness = 0.6; m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = hexcol(h)
        bsdf.inputs["Roughness"].default_value = 0.55
        _mats[h] = m
    return _mats[h]

def box(name, size, loc, color, parent=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    o = bpy.context.active_object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    o.location = loc
    o.data.materials.append(mat(color))
    if bevel:
        m = o.modifiers.new("bev", "BEVEL"); m.width = bevel; m.segments = 2
    if parent: o.parent = parent
    return o

def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e)
    e.location = loc
    if parent: e.parent = parent
    return e

def character(name="hero", loc=(0, 0, 0), skin="#F6C27E", shirt="#3BB273", pants="#2F4A7A",
              hat="#E8553A", hat_style="cap", hair="#5A3A1E"):
    """Blocky character ~4.2 units tall. Returns dict of rig parts (empties to animate)."""
    root = empty(name, loc)
    hips = empty(name + "_hips", (0, 0, 1.6), root)
    torso = box(name + "_torso", (1.6, 0.8, 1.6), (0, 0, 0.8), shirt, hips, 0.06)
    # head pivot at neck
    neck = empty(name + "_neck", (0, 0, 1.6), hips)
    head = box(name + "_head", (1.3, 1.2, 1.2), (0, 0, 0.62), skin, neck, 0.1)
    # face (front is -Y)
    fz = 0.62; fy = -0.61
    for sx in (-0.28, 0.28):
        box(name + "_eye", (0.2, 0.05, 0.32), (sx, fy, fz + 0.08), "#1E1E2A", neck)
        box(name + "_shine", (0.07, 0.03, 0.09), (sx - 0.04, fy - 0.03, fz + 0.16), "#FFFFFF", neck)
        box(name + "_brow", (0.3, 0.05, 0.07), (sx, fy, fz + 0.36), hair, neck)
    box(name + "_mouth", (0.46, 0.05, 0.1), (0, fy, fz - 0.27), "#7A2E1E", neck)
    box(name + "_mouthL", (0.1, 0.05, 0.1), (-0.27, fy, fz - 0.2), "#7A2E1E", neck)
    box(name + "_mouthR", (0.1, 0.05, 0.1), (0.27, fy, fz - 0.2), "#7A2E1E", neck)
    if hat_style == "cap":
        box(name + "_cap", (1.38, 1.28, 0.38), (0, 0, 1.36), hat, neck, 0.08)
        box(name + "_brim", (1.3, 0.6, 0.08), (0, -0.85, 1.2), hat, neck, 0.03)
    elif hat_style == "beanie":
        box(name + "_beanie", (1.4, 1.3, 0.5), (0, 0, 1.38), hat, neck, 0.12)
    elif hat_style == "hair":
        box(name + "_hair", (1.4, 1.3, 0.3), (0, 0.05, 1.3), hair, neck, 0.08)
        box(name + "_hairback", (1.4, 0.3, 0.9), (0, 0.55, 0.85), hair, neck, 0.05)
    # arms (pivot at shoulder)
    arms = {}
    for side, sx in (("L", -1.12), ("R", 1.12)):
        sh = empty(f"{name}_shoulder{side}", (sx, 0, 1.45), hips)
        box(f"{name}_arm{side}", (0.6, 0.65, 1.5), (0, 0, -0.65), shirt, sh, 0.05)
        box(f"{name}_hand{side}", (0.55, 0.6, 0.35), (0, 0, -1.5), skin, sh, 0.05)
        arms[side] = sh
    legs = {}
    for side, sx in (("L", -0.42), ("R", 0.42)):
        hp = empty(f"{name}_hip{side}", (sx, 0, 0.0), hips)
        box(f"{name}_leg{side}", (0.74, 0.76, 1.6), (0, 0, -0.8), pants, hp, 0.04)
        legs[side] = hp
    return dict(root=root, hips=hips, neck=neck, armL=arms["L"], armR=arms["R"], legL=legs["L"], legR=legs["R"])

def house(loc, w=4, d=4, h=3.5, wall="#F4E3C1", roof="#C8553D", rot=0):
    root = empty("house", loc); root.rotation_euler.z = rot
    box("wall", (w, d, h), (0, 0, h / 2), wall, root, 0.05)
    # stepped blocky roof
    for i, s in enumerate((1.12, 0.8, 0.48)):
        box("roof", (w * s, d * 1.1, 0.6), (0, 0, h + 0.3 + i * 0.6), roof, root, 0.04)
    box("door", (0.9, 0.1, 1.6), (0, -d / 2 - 0.02, 0.8), "#7A4B2A", root)
    for sx in (-w * 0.3, w * 0.3):
        box("win", (0.8, 0.1, 0.8), (sx, -d / 2 - 0.02, h * 0.6), "#9FDDF5", root)
    return root

def tree(loc, s=1.0):
    root = empty("tree", loc)
    box("trunk", (0.5 * s, 0.5 * s, 1.6 * s), (0, 0, 0.8 * s), "#8A5A33", root)
    box("leaves", (1.9 * s, 1.9 * s, 1.7 * s), (0, 0, 2.3 * s), "#4CB050", root, 0.1)
    box("leaves2", (1.2 * s, 1.2 * s, 0.8 * s), (0, 0, 3.4 * s), "#5CC760", root, 0.08)
    return root

def setup_scene(sky="#8FD3F5", ground="#7BC96F"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'; sh.studio_light = 'paint.sl'; sh.color_type = 'MATERIAL'
    sh.show_shadows = True; sh.shadow_intensity = 0.45
    sh.show_cavity = True; sh.cavity_type = 'BOTH'
    sh.cavity_ridge_factor = 1.0; sh.cavity_valley_factor = 1.0
    sh.show_object_outline = True; sh.object_outline_color = (0.08, 0.08, 0.12)
    sh.background_type = 'VIEWPORT'; sh.background_color = hexcol(sky)[:3]
    sc.display.light_direction = (0.4, -0.5, 0.75)
    sc.display.shadow_shift = 0.1
    sc.render.resolution_x = 1080; sc.render.resolution_y = 1920
    sc.display.render_aa = '8'
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = 0.9
    sc.render.film_transparent = True
    bpy.ops.mesh.primitive_plane_add(size=200)
    g = bpy.context.active_object; g.data.materials.append(mat(ground))
    return sc

def camera(sc, loc, target, lens=35):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
    cam.data.lens = lens; cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    return cam

def key_walk(rig, f0, f1, start, end, steps_per_sec=2.2, fps=24):
    """Walk from start to end between frames f0..f1 with swinging limbs."""
    import math
    root = rig['root']
    sx, sy = start; ex, ey = end
    yaw = math.atan2(ex - sx, -(ey - sy)) if (ex, ey) != (sx, sy) else root.rotation_euler.z
    for f in range(f0, f1 + 1, 2):
        t = (f - f0) / max(1, f1 - f0)
        root.location = (sx + (ex - sx) * t, sy + (ey - sy) * t, 0)
        root.rotation_euler.z = yaw
        root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
        ph = (f - f0) / fps * steps_per_sec * math.pi
        a = math.sin(ph) * 0.6
        rig['legL'].rotation_euler.x = a; rig['legR'].rotation_euler.x = -a
        rig['armL'].rotation_euler.x = -a * 0.9; rig['armR'].rotation_euler.x = a * 0.9
        rig['hips'].location.z = 1.6 + abs(math.cos(ph)) * 0.12
        for k in ('legL', 'legR', 'armL', 'armR'):
            rig[k].keyframe_insert("rotation_euler", frame=f)
        rig['hips'].keyframe_insert("location", frame=f)
