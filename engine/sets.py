"""Cubeville set library. Each set builds geometry + lighting and returns anchor points.

Coordinate convention: the camera usually looks toward +Y. The hero stands near (0, 0, 0)
facing -Y (towards camera). Crowd positions are behind/around the hero.
"""
import bpy, math, random
from build import box, empty, house, tree, mat, hexcol, plane

# ---------------------------------------------------------------- lighting / sky

LIGHTING = {
    #          sky bottom   sky top     sun color          sun energy  sun rot (x, z)   world strength
    "day":    ("#DCEFFC", "#6FB2EE", (1.0, 0.96, 0.9), 3.4, (0.85, -0.6), 1.0),
    "sunset": ("#F9C99B", "#7C9FD6", (1.0, 0.8, 0.6), 3.0, (1.2, -0.9), 0.9),
    "night":  ("#2B3F78", "#0B1633", (0.7, 0.8, 1.0), 0.7, (0.9, 0.5), 0.35),
    "indoor": ("#F4E9DA", "#F4E9DA", (1.0, 0.93, 0.82), 2.2, (0.7, -0.4), 0.7),
}


def lighting(sc, kind="day"):
    bottom, top, scol, energy, (rx, rz), strength = LIGHTING[kind]
    w = bpy.data.worlds.new("world"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = hexcol(bottom)
    ramp.color_ramp.elements[1].position = 0.4; ramp.color_ramp.elements[1].color = hexcol(top)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"]); bg.inputs[1].default_value = strength
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
    sun.rotation_euler = (rx, 0.1, rz); sun.data.energy = energy; sun.data.angle = 0.35; sun.data.color = scol
    return sun


def point_light(loc, color="#FFD8A0", energy=300, radius=0.6):
    l = bpy.data.objects.new("pl", bpy.data.lights.new("pl", "POINT")); bpy.context.scene.collection.objects.link(l)
    l.location = loc; l.data.energy = energy; l.data.color = hexcol(color)[:3]; l.data.shadow_soft_size = radius
    return l


def area_light(loc, size=6, energy=600, color="#FFF1DD", rot=(0, 0, 0)):
    l = bpy.data.objects.new("al", bpy.data.lights.new("al", "AREA")); bpy.context.scene.collection.objects.link(l)
    l.location = loc; l.rotation_euler = rot; l.data.size = size; l.data.energy = energy
    l.data.color = hexcol(color)[:3]
    return l


def emissive(h, strength=4.0):
    key = f"emit:{h}:{strength}"
    m = bpy.data.materials.get(key)
    if m: return m
    m = bpy.data.materials.new(key); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol(h)
    b.inputs["Emission Color"].default_value = hexcol(h); b.inputs["Emission Strength"].default_value = strength
    return m


# ---------------------------------------------------------------- shared props

def lamp_post(loc, night=False):
    r = empty("lamp", loc)
    box("pole", (0.25, 0.25, 5), (0, 0, 2.5), "#3A3F4A", r)
    box("arm", (0.9, 0.2, 0.2), (0.35, 0, 5), "#3A3F4A", r)
    box("bulb", (0.6, 0.6, 0.35), (0.7, 0, 4.8), "#FFE9A8", r, material=emissive("#FFE9A8", 6 if night else 1.5))
    if night: point_light((loc[0] + 0.7, loc[1], 4.4), energy=500)
    return r


def fence(x0, x1, y, color="#FFFFFF"):
    for i, x in enumerate(range(int(x0), int(x1), 1)):
        box("picket", (0.25, 0.15, 1.2), (x, y, 0.6), color)
    box("rail", (x1 - x0, 0.12, 0.18), ((x0 + x1) / 2, y, 0.85), color)


def balloon(loc, color):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, location=loc)
    b = bpy.context.active_object; b.scale.z = 1.2; b.data.materials.append(mat(color))
    bpy.ops.object.shade_smooth()
    box("string", (0.03, 0.03, 1.6), (loc[0], loc[1], loc[2] - 1.4), "#FFFFFF")
    return b


def bunting(x0, x1, y, z, sag=0.6, n=16):
    cols = ["#E8553A", "#FFD43B", "#3A6FE8", "#3BB273", "#8E5AC8", "#FF8C3A"]
    for k in range(n):
        t = k / (n - 1); x = x0 + (x1 - x0) * t
        box("flag", (0.75, 0.05, 0.85), (x, y, z - sag * math.sin(t * math.pi)), cols[k % 6])
    box("rope", (x1 - x0, 0.03, 0.03), ((x0 + x1) / 2, y, z + 0.4 - sag * 0.6), "#FFFFFF")


