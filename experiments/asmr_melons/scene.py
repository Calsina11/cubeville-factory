"""6 WEAPONS vs WATERMELONS (ASMR levels). Same hero and range as experiments/asmr_guns; the last weapon is a bazooka.

  python experiments/asmr_melons/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]

Nothing is keyframed: apply(t) poses every object from timeline.state(t) right before each frame is rendered."""
import sys, os, math, random, argparse, json, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


GS = _load("guns_scene", os.path.join(HERE, "..", "asmr_guns", "scene.py"))      # helpers, the guns, the hero's stances
T = _load("melons_timeline", os.path.join(HERE, "timeline.py"))
import bpy, bmesh
from mathutils import Vector, Euler, Matrix
import build as Bd
from build import mat, box, cyl, hexcol, empty, Batch, tex_mat
import kit as K

base = GS.base; link = base.link
show, smooth, set_tree, inst, ico, lathe_mesh, recoil_env, arm_to = GS.show, GS.smooth, GS.set_tree, GS.inst, GS.ico, GS.lathe_mesh, GS.recoil_env, GS.arm_to
FPS = T.FPS; Z0 = T.Z0; SP = T.SP; TZ = T.TABLE_Z; BY = T.BOARD_Y; NB = T.NB
RX, RY, RZ = T.RX, T.RY, T.RZ
G = 18.0; PI = math.pi
Y0T, Y1T = -0.9, (NB - 1) * SP + 0.9      # the table
BC = Vector((0.0, 0.3, Z0))               # where the rocket goes off
STANCE = dict(GS.STANCE); STANCE["bazooka"] = dict(yaw=0.85, grip=(0.42, -0.42, 3.42), x=0.42, dy=-0.6)


