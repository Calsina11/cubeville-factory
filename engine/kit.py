"""Cubeville scenery kit: lighting rigs, skies and reusable set pieces. Everything static goes through a build.Batch (B)."""
import bpy, math, random
from build import hexcol, mat, tex_mat, shade, emissive

PAL = ["#E8553A", "#FFD43B", "#3A6FE8", "#3BB273", "#8E5AC8", "#F4A7C0", "#3FB6A8", "#FF8C3A"]
WOOD, WOOD_D, METAL, DARK = "#C8935A", "#8A5A33", "#8E95A3", "#2E2E3A"

# ---------------------------------------------------------------- lighting
SKY = {  # ground haze, horizon, mid sky, zenith, sun colour, sun energy, world strength
    "day":    ("#CFE9F7", "#BFE3FA", "#7DBDF2", "#3F8FE0", (1.0, 0.95, 0.86), 3.6, 1.0),
    "sunset": ("#F7B58A", "#FBC38F", "#E88FA0", "#5B6FC4", (1.0, 0.72, 0.48), 3.4, 0.8),
    "night":  ("#27356B", "#31427F", "#18244F", "#070C22", (0.62, 0.74, 1.0), 0.9, 0.4),
}


def _light(kind, name, loc=(0, 0, 0), rot=(0, 0, 0), energy=1.0, color=(1, 1, 1), **kw):
    d = bpy.data.lights.new(name, kind); o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot; d.energy = energy; d.color = color[:3] if not isinstance(color, str) else hexcol(color)[:3]
    for k, v in kw.items(): setattr(d, k, v)
    return o


def aim(o, target):
    from mathutils import Vector
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    return o


def sun_dir(o, direction):
    """Point a sun so that its light travels along `direction`."""
    from mathutils import Vector
    o.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()
    return o