def desk(loc, rot=0):
    r = empty("desk", loc); r.rotation_euler.z = rot
    box("top", (2.2, 1.3, 0.2), (0, 0, 1.9), "#C8935A", r, 0.04)
    for sx in (-0.95, 0.95):
        for sy in (-0.5, 0.5):
            box("leg", (0.15, 0.15, 1.8), (sx, sy, 0.9), "#8A5A33", r)
    return r


def laptop(loc, rot=0):
    r = empty("laptop", loc); r.rotation_euler.z = rot
    box("base", (1.3, 0.9, 0.06), (0, 0, 0), "#B8BCC6", r, 0.02)
    scr = empty("scr", (0, 0.42, 0.03), r); scr.rotation_euler.x = -0.35
    box("lid", (1.3, 0.05, 0.85), (0, 0, 0.42), "#B8BCC6", scr, 0.02)
    return r


def chair(loc, rot=0, color="#3A6FE8"):
    r = empty("chair", loc); r.rotation_euler.z = rot
    box("seat", (1.3, 1.2, 0.2), (0, 0, 1.35), color, r, 0.05)
    box("back", (1.3, 0.2, 1.3), (0, 0.55, 2.0), color, r, 0.05)
    for sx in (-0.5, 0.5):
        for sy in (-0.45, 0.45):
            box("leg", (0.12, 0.12, 1.3), (sx, sy, 0.65), "#555555", r)
    return r


def crowd_grid(cx, cy, cols, rows, dx=2.6, dy=2.6, jitter=0.4, seed=0, z_step=0.0):
    rnd = random.Random(seed); pts = []
    for r in range(rows):
        for c in range(cols):
            x = cx + (c - (cols - 1) / 2) * dx + rnd.uniform(-jitter, jitter) + (dx / 2 if r % 2 else 0)
            pts.append((x, cy + r * dy + rnd.uniform(-jitter, jitter), r * z_step))
    return pts


# ---------------------------------------------------------------- sets

def set_street(sc, time="day", seed=0):
    rnd = random.Random(seed)
    lighting(sc, "night" if time == "night" else time)
    box("ground", (300, 300, 0.1), (0, 0, -0.05), "#86CC74")
    box("road", (300, 7, 0.06), (0, 8, 0.0), "#5D6168")
    for x in range(-60, 61, 6):
        box("stripe", (2.5, 0.35, 0.02), (x, 8, 0.04), "#F2F2F2")
    box("walk_near", (300, 3, 0.2), (0, 3.2, 0.05), "#CFCAC2")
    box("walk_far", (300, 3, 0.2), (0, 13, 0.05), "#CFCAC2")
    walls = ["#F4E3C1", "#CFE8F7", "#F7D6E0", "#D9F2D0", "#FFE7A8", "#E5D9F7"]
    roofs = ["#C8553D", "#3A6FE8", "#8E5AC8", "#3BB273", "#E0912F", "#4A4E69"]
    for i, x in enumerate(range(-28, 29, 8)):
        house((x, 19, 0), w=rnd.uniform(5, 6.5), d=5, h=rnd.uniform(3.8, 5.2), wall=walls[(i + seed) % 6], roof=roofs[(i * 2 + seed) % 6])
    for x in range(-30, 31, 10):
        tree((x + 4, 15.5, 0), rnd.uniform(0.9, 1.25))
        lamp_post((x + 5, 14.2, 0), night=(time == "night"))
    for x in (-14, 14):
        house((x, -14, 0), w=6, d=5, h=4.5, wall=walls[seed % 6], roof=roofs[seed % 6], rot=math.pi)
    return dict(hero=(0, 3.0, 0.15), crowd=crowd_grid(0, 6.5, 5, 2, seed=seed), wide_target=(0, 8, 2))