# ------------------------------------------------------------------ materials
def melon_mat():
    """One material for whole melons and for every piece: the colour comes from the 'rest' attribute (the point's
    place inside the unit melon): red flesh with seeds, a pale ring, then the striped green rind."""
    m = bpy.data.materials.new("melon"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Lk = nt.links
    b = N["Principled BSDF"]
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "rest"
    ln = N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; Lk.new(at.outputs["Vector"], ln.inputs[0])
    ramp = N.new("ShaderNodeValToRGB"); cr = ramp.color_ramp; cr.interpolation = 'LINEAR'
    cr.elements[0].position = 0.0; cr.elements[0].color = hexcol("#D8182E")
    cr.elements[1].position = 0.80; cr.elements[1].color = hexcol("#F0344A")
    for pos, col in ((0.86, "#FF9AA0"), (0.90, "#F4F0C8"), (0.945, "#CFE89A")): e = cr.elements.new(pos); e.color = hexcol(col)
    Lk.new(ln.outputs["Value"], ramp.inputs[0])
    # seeds: dark dots scattered through the flesh
    vor = N.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 7.5; Lk.new(at.outputs["Vector"], vor.inputs["Vector"])
    sd = N.new("ShaderNodeMath"); sd.operation = 'LESS_THAN'; sd.inputs[1].default_value = 0.13; Lk.new(vor.outputs["Distance"], sd.inputs[0])
    r1 = N.new("ShaderNodeMath"); r1.operation = 'LESS_THAN'; r1.inputs[1].default_value = 0.76; Lk.new(ln.outputs["Value"], r1.inputs[0])
    r2 = N.new("ShaderNodeMath"); r2.operation = 'GREATER_THAN'; r2.inputs[1].default_value = 0.30; Lk.new(ln.outputs["Value"], r2.inputs[0])
    s1 = N.new("ShaderNodeMath"); s1.operation = 'MULTIPLY'; Lk.new(sd.outputs[0], s1.inputs[0]); Lk.new(r1.outputs[0], s1.inputs[1])
    s2 = N.new("ShaderNodeMath"); s2.operation = 'MULTIPLY'; Lk.new(s1.outputs[0], s2.inputs[0]); Lk.new(r2.outputs[0], s2.inputs[1])
    flesh = N.new("ShaderNodeMixRGB"); flesh.inputs[2].default_value = hexcol("#1A0E0C"); Lk.new(s2.outputs[0], flesh.inputs[0]); Lk.new(ramp.outputs["Color"], flesh.inputs[1])
    # rind: stripes that run from end to end (around the long axis, Y)
    sep = N.new("ShaderNodeSeparateXYZ"); Lk.new(at.outputs["Vector"], sep.inputs[0])
    an = N.new("ShaderNodeMath"); an.operation = 'ARCTAN2'; Lk.new(sep.outputs["X"], an.inputs[0]); Lk.new(sep.outputs["Z"], an.inputs[1])
    noi = N.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 5.0; Lk.new(at.outputs["Vector"], noi.inputs["Vector"])
    nm = N.new("ShaderNodeMath"); nm.operation = 'MULTIPLY'; nm.inputs[1].default_value = 5.0; Lk.new(noi.outputs[0], nm.inputs[0])
    am = N.new("ShaderNodeMath"); am.operation = 'MULTIPLY'; am.inputs[1].default_value = 7.0; Lk.new(an.outputs[0], am.inputs[0])
    ad = N.new("ShaderNodeMath"); ad.operation = 'ADD'; Lk.new(am.outputs[0], ad.inputs[0]); Lk.new(nm.outputs[0], ad.inputs[1])
    sn = N.new("ShaderNodeMath"); sn.operation = 'SINE'; Lk.new(ad.outputs[0], sn.inputs[0])
    st = N.new("ShaderNodeMath"); st.operation = 'GREATER_THAN'; st.inputs[1].default_value = 0.15; Lk.new(sn.outputs[0], st.inputs[0])
    rind = N.new("ShaderNodeMixRGB"); rind.inputs[1].default_value = hexcol("#4FA83C"); rind.inputs[2].default_value = hexcol("#17512A"); Lk.new(st.outputs[0], rind.inputs[0])
    isr = N.new("ShaderNodeMath"); isr.operation = 'GREATER_THAN'; isr.inputs[1].default_value = 0.975; Lk.new(ln.outputs["Value"], isr.inputs[0])
    col = N.new("ShaderNodeMixRGB"); Lk.new(isr.outputs[0], col.inputs[0]); Lk.new(flesh.outputs[0], col.inputs[1]); Lk.new(rind.outputs[0], col.inputs[2])
    Lk.new(col.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.3
    try: b.inputs["Coat Weight"].default_value = 0.6; b.inputs["Coat Roughness"].default_value = 0.1
    except Exception: pass
    return m


def fire_mat():
    """Fireball blobs: the object's colour is what glows, its alpha is how hot it still is (0 = cold dark smoke)."""
    m = bpy.data.materials.new("fire"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Lk = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); oi = N.new("ShaderNodeObjectInfo")
    em = N.new("ShaderNodeEmission"); mu = N.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = 1.15
    Lk.new(oi.outputs["Alpha"], mu.inputs[0]); Lk.new(mu.outputs[0], em.inputs["Strength"]); Lk.new(oi.outputs["Color"], em.inputs["Color"])
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (0.02, 0.018, 0.018, 1)
    ad = N.new("ShaderNodeAddShader"); Lk.new(em.outputs[0], ad.inputs[0]); Lk.new(df.outputs[0], ad.inputs[1]); Lk.new(ad.outputs[0], out.inputs["Surface"])
    return m


# ------------------------------------------------------------------ the range (as in asmr_guns, but the table can be blown up)
def build_range(sc, ctx):
    K.outdoor_light(sc, "day")
    B = Batch(); rnd = random.Random(5)
    sand = tex_mat("noise", "#D9B37A", "#C89F66", scale=0.5, rough=0.95)
    B.box((260, 260, 0.2), (0, 40, -0.1), sand, 0, solid=False)
    try:
        K.mountains(B, rnd, y=150, n=7, color="#B98F6E"); K.clouds(B, rnd, "day")
    except Exception as e: print("bg", e)
    berm = tex_mat("noise", "#B88958", "#A67848", scale=0.35, rough=1.0)
    for k in range(9):
        x = -16 + k * 4; B.sphere(5.5 + rnd.uniform(-0.8, 1.2), (x + rnd.uniform(-1, 1), BY + 9 + rnd.uniform(-0.6, 0.6), -1.2), berm, scale=(1.3, 0.9, 1.05 + rnd.uniform(-0.1, 0.25)), n=14, solid=False)
    for sx in (-1, 1):
        for k in range(12):
            y = -12 + k * 4.2; B.sphere(3.2 + rnd.uniform(-0.5, 0.8), (sx * (13.5 + rnd.uniform(-0.6, 0.6)), y, -1.3), berm, scale=(0.9, 1.5, 0.9 + rnd.uniform(-0.1, 0.2)), n=12, solid=False)
    for k in range(26):
        x = rnd.choice((-1, 1)) * rnd.uniform(3.2, 10.0); y = rnd.uniform(-9, BY + 3)
        if rnd.random() < 0.6: K.rock(B, (x, y, 0), s=rnd.uniform(0.3, 0.9), color=rnd.choice(("#A89684", "#96826E", "#B7A590")))
        else: K.bush(B, (x, y, 0), s=rnd.uniform(0.5, 0.9), color=rnd.choice(("#8FA34F", "#A2A85A", "#7E9448")))
    cg = mat("#4E9A55", rough=0.7)
    for (x, y, s) in ((-9.5, 21.0, 1.0), (7.2, 11.0, 1.25), (8.5, 4.5, 0.85), (6.4, 1.0, 0.9)):
        with B.at((x, y, 0), scale=s):
            B.cyl(0.45, 4.2, (0, 0, 2.1), cg, n=10, solid=False); B.sphere(0.45, (0, 0, 4.2), cg, n=10, solid=False)
            for sx, hz in ((-1, 2.0), (1, 2.7)):
                B.cyl(0.26, 1.0, (sx * 0.7, 0, hz), cg, n=8, rot=(0, PI / 2, 0), solid=False)
                B.cyl(0.26, 1.3, (sx * 1.15, 0, hz + 0.65), cg, n=8, solid=False); B.sphere(0.26, (sx * 1.15, 0, hz + 1.3), cg, n=8, solid=False)
    wood = tex_mat("planks", "#B98450", "#A6733F", scale=1.4, rough=0.6, axis="y"); steel = mat("#3A3F4A", rough=0.45, metal=0.6)
    for k in range(0, 20, 5):
        with B.at((2.2, k * 0.8, 0)):
            B.box((0.08, 0.08, 1.3), (0, 0, 0.65), "#6B4A2E", 0.01, solid=False); B.box((0.7, 0.06, 0.45), (0, 0, 1.45), mat("#FFD43B", rough=0.5), 0.02, solid=False)
            B.box((0.5, 0.07, 0.08), (0, -0.01, 1.45), "#23232C", 0, solid=False)
    for sx, y in ((4.2, -2.0), (-4.6, BY + 1.0), (4.6, BY + 1.0)):
        B.cyl(0.06, 6.0, (sx, y, 3.0), "#C9CED6", n=8, solid=False); B.box((1.3, 0.04, 0.8), (sx + 0.68, y, 5.5), mat("#E0202A", rough=0.6), 0.01, solid=False)
    HY = T.HERO_Y
    with B.at((2.9, HY + 0.3, 0)):
        B.box((2.2, 3.4, 0.14), (0, 0, 2.3), wood, 0.02, solid=False)
        for sx in (-0.9, 0.9):
            for sy in (-1.5, 1.5): B.box((0.14, 0.14, 2.24), (sx, sy, 1.12), "#6B4A2E", 0.01, solid=False)
        for k in range(3): B.box((0.5, 0.32, 0.26), (-0.5 + rnd.uniform(-0.1, 0.1), -1.2 + k * 0.45, 2.5), mat(("#5C7A3A", "#C9A227", "#5C7A3A")[k], rough=0.6), 0.03, solid=False)
    try:
        K.crate(B, (5.6, HY + 1.6, 0), s=1.0, rnd=rnd); K.crate(B, (5.7, HY + 1.5, 1.05), s=0.8, rnd=rnd); K.crate(B, (6.6, HY + 0.4, 0), s=0.9, rnd=rnd)
    except Exception as e: print("crate", e)
    bag = mat("#B7A27A", rough=0.95)
    for r_ in range(3):
        for k in range(4 - r_): B.sphere(0.5, (-3.6 + k * 0.85 + r_ * 0.42, HY + 2.2, 0.28 + r_ * 0.46), bag, scale=(0.85, 0.5, 0.46), n=10, solid=False)
    B.cyl(0.62, 1.8, (4.9, HY - 1.4, 0.9), mat("#2F6FD6", rough=0.4, metal=0.4), n=16, solid=False)
    for hz in (0.5, 1.3): B.cyl(0.64, 0.06, (4.9, HY - 1.4, hz), mat("#1E4A99", rough=0.4, metal=0.5), n=16, solid=False)
    B.box((5.2, 0.14, 5.4), (0, BY + 1.7, 2.7), tex_mat("planks", "#E6D2A8", "#DCC698", scale=1.1, rough=0.8, axis="x"), 0.02, solid=False)
    for sx in (-2.3, 2.3): B.box((0.2, 0.2, 5.8), (sx, BY + 1.9, 2.9), "#6B4A2E", 0.02, solid=False)
    # the bazooka's rack, next to the bench (the camera visits it before level 1)
    with B.at(RACK):
        for sx in (-1.3, 1.3):
            B.box((0.14, 0.14, 2.5), (sx, 0, 1.25), "#6B4A2E", 0.01, solid=False)
            for sy in (-0.2, 0.2): B.box((0.12, 0.1, 0.5), (sx, sy, 2.62), "#6B4A2E", 0.01, solid=False)
        B.box((2.9, 0.12, 0.12), (0, 0, 0.6), "#6B4A2E", 0.01, solid=False)
        B.box((1.5, 0.05, 0.55), (0, -0.1, 1.55), mat("#E0202A", rough=0.5), 0.02, solid=False)
        B.box((1.2, 0.06, 0.1), (0, -0.13, 1.55), mat("#FFD43B", rough=0.5), 0.0, solid=False)
    B.flush("range")
    # the long table: separate planks and trestles, so the bazooka can throw them
    g = random.Random(9); parts = []; NPK = 10; seg = (Y1T - Y0T) / NPK
    for k in range(NPK):
        y = Y0T + (k + 0.5) * seg
        o = box(f"plank{k}", (1.25, seg - 0.02, 0.14), (0, 0, 0), None, None, 0.02, wood)
        parts.append(dict(o=o, p0=Vector((0, y, TZ - 0.07)), w=(g.uniform(-7, 7), g.uniform(-9, 9), g.uniform(-4, 4)), jx=g.uniform(-1, 1), up=g.uniform(0.8, 1.25), cache={}))
    for k in range(6):
        y = Y0T + 0.5 + k * (Y1T - Y0T - 1.0) / 5
        e = empty(f"trestle{k}", (0, 0, 0))
        for sx in (-1, 1): box("tl", (0.1, 0.1, TZ - 0.14), (sx * 0.5, 0, 0), None, e, 0.01, steel)
        box("tb", (1.1, 0.08, 0.08), (0, 0, 0.6 - (TZ - 0.14) / 2), None, e, 0.01, steel)
        parts.append(dict(o=e, p0=Vector((0, y, (TZ - 0.14) / 2)), w=(g.uniform(-5, 5), g.uniform(-3, 3), g.uniform(-6, 6)), jx=g.uniform(-1, 1), up=g.uniform(0.5, 0.9), cache={}, low=True))
    ctx["table"] = parts
    sc_m = mat("#6B5440", rough=1.0)
    ctx["scorch"] = cyl("scorch", 1.0, 0.012, (0, BC.y + 1.5, 0.012), sc_m, n=28); ctx["scorch"].visible_shadow = False


RACK = (4.9, T.HERO_Y + 3.6, 0)


# ------------------------------------------------------------------ melons
NCH, ND, NJ, NBIT = 12, 22, 8, 4      # chunks, juice drops, trickle drops and rind bits per melon


def unit_piece(planes, seg=28, rings=14):
    """The unit melon cut by planes [(point, normal)]: keeps the side the normals point AWAY from, caps the cuts.
    Returns (mesh, centroid). Vertices are re-centred on the centroid; 'rest' keeps where each one was in the melon."""
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    for f in bm.faces: f.smooth = True
    for co, no in planes:
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=co, plane_no=no, clear_outer=True, clear_inner=False)
        edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if edges:
            fl = bmesh.ops.edgeloop_fill(bm, edges=edges)
            for f in fl.get("faces", []): f.smooth = False
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    n = max(1, len(bm.verts)); c = Vector((0, 0, 0))
    for v in bm.verts: c += v.co
    c /= n
    rest = [v.co.copy() for v in bm.verts]
    for v in bm.verts: v.co -= c
    me = bpy.data.meshes.new("mpiece"); bm.to_mesh(me); bm.free()
    at = me.attributes.new("rest", 'FLOAT_VECTOR', 'POINT')
    for i, r in enumerate(rest): at.data[i].vector = r
    return me, c


def build_melons(ctx):
    mm = melon_mat(); ctx["melon_mat"] = mm
    whole, _ = unit_piece([]); whole.materials.append(mm)
    g = random.Random(4)
    halves = []
    for sx in (-1, 1):
        me, c = unit_piece([(Vector((0.02 * sx, 0, 0)), Vector((-sx, 0.06, 0.1)))]); me.materials.append(mm); halves.append((me, c, sx))
    chunks = []      # 2 (x) * 3 (y) * 2 (z) wedges, cut a little crooked
    ycuts = (-0.36, 0.33)
    for sx in (-1, 1):
        for iy in range(3):
            for sz in (-1, 1):
                pl = [(Vector((0, 0, 0)), Vector((-sx, g.uniform(-0.15, 0.15), g.uniform(-0.2, 0.2)))), (Vector((0, 0, 0.05 * sz)), Vector((g.uniform(-0.2, 0.2), g.uniform(-0.15, 0.15), -sz)))]
                if iy > 0: pl.append((Vector((0, ycuts[iy - 1], 0)), Vector((g.uniform(-0.12, 0.12), -1, g.uniform(-0.12, 0.12)))))
                if iy < 2: pl.append((Vector((0, ycuts[iy], 0)), Vector((g.uniform(-0.12, 0.12), 1, g.uniform(-0.12, 0.12)))))
                me, c = unit_piece(pl, seg=20, rings=10); me.materials.append(mm); chunks.append((me, c))
    bits = []
    for j in range(NBIT):
        a = j * 2 * PI / NBIT + 0.4; d = Vector((math.cos(a), g.uniform(-0.4, 0.4), math.sin(a))).normalized()
        me, c = unit_piece([(d * 0.80, -d), (Vector((0, 0, 0)), d.cross(Vector((0, 1, 0))).normalized()), (d * 0.3 + Vector((0, 0.18, 0)), Vector((0, 1, 0))), (d * 0.3 - Vector((0, 0.18, 0)), Vector((0, -1, 0)))], seg=20, rings=10)
        me.materials.append(mm); bits.append((me, c))
    juice = mat("#D3142C", rough=0.08, coat=1.0); hole_m = mat("#5E0A16", rough=0.35); hole_in = mat("#F2485A", rough=0.3)
    drop_me = ico("dropsrc", 1.0, juice, sub=2).data; bpy.data.objects.remove(bpy.data.objects["dropsrc"])
    ctx["drop_me"] = drop_me; ctx["juice"] = juice
    ring = mat("#8A5A33", rough=0.7)
    mel = []
    S = Vector((RX, RY, RZ))
    for k in range(NB):
        y = k * SP; g = random.Random(200 + k); roll = g.uniform(0, 6.28)
        c0 = Vector((0, y, Z0))
        cyl(f"ring{k}", 0.3, 0.05, (0, y, TZ + 0.025), ring, n=14)      # the little stand that keeps it from rolling
        body = inst(f"mel{k}", whole); body.location = c0; body.scale = S; body.rotation_euler = (0, roll, 0)
        hv = []
        for me, c, sx in halves:
            o = inst(f"half{k}_{sx}", me); o.scale = S; hv.append(dict(o=o, c=c, sx=sx))
        ch = []
        for j, (me, c) in enumerate(chunks):
            o = inst(f"ch{k}_{j}", me); o.scale = S; o.visible_shadow = True
            d = Vector((c.x, c.y * 0.5, c.z)); d = d.normalized() if d.length > 1e-4 else Vector((0, 0, 1))
            ch.append(dict(o=o, c=c, d=d, sp=g.uniform(2.4, 5.6), vy=g.uniform(0.4, 2.6), up=g.uniform(0.6, 2.8), w=(g.uniform(-9, 9), g.uniform(-9, 9), g.uniform(-9, 9)),
                           bl=(g.uniform(-1, 1), g.uniform(-0.6, 1.0), g.uniform(0.75, 1.3))))
        bt = []
        for j, (me, c) in enumerate(bits):
            o = inst(f"bit{k}_{j}", me); o.scale = S * 0.9; o.visible_shadow = False
            bt.append(dict(o=o, c=c, v=Vector((c.x * g.uniform(3, 6), g.uniform(-2.0, 3.5), abs(c.z) * 3 + g.uniform(1.5, 4.0))), w=(g.uniform(-12, 12), g.uniform(-12, 12), g.uniform(-12, 12))))
        holes = []
        for side in (-1, 1):      # entry (towards the shooter) and exit
            e = empty(f"hole{k}_{side}", (0, y + side * (RY - 0.012), Z0))
            cyl("ho", 1.0, 0.03, (0, 0, 0), hole_m, e, n=14, rot=(PI / 2, 0, 0)); cyl("hi", 0.6, 0.034, (0, 0, 0), mat("#2A0408", rough=0.5), e, n=12, rot=(PI / 2, 0, 0))
            if side > 0:
                for q in range(7):
                    a = q * 2 * PI / 7 + g.uniform(-0.3, 0.3); r = g.uniform(1.0, 1.55)
                    box("hp", (0.5, 0.05, 0.34), (r * math.cos(a), 0.01, r * math.sin(a)), None, e, 0.02, hole_in, rot=(0, -a, 0))
            for c_ in e.children_recursive: c_.visible_shadow = False
            holes.append(e)
        drops = []
        for d in range(ND):
            o = inst(f"jd{k}_{d}", drop_me); o.visible_shadow = False
            a = g.uniform(0, 2 * PI); el = g.uniform(-0.2, 1.0); sp = g.uniform(1.5, 7.0)
            v = Vector((sp * math.cos(a) * math.cos(el * 0.9), g.uniform(-1.0, 3.4), sp * (0.25 + abs(math.sin(el))) * (1 if el > 0 else -0.4)))
            p0 = Vector((g.uniform(-0.6, 0.6) * RX, g.uniform(-0.6, 0.6) * RY, g.uniform(-0.5, 0.6) * RZ))
            drops.append(dict(o=o, v=v, p0=p0, r=g.uniform(0.035, 0.1) * (1.6 if d < 5 else 1.0), cone=Vector((g.uniform(-0.9, 0.9), g.uniform(3.0, 8.0), g.uniform(-0.5, 1.4)))))
        jets = [dict(o=inst(f"mj{k}_{d}", drop_me), ph=d / NJ, r=g.uniform(0.035, 0.06), j=g.uniform(-0.15, 0.15)) for d in range(NJ)]
        for jd in jets: jd["o"].visible_shadow = False
        pud = cyl(f"mpud{k}", 1.0, 0.01, (g.uniform(-0.08, 0.08), y, TZ + 0.006), juice, n=20); pud.visible_shadow = False
        puffs = [dict(d0=g.uniform(0, 0.02), life=g.uniform(0.3, 0.7), v=Vector((g.uniform(-2.2, 2.2), g.uniform(-0.6, 2.2), g.uniform(-0.3, 2.6))), s0=g.uniform(0.1, 0.18), s1=g.uniform(0.4, 0.75), a=g.uniform(0.1, 0.2)) for _ in range(10)]
        mel.append(dict(k=k, y=y, c0=c0, roll=roll, body=body, halves=hv, chunks=ch, bits=bt, holes=holes, drops=drops, jets=jets, pud=pud, puffs=puffs, cache={}))
    ctx["melons"] = mel


def floor_at(x, y):
    return TZ + 0.02 if (abs(x) < 0.6 and Y0T < y < Y1T) else 0.03


def ground(x, y):
    return 0.03


def land(cache, key, p0, v, floor_fn, g=G):
    if key in cache: return cache[key]
    t = 0.0; p = Vector(p0); dt = 0.01
    while t < 5.0:
        t += dt; q = Vector((p0[0] + v[0] * t, p0[1] + v[1] * t, p0[2] + v[2] * t - 0.5 * g * t * t))
        if v[2] - g * t < 0 and q.z <= floor_fn(q.x, q.y): q.z = floor_fn(q.x, q.y); p = q; break
        p = q
    cache[key] = (t, p); return cache[key]


def fly(cache, key, p0, v, tau, floor_fn=floor_at):
    tl, pl = land(cache, key, p0, v, floor_fn)
    if tau >= tl: return pl, True, tl
    return Vector((p0[0] + v[0] * tau, p0[1] + v[1] * tau, p0[2] + v[2] * tau - 0.5 * G * tau * tau)), False, tau


def sc3(v, s):
    return Vector((v.x * s.x, v.y * s.y, v.z * s.z))


def apply_melon(ctx, b, tau, mode, L, puffs):
    k = b["k"]; y = b["y"]; li = L["i"]; c0 = b["c0"]; S = Vector((RX, RY, RZ))
    hit = tau is not None and mode != "none"
    e = T.energy(L, k) if hit else 0.0
    T0 = 0.008 / max(0.5, e) if hit else 0.0      # the instant it swells before it gives
    gone = hit and mode in ("crack", "burst", "blast") and tau >= T0
    body = b["body"]; show(body, not gone)
    if not gone:
        s = 1.0; wob = 0.0; dy = 0.0
        if hit and mode in ("crack", "burst", "blast"): s = 1 + 0.22 * (tau / T0)
        elif hit: wob = 0.07 * e * math.exp(-tau / 0.22) * math.sin(tau * 55); dy = (0.05 if mode == "stop" else 0.02) * e * math.exp(-tau / 0.3)
        body.scale = S * s; body.location = c0 + Vector((0, dy, 0)); body.rotation_euler = (wob, b["roll"], 0)
    tb = (tau - T0) if gone else 0.0
    # holes (hole / stop)
    cal = {"pistol": 0.07, "deagle": 0.1, "smg": 0.07, "ak": 0.075, "sniper": 0.11}.get(L["gun"], 0.08)
    for side, h in zip((-1, 1), b["holes"]):
        on = hit and mode in ("hole", "stop") and (side < 0 or (mode == "hole" and tau > 0.004))
        set_tree(h, on)
        if on:
            r = cal * (1.0 if side < 0 else 1.9) * min(1.0, 0.4 + tau / 0.01); h.scale = (r, 1, r)
    # crack: two halves fall open on the table
    for hd in b["halves"]:
        o = hd["o"]; on = hit and mode == "crack" and gone
        show(o, on)
        if on:
            sx = hd["sx"]; amax = 1.32 + 0.1 * sx
            a = 0.5 * 55 * e * tb * tb + 1.2 * tb
            if a > amax:      # it lands and rocks
                t_l = (-1.2 + math.sqrt(1.44 + 110 * e * amax)) / (55 * e); u = tb - t_l
                a = amax - 0.16 * math.exp(-u / 0.12) * abs(math.sin(u * 16))
            piv = Vector((0, y, TZ + 0.05)); R = Matrix.Rotation(sx * a, 4, 'Y')
            cen = c0 + sc3(hd["c"], S) + Vector((sx * 0.02, 0, 0))
            o.location = piv + R @ (cen - piv) + Vector((sx * 0.25 * min(1.0, tb / 0.15), 0, 0)); o.rotation_euler = (0, sx * a, 0)
    # burst / blast: the wedges fly
    for cd in b["chunks"]:
        o = cd["o"]; on = gone and mode in ("burst", "blast")
        show(o, on)
        if not on: continue
        p0 = c0 + sc3(cd["c"], S)
        if mode == "blast":
            away = Vector((p0.x - BC.x, p0.y - BC.y + 1.2, 0)); dist = away.length; away = away.normalized() if dist > 1e-3 else Vector((0, 1, 0))
            pw = 1.0 / (1 + 0.05 * k)
            v = Vector((cd["bl"][0] * 5.5 + cd["d"].x * 4.5, away.y * 3.0 + cd["bl"][1] * 3.0, (9.5 + 5.5 * cd["d"].z) * cd["bl"][2])) * pw
            fl = ground
        else:
            sp = cd["sp"] * e
            v = Vector((sp * cd["d"].x, cd["vy"] * e + sp * cd["d"].y * 0.6, sp * abs(cd["d"].z) * 0.9 + cd["up"] * e))
            fl = floor_at
        p, rest, tr = fly(b["cache"], ("c", li, id(o)), p0, v, tb, fl)
        o.location = p; o.rotation_euler = (cd["w"][0] * tr, cd["w"][1] * tr, cd["w"][2] * tr)
    # rind bits (crack and hole exits)
    for bd in b["bits"]:
        o = bd["o"]; on = hit and ((mode == "crack" and gone) or (mode == "hole" and tau > 0.004))
        show(o, on)
        if not on: continue
        tt = tb if mode == "crack" else tau - 0.004
        if mode == "hole": p0 = c0 + Vector((bd["c"].x * 0.1, RY, bd["c"].z * 0.1)); v = Vector((bd["v"].x * 0.35, 2.5 + bd["v"].y * 0.5, bd["v"].z * 0.4)) * e; o.scale = Vector((RX, RY, RZ)) * 0.3
        else: p0 = c0 + sc3(bd["c"], Vector((RX, RY, RZ))); v = bd["v"] * e * 0.8; o.scale = Vector((RX, RY, RZ)) * 0.55
        p, rest, tr = fly(b["cache"], ("b", li, id(o)), p0, v, tt)
        o.location = p; o.rotation_euler = (bd["w"][0] * tr, bd["w"][1] * tr, bd["w"][2] * tr)
    # juice drops
    for dd in b["drops"]:
        o = dd["o"]; on = hit
        if on:
            if mode in ("burst", "blast", "crack"):
                td = tb; on = gone
                v = dd["v"] * e * (0.55 if mode == "crack" else 1.0); p0 = c0 + dd["p0"]
                if mode == "blast": v = Vector((v.x * 1.4, v.y, abs(v.z) * 1.6 + 5.0))
            elif mode == "hole":
                td = tau - 0.004; on = td > 0
                v = dd["cone"] * e; p0 = c0 + Vector((dd["p0"].x * 0.1, RY, dd["p0"].z * 0.1))
            else:      # stop: a little splash back from the entry
                td = tau; v = Vector((dd["cone"].x, -dd["cone"].y * 0.35, dd["cone"].z)) * e; p0 = c0 + Vector((dd["p0"].x * 0.1, -RY, dd["p0"].z * 0.1))
                on = id(o) % 2 == 0
        if on:
            p, rest, _ = fly(b["cache"], ("d", li, id(o)), p0, v, td, ground if mode == "blast" else floor_at)
            if rest: on = False
        show(o, on)
        if not on: continue
        vel = Vector((v.x, v.y, v.z - G * td)); grow = min(1.0, 0.35 + td / 0.05); st_ = 1 + min(2.2, vel.length * 0.16)
        o.location = p; o.rotation_euler = vel.to_track_quat('Z', 'Y').to_euler(); o.scale = (dd["r"] * grow, dd["r"] * grow, dd["r"] * grow * st_)
    # the juice that keeps running out of a hole
    leak = hit and mode in ("hole", "stop")
    for jd in b["jets"]:
        o = jd["o"]; on = False
        if leak:
            strength = max(0.15, math.exp(-tau / 2.5)) * min(1.0, tau / 0.02); side = 1 if mode == "hole" else -1
            T_f = 0.4; age = ((tau * 2.4 + jd["ph"]) % 1.0) * T_f
            if tau * 2.4 + jd["ph"] >= 1.0 or age < tau:
                v0 = Vector((jd["j"] * 0.5, side * 2.4 * strength, 0.4 * strength))
                p = Vector((0, y + side * RY, Z0)) + v0 * age + Vector((0, 0, -0.5 * G * age * age))
                if p.z > floor_at(p.x, p.y):
                    on = True; vel = v0 + Vector((0, 0, -G * age))
                    o.location = p; o.rotation_euler = vel.to_track_quat('Z', 'Y').to_euler(); o.scale = (jd["r"], jd["r"], jd["r"] * (1.5 + vel.length * 0.12))
        show(o, on)
    pud = b["pud"]; pv = hit and mode != "blast" and (gone or leak)
    show(pud, pv)
    if pv:
        if leak: s = 0.1 + 0.28 * min(1.0, tau / 1.5); pud.location = (0, y + (1 if mode == "hole" else -1) * (RY + 0.2), TZ + 0.006)
        else: s = (0.25 + 0.45 * min(1.0, tb / 0.5)) * (0.8 + 0.4 * e); pud.location = (pud.location.x, y, TZ + 0.006)
        pud.scale = (min(0.6, s), s * 1.15, 1)
    # mist
    if gone and mode != "crack":
        for pf in (b["puffs"][:2] if mode == "blast" else b["puffs"]):
            u = (tb - pf["d0"]) / pf["life"]
            if 0 < u < 1:
                pos = c0 + pf["v"] * e * pf["life"] * (1 - (1 - u) ** 2) * 0.9
                puffs.append((pos, pf["s0"] + (pf["s1"] * (0.6 + 0.5 * e) - pf["s0"]) * u ** 0.6, pf["a"] * min(1.0, u / 0.08) * (1 - u) ** 1.2, "j"))
    elif hit and tau < 0.25 and mode in ("hole", "stop", "crack"):
        u = tau / 0.25; side = 1 if mode == "hole" else -1
        for j in range(3): puffs.append((Vector((0, y + side * (RY + 0.1 + 0.35 * u), Z0 + 0.06 * j)), 0.1 + 0.25 * u, 0.4 * (1 - u), "j"))


# ------------------------------------------------------------------ the bazooka, its rocket and the explosion
def build_bazooka(parent=None, name="gun_bazooka"):
    """Local frame like the other guns: the hand holds the origin, the tube runs along -Y (it rests on the shoulder)."""
    g = empty(name, (0, 0, 0), parent)
    ol = mat("#5B6B3A", rough=0.5, metal=0.2); dk = mat("#2A2D26", rough=0.5, metal=0.5); wd = mat("#8A5A33", rough=0.6); ye = mat("#FFD43B", rough=0.5)
    z = 0.42
    GS.gcyl(g, 0.19, 3.9, -0.35, z, ol, n=18)
    GS.gcyl(g, 0.26, 0.5, -2.45, z, ol, n=18, r2=0.19); GS.gcyl(g, 0.3, 0.6, 1.85, z, dk, n=18, r2=0.2)      # flared muzzle, venturi at the back
    for yy in (-1.9, -0.9, 0.5, 1.3): GS.gcyl(g, 0.205, 0.08, yy, z, dk, n=18)
    GS.gcyl(g, 0.2, 0.3, -1.4, z, ye, n=18)
    GS.gbox(g, (0.16, 0.26, 0.5), (0, 0.04, 0.0), wd, 0.04, rot=(0.2, 0, 0)); GS.gbox(g, (0.16, 0.24, 0.46), (0, -1.0, 0.02), wd, 0.04, rot=(-0.15, 0, 0))
    GS.gbox(g, (0.3, 0.9, 0.16), (0, 0.5, 0.16), dk, 0.05)      # shoulder rest
    GS.gbox(g, (0.06, 0.4, 0.3), (0.2, -0.6, 0.72), dk, 0.02); GS.gbox(g, (0.05, 0.05, 0.22), (0.2, -1.7, 0.72), dk, 0.0)      # sights
    return g, -2.7, None, -1.0


def build_rocket(ctx):
    e = empty("rocket")
    ol = mat("#4E5E34", rough=0.4, metal=0.3); dk = mat("#2A2D26", rough=0.5, metal=0.6); cu = mat("#C8743A", rough=0.3, metal=1.0); red = mat("#E0202A", rough=0.4)
    pr = [(0.0, 0.0), (0.035, -0.02), (0.05, -0.16), (0.16, -0.48), (0.17, -0.62), (0.16, -0.72), (0.07, -0.95), (0.06, -1.9), (0.045, -1.95), (0.0, -1.95)]
    me = lathe_mesh("rocket_body", pr, seg=20, cap=False); me.materials.append(ol)
    o = inst("rocket_b", me); o.parent = e; o.rotation_euler = (-PI / 2, 0, 0)
    cyl("rk_tip", 0.036, 0.1, (0, -0.06, 0), cu, e, n=12, rot=(PI / 2, 0, 0)); cyl("rk_band", 0.172, 0.05, (0, -0.55, 0), red, e, n=20, rot=(PI / 2, 0, 0))
    for q in range(4):
        a = q * PI / 2 + PI / 4; box("rk_fin", (0.02, 0.36, 0.22), (0.14 * math.cos(a), -1.75, 0.14 * math.sin(a)), None, e, 0.0, dk, rot=(0, -a + PI / 2, 0))
    fm = mat("#FFB040", emit=14.0); fc = mat("#FFF0B0", emit=30.0)
    f1 = cyl("rk_flame", 0.1, 1.0, (0, -2.45, 0), fm, e, r2=0.0, n=10, rot=(-PI / 2, 0, 0)); f2 = cyl("rk_core", 0.05, 0.55, (0, -2.2, 0), fc, e, r2=0.0, n=8, rot=(-PI / 2, 0, 0))
    for c in e.children_recursive: c.visible_shadow = False
    set_tree(e, False); ctx["rocket"] = dict(o=e, flame=f1, core=f2)


def build_boom(ctx):
    fm = fire_mat(); g = random.Random(31); blobs = []
    for j in range(26):
        near = j < 12
        if near: off = Vector((g.uniform(-1.3, 1.3), g.uniform(-1.0, 2.6), g.uniform(-0.8, 1.6))); R = g.uniform(0.9, 1.7) if j else 2.2; d0 = g.uniform(0, 0.012) if j else 0.0
        else:      # the fire runs down the table
            yy = 2.0 + (j - 12) * (Y1T - 2.0) / 13; off = Vector((g.uniform(-0.7, 0.7), yy, g.uniform(-0.3, 0.9))); R = g.uniform(0.7, 1.3) * (1.15 - 0.4 * (j - 12) / 13); d0 = 0.006 * yy / SP + g.uniform(0, 0.01)
        if j == 0: off = Vector((0, 0.6, 0.3))
        o = ico(f"boom{j}", 1.0, fm, sub=3, bump=0.07, seed=j); o.visible_shadow = False
        o.rotation_euler = (g.uniform(0, 6), g.uniform(0, 6), g.uniform(0, 6))
        blobs.append(dict(o=o, off=off, R=R, d0=d0, rise=g.uniform(1.8, 4.2), life=g.uniform(0.5, 0.8), cool=g.uniform(0.2, 0.75), gain=g.uniform(0.75, 1.7), dr=Vector((g.uniform(-0.8, 0.8), g.uniform(-0.3, 0.9), 0))))
    ctx["boom"] = blobs
    ctx["boom_l"] = K._light("POINT", "booml", tuple(BC), energy=0, color="#FFB050", shadow_soft_size=2.0)
    dm = mat("#3B332C", rough=1.0); deb = []
    for j in range(30):      # dirt and splinters
        o = box(f"deb{j}", (g.uniform(0.08, 0.3), g.uniform(0.08, 0.5), g.uniform(0.05, 0.14)), (0, 0, -5), None, None, 0.0, dm if j % 3 else mat("#A6733F", rough=0.7)); o.visible_shadow = False
        a = g.uniform(0, 2 * PI); sp = g.uniform(3, 11)
        deb.append(dict(o=o, p0=BC + Vector((g.uniform(-0.8, 0.8), g.uniform(-0.5, 6.0), g.uniform(-2.6, 0.0))), v=Vector((sp * math.cos(a), sp * math.sin(a) * 0.7 + 1.5, g.uniform(7, 17))), w=(g.uniform(-14, 14), g.uniform(-14, 14), g.uniform(-14, 14)), cache={}))
    ctx["debris"] = deb
    ctx["boom_puffs"] = [dict(a=g.uniform(0, 2 * PI), sp=g.uniform(0.7, 1.3), d0=g.uniform(0, 0.03), life=g.uniform(0.6, 1.3), z=g.uniform(0.2, 0.9)) for _ in range(46)]
    ctx["smoke_puffs"] = [dict(off=Vector((g.uniform(-2.2, 2.2), g.uniform(-1.0, Y1T * 0.8), 0)), d0=g.uniform(0.08, 0.6), rise=g.uniform(2.5, 6.0), s=g.uniform(0.9, 2.0), dx=g.uniform(-0.6, 1.2)) for _ in range(40)]


def apply_boom(ctx, boom, puffs):
    on = boom is not None
    ctx["boom_l"].data.energy = 0
    show(ctx["scorch"], on and boom > T.BIG - 1)
    if on: s = 1.2 + 1.8 * min(1.0, boom / 0.12); ctx["scorch"].scale = (s, s * 2.2, 1)
    for bd in ctx["boom"]:
        o = bd["o"]; a = (boom - bd["d0"]) if on else -1
        vis = 0 <= a < bd["life"] * 1.5 and math.exp(-a / bd["cool"]) > 0.1
        show(o, vis)
        if not vis: continue
        grow = 1 - math.exp(-a / 0.035); fade = 1.0 if a < bd["life"] else max(0.0, 1 - (a - bd["life"]) / (bd["life"] * 0.5))
        h = math.exp(-a / bd["cool"])      # heat: yellow -> orange -> red, then the blob is gone (2D smoke takes over)
        fade = min(fade, max(0.0, (h - 0.1) / 0.25))
        r = bd["R"] * grow * (1 + 0.5 * a) * (0.15 + 0.85 * fade)
        o.scale = (r, r, r * 1.05); o.location = BC + bd["off"] * (0.5 + 0.5 * grow) + Vector((bd["dr"].x * a, bd["dr"].y * a, bd["rise"] * a * (0.4 + 0.6 * min(1.0, a / 0.3))))
        o.rotation_euler.z += 0.0
        h = math.exp(-a / bd["cool"])      # heat: white-yellow -> orange -> red -> dark smoke
        if h > 0.6: col = (1.0, 0.55 + 0.2 * (h - 0.6) / 0.4, 0.08 + 0.14 * (h - 0.6) / 0.4)
        elif h > 0.25: u = (h - 0.25) / 0.35; col = (1.0, 0.3 + 0.32 * u, 0.03 + 0.09 * u)
        else: u = h / 0.25; col = (1.0, 0.1 + 0.2 * u, 0.02)
        o.color = (col[0], col[1], col[2], max(0.04, min(1.0, (h - 0.1) / 0.2)) * max(1.0, bd["gain"]))
    if on and boom < 0.5:
        ctx["boom_l"].data.energy = 4500 * math.exp(-boom / 0.05); ctx["boom_l"].location = BC + Vector((0, 1.0, 1.0 + 4 * boom))
    # the table goes with it
    for pd in ctx["table"]:
        o = pd["o"]
        if not on: o.location = pd["p0"]; o.rotation_euler = (0, 0, 0); continue
        dy = pd["p0"].y - BC.y; pw = 1.0 / (1 + 0.06 * max(0.0, dy)); d = boom - 0.006 * max(0.0, dy) / SP
        if d <= 0: o.location = pd["p0"]; o.rotation_euler = (0, 0, 0); continue
        v = Vector((pd["jx"] * 5.0, 1.5 + 0.25 * dy, (7.0 if pd.get("low") else 12.5) * pd["up"])) * pw
        p, rest, tr = fly(pd["cache"], "t", pd["p0"], v, d, lambda x, y: 0.1 if not pd.get("low") else 0.45)
        o.location = p; o.rotation_euler = (pd["w"][0] * tr, pd["w"][1] * tr, pd["w"][2] * tr) if not rest else (pd["w"][0] * tr, PI / 2 * round(pd["w"][1]) if pd.get("low") else 0.08 * pd["jx"], pd["w"][2] * tr)
    for dd in ctx["debris"]:
        o = dd["o"]; v = on and boom > 0.004
        show(o, v)
        if v:
            p, rest, tr = fly(dd["cache"], "d", dd["p0"], dd["v"], boom - 0.004, ground)
            o.location = p; o.rotation_euler = (dd["w"][0] * tr, dd["w"][1] * tr, dd["w"][2] * tr)
    if not on: return
    for pf in ctx["boom_puffs"][::3]:      # the dust ring that runs along the sand
        u = (boom - pf["d0"]) / pf["life"]
        if 0 < u < 1:
            r = 10.5 * pf["sp"] * (1 - (1 - u) ** 2.2)
            puffs.append((Vector((BC.x + r * math.cos(pf["a"]), BC.y + 3.0 + r * math.sin(pf["a"]) * 1.3, pf["z"] * 0.6 + 0.5 * u)), 0.3 + 0.8 * u ** 0.6, 0.08 * min(1, u / 0.08) * (1 - u) ** 1.1, "d"))
    for pf in ctx["smoke_puffs"]:     # black smoke that keeps rising (and lingers in the last shot)
        a = boom - pf["d0"]
        if a <= 0: continue
        if boom < T.BIG - 1: al = 0.26 * min(1.0, a / 0.15); h = pf["rise"] * (a ** 0.7) * 2.2
        else: al = 0.16 * math.exp(-(boom - T.BIG) / 5.0); h = pf["rise"] * 2.2 + 1.0 * (boom - T.BIG) * (0.4 + 0.1 * pf["rise"])
        puffs.append((BC + pf["off"] + Vector((pf["dx"] * a if boom < T.BIG - 1 else pf["dx"], 0, 0.6 + h)), pf["s"] * (0.4 + 0.5 * min(1.5, a)), al, "k"))
    if boom < 0.4:                    # sparks of fire the 3D blobs do not cover
        g = random.Random(12)
        for j in range(30):
            life = g.uniform(0.08, 0.3); a = g.uniform(0, 2 * PI); el = g.uniform(0.1, 1.3); sp = g.uniform(8, 26); u = boom / life
            if u < 1:
                d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el) + 0.5, math.sin(el)))
                puffs.append((BC + d * sp * life * (1 - (1 - u) ** 2), 0.2 + 0.4 * u, 0.3 * (1 - u), "f"))


