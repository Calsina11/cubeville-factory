"""1000°C ball vs soap bars (ASMR levels; built on asmr_ball). Video frame 0 is the climax (timeline.story). One Blender scene holds the whole video; frames are rendered one by one.

  python experiments/asmr_soap/scene.py OUTDIR [--frames A-B] [--step N] [--res 720] [--samples 8]
Frames are 1-based like the rest of the factory (frame f = time (f-1)/FPS)."""
import sys, os, math, random, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import bpy, bmesh
from mathutils import Vector, Euler
import build as Bd
from build import mat, box, cyl, sphere, empty, hexcol, Batch, tex_mat, shade
import kit as K
import timeline as TLm
from timeline import TL, FPS, TZ, TH, SLAB, SW, SD, R, PALETTE

TABLE_W, TABLE_D = 8.4, 2.8
CHAR_Y = 1.9


def link(o):
    bpy.context.scene.collection.objects.link(o); return o


def mesh_obj(name, verts, faces, material, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); link(o)
    if material: o.data.materials.append(material)
    return o


def key_vis(o, f_on, f_off):
    """Visible (render) only from frame f_on to f_off-1."""
    for f, v in ((0, False), (f_on, True), (f_off, False)):
        o.hide_render = not v; o.keyframe_insert("hide_render", frame=f)
        o.hide_viewport = not v; o.keyframe_insert("hide_viewport", frame=f)


def fr(t):
    return int(round(t * FPS)) + 1


def inside_span(r):
    """Story-time span of the "inside view" (macro camera): the front half of the tower is cut away so the ball is seen
    boring through the bars. The cold open lives inside the last round's span."""
    return r["contact"] - 0.12, (r["sink_end"] - 0.3 if r["through"] else r["sink_end"] + 2.0)


def key_vis_spans(o, spans):
    """Visible only inside the given [f_on, f_off) frame spans (sorted, not overlapping)."""
    keys = [(0, False)]
    for a, b in spans:
        if b > a: keys += [(a, True), (b, False)]
    for f, v in keys:
        o.hide_render = not v; o.keyframe_insert("hide_render", frame=f)
        o.hide_viewport = not v; o.keyframe_insert("hide_viewport", frame=f)


# ------------------------------------------------------------------ materials
def soap_mat():
    """Glycerine soap: waxy, glossy, a little translucent so the glowing ball shines through the bars.
    Colour comes from the height (one colour per bar), so the tunnel walls show the layers too."""
    m = bpy.data.materials.new("soap"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    k = nt.nodes.new("ShaderNodeMath"); k.operation = 'MULTIPLY_ADD'; k.inputs[1].default_value = 1.0 / SLAB; k.inputs[2].default_value = -TZ / SLAB
    nt.links.new(sep.outputs["Z"], k.inputs[0])
    md = nt.nodes.new("ShaderNodeMath"); md.operation = 'MODULO'; md.inputs[1].default_value = float(len(PALETTE))
    nt.links.new(k.outputs[0], md.inputs[0])
    dv = nt.nodes.new("ShaderNodeMath"); dv.operation = 'DIVIDE'; dv.inputs[1].default_value = float(len(PALETTE))
    nt.links.new(md.outputs[0], dv.inputs[0])
    cr = nt.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = 'CONSTANT'
    el = cr.color_ramp.elements
    el[0].position = 0.0; el[0].color = hexcol(PALETTE[0]); el[1].position = 1.0 / len(PALETTE); el[1].color = hexcol(PALETTE[1])
    for j in range(2, len(PALETTE)):
        e = el.new(j / len(PALETTE)); e.color = hexcol(PALETTE[j])
    nt.links.new(dv.outputs[0], cr.inputs[0])
    nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.28
    b.inputs["Transmission Weight"].default_value = 0.42
    b.inputs["IOR"].default_value = 1.45
    b.inputs["Coat Weight"].default_value = 0.6; b.inputs["Coat Roughness"].default_value = 0.12
    nt.links.new(cr.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.10
    return m


def foam_mat():
    m = bpy.data.materials.new("foam"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol("#FFFFFF"); b.inputs["Roughness"].default_value = 0.3
    b.inputs["Coat Weight"].default_value = 0.5; b.inputs["Coat Roughness"].default_value = 0.1
    b.inputs["Emission Color"].default_value = hexcol("#F4F8FF"); b.inputs["Emission Strength"].default_value = 0.12
    return m


def ball_mat(name):
    """Steel ball whose glow follows blackbody colour; 'heat' (0..1) and 'kelvin' are keyed per frame."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol("#5B5E66"); b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = 0.38
    bb = nt.nodes.new("ShaderNodeBlackbody"); bb.name = "bb"; bb.inputs[0].default_value = 1273
    nt.links.new(bb.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.0
    return m


def puff_mat(name, color, emit=0.0):
    """Soft billboard-ish puff: alpha from object colour alpha × facing falloff (so edges dissolve)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    df = nt.nodes.new("ShaderNodeEmission"); df.inputs["Color"].default_value = hexcol(color); df.inputs["Strength"].default_value = emit
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.55
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.6
    nt.links.new(inv.outputs[0], pw.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], mul.inputs[0]); nt.links.new(oi.outputs["Alpha"], mul.inputs[1])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul.outputs[0], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(df.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    m.blend_method = 'BLEND' if hasattr(m, "blend_method") else None
    return m


# ------------------------------------------------------------------ geometry helpers
def slab_stack(name, n, x, material):
    bm = bmesh.new()
    gap = 0.004
    for k in range(n):
        z0 = TZ + k * SLAB
        rot = random.Random(k * 7 + n).uniform(-0.05, 0.05)
        jx = random.Random(k * 13 + n).uniform(-0.03, 0.03); jy = random.Random(k * 17 + n).uniform(-0.03, 0.03)
        geom = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        for v in geom:
            v.co.x = v.co.x * SW; v.co.y = v.co.y * SD; v.co.z = (v.co.z + 0.5) * (SLAB - gap) + z0 + gap * 0.5
            c, s = math.cos(rot), math.sin(rot)
            v.co.x, v.co.y = v.co.x * c - v.co.y * s + jx, v.co.x * s + v.co.y * c + jy
    # rounded soap edges baked into the mesh (a bevel modifier after the booleans chews the cut faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.02, segments=3, profile=0.5, affect='EDGES')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = False
    o = bpy.data.objects.new(name, me); link(o); o.location.x = x
    o.data.materials.append(material)
    return o


def capsule(name, r, h, material):
    """Cutter: hemisphere at the bottom (origin = lowest point), straight walls going up h."""
    bm = bmesh.new()
    seg, rings = 28, 7
    verts = []
    for j in range(rings + 1):
        a = -math.pi / 2 + (math.pi / 2) * j / rings
        z = r + r * math.sin(a); rr = r * math.cos(a)
        ring = [bm.verts.new((rr * math.cos(2 * math.pi * i / seg), rr * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)]
        verts.append(ring)
    top = [bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), r + h)) for i in range(seg)]
    verts.append(top)
    for j in range(len(verts) - 1):
        for i in range(seg):
            a, b = verts[j][i], verts[j][(i + 1) % seg]; c, d = verts[j + 1][(i + 1) % seg], verts[j + 1][i]
            if j == 0: bm.faces.new((a, c, d)) if False else None
            bm.faces.new((a, b, c, d))
    bm.faces.new(list(reversed(top)) if False else top)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); link(o)
    o.data.materials.append(material)
    o.hide_render = True; o.display_type = 'WIRE'
    return o