def world_sky(sc, time="day", strength=None):
    haze, hor, mid, top, scol, energy, ws = SKY[time]
    w = bpy.data.worlds.new("world"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    els = ramp.color_ramp.elements
    els[0].position = 0.0; els[0].color = hexcol(haze); els[1].position = 0.03; els[1].color = hexcol(hor)
    e = els.new(0.22); e.color = hexcol(mid); e = els.new(0.6); e.color = hexcol(top)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"]); bg.inputs[1].default_value = ws if strength is None else strength
    return w


def outdoor_light(sc, time="day"):
    """Sky + key sun + rim (back light) + soft shadowless fill. Camera looks towards +Y."""
    haze, hor, mid, top, scol, energy, ws = SKY[time]
    world_sky(sc, time)
    if time == "sunset":   # low warm sun from behind-left = strong rim; cool sky fill from the front
        sun_dir(_light("SUN", "key", energy=energy, color=scol, angle=0.12), (0.55, -0.62, -0.42))
        sun_dir(_light("SUN", "fill", energy=1.15, color=(0.72, 0.74, 1.0), angle=1.2), (-0.25, 0.8, -0.45))
        sun_dir(_light("SUN", "rim", energy=1.3, color=(1.0, 0.6, 0.4), angle=0.3), (-0.7, -0.6, -0.3))
    elif time == "night":  # moon key from the front-left, cold rim, practical lamps do the rest
        sun_dir(_light("SUN", "key", energy=energy, color=scol, angle=0.25), (0.45, 0.62, -0.65))
        sun_dir(_light("SUN", "fill", energy=0.3, color=(0.55, 0.6, 1.0), angle=1.4), (-0.4, 0.7, -0.4))
        sun_dir(_light("SUN", "rim", energy=1.3, color=(0.55, 0.7, 1.0), angle=0.3), (-0.55, -0.7, -0.45))
    else:
        sun_dir(_light("SUN", "key", energy=energy, color=scol, angle=0.16), (0.5, 0.58, -0.64))
        sun_dir(_light("SUN", "fill", energy=0.5, color=(0.8, 0.9, 1.0), angle=1.4), (-0.6, 0.6, -0.35))
        sun_dir(_light("SUN", "rim", energy=1.5, color=(1.0, 0.97, 0.9), angle=0.3), (-0.55, -0.68, -0.48))


def indoor_light(sc, time, w, d, h, hero, warm="#FFE9CC", key=1.0):
    """Room lighting: ceiling key, side fill, rim behind the hero. time: indoor | sunset | night."""
    night = time == "night"; sunset = time == "sunset"
    wd = bpy.data.worlds.new("world"); sc.world = wd; wd.use_nodes = True   # rooms are closed: the world only feeds the ambient term
    bg = wd.node_tree.nodes["Background"]
    bg.inputs[0].default_value = hexcol("#5A6AA8" if night else ("#FFD9B0" if sunset else "#FFF3E2")); bg.inputs[1].default_value = 0.3 if night else 0.62
    hx, hy, hz = hero
    A = w * d
    kcol = "#FFD9A8" if night else ("#FFD2A6" if sunset else warm)
    _light("AREA", "key", (hx - 1.5, hy + 1.0, h - 0.5), (0.12, -0.1, 0), energy=A * (2.0 if night else 3.0) * key, color=kcol, size=min(w, d) * 0.55)
    f = _light("AREA", "fill", (hx + w * 0.3, hy - 6.5, 4.6), energy=A * (0.6 if night else 1.1) * key,
               color="#9FB4FF" if night else "#EAF2FF", size=7.0)
    aim(f, (hx, hy, 2.8))
    r = _light("AREA", "rim", (hx - w * 0.28, hy + 5.0, h - 1.0), energy=A * 2.0 * key, color="#BFD0FF" if night else ("#FFB27A" if sunset else "#FFF6E8"), size=3.0)
    aim(r, (hx, hy, 3.4))
    return night


def point(loc, color="#FFD8A0", energy=300, radius=0.6):
    return _light("POINT", "pl", loc, energy=energy, color=color, shadow_soft_size=radius)


def spot(loc, target, color="#FFFFFF", energy=3000, size=0.6, blend=0.4):
    return aim(_light("SPOT", "spot", loc, energy=energy, color=color, spot_size=size, spot_blend=blend), target)


# ---------------------------------------------------------------- sky dressing
def clouds(B, rnd, time="day", n=9, y0=45, y1=110, z0=16, z1=40, spread=90):
    col = {"day": mat("#FFFFFF", rough=1.0, emit=0.25), "sunset": mat("#FFD9C2", rough=1.0, emit=0.3), "night": mat("#3A487C", rough=1.0, emit=0.05)}[time]
    for k in range(n):
        x = rnd.uniform(-spread, spread); y = rnd.uniform(y0, y1); z = rnd.uniform(z0, z1); s = rnd.uniform(2.5, 5.5)
        for j in range(rnd.randint(3, 5)):
            B.sphere(s * rnd.uniform(0.6, 1.0), (x + (j - 2) * s * 0.75, y + rnd.uniform(-1, 1), z + rnd.uniform(-0.3, 0.5) * s), col,
                     scale=(1.25, 0.8, 0.62), n=10, solid=False)


def stars(B, rnd, n=70):
    m = mat("#FFFFFF", emit=7.0)
    for k in range(n):
        a = rnd.uniform(-1.3, 1.3); el = rnd.uniform(0.12, 1.1); R = 170
        s = rnd.uniform(0.25, 0.6)
        B.box((s, s, s), (R * math.sin(a) * math.cos(el), R * math.cos(a) * math.cos(el), R * math.sin(el)), m, bevel=0, solid=False)
    B.sphere(7, (-45, 150, 78), mat("#FFF6D8", emit=2.2), n=16, solid=False)       # moon


def sun_disc(B, time):
    if time == "sunset": B.sphere(13, (-38, 170, 20), mat("#FFE2A0", emit=3.5), n=20, solid=False)


def hills(B, rnd, colors=("#6FBF67", "#5DAF5C"), y=70, n=7, snow=False):
    for k in range(n):
        x = -110 + k * 220 / (n - 1) + rnd.uniform(-10, 10); r = rnd.uniform(18, 30)
        B.sphere(r, (x, y + rnd.uniform(0, 25), -r * 0.45), mat(colors[k % 2], rough=1.0), scale=(1.5, 1.0, 0.75), n=14, solid=False)
        if snow: B.sphere(r * 0.5, (x, y + 12, r * 0.18), mat("#FFFFFF", rough=1.0), scale=(1.3, 1, 0.5), n=10, solid=False)


def mountains(B, rnd, y=120, n=6, color="#7C8FB8"):
    for k in range(n):
        x = -130 + k * 260 / (n - 1) + rnd.uniform(-12, 12); h = rnd.uniform(34, 56)
        B.cyl(h * 0.75, h, (x, y, h / 2 - 3), mat(color, rough=1.0), r2=0.0, n=5, solid=False)
        B.cyl(h * 0.24, h * 0.3, (x, y, h * 0.85 - 3), mat("#FFFFFF", rough=1.0), r2=0.0, n=5, solid=False)


# ---------------------------------------------------------------- outdoor pieces
def house(B, loc, w=6, d=5, h=4.5, wall="#F4E3C1", roof="#C8553D", rz=0.0, night=False, rnd=None, snow=False, shop=None, s=1.0):
    """s scales the whole house (s ~ 2.1 = life-size next to a 4.7-tall character: 5-unit doors, 9-15 unit facades)."""
    rnd = rnd or random.Random(int(loc[0] * 7 + loc[1]))
    glass = mat("#FFE28A", emit=3.0) if night else mat("#A8DDF5", rough=0.12)
    trim = shade(wall, 0.78)
    with B.at(loc, rz=rz, scale=s):
        B.box((w, d, h), (0, 0, h / 2), tex_mat("bricks", wall, shade(wall, 0.93), scale=0.9, axis="y", c3=shade(wall, 0.85)), 0.07, tag="house")
        B.box((w + 0.3, d + 0.3, 0.35), (0, 0, 0.17), trim, 0.03, solid=False)
        rc = "#F4F8FF" if snow else roof
        for i, s in enumerate((1.14, 0.86, 0.56, 0.26)):
            B.box((w * s, d * 1.12, 0.62), (0, 0, h + 0.3 + i * 0.6), rc if (snow or i % 2 == 0) else shade(roof, 0.9), 0.07, solid=False)
        B.box((0.8, 0.8, 1.6), (w * 0.28, 0.6, h + 1.7), shade(wall, 0.7), 0.05, solid=False)                      # chimney
        fy = -d / 2 - 0.04
        dx = rnd.choice((-0.25, 0.0, 0.25)) * w
        B.box((1.25, 0.14, 2.3), (dx, fy, 1.15), trim, 0.03, solid=False)
        B.box((1.0, 0.12, 2.05), (dx, fy - 0.06, 1.05), rnd.choice(("#7A4B2A", "#C8323C", "#2F5BD3", "#3BB273")), 0.04, solid=False)
        B.box((0.14, 0.12, 0.14), (dx + 0.32, fy - 0.14, 1.05), "#FFD43B", 0.04, solid=False)
        B.box((1.6, 0.9, 0.2), (dx, fy - 0.4, 0.1), "#CFCAC2", 0.03, solid=False)                                   # doorstep
        if shop:
            B.box((w * 0.92, 0.9, 0.16), (0, fy - 0.45, 2.75), shop, 0.03, solid=False, rot=(0.25, 0, 0))             # awning
            for k in range(int(w)): B.box((0.5, 0.92, 0.17), (-w * 0.46 + 0.5 + k, fy - 0.45, 2.76), "#FFFFFF", 0.0, solid=False, rot=(0.25, 0, 0)) if k % 2 else None
            B.box((w * 0.7, 0.14, 0.8), (0, fy, 3.55), shade(shop, 0.8), 0.04, solid=False)
            B.box((w * 0.5, 0.16, 0.22), (0, fy - 0.03, 3.55), "#FFFFFF", 0.03, solid=False)
        for sx in (-w * 0.3, w * 0.3):
            if abs(sx - dx) < 1.2: continue
            for z in ((h * 0.36, h * 0.74) if h > 5.4 else (h * 0.58,)):
                B.box((1.25, 0.12, 1.25), (sx, fy, z), "#FFFFFF", 0.03, solid=False)
                B.box((1.02, 0.14, 1.02), (sx, fy - 0.02, z), glass, 0.0, solid=False)
                B.box((0.08, 0.16, 1.02), (sx, fy - 0.03, z), "#FFFFFF", 0.0, solid=False); B.box((1.02, 0.16, 0.08), (sx, fy - 0.03, z), "#FFFFFF", 0.0, solid=False)
                B.box((1.4, 0.3, 0.12), (sx, fy - 0.1, z - 0.7), trim, 0.03, solid=False)
                if rnd.random() < 0.5 and not snow:
                    B.box((1.3, 0.32, 0.26), (sx, fy - 0.22, z - 0.9), WOOD_D, 0.04, solid=False)
                    for k in range(4): B.box((0.2, 0.2, 0.2), (sx - 0.45 + k * 0.3, fy - 0.22, z - 0.7), PAL[(k + int(sx)) % 6], 0.07, solid=False)
        if night: point((B.world((dx, fy - 1.2, 3.0))), "#FFD08A", 120, 0.3)


def tree(B, loc, s=1.0, kind="round", rnd=None, snow=False):
    rnd = rnd or random.Random(int(loc[0] * 13 + loc[1] * 7))
    x, y, z = loc
    if kind == "pine":
        B.box((0.5 * s, 0.5 * s, 1.4 * s), (x, y, z + 0.7 * s), WOOD_D, 0.07, tag="tree")
        g = ("#2F8F5B", "#38A067", "#2A7F50")
        for i, (r, zz) in enumerate(((1.7, 1.9), (1.35, 3.0), (1.0, 4.0), (0.6, 4.9))):
            B.cyl(r * s, 1.5 * s, (x, y, z + zz * s), mat(g[i % 3], rough=0.9), r2=0.12 * s, n=8, solid=False)
            if snow: B.cyl(r * s * 0.72, 0.5 * s, (x, y, z + (zz + 0.52) * s), mat("#FFFFFF", rough=1.0), r2=0.1 * s, n=8, solid=False)
    elif kind == "palm":
        lean = rnd.uniform(-0.18, 0.18)
        for i in range(6):
            B.box((0.42 * s, 0.42 * s, 0.95 * s), (x + lean * i * i * 0.2 * s, y, z + (0.45 + i * 0.85) * s), "#B98B5E" if i % 2 else "#A67A50", 0.07, tag="tree" if i < 4 else "")
        tx, tz = x + lean * 36 * 0.2 * s, z + 5.4 * s
        for k in range(7):
            a = k * math.tau / 7 + rnd.uniform(-0.2, 0.2)
            for j, (r, dz) in enumerate(((0.8, 0.1), (1.7, -0.15), (2.5, -0.65))):
                B.box((1.0 * s, 0.5 * s, 0.14 * s), (tx + math.cos(a) * r * s, y + math.sin(a) * r * s, tz + dz * s), "#3BB273" if j % 2 else "#2F9E62", 0.05,
                      rot=(0, 0.25 + j * 0.3, a), solid=False)
        for k in range(3): B.sphere(0.24 * s, (tx + 0.3 * math.cos(k * 2.1), y + 0.3 * math.sin(k * 2.1), tz - 0.3 * s), "#7A4B2A", solid=False)
    else:
        g = rnd.choice((("#4CB050", "#5CC760", "#3F9E48"), ("#58B84A", "#74CC5A", "#47A13F"), ("#3FA66B", "#56BE80", "#34905B")))
        if snow: g = ("#EAF3FA", "#FFFFFF", "#DCE9F3")
        B.box((0.55 * s, 0.55 * s, 1.9 * s), (x, y, z + 0.95 * s), WOOD_D, 0.08, tag="tree")
        B.box((2.3 * s, 2.3 * s, 1.9 * s), (x, y, z + 2.7 * s), mat(g[0], rough=0.9), 0.26, solid=False, rz=rnd.uniform(0, 1))
        B.box((1.6 * s, 1.6 * s, 1.2 * s), (x + 0.2 * s, y, z + 3.9 * s), mat(g[1], rough=0.9), 0.26, solid=False, rz=rnd.uniform(0, 1))
        B.box((1.2 * s, 1.2 * s, 1.0 * s), (x - 0.9 * s, y + 0.2, z + 2.2 * s), mat(g[2], rough=0.9), 0.26, solid=False, rz=rnd.uniform(0, 1))
        if rnd.random() < 0.4 and not snow:
            for k in range(5): B.sphere(0.16 * s, (x + rnd.uniform(-1, 1) * s, y - 1.16 * s, z + rnd.uniform(2.1, 3.3) * s), "#E8553A", solid=False)


def bush(B, loc, s=1.0, color="#4CB050", flowers=None):
    x, y, z = loc
    B.box((1.6 * s, 1.1 * s, 0.9 * s), (x, y, z + 0.45 * s), mat(color, rough=0.9), 0.26, tag="bush")
    B.box((0.9 * s, 0.9 * s, 0.7 * s), (x + 0.5 * s, y + 0.1, z + 0.85 * s), mat(shade(color, 1.12), rough=0.9), 0.26, solid=False)
    if flowers:
        for k in range(5): B.box((0.2, 0.2, 0.2), (x - 0.6 * s + k * 0.3 * s, y - 0.5 * s, z + (0.6 + 0.25 * (k % 2)) * s), flowers, 0.07, solid=False)


def flowers(B, rnd, x0, x1, y0, y1, n=24, z=0.05):
    for k in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        B.box((0.07, 0.07, 0.4), (x, y, z + 0.2), "#3F9E48", 0, solid=False)
        B.box((0.26, 0.26, 0.2), (x, y, z + 0.45), ["#FF6B6B", "#FFD43B", "#F4A7C0", "#FFFFFF", "#8E5AC8", "#FF8C3A"][k % 6], 0.07, solid=False)


def grass_tufts(B, rnd, x0, x1, y0, y1, n=40, color="#6FBF5E", z=0.02):
    for k in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1); s = rnd.uniform(0.12, 0.26)
        B.box((s, s, s * 1.8), (x, y, z + s * 0.9), color, 0.03, solid=False, rz=rnd.uniform(0, 1.5))