# ------------------------------------------------------------------ the shooter
def build_hero(ctx, sc):
    rig = base.build_hero(sc); ctx["rig"] = rig
    rig["root"].rotation_mode = 'XYZ'
    guns = {}
    for L in T.TL:
        if L["gun"] == "bazooka": g, muz, port, front = build_bazooka(rig["root"]); mzz = 0.42
        else: g, muz, port, front = GS.build_gun(L["gun"], rig["root"]); mzz = 0.14
        guns[L["gun"]] = dict(o=g, muz=muz, port=port, front=front, mzz=mzz)
    ctx["guns"] = guns
    ctx["faces"] = {n: Bd.face_plane(rig, n) for n in ("grin", "smug", "shock", "happy", "squeeze", "laugh", "neutral", "angry")}
    ctx["flash"] = GS.build_flash()
    ctx["flash_l"] = K._light("POINT", "flashl", (0, 0, 0), energy=0, color="#FFB040", shadow_soft_size=0.5)
    brass = mat("#D9A441", rough=0.25, metal=1.0)
    ctx["cases"] = [cyl(f"case{k}", 0.05, 0.22, (0, 0, -5), brass, n=8) for k in range(5)]
    ctx["case_cache"] = {}
    HY = T.HERO_Y
    for k, kind in enumerate(("deagle", "smg", "ak", "sniper")):      # the other guns wait on the bench
        g, *_ = GS.build_gun(kind); g.rotation_euler = (0, PI / 2, PI + 0.06 * k)
        g.location = (2.5 + 0.28 * k, HY + 1.1 - 0.5 * k, 2.47) if k < 2 else (3.0 + 0.45 * (k - 2), HY + 0.2 - (0.9 if k == 3 else 0), 2.47)
    rk, *_ = build_bazooka(None, "rack_bazooka"); rk.location = (RACK[0], RACK[1], 2.6 - 0.42 + 0.2); rk.rotation_euler = (0, 0, PI / 2); ctx["rack_gun"] = rk
    ctx["helmet"] = [c for c in rig["neck"].children if c.name in ("hero_helm", "hero_hbrim", "hero_hshield")]
    for c in ctx["helmet"]: c["rest"] = tuple(c.location)
    # the half melon that lands next to him at the very end
    me, c = unit_piece([(Vector((0, 0, 0)), Vector((0, 0, 1)))]); me.materials.append(ctx["melon_mat"])
    ctx["hat"] = inst("melon_hat", me); ctx["hat"].scale = (RX, RY, RZ)


