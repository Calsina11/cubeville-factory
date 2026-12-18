"""Cubeville 3D engine core: materials, batched static geometry, block characters and hand props (Blender + Cycles).

Static scenery is accumulated in a Batch (thousands of boxes -> a handful of mesh objects), which keeps scene build and
per-frame sync fast and records every solid piece as an obstacle box for the collision system.
Characters are separate objects (they animate) but share mesh data.
"""
import bpy, bmesh, math, os
from contextlib import contextmanager
from mathutils import Vector, Matrix, Euler


def hexcol(h, a=1.0):
    h = h.lstrip('#'); r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4   # sRGB -> linear
    return (f(r), f(g), f(b), a)


def shade(h, k):
    """Lighter (k>1) / darker (k<1) version of a hex colour."""
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    c = [max(0, min(255, int(v * k + (255 * (k - 1) * 0.35 if k > 1 else 0)))) for v in c]
    return "#%02X%02X%02X" % tuple(c)


# ---------------------------------------------------------------- materials
_mats = {}
_imgs = {}
_meshes = {}


def _new_mat(key):
    m = bpy.data.materials.new(key); m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]


def _set(b, name, v):
    if name in b.inputs: b.inputs[name].default_value = v


def mat(h, rough=0.5, metal=0.0, emit=0.0, coat=0.0):
    """Plain coloured material. emit>0 makes it glow (lamps, screens, windows)."""
    key = f"{h}:{rough}:{metal}:{emit}:{coat}"
    if key not in _mats:
        m, nt, b = _new_mat(key)
        m.diffuse_color = hexcol(h)
        _set(b, "Base Color", hexcol(h)); _set(b, "Roughness", rough); _set(b, "Metallic", metal)
        if coat: _set(b, "Coat Weight", coat); _set(b, "Coat Roughness", 0.15)
        if emit:
            _set(b, "Emission Color", hexcol(h)); _set(b, "Emission Strength", emit)
            if os.environ.get("CV_EMIS", "NONE") == "NONE":
                try: m.cycles.emission_sampling = 'NONE'     # glowing decor is seen, real lamps do the lighting: fewer light samples, less noise
                except Exception: pass
        _mats[key] = m
    return _mats[key]


def emissive(h, strength=4.0):
    return mat(h, emit=strength)


def tex_mat(kind, c1, c2=None, scale=1.0, rough=0.65, axis="z", c3=None, emit=0.0):
    """Procedural two-tone surface (no image, no extra rays): noise | planks | tiles | bricks | checker | water | sand.
    axis = normal of the surface it is meant for ('z' floors, 'y' back walls, 'x' side walls)."""
    c2 = c2 or shade(c1, 0.86)
    key = f"tex:{kind}:{c1}:{c2}:{c3}:{scale}:{rough}:{axis}:{emit}"
    if key in _mats: return _mats[key]
    m, nt, b = _new_mat(key)
    m.diffuse_color = hexcol(c1)
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    if axis == "y": mp.inputs["Rotation"].default_value = (math.pi / 2, 0, 0)
    elif axis == "x": mp.inputs["Rotation"].default_value = (math.pi / 2, 0, math.pi / 2)
    col = None
    if kind in ("planks", "tiles", "bricks"):
        t = nt.nodes.new("ShaderNodeTexBrick")
        t.inputs["Color1"].default_value = hexcol(c1); t.inputs["Color2"].default_value = hexcol(c2)
        t.inputs["Mortar"].default_value = hexcol(c3 or shade(c1, 0.7))
        w, hgt, mortar = {"planks": (4.0, 0.55, 0.012), "tiles": (1.0, 1.0, 0.02), "bricks": (1.0, 0.42, 0.025)}[kind]
        t.inputs["Scale"].default_value = 1.0 / scale
        t.inputs["Brick Width"].default_value = w; t.inputs["Row Height"].default_value = hgt
        t.inputs["Mortar Size"].default_value = mortar; t.inputs["Bias"].default_value = 0.0
        if kind == "tiles": t.offset = 0.0
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"]); col = t.outputs["Color"]
    elif kind == "checker":
        t = nt.nodes.new("ShaderNodeTexChecker")
        t.inputs["Color1"].default_value = hexcol(c1); t.inputs["Color2"].default_value = hexcol(c2)
        t.inputs["Scale"].default_value = 1.0 / scale
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"]); col = t.outputs["Color"]
    else:  # noise based
        t = nt.nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = {"noise": 0.35, "water": 0.5, "sand": 1.6}.get(kind, 0.35) / scale
        t.inputs["Detail"].default_value = 2.0 if kind != "sand" else 4.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.38; ramp.color_ramp.elements[0].color = hexcol(c1)
        ramp.color_ramp.elements[1].position = 0.62; ramp.color_ramp.elements[1].color = hexcol(c2)
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"]); nt.links.new(t.outputs["Fac"] if "Fac" in t.outputs else t.outputs[0], ramp.inputs[0])
        col = ramp.outputs["Color"]
    nt.links.new(col, b.inputs["Base Color"])
    _set(b, "Roughness", 0.12 if kind == "water" else rough)
    if emit:
        nt.links.new(col, b.inputs["Emission Color"]); _set(b, "Emission Strength", emit)
    _mats[key] = m; return m


def _img(path):
    if path not in _imgs:
        _imgs[path] = bpy.data.images.load(path, check_existing=True)
    return _imgs[path]


def decal_mat(path, emit=0.0):
    """Transparent image (face / logo / poster) material."""
    key = f"decal:{path}:{emit}"
    if key in _mats: return _mats[key]
    m, nt, b = _new_mat(key)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _img(path); t.interpolation = 'Cubic'
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    _set(b, "Roughness", 0.6)
    if emit:
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"]); _set(b, "Emission Strength", emit)
    _mats[key] = m; return m


def pattern_mat(path, scale=0.5):
    """Tiling fabric pattern projected on all faces (box projection, object space)."""
    key = f"pat:{path}:{scale}"
    if key in _mats: return _mats[key]
    m, nt, b = _new_mat(key)
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _img(path); t.projection = 'BOX'; t.projection_blend = 0.2
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    _set(b, "Roughness", 0.75)
    _mats[key] = m; return m


def _as_mat(c):
    return c if isinstance(c, bpy.types.Material) else mat(c)


# ---------------------------------------------------------------- primitive mesh data (unit shapes)
_BOX_V = [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5), (-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)]
_BOX_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _cyl_data(n, r1, r2, h):
    """Cylinder / cone / frustum along Z centred at the origin. r2=0 -> cone."""
    vs = []; fs = []
    for k in range(n):
        a = 2 * math.pi * k / n; vs.append((r1 * math.cos(a), r1 * math.sin(a), -h / 2))
    if r2 > 1e-6:
        for k in range(n):
            a = 2 * math.pi * k / n; vs.append((r2 * math.cos(a), r2 * math.sin(a), h / 2))
        for k in range(n):
            j = (k + 1) % n; fs.append((k, j, n + j, n + k))
        fs.append(tuple(range(n - 1, -1, -1))); fs.append(tuple(range(n, 2 * n)))
    else:
        vs.append((0, 0, h / 2))
        for k in range(n):
            fs.append((k, (k + 1) % n, n))
        fs.append(tuple(range(n - 1, -1, -1)))
    return vs, fs