def set_bleachers(sc, time="sunset", seed=0):
    lighting(sc, time)
    box("ground", (300, 300, 0.1), (0, 0, -0.05), "#7EC66F")
    for st in range(4):
        box("bleach", (34, 2.4, 1.2 * (st + 1)), (0, 5 + st * 2.4, 0.6 * (st + 1)), "#A39A90", None, 0.05)
        box("bleach_edge", (34, 0.15, 0.12), (0, 3.85 + st * 2.4, 1.2 * (st + 1) + 0.02), "#D8D2CA")
    house((-8, 22, 0), w=8, d=6, h=5, wall="#2E4C9A", roof="#1E2E5A"); house((8, 24, 0), w=7, d=6, h=4.6)
    bunting(-14, 14, 15, 10.5)
    for i, x in enumerate((-15, -13.5, 13.5, 15.2)):
        balloon((x, 4.5, 6 + (i % 2)), ["#E8553A", "#FFD43B", "#3A6FE8", "#3BB273"][i])
    pts = []
    rnd = random.Random(seed)
    for st in range(4):
        for k in range(7):
            pts.append((-12 + k * 4 + rnd.uniform(-0.6, 0.6) + (2 if st % 2 else 0), 5 + st * 2.4, 1.2 * (st + 1)))
    return dict(hero=(0, 0, 0), crowd=pts, wide_target=(0, 7, 4))


def _room(w=18, d=14, h=8, wall="#F3E3CF", floor="#C9A27A", accent="#E8D3B8"):
    box("floor", (w, d + 10, 0.2), (0, d / 2 - 5, -0.1), floor)
    box("back", (w, 0.3, h), (0, d, h / 2), wall)
    box("left", (0.3, d + 10, h), (-w / 2, d / 2 - 5, h / 2), accent)
    box("right", (0.3, d + 10, h), (w / 2, d / 2 - 5, h / 2), accent)
    box("ceiling", (w, d + 10, 0.3), (0, d / 2 - 5, h + 0.15), "#FFFFFF")
    box("skirting", (w, 0.35, 0.4), (0, d - 0.2, 0.2), "#FFFFFF")


def set_classroom(sc, time="indoor", seed=0):
    lighting(sc, "indoor")
    _room(wall="#DCEFE4", accent="#CFE6DA", floor="#B98B5E")
    box("board", (9, 0.2, 3.6), (0, 13.7, 4.6), "#2F5D46", None, 0.05)
    box("board_frame", (9.4, 0.15, 3.9), (0, 13.8, 4.6), "#8A5A33")
    for k in range(5):
        box("chalk", (1.2 + k * 0.3, 0.05, 0.12), (-3 + k * 1.4, 13.55, 5.5 - k * 0.5), "#F2F2F2")
    bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=0.15, location=(6.5, 13.7, 6.6), rotation=(math.pi / 2, 0, 0))
    bpy.context.active_object.data.materials.append(mat("#FFFFFF"))
    for sx in (-8.8, 8.8):
        box("window", (0.1, 4, 3), (sx, 6, 4.5), "#BFE6F7", material=emissive("#DFF3FF", 1.2))
    crowd = []
    for r in range(3):
        for c in range(4):
            x, y = -5.4 + c * 3.6, 3 + r * 3.2
            desk((x, y - 0.9, 0)); chair((x, y + 0.2, 0), color=["#3A6FE8", "#E8553A", "#3BB273"][r])
            crowd.append((x, y + 0.2, 0))
    hd = [desk((0, -2.9, 0)), chair((0, -1.5, 0), color="#FFD43B")]
    if seed % 2: hd.append(laptop((0, -3.0, 2.0), rot=math.pi))
    area_light((0, 4, 7.6), size=10, energy=900)
    return dict(hero=(0, -1.5, 0), crowd=crowd, seated=True, desk_chair=(0, -1.5, 0), wide_target=(0, 6, 2.5), indoor=True,
                hero_desk=hd)