def apply_hero(ctx, st, puffs):
    rig = ctx["rig"]; L = st["L"]; t = st["t"]; p = st["phase"]; kind = L["gun"]; S = STANCE[kind]; G_ = ctx["guns"][kind]
    root = rig["root"]; kick = L["kick"]; tau = st["gun"]; HY = T.HERO_Y + S.get("dy", 0.0); ctx["hy"] = HY
    boom = st["boom"]; mzz = G_["mzz"]
    for k_, gd in ctx["guns"].items(): set_tree(gd["o"], k_ == kind)
    set_tree(ctx["rack_gun"], not L["final"])
    env = sum(recoil_env(tau - s * 0.075) for s in range(L["shots"])) if tau is not None else 0.0
    env = min(env, 1.6); slow_env = recoil_env(tau, 0.07, 0.32) if tau is not None else 0.0
    up = 1.6 * kick * env / (1 + 1.2 * abs(G_["muz"])); back = 0.4 * kick * env; lean = 0.2 * kick * slow_env
    fall = 0.0; slide = 0.0
    if L["final"] and boom is not None:      # the blast throws him on his back
        bt = boom - 0.03
        if bt > 0:
            fall = (PI / 2) * min(1.0, max(0.0, bt / 0.5) ** 1.7)
            if bt > 0.5: fall -= 0.12 * math.exp(-(bt - 0.5) / 0.12) * abs(math.sin((bt - 0.5) * 14))
            slide = 1.6 * (1 - math.exp(-bt / 0.2))
    t0 = L["t0"]
    raise_u = 0.0 if p == "Z" else (smooth((t - t0 - 0.1) / 0.6) if p == "A" else 1.0)
    rack = math.exp(-((t - t0 - 0.3) / 0.07) ** 2) if p == "A" else 0.0
    down = (1 - raise_u) * 1.0
    root.location = (S["x"], HY - slide, 0.0 + (0.42 * math.sin(fall) if fall else 0.0))
    if p == "Z": root.location = (RACK[0] - 2.5, RACK[1] + 0.3, 0.0)      # he stands by the rack and shows the bazooka off
    root.rotation_euler = (-(lean + fall), 0, PI)
    rig["torso"].rotation_euler = (0, 0, S["yaw"])
    gx, gy, gz = S["grip"]
    grip = Vector((gx, gy + back + 0.25 * down, gz - 0.9 * down + 0.05 * rack))
    g = G_["o"]; g.location = grip; g.rotation_euler = (-up + 1.0 * down - 0.12 * rack, 0, 0)
    arm_to(rig, "R", grip, S["yaw"])
    if G_["front"] is None: arm_to(rig, "L", grip + Vector((-0.12, -0.05, -0.1)), S["yaw"])
    else:
        fr_ = Vector((0, G_["front"], 0.02)); fr_.rotate(Euler(g.rotation_euler)); arm_to(rig, "L", grip + fr_, S["yaw"])
    if p == "Z":      # he points at the bazooka on its rack
        rig["armL"].rotation_euler = (-1.25 + 0.1 * math.sin(t * 9), 0, 1.1)
    if L["final"] and p == "W":
        u = smooth((t - L["tw"] - 0.8) / 0.5)
        rig["armL"].rotation_euler = (rig["armL"].rotation_euler[0] * (1 - u) + (-PI / 2 - 0.2) * u, 0, rig["armL"].rotation_euler[2] * (1 - u))
    rig["neck"].rotation_euler = (0.05 - 0.07 * lean / max(0.05, 0.2 * kick) - 0.25 * min(1.0, env) * kick, 0.12 if S["yaw"] else 0.0, -S["yaw"] if p != "Z" else 0.5)
    if p == "Z": e = "happy"
    elif p == "A": e = "happy" if t - t0 < 0.7 else "smug"
    elif p == "B": e = "smug" if tau is None else ("squeeze" if tau < 0.45 else "shock")
    elif p == "C": e = "smug" if tau is None else ("squeeze" if boom is None else "shock")
    elif p == "D": e = "shock" if L["i"] >= 2 else "happy"
    elif p == "E": e = ("happy", "laugh", "shock", "laugh", "shock")[L["i"]]
    else: e = "shock" if t - L["tw"] < 1.1 else "laugh"
    for n, pl in ctx["faces"].items(): show(pl, n == e)
    for c in ctx["helmet"]:
        rest = Vector(c["rest"])
        if L["final"] and boom is not None and boom > 0.06:
            tt = min(boom - 0.06, 0.6); done = boom - 0.06 >= 0.6
            c.location = rest + Vector((0.6 * tt, 2.2 * tt, 5.0 * tt - 9.0 * tt * tt)) if not done else rest + Vector((0.5, 0.3, 1.5))
            c.rotation_euler = (-6 * tt, 0, 0) if not done else (-1.2, 0, 0.3)
        else: c.location = rest; c.rotation_euler = (0, 0, 0)
    hat = ctx["hat"]; hv = L["final"] and p == "W" and t - L["tw"] > 0.5
    show(hat, hv)
    if hv:
        u = t - L["tw"] - 0.5; land_t = 0.55; hx, hy = S["x"] + 1.5, HY - slide - 3.3
        if u < land_t: z = 0.25 + 9.0 * (land_t - u) * 2.2; rot = (6 * (land_t - u), 3 * (land_t - u), 0.4)
        else: w = u - land_t; z = 0.25 + 0.5 * math.exp(-w / 0.12) * abs(math.sin(w * 13)); rot = (0.15 * math.exp(-w / 0.3) * math.sin(w * 13), 0, 0.4)
        hat.location = (hx, hy, z + RZ * 0.0); hat.rotation_euler = (PI + rot[0], rot[1], rot[2])
        if 0 < u - land_t < 0.35:
            for j in range(6): a = j * 1.05; q = (u - land_t) / 0.35; puffs.append((Vector((hx + 0.8 * q * math.cos(a), hy + 0.8 * q * math.sin(a), 0.3)), 0.2 + 0.4 * q, 0.35 * (1 - q), "j"))
    bpy.context.view_layer.update()
    mw = g.matrix_world @ Vector((0, G_["muz"], mzz))
    ctx["muzzle"] = mw; ctx["muzzle_rest_y"] = HY - (gy + G_["muz"])
    fl = ctx["flash"]; fon = tau is not None and any(0 <= tau - s * 0.075 < 0.04 for s in range(L["shots"]))
    set_tree(fl, fon); ctx["flash_l"].data.energy = 0
    if fon:
        tf = min(tau - s * 0.075 for s in range(L["shots"]) if tau - s * 0.075 >= 0)
        u = tf / 0.04; sc_ = (0.28 + 0.5 * kick) * (0.35 + 0.65 * math.sin(min(1.0, u * 1.6) * PI / 2)) * (1 - 0.5 * max(0.0, u - 0.6) / 0.4) * (1.5 if L["final"] else 1.0)
        fl.matrix_world = g.matrix_world @ Matrix.Translation((0, G_["muz"], mzz)) @ Matrix.Scale(sc_, 4)
        ctx["flash_l"].location = mw + Vector((0, 0.4, 0)); ctx["flash_l"].data.energy = 110 * kick * (1 - u) * (3 if L["final"] else 1)
    if tau is not None and tau < 1.2:
        g_ = random.Random(L["i"] * 31)
        mr = Vector((0, ctx["muzzle_rest_y"], Z0 + (0.25 if L["final"] else 0)))
        for j in range(8 + int(10 * kick)):
            d0 = g_.uniform(0, 0.03) + (g_.randrange(L["shots"]) * 0.075); life = g_.uniform(0.25, 0.7); u = (tau - d0) / life
            v = Vector((g_.uniform(-1.6, 1.6), g_.uniform(1.0, 5.0), g_.uniform(-0.8, 1.6))) * (0.5 + kick)
            if 0 < u < 1: puffs.append((mr + v * life * (1 - (1 - u) ** 2) * 0.5, 0.12 + (0.35 + 0.6 * kick) * u ** 0.6, (0.2 + 0.1 * kick) * min(1, u / 0.1) * (1 - u) ** 1.3, "g"))
        if L["final"]:      # backblast: a cone of fire and smoke out of the back of the tube
            rear = g.matrix_world @ Vector((0, 2.2, mzz))
            for j in range(26):
                d0 = g_.uniform(0, 0.02); life = g_.uniform(0.3, 0.9); u = (tau - d0) / life
                v = Vector((g_.uniform(-1.8, 1.8), -g_.uniform(4.0, 11.0), g_.uniform(-1.2, 1.4)))
                if 0 < u < 1: puffs.append((rear + v * life * (1 - (1 - u) ** 2) * 0.6, 0.2 + 1.0 * u ** 0.6, 0.5 * min(1, u / 0.06) * (1 - u) ** 1.2, "f" if (j % 3 == 0 and u < 0.35) else "g"))
        if kick >= 0.4:
            for j in range(int(26 * kick)):
                d0 = g_.uniform(0.01, 0.06); life = g_.uniform(0.5, 1.1); u = (tau - d0) / life
                a = g_.uniform(0, 2 * PI); r0 = g_.uniform(0.3, 1.2)
                v = Vector((math.cos(a) * 2.2, math.sin(a) * 2.2 - 0.8, g_.uniform(0.3, 1.0))) * kick
                if 0 < u < 1: puffs.append((Vector((r0 * math.cos(a), mr.y - 0.6 + r0 * math.sin(a), 0.15)) + v * life * (1 - (1 - u) ** 2), 0.25 + 0.7 * kick * u ** 0.6, 0.36 * min(1, u / 0.1) * (1 - u) ** 1.2, "d"))
    if L["final"] and boom is not None and 0.5 < boom < 2.0:
        g_ = random.Random(77)
        for j in range(14):
            life = g_.uniform(0.5, 1.0); u = (boom - 0.55) / life; a = g_.uniform(0, 2 * PI)
            if 0 < u < 1: puffs.append((Vector((S["x"] + 1.4 * math.cos(a) * (0.3 + u), HY - 3.2 + 2.0 * math.sin(a) * (0.3 + u), 0.3 + 0.6 * u)), 0.4 + 0.9 * u, 0.4 * (1 - u), "d"))
    for k_, c in enumerate(ctx["cases"]):
        on = tau is not None and G_["port"] is not None and k_ < L["shots"] and tau - k_ * 0.075 > 0.01
        if on:
            tt = tau - k_ * 0.075 - 0.01; g_ = random.Random(L["i"] * 7 + k_)
            p0 = (0.12, HY - (gy + G_["port"]), Z0 + 0.05); v = (g_.uniform(2.2, 3.4), g_.uniform(-1.2, 0.2), g_.uniform(2.6, 3.8))
            pp, rest, _ = fly(ctx["case_cache"], (L["i"], k_), p0, v, tt, ground)
            c.location = pp; c.rotation_euler = (9 * tt, 13 * tt, 0) if not rest else (0, PI / 2, g_.uniform(0, 3))
        show(c, on)