def rock(B, loc, s=1.0, color="#9AA0AA"):
    B.box((1.2 * s, 0.9 * s, 0.7 * s), (loc[0], loc[1], loc[2] + 0.3 * s), mat(color, rough=0.9), 0.14, rz=loc[0], tag="rock")
    B.box((0.6 * s, 0.6 * s, 0.45 * s), (loc[0] + 0.6 * s, loc[1] - 0.2 * s, loc[2] + 0.2 * s), mat(shade(color, 0.9), rough=0.9), 0.14, rz=loc[1], solid=False)


def lamp_post(B, loc, night=False, light=True):
    x, y, z = loc
    B.box((0.5, 0.5, 0.4), (x, y, z + 0.2), DARK, 0.07, tag="lamp"); B.box((0.22, 0.22, 5), (x, y, z + 2.7), "#3A3F4A", 0.03, tag="lamp")
    B.box((1.0, 0.18, 0.18), (x + 0.4, y, z + 5.15), "#3A3F4A", 0.03, solid=False)
    B.box((0.7, 0.7, 0.2), (x + 0.8, y, z + 5.0), DARK, 0.07, solid=False)
    B.box((0.55, 0.55, 0.4), (x + 0.8, y, z + 4.75), mat("#FFE9A8", emit=9 if night else 1.2), 0.07, solid=False)
    if night and light: point((x + 0.8, y - 0.2, z + 4.3), "#FFD08A", 900, 0.5)


def bench(B, loc, rz=0.0, color="#B5713A"):
    with B.at(loc, rz=rz):
        for k in range(3): B.box((3.2, 0.3, 0.12), (0, -0.33 + k * 0.33, 1.0), color, 0.03, tag="bench")
        for k in range(2): B.box((3.2, 0.12, 0.32), (0, 0.5, 1.35 + k * 0.4), color, 0.03, tag="bench")
        for sx in (-1.3, 1.3):
            B.box((0.16, 0.9, 1.0), (sx, 0, 0.5), "#3A3F4A", 0.03, tag="bench"); B.box((0.16, 0.14, 1.0), (sx, 0.5, 1.45), "#3A3F4A", 0.03, solid=False)


def fence(B, x0, x1, y, color="#FFFFFF", z=0.0, step=0.8):
    n = int((x1 - x0) / step)
    for i in range(n + 1):
        B.box((0.3, 0.12, 1.25), (x0 + i * step, y, z + 0.62), color, 0.03, solid=False)
    for zz in (0.45, 0.95): B.box((x1 - x0, 0.1, 0.16), ((x0 + x1) / 2, y + 0.05, z + zz), color, 0.03, solid=False)
    B.block(x0, x1, y - 0.1, y + 0.15, z, z + 1.3, "fence")