def _sphere_data(n, r):
    rings = max(4, n // 2); vs = [(0, 0, r)]; fs = []
    for i in range(1, rings):
        ph = math.pi * i / rings
        for k in range(n):
            a = 2 * math.pi * k / n; vs.append((r * math.sin(ph) * math.cos(a), r * math.sin(ph) * math.sin(a), r * math.cos(ph)))
    vs.append((0, 0, -r)); last = len(vs) - 1
    for k in range(n):
        fs.append((0, 1 + k, 1 + (k + 1) % n))
    for i in range(rings - 2):
        for k in range(n):
            a = 1 + i * n + k; b2 = 1 + i * n + (k + 1) % n
            fs.append((a, a + n, b2 + n, b2))
    base = 1 + (rings - 2) * n
    for k in range(n):
        fs.append((base + k, last, base + (k + 1) % n))
    return vs, fs


def _mesh_from(name, vs, fs, smooth=False, sharp_angle=None):
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if sharp_angle is not None and hasattr(me, "set_sharp_from_angle"):
            me.set_sharp_from_angle(angle=sharp_angle)
    return me


# ---------------------------------------------------------------- batched static geometry
BEVELS = (0.0, 0.03, 0.07, 0.14, 0.26)


class Batch:
    """Accumulates static scenery. box()/cyl()/sphere() take world coordinates, or local ones inside `with B.at(...)`.
    Every solid piece is remembered in .obs as (x0, x1, y0, y1, z0, z1, tag) for collision tests."""

    def __init__(self):
        self.groups = {}; self.mats = []; self.mat_i = {}
        self.obs = []; self.stack = [Matrix.Identity(4)]
        self.objects = []

    @contextmanager
    def at(self, loc=(0, 0, 0), rz=0.0, rot=None, scale=1.0):
        M = Matrix.Translation(loc) @ (Euler(rot).to_matrix().to_4x4() if rot else Matrix.Rotation(rz, 4, 'Z'))
        if scale != 1.0: M = M @ Matrix.Scale(scale, 4)
        self.stack.append(self.stack[-1] @ M)
        try: yield self
        finally: self.stack.pop()

    def world(self, p):
        return tuple(self.stack[-1] @ Vector(p))

    def _mi(self, m):
        k = m.name
        if k not in self.mat_i: self.mat_i[k] = len(self.mats); self.mats.append(m)
        return self.mat_i[k]

    def _add(self, vs, fs, material, bevel, smooth, solid, tag, M):
        W = self.stack[-1] @ M
        wv = [W @ Vector(v) for v in vs]
        key = (bevel, smooth)
        g = self.groups.setdefault(key, ([], [], []))
        off = len(g[0]); g[0].extend(v[:] for v in wv)
        g[1].extend(tuple(i + off for i in f) for f in fs); g[2].extend([self._mi(material)] * len(fs))
        xs = [v.x for v in wv]; ys = [v.y for v in wv]; zs = [v.z for v in wv]
        box = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), tag)
        if solid and box[5] - box[4] > 0.12: self.obs.append(box)
        return box

    def box(self, size, loc, color, bevel=0.03, rot=None, rz=0.0, solid=True, tag=""):
        bevel = min(bevel, 0.3 * min(size))
        bevel = 0.0 if bevel < 0.012 else min(BEVELS, key=lambda b: abs(b - bevel))
        M = Matrix.Translation(loc) @ (Euler(rot).to_matrix().to_4x4() if rot else Matrix.Rotation(rz, 4, 'Z')) @ Matrix.Diagonal((*size, 1.0))
        return self._add(_BOX_V, _BOX_F, _as_mat(color), bevel, bevel > 0, solid, tag, M)

    def cyl(self, r, h, loc, color, r2=None, n=16, rot=None, solid=True, tag=""):
        vs, fs = _cyl_data(n, r, r if r2 is None else r2, h)
        M = Matrix.Translation(loc) @ (Euler(rot).to_matrix().to_4x4() if rot else Matrix.Identity(4))
        return self._add(vs, fs, _as_mat(color), -1.0, True, solid, tag, M)

    def sphere(self, r, loc, color, scale=(1, 1, 1), n=12, solid=True, tag=""):
        vs, fs = _sphere_data(n, r)
        M = Matrix.Translation(loc) @ Matrix.Diagonal((*scale, 1.0))
        return self._add(vs, fs, _as_mat(color), -2.0, True, solid, tag, M)

    def block(self, x0, x1, y0, y1, z0, z1, tag="block"):
        """Invisible obstacle (keep characters out of an area). Local coordinates inside `with B.at(...)`."""
        M = self.stack[-1]
        ws = [M @ Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        self.obs.append((min(v.x for v in ws), max(v.x for v in ws), min(v.y for v in ws), max(v.y for v in ws), min(v.z for v in ws), max(v.z for v in ws), tag))

    def flush(self, name="set"):
        """Create the mesh objects. Call once, after everything has been added."""
        sc = bpy.context.scene
        for (bevel, smooth), (vs, fs, mi) in self.groups.items():
            me = _mesh_from(f"{name}_{bevel}", vs, fs)
            for m in self.mats: me.materials.append(m)
            me.polygons.foreach_set("material_index", mi)
            o = bpy.data.objects.new(f"{name}_{bevel}", me); sc.collection.objects.link(o)
            if bevel > 0:
                md = o.modifiers.new("bev", "BEVEL"); md.width = bevel; md.segments = 2
                md.limit_method = 'ANGLE'; md.angle_limit = 0.6
                me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
                try: md.harden_normals = True
                except Exception: pass
            elif bevel < 0:
                me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
                if hasattr(me, "set_sharp_from_angle"): me.set_sharp_from_angle(angle=0.9)
            self.objects.append(o)
        self.groups = {}
        return self.objects


# ---------------------------------------------------------------- dynamic parts (characters, props, fx)
def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e)
    e.location = loc
    if parent: e.parent = parent
    return e


def _bevel_box_mesh(size, bevel, mats=1, split_z=None):
    """Shared, pre-bevelled box mesh. split_z: faces whose centre is below it use material slot 1."""
    key = ("box", tuple(round(s, 4) for s in size), round(bevel, 3), split_z)
    if key in _meshes: return _meshes[key]
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if split_z is not None:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, split_z), plane_no=(0, 0, 1))
    if bevel > 0:
        bw = min(bevel, 0.45 * min(size))
        sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.5]
        bmesh.ops.bevel(bm, geom=sharp, offset=bw, segments=3, profile=0.5, affect='EDGES', clamp_overlap=True)
    me = bpy.data.meshes.new("part"); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if split_z is not None:
        for p in me.polygons: p.material_index = 1 if p.center.z < split_z else 0
    _meshes[key] = me; return me


def _prim_mesh(kind, *a):
    key = (kind,) + tuple(round(x, 4) if isinstance(x, float) else x for x in a)
    if key not in _meshes:
        if kind == "cyl": vs, fs = _cyl_data(a[0], a[1], a[2], a[3])
        else: vs, fs = _sphere_data(a[0], a[1])
        _meshes[key] = _mesh_from(kind, vs, fs, smooth=True, sharp_angle=0.9)
    return _meshes[key]


def _obj(name, me, loc, materials, parent=None, rot=None):
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    while len(me.materials) < len(materials): me.materials.append(None)
    for i, m in enumerate(materials):
        o.material_slots[i].link = 'OBJECT'; o.material_slots[i].material = _as_mat(m)
    o.location = loc
    if rot: o.rotation_euler = rot
    if parent: o.parent = parent
    return o


def box(name, size, loc, color, parent=None, bevel=0.0, material=None, rot=None, color2=None, split_z=None):
    """A single (animatable) box object. color2 + split_z -> two-tone box (sleeve/skin, trouser/shoe)."""
    me = _bevel_box_mesh(size, bevel, split_z=split_z if color2 else None)
    return _obj(name, me, loc, [material or color] + ([color2] if color2 else []), parent, rot)


def cyl(name, r, h, loc, color, parent=None, r2=None, n=20, rot=None):
    return _obj(name, _prim_mesh("cyl", n, float(r), float(r if r2 is None else r2), float(h)), loc, [color], parent, rot)


def sphere(name, r, loc, color, parent=None, scale=None, n=16):
    o = _obj(name, _prim_mesh("sph", n, float(r)), loc, [color], parent)
    if scale: o.scale = scale
    return o


def plane(name, w, h, loc, material, parent=None, rot=(math.pi / 2, 0, 0)):
    key = ("plane", round(w, 4), round(h, 4))
    if key not in _meshes:
        me = bpy.data.meshes.new("plane")
        me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="UVMap")
        for i, co in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = co
        me.update(); _meshes[key] = me
    return _obj(name, _meshes[key], loc, [material], parent, rot)


# ---------------------------------------------------------------- characters
HAIR_STYLES = ("short", "long", "bun", "spiky", "ponytail", "flat", "curly")
HEAD = (1.46, 1.34, 1.34)      # width, depth, height of the head block
FACE_Y = -HEAD[1] / 2 - 0.008


BODY_SCALE = {"fat": (1.42, 1.3), "slim": (0.76, 0.8), "thin": (0.76, 0.8)}      # x, y of the whole rig (director scales footprints the same)