# ------------------------------------------------------------------ bullets, cameras, per-frame state
MM = T.MM


def build_bullets(ctx):
    lead = mat("#7C7F86", rough=0.45, metal=0.9); dark = mat("#3A2A20", rough=0.6, metal=0.6); tm_ = mat("#FFFFFF", emit=2.5)
    allb = {}
    for kind, B in T.BULLETS.items():
        pr = T.bullet_profile(B); me = lathe_mesh("bullet_" + kind, [(r * MM, z * MM) for r, z in pr], seg=28, cap=False)
        me.materials.append(mat(B["jacket"], rough=0.22, metal=1.0)); me.materials.append(dark)
        for poly in me.polygons:
            zc = sum(me.vertices[v].co.z for v in poly.vertices) / len(poly.vertices)
            if B.get("hollow") and zc > -3.2 * MM and all(math.hypot(me.vertices[v].co.x, me.vertices[v].co.y) < B["tip"] / 2 * 0.8 * MM for v in poly.vertices): poly.material_index = 1
        Lu = B["L"] * MM; Ru = B["D"] / 2 * MM; bs = []
        for k in range(3):
            e = empty(f"bullet_{kind}{k}")
            o = inst(f"bl_{kind}{k}", me); o.parent = e; o.rotation_euler = (-PI / 2, 0, 0)
            tr = cyl("bl_trail", Ru * 0.55, 1.0, (0, -Lu - 0.5, 0), tm_, e, r2=0.01, n=8, rot=(-PI / 2, 0, 0)); tr.visible_shadow = False; tr.visible_glossy = False
            tl = 0.45 + 6.0 * Lu * 0.25; tr.scale = (1, 1, tl); tr.location.y = -Lu - tl / 2
            set_tree(e, False); bs.append(dict(o=e, trail=tr))
        allb[kind] = bs
    ctx["bullets"] = allb
    tm = mat("#FFE9A8", emit=60.0)
    ctx["tracer"] = cyl("tracer", 0.03, 1.0, (0, 0, Z0), tm, n=6, rot=(PI / 2, 0, 0)); ctx["tracer"].visible_shadow = False