def mailbox(B, loc, color="#3A6FE8"):
    x, y, z = loc
    B.box((0.18, 0.18, 1.3), (x, y, z + 0.65), "#555B66", 0.03, tag="mailbox"); B.box((0.7, 1.0, 0.7), (x, y, z + 1.6), color, 0.14, tag="mailbox")
    B.box((0.08, 0.3, 0.4), (x + 0.4, y, z + 1.8), "#E8553A", 0.03, solid=False)


def hydrant(B, loc):
    x, y, z = loc
    B.cyl(0.32, 1.0, (x, y, z + 0.5), "#E8553A", tag="hydrant"); B.sphere(0.34, (x, y, z + 1.05), "#E8553A", solid=False)
    B.cyl(0.42, 0.14, (x, y, z + 0.1), "#C8323C", solid=False); B.box((0.95, 0.24, 0.24), (x, y, z + 0.65), "#C8323C", 0.07, solid=False)


def trash_can(B, loc, color="#3BB273"):
    x, y, z = loc
    B.cyl(0.45, 1.3, (x, y, z + 0.65), color, r2=0.55, tag="bin"); B.cyl(0.6, 0.14, (x, y, z + 1.36), shade(color, 0.75), solid=False)


def traffic_light(B, loc, night=False):
    x, y, z = loc
    B.box((0.25, 0.25, 4.6), (x, y, z + 2.3), DARK, 0.03, tag="light"); B.box((0.7, 0.6, 1.9), (x, y, z + 5.3), "#23232C", 0.07, solid=False)
    for k, c in enumerate(("#E8553A", "#FFD43B", "#3BB273")):
        B.sphere(0.2, (x, y - 0.3, z + 5.9 - k * 0.6), mat(c, emit=4.0 if k == 2 else 0.4), solid=False)


def car(B, loc, color="#E8553A", rz=0.0, night=False):
    with B.at(loc, rz=rz):
        B.box((4.6, 2.1, 0.95), (0, 0, 0.85), mat(color, rough=0.25, coat=0.6), 0.14, tag="car")
        B.box((2.5, 1.9, 0.85), (-0.2, 0, 1.7), mat(color, rough=0.25, coat=0.6), 0.14, tag="car")
        B.box((2.3, 1.95, 0.55), (-0.2, 0, 1.7), mat("#BFE6F7", rough=0.1), 0.03, solid=False)
        B.box((0.2, 1.96, 0.6), (-0.2, 0, 1.7), mat(color, rough=0.25), 0.0, solid=False)
        for sx in (-1.45, 1.45):
            for sy in (-1.0, 1.0):
                B.cyl(0.48, 0.35, (sx, sy, 0.48), "#1E1E24", rot=(math.pi / 2, 0, 0), solid=False)
                B.cyl(0.22, 0.37, (sx, sy, 0.48), "#C9CED6", rot=(math.pi / 2, 0, 0), solid=False)
        for sy in (-0.7, 0.7):
            B.box((0.1, 0.4, 0.25), (2.3, sy, 0.95), mat("#FFF5C8", emit=5 if night else 0.6), 0.03, solid=False)
            B.box((0.1, 0.4, 0.22), (-2.3, sy, 0.95), mat("#E8553A", emit=2 if night else 0.3), 0.03, solid=False)
        B.box((4.7, 2.15, 0.2), (0, 0, 0.5), "#2A2A33", 0.03, solid=False)


def bunting(B, x0, x1, y, z, sag=0.7, n=16):
    for k in range(n):
        t = k / (n - 1); x = x0 + (x1 - x0) * t; zz = z - sag * math.sin(t * math.pi)
        B.cyl(0.42, 0.8, (x, y, zz - 0.4), PAL[k % 6], r2=0.0, n=3, rot=(math.pi, 0, 0.52), solid=False)
        if k < n - 1:
            x2 = x0 + (x1 - x0) * (k + 1) / (n - 1); z2 = z - sag * math.sin((k + 1) / (n - 1) * math.pi)
            B.box((math.hypot(x2 - x, z2 - zz), 0.04, 0.04), ((x + x2) / 2, y, (zz + z2) / 2), "#FFFFFF", 0, rot=(0, -math.atan2(z2 - zz, x2 - x), 0), solid=False)


def balloon(B, loc, color, string=2.2):
    x, y, z = loc
    B.sphere(0.6, (x, y, z), mat(color, rough=0.25), scale=(1, 1, 1.2), solid=False)
    B.box((0.03, 0.03, string), (x, y, z - 0.6 - string / 2), "#FFFFFF", 0, solid=False)


def string_lights(B, x0, x1, y, z, n=14, sag=0.5, night=True):
    for k in range(n):
        t = k / (n - 1); x = x0 + (x1 - x0) * t; zz = z - sag * math.sin(t * math.pi)
        B.sphere(0.14, (x, y, zz), mat(("#FFD43B", "#FF6B6B", "#6BC7FF", "#7CE38B")[k % 4], emit=6.0 if night else 1.5), solid=False, n=8)
    B.box((abs(x1 - x0), 0.03, 0.03), ((x0 + x1) / 2, y, z - sag * 0.55), "#333333", 0, solid=False)


def umbrella(B, loc, color="#E8553A", s=1.0):
    x, y, z = loc
    B.box((0.12, 0.12, 4.2 * s), (x, y, z + 2.1 * s), "#F4F4F4", 0.03, tag="umbrella")
    for k in range(8):
        a = k * math.tau / 8
        B.box((1.9 * s, 1.45 * s, 0.1), (x + math.cos(a) * 0.9 * s, y + math.sin(a) * 0.9 * s, z + 4.0 * s), color if k % 2 else "#FFFFFF", 0.03,
              rot=(0, 0.3, a), solid=False)
    B.sphere(0.16, (x, y, z + 4.4 * s), "#FFFFFF", solid=False)


def snowman(B, loc):
    x, y, z = loc
    B.sphere(0.95, (x, y, z + 0.85), mat("#FFFFFF", rough=0.9), tag="snowman"); B.sphere(0.7, (x, y, z + 2.1), mat("#FFFFFF", rough=0.9), tag="snowman")
    B.sphere(0.52, (x, y, z + 3.1), mat("#FFFFFF", rough=0.9), solid=False)
    B.cyl(0.1, 0.5, (x, y - 0.6, z + 3.1), "#FF8C3A", r2=0.0, n=8, rot=(math.pi / 2, 0, 0), solid=False)
    for sx in (-0.2, 0.2): B.sphere(0.07, (x + sx, y - 0.45, z + 3.28), "#1E1E24", solid=False, n=8)
    for k in range(3): B.sphere(0.08, (x, y - 0.68, z + 1.8 + k * 0.32), "#1E1E24", solid=False, n=8)
    B.cyl(0.5, 0.1, (x, y, z + 3.55), "#1E1E24", solid=False); B.cyl(0.34, 0.6, (x, y, z + 3.85), "#1E1E24", solid=False)
    B.box((1.2, 1.0, 0.2), (x, y, z + 2.68), "#E8553A", 0.07, solid=False)
    for sx in (-1, 1): B.box((1.1, 0.08, 0.08), (x + sx * 1.1, y, z + 2.3), WOOD_D, 0, rot=(0, -sx * 0.5, 0), solid=False)