def character(name="hero", loc=(0, 0, 0), skin="#F6C27E", shirt="#3BB273", pants="#2F4A7A", hat="#E8553A", hat_style="cap",
              hair="#5A3A1E", pattern=None, logo=None, expr="happy", shoes=None, sleeves="long", hair_style=None, variant=0,
              size=1.0, extras=(), kind="person"):
    """Cubeville townsperson, ~4.7 units tall: chunky rounded head with a drawn 2D face, block body, mitten hands, shoes.
    Returns the rig dict: empties to animate + 'faces' {name: plane} (created lazily by face_plane)."""
    root = empty(name, loc)
    hips = empty(name + "_hips", (0, 0, 1.6), root)
    torso = empty(name + "_torso", (0, 0, 0), hips)          # leans / twists without dragging the legs
    robot = kind == "robot"
    if robot:      # the town's helper robots: brushed metal body in the look's shirt colour as accent, screen face, antenna
        pattern = None; logo = None; hat_style = "none"; sleeves = "long"
        skin = "#C9CED6"; pants = "#8E95A3"; shoes = "#3A3F4A"
    wet = "wet" in extras and not robot      # soaked: darker cloth (director) that shines like wet fabric
    shirt_m = pattern_mat(pattern) if pattern else mat(shirt, rough=(0.7 if not wet else 0.22) if not robot else 0.35, metal=0.0 if not robot else 0.6, coat=0.6 if wet else 0.0)
    skin_m = mat(skin, rough=(0.55 if not wet else 0.25) if not robot else 0.3, metal=0.0 if not robot else 0.85)
    pants_m = mat(pants, rough=(0.75 if not wet else 0.25) if not robot else 0.35, metal=0.0 if not robot else 0.7, coat=0.6 if wet else 0.0)
    shoes = shoes or ("#F4F4F4", "#2E2E3A", "#E8553A", "#3A6FE8", "#5A3A1E")[variant % 5]
    box(name + "_body", (1.7, 0.86, 1.68), (0, 0, 0.83), None, torso, 0.1, shirt_m)
    box(name + "_belt", (1.72, 0.88, 0.2), (0, 0, 0.06), None, torso, 0.05, pants_m)
    if logo:
        plane(name + "_logo", 1.2, 1.2, (0, -0.44, 0.9), decal_mat(logo), torso)
    neck = empty(name + "_neck", (0, 0, 1.67), torso)
    box(name + "_head", HEAD, (0, 0, 0.69), None, neck, 0.3, skin_m)
    hs = hair_style or HAIR_STYLES[variant % len(HAIR_STYLES)]
    hair_m = mat(hair, rough=0.8 if "wet" not in extras else 0.2, coat=0.6 if "wet" in extras else 0.0)
    hat_m = mat(hat if "wet" not in extras else shade(hat, 0.7), rough=0.7 if "wet" not in extras else 0.22, coat=0.6 if "wet" in extras else 0.0)
    W, D, Hh = HEAD
    if hat_style == "cap":
        box(name + "_cap", (W + 0.08, D + 0.08, 0.46), (0, 0, 1.36), None, neck, 0.18, hat_m)
        box(name + "_brim", (W - 0.1, 0.66, 0.1), (0, -0.9, 1.2), None, neck, 0.04, hat_m)
        box(name + "_hairb", (W + 0.04, 0.3, 0.5), (0, D / 2 - 0.1, 0.95), None, neck, 0.1, hair_m)
    elif hat_style == "beanie":
        box(name + "_beanie", (W + 0.1, D + 0.1, 0.64), (0, 0, 1.36), None, neck, 0.26, hat_m)
        box(name + "_cuff", (W + 0.16, D + 0.16, 0.22), (0, 0, 1.12), None, neck, 0.08, mat(shade(hat, 0.8), rough=0.8))
        sphere(name + "_pom", 0.2, (0, 0, 1.78), mat(shade(hat, 1.3), rough=0.9), neck)
    elif hat_style == "tophat":      # mayors, magicians, rich people
        box(name + "_hair", (W + 0.06, D + 0.06, 0.3), (0, 0.03, 1.3), None, neck, 0.13, hair_m)
        cyl(name + "_hbrim", 0.98, 0.1, (0, 0, 1.5), mat("#23232C", rough=0.5), neck)
        cyl(name + "_htop", 0.62, 1.05, (0, 0, 2.05), mat("#23232C", rough=0.5), neck)
        cyl(name + "_hband", 0.64, 0.2, (0, 0, 1.68), hat_m, neck)
    elif hat_style == "veil":        # brides
        box(name + "_hair", (W + 0.07, D + 0.07, 0.36), (0, 0.03, 1.3), None, neck, 0.15, hair_m)
        box(name + "_hairb", (W + 0.1, 0.34, 1.2), (0, D / 2 - 0.1, 0.75), None, neck, 0.12, hair_m)
        box(name + "_veil", (W + 0.3, 0.12, 2.3), (0, D / 2 + 0.16, 0.35), None, neck, 0.05, mat("#FFFFFF", rough=0.9))
        box(name + "_veilt", (W + 0.2, 0.7, 0.14), (0, 0.3, 1.52), None, neck, 0.05, mat("#FFFFFF", rough=0.9))
        for sx in (-1, 1): box(name + f"_veils{sx}", (0.12, 0.9, 1.9), (sx * (W / 2 + 0.1), 0.25, 0.55), None, neck, 0.05, mat("#FFFFFF", rough=0.9))
        for k in range(3): sphere(name + f"_fl{k}", 0.16, (-0.4 + k * 0.4, -0.2, 1.56), ("#F4A7C0", "#FFD43B", "#F4A7C0")[k], neck)
    elif hat_style == "chef":
        box(name + "_hair", (W + 0.06, D + 0.06, 0.3), (0, 0.03, 1.3), None, neck, 0.13, hair_m)
        cyl(name + "_chb", 0.66, 0.5, (0, 0, 1.68), "#FFFFFF", neck); sphere(name + "_cht", 0.78, (0, 0, 2.3), "#FFFFFF", neck, scale=(1, 1, 0.75))
    elif hat_style == "nightcap":    # sleepy people: floppy cone that droops to one side, with a pom-pom
        box(name + "_hair", (W + 0.06, D + 0.06, 0.3), (0, 0.03, 1.3), None, neck, 0.13, hair_m)
        box(name + "_ncb", (W + 0.1, D + 0.1, 0.34), (0, 0, 1.42), None, neck, 0.14, mat("#FFFFFF", rough=0.9))
        o = cyl(name + "_nc", 0.62, 1.15, (0.2, 0.05, 1.95), hat_m, neck, r2=0.06); o.rotation_euler = (0.0, 0.85, 0.0)
        sphere(name + "_pom", 0.2, (0.95, 0.05, 1.9), "#FFFFFF", neck)
    elif hat_style == "helmet":      # firefighters: dome + wide back brim + front shield
        dome = sphere(name + "_helm", 1.02, (0, 0, 1.18), mat(hat, rough=0.35, coat=0.5), neck, scale=(1.0, 1.0, 0.62))
        cyl(name + "_hbrim", 1.08, 0.08, (0, 0.12, 1.12), mat(hat, rough=0.35, coat=0.5), neck)
        box(name + "_hshield", (0.5, 0.08, 0.5), (0, -D / 2 - 0.2, 1.5), None, neck, 0.06, mat("#FFC93B", rough=0.3, metal=0.6))
    elif hat_style == "space":       # astronauts: open-face helmet shell around the head, gold visor flipped up, side lights
        sm = mat(hat, rough=0.3, coat=0.6)
        box(name + "_sback", (W + 0.36, 0.3, Hh + 0.36), (0, D / 2 + 0.1, 0.69), None, neck, 0.16, sm)
        for sx in (-1, 1): box(f"{name}_sside{sx}", (0.18, D + 0.3, Hh + 0.36), (sx * (W / 2 + 0.1), 0.0, 0.69), None, neck, 0.08, sm)
        box(name + "_stop", (W + 0.36, D + 0.3, 0.26), (0, 0.0, 1.46), None, neck, 0.12, sm)
        box(name + "_svisor", (W + 0.1, 0.12, 0.34), (0, -D / 2 - 0.12, 1.36), None, neck, 0.06, mat("#E0A81B", rough=0.15, metal=0.9))
        box(name + "_schin", (W + 0.36, D + 0.3, 0.16), (0, 0.0, -0.05), None, neck, 0.06, mat("#B8BCC6", rough=0.3, metal=0.7))
        for sx in (-1, 1): cyl(f"{name}_slamp{sx}", 0.1, 0.08, (sx * (W / 2 + 0.2), -0.25, 1.05), mat("#FFF6C8", emit=1.2), neck, rot=(0, math.pi / 2, 0), n=10)
    elif hat_style == "party":
        box(name + "_hair", (W + 0.06, D + 0.06, 0.3), (0, 0.03, 1.3), None, neck, 0.13, hair_m)
        cyl(name + "_cone", 0.46, 1.0, (0, 0, 1.9), pattern_mat(pattern) if pattern else hat_m, neck, r2=0.0)
        sphere(name + "_pom", 0.13, (0, 0, 2.42), "#FFFFFF", neck)
    elif hat_style == "hair":
        top = box(name + "_hair", (W + 0.07, D + 0.07, 0.36), (0, 0.03, 1.3), None, neck, 0.15, hair_m)
        if hs in ("short", "flat"):
            box(name + "_hairb", (W + 0.06, 0.34, 0.7 if hs == "short" else 0.45), (0, D / 2 - 0.1, 1.0), None, neck, 0.1, hair_m)
            if hs == "flat": top.scale.z = 1.5; top.location.z = 1.36
        elif hs == "long":
            box(name + "_hairb", (W + 0.1, 0.34, 1.45), (0, D / 2 - 0.1, 0.66), None, neck, 0.12, hair_m)
            for sx in (-1, 1): box(name + f"_hairs{sx}", (0.2, 0.7, 1.1), (sx * (W / 2 + 0.02), 0.2, 0.8), None, neck, 0.08, hair_m)
        elif hs == "bun":
            box(name + "_hairb", (W + 0.06, 0.34, 0.8), (0, D / 2 - 0.1, 0.95), None, neck, 0.1, hair_m)
            sphere(name + "_bun", 0.36, (0, 0.25, 1.72), hair_m, neck)
        elif hs == "spiky":
            box(name + "_hairb", (W + 0.06, 0.34, 0.6), (0, D / 2 - 0.1, 1.05), None, neck, 0.1, hair_m)
            for k, (sx, sy) in enumerate(((-0.42, -0.2), (0.0, -0.28), (0.42, -0.2), (-0.22, 0.25), (0.22, 0.25))):
                o = box(name + f"_spk{k}", (0.34, 0.34, 0.5), (sx, sy, 1.56), None, neck, 0.1, hair_m)
                o.rotation_euler = (0.25 * sy / 0.25, -0.3 * sx / 0.42, 0.6)
        elif hs == "ponytail":
            box(name + "_hairb", (W + 0.06, 0.34, 0.75), (0, D / 2 - 0.1, 0.98), None, neck, 0.1, hair_m)
            o = box(name + "_tail", (0.42, 0.4, 1.0), (0, D / 2 + 0.2, 0.8), None, neck, 0.16, hair_m); o.rotation_euler.x = -0.18
        elif hs == "curly":
            box(name + "_hairb", (W + 0.08, 0.36, 0.8), (0, D / 2 - 0.08, 0.98), None, neck, 0.14, hair_m)
            for k, (sx, sy) in enumerate(((-0.5, -0.35), (0.5, -0.35), (-0.5, 0.35), (0.5, 0.35), (0, 0))):
                sphere(name + f"_curl{k}", 0.36, (sx, sy, 1.48), hair_m, neck)
    # hat_style "none": bald block head
    arms = {}
    for side, sx in (("L", -1.2), ("R", 1.2)):
        sh = empty(f"{name}_shoulder{side}", (sx, 0, 1.5), torso)
        if sleeves == "short":
            box(f"{name}_arm{side}", (0.68, 0.72, 1.3), (0, 0, -0.52), None, sh, 0.12, shirt_m, color2=skin_m, split_z=0.05)
        else:
            box(f"{name}_arm{side}", (0.68, 0.72, 1.3), (0, 0, -0.52), None, sh, 0.12, shirt_m)
        box(f"{name}_hand{side}", (0.64, 0.7, 0.46), (0, 0, -1.38), None, sh, 0.16, skin_m)
        arms[side] = sh
        arms["hand" + side] = empty(f"{name}_grip{side}", (0, -0.15, -1.45), sh)
    legs = {}
    for side, sx in (("L", -0.44), ("R", 0.44)):
        hp = empty(f"{name}_hip{side}", (sx, 0, 0.0), hips)
        box(f"{name}_leg{side}", (0.8, 0.8, 1.36), (0, 0, -0.68), None, hp, 0.08, pants_m)
        ank = empty(f"{name}_ankle{side}", (0, 0, -1.28), hp)           # lets the shoe stay flat on the floor while the leg swings
        box(f"{name}_shoe{side}", (0.84, 1.02, 0.32), (0, -0.09, -0.16), None, ank, 0.1, mat(shoes, rough=0.5))
        legs[side] = hp; legs["foot" + side] = ank
    if "glasses" in extras:
        for sx in (-0.33, 0.33):
            box(name + "_gl", (0.5, 0.05, 0.42), (sx, FACE_Y - 0.035, 0.74), None, neck, 0.05, mat("#23232C", rough=0.3))
            box(name + "_gll", (0.38, 0.06, 0.3), (sx, FACE_Y - 0.04, 0.74), None, neck, 0.04, mat("#CFEBFF", rough=0.1, emit=0.25))
        box(name + "_glb", (0.2, 0.05, 0.07), (0, FACE_Y - 0.035, 0.78), "#23232C", neck)
    # --- visible state (the picture must say what the line says): hungry people LOOK hungry, rich people LOOK rich
    if "thin" in extras:      # sunken cheeks + dark eye bags on a pale face; the body is narrowed by the root scale below
        for sx in (-0.5, 0.5):
            box(name + "_cheek", (0.26, 0.04, 0.44), (sx, FACE_Y - 0.02, 0.44), None, neck, 0.02, mat(shade(skin, 0.74), rough=0.8))
            box(name + "_bag", (0.3, 0.04, 0.09), (sx * 0.62, FACE_Y - 0.025, 0.68), None, neck, 0.02, mat(shade(skin, 0.66), rough=0.8))
    if "wet" in extras:       # flat soaked hair stuck to the forehead + water drops running down the head and body
        dm = mat("#BFE6FF", rough=0.05, coat=1.0)
        for k, (sx, sz, pr) in enumerate(((-0.73, 0.95, neck), (0.73, 0.55, neck), (-0.4, 1.25, None), (0.45, 0.7, None))):
            par = pr or torso; y = (FACE_Y if pr else -0.44) - 0.04
            sphere(f"{name}_drop{k}", 0.09, (sx * (1.0 if pr else 1.0), y if not pr else 0.0, sz), dm, par, scale=(0.75, 0.75, 1.35))
        for k, (sx, sz) in enumerate(((-0.55, 1.0), (0.6, 0.86))):      # drops running down the forehead, seen from the front
            sphere(f"{name}_dropf{k}", 0.075, (sx, FACE_Y - 0.06, sz), dm, neck, scale=(0.75, 0.6, 1.35))
        if hat_style == "hair":
            for k, sx in enumerate((-0.42, -0.05, 0.32)):
                box(f"{name}_wlock{k}", (0.26, 0.06, 0.34), (sx, FACE_Y - 0.03, 1.12), None, neck, 0.05, hair_m, rot=(0, 0.25 * (k - 1), 0))
    if "dirty" in extras:     # mud: smudges on the face, the shirt and the trousers
        mm = mat("#5E4630", rough=1.0)
        for k, (sx, sz, w_, h_) in enumerate(((-0.46, 0.42, 0.3, 0.18), (0.38, 1.06, 0.22, 0.14))):
            box(f"{name}_mudf{k}", (w_, 0.04, h_), (sx, FACE_Y - 0.022, sz), None, neck, 0.03, mm, rot=(0, 0.4 * (k - 0.5), 0))
        for k, (sx, sz, w_, h_) in enumerate(((-0.4, 0.5, 0.52, 0.32), (0.35, 1.2, 0.36, 0.26), (0.1, 0.25, 0.3, 0.18))):
            box(f"{name}_mudb{k}", (w_, 0.05, h_), (sx, -0.455, sz), None, torso, 0.04, mm, rot=(0, 0.5 * (k - 1), 0))
        for side in ("L", "R"):
            box(f"{name}_mudl{side}", (0.84, 0.84, 0.36), (0, 0, -1.06), None, legs[side], 0.06, mm)
    if "cold" in extras:      # freezing: blue-ish cheeks, snow on the shoulders and on the hat, an icicle on the nose line
        bm = mat("#9CC9F0", rough=0.6); sm = mat("#FFFFFF", rough=0.9)
        for sx in (-0.5, 0.5): box(name + "_coldc", (0.3, 0.04, 0.2), (sx, FACE_Y - 0.02, 0.48), None, neck, 0.04, bm)
        for sx in (-1, 1): box(f"{name}_snows{sx}", (0.62, 0.7, 0.12), (sx * 1.18, 0, 1.73), None, torso, 0.06, sm)
        box(name + "_snowh", (W - 0.2, D - 0.2, 0.18), (0, 0, 1.75 if hat_style == "beanie" else 1.55), None, neck, 0.08, sm)
        cyl(name + "_icicle", 0.07, 0.24, (0.0, FACE_Y - 0.05, 0.43), mat("#DDF4FF", rough=0.05, coat=1.0), neck, r2=0.0, n=8, rot=(math.pi, 0, 0))
    if "hurt" in extras:      # bandaged head, sticking plaster on the cheek, bandaged forearm
        wm = mat("#F4F1EA", rough=0.9); pm = mat("#E8B48A", rough=0.8)
        bz = 1.1 if hat_style in ("hair", "none") else 1.0      # below the brim of a hat, tilted like a real head bandage
        box(name + "_band", (W + 0.1, D + 0.1, 0.22), (0, 0, bz), None, neck, 0.08, wm, rot=(0, 0.0 if bz > 1.05 else 0.16, 0))
        box(name + "_bandk", (0.2, 0.16, 0.28), (0.5, D / 2 + 0.08, bz - 0.1), None, neck, 0.05, wm)
        box(name + "_pl1", (0.34, 0.04, 0.12), (0.44, FACE_Y - 0.022, 0.46), None, neck, 0.03, pm, rot=(0, 0.6, 0))
        box(name + "_pl2", (0.34, 0.04, 0.12), (0.44, FACE_Y - 0.026, 0.46), None, neck, 0.03, pm, rot=(0, -0.6, 0))
        box(name + "_bandarm", (0.74, 0.78, 0.42), (0, 0, -0.85), None, arms["L"], 0.08, wm)
    if "sleepy" in extras:    # pyjamas come from the look; heavy eye bags
        for sx in (-0.5, 0.5):
            box(name + "_zbag", (0.34, 0.04, 0.1), (sx * 0.62, FACE_Y - 0.025, 0.66), None, neck, 0.02, mat(shade(skin, 0.7), rough=0.8))
    if "apron" in extras:     # chef: long white apron with a red neckerchief
        am = mat("#F7F7F2", rough=0.85)
        box(name + "_apron", (1.3, 0.05, 1.3), (0, -0.455, 0.62), None, torso, 0.03, am)
        box(name + "_aprst", (0.12, 0.05, 0.4), (0, -0.455, 1.45), None, torso, 0.02, am)
        box(name + "_kerch", (0.7, 0.08, 0.22), (0, -0.47, 1.56), None, torso, 0.04, mat("#C0392B", rough=0.7))
        for k in range(2): sphere(f"{name}_btn{k}", 0.06, (0.4, -0.49, 1.2 - k * 0.3), "#2E2E3A", torso)
    if "labcoat" in extras:   # doctor: open white coat over scrubs, stethoscope, pen in the pocket
        cm = mat("#FBFBFB", rough=0.75)
        for sx in (-1, 1):
            box(f"{name}_coat{sx}", (0.5, 0.06, 1.68), (sx * 0.62, -0.45, 0.83), None, torso, 0.03, cm)
            box(f"{name}_coats{sx}", (0.06, 0.82, 1.68), (sx * 0.87, 0.0, 0.83), None, torso, 0.02, cm)
            box(f"{name}_carm{sx}", (0.72, 0.76, 0.6), (0, 0, -0.15), None, arms["L" if sx < 0 else "R"], 0.1, cm)
        box(name + "_cback", (1.74, 0.06, 1.68), (0, 0.45, 0.83), None, torso, 0.03, cm)
        gm = mat("#2E2E3A", rough=0.4)
        box(name + "_steth", (0.7, 0.06, 0.07), (0, -0.5, 1.6), None, torso, 0.03, gm)
        for sx in (-0.33, 0.33): box(name + "_stethv", (0.07, 0.06, 0.5), (sx, -0.5, 1.36), None, torso, 0.03, gm)
        cyl(name + "_stethd", 0.12, 0.06, (-0.33, -0.52, 1.08), mat("#C9CED6", rough=0.2, metal=0.9), torso, rot=(math.pi / 2, 0, 0), n=12)
        box(name + "_pen", (0.06, 0.06, 0.3), (0.55, -0.5, 1.3), None, torso, 0.02, mat("#3A6FE8", rough=0.4))
    if "badge" in extras:     # police: gold badge on the chest and on the cap, black belt with radio
        gm = mat("#FFC93B", rough=0.25, metal=0.85)
        cyl(name + "_badge", 0.17, 0.05, (-0.45, -0.47, 1.25), gm, torso, rot=(math.pi / 2, 0, 0), n=6)
        box(name + "_capb", (0.26, 0.05, 0.22), (0, -D / 2 - 0.06, 1.38), None, neck, 0.04, gm)
        box(name + "_pbelt", (1.76, 0.92, 0.22), (0, 0, 0.06), None, torso, 0.04, mat("#15151C", rough=0.5))
        box(name + "_radio", (0.22, 0.12, 0.34), (0.45, -0.5, 1.3), None, torso, 0.03, mat("#15151C", rough=0.5))
    if "reflect" in extras:   # firefighter: reflective bands on the coat, the sleeves and the trousers
        rm = mat("#E9F2C8", rough=0.25, emit=0.35)
        box(name + "_refl", (1.74, 0.9, 0.16), (0, 0, 0.45), None, torso, 0.03, rm)
        box(name + "_refl2", (1.74, 0.9, 0.16), (0, 0, 1.25), None, torso, 0.03, rm)
        for side in ("L", "R"):
            box(f"{name}_refa{side}", (0.72, 0.76, 0.14), (0, 0, -0.9), None, arms[side], 0.03, rm)
            box(f"{name}_refl{side}", (0.84, 0.84, 0.14), (0, 0, -0.95), None, legs[side], 0.03, rm)
    if "teacher" in extras:   # teacher: open cardigan, lanyard with an ID card, a stick of chalk in the pocket
        km = mat(shade(hat, 0.55) if hat else "#6B4E7A", rough=0.9)
        for sx in (-1, 1):
            box(f"{name}_card{sx}", (0.55, 0.06, 1.6), (sx * 0.6, -0.45, 0.82), None, torso, 0.03, km)
            box(f"{name}_cards{sx}", (0.06, 0.82, 1.6), (sx * 0.87, 0.0, 0.82), None, torso, 0.02, km)
            box(f"{name}_carda{sx}", (0.72, 0.76, 0.7), (0, 0, -0.2), None, arms["L" if sx < 0 else "R"], 0.1, km)
        box(name + "_cardb", (1.74, 0.06, 1.6), (0, 0.45, 0.82), None, torso, 0.03, km)
        lm = mat("#2F6FD6", rough=0.6)
        for sx in (-0.28, 0.28): box(name + "_lany", (0.06, 0.05, 0.55), (sx, -0.49, 1.32), None, torso, 0.02, lm, rot=(0, -sx * 1.1, 0))
        box(name + "_idc", (0.32, 0.05, 0.4), (0, -0.5, 0.95), None, torso, 0.03, mat("#FFFFFF", rough=0.5))
        box(name + "_idp", (0.14, 0.05, 0.14), (-0.06, -0.53, 1.0), None, torso, 0.0, mat(skin, rough=0.6))
        box(name + "_chalk", (0.07, 0.07, 0.24), (0.45, -0.5, 1.28), None, torso, 0.02, mat("#FFFFFF", rough=0.9))
    if "lifeguard" in extras:  # lifeguard: white cross on the chest, whistle on a cord, white sun cream on the nose
        wm = mat("#FFFFFF", rough=0.6)
        box(name + "_lgc1", (0.5, 0.05, 0.16), (0, -0.47, 1.2), None, torso, 0.02, wm)
        box(name + "_lgc2", (0.16, 0.05, 0.5), (0, -0.47, 1.2), None, torso, 0.02, wm)
        for sx in (-0.3, 0.3): box(name + "_lgcord", (0.05, 0.05, 0.5), (sx, -0.48, 1.48), None, torso, 0.02, mat("#15151C", rough=0.5), rot=(0, -sx * 1.2, 0))
        box(name + "_whist", (0.2, 0.12, 0.14), (0, -0.52, 1.28), None, torso, 0.04, mat("#C9CED6", rough=0.2, metal=0.9))
        box(name + "_nose", (0.34, 0.03, 0.14), (0, FACE_Y - 0.02, 0.6), None, neck, 0.02, wm)
        box(name + "_lgbelt", (1.76, 0.92, 0.16), (0, 0, 0.06), None, torso, 0.04, mat("#FFD43B", rough=0.6))
    if "space" in extras:     # astronaut: chest control box with coloured buttons, life-support pack, grey gloves and boots rings
        box(name + "_sctl", (0.9, 0.22, 0.5), (0, -0.55, 1.05), None, torso, 0.05, mat("#B8BCC6", rough=0.4, metal=0.5))
        for k, bc in enumerate(("#E8553A", "#3BB273", "#3A6FE8")): cyl(f"{name}_sbtn{k}", 0.07, 0.05, (-0.25 + k * 0.25, -0.67, 1.08), mat(bc, emit=0.8), torso, rot=(math.pi / 2, 0, 0), n=10)
        box(name + "_spack", (1.4, 0.6, 1.5), (0, 0.72, 0.95), None, torso, 0.12, mat("#DADDE3", rough=0.5))
        box(name + "_spatch", (0.36, 0.05, 0.24), (-0.5, -0.47, 1.45), None, torso, 0.02, mat("#3A6FE8", rough=0.6))
        box(name + "_spatch2", (0.36, 0.05, 0.08), (-0.5, -0.49, 1.45), None, torso, 0.0, mat("#E8553A", rough=0.6))
        for side in ("L", "R"):
            box(f"{name}_sglv{side}", (0.76, 0.8, 0.18), (0, 0, -1.0), None, arms[side], 0.05, mat("#8E95A3", rough=0.5))
            box(f"{name}_sbot{side}", (0.88, 0.88, 0.18), (0, 0, -1.05), None, legs[side], 0.05, mat("#8E95A3", rough=0.5))
    if "patches" in extras:
        for k, (px, pz, pc) in enumerate(((-0.42, 1.15, "#8A6A48"), (0.36, 0.55, "#5E6E86"), (0.5, 1.3, "#7A7468"))):
            box(f"{name}_patch{k}", (0.44, 0.05, 0.4), (px, -0.45, pz), None, torso, 0.02, mat(pc, rough=0.95), rot=(0, 0.2 * (k - 1), 0))
        box(name + "_patchl", (0.4, 0.05, 0.36), (0.0, -0.42, -0.6), None, legs["L"], 0.02, mat("#6B5A45", rough=0.95))
    if "chain" in extras:
        gm = mat("#FFC93B", rough=0.2, metal=0.9)
        box(name + "_chain", (0.9, 0.06, 0.1), (0, -0.46, 1.42), None, torso, 0.03, gm)
        for sx in (-0.36, 0.36): box(name + "_chainv", (0.1, 0.06, 0.4), (sx * 0.8, -0.46, 1.26), None, torso, 0.03, gm, rot=(0, -sx * 0.9, 0))
        sphere(name + "_medal", 0.2, (0, -0.5, 1.02), "#FFC93B", torso, scale=(1, 0.5, 1))
    if "tie" in extras:
        box(name + "_tiek", (0.22, 0.06, 0.2), (0, -0.46, 1.5), None, torso, 0.03, mat("#C0392B", rough=0.6))
        box(name + "_tie", (0.26, 0.06, 0.8), (0, -0.46, 1.02), None, torso, 0.04, mat("#C0392B", rough=0.6))
        box(name + "_lapel", (1.1, 0.04, 0.5), (0, -0.44, 1.42), None, torso, 0.02, mat("#FFFFFF", rough=0.7))
    if "scarf" in extras:
        sc_m = mat(hat, rough=0.9)
        box(name + "_scarf", (W + 0.02, D + 0.02, 0.34), (0, 0, 0.02), None, neck, 0.14, sc_m)
        box(name + "_scarfe", (0.42, 0.16, 0.9), (0.38, -0.5, 1.2), None, torso, 0.06, sc_m)
    if "backpack" in extras:
        box(name + "_pack", (1.25, 0.46, 1.25), (0, 0.66, 0.9), None, torso, 0.14, mat(hat, rough=0.8))
        box(name + "_packp", (0.8, 0.14, 0.5), (0, 0.92, 0.65), None, torso, 0.06, mat(shade(hat, 0.75), rough=0.8))
        for sx in (-0.5, 0.5): box(name + f"_strap{sx}", (0.2, 0.9, 0.12), (sx, 0.0, 1.7), None, torso, 0.04, mat(shade(hat, 0.75), rough=0.8))
    if "baby" in extras:      # babies: nappy over the trousers, a dummy on the mouth, a single curl; the head is enlarged below
        box(name + "_nappy", (1.8, 0.96, 0.62), (0, 0, 0.02), None, torso, 0.18, mat("#FFFFFF", rough=0.85))
        box(name + "_nappyt", (0.5, 0.06, 0.22), (0, -0.48, 0.16), None, torso, 0.04, mat("#9FD8F7", rough=0.6))
        cyl(name + "_dummy", 0.24, 0.07, (0, FACE_Y - 0.05, 0.42), mat("#FF9EC4", rough=0.35), neck, rot=(math.pi / 2, 0, 0), n=14)
        sphere(name + "_dummyk", 0.1, (0, FACE_Y - 0.13, 0.42), mat("#FF9EC4", rough=0.35), neck)
        sphere(name + "_curl", 0.16, (0.1, -0.1, 1.42), mat(hair, rough=0.8), neck, scale=(1.0, 0.7, 1.3))
    face_y = FACE_Y
    if robot:
        box(name + "_screen", (1.24, 0.06, 1.02), (0, -D / 2 - 0.01, 0.66), None, neck, 0.04, mat("#BFF3FF", rough=0.2, emit=1.3)); face_y = -D / 2 - 0.05
        box(name + "_ant", (0.08, 0.08, 0.6), (0, 0, 1.6), "#8E95A3", neck); sphere(name + "_antb", 0.16, (0, 0, 1.95), mat("#FF4D4D", emit=3.0), neck)
        for sx in (-1, 1):
            cyl(name + f"_ear{sx}", 0.24, 0.16, (sx * (W / 2 + 0.06), 0, 0.7), mat("#8E95A3", rough=0.3, metal=0.8), neck, rot=(0, math.pi / 2, 0), n=12)
            cyl(name + f"_bolt{sx}", 0.2, 0.1, (sx * 0.5, -0.45, 1.35), mat("#FFD43B", emit=0.8), torso, rot=(math.pi / 2, 0, 0), n=10)
        box(name + "_panel", (0.9, 0.06, 0.5), (0, -0.44, 0.7), None, torso, 0.03, mat("#23232C", rough=0.3))
        for k in range(3): box(name + f"_led{k}", (0.16, 0.08, 0.16), (-0.28 + k * 0.28, -0.46, 0.7), None, torso, 0.03, mat(("#7CE38B", "#FFD43B", "#FF6B6B")[k], emit=2.0))
    if "fat" in extras and not robot:      # guionista 17-dic (seesaw): a big round belly in the shirt colour + a belt that follows it
        sphere(name + "_belly", 0.78, (0, -0.3, 0.7), shirt_m, torso, scale=(1.0, 0.62, 0.92))
        box(name + "_bbelt", (1.3, 0.2, 0.16), (0, -0.62, 0.1), None, torso, 0.05, pants_m)
    sx_, sy_ = BODY_SCALE.get(next((e for e in ("fat", "slim", "thin") if e in extras), ""), (1.0, 1.0))
    root.scale = (size * sx_, size * sy_, size)
    if "fat" in extras: neck.scale = (0.8, 0.84, 1.0)      # the body gets wide, the head only a little (it stays readable)
    if "baby" in extras: neck.scale = (1.4, 1.4, 1.4)      # big head on a tiny body reads as "baby" (Disney Research IDC'16)
    rig = dict(face_y=face_y, root=root, hips=hips, torso=torso, neck=neck, size=size, armL=arms["L"], armR=arms["R"], legL=legs["L"], legR=legs["R"], footL=legs["footL"], footR=legs["footR"],
               faces={}, handL=arms["handL"], handR=arms["handR"], name=name, expr=expr)
    face_plane(rig, expr).hide_render = False
    return rig