def build_cams(ctx):
    cams = {}
    for name, lens, fst in (("F", 42, 2.8), ("O", 26, 5.6), ("U", 50, 2.8), ("T", 34, 2.6), ("X", 20, 9.0), ("W", 26, 8.0), ("Z", 40, 3.2)):
        c = bpy.data.objects.new("cam" + name, bpy.data.cameras.new("cam" + name)); link(c); c.data.lens = lens
        c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 24 * 16 / 9; c.data.sensor_width = 24; c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fst
        cams[name] = c
    ctx["cams"] = cams


def place_cam(ctx, st):
    L = st["L"]; t = st["t"]; name = st["cam"]; c = ctx["cams"][name]; i = L["i"]
    mz = ctx["muzzle_rest_y"]; HY = ctx["hy"]; long_gun = STANCE[L["gun"]]["yaw"] > 0; boom = st["boom"]
    sh = Vector((0, 0, 0))
    if boom is not None and boom < 0.9:      # the ground shakes
        a = 0.16 * math.exp(-boom / 0.22); sh = Vector((a * math.sin(boom * 95), 0, a * math.sin(boom * 71 + 1)))
    if name == "Z":
        u = (t - T.COLD) / T.TEASE
        pos = Vector((RACK[0] - 2.0 + 0.4 * u, RACK[1] + 7.6 - 0.7 * u, 3.6)); tgt = Vector((RACK[0] - 1.7, RACK[1], 2.95)); foc = (tgt - pos).length
    elif name == "F":
        t0 = L["t0"] if st["phase"] == "A" else L["tf"]; u = (t - t0) / 2.0
        if st["phase"] == "A": pos = Vector(((-6.4 if long_gun else 2.0) * (1 - 0.1 * u), HY + (5.2 if long_gun else 5.6) - 0.5 * u, 3.8)); tgt = Vector((0.0, HY + (0.0 if not long_gun else 1.2 + 0.2 * i), 3.2))
        else: pos = Vector((-1.9, HY + 5.2 - 0.4 * u, 3.9)); tgt = Vector((0.2, HY, 3.3))
        foc = (Vector((0, HY, 3.6)) - pos).length
    elif name == "O":
        u = (t - (L["tA"] if st["phase"] == "B" else L["tr"])) / 1.5
        s_ = 0.0
        if st["gun"] is not None and st["gun"] < 0.4: s_ = 0.06 * L["kick"] * math.exp(-st["gun"] / 0.1) * math.sin(st["gun"] * 90)
        pos = Vector((-3.7, T.HERO_Y - 3.4 + 0.3 * u, 5.9 + s_)) + sh * 1.5; tgt = Vector((0.95, 4.0, 2.4 + s_)) + sh; foc = 8.0
    elif name == "U":
        u = (t - L["ts"]) / T.MUZ
        pos = Vector((-2.9 + 0.2 * u, mz + 1.3, Z0 + 0.4 + (0.2 if L["final"] else 0))); tgt = Vector((0, mz - 0.15, Z0 + (0.25 if L["final"] else 0))); foc = (tgt - pos).length
    elif name == "T":
        by = st["bullet"] if st["bullet"] is not None else L["y0"]
        yc = by
        if L["stop"] is not None: yc = min(by, L["stop"] * SP - 0.25)
        elif not L["final"]: yc = min(by, (NB - 1) * SP + 0.4)
        pos = Vector((-3.0, yc + 2.3, Z0 + 0.75)); tgt = Vector((0.0, yc - 0.45, Z0 - 0.05)); foc = (Vector((0, yc, Z0)) - pos).length
    elif name == "X":
        u = (t - L["hboom"]) / T.BOOM
        pos = Vector((-5.4 - 1.2 * u, -3.0 - 1.4 * u, 4.4 + 0.8 * u)) + sh * 2; tgt = Vector((0.0, 4.2, 3.5 + 0.9 * u)) + sh; foc = 9.0
    else:
        u = (t - L["tw"]) / T.FINALE
        pos = Vector((-5.4 + 0.5 * u, HY - 11.5 + 0.8 * u, 7.2)); tgt = Vector((0.3, -7.5, 1.0)); foc = 11.0
    c.location = pos; K.aim(c, tgt); c.data.dof.focus_distance = foc
    return c


