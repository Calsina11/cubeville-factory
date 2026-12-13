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

_imgs = {}
def _img(path):
    if path not in _imgs:
        _imgs[path] = bpy.data.images.load(path, check_existing=True)
    return _imgs[path]

def decal_mat(path):
    """Transparent image (face / logo) material."""
    key = "decal:" + path
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _img(path); t.interpolation = 'Cubic'
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.6
    _mats[key] = m; return m

def pattern_mat(path, scale=0.5):
    """Tiling fabric pattern projected on all faces (box projection, object space)."""
    key = f"pat:{path}:{scale}"
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _img(path); t.projection = 'BOX'; t.projection_blend = 0.2
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    _mats[key] = m; return m

def plane(name, w, h, loc, material, parent=None, rot=(math.pi / 2, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1)
    o = bpy.context.active_object; o.name = name
    o.scale = (w, h, 1); bpy.ops.object.transform_apply(scale=True)
    o.rotation_euler = rot; o.location = loc
    o.data.materials.append(material)
    if parent: o.parent = parent
    return o

def box(name, size, loc, color, parent=None, bevel=0.0, material=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    o = bpy.context.active_object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    o.location = loc
    o.data.materials.append(material or mat(color))
    if bevel:
        m = o.modifiers.new("bev", "BEVEL"); m.width = bevel; m.segments = 4 if bevel > 0.1 else 2
        m.limit_method = 'NONE'
        try: bpy.ops.object.shade_auto_smooth(angle=0.6)
        except Exception: pass
    if parent: o.parent = parent
    return o

def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e)
    e.location = loc
    if parent: e.parent = parent
    return e

def character(name="hero", loc=(0, 0, 0), skin="#F6C27E", shirt="#3BB273", pants="#2F4A7A",
              hat="#E8553A", hat_style="cap", hair="#5A3A1E", pattern=None, logo=None, expr="happy"):
    """Blocky character ~4.4 units tall. pattern=(png_path) for printed shirts, logo=png decal on chest.
    Returns rig dict (empties to animate) + 'faces' {expr: plane}."""
    import textures as T, os
    root = empty(name, loc)
    hips = empty(name + "_hips", (0, 0, 1.6), root)
    shirt_m = pattern_mat(pattern) if pattern else None
    box(name + "_torso", (1.7, 0.85, 1.65), (0, 0, 0.82), shirt, hips, 0.09, shirt_m)
    if logo:
        plane(name + "_logo", 1.2, 1.2, (0, -0.432, 0.85), decal_mat(logo), hips)
    neck = empty(name + "_neck", (0, 0, 1.65), hips)
    box(name + "_head", (1.35, 1.25, 1.3), (0, 0, 0.68), skin, neck, 0.24)
    faces = {}
    for e in T.EXPRESSIONS:
        p = os.path.join(T.OUT, f"face_{e}.png")
        if not os.path.exists(p): T.save(T.face(e), f"face_{e}")
        f = plane(f"{name}_face_{e}", 1.15, 1.15, (0, -0.632, 0.62), decal_mat(os.path.abspath(p)), neck)
        f.hide_render = (e != expr); faces[e] = f
    if hat_style == "cap":
        box(name + "_cap", (1.42, 1.32, 0.42), (0, 0, 1.38), hat, neck, 0.16)
        box(name + "_brim", (1.3, 0.62, 0.09), (0, -0.86, 1.22), hat, neck, 0.04)
    elif hat_style == "beanie":
        box(name + "_beanie", (1.46, 1.36, 0.62), (0, 0, 1.36), hat, neck, 0.25)
        box(name + "_cuff", (1.5, 1.4, 0.2), (0, 0, 1.12), hat, neck, 0.08)
    elif hat_style == "hair":
        box(name + "_hair", (1.42, 1.32, 0.34), (0, 0.04, 1.34), hair, neck, 0.15)
        box(name + "_hairback", (1.42, 0.32, 0.95), (0, 0.5, 0.88), hair, neck, 0.1)
    elif hat_style == "party":
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.45, depth=0.95, location=(0, 0, 1.75))
        cone = bpy.context.active_object; cone.data.materials.append(pattern_mat(pattern) if pattern else mat(hat)); cone.parent = neck
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.13, location=(0, 0, 2.25)); pom = bpy.context.active_object
        pom.data.materials.append(mat("#FFFFFF")); pom.parent = neck
    arms = {}
    for side, sx in (("L", -1.2), ("R", 1.2)):
        sh = empty(f"{name}_shoulder{side}", (sx, 0, 1.5), hips)
        box(f"{name}_arm{side}", (0.68, 0.72, 1.25), (0, 0, -0.55), shirt, sh, 0.12, shirt_m)
        box(f"{name}_hand{side}", (0.64, 0.68, 0.45), (0, 0, -1.38), skin, sh, 0.14)
        arms[side] = sh
        arms["hand" + side] = empty(f"{name}_grip{side}", (0, -0.15, -1.45), sh)
    legs = {}
    for side, sx in (("L", -0.44), ("R", 0.44)):
        hp = empty(f"{name}_hip{side}", (sx, 0, 0.0), hips)
        box(f"{name}_leg{side}", (0.8, 0.8, 1.6), (0, 0, -0.8), pants, hp, 0.1)
        legs[side] = hp
    return dict(root=root, hips=hips, neck=neck, armL=arms["L"], armR=arms["R"],
                legL=legs["L"], legR=legs["R"], faces=faces, handL=arms["handL"], handR=arms["handR"])