def gift(B, loc, s=1.0, color="#E8553A", ribbon="#FFD43B"):
    x, y, z = loc
    B.box((s, s, s * 0.8), (x, y, z + s * 0.4), color, 0.03, tag="gift")
    B.box((s * 1.02, s * 0.2, s * 0.82), (x, y, z + s * 0.4), ribbon, 0, solid=False); B.box((s * 0.2, s * 1.02, s * 0.82), (x, y, z + s * 0.4), ribbon, 0, solid=False)
    B.box((s * 0.5, s * 0.2, s * 0.2), (x, y, z + s * 0.9), ribbon, 0.07, solid=False)


# ---------------------------------------------------------------- indoor pieces
def room(B, w=18, d=14, h=8, wall="#F3E3CF", side=None, floor=None, front=-16.0, ceiling="#FFFFFF", trim="#FFFFFF", wain=None):
    """Open-front room: floor from y=front to y=d, back wall at y=d, side walls at x=+-w/2. Returns camera bounds."""
    L = d - front; cy = (d + front) / 2
    side = side or shade(wall, 0.95)
    wm = wall if not isinstance(wall, str) else mat(wall, rough=0.9)
    sm = side if not isinstance(side, str) else mat(side, rough=0.9)
    B.box((w + 1, L, 0.4), (0, cy, -0.2), floor or tex_mat("planks", "#C9A27A", "#B98F66", scale=1.2), 0, solid=False)
    B.box((w + 1, 0.5, h), (0, d + 0.25, h / 2), wm, 0, tag="wall")
    B.box((0.5, L, h), (-w / 2 - 0.25, cy, h / 2), sm, 0, tag="wall"); B.box((0.5, L, h), (w / 2 + 0.25, cy, h / 2), sm, 0, tag="wall")
    B.box((w + 1, L, 0.4), (0, cy, h + 0.2), ceiling, 0, solid=False)
    B.box((w, 0.16, 0.5), (0, d - 0.08, 0.25), trim, 0.03, solid=False); B.box((w, 0.2, 0.3), (0, d - 0.1, h - 0.15), trim, 0.03, solid=False)
    for sx in (-1, 1): B.box((0.16, L, 0.5), (sx * (w / 2 - 0.08), cy, 0.25), trim, 0.03, solid=False)
    if wain:
        B.box((w, 0.12, 2.4), (0, d - 0.06, 1.2), wain, 0, solid=False); B.box((w, 0.2, 0.16), (0, d - 0.1, 2.45), trim, 0.03, solid=False)
        for sx in (-1, 1): B.box((0.12, L, 2.4), (sx * (w / 2 - 0.06), cy, 1.2), wain, 0, solid=False)
    return (-w / 2 + 0.9, w / 2 - 0.9, front + 0.8, d - 1.0, h - 0.7)


def window(B, loc, w=3.2, h=3.2, axis="y", time="indoor", curtains=None, light=True):
    """Wall window with frame, glowing 'outside' pane and optional curtains. axis 'y' = on the back wall, 'x' = side wall."""
    x, y, z = loc
    pane = {"night": mat("#22346E", emit=0.9), "sunset": mat("#FFB27A", emit=3.2)}.get(time, mat("#CFEBFF", emit=3.0))
    t = 0.16
    sz = (lambda a, b, c: (a, b, c)) if axis == "y" else (lambda a, b, c: (b, a, c))
    off = (lambda k: (x + k, y, 0)) if axis == "y" else (lambda k: (x, y + k, 0))
    B.box(sz(w + 0.4, t, h + 0.4), (x, y, z), "#FFFFFF", 0.03, solid=False)
    B.box(sz(w, t + 0.04, h), (x, y, z), pane, 0, solid=False)
    B.box(sz(0.12, t + 0.08, h), (x, y, z), "#FFFFFF", 0, solid=False); B.box(sz(w, t + 0.08, 0.12), (x, y, z), "#FFFFFF", 0, solid=False)
    B.box(sz(w + 0.7, 0.5, 0.14), (x, y, z - h / 2 - 0.2), "#FFFFFF", 0.03, solid=False)
    if curtains:
        for s in (-1, 1):
            px, py, _ = off(s * (w / 2 + 0.05))
            B.box(sz(0.8, 0.26, h + 0.9), (px, py, z), curtains, 0.07, solid=False)
        B.box(sz(w + 1.6, 0.22, 0.16), (x, y, z + h / 2 + 0.45), WOOD_D, 0.03, solid=False)
    if light and time != "night":
        from mathutils import Vector
        n = Vector((0, -1, 0)) if axis == "y" else Vector((1 if x < 0 else -1, 0, 0))
        p = Vector((x, y, z)) + n * 0.5
        l = _light("AREA", "win", tuple(p), energy=w * h * (34 if time == "sunset" else 24), color="#FFB27A" if time == "sunset" else "#EAF4FF", size=w, size_y=h, shape='RECTANGLE')
        aim(l, tuple(p + n * 3 + Vector((0, 0, -1.2))))


def ceiling_lamp(B, loc, night=False, color="#FFF2D6", drop=1.2, shade_col="#2E2E3A"):
    x, y, z = loc
    B.box((0.05, 0.05, drop), (x, y, z - drop / 2), "#333333", 0, solid=False)
    B.cyl(0.25, 0.5, (x, y, z - drop - 0.25), shade_col, r2=0.7, solid=False, rot=(math.pi, 0, 0))
    B.sphere(0.26, (x, y, z - drop - 0.5), mat(color, emit=10 if night else 4), solid=False, n=10)


def strip_lights(B, w, d, h, nx=2, ny=2, emit=5.0, y0=None):
    emit *= 0.55
    for i in range(nx):
        for j in range(ny):
            x = -w / 2 + (i + 0.5) * w / nx; y = (y0 if y0 is not None else 1.0) + j * (d - 2) / max(1, ny)
            B.box((2.6, 0.7, 0.12), (x, y, h - 0.07), mat("#FFFFFF", emit=emit), 0.03, solid=False)
            B.box((2.8, 0.9, 0.08), (x, y, h - 0.02), "#C9CED6", 0, solid=False)


def desk(B, loc, rz=0.0, color=WOOD, w=2.2, legs=WOOD_D, tag="desk"):
    with B.at(loc, rz=rz):
        B.box((w, 1.3, 0.18), (0, 0, 1.9), color, 0.03, tag=tag)
        for sx in (-w / 2 + 0.15, w / 2 - 0.15):
            for sy in (-0.5, 0.5): B.box((0.14, 0.14, 1.82), (sx, sy, 0.91), legs, 0.03, solid=False)
        B.box((w - 0.3, 0.08, 0.5), (0, 0.55, 1.5), legs, 0.03, solid=False)
        B.block(-w / 2, w / 2, -0.65, 0.65, 0.0, 2.0, tag)