def apply(ctx, t):
    """Pose the whole scene for timeline time t. Returns (camera, puffs)."""
    st = T.state(t); L = st["L"]; puffs = []
    apply_hero(ctx, st, puffs)
    for b in ctx["melons"]: apply_melon(ctx, b, st["tau"][b["k"]], st["mode"][b["k"]], L, puffs)
    apply_boom(ctx, st["boom"], puffs)
    mz = ctx["muzzle_rest_y"]
    by = st["bullet"]
    if st["cam"] == "U" and t >= L["sfire"]: by = mz + 0.25 + 3.2 * (t - L["sfire"] - 0.03)
    mine = T.GUN_BULLET[L["gun"]]
    for kind, bl in ctx["bullets"].items():
        if kind != mine:
            for bd in bl: set_tree(bd["o"], False)
    if mine:
        for k, bd in enumerate(ctx["bullets"][mine]):
            y = None if by is None else by - k * 1.25 * (1 if st["cam"] != "U" else 1.6)
            on = y is not None and k < min(3, L["shots"]) and y > mz + 0.2
            if on and L["stop"] is not None and k > 0: on = y < (L["stop"] - 0.5) * SP
            set_tree(bd["o"], on)
            if not on: continue
            bd["o"].location = (0, y, Z0); bd["o"].rotation_euler = (0, t * 25, 0)
            stopped = L["stop"] is not None and k == 0 and y > L["stop"] * SP - RY
            show(bd["trail"], not stopped)
    rk = ctx["rocket"]; ron = False
    if L["final"]:
        zr = Z0 + 0.0
        if st["phase"] == "B" and st["gun"] is not None and st["boom"] is None:
            u = st["gun"] / T.FLIGHT; ron = True; ry = mz + (-RY - mz) * u
        elif st["phase"] == "C" and by is not None and st["boom"] is None and by > mz - 0.3:
            ron = True; ry = by
        if ron:
            rk["o"].location = (0, ry, zr); rk["o"].rotation_euler = (0, t * 6, 0)
            fl = 0.8 + 0.25 * math.sin(t * 140); rk["flame"].scale = (1, 1, fl); rk["core"].scale = (1, 1, fl)
            g_ = random.Random(5)
            for j in range(14):      # the smoke trail it leaves behind
                back = 0.5 + j * 0.42; yy = ry - 1.95 - back
                if yy > mz - 0.2: puffs.append((Vector((g_.uniform(-0.08, 0.08), yy, zr + g_.uniform(-0.06, 0.1) + 0.02 * j)), 0.14 + 0.05 * j, 0.5 * (1 - j / 14), "g"))
    set_tree(rk["o"], ron)
    tr = ctx["tracer"]; ton = (not L["final"]) and st["phase"] == "B" and st["gun"] is not None and st["gun"] < 0.04
    show(tr, ton)
    if ton:
        y1 = (L["stop"] * SP - RY if L["stop"] is not None else BY + 1.6); tr.scale = (1, 1, y1 - mz); tr.location = (0, (y1 + mz) / 2, Z0)
    cam = place_cam(ctx, st)
    if st["cam"] == "X": puffs = [q for q in puffs if q[3] in "fkj"]      # no dust haze over the explosion: it has to read at a glance
    return cam, puffs