def face_plane(rig, face_name):
    """Get (or lazily create, hidden) the face decal `face_name` (e.g. 'happy', 'happy_blink', 'happy_talk')."""
    import textures as T
    if face_name not in rig["faces"]:
        p = os.path.join(T.OUT, f"face_{face_name}.png")
        if not os.path.exists(p): T.save(T.face_variant(face_name), f"face_{face_name}")
        f = plane(f"{rig['name']}_face_{face_name}", 1.2, 1.2, (0, rig.get("face_y", FACE_Y), 0.64), decal_mat(os.path.abspath(p)), rig["neck"])
        f.hide_render = True; f.hide_viewport = True
        rig["faces"][face_name] = f
    return rig["faces"][face_name]


def key_faces(rig, track, f0, f1):
    """track: {frame: face_name}. Keys visibility so exactly one face shows at any frame."""
    names = sorted(set(track.values()))
    planes = {n: face_plane(rig, n) for n in names}
    cur = None
    for f in sorted(track):
        if track[f] == cur: continue
        cur = track[f]
        for n, p in planes.items():
            p.hide_render = (n != cur); p.hide_viewport = p.hide_render
            p.keyframe_insert("hide_render", frame=f); p.keyframe_insert("hide_viewport", frame=f)
    for n, p in rig["faces"].items():
        if n not in planes: p.hide_render = True; p.hide_viewport = True


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear(); _imgs.clear(); _meshes.clear()
    return bpy.context.scene