def chair(B, loc, rz=0.0, color="#3A6FE8", tag="seat"):
    with B.at(loc, rz=rz):
        B.box((1.3, 1.2, 0.2), (0, 0, 1.25), color, 0.07, tag=tag); B.box((1.3, 0.2, 1.4), (0, 0.55, 2.1), color, 0.07, tag=tag)
        for sx in (-0.5, 0.5):
            for sy in (-0.45, 0.45): B.box((0.12, 0.12, 1.2), (sx, sy, 0.6), "#555B66", 0.03, solid=False)
        B.block(-0.65, 0.65, -0.6, 0.65, 0.0, 2.8, tag)


def laptop(B, loc, rz=0.0, night=False):
    with B.at(loc, rz=rz):
        B.box((1.3, 0.9, 0.07), (0, 0, 0.03), "#B8BCC6", 0.03, solid=False)
        B.box((1.3, 0.07, 0.85), (0, 0.5, 0.45), "#B8BCC6", 0.03, rot=(-0.3, 0, 0), solid=False)
        B.box((1.14, 0.03, 0.7), (0, 0.455, 0.46), mat("#9FE3FF", emit=4.0 if night else 2.0), 0, rot=(-0.3, 0, 0), solid=False)


def monitor(B, loc, rz=0.0, color="#9FE3FF", emit=2.5):
    with B.at(loc, rz=rz):
        B.box((0.7, 0.5, 0.08), (0, 0, 0.04), DARK, 0.03, solid=False); B.box((0.14, 0.14, 0.5), (0, 0.05, 0.3), DARK, 0, solid=False)
        B.box((1.7, 0.12, 1.05), (0, 0, 1.05), DARK, 0.03, solid=False)
        B.box((1.54, 0.04, 0.88), (0, -0.07, 1.05), mat(color, emit=emit), 0, solid=False)
        B.box((1.2, 0.4, 0.06), (0, -0.75, 0.03), "#D9DCE3", 0.03, solid=False)


def bookshelf(B, loc, rz=0.0, w=3.0, h=5.0, rnd=None, color=WOOD_D, toys=False):
    rnd = rnd or random.Random(int(loc[0] * 3 + loc[1]))
    with B.at(loc, rz=rz):
        B.box((w, 0.9, h), (0, 0, h / 2), color, 0.03, tag="shelf")
        n = int(h / 1.2)
        for i in range(n):
            z = 0.25 + i * (h - 0.3) / n
            B.box((w - 0.3, 0.2, (h - 0.3) / n - 0.16), (0, -0.4, z + (h - 0.3) / n / 2), shade(color, 0.6), 0, solid=False)
            x = -w / 2 + 0.3
            while x < w / 2 - 0.35:
                bw = rnd.uniform(0.16, 0.3); bh = rnd.uniform(0.6, 0.95) * ((h - 0.3) / n - 0.25)
                if toys and rnd.random() < 0.2:
                    B.box((0.5, 0.4, 0.5), (x + 0.25, -0.5, z + 0.3), rnd.choice(PAL), 0.07, solid=False); x += 0.7; continue
                if rnd.random() < 0.85: B.box((bw, 0.5, bh), (x + bw / 2, -0.5, z + 0.05 + bh / 2), rnd.choice(PAL + ["#FFFFFF", "#2F4A7A"]), 0.03, solid=False,
                                              rot=(0, rnd.choice((0, 0, 0, 0.18)), 0))
                x += bw + 0.03


def plant(B, loc, s=1.0, pot="#C8553D"):
    x, y, z = loc
    B.cyl(0.42 * s, 0.75 * s, (x, y, z + 0.37 * s), pot, r2=0.55 * s, tag="plant")
    for k in range(6):
        a = k * 1.05
        B.box((0.3 * s, 0.9 * s, 0.12 * s), (x + math.cos(a) * 0.45 * s, y + math.sin(a) * 0.45 * s, z + (1.2 + 0.25 * (k % 3)) * s), "#3BB273" if k % 2 else "#2F9E62", 0.07,
              rot=(0.7, 0, a + math.pi / 2), solid=False)
    B.box((0.2 * s, 0.2 * s, 1.3 * s), (x, y, z + 1.2 * s), "#2F9E62", 0.07, solid=False)


def clock(B, loc, axis="y", r=0.75):
    x, y, z = loc; rot = (math.pi / 2, 0, 0) if axis == "y" else (0, math.pi / 2, 0)
    B.cyl(r, 0.14, (x, y, z), "#2E2E3A", rot=rot, solid=False, n=20)
    dy = (0, -0.05, 0) if axis == "y" else ((0.05 if x < 0 else -0.05), 0, 0)
    B.cyl(r * 0.86, 0.14, (x + dy[0], y + dy[1], z), "#FFFFFF", rot=rot, solid=False, n=20)
    if axis == "y":
        B.box((0.08, 0.05, r * 0.6), (x, y - 0.13, z + r * 0.28), DARK, 0, solid=False); B.box((r * 0.45, 0.05, 0.08), (x + r * 0.2, y - 0.13, z), DARK, 0, solid=False)
    else:
        B.box((0.05, 0.08, r * 0.6), (x + dy[0] * 2.6, y, z + r * 0.28), DARK, 0, solid=False); B.box((0.05, r * 0.45, 0.08), (x + dy[0] * 2.6, y + r * 0.2, z), DARK, 0, solid=False)


def poster(B, loc, w=2.0, h=2.8, axis="y", kind=0, rnd=None):
    """Block-art poster on a wall (no textures): coloured card + simple shapes."""
    rnd = rnd or random.Random(int(loc[0] * 5 + loc[2] * 3 + kind))
    x, y, z = loc; bg = PAL[kind % len(PAL)]; fg = PAL[(kind + 3) % len(PAL)]
    if axis == "y":
        B.box((w + 0.16, 0.06, h + 0.16), (x, y, z), "#FFFFFF", 0, solid=False); B.box((w, 0.08, h), (x, y - 0.01, z), bg, 0, solid=False)
        k = kind % 4
        if k == 0: B.cyl(w * 0.28, 0.1, (x, y - 0.03, z + h * 0.1), fg, rot=(math.pi / 2, 0, 0), solid=False, n=16)
        elif k == 1:
            for i in range(3): B.box((w * 0.7, 0.1, h * 0.1), (x, y - 0.03, z + h * 0.25 - i * h * 0.2), fg if i % 2 == 0 else "#FFFFFF", 0, solid=False)
        elif k == 2: B.cyl(w * 0.32, 0.1, (x, y - 0.03, z), "#FFFFFF", r2=0.0, n=3, rot=(math.pi / 2, 0, 0), solid=False)
        else:
            B.box((w * 0.5, 0.1, w * 0.5), (x, y - 0.03, z + h * 0.12), fg, 0, solid=False, rot=(0, 0.78, 0))
        B.box((w * 0.6, 0.1, h * 0.06), (x, y - 0.03, z - h * 0.36), "#FFFFFF", 0, solid=False)
    else:
        s = 1 if x < 0 else -1
        B.box((0.06, w + 0.16, h + 0.16), (x, y, z), "#FFFFFF", 0, solid=False); B.box((0.08, w, h), (x + s * 0.01, y, z), bg, 0, solid=False)
        B.box((0.1, w * 0.6, h * 0.12), (x + s * 0.03, y, z + h * 0.15), fg, 0, solid=False); B.box((0.1, w * 0.6, h * 0.06), (x + s * 0.03, y, z - h * 0.3), "#FFFFFF", 0, solid=False)