def project(sc, cam, puffs):
    out = [p for p in GS.project(sc, cam, puffs) if p[2] < 0.22]      # a puff right in front of the lens would wash the frame out
    return out


def build():
    sc = Bd.setup_scene(); random.seed(2)
    ctx = {}
    build_range(sc, ctx)
    build_melons(ctx)
    build_hero(ctx, sc)
    build_boom(ctx)
    build_rocket(ctx)
    build_bullets(ctx)
    build_cams(ctx)
    return sc, ctx


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--frames", default=None)
    ap.add_argument("--list", default=None); ap.add_argument("--res", type=int, default=720)
    ap.add_argument("--samples", type=int, default=10); ap.add_argument("--step", type=int, default=1)
    a = ap.parse_args(argv); os.makedirs(a.out, exist_ok=True)
    sc, ctx = build()
    base.render_settings(sc, a.res, a.samples)
    if a.list: frames = [int(x) for x in a.list.split(",")]
    elif a.frames:
        lo, hi = (int(x) for x in a.frames.split("-")); frames = list(range(lo, hi + 1, a.step))
    else: frames = list(range(1, T.FRAMES + 1, a.step))
    import time
    for f in frames:
        t0 = time.time(); t = T.remap((f - 1) / FPS)
        cam, puffs = apply(ctx, t); sc.camera = cam
        bpy.context.view_layer.update()
        json.dump(project(sc, cam, puffs), open(os.path.join(a.out, f"f{f:05d}.json"), "w"))
        sc.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