def set_expr(rig, expr, frame):
    """Switch facial expression at a given frame."""
    for e, f in rig["faces"].items():
        f.hide_render = (e != expr)
        f.keyframe_insert("hide_render", frame=frame)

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

def setup_scene(sky="#8FD3F5", ground=None):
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
    if ground:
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


# ---------------------------------------------------------------- hand / head props
def prop(kind, rig):
    """Attach a prop to the character's right hand (or head). Returns root empty."""
    h = rig["handR"]; n = rig["neck"]
    if kind == "phone":
        r = empty("phone", (0, -0.1, -0.1), h); r.rotation_euler.x = 0.6
        box("ph", (0.5, 0.08, 0.95), (0, 0, 0), "#1E1E2A", r, 0.04)
        box("scr", (0.42, 0.02, 0.82), (0, -0.05, 0), "#7FD3F5", r)
    elif kind == "book":
        r = empty("book", (0, -0.2, 0), h)
        box("cover", (0.9, 0.25, 1.2), (0, 0, 0), "#E8553A", r, 0.03); box("pages", (0.8, 0.2, 1.1), (0.06, 0, 0), "#FFFFFF", r)
    elif kind == "trophy":
        r = empty("trophy", (0, -0.25, 0.1), h)
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.25, radius2=0.6, depth=0.8, location=(0, 0, 0.75))
        c = bpy.context.active_object; c.parent = r; c.data.materials.append(mat("#FFC93B")); bpy.ops.object.shade_smooth()
        box("stem", (0.15, 0.15, 0.4), (0, 0, 0.2), "#FFC93B", r); box("base", (0.6, 0.6, 0.2), (0, 0, 0), "#8A5A33", r)
    elif kind == "pizza":
        r = empty("pizza", (0, -0.3, 0.1), h); r.rotation_euler.x = -0.4
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.6, depth=0.1, location=(0, 0, 0))
        c = bpy.context.active_object; c.parent = r; c.data.materials.append(mat("#F5C04A")); c.rotation_euler.x = math.pi / 2
        for k in range(3): box("pep", (0.14, 0.05, 0.14), (-0.15 + k * 0.15, -0.06, 0.1 - k * 0.12), "#C8323C", r)
    elif kind == "coffee":
        r = empty("coffee", (0, -0.2, 0.05), h)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=0.6, location=(0, 0, 0.2))
        c = bpy.context.active_object; c.parent = r; c.data.materials.append(mat("#FFFFFF")); bpy.ops.object.shade_smooth()
        box("lid", (0.55, 0.55, 0.1), (0, 0, 0.52), "#8A5A33", r, 0.04)
    elif kind == "money":
        r = empty("money", (0, -0.2, 0.05), h)
        for k in range(4): box("bill", (0.9, 0.45, 0.05), (0, 0, k * 0.06), "#3BB273", r)
        box("band", (0.2, 0.47, 0.3), (0, 0, 0.1), "#FFFFFF", r)
    elif kind == "gift":
        r = empty("gift", (0, -0.35, 0.1), h)
        box("box", (0.8, 0.8, 0.8), (0, 0, 0.2), "#E8553A", r, 0.04); box("rib", (0.82, 0.18, 0.82), (0, 0, 0.2), "#FFD43B", r)
        box("rib2", (0.18, 0.82, 0.82), (0, 0, 0.2), "#FFD43B", r)
    elif kind == "ball":
        r = empty("ball", (0, -0.35, 0.1), h)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45, location=(0, 0, 0.1))
        c = bpy.context.active_object; c.parent = r; c.data.materials.append(mat("#E0912F")); bpy.ops.object.shade_smooth()
    elif kind == "burger":
        r = empty("burger", (0, -0.3, 0.1), h)
        for z, hh, col in ((0, 0.15, "#E0A85A"), (0.14, 0.12, "#6B3A1E"), (0.24, 0.05, "#3BB273"), (0.33, 0.2, "#E0A85A")):
            box("l", (0.75, 0.75, hh), (0, 0, z), col, r, 0.05)
    elif kind == "crown":
        r = empty("crown", (0, 0, 1.4), n)
        box("band", (1.2, 1.1, 0.35), (0, 0, 0), "#FFC93B", r, 0.04)
        for sx in (-0.45, 0, 0.45): box("tip", (0.22, 0.22, 0.35), (sx, -0.5, 0.3), "#FFC93B", r)
    elif kind == "sunglasses":
        r = empty("shades", (0, -0.65, 0.72), n)
        for sx in (-0.3, 0.3): box("lens", (0.42, 0.06, 0.26), (sx, 0, 0), "#111111", r, 0.04)
        box("bridge", (0.2, 0.05, 0.06), (0, 0, 0.05), "#111111", r)
    elif kind == "headphones":
        r = empty("phones", (0, 0, 0.7), n)
        box("band", (1.55, 0.25, 0.2), (0, 0, 0.75), "#1E1E2A", r, 0.06)
        for sx in (-0.75, 0.75): box("cup", (0.3, 0.6, 0.6), (sx, 0, 0.05), "#E8553A", r, 0.1)
    else:
        return None
    return r