def rug(B, loc, w=5, d=4, color="#F4A7C0", border="#FFFFFF"):
    B.box((w, d, 0.06), (loc[0], loc[1], 0.03), border, 0, solid=False); B.box((w - 0.5, d - 0.5, 0.07), (loc[0], loc[1], 0.04), color, 0, solid=False)


def lockers(B, x0, x1, y, h=4.6, colors=("#3A6FE8", "#E8553A", "#FFD43B", "#3BB273")):
    n = int((x1 - x0) / 1.2)
    for i in range(n):
        x = x0 + (i + 0.5) * (x1 - x0) / n
        B.box(((x1 - x0) / n - 0.06, 0.9, h), (x, y, h / 2), colors[i % len(colors)], 0.03, tag="locker")
        B.box((0.5, 0.06, 0.12), (x, y - 0.47, h * 0.8), DARK, 0, solid=False); B.box((0.1, 0.1, 0.3), (x + 0.3, y - 0.48, h * 0.5), "#D9DCE3", 0.03, solid=False)


def shelf_unit(B, loc, rz=0.0, w=4.0, h=5.0, levels=4, rnd=None, depth=1.0, frame="#D9DCE3", solid=True):
    """Supermarket / shop gondola filled with colourful products."""
    rnd = rnd or random.Random(int(loc[0] * 11 + loc[1] * 5))
    with B.at(loc, rz=rz):
        B.box((w, depth * 0.2, h), (0, depth * 0.4, h / 2), frame, 0.03, solid=False)
        for i in range(levels):
            z = 0.3 + i * (h - 0.5) / levels
            B.box((w, depth, 0.12), (0, 0, z), frame, 0.03, solid=False)
            x = -w / 2 + 0.15; col = rnd.choice(PAL)
            while x < w / 2 - 0.3:
                if rnd.random() < 0.25: col = rnd.choice(PAL + ["#FFFFFF"])
                pw = rnd.choice((0.34, 0.42, 0.5)); ph = rnd.uniform(0.45, 0.85) * ((h - 0.5) / levels - 0.2)
                if rnd.random() < 0.3: B.cyl(pw * 0.42, ph, (x + pw / 2, -depth * 0.2, z + 0.06 + ph / 2), col, solid=False, n=10)
                else: B.box((pw - 0.04, depth * 0.5, ph), (x + pw / 2, -depth * 0.2, z + 0.06 + ph / 2), col, 0.03, solid=False)
                x += pw
        if solid: B.block(-w / 2, w / 2, -depth / 2, depth / 2, 0, h, "shelf")


def crate(B, loc, s=1.0, color=WOOD, fill=None, rnd=None):
    x, y, z = loc
    B.box((1.3 * s, 1.0 * s, 0.75 * s), (x, y, z + 0.37 * s), color, 0.03, tag="crate")
    if fill:
        rnd = rnd or random.Random(int(x * 3 + y))
        for k in range(8): B.sphere(0.2 * s, (x + rnd.uniform(-0.45, 0.45) * s, y + rnd.uniform(-0.3, 0.3) * s, z + 0.82 * s), fill, solid=False, n=8)


def tower(B, loc, w=12, d=12, h=40, wall="#C9D3E0", rz=0.0, night=False, rnd=None):
    """Apartment / office block with rows of windows (city backdrop)."""
    rnd = rnd or random.Random(int(loc[0] * 3 + loc[1] * 5))
    lit = mat("#FFE28A", emit=3.0); glass = mat("#9CCBEA", rough=0.15) if not night else mat("#2A3A66", rough=0.2)
    with B.at(loc, rz=rz):
        B.box((w, d, h), (0, 0, h / 2), mat(wall, rough=0.8), 0.14, tag="tower")
        B.box((w + 0.8, d + 0.8, 0.8), (0, 0, h + 0.4), shade(wall, 0.8), 0.07, solid=False)
        B.box((w * 0.3, d * 0.3, 2.4), (w * 0.2, 0, h + 1.9), shade(wall, 0.7), 0.07, solid=False)
        nx = max(2, int(w / 3.2)); nz = max(2, int((h - 5) / 4.2))
        for face, (ax, sgn) in enumerate((("y", -1), ("x", -1), ("x", 1))):
            for i in range(nx):
                for j in range(nz):
                    u = -w / 2 + (i + 0.5) * w / nx if ax == "y" else -d / 2 + (i + 0.5) * d / nx
                    z = 5.0 + j * (h - 6.5) / max(1, nz - 1) if nz > 1 else h / 2
                    m = lit if (night and rnd.random() < 0.55) else glass
                    if ax == "y": B.box((w / nx * 0.62, 0.2, 2.3), (u, sgn * d / 2, z), m, 0, solid=False)
                    else: B.box((0.2, d / nx * 0.62, 2.3), (sgn * w / 2, u, z), m, 0, solid=False)
        B.box((3.0, 0.3, 4.6), (0, -d / 2, 2.3), shade(wall, 0.6), 0.03, solid=False)