def set_bedroom(sc, time="indoor", seed=0):
    night = time == "night"
    lighting(sc, "night" if night else "indoor")
    _room(w=16, d=12, wall="#E5D9F7", accent="#D8CBEF", floor="#B07F55")
    box("bed", (4.5, 7, 1.2), (4.5, 7.5, 0.6), "#FFFFFF", None, 0.1)
    box("blanket", (4.6, 4.8, 0.4), (4.5, 6.6, 1.35), "#3A6FE8", None, 0.12)
    box("pillow", (3, 1.3, 0.6), (4.5, 10.2, 1.5), "#FFFFFF", None, 0.2)
    box("headboard", (4.8, 0.4, 3), (4.5, 11.3, 1.5), "#8A5A33", None, 0.05)
    desk((-4.0, 6.6, 0)); chair((-4.0, 8.0, 0), color="#E8553A")
    laptop((-4.0, 6.5, 2.0), rot=math.pi)
    box("screenglow", (1.1, 0.02, 0.7), (-4.0, 6.08, 2.45), "#9FE3FF", material=emissive("#9FE3FF", 2.0))
    box("poster", (2.2, 0.08, 3), (0, 11.8, 4.8), "#FFD43B")
    box("poster2", (1.6, 0.08, 2.0), (-2.4, 11.8, 5.2), "#E8553A")
    box("window", (3.5, 0.1, 3), (2.5, 11.85, 5.2), "#BFE6F7", material=emissive("#1B2B55" if night else "#DFF3FF", 1.0))
    box("rug", (5, 4, 0.05), (0, 3.5, 0.03), "#F4A7C0")
    if night:
        point_light((-4.5, 9, 4), color="#9FE3FF", energy=250); point_light((0, 3, 6), color="#FFB86B", energy=350)
    else:
        area_light((0, 5, 7.6), size=8, energy=700)
    return dict(hero=(0, 0.5, 0), crowd=crowd_grid(-1, 3.5, 3, 1, seed=seed), bed=(4.5, 7.5, 1.4), desk_chair=(-4.0, 8.0, 0), wide_target=(0, 6, 2.5), indoor=True)


def set_park(sc, time="day", seed=0):
    rnd = random.Random(seed)
    lighting(sc, time)
    box("ground", (300, 300, 0.1), (0, 0, -0.05), "#86CC74")
    box("path", (5, 120, 0.05), (0, 20, 0.0), "#E8D7B0")
    bpy.ops.mesh.primitive_cylinder_add(radius=3.2, depth=1.0, location=(0, 14, 0.5))
    bpy.context.active_object.data.materials.append(mat("#B8B2A8"))
    bpy.ops.mesh.primitive_cylinder_add(radius=2.8, depth=0.2, location=(0, 14, 1.0))
    bpy.context.active_object.data.materials.append(mat("#6FC3EA"))
    box("fountain_top", (0.8, 0.8, 2.4), (0, 14, 2.0), "#B8B2A8", None, 0.1)
    for k in range(18):
        a = k / 18 * 2 * math.pi; r = rnd.uniform(9, 22)
        tree((math.cos(a) * r, 14 + math.sin(a) * r * 0.7 + 6, 0), rnd.uniform(0.9, 1.4))
    for x in (-6, 6):
        r = empty("bench", (x, 6, 0))
        box("seat", (3.2, 1.0, 0.2), (0, 0, 1.0), "#B5713A", r); box("back", (3.2, 0.2, 0.9), (0, 0.45, 1.5), "#B5713A", r)
        for sx in (-1.3, 1.3): box("leg", (0.2, 0.8, 1.0), (sx, 0, 0.5), "#3A3F4A", r)
    for k in range(30):
        box("flower", (0.25, 0.25, 0.25), (rnd.uniform(-14, 14), rnd.uniform(2, 10), 0.15),
            ["#FF6B6B", "#FFD43B", "#F4A7C0", "#FFFFFF", "#8E5AC8"][k % 5])
    return dict(hero=(0, 0, 0), crowd=crowd_grid(0, 4.5, 5, 2, seed=seed), wide_target=(0, 10, 2.5))


def set_gym(sc, time="indoor", seed=0):
    lighting(sc, "indoor")
    _room(w=22, d=14, wall="#D6DCE6", accent="#C8D0DC", floor="#4A4E59")
    box("mat", (8, 6, 0.1), (0, 3, 0.05), "#2F5BD3")
    box("mirror", (16, 0.1, 4), (0, 13.75, 3.5), "#CFE8F7", material=emissive("#E7F4FF", 0.6))
    for x in (-7, 7):
        box("rack", (3, 1.2, 3.5), (x, 10, 1.75), "#2E2E3A")
        for k in range(4):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.45 + k * 0.05, depth=0.3, location=(x - 1 + k * 0.7, 9.3, 2.6), rotation=(math.pi / 2, 0, 0))
            bpy.context.active_object.data.materials.append(mat("#1E1E2A"))
    for x in (-4, 4):
        box("treadmill", (2, 4.5, 0.6), (x, 9, 0.3), "#2E2E3A"); box("handle", (2, 0.3, 2.6), (x, 11, 1.6), "#555555")
    box("banner", (8, 0.1, 1.5), (0, 13.7, 6.3), "#E8553A")
    area_light((0, 5, 7.6), size=12, energy=1100, color="#F2F6FF")
    return dict(hero=(0, 0.5, 0), crowd=crowd_grid(0, 5.5, 4, 2, seed=seed), wide_target=(0, 6, 2.5), indoor=True)