# ---------------------------------------------------------------- hand / head props
PROP_KINDS = ("phone", "book", "trophy", "pizza", "coffee", "money", "gift", "ball", "burger", "crown", "sunglasses", "headphones",
              "balloon", "icecream", "microphone", "sign", "bag", "controller", "flower", "umbrella", "flashlight", "broom",
              "rock", "cat", "dog", "cake", "letter", "box", "candycane", "basket", "fish", "sardine", "bigfish", "shark", "rod",
              "potato", "apple", "cookie", "bread", "sushi", "file", "chalk", "shovel", "pebble", "snowball")
HEAD_PROPS = ("crown", "sunglasses", "headphones")


def prop_n(kind, rig, n, side="R"):
    """n copies of a hand prop, fanned out so every one can be counted (the line says "three cookies": three are visible)."""
    out = []
    for k in range(max(1, min(6, int(n)))):
        r = prop(kind, rig, side)
        if r is None: break
        if k:
            col, row = (k + 1) // 2 * (1 if k % 2 else -1), 0
            r.location.x += 0.34 * col; r.location.z += 0.22 * abs(col) + 0.0 * row; r.location.y -= 0.05 * k
        out.append(r)
    return out[0] if out else None


def prop(kind, rig, side="R"):
    """Attach a prop to the character's right hand (side="L": left hand) or head. Returns root empty (None if unknown)."""
    h = rig["hand" + side]; n = rig["neck"]
    gold = mat("#FFC93B", rough=0.25, metal=0.9)
    if kind == "phone":
        r = empty("phone", (0, -0.1, -0.1), h); r.rotation_euler.x = 0.6
        box("ph", (0.5, 0.08, 0.95), (0, 0, 0), "#1E1E2A", r, 0.04)
        box("scr", (0.42, 0.02, 0.82), (0, -0.05, 0), None, r, material=mat("#9FE3FF", emit=1.6))
    elif kind == "book":
        r = empty("book", (0, -0.2, 0), h)
        box("cover", (0.9, 0.25, 1.2), (0, 0, 0), "#E8553A", r, 0.03); box("pages", (0.8, 0.2, 1.1), (0.06, 0, 0), "#FFFFFF", r)
    elif kind == "trophy":
        r = empty("trophy", (0, -0.25, 0.1), h)
        cyl("cup", 0.25, 0.8, (0, 0, 0.75), gold, r, r2=0.6)
        for sx in (-1, 1): box("ear", (0.14, 0.1, 0.4), (sx * 0.62, 0, 0.82), None, r, 0.04, gold)
        box("stem", (0.15, 0.15, 0.4), (0, 0, 0.2), None, r, 0, gold); box("base", (0.6, 0.6, 0.2), (0, 0, 0), "#8A5A33", r, 0.03)
    elif kind == "pizza":
        r = empty("pizza", (0, -0.3, 0.1), h); r.rotation_euler.x = -0.4
        cyl("slice", 0.6, 0.1, (0, 0, 0), "#F5C04A", r, n=3, rot=(math.pi / 2, 0, 0))
        for k in range(3): box("pep", (0.14, 0.05, 0.14), (-0.15 + k * 0.15, -0.06, 0.1 - k * 0.12), "#C8323C", r)
    elif kind == "coffee":
        r = empty("coffee", (0, -0.2, 0.05), h)
        cyl("cup", 0.22, 0.6, (0, 0, 0.2), "#FFFFFF", r, r2=0.27)
        cyl("lid", 0.29, 0.1, (0, 0, 0.53), "#8A5A33", r); box("sleeve", (0.5, 0.5, 0.22), (0, 0, 0.2), "#C8935A", r, 0.1)
    elif kind == "money":
        r = empty("money", (0, -0.2, 0.05), h)
        for k in range(4): box("bill", (0.9, 0.45, 0.05), (0, 0, k * 0.06), "#3BB273", r)
        box("band", (0.2, 0.47, 0.3), (0, 0, 0.1), "#FFFFFF", r)
    elif kind == "gift":
        r = empty("gift", (0, -0.35, 0.1), h)
        box("box", (0.8, 0.8, 0.8), (0, 0, 0.2), "#E8553A", r, 0.04); box("rib", (0.82, 0.18, 0.82), (0, 0, 0.2), "#FFD43B", r)
        box("rib2", (0.18, 0.82, 0.82), (0, 0, 0.2), "#FFD43B", r)
        for sx in (-1, 1): box("bow", (0.3, 0.16, 0.22), (sx * 0.17, 0, 0.7), "#FFD43B", r, 0.06)
    elif kind == "ball":
        r = empty("ball", (0, -0.35, 0.1), h)
        sphere("ball", 0.45, (0, 0, 0.1), "#E0912F", r)
        box("stripe", (0.92, 0.92, 0.05), (0, 0, 0.1), "#1E1E2A", r)
    elif kind == "burger":
        r = empty("burger", (0, -0.3, 0.1), h)
        for z, hh, col in ((0, 0.15, "#E0A85A"), (0.14, 0.12, "#6B3A1E"), (0.22, 0.05, "#FFD43B"), (0.27, 0.05, "#3BB273"), (0.37, 0.2, "#E0A85A")):
            box("l", (0.75, 0.75, hh), (0, 0, z), col, r, 0.05)
    elif kind == "crown":
        r = empty("crown", (0, 0, 1.52), n)
        box("band", (1.3, 1.2, 0.32), (0, 0, 0), None, r, 0.04, gold)
        for sx in (-0.48, 0, 0.48):
            box("tip", (0.24, 0.24, 0.36), (sx, -0.48, 0.3), None, r, 0.03, gold); box("tipb", (0.24, 0.24, 0.36), (sx, 0.48, 0.3), None, r, 0.03, gold)
        box("gem", (0.2, 0.06, 0.2), (0, -0.62, 0.0), None, r, 0.03, mat("#E8553A", rough=0.2, emit=0.4))
    elif kind == "sunglasses":
        r = empty("shades", (0, FACE_Y - 0.03, 0.74), n)
        for sx in (-0.33, 0.33): box("lens", (0.48, 0.06, 0.3), (sx, 0, 0), None, r, 0.05, mat("#111118", rough=0.15))
        box("bridge", (0.22, 0.05, 0.07), (0, 0, 0.06), "#111118", r)
        for sx in (-1, 1): box("temple", (0.05, 0.6, 0.06), (sx * 0.58, 0.3, 0.06), "#111118", r)
    elif kind == "headphones":
        r = empty("phones", (0, 0, 0.7), n)
        box("band", (1.66, 0.25, 0.2), (0, 0, 0.78), "#1E1E2A", r, 0.06)
        for sx in (-0.8, 0.8): box("cup", (0.3, 0.62, 0.62), (sx, 0, 0.05), "#E8553A", r, 0.1)
    elif kind == "balloon":
        r = empty("balloon", (0.25, -0.3, 0.0), h)
        box("string", (0.03, 0.03, 3.6), (0, 0, 1.8), "#FFFFFF", r)
        sphere("b", 0.6, (0, 0, 4.2), mat("#E8553A", rough=0.25), r, scale=(1, 1, 1.2))
    elif kind == "icecream":
        r = empty("icecream", (0, -0.25, 0.1), h)
        cyl("cone", 0.24, 0.6, (0, 0, 0.15), "#E0A85A", r, r2=0.0, rot=(math.pi, 0, 0))
        sphere("s1", 0.3, (0, 0, 0.6), "#F4A7C0", r); sphere("s2", 0.24, (0, 0, 0.95), "#FFF1C1", r)
    elif kind == "microphone":
        r = empty("mic", (0, -0.2, 0.1), h)
        cyl("handle", 0.1, 0.7, (0, 0, 0.3), "#2E2E3A", r); sphere("head", 0.22, (0, 0, 0.75), mat("#B8BCC6", rough=0.3, metal=0.8), r)
    elif kind == "sign":
        r = empty("sign", (0, -0.2, 0.1), h)
        box("stick", (0.1, 0.1, 1.8), (0, 0, 0.9), "#8A5A33", r)
        box("board", (1.6, 0.08, 1.1), (0, 0, 2.1), "#FFFFFF", r, 0.03); box("mark", (1.0, 0.1, 0.16), (0, 0, 2.25), "#E8553A", r)
        box("mark2", (0.7, 0.1, 0.16), (-0.15, 0, 1.95), "#2E2E3A", r)
    elif kind == "bag":
        r = empty("bag", (0, -0.1, 0.0), h)
        box("bag", (0.9, 0.5, 1.0), (0, 0, -0.75), "#F4A7C0", r, 0.05); box("handle", (0.5, 0.06, 0.3), (0, 0, -0.15), "#FFFFFF", r)
    elif kind == "controller":
        r = empty("pad", (-0.5, -0.35, 0.15), h)
        box("pad", (1.0, 0.3, 0.5), (0, 0, 0), "#2E2E3A", r, 0.12)
        for sx, c in ((-0.28, "#E8553A"), (0.28, "#3A6FE8")): box("btn", (0.16, 0.08, 0.16), (sx, -0.16, 0.05), c, r, 0.04)
    elif kind == "flower":
        r = empty("flower", (0, -0.2, 0.1), h)
        box("stem", (0.07, 0.07, 0.9), (0, 0, 0.45), "#3BB273", r); sphere("c", 0.16, (0, 0, 1.0), "#FFD43B", r)
        for k in range(5):
            a = k * 1.2566; sphere("p", 0.17, (0.26 * math.cos(a), 0, 1.0 + 0.26 * math.sin(a)), "#FF6B8A", r)
    elif kind == "umbrella":
        r = empty("umbrella", (0, -0.2, 0.1), h)
        box("stick", (0.08, 0.08, 2.6), (0, 0, 1.3), "#2E2E3A", r)
        cyl("top", 1.7, 0.7, (0, 0, 2.7), "#3A6FE8", r, r2=0.0, n=8)
    elif kind == "flashlight":
        r = empty("torch", (0, -0.35, 0.05), h); r.rotation_euler.x = math.pi / 2
        cyl("body", 0.14, 0.7, (0, 0, 0.2), "#2E2E3A", r); cyl("head", 0.14, 0.25, (0, 0, 0.65), "#B8BCC6", r, r2=0.24)
        cyl("glow", 0.2, 0.03, (0, 0, 0.79), mat("#FFF5C8", emit=6.0), r)
    elif kind == "chalk":      # double_road.json (Dot): a fat stick of pavement chalk, tip worn flat, a dusting of white on the hand
        r = empty("chalk", (0, -0.28, 0.12), h); r.rotation_euler.x = -0.35
        wm = mat("#F7F7F2", rough=0.95)
        cyl("stick", 0.15, 0.85, (0, 0, 0.3), wm, r); cyl("tip", 0.15, 0.12, (0, 0, 0.78), wm, r, r2=0.11)
        for k in range(5): sphere("dust", 0.06, (0.18 * math.cos(k * 1.3), -0.12, -0.05 + 0.08 * math.sin(k * 1.3)), wm, r)
    elif kind == "shovel":     # double_road (square zero): long wooden shaft, D-grip, steel blade; tilted so the blade is down in front
        r = empty("shovel", (0.05, -0.2, 0.0), h)
        t = empty("shovel_tilt", (0, 0, 0), r); t.rotation_euler.x = -0.55
        steel = mat("#8F949C", rough=0.4, metal=0.85)
        box("shaft", (0.17, 0.17, 2.3), (0, 0, -0.85), "#B07A3A", t, 0.03); box("grip", (0.5, 0.14, 0.14), (0, 0, 0.34), "#6B3A1E", t, 0.03)
        box("neck", (0.22, 0.14, 0.3), (0, 0, -2.1), None, t, 0.02, steel); box("blade", (0.95, 0.09, 1.0), (0, -0.02, -2.7), None, t, 0.08, steel)
        box("dirt", (0.75, 0.24, 0.3), (0, -0.12, -2.95), "#5A4030", t, 0.08)
        for k in range(3): box("coin", (0.2, 0.2, 0.05), (-0.22 + 0.22 * k, -0.24, -2.82 + 0.05 * k), None, t, 0.02, gold)     # square zero digs coins
    elif kind == "broom":
        r = empty("broom", (0, -0.3, 0.1), h)
        box("stick", (0.1, 0.1, 2.7), (0, 0, 0.1), "#C8935A", r); box("head", (0.9, 0.3, 0.45), (0, 0, -1.12), "#E0B43A", r, 0.05)
    elif kind == "sushi":      # the rich floor's dinner: rice, salmon and a flake of gold on top
        r = empty("sushi", (0, -0.35, 0.1), h)
        box("rice", (0.62, 0.4, 0.3), (0, 0, 0.15), None, r, 0.1, mat("#FAFAF5", rough=0.9)); box("fish", (0.66, 0.42, 0.14), (0, 0, 0.36), None, r, 0.06, mat("#FF8C69", rough=0.4))
        box("gold", (0.3, 0.26, 0.05), (0, 0, 0.45), None, r, 0.02, mat("#FFC93B", rough=0.2, metal=0.9)); box("nori", (0.16, 0.44, 0.34), (0, 0, 0.18), None, r, 0.02, mat("#1F2A1F", rough=0.8))
        r.scale = (1.3, 1.3, 1.3)
    elif kind in ("potato", "apple", "cookie", "bread"):      # plain food that stories count ("three potatoes", "half a cookie")
        r = empty(kind, (0, -0.35, 0.1), h)
        if kind == "potato":
            sphere("potato", 0.34, (0, 0, 0.12), mat("#B98B4E", rough=0.95), r, scale=(1.3, 0.9, 0.85))
            for px, pz in ((-0.2, 0.2), (0.16, 0.05), (0.05, 0.28)): sphere("eye", 0.05, (px, -0.27, pz), mat("#7A5A30", rough=0.95), r)
        elif kind == "apple":
            sphere("apple", 0.34, (0, 0, 0.14), mat("#D8342B", rough=0.35), r, scale=(1, 1, 0.92)); box("stem", (0.05, 0.05, 0.18), (0, 0, 0.5), "#5A3A1E", r)
            box("leaf", (0.2, 0.04, 0.1), (0.12, 0, 0.52), "#3BB273", r, 0.02)
        elif kind == "cookie":
            cyl("cookie", 0.36, 0.1, (0, 0, 0.12), mat("#C98E4B", rough=0.9), r, rot=(math.pi / 2, 0, 0))
            for px, pz in ((-0.15, 0.2), (0.14, 0.24), (0.02, 0.02), (-0.12, -0.02), (0.18, 0.06)): sphere("chip", 0.055, (px, -0.06, pz + 0.0), mat("#4A2E1A", rough=0.8), r)
        else:
            box("loaf", (0.9, 0.42, 0.4), (0, 0, 0.2), None, r, 0.16, mat("#D9A45B", rough=0.9))
            for k in (-0.25, 0.0, 0.25): box("cut", (0.05, 0.44, 0.08), (k, 0, 0.4), None, r, 0.02, mat("#B07A3A", rough=0.9), rot=(0, 0.3, 0))
    elif kind == "rock":     # pet rock: grey boulder with googly eyes (the "pet rock" / object-as-pet stories)
        r = empty("rock", (0, -0.35, 0.1), h)
        sphere("stone", 0.42, (0, 0, 0.12), mat("#8E8C88", rough=0.9), r, scale=(1.15, 0.9, 0.8))
        for sx in (-0.15, 0.15):
            sphere("eyew", 0.11, (sx, -0.33, 0.24), "#FFFFFF", r); sphere("eyep", 0.05, (sx + 0.02, -0.42, 0.22), "#111118", r)
    elif kind == "pebble":   # a plain throwing stone (no eyes): "she threw a pebble over the gate"
        r = empty("pebble", (0, -0.3, 0.1), h)
        sphere("stone", 0.24, (0, 0, 0.1), mat("#9A968F", rough=0.85), r, scale=(1.2, 0.95, 0.8))
        sphere("chip", 0.1, (0.12, -0.12, 0.2), mat("#B8B3AA", rough=0.8), r)
    elif kind == "snowball":
        r = empty("snowball", (0, -0.3, 0.1), h)
        sphere("snow", 0.27, (0, 0, 0.1), mat("#F6F8FB", rough=0.95), r)
        for k, (px, pz) in enumerate(((0.16, 0.24), (-0.18, 0.04), (0.05, -0.1))): sphere(f"clump{k}", 0.09, (px, -0.15, pz), mat("#E6EDF5", rough=1.0), r)
    elif kind in ("cat", "dog"):   # small blocky pet held against the chest, facing the camera
        fur, ear = ("#F2A65A", "#E07B39") if kind == "cat" else ("#C8935A", "#6B3A1E")
        r = empty(kind, (0, -0.45, 0.05), h)
        box("body", (0.75, 0.55, 0.55), (0, 0, 0), fur, r, 0.08)
        box("head", (0.6, 0.55, 0.52), (0, -0.2, 0.5), fur, r, 0.08)
        for sx in (-0.17, 0.17):
            box("eye", (0.08, 0.03, 0.12), (sx, -0.48, 0.56), "#111118", r, 0.02)
            if kind == "cat": box("ear", (0.16, 0.1, 0.2), (sx * 1.3, -0.2, 0.84), ear, r, 0.03)
            else: box("ear", (0.14, 0.14, 0.32), (sx * 2.0, -0.2, 0.56), ear, r, 0.04)
        box("nose", (0.1, 0.04, 0.07), (0, -0.49, 0.45), "#F4A7C0" if kind == "cat" else "#111118", r, 0.02)
        if kind == "dog": box("snout", (0.3, 0.14, 0.2), (0, -0.5, 0.4), "#E8C9A0", r, 0.05)
        box("tail", (0.1, 0.1, 0.5), (0.4, 0.15, 0.25), ear, r, 0.04)
    elif kind == "cake":
        r = empty("cake", (0, -0.4, 0.1), h)
        cyl("plate", 0.55, 0.05, (0, 0, -0.03), "#FFFFFF", r)
        cyl("base", 0.45, 0.4, (0, 0, 0.2), "#F4A7C0", r); cyl("icing", 0.47, 0.1, (0, 0, 0.42), "#FFF1C1", r)
        cyl("candle", 0.04, 0.3, (0, 0, 0.62), "#3A6FE8", r); sphere("flame", 0.06, (0, 0, 0.82), mat("#FFC93B", emit=5.0), r)
    elif kind == "letter":   # envelope / letter to Santa
        r = empty("letter", (0, -0.2, 0.15), h)
        box("env", (0.95, 0.04, 0.62), (0, 0, 0), "#FFF6E0", r, 0.01)
        box("flap", (0.6, 0.05, 0.05), (0, -0.02, 0.12), "#E0C9A0", r); box("stamp", (0.16, 0.05, 0.2), (0.33, -0.02, 0.17), "#E8553A", r)
    elif kind == "box":      # cardboard package
        r = empty("box", (0, -0.4, 0.1), h)
        box("carton", (0.95, 0.8, 0.75), (0, 0, 0.2), "#C8935A", r, 0.02); box("tape", (0.97, 0.2, 0.77), (0, 0, 0.2), "#E0B43A", r)
    elif kind == "file":     # a metal file with a wooden handle (sun_hand: grandpa files the teeth of the February gear)
        r = empty("file", (0, -0.2, 0.05), h); r.rotation_euler.x = -0.25
        box("grip", (0.2, 0.2, 0.55), (0, 0, 0), "#8A5A33", r, 0.04); box("ferrule", (0.22, 0.22, 0.08), (0, 0, 0.31), "#C9A646", r, 0.01)
        box("blade", (0.22, 0.07, 1.05), (0, 0, 0.86), None, r, 0.01, mat("#9EA3AB", rough=0.45, metal=0.8))
        for k in range(7): box("cut", (0.23, 0.08, 0.025), (0, 0, 0.45 + k * 0.13), "#6E737B", r, 0)
    elif kind == "candycane":
        r = empty("cane", (0, -0.2, 0.1), h)
        for k in range(6): box("seg", (0.13, 0.13, 0.25), (0, 0, k * 0.24), "#E8553A" if k % 2 else "#FFFFFF", r, 0.03)
        box("hook", (0.4, 0.13, 0.13), (0.14, 0, 1.43), "#E8553A", r, 0.04); box("tip", (0.13, 0.13, 0.25), (0.3, 0, 1.3), "#FFFFFF", r, 0.03)
    elif kind == "basket":
        r = empty("basket", (0, -0.35, -0.1), h)
        box("tub", (1.0, 0.7, 0.55), (0, 0, -0.5), "#B5813F", r, 0.06); box("rim", (1.04, 0.74, 0.08), (0, 0, -0.22), "#8A5A33", r, 0.03)
        box("handle", (0.08, 0.08, 0.6), (0, 0, 0.0), "#8A5A33", r)
        for k, c in enumerate(("#E8553A", "#3BB273", "#FFD43B")): sphere("goodie", 0.16, (-0.28 + k * 0.28, 0, -0.14), c, r)
    elif kind == "fish":
        r = empty("fish", (0, -0.3, 0.1), h)
        sphere("body", 0.3, (0, 0, 0.1), "#5AB0E8", r, scale=(1.7, 0.6, 0.9))
        box("tailf", (0.06, 0.32, 0.36), (0.58, 0, 0.1), "#3A6FE8", r, 0.03); sphere("eye", 0.05, (-0.32, -0.17, 0.18), "#111118", r)
    elif kind in ("sardine", "bigfish", "shark"):      # the same fish at three story sizes: tiny / as big as a kid / a monster
        k = {"sardine": 0.7, "bigfish": 3.0, "shark": 5.2}[kind]; col = "#8FA3B8" if kind != "bigfish" else "#F08A3C"
        r = empty(kind, (0, -0.3, 0.1), h) if kind == "sardine" else empty(kind, (0.1 * k, 0.0, 4.55 + 0.27 * k), rig["root"])      # big ones are carried over the head (use with cheer), never in front of the face
        sphere("body", 0.3, (0, 0, 0.1), col, r, scale=(1.7, 0.6, 0.9)); sphere("belly", 0.26, (0, 0, 0.03), "#F2F4F6", r, scale=(1.6, 0.56, 0.8))
        box("tailf", (0.06, 0.32, 0.36), (0.58, 0, 0.1), "#5E7186" if kind != "bigfish" else "#C8601E", r, 0.03); sphere("eye", 0.05, (-0.32, -0.17, 0.18), "#111118", r)
        if kind == "shark":
            box("fin", (0.26, 0.05, 0.3), (0.02, 0, 0.42), "#5E7186", r, 0.03, rot=(0, -0.5, 0)); box("teeth", (0.2, 0.3, 0.04), (-0.42, 0, 0.0), "#FFFFFF", r)
        r.scale = (k, k, k)
    elif kind == "rod":
        r = empty("rod", (0, -0.25, 0.0), h)
        box("pole", (0.07, 0.07, 3.0), (0, 0, 1.2), "#8A5A33", r, 0.02); box("reel", (0.16, 0.2, 0.16), (0, -0.1, 0.25), "#3A3A48", r, 0.04)
        box("line", (0.02, 0.02, 1.9), (0, -0.02, 1.75), "#F2F4F6", r); sphere("float", 0.11, (0, -0.02, 0.8), "#E8553A", r)
    else:
        return None
    if kind in ("rock", "cat", "dog"): r.scale = (1.25, 1.25, 1.25)     # story "pets" must read at a glance on a phone
    if kind not in HEAD_PROPS:   # hand props stay upright whatever the arm does (raised trophy, swinging bag...)
        c = r.constraints.new("COPY_ROTATION"); c.target = rig["root"]
    return r