def town_hall(B, loc, night=False, color="#F2E6CF", roof="#3F6FB5", six=False):
    """Town hall with columns, steps and a clock tower (the landmark of the main square)."""
    x, y, z = loc
    with B.at(loc):
        B.box((30, 12, 13), (0, 0, 6.5), tex_mat("bricks", color, shade(color, 0.94), scale=1.6, axis="y", c3=shade(color, 0.86)), 0.14, tag="hall")
        for k in range(3): B.box((32 - k * 1.5, 3.0 - k * 0.8, 0.5), (0, -7.2 + k * 0.4, 0.25 + k * 0.5), "#D9D3C7", 0.03, solid=False)
        B.box((32, 14, 1.2), (0, 0, 13.6), shade(color, 0.85), 0.07, solid=False)
        B.cyl(9.0, 1.2, (0, -5.6, 15.4), mat(roof, rough=0.6), r2=0.0, n=3, rot=(math.pi / 2, 0, math.pi / 6), solid=False)
        for k in range(6): B.cyl(0.7, 10.5, (-12.5 + k * 5, -6.6, 6.8), "#FFFFFF", n=12, solid=False)
        B.box((4.4, 0.4, 7.0), (0, -6.05, 4.5), "#7A4B2A", 0.07, solid=False); B.box((0.2, 0.5, 7.0), (0, -6.1, 4.5), "#5A3A1E", 0, solid=False)
        glass = mat("#FFE28A", emit=3.0) if night else mat("#A8DDF5", rough=0.12)
        for sx in (-11, -6.5, 6.5, 11):
            for zz in (4.2, 9.4): B.box((2.4, 0.3, 3.0), (sx, -6.05, zz), "#FFFFFF", 0.03, solid=False); B.box((2.0, 0.34, 2.6), (sx, -6.07, zz), glass, 0, solid=False)
        B.box((7, 7, 14), (0, 1, 21), tex_mat("bricks", color, shade(color, 0.94), scale=1.6, axis="y"), 0.14, solid=False)
        B.cyl(2.4, 0.4, (0, -2.6, 23.5), "#FFFFFF", rot=(math.pi / 2, 0, 0), n=20, solid=False); B.cyl(2.7, 0.3, (0, -2.5, 23.5), "#2E2E3A", rot=(math.pi / 2, 0, 0), n=20, solid=False)
        B.box((0.2, 0.2, 1.8), (0, -2.9, 24.3), "#2E2E3A", 0, solid=False); (B.box((0.24, 0.2, 1.3), (0, -2.9, 22.95), "#2E2E3A", 0, solid=False) if six else B.box((1.3, 0.2, 0.2), (0.55, -2.9, 23.5), "#2E2E3A", 0, solid=False))      # six: the clock reads 6:00
        B.cyl(5.6, 6.0, (0, 1, 31), mat(roof, rough=0.6), r2=0.0, n=4, rot=(0, 0, math.pi / 4), solid=False)
        B.box((0.2, 0.2, 4), (0, 1, 36), "#8E95A3", 0, solid=False); B.box((2.4, 0.1, 1.4), (1.3, 1, 37.2), "#E8553A", 0, solid=False)
        B.block(-16, 16, -9, 6, 0, 14, "hall")


SEG7 = {0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg"}


def digit7(B, n, loc, h=3.0, color="#FFFFFF", axis="y", t=None):
    """A big seven-segment digit made of boxes, painted flat on a wall (axis 'y': faces -Y). Floor numbers, scoreboards."""
    w = h * 0.5; t = t or h * 0.12; x, y, z = loc; m = color if not isinstance(color, str) else mat(color, rough=0.6)
    seg = {"a": (0, h / 2, w, t), "g": (0, 0, w, t), "d": (0, -h / 2, w, t), "f": (-w / 2, h / 4, t, h / 2), "b": (w / 2, h / 4, t, h / 2),
           "e": (-w / 2, -h / 4, t, h / 2), "c": (w / 2, -h / 4, t, h / 2)}
    for k in SEG7[int(n) % 10]:
        u, v, sw, sh = seg[k]
        if axis == "y": B.box((sw + (t if sw < sh else 0) * 0, 0.12, sh), (x + u, y, z + v), m, 0, solid=False)
        else: B.box((0.12, sw, sh), (x, y + u, z + v), m, 0, solid=False)


def sofa(B, loc, w=4.2, color="#3A6FE8", rz=0.0, tag="sofa"):
    with B.at(loc, rz=rz):
        B.box((w, 1.7, 0.9), (0, 0, 0.55), color, 0.14, tag=tag); B.box((w, 0.5, 1.5), (0, 0.6, 1.3), shade(color, 0.9), 0.14, tag=tag)
        for sx in (-1, 1): B.box((0.5, 1.7, 1.3), (sx * (w / 2 - 0.25), 0, 0.85), shade(color, 0.85), 0.14, tag=tag)
        for sx in (-1, 1): B.box((w * 0.42, 1.2, 0.3), (sx * w * 0.22, -0.15, 1.1), shade(color, 1.12), 0.12, solid=False)


def skyscraper(B, loc, floors=8, w=26, d=22, fh=9.0, night=False):
    """The whole town in ONE building: every floor is a band of its own colour (grey and cracked at the bottom, white and gold at
    the top) with its number on the facade, so a glance tells who lives where. Floor 1 is the TOP."""
    cols = ["#FFF1C4", "#F3E2FF", "#CFE8F7", "#D9F2D0", "#F0E0C0", "#D8C7A8", "#A9A39A", "#6E6A66"]      # floor 1 (top) .. 8 (bottom)
    gold = mat("#FFC93B", rough=0.25, metal=0.9); lit = mat("#FFE28A", emit=3.0)
    with B.at(loc):
        for k in range(floors):
            lvl = floors - k; z0 = k * fh; col = cols[min(len(cols) - 1, int((lvl - 1) * len(cols) / floors))]
            inset = 0.0 if lvl > 1 else 1.2
            B.box((w - inset, d - inset, fh - 0.3), (0, 0, z0 + fh / 2), mat(col, rough=0.8), 0.1, tag="tower")
            B.box((w + 0.9, d + 0.9, 0.5), (0, 0, z0 + fh - 0.1), gold if lvl <= 2 else shade(col, 0.75), 0.05, solid=False)
            rich = 1.0 - (lvl - 1) / max(1, floors - 1)
            nwin = 2 + int(rich * 4); ww = (w * 0.55) / nwin * (0.55 + 0.35 * rich); wh = 2.0 + 3.6 * rich
            glass = lit if (night or lvl <= 2) else mat("#9CCBEA" if lvl < floors - 1 else "#4A4F58", rough=0.15)
            for i in range(nwin):
                u = 2.5 + (i + 0.5) * (w / 2 - 3.5) / nwin
                B.box((ww, 0.25, wh), (u, -d / 2, z0 + fh * 0.5), glass, 0, solid=False)
            digit7(B, lvl, (-w * 0.27, -d / 2 - 0.08, z0 + fh * 0.5), h=fh * 0.55, color="#FFFFFF" if lvl > 2 else "#B8860B")
            if lvl >= floors - 1:                    # the bottom floors: boarded windows, stains
                for i in range(3): B.box((2.2, 0.2, 0.5), (4 + i * 3.0, -d / 2 - 0.05, z0 + 2.2 + i * 1.3), "#4A3B2E", 0, rz=0.2 - 0.2 * i, solid=False)
        top = floors * fh
        B.box((w * 0.5, d * 0.5, 2.5), (0, 0, top + 1.25), mat("#FFFFFF", rough=0.4), 0.1, solid=False); B.box((w * 0.56, d * 0.56, 0.4), (0, 0, top + 2.6), gold, 0.05, solid=False)
        B.cyl(0.25, 9, (0, 0, top + 7), gold, solid=False); B.sphere(0.9, (0, 0, top + 11.8), mat("#FF5A5A", emit=4.0), solid=False)
        B.box((5.0, 0.4, 5.6), (w * 0.2, -d / 2 - 0.1, 2.8), mat("#3A2E26", rough=0.7), 0.05, solid=False)        # the only door