def set_stage(sc, time="night", seed=0):
    """Big-day arena: stage, spotlights, crowd in front, banner, confetti spots."""
    lighting(sc, "night")
    box("ground", (300, 300, 0.1), (0, 0, -0.05), "#2B2F45")
    box("stage", (18, 9, 1.2), (0, 6, 0.6), "#3A2E5C", None, 0.05)
    box("stage_edge", (18.2, 0.3, 0.3), (0, 1.5, 1.25), "#FFD43B", material=emissive("#FFD43B", 2.5))
    box("backdrop", (20, 0.4, 9), (0, 10.8, 5.5), "#1B1E3A")
    box("banner", (11, 0.15, 2.2), (0, 10.5, 7.2), "#E8553A", material=emissive("#E8553A", 1.2))
    for x in (-7, -2.3, 2.3, 7):
        box("bulb", (0.5, 0.5, 0.5), (x, 10.4, 9.5), "#FFF5D6", material=emissive("#FFF5D6", 8))
    for x, c in ((-5, "#FF6BD6"), (0, "#FFF1C1"), (5, "#6BC7FF")):
        s = bpy.data.objects.new("spot", bpy.data.lights.new("spot", "SPOT")); sc.collection.objects.link(s)
        s.location = (x, -2, 10); s.data.energy = 3500; s.data.spot_size = 0.6; s.data.color = hexcol(c)[:3]
        s.rotation_euler = (0.55, 0, -x * 0.04)
    area_light((0, 1.0, 7), size=16, energy=1800, color="#FFE2C4", rot=(-1.0, 0, 0))   # warm fill on the crowd faces
    area_light((0, -2, 9), size=8, energy=900, color="#FFFFFF", rot=(0.4, 0, 0))       # key on the stage
    pts = crowd_grid(0, -5.5, 7, 2, dx=2.4, dy=-2.4, seed=seed)
    return dict(hero=(0, 5, 1.2), crowd=pts, crowd_faces_away=True, wide_target=(0, 4, 3))


def set_shop(sc, time="indoor", seed=0):
    rnd = random.Random(seed)
    lighting(sc, "indoor")
    _room(w=18, d=12, wall="#FFF1D6", accent="#FFE2B0", floor="#D9D2C4")
    box("counter", (8, 2, 2.2), (0, 7, 1.1), "#C8553D", None, 0.05)
    box("counter_top", (8.3, 2.2, 0.2), (0, 7, 2.25), "#F4F4F4")
    box("register", (1.2, 0.9, 0.8), (2.5, 7, 2.75), "#2E2E3A")
    for side in (-1, 1):
        for shelf in range(3):
            box("shelf", (0.8, 9, 0.15), (side * 8.3, 4, 1.5 + shelf * 1.7), "#8A5A33")
            for k in range(9):
                box("item", (0.6, 0.6, rnd.uniform(0.6, 1.1)), (side * 8.2, 0 + k * 1.0, 1.9 + shelf * 1.7),
                    ["#E8553A", "#FFD43B", "#3A6FE8", "#3BB273", "#F4A7C0"][rnd.randint(0, 4)])
    box("sign", (6, 0.1, 1.4), (0, 11.7, 6), "#3BB273", material=emissive("#3BB273", 1.2))
    area_light((0, 4, 7.6), size=10, energy=800)
    return dict(hero=(0, 2, 0), crowd=crowd_grid(-1, 4, 3, 1, seed=seed), clerk=(0, 8.5, 0), wide_target=(0, 6, 2.5), indoor=True)


SETS = {
    "street": set_street, "bleachers": set_bleachers, "classroom": set_classroom, "bedroom": set_bedroom,
    "park": set_park, "gym": set_gym, "stage": set_stage, "shop": set_shop,
}