def annulus(name, r0, r1, z, material, seg=40):
    vs, fs = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        vs += [(r0 * math.cos(a), r0 * math.sin(a), 0), (r1 * math.cos(a), r1 * math.sin(a), 0)]
    for i in range(seg):
        j = (i + 1) % seg
        fs.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    o = mesh_obj(name, vs, fs, material); o.location.z = z
    return o


# ------------------------------------------------------------------ the workshop
def build_set(sc):
    B = Batch(); W, D, H = 20, 9.0, 8.5
    wd = bpy.data.worlds.new("world"); sc.world = wd; wd.use_nodes = True
    bg = wd.node_tree.nodes["Background"]; bg.inputs[0].default_value = hexcol("#2A2F45"); bg.inputs[1].default_value = 0.25
    K.room(B, W, D, H, wall=tex_mat("bricks", "#5B4A44", "#4A3C37", scale=0.9, axis="y", c3="#2F2725"),
           side=mat("#3B3436", rough=0.95), floor=tex_mat("planks", "#6E5038", "#5E4430", scale=1.2), ceiling="#26242A", trim="#2E2A2C")
    # pegboard with tools behind the hero
    B.box((7.0, 0.12, 3.4), (-1.2, D - 0.1, 4.3), tex_mat("noise", "#B9915F", "#A8804F", scale=2, rough=0.8), 0.02, solid=False)
    rnd = random.Random(4)
    for k in range(9):
        x = -4.2 + k * 0.75
        kind = k % 3; col = ("#C8323C", "#3A6FE8", "#FFD43B", "#8E95A3")[k % 4]
        if kind == 0:  # wrench
            B.box((0.14, 0.08, 1.2), (x, D - 0.22, 4.4 + rnd.uniform(-0.3, 0.3)), "#9AA0AA", 0.02, solid=False)
        elif kind == 1:  # screwdriver
            B.box((0.18, 0.1, 0.5), (x, D - 0.22, 4.8), col, 0.04, solid=False); B.box((0.05, 0.05, 0.7), (x, D - 0.22, 4.2), "#C9CED6", 0, solid=False)
        else:  # hammer
            B.box((0.1, 0.1, 1.0), (x, D - 0.22, 4.3), "#8A5A33", 0.02, solid=False); B.box((0.5, 0.18, 0.22), (x, D - 0.25, 4.85), "#4A4E58", 0.04, solid=False)
    # heavy-duty shelf on the right with jars and boxes
    K.shelf_unit(B, (6.2, D - 0.8, 0), w=4.2, h=6.0, levels=4, rnd=random.Random(9), frame="#3A3F4A", solid=False)
    # the furnace on the left: where every ball gets heated
    with B.at((-6.0, D - 1.6, 0)):
        B.box((2.6, 2.4, 3.2), (0, 0, 1.6), mat("#3A3F4A", rough=0.6, metal=0.4), 0.08, solid=False)
        B.box((1.5, 0.12, 1.1), (0, -1.22, 1.9), mat("#FF7A1A", emit=14.0), 0.03, solid=False)          # glowing mouth
        B.box((1.9, 0.14, 0.18), (0, -1.24, 2.55), "#23232C", 0.03, solid=False); B.box((1.9, 0.14, 0.18), (0, -1.24, 1.3), "#23232C", 0.03, solid=False)
        B.cyl(0.35, 4.6, (0.6, 0.4, 5.3), mat("#2E3038", rough=0.5, metal=0.6), n=12, solid=False)        # chimney
        for k in range(3): B.sphere(0.22, (-0.6 + k * 0.6, -0.6, 3.42), mat("#FF6A10", emit=6.0), solid=False, n=10)   # balls waiting
    K.point((-6.0, D - 3.4, 2.0), color="#FF8A3A", energy=900, radius=0.8)
    # warning sign + clock
    B.box((1.6, 0.06, 1.1), (2.9, D - 0.08, 5.0), mat("#FFD43B", rough=0.5), 0.03, solid=False)
    B.box((1.2, 0.07, 0.12), (2.9, D - 0.12, 5.0), "#23232C", 0, solid=False); B.box((0.12, 0.07, 0.7), (2.9, D - 0.12, 5.1), "#23232C", 0, solid=False)
    K.clock(B, (4.3, D - 0.1, 6.6), r=0.55)
    # industrial lamps
    for x in (-3.0, 3.0): K.ceiling_lamp(B, (x, 1.0, H), night=True, color="#FFE2B0", drop=2.0, shade_col="#2E3038")
    # the work table: thick butcher block
    leg = mat("#3A3F4A", rough=0.5, metal=0.5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.box((0.22, 0.22, TZ - TH), (sx * (TABLE_W / 2 - 0.35), sy * (TABLE_D / 2 - 0.3), (TZ - TH) / 2), leg, 0.03, solid=False)
    B.box((TABLE_W - 0.6, 0.12, 0.12), (0, TABLE_D / 2 - 0.3, 0.5), leg, 0.02, solid=False)
    B.flush("set")
    top = box("tabletop", (TABLE_W, TABLE_D, TH), (0, 0, TZ - TH / 2), None, material=tex_mat("planks", "#C8935A", "#B98450", scale=1.6, rough=0.55, axis="x"))
    # lights: warm key from above-front-left, cool rim behind, soft fill
    key = K._light("AREA", "key", (-2.5, -3.5, 9.0), energy=1600, color="#FFE6C4", size=4.0); K.aim(key, (0, 0.5, TZ))
    rim = K._light("AREA", "rim", (3.5, 6.5, 7.5), energy=1400, color="#9FB8FF", size=3.0); K.aim(rim, (0, 1.5, 3.5))
    fill = K._light("AREA", "fill", (4.0, -9.0, 4.5), energy=500, color="#D8E4FF", size=6.0); K.aim(fill, (0, 0, 3.0))
    return top


# ------------------------------------------------------------------ the hero
def build_hero(sc):
    rig = Bd.character("hero", (0, CHAR_Y, 0), skin="#F6C27E", shirt="#3A3F4A", pants="#2F4A7A", hat="#FFD43B", hat_style="helmet",
                       hair="#3A2A1E", expr="grin", shoes="#2E2E3A", variant=2)
    # safety goggles + apron
    n = rig["neck"]; t = rig["torso"]
    box("goggleband", (1.62, 0.08, 0.16), (0, -0.62, 1.02), "#23232C", n, 0.03)
    for sx in (-0.33, 0.33): box("goggle", (0.5, 0.1, 0.34), (sx, -0.68, 1.02), None, n, 0.06, mat("#9FE3FF", rough=0.1, emit=0.15))
    box("apron", (1.5, 0.06, 1.5), (0, -0.46, 0.7), None, t, 0.04, mat("#8A5A33", rough=0.8))
    return rig


def arm_angles(d):
    """Euler (x, 0, z) for a shoulder so the arm (rest direction -Z) points along unit vector d."""
    dz = max(-0.999, min(0.999, d.z))
    th = -math.acos(-dz); s = math.sin(th)
    ph = math.atan2(-d.x / s, d.y / s)
    return th, ph


def tongs_obj():
    m = mat("#2E3038", rough=0.35, metal=0.9)
    bm = bmesh.new()
    for sx in (-1, 1):   # two arms from origin to -Z (unit length), opening at the tip
        g = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        for v in g:
            z = (v.co.z - 0.5)    # 0..-1
            v.co.x = v.co.x * 0.05 + sx * (0.03 + 0.14 * -z)
            v.co.y = v.co.y * 0.06; v.co.z = z
    me = bpy.data.meshes.new("tongs"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("tongs", me); link(o); o.data.materials.append(m)
    return o


# ------------------------------------------------------------------ main build
def build(args):
    sc = Bd.setup_scene()
    random.seed(1)
    table = build_set(sc)
    rig = build_hero(sc)
    ice = soap_mat(); foam_m = foam_mat(); foam_me = foam_mesh()
    ctx_foam = []
    char = mat("#1A1210", rough=0.9)
    cut_mat = char
    cutters = bpy.data.collections.new("cutters"); sc.collection.children.link(cutters)
    bt = table.modifiers.new("holes", 'BOOLEAN'); bt.operation = 'DIFFERENCE'; bt.operand_type = 'COLLECTION'; bt.collection = cutters
    bt.solver = 'EXACT'
    try: bt.material_mode = 'TRANSFER'
    except Exception: pass
    steam_m = puff_mat("steam", "#F4F8FF", emit=0.9)
    smoke_m = puff_mat("smoke", "#8C8884", emit=0.35)
    water_m = mat("#FFE3F1", rough=0.12, coat=1.0)
    tongs = tongs_obj()
    F_END = TLm.FRAMES + 1
    sh = {s: rig["arm" + s] for s in ("L", "R")}
    bpy.context.view_layer.update()
    ctx = dict(rig=rig, rounds=[], tongs=tongs, puffs=[])
    frnd = random.Random(21)
    rnd = random.Random(7)
    for r in TL:
        i = r["i"]; xs = r["x"]
        f0, f1 = fr(r["t0"]), fr(r["t1"])
        stack = slab_stack(f"stack{i}", r["n"], xs, ice)
        cutter = capsule(f"cut{i}", R * 1.1, 8.0, cut_mat)
        bs = stack.modifiers.new("melt", 'BOOLEAN'); bs.operation = 'DIFFERENCE'; bs.object = cutter; bs.solver = 'EXACT'
        key_vis(stack, f0, f1)
        # inside view: a box that removes the front half of the tower (parked far away outside the macro shot)
        half = box(f"half{i}", (SW + 1.0, 3.0, r["n"] * SLAB + 2.0), (xs, -60.0, TZ + (r["n"] * SLAB + 2.0) / 2 + 0.0005), None, material=ice)
        half.hide_render = True; half.display_type = 'WIRE'
        hs = stack.modifiers.new("half", 'BOOLEAN'); hs.operation = 'DIFFERENCE'; hs.object = half; hs.solver = 'EXACT'
        m0, m1 = (fr(t) for t in inside_span(r))
        for f, y in ((m0 - 1, -60.0), (m0, -1.5), (m1 - 1, -1.5), (m1, -60.0)):
            half.location.y = y; half.keyframe_insert("location", frame=f)
        foam(ctx, r, foam_m, foam_me, frnd, f0, f1, half)
        bm = ball_mat(f"ball{i}")
        ball = bpy.data.objects.new(f"ball{i}", bpy.data.meshes.new(f"ballm{i}")); link(ball)
        bmm = bmesh.new(); bmesh.ops.create_uvsphere(bmm, u_segments=32, v_segments=16, radius=R); bmm.to_mesh(ball.data); bmm.free()
        for p in ball.data.polygons: p.use_smooth = True
        ball.data.materials.append(bm)
        glow = K._light("POINT", f"glow{i}", (0, 0, 0), energy=0, color="#FF8A3A", shadow_soft_size=R * 0.9)
        f_ball_end = F_END if (i == len(TL) - 1) else f1
        key_vis(ball, f0, f_ball_end); key_vis(glow, f0, f_ball_end)
        # cutter into the table collection only once the ball reaches the wood
        if r["through"]:
            cutters.objects.link(cutter)
        # puddle
        pud = cyl(f"puddle{i}", 1.0, 0.012, (xs, 0, TZ + 0.006), water_m, n=32)
        key_vis(pud, 0, 0)     # no puddle: soap turns into lather, not water
        # char ring + ember ring on the table (through rounds)
        if r["through"]:
            ring = annulus(f"char{i}", R * 1.1, R * 1.9, TZ + 0.004, char); ring.location.x = xs
            emb_m = mat("#FF5A10", emit=0.0); emb_m.name = f"ember{i}"
            emb = annulus(f"ember{i}", R * 1.1, R * 1.45, TZ + 0.006, emb_m); emb.location.x = xs
            fb = fr(r["sink_end"]) - 2
            key_vis(ring, fb, 10 ** 6); key_vis(emb, fb, fr(r["burn_end"]) + 45)
            eb = emb_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
            for f, v in ((fb, 0.0), (fb + 8, 9.0), (fr(r["burn_end"]), 6.0), (fr(r["burn_end"]) + 44, 0.0)):
                eb.default_value = v; eb.keyframe_insert("default_value", frame=f)
            # grow the char ring a little
            for f, s in ((fb, 0.7), (fr(r["burn_end"]), 1.0)):
                ring.scale = (s, s, 1); ring.keyframe_insert("scale", frame=f)
        ctx["rounds"].append(dict(r=r, stack=stack, cutter=cutter, ball=ball, glow=glow, bm=bm, pud=pud))
        # per-frame animation of ball, cutter, glow, puddle
        bsdf = bm.node_tree.nodes["Principled BSDF"]; bb = bm.node_tree.nodes["bb"]
        for f in range(f0, f_ball_end + 1):
            t = (f - 1) / FPS
            z = TLm.ball_z(r, t)
            x = xs; y = 0.0
            if r["through"] and r["floor"] and t > r["floor"]:   # rolls a little towards the camera on the floor
                y = -min(0.9, (t - r["floor"]) * 0.7)
            ball.location = (x, y, z); ball.keyframe_insert("location", frame=f)
            ball.rotation_euler = (0.0, 0.0, t * 0.4); ball.keyframe_insert("rotation_euler", frame=f)
            T = TLm.temp(r, t)
            k = max(0.0, min(1.0, (T - 300) / 700))
            bb.inputs[0].default_value = T + 273; bb.inputs[0].keyframe_insert("default_value", frame=f)
            bsdf.inputs["Emission Strength"].default_value = 2.2 * k ** 1.5; bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
            glow.location = (x, y - 0.0, z); glow.keyframe_insert("location", frame=f)
            glow.data.energy = 140 * k ** 1.8; glow.data.keyframe_insert("energy", frame=f)
            glow.data.color = tuple(blackbody_rgb(T + 273)); glow.data.keyframe_insert("color", frame=f)
            # cutter bottom follows the ball bottom once it touches the ice
            if t < r["contact"] - 0.02:
                cz = 60.0
            elif r["through"] and r["floor"] and z < TZ - TH - R - 0.05:
                cz = TZ - TH - 0.6         # parked below the table: the hole stays forever
            else:
                cz = z - R - 0.015
            cutter.location = (x, 0.0, cz); cutter.keyframe_insert("location", frame=f)
            dmelt = TLm.depth(r, t)
            ps = 0.30 + 0.62 * min(1.0, dmelt / 10.0) ** 0.6 if dmelt > 0 else 0.0
            pud.scale = (max(0.001, ps), max(0.001, ps), 1); pud.keyframe_insert("scale", frame=f)
        if r["through"]:
            for f in range(f_ball_end + 1, F_END + 1, 30):   # keep the cutter parked
                cutter.location = (xs, 0, TZ - TH - 0.6); cutter.keyframe_insert("location", frame=f)
        # steam and smoke
        puffs(ctx, r, steam_m, smoke_m, rnd)
        bubbles(ctx, r, rnd)
    # the hero: arm reaching each round, tongs, face, head
    animate_hero(ctx, sc)
    for o in bpy.data.objects:   # cutters & per-frame keys: constant interpolation is exact
        if o.animation_data and o.animation_data.action and o.name.startswith(("cut",)):
            pass
    cameras(ctx, sc)
    return sc, ctx


def foam_mesh():
    me = bpy.data.meshes.new("foamblob"); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me


def foam(ctx, r, material, me, rnd, f0, f1, halfcut):
    """Lather: a mound that swells around the hole plus hundreds of small blobs that pop up while the soap boils,
    pile up and spill down the sides. The front half disappears with the bars during the inside view."""
    xs = r["x"]; n = r["n"]; top = r["top"]; last = not r["through"]
    m0, m1 = (fr(t) for t in inside_span(r))
    grow = min(1.0, 0.3 + n / 12.0)
    # base mound: squashed torus around the hole, grows with the melted depth
    bpy.ops.mesh.primitive_torus_add(major_radius=R * 1.42, minor_radius=0.10, major_segments=40, minor_segments=10, location=(xs, 0, top))
    ring = bpy.context.active_object; ring.name = "foamring"; ring.data.materials.append(material)
    for p in ring.data.polygons: p.use_smooth = True
    key_vis(ring, fr(r["contact"]) + 2, f1)
    hb = ring.modifiers.new("half", 'BOOLEAN'); hb.operation = 'DIFFERENCE'; hb.object = halfcut; hb.solver = 'EXACT'
    span = r["sink_end"] - r["contact"]
    for u in (0.0, 0.05, 0.15, 0.3, 0.5, 0.75, 1.0):
        g = (0.25 + 0.75 * u ** 0.6) * grow
        ring.scale = (0.85 + 0.25 * g, 0.80 + 0.14 * g, 0.5 + 1.7 * g); ring.keyframe_insert("scale", frame=fr(r["contact"] + u * span))
    count = int(min(520, 70 + 18 * n)) + (120 if last else 0)
    t_end = r["sink_end"] + (1.2 if last else 0.0)
    for j in range(count):
        u = rnd.random() ** 1.3
        tb = r["contact"] + 0.03 + u * (t_end - r["contact"] - 0.2)
        ang = rnd.uniform(0, 2 * math.pi)
        rad = R * 1.12 + abs(rnd.gauss(0, 0.10)) + 0.08 * u
        size = rnd.choice((0.022, 0.028, 0.035, 0.035, 0.045, 0.06, 0.08)) * rnd.uniform(0.8, 1.2) * (1 + 0.35 * u)
        px, py = rad * math.cos(ang), rad * math.sin(ang)
        z = top + size * 0.4 + rnd.uniform(0.02, 0.26) * grow * (0.3 + 0.7 * u) * math.exp(-abs(rad - R * 1.42) / 0.16)
        o = bpy.data.objects.new("foam", me); link(o)
        if not me.materials: me.materials.append(material)
        fb = fr(tb)
        hx, hy = SW / 2 - 0.01, SD / 2 - 0.01
        runner = abs(px) > hx or abs(py) > hy
        fy = py
        o.location = (xs + px * 0.85, py * 0.85, top + size * 0.3); o.keyframe_insert("location", frame=fb)
        o.scale = (0.001,) * 3; o.keyframe_insert("scale", frame=fb)
        if not runner:
            o.location = (xs + px, py, z); o.keyframe_insert("location", frame=fb + 8)
            o.scale = (size, size, size * 0.85); o.keyframe_insert("scale", frame=fb + 6)
        else:      # spills over the edge and slides down the side of the tower
            k = min(hx / max(abs(px), 1e-6), hy / max(abs(py), 1e-6))
            ex, ey = px * k, py * k
            if abs(abs(ex) - hx) < 1e-4: ex += math.copysign(size * 0.45, ex)
            else: ey += math.copysign(size * 0.45, ey)
            fy = ey
            o.location = (xs + ex, ey, top - size * 0.2); o.keyframe_insert("location", frame=fb + 12)
            o.scale = (size, size, size); o.keyframe_insert("scale", frame=fb + 6)
            drop = max(0.02, min(n * SLAB - size, rnd.uniform(0.05, 0.25) + rnd.uniform(0.2, 1.4) * (0.3 + u)))
            slide = rnd.uniform(1.6, 3.6)
            o.location = (xs + ex, ey, top - drop); o.keyframe_insert("location", frame=fb + 12 + int(slide * FPS))
            o.scale = (size * 0.9, size * 0.9, size * 1.8); o.keyframe_insert("scale", frame=fb + 12 + int(slide * FPS))
        if fy < 0.03: key_vis_spans(o, [(f0, m0), (m1, f1)])     # front half: not there while the tower is cut open
        else: key_vis(o, f0, f1)


def bubbles(ctx, r, rnd):
    """Soap bubbles that float up out of the tunnel (drawn in post from their projected position)."""
    xs = r["x"]; last = not r["through"]
    t = r["contact"] + 0.05; t_end = r["sink_end"] + (2.0 if last else 0.3)
    while t < t_end:
        h = TLm.heat(r, min(t, r["sink_end"] - 0.01))
        rate = (2.0 + 10 * h) * (1.5 if last else 1.0) * min(1.0, 0.45 + r["n"] / 12.0)
        ang = rnd.uniform(0, 6.28); rr = rnd.uniform(0, 0.3)
        p0 = (xs + rr * math.cos(ang), rr * math.sin(ang) * 0.6, r["top"] + 0.08)
        v = (rnd.uniform(-0.35, 0.35), rnd.uniform(-0.3, 0.05), rnd.uniform(0.35, 0.95))
        rad = rnd.uniform(0.045, 0.13)
        ctx["puffs"].append(dict(kind="bubble", t0=t, life=rnd.uniform(1.3, 3.0), p0=p0, v=v, s0=rad, s1=rad, a=1.0, ph=rnd.uniform(0, 6.28)))
        t += rnd.expovariate(rate)


def blackbody_rgb(k):
    """Approximate blackbody colour (Tanner Helland) normalised, k in kelvin."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = (99.47 * math.log(t) - 161.1) if t <= 66 else 288.1 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5 * math.log(t - 10) - 305.0)
    c = [max(0, min(255, v)) / 255 for v in (r, g, b)]
    return c


def puffs(ctx, r, steam_m, smoke_m, rnd):
    """Steam from the hole while the ice boils; smoke while the table chars. Each puff: one sphere with keyed alpha."""
    xs = r["x"]
    events = []
    t = r["contact"]; t_end = r["sink_end"] + (2.5 if not r["through"] else 0.0)
    while t < t_end:
        h = TLm.heat(r, t)
        rate = 1.5 + 7 * h
        if t - r["contact"] < 0.3: rate += 22      # the first touch: a burst
        if rate > 0: events.append(("steam", t))
        t += 1.0 / max(rate, 1e-3) * rnd.uniform(0.6, 1.4)
    if r["through"]:
        t = r["sink_end"]
        while t < r["burn_end"] + 0.8:
            events.append(("smoke", t)); t += rnd.uniform(0.05, 0.11)
        t = r["floor"]
        while t < r["t1"]:
            events.append(("smokef", t)); t += rnd.uniform(0.12, 0.25)
    for kind, t0 in events:
        life = rnd.uniform(1.2, 2.2) if kind == "steam" else rnd.uniform(1.4, 2.4)
        if kind == "steam":
            z0 = r["top"] + 0.05
            p0 = Vector((xs + rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12), z0))
            v = Vector((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.2, 0.1), rnd.uniform(0.7, 1.4)))
            s0, s1 = rnd.uniform(0.1, 0.16), rnd.uniform(0.45, 0.8); a = rnd.uniform(0.4, 0.75) * (0.4 + 0.6 * TLm.heat(r, t0))
        elif kind == "smoke":
            ang = rnd.uniform(0, 6.28)
            p0 = Vector((xs + 0.15 * math.cos(ang), 0.15 * math.sin(ang), r["top"] + 0.05))
            v = Vector((rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.1), rnd.uniform(0.6, 1.1)))
            s0, s1 = 0.12, rnd.uniform(0.5, 0.8); a = rnd.uniform(0.35, 0.55)
        else:
            bz = TLm.ball_z(r, t0)
            p0 = Vector((xs + rnd.uniform(-0.1, 0.1), -min(0.9, (t0 - r["floor"]) * 0.7), bz + 0.2))
            v = Vector((rnd.uniform(-0.15, 0.15), 0, rnd.uniform(0.5, 0.8)))
            s0, s1 = 0.1, 0.5; a = 0.4 * max(0.0, 1 - (t0 - r["floor"]) / 2.0)
        ctx["puffs"].append(dict(kind=kind, t0=t0, life=life, p0=tuple(p0), v=tuple(v), s0=s0, s1=s1, a=a, ph=rnd.uniform(0, 6.28)))


def puff_state(p, t):
    u = (t - p["t0"]) / p["life"]
    if u <= 0 or u >= 1: return None
    pos = Vector(p["p0"]) + Vector(p["v"]) * (u * p["life"]) + Vector((0.18 * math.sin(u * 5 + p["ph"]), 0, 0)) * u
    if p["kind"] == "bubble":     # grows out of the foam, wobbles up, pops in its last frames (alpha < 0 = popping)
        return pos, p["s0"] * min(1.0, u / 0.08) ** 0.5, (1.0 if u < 1 - 0.07 / p["life"] else -1.0)
    s = p["s0"] + (p["s1"] - p["s0"]) * (u ** 0.6)
    al = p["a"] * min(1.0, u / 0.12) * (1 - u) ** 1.3
    return pos, s, al


def project_puffs(sc, cam, ctx, t):
    from bpy_extras.object_utils import world_to_camera_view
    out = []
    right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
    for p in ctx["puffs"]:
        st = puff_state(p, t)
        if not st: continue
        pos, s, al = st
        c = world_to_camera_view(sc, cam, pos)
        if c.z <= 0.05: continue
        e = world_to_camera_view(sc, cam, pos + right * s)
        rad = math.hypot(e.x - c.x, (e.y - c.y))
        out.append([round(c.x, 4), round(1 - c.y, 4), round(rad, 4), round(al, 3), p["kind"][0], round(c.z, 2)])
    # where the ball is on screen (for glow bloom in post)
    return out


def animate_hero(ctx, sc):
    rig = ctx["rig"]; tongs = ctx["tongs"]
    root = rig["root"]; neck = rig["neck"]
    face = {}
    shR = rig["armR"]; shL = rig["armL"]
    bpy.context.view_layer.update()
    # which shoulder is on +x?
    right_x = shR.matrix_world.translation.x - root.matrix_world.translation.x
    arm, off_x = (shR, right_x) if right_x < 0 else (shL, shL.matrix_world.translation.x - root.matrix_world.translation.x)
    for rd in ctx["rounds"]:
        r = rd["r"]; xs = r["x"]
        f0, f1 = fr(r["t0"]), fr(r["t1"])
        # stand so the reaching shoulder is just beside the stack (camera-side right of it)
        rx = max(-3.0, min(3.0, xs + 1.05 - off_x))
        for f in (f0, f1 - 1):
            root.location = (rx, CHAR_Y, 0); root.keyframe_insert("location", frame=f)
        fr_rel = fr(r["release"])
        for f in range(f0, f1):
            t = (f - 1) / FPS
            root.location = (rx, CHAR_Y, 0)
            bpy.context.scene.frame_set(f) if False else None
            # shoulder world position (no root rotation; torso static enough)
            shw = Vector((rx + off_x, CHAR_Y, 0)) + Vector((0, 0, 3.1))
            bz = TLm.ball_z(r, min(t, r["release"]))
            ball = Vector((xs, 0, bz + R + 0.02))
            d = (ball - shw).normalized()
            if t <= r["release"] + 0.05:
                th, ph = arm_angles(d)
            else:   # arm comes back down to a relaxed watching pose
                u = min(1.0, (t - r["release"] - 0.05) / 0.6); u = u * u * (3 - 2 * u)
                th0, ph0 = arm_angles(d)
                th, ph = th0 * (1 - u) + (-0.5) * u, ph0 * (1 - u)
            arm.rotation_euler = (th, 0, ph); arm.keyframe_insert("rotation_euler", frame=f)
            other = shL if arm is shR else shR
            other.rotation_euler = (-0.25 if t > r["release"] else -0.1, 0, 0); other.keyframe_insert("rotation_euler", frame=f)
            # head looks at the ball
            bzn = TLm.ball_z(r, t)
            hv = Vector((xs, 0, bzn)) - Vector((rx, CHAR_Y, 4.3))
            pitch = math.atan2(-hv.z, math.hypot(hv.x, hv.y)) * 0.8
            yaw = math.atan2(hv.x, -hv.y) * 0.7
            neck.rotation_euler = (max(-0.2, min(0.55, pitch)), 0, max(-0.6, min(0.6, yaw))); neck.keyframe_insert("rotation_euler", frame=f)
            # expressions
            if t < r["contact"]: e = "grin" if r["i"] < 3 else "smug"
            elif t < r["sink_end"]: e = "shock" if (t - r["contact"]) < (0.8 if r["through"] else 5.0) else ("happy" if r["through"] else "neutral")
            elif r["through"]: e = "shock"
            else: e = "shock" if t < r["sink_end"] + 2.5 else "laugh"
            face[f] = e
        # tongs from the hand to the ball while holding; after the release they follow the hand
    Bd.key_faces(rig, face, 1, TLm.FRAMES + 1)
    # tongs: evaluate the hand position per frame
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
    hand = rig["handR"] if arm is shR else rig["handL"]
    for rd in ctx["rounds"]:
        r = rd["r"]; xs = r["x"]
        f0, f1 = fr(r["t0"]), fr(r["t1"])
        L = None
        for f in range(f0, min(f1, fr(r["release"]) + 30)):
            t = (f - 1) / FPS
            sc.frame_set(f)
            hw = hand.matrix_world.translation.copy()
            if t <= r["release"]:
                ball = Vector((xs, 0, TLm.ball_z(r, t)))
                dvec = ball - hw
                L = dvec.length + R * 0.4
                dirn = dvec.normalized()
            else:
                sw = (arm.matrix_world.translation.copy())
                dirn = (hw - sw).normalized()
                dirn = (dirn + Vector((0, -0.3, 0.2))).normalized()
            tongs.location = hw
            tongs.rotation_euler = dirn.to_track_quat('-Z', 'Y').to_euler()
            tongs.scale = (1, 1, L or 1.0)
            for p in ("location", "rotation_euler", "scale"): tongs.keyframe_insert(p, frame=f)
        tongs.hide_render = False; tongs.keyframe_insert("hide_render", frame=f0)
        tongs.hide_render = True; tongs.keyframe_insert("hide_render", frame=min(f1, fr(r["release"]) + 30))


def cameras(ctx, sc):
    def cam(name, lens):
        c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); link(c); c.data.lens = lens
        c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 24 * 16 / 9 * 0.5 * 2
        c.data.sensor_width = 24
        return c
    camW = cam("camW", 32); camM = cam("camM", 55); camB = cam("camB", 30)
    camU = cam("camU", 30); camT = cam("camT", 34); camC = cam("camC", 36)
    for c in (camW, camM, camB, camU, camT, camC):
        c.data.dof.use_dof = True; c.data.dof.aperture_fstop = 2.0 if c in (camM, camB) else 4.0
    ctx["cams"] = dict(W=camW, M=camM, B=camB, U=camU, T=camT, C=camC)
    lastr = ctx["rounds"][-1]["r"]
    torch = K.spot((lastr["x"], -0.1, lastr["top"] + 2.2), (lastr["x"], 0, TZ), color="#FFF4E0", energy=0, size=0.22, blend=0.6)
    for f, e in ((1, 0), (fr(lastr["t1"] - TLm.TUNNEL_SHOT) - 1, 0), (fr(lastr["t1"] - TLm.TUNNEL_SHOT), 200)):
        torch.data.energy = e; torch.data.keyframe_insert("energy", frame=f)
    for fc in torch.data.animation_data.action.fcurves if hasattr(torch.data.animation_data.action, "fcurves") else []:
        for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    sched = []
    for rd in ctx["rounds"]:
        r = rd["r"]; xs = r["x"]
        sched.append((r["t0"], "W")); sched.append((r["contact"] - 0.12, "M"))
        if r["through"]:
            sched.append((r["sink_end"] - 0.3, "B")); sched.append((r["burn_end"] - 0.12, "U"))
        else:
            sched.append((r["sink_end"] + 2.0, "W")); sched.append((r["t1"] - TLm.TUNNEL_SHOT, "T"))
    ctx["sched"] = sched
    for rd in ctx["rounds"]:
        r = rd["r"]; xs = r["x"]
        f0, f1 = fr(r["t0"]), fr(r["t1"])
        for f in range(f0, f1 + 1):
            t = (f - 1) / FPS
            bz = TLm.ball_z(r, min(t, r["sink_end"]))
            # wide: whole stack + hero, slow push
            u = (t - r["t0"]) / (r["t1"] - r["t0"])
            cx = xs + 0.6
            zt = TZ + (r["top"] - TZ) * 0.5 + 0.7
            dist = 6.6 + (r["top"] - TZ) * 1.5 - 0.9 * u
            camW.location = (cx + 1.2, -dist, zt + 1.1); K.aim(camW, (cx, 0.6, zt))
            camW.data.dof.focus_distance = dist
            # macro: side-ish close-up that rides down with the ball
            zf = max(TZ + 0.25, min(r["top"] + 0.4, bz))
            camM.location = (xs - 1.1, -3.1, zf + 0.7); K.aim(camM, (xs, 0, zf - 0.05))
            camM.data.dof.focus_distance = (Vector((xs, -0.5, zf)) - camM.location).length
            # burn: high angle on the table hole
            camB.location = (xs - 0.3, -1.75, r["top"] + 2.5); K.aim(camB, (xs, 0.05, TZ + 0.1))
            camB.data.dof.focus_distance = (Vector((xs, 0, r["top"])) - camB.location).length
            # under the table: the ball drops out of the wood and hits the floor
            camU.location = (xs + 0.9, -5.6, 0.9); K.aim(camU, (xs, 0.0, 1.25))
            camU.data.dof.focus_distance = (Vector((xs, -0.4, 0.6)) - camU.location).length
            # the last seconds: straight down the rainbow tunnel (slow push in)
            ut = max(0.0, min(1.0, (t - (r["t1"] - TLm.TUNNEL_SHOT)) / TLm.TUNNEL_SHOT))
            camT.location = (xs + 0.05, -0.5, r["top"] + 2.5 - 0.5 * ut); K.aim(camT, (xs, 0.0, TZ + 0.3))
            camT.data.dof.focus_distance = 2.4
            # cold open (frame 0 of the video): low three-quarter view of the tower melting, hero shocked behind it
            uc = max(0.0, min(1.0, (t - TLm.COLD_AT) / TLm.COLD))
            camC.location = (xs - 1.1 + 0.2 * uc, -4.05 + 0.4 * uc, TZ + 1.5); K.aim(camC, (xs + 0.22, 0.2, TZ + 1.5))
            camC.data.dof.focus_distance = (Vector((xs, -0.4, TZ + 1.3)) - camC.location).length
            for c in (camW, camM, camB, camU, camT, camC):
                c.keyframe_insert("location", frame=f); c.keyframe_insert("rotation_euler", frame=f); c.data.dof.keyframe_insert("focus_distance", frame=f)


def cam_at(ctx, t):
    cur = "W"
    for ts, c in ctx["sched"]:
        if t >= ts: cur = c
    return ctx["cams"][cur]


def render_settings(sc, res, samples):
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
    sc.cycles.samples = samples; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.04
    sc.cycles.max_bounces = 8; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 6; sc.cycles.transparent_max_bounces = 12; sc.cycles.volume_bounces = 0
    sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
    sc.cycles.sample_clamp_indirect = 4.0; sc.cycles.sample_clamp_direct = 30.0
    sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; sc.cycles.denoising_prefilter = 'ACCURATE'
    sc.cycles.seed = 0; sc.cycles.use_animated_seed = True
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = res, res * 16 // 9
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 93
    sc.render.fps = FPS


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--frames", default=None)
    ap.add_argument("--list", default=None, help="comma separated frames"); ap.add_argument("--res", type=int, default=720)
    ap.add_argument("--samples", type=int, default=10); ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--json-only", action="store_true"); ap.add_argument("--nopuffs", action="store_true")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    sc, ctx = build(a)
    render_settings(sc, a.res, a.samples)
    if a.list: frames = [int(x) for x in a.list.split(",")]
    elif a.frames:
        lo, hi = (int(x) for x in a.frames.split("-")); frames = list(range(lo, hi + 1, a.step))
    else: frames = list(range(1, TLm.FRAMES + 1, a.step))
    import time
    for f in frames:
        t0 = time.time()
        ts, cold = TLm.story_f(f)
        sc.frame_set(fr(ts)); sc.camera = ctx["cams"]["C"] if cold else cam_at(ctx, ts)
        sc.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        if not a.nopuffs:
            import json
            json.dump(project_puffs(sc, sc.camera, ctx, ts), open(os.path.join(a.out, f"f{f:05d}.json"), "w"))
        if a.json_only: continue
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
