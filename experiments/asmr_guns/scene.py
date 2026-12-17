"""GUNS vs 5L WATER BOTTLES (ASMR levels). Same hero as experiments/asmr_ball, on an open-air shooting range.

  python experiments/asmr_guns/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]

Nothing is keyframed: apply(t) poses every object from timeline.state(t) right before each frame is rendered."""
import sys, os, math, random, argparse, json, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
BALL = os.path.join(HERE, "..", "asmr_ball")
sys.path.insert(0, BALL); sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import scene as base
sys.path.remove(BALL)
_spec = importlib.util.spec_from_file_location("guns_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
import bpy, bmesh
from mathutils import Vector, Euler, Matrix
import build as Bd
from build import mat, box, cyl, hexcol, empty, Batch, tex_mat
import kit as K

FPS = T.FPS; Z0 = T.Z0; SP = T.SP; BR = T.BR; BH = T.BH; TZ = T.TABLE_Z; HY = T.HERO_Y; MY = T.MAN_Y
G = 18.0
link = base.link
PI = math.pi


def show(o, v):
    if o.hide_render == v: o.hide_render = not v


def smooth(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


# ------------------------------------------------------------------ materials
def water_mat(name="water", color="#F2FBFF", rough=0.03, shadow=0.75):
    """Clear water / PET: refracts, and lets most of the light through in its shadow (no black blobs under the bottles)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes["Principled BSDF"]; out = nt.nodes["Material Output"]
    b.inputs["Base Color"].default_value = hexcol(color); b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["IOR"].default_value = 1.33; b.inputs["Roughness"].default_value = rough
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (0.72, 0.9, 1.0, 1)
    lp = nt.nodes.new("ShaderNodeLightPath"); mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = shadow
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mul.inputs[0]); nt.links.new(mul.outputs[0], mix.inputs[0])
    nt.links.new(b.outputs[0], mix.inputs[1]); nt.links.new(tr.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    return m


def mesh_obj(name, verts, faces, material, smooth_=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if smooth_:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); link(o)
    if material: o.data.materials.append(material)
    return o


def lathe_mesh(name, prof, seg=20, a0=0.0, a1=2 * PI, cap=True):
    """Profile [(r, z)] revolved around Z (full turn or a sector)."""
    full = abs(a1 - a0 - 2 * PI) < 1e-6
    n = seg if full else seg + 1
    vs = []
    for r, z in prof:
        for i in range(n):
            a = a0 + (a1 - a0) * i / seg; vs.append((r * math.cos(a), r * math.sin(a), z))
    fs = []
    for j in range(len(prof) - 1):
        for i in range(seg if full else seg):
            i2 = (i + 1) % n if full else i + 1
            fs.append((j * n + i, j * n + i2, (j + 1) * n + i2, (j + 1) * n + i))
    if cap and full:
        fs.append(tuple(reversed(range(n)))); fs.append(tuple(range((len(prof) - 1) * n, len(prof) * n)))
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update()
    for p in me.polygons: p.use_smooth = True
    return me


def ico(name, r, material, sub=2, bump=0.0, seed=0):
    o = bpy.data.objects.new(name, bpy.data.meshes.new(name)); link(o)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    if bump:
        g = random.Random(seed)
        for v in bm.verts: v.co *= 1 + g.uniform(-bump, bump)
    bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth = True
    o.data.materials.append(material)
    return o


def inst(name, me, material=None):
    o = bpy.data.objects.new(name, me); link(o)
    if material and not me.materials: me.materials.append(material)
    return o


# ------------------------------------------------------------------ the range
def build_range(sc):
    K.outdoor_light(sc, "day")
    B = Batch(); rnd = random.Random(5)
    sand = tex_mat("noise", "#D9B37A", "#C89F66", scale=0.5, rough=0.95)
    B.box((260, 260, 0.2), (0, 40, -0.1), sand, 0, solid=False)
    try:
        K.mountains(B, rnd, y=150, n=7, color="#B98F6E"); K.clouds(B, rnd, "day")
    except Exception as e: print("bg", e)
    # backstop: a big earth berm behind the mannequin, lower berms along both sides
    berm = tex_mat("noise", "#B88958", "#A67848", scale=0.35, rough=1.0)
    for k in range(9):
        x = -16 + k * 4; B.sphere(5.5 + rnd.uniform(-0.8, 1.2), (x + rnd.uniform(-1, 1), MY + 9 + rnd.uniform(-0.6, 0.6), -1.2), berm, scale=(1.3, 0.9, 1.05 + rnd.uniform(-0.1, 0.25)), n=14, solid=False)
    for sx in (-1, 1):
        for k in range(12):
            y = -12 + k * 4.2; B.sphere(3.2 + rnd.uniform(-0.5, 0.8), (sx * (11.5 + rnd.uniform(-0.6, 0.6)), y, -1.3), berm, scale=(0.9, 1.5, 0.9 + rnd.uniform(-0.1, 0.2)), n=12, solid=False)
    for k in range(26):      # rocks and dry bushes scattered on the sand
        x = rnd.choice((-1, 1)) * rnd.uniform(2.6, 9.0); y = rnd.uniform(-9, MY + 3)
        if rnd.random() < 0.6: K.rock(B, (x, y, 0), s=rnd.uniform(0.3, 0.9), color=rnd.choice(("#A89684", "#96826E", "#B7A590")))
        else: K.bush(B, (x, y, 0), s=rnd.uniform(0.5, 0.9), color=rnd.choice(("#8FA34F", "#A2A85A", "#7E9448")))
    # cactus trio
    cg = mat("#4E9A55", rough=0.7)
    for (x, y, s) in ((-6.5, 6.0, 1.0), (7.2, 11.0, 1.25), (-7.5, 15.5, 0.85), (6.4, 1.0, 0.9)):
        with B.at((x, y, 0), scale=s):
            B.cyl(0.45, 4.2, (0, 0, 2.1), cg, n=10, solid=False); B.sphere(0.45, (0, 0, 4.2), cg, n=10, solid=False)
            for sx, hz in ((-1, 2.0), (1, 2.7)):
                B.cyl(0.26, 1.0, (sx * 0.7, 0, hz), cg, n=8, rot=(0, PI / 2, 0), solid=False)
                B.cyl(0.26, 1.3, (sx * 1.15, 0, hz + 0.65), cg, n=8, solid=False); B.sphere(0.26, (sx * 1.15, 0, hz + 1.3), cg, n=8, solid=False)
    # the long table the bottles stand on: planks on steel trestles
    wood = tex_mat("planks", "#B98450", "#A6733F", scale=1.4, rough=0.6, axis="y"); steel = mat("#3A3F4A", rough=0.45, metal=0.6)
    y0, y1 = -0.9, (T.NB - 1) * SP + 0.9
    B.box((1.15, y1 - y0, 0.14), (0, (y0 + y1) / 2, TZ - 0.07), wood, 0.02, solid=False)
    for k in range(6):
        y = y0 + 0.5 + k * (y1 - y0 - 1.0) / 5
        for sx in (-1, 1): B.box((0.1, 0.1, TZ - 0.14), (sx * 0.45, y, (TZ - 0.14) / 2), steel, 0.01, solid=False)
        B.box((1.0, 0.08, 0.08), (0, y, 0.6), steel, 0.01, solid=False)
    # distance markers (yellow boards with black stripe) and red range flags
    for k in range(0, T.NB, 5):
        with B.at((1.9, k * SP, 0)):
            B.box((0.08, 0.08, 1.3), (0, 0, 0.65), "#6B4A2E", 0.01, solid=False); B.box((0.7, 0.06, 0.45), (0, 0, 1.45), mat("#FFD43B", rough=0.5), 0.02, solid=False)
            B.box((0.5, 0.07, 0.08), (0, -0.01, 1.45), "#23232C", 0, solid=False)
    for sx, y in ((4.2, -2.0), (-4.6, MY + 1.0), (4.6, MY + 1.0)):
        B.cyl(0.06, 6.0, (sx, y, 3.0), "#C9CED6", n=8, solid=False); B.box((1.3, 0.04, 0.8), (sx + 0.68, y, 5.5), mat("#E0202A", rough=0.6), 0.01, solid=False)
    # shooter's side: gun bench, ammo crates, sandbags, an oil drum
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
    # plywood board behind the mannequin (it catches the paint)
    B.box((5.2, 0.14, 5.4), (0, MY + 1.7, 2.7), tex_mat("planks", "#E6D2A8", "#DCC698", scale=1.1, rough=0.8, axis="x"), 0.02, solid=False)
    for sx in (-2.3, 2.3): B.box((0.2, 0.2, 5.8), (sx, MY + 1.9, 2.9), "#6B4A2E", 0.02, solid=False)
    B.flush("range")


# ------------------------------------------------------------------ bottles and what comes out of them
PROF = [(0.0, 0.0), (0.90, 0.0), (1.0, 0.035), (1.0, 0.16), (0.955, 0.185), (1.0, 0.21), (1.0, 0.56), (0.955, 0.585), (1.0, 0.61), (1.0, 0.68),
        (0.86, 0.77), (0.50, 0.86), (0.30, 0.90), (0.30, 0.955)]
ND, NS, NP = 30, 6, 12      # droplets, wall shards and mist puffs per bottle


def build_bottles(ctx):
    rnd = random.Random(21)
    water = water_mat(); pet = water_mat("pet", "#E9F8FF", 0.08, 0.9)
    cap_m = mat("#1F6FE0", rough=0.35); lab_m = mat("#F4FAFF", rough=0.5); lab2 = mat("#2B8CFF", rough=0.45)
    body_me = lathe_mesh("bottle", [(r * BR, z * BH) for r, z in PROF], seg=24); body_me.materials.append(water)
    cap_me = lathe_mesh("cap", [(0, 0.94 * BH), (0.36 * BR, 0.94 * BH), (0.36 * BR, BH), (0, BH)], seg=14, cap=False); cap_me.materials.append(cap_m)
    lab_me = lathe_mesh("label", [(1.012 * BR, 0.26 * BH), (1.012 * BR, 0.52 * BH)], seg=24, cap=False); lab_me.materials.append(lab_m)
    lab2_me = lathe_mesh("label2", [(1.018 * BR, 0.34 * BH), (1.018 * BR, 0.44 * BH)], seg=24, cap=False); lab2_me.materials.append(lab2)
    sh_me = lathe_mesh("shard", [(BR, -0.3 * BH), (BR, 0.3 * BH)], seg=5, a0=-0.5, a1=0.5, cap=False); sh_me.materials.append(pet)
    for v in sh_me.vertices: v.co.x -= BR
    top_me = lathe_mesh("btop", [(BR, 0.0), (0.86 * BR, 0.09 * BH), (0.5 * BR, 0.18 * BH), (0.3 * BR, 0.22 * BH), (0.3 * BR, 0.275 * BH)], seg=16, cap=False); top_me.materials.append(pet)
    drop_me = ico("dropsrc", 1.0, water, sub=2).data
    bpy.data.objects.remove(bpy.data.objects["dropsrc"])
    pud_m = mat("#9FD4F2", rough=0.04, coat=1.0)
    core_src = ico("coresrc", 1.0, water, sub=4, bump=0.05, seed=3); core_me = core_src.data; bpy.data.objects.remove(core_src)
    bullet_in = mat("#D9A441", rough=0.3, metal=1.0)
    bots = []
    for k in range(T.NB):
        y = k * SP; g = random.Random(100 + k)
        rz = g.uniform(0, 6.28)
        body = inst(f"bot{k}", body_me); body.location = (0, y, TZ); body.rotation_euler.z = rz
        parts = []
        for nm, me in (("cap", cap_me), ("lab", lab_me), ("lab2", lab2_me)):
            o = inst(f"{nm}{k}", me); o.parent = body; parts.append(o)
        shards = []
        for s in range(NS):
            a = s * 2 * PI / NS + g.uniform(-0.2, 0.2)
            o = inst(f"sh{k}_{s}", sh_me); o.visible_shadow = False
            shards.append(dict(o=o, a=a, sp=g.uniform(2.2, 5.0), vy=g.uniform(-0.6, 2.4), up=g.uniform(0.0, 2.2), w=(g.uniform(-9, 9), g.uniform(-9, 9), g.uniform(-9, 9)), z=g.uniform(0.3, 0.6) * BH))
        top = inst(f"top{k}", top_me); topcap = inst(f"topcap{k}", cap_me); topcap.parent = top; topcap.location.z = -0.725 * BH
        top.visible_shadow = False
        core = inst(f"core{k}", core_me); core.visible_shadow = False
        drops = []
        for d in range(ND):
            o = inst(f"dr{k}_{d}", drop_me); o.visible_shadow = False
            a = g.uniform(0, 2 * PI); el = g.uniform(-0.25, 1.0)
            sp = g.uniform(1.5, 7.5)
            v = Vector((sp * math.cos(a) * math.cos(el * 0.9), g.uniform(-1.2, 3.2), sp * (0.25 + abs(math.sin(el))) * (1 if el > 0 else -0.4)))
            p0 = Vector((g.uniform(-0.6, 0.6) * BR, g.uniform(-0.6, 0.6) * BR, g.uniform(0.15, 0.8) * BH))
            drops.append(dict(o=o, v=v, p0=p0, r=g.uniform(0.035, 0.11) * (1.6 if d < 5 else 1.0), d0=g.uniform(0.0, 0.03)))
        jets = []
        for d in range(12):
            o = inst(f"jet{k}_{d}", drop_me); o.visible_shadow = False; jets.append(dict(o=o, ph=d / 12.0, r=g.uniform(0.04, 0.07), j=g.uniform(-0.15, 0.15)))
        pud = cyl(f"pud{k}", 1.0, 0.01, (g.uniform(-0.08, 0.08), y + g.uniform(-0.05, 0.05), TZ + 0.006), pud_m, n=20); pud.visible_shadow = False
        puffs = [dict(d0=g.uniform(0, 0.03), life=g.uniform(0.35, 0.8), v=Vector((g.uniform(-2.2, 2.2), g.uniform(-0.8, 2.0), g.uniform(-0.3, 2.6))), s0=g.uniform(0.12, 0.2), s1=g.uniform(0.45, 0.85), a=g.uniform(0.1, 0.22)) for _ in range(NP)]
        bots.append(dict(k=k, y=y, rz=rz, body=body, parts=parts, shards=shards, top=top, core=core, drops=drops, jets=jets, pud=pud, puffs=puffs, cache={}))
    ctx["bots"] = bots


def land(cache, key, p0, v, floor_fn, g=G):
    """Time and place a ballistic piece comes to rest (cached)."""
    if key in cache: return cache[key]
    t = 0.0; p = Vector(p0); dt = 0.01
    while t < 4.0:
        t += dt; q = Vector((p0[0] + v[0] * t, p0[1] + v[1] * t, p0[2] + v[2] * t - 0.5 * g * t * t))
        if v[2] - g * t < 0 and q.z <= floor_fn(q.x, q.y): q.z = floor_fn(q.x, q.y); p = q; break
        p = q
    cache[key] = (t, p); return cache[key]


def floor_at(x, y):
    return TZ + 0.02 if (abs(x) < 0.56 and -0.9 < y < (T.NB - 1) * SP + 0.9) else 0.03


def fly(cache, key, p0, v, tau):
    tl, pl = land(cache, key, p0, v, floor_at)
    if tau >= tl: return pl, True
    return Vector((p0[0] + v[0] * tau, p0[1] + v[1] * tau, p0[2] + v[2] * tau - 0.5 * G * tau * tau)), False


def apply_bottle(ctx, b, tau, mode, L, st, puffs):
    k = b["k"]; y = b["y"]; li = L["i"]
    intact = tau is None or mode == "none"
    body = b["body"]
    burst = (not intact) and mode == "burst"
    e = T.energy(L, k) if burst else 0.0
    T0 = 0.012 / max(0.5, e) if burst else 0.0
    vis_body = intact or mode == "leak" or tau < T0
    show(body, vis_body)
    for o in b["parts"]: show(o, vis_body)
    if vis_body:
        s = 1.0
        if burst: s = 1 + 0.3 * (tau / T0)
        wob = 0.0
        if mode == "leak" and tau is not None: wob = 0.06 * math.exp(-tau / 0.25) * math.sin(tau * 60)
        body.scale = (s, s, 1 + (s - 1) * 0.3); body.rotation_euler = (wob, 0, b["rz"])
    flying = burst and tau >= T0
    tb = (tau - T0) if flying else 0.0
    for sd in b["shards"]:
        o = sd["o"]; show(o, flying)
        if not flying: continue
        a = sd["a"]; sp = sd["sp"] * e
        p0 = (BR * math.cos(a), y + 0.0, TZ + sd["z"]); v = (sp * math.cos(a), sd["vy"] * e, sp * abs(math.sin(a)) * 0.9 + sd["up"] * e)
        p, rest = fly(b["cache"], ("s", li, id(o)), p0, v, tb)
        tr = min(tb, land(b["cache"], ("s", li, id(o)), p0, v, floor_at)[0])
        o.location = p; o.rotation_euler = (sd["w"][0] * tr, sd["w"][1] * tr, a + sd["w"][2] * tr) if not rest else (PI / 2, 0.2, a + sd["w"][2] * tr)
    top = b["top"]; set_tree(top, flying)
    if flying:
        g = random.Random(k * 7 + 1)
        v = (g.uniform(-0.8, 0.8) * e, g.uniform(0.2, 1.6) * e, (4.5 + g.uniform(0, 2.5)) * e)
        p, rest = fly(b["cache"], ("t", li), (0, y, TZ + 0.7 * BH), v, tb)
        tr = min(tb, land(b["cache"], ("t", li), (0, y, TZ + 0.7 * BH), v, floor_at)[0])
        top.location = p; top.rotation_euler = (5.0 * tr, 3.0 * tr, 0) if not rest else (1.9, 0, 0.6 * k)
    core = b["core"]; tc_end = 0.11
    cv = flying and tb < tc_end
    show(core, cv)
    if cv:
        u = tb / tc_end
        s = BR * (1.25 + 2.5 * min(e, 1.05) * (1 - (1 - u) ** 2)); thin = 1 - 0.55 * u
        core.location = (0, y + 0.5 * e * u, TZ + BH * 0.45 + 0.25 * u); core.scale = (s, s * 0.8 * thin, s * 0.95 * (1 - 0.3 * u)); core.rotation_euler = (0.7 * u, 0.3 * k, 1.1 * u)
    for dd in b["drops"]:
        o = dd["o"]; td = tb - dd["d0"] * 0.0
        on = flying and td > 0
        if on:
            v = dd["v"] * e; p0 = (dd["p0"].x, y + dd["p0"].y, TZ + dd["p0"].z)
            p, rest = fly(b["cache"], ("d", li, id(o)), p0, v, td)
            if rest: on = False
        show(o, on)
        if not on: continue
        vel = Vector((v.x, v.y, v.z - G * td)); spd = vel.length
        grow = min(1.0, 0.35 + td / 0.05)
        st_ = 1 + min(2.2, spd * 0.16)
        o.location = p; o.rotation_euler = vel.to_track_quat('Z', 'Y').to_euler(); o.scale = (dd["r"] * grow, dd["r"] * grow, dd["r"] * grow * st_)
    # the last bottle: the bullet stays inside, water arcs out of the entry hole
    leak = (not intact) and mode == "leak"
    for jd in b["jets"]:
        o = jd["o"]; on = False
        if leak:
            strength = max(0.12, math.exp(-tau / 2.5)) * min(1.0, tau / 0.02)
            T_f = 0.42      # flight time of a drop in the arc
            age = ((tau * 2.4 + jd["ph"]) % 1.0) * T_f
            if tau * 2.4 + jd["ph"] >= 1.0 or age < tau:
                v0 = Vector((jd["j"] * 0.5, -2.6 * strength, 0.5 * strength))
                p = Vector((0, y - BR, Z0)) + v0 * age + Vector((0, 0, -0.5 * G * age * age))
                fl = floor_at(p.x, p.y)
                if p.z > fl:
                    on = True; vel = v0 + Vector((0, 0, -G * age))
                    o.location = p; o.rotation_euler = vel.to_track_quat('Z', 'Y').to_euler(); o.scale = (jd["r"], jd["r"], jd["r"] * (1.5 + vel.length * 0.12))
        show(o, on)
    pud = b["pud"]; pv = (burst and flying) or leak
    show(pud, pv)
    if pv:
        s = (0.25 + 0.5 * min(1.0, tb / 0.5)) * (0.8 + 0.5 * e) if burst else 0.12 + 0.3 * min(1.0, tau / 1.5)
        pud.scale = (min(0.54, s), s * 1.1, 1)
        if leak: pud.location = (0, y - BR - 0.25, TZ + 0.006)
        else: pud.location = (pud.location.x, y, TZ + 0.006)
    if flying:
        for pf in b["puffs"]:
            u = (tb - pf["d0"]) / pf["life"]
            if 0 < u < 1:
                pos = Vector((0, y, TZ + BH * 0.5)) + pf["v"] * e * pf["life"] * (1 - (1 - u) ** 2) * 0.9
                puffs.append((pos, pf["s0"] + (pf["s1"] * (0.6 + 0.5 * e) - pf["s0"]) * u ** 0.6, pf["a"] * min(1.0, u / 0.08) * (1 - u) ** 1.2, "s"))
    elif leak and tau < 0.3:
        for j in range(3):
            u = tau / 0.3
            puffs.append((Vector((0, y - BR - 0.1 - 0.3 * u, Z0 + 0.05 * j)), 0.12 + 0.25 * u, 0.4 * (1 - u), "s"))


# ------------------------------------------------------------------ guns
def gbox(p, size, loc, m, bevel=0.02, rot=None):
    return box("g", size, loc, None, p, bevel, m, rot=rot)


def gcyl(p, r, length, y, z, m, n=12, x=0.0, r2=None):
    return cyl("g", r, length, (x, y, z), m, p, r2=r2, n=n, rot=(PI / 2, 0, 0))


def build_gun(kind, parent=None):
    """Toy-proportioned guns. Local frame: the hand holds the origin, the barrel runs along -Y at z = +0.14.
    Returns (root empty, muzzle y (negative), ejection port y, front-hand y or None)."""
    g = empty("gun_" + kind, (0, 0, 0), parent)
    blk = mat("#22242B", rough=0.4, metal=0.6); drk = mat("#33363F", rough=0.45, metal=0.5); chrome = mat("#C9CED6", rough=0.2, metal=1.0)
    wood = mat("#8A5A33", rough=0.6); woodd = mat("#6E4424", rough=0.6); tan = mat("#B59B6A", rough=0.6, metal=0.2); glass = mat("#7FD0FF", rough=0.05, emit=0.4)
    front = None
    if kind == "pistol":
        gbox(g, (0.17, 0.92, 0.2), (0, -0.30, 0.16), blk, 0.03); gbox(g, (0.16, 0.9, 0.1), (0, -0.28, 0.03), drk, 0.02)
        gbox(g, (0.16, 0.3, 0.56), (0, 0.06, -0.22), drk, 0.04, rot=(0.22, 0, 0)); gbox(g, (0.06, 0.3, 0.05), (0, -0.2, -0.14), blk, 0.01)
        gbox(g, (0.05, 0.05, 0.06), (0, -0.7, 0.29), blk, 0); gbox(g, (0.1, 0.05, 0.06), (0, 0.1, 0.29), blk, 0)
        gcyl(g, 0.045, 0.06, -0.78, 0.17, chrome)
        muz, port = -0.80, -0.15
    elif kind == "deagle":
        gbox(g, (0.22, 1.25, 0.2), (0, -0.42, 0.2), chrome, 0.03); gbox(g, (0.14, 1.0, 0.12), (0, -0.56, 0.33), chrome, 0.03)
        gbox(g, (0.2, 1.1, 0.14), (0, -0.36, 0.04), chrome, 0.03)
        gbox(g, (0.2, 0.36, 0.66), (0, 0.08, -0.26), blk, 0.05, rot=(0.2, 0, 0)); gbox(g, (0.06, 0.34, 0.05), (0, -0.22, -0.16), chrome, 0.01)
        gbox(g, (0.05, 0.06, 0.07), (0, -1.0, 0.42), blk, 0); gbox(g, (0.12, 0.06, 0.07), (0, 0.12, 0.34), blk, 0)
        gcyl(g, 0.06, 0.05, -1.06, 0.22, blk)
        muz, port = -1.08, -0.2
    elif kind == "smg":
        gbox(g, (0.2, 1.25, 0.26), (0, -0.25, 0.14), blk, 0.04); gbox(g, (0.22, 0.56, 0.26), (0, -0.98, 0.12), drk, 0.06)
        gcyl(g, 0.05, 0.36, -1.4, 0.16, blk); gbox(g, (0.05, 0.06, 0.16), (0, -1.2, 0.33), blk, 0); gbox(g, (0.1, 0.1, 0.12), (0, 0.2, 0.32), blk, 0.02)
        gbox(g, (0.16, 0.24, 0.5), (0, 0.06, -0.2), drk, 0.04, rot=(0.25, 0, 0))
        gbox(g, (0.13, 0.22, 0.42), (0, -0.52, -0.2), blk, 0.03, rot=(-0.12, 0, 0)); gbox(g, (0.13, 0.22, 0.34), (0, -0.6, -0.52), blk, 0.03, rot=(-0.4, 0, 0))
        gbox(g, (0.14, 0.95, 0.12), (0, 0.85, 0.16), blk, 0.03); gbox(g, (0.16, 0.14, 0.42), (0, 1.3, 0.06), drk, 0.04)
        muz, port, front = -1.58, -0.3, -1.0
    elif kind == "ak":
        gbox(g, (0.2, 1.3, 0.26), (0, -0.3, 0.14), blk, 0.03); gbox(g, (0.18, 1.2, 0.08), (0, -0.3, 0.3), drk, 0.03)
        gbox(g, (0.22, 0.75, 0.22), (0, -1.3, 0.1), wood, 0.05); gbox(g, (0.16, 0.7, 0.12), (0, -1.3, 0.28), woodd, 0.04)
        gcyl(g, 0.045, 1.0, -2.1, 0.14, blk); gcyl(g, 0.035, 0.6, -1.95, 0.28, blk); gbox(g, (0.06, 0.08, 0.24), (0, -2.45, 0.26), blk, 0.01)
        gcyl(g, 0.065, 0.16, -2.6, 0.14, blk)
        gbox(g, (0.16, 0.24, 0.5), (0, 0.06, -0.2), wood, 0.04, rot=(0.25, 0, 0))
        for i_, (yy, zz, rr) in enumerate(((-0.55, -0.16, -0.15), (-0.66, -0.46, -0.5), (-0.84, -0.7, -0.85))): gbox(g, (0.13, 0.26, 0.36), (0, yy, zz), drk, 0.03, rot=(rr, 0, 0))
        gbox(g, (0.16, 1.15, 0.22), (0, 0.85, 0.06), wood, 0.05, rot=(-0.1, 0, 0)); gbox(g, (0.17, 0.1, 0.36), (0, 1.42, 0.0), woodd, 0.03)
        muz, port, front = -2.68, -0.35, -1.3
    elif kind == "rifle":
        gbox(g, (0.2, 2.3, 0.2), (0, -0.75, 0.04), wood, 0.06); gbox(g, (0.18, 1.2, 0.26), (0, 0.85, 0.0), wood, 0.07, rot=(-0.1, 0, 0)); gbox(g, (0.19, 0.1, 0.4), (0, 1.45, -0.04), mat("#2B1B10", rough=0.7), 0.03)
        gbox(g, (0.16, 0.9, 0.16), (0, -0.3, 0.17), blk, 0.04); gcyl(g, 0.05, 2.1, -1.75, 0.18, blk)
        gcyl(g, 0.1, 0.9, -0.35, 0.44, blk); gcyl(g, 0.13, 0.26, -0.88, 0.44, blk); gcyl(g, 0.12, 0.2, 0.14, 0.44, blk); gcyl(g, 0.105, 0.02, -1.012, 0.44, glass)
        for yy in (-0.6, -0.1): gbox(g, (0.08, 0.1, 0.2), (0, yy, 0.31), drk, 0.02)
        gbox(g, (0.3, 0.06, 0.06), (0.18, 0.1, 0.2), chrome, 0.01); Bd.sphere("g", 0.07, (0.34, 0.1, 0.18), blk, g)
        gbox(g, (0.06, 0.3, 0.05), (0, -0.22, -0.12), blk, 0.01)
        muz, port, front = -2.8, None, -1.35
    else:      # the .50
        gbox(g, (0.3, 1.9, 0.36), (0, -0.55, 0.12), tan, 0.05); gbox(g, (0.26, 1.2, 0.26), (0, -1.9, 0.14), drk, 0.05)
        gcyl(g, 0.085, 2.0, -3.1, 0.16, blk, n=10)
        for i_ in range(5): gcyl(g, 0.105, 0.14, -2.5 - i_ * 0.3, 0.16, drk, n=10)
        gbox(g, (0.44, 0.5, 0.3), (0, -4.3, 0.16), blk, 0.05)       # muzzle brake
        for yy in (-4.42, -4.2): gbox(g, (0.46, 0.08, 0.14), (0, yy, 0.16), mat("#0C0C10", rough=0.6), 0.0)
        gcyl(g, 0.14, 1.2, -0.6, 0.56, blk); gcyl(g, 0.19, 0.34, -1.3, 0.56, blk); gcyl(g, 0.17, 0.26, 0.06, 0.56, blk); gcyl(g, 0.16, 0.02, -1.48, 0.56, glass)
        for yy in (-0.95, -0.25): gbox(g, (0.1, 0.12, 0.2), (0, yy, 0.38), drk, 0.02)
        gbox(g, (0.2, 0.4, 0.62), (0, -0.7, -0.3), drk, 0.04)       # magazine
        gbox(g, (0.18, 0.26, 0.5), (0, 0.06, -0.22), blk, 0.04, rot=(0.25, 0, 0))
        gbox(g, (0.26, 1.2, 0.3), (0, 0.95, 0.08), tan, 0.06); gbox(g, (0.27, 0.12, 0.5), (0, 1.56, 0.02), blk, 0.04); gbox(g, (0.2, 0.6, 0.1), (0, 0.8, 0.28), blk, 0.03)
        for sx in (-1, 1): cyl("g", 0.04, 1.3, (sx * 0.34, -2.35, -0.48), blk, g, n=8, rot=(0.25, sx * 0.5, 0))      # bipod
        muz, port, front = -4.56, -0.35, -1.5
    return g, muz, port, front


FLASH_M = None


def build_flash():
    """Muzzle flash: a star of cones (emissive), origin at the muzzle, pointing -Y in gun space."""
    global FLASH_M
    FLASH_M = mat("#FF9A2A", emit=7.0)
    core = mat("#FFE08A", emit=12.0)
    f = empty("flash")
    cyl("fl0", 0.02, 1.3, (0, -0.65, 0), FLASH_M, f, r2=0.3, n=10, rot=(PI / 2, 0, 0))
    cyl("fl0b", 0.3, 0.5, (0, -1.5, 0), FLASH_M, f, r2=0.01, n=10, rot=(PI / 2, 0, 0))
    cyl("flc", 0.02, 0.8, (0, -0.4, 0), core, f, r2=0.16, n=10, rot=(PI / 2, 0, 0))
    for k in range(6):
        a = k * PI / 3 + 0.3
        e = empty("fle", (0, -0.12, 0), f); e.rotation_euler = (0, a, 0)
        cyl("fl", 0.14, 0.85, (0.42, -0.2, 0), FLASH_M, e, r2=0.0, n=6, rot=(0, PI / 2, -0.45))
    for o in f.children_recursive: o.visible_shadow = False
    return f


def set_tree(o, v):
    show(o, v)
    for c in o.children_recursive: show(c, v)


# ------------------------------------------------------------------ the mannequin
def build_mannequin(ctx):
    m = mat("#3D424E", rough=0.3, coat=0.5); pole = mat("#8E95A3", rough=0.3, metal=0.9); red = mat("#C2101C", rough=0.25, coat=0.6)
    root = empty("man", (0, MY, 0))
    cyl("man_base", 0.75, 0.1, (0, 0, 0.05), pole, root, n=20); cyl("man_pole", 0.07, 1.7, (0, 0.25, 0.9), pole, root, n=8)
    parts = {}

    def part(name, size, loc, bevel=0.12, v=(0, 0, 0), w=(0, 0, 0), keep=False):
        e = empty("mp_" + name, loc, root); box("mp_" + name, size, (0, 0, 0), None, e, bevel, m)
        parts[name] = dict(o=e, p0=Vector(loc), v=Vector(v), w=w, keep=keep, cache={})
    part("hips", (1.4, 0.75, 0.62), (0, 0, 1.95), keep=True)
    for sx in (-1, 1):
        part(f"leg{sx}", (0.6, 0.64, 1.55), (sx * 0.4, 0, 0.9), keep=True)
        part(f"arm{sx}", (0.5, 0.56, 1.5), (sx * 1.06, 0, 3.3), v=(sx * 5.5, 3.0, 2.5), w=(3, sx * 7, 5))
        part(f"chest{sx}", (0.78, 0.8, 1.5), (sx * 0.4, 0, 3.05), v=(sx * 4.0, 5.5, 2.0), w=(6, sx * 4, sx * 3))
    part("head", (1.05, 1.0, 1.05), (0, 0, 4.5), bevel=0.3, v=(0.5, 2.5, 7.5), w=(8, 2, 3))
    part("neck", (0.4, 0.4, 0.3), (0, 0, 3.9), bevel=0.05, v=(-0.6, 3.5, 5.0), w=(5, 9, 0))
    g = random.Random(77)
    drop_me = bpy.data.objects["dr0_0"].data.copy(); drop_me.materials.clear(); drop_me.materials.append(red)
    drops = []
    for d in range(90):
        o = inst(f"rd{d}", drop_me); o.visible_shadow = False
        a = g.uniform(0, 2 * PI); sp = g.uniform(1.5, 8.0)
        back = d >= 60      # a third fly straight on to the board behind
        v = Vector((sp * math.cos(a) * (0.5 if back else 1.0), g.uniform(6, 12) if back else g.uniform(-2.5, 4.5), sp * math.sin(a) * 0.8 + g.uniform(0.5, 3.0)))
        drops.append(dict(o=o, v=v, p0=Vector((g.uniform(-0.5, 0.5), g.uniform(-0.2, 0.2), g.uniform(2.5, 3.7))), r=g.uniform(0.05, 0.14), cache={}))
    splats = []
    for s in range(16):
        r = g.uniform(0.18, 0.62) if s else 1.05
        x, z = (g.gauss(0, 1.0), 3.1 + g.gauss(0, 0.9)) if s else (0.0, 3.1)
        o = cyl(f"splat{s}", 1.0, 0.012, (max(-2.3, min(2.3, x)), 1.7 - 0.08 - 0.001 * s, max(0.6, min(5.0, z))), red, root, n=18, rot=(PI / 2, 0, 0)); o.visible_shadow = False
        splats.append(dict(o=o, r=r, d0=0.03 + 0.012 * s, drip=g.uniform(0.2, 0.9)))
        dr = box(f"drip{s}", (0.07, 0.02, 1.0), (o.location.x + g.uniform(-0.1, 0.1) * r, 1.7 - 0.085, o.location.z), None, root, 0.0, red); dr.visible_shadow = False
        splats[-1]["dripo"] = dr
    pud = cyl("man_pud", 1.0, 0.012, (0, 0.2, 0.012), red, root, n=24)
    puffs = [dict(d0=g.uniform(0, 0.02), life=g.uniform(0.4, 0.9), v=Vector((g.uniform(-2.5, 2.5), g.uniform(-1.0, 3.5), g.uniform(-0.5, 2.5))), s0=0.2, s1=g.uniform(0.6, 1.1), a=g.uniform(0.12, 0.25)) for _ in range(16)]
    ctx["man"] = dict(root=root, parts=parts, drops=drops, splats=splats, pud=pud, puffs=puffs)


def man_floor(x, y):
    return 0.05


def apply_man(ctx, tau, puffs):
    M = ctx["man"]; hit = tau is not None
    for name, pd in M["parts"].items():
        o = pd["o"]
        if not hit or pd["keep"]:
            o.location = pd["p0"]; o.rotation_euler = (0, 0, 0)
            if hit and pd["keep"]:      # what is left wobbles on the stand
                o.rotation_euler = (0.12 * math.exp(-tau / 0.5) * math.sin(tau * 22), 0, 0)
            continue
        key = ("m", name)
        tl, pl = land(pd["cache"], key, pd["p0"], pd["v"], lambda x, y: 0.3)
        tt = min(tau, tl)
        o.location = pd["p0"] + pd["v"] * tt + Vector((0, 0, -0.5 * G * tt * tt)) if tau < tl else pl
        o.rotation_euler = tuple(w * tt for w in pd["w"]) if tau < tl else (PI / 2, 0, pd["w"][2])
    for dd in M["drops"]:
        o = dd["o"]; on = hit
        if on:
            tl, pl = land(dd["cache"], "d", dd["p0"], dd["v"], lambda x, y: 0.03 if y < 1.6 else 99.0)
            if tau >= tl: on = False
            else:
                p = dd["p0"] + dd["v"] * tau + Vector((0, 0, -0.5 * G * tau * tau)); vel = dd["v"] + Vector((0, 0, -G * tau))
                if p.y > 1.6: on = False
                else:
                    o.location = Vector((0, MY, 0)) + p; o.rotation_euler = vel.to_track_quat('Z', 'Y').to_euler()
                    gr = min(1.0, 0.3 + tau / 0.04); o.scale = (dd["r"] * gr, dd["r"] * gr, dd["r"] * gr * (1 + min(2.0, vel.length * 0.14)))
        show(o, on)
    for sd in M["splats"]:
        o = sd["o"]; on = hit and tau > sd["d0"]
        show(o, on); show(sd["dripo"], on)
        if on:
            u = min(1.0, (tau - sd["d0"]) / 0.06); s = sd["r"] * (1 - (1 - u) ** 2)
            o.scale = (s, s * 1.08, 1)
            ln = min(1.6, sd["drip"] * max(0.0, tau - sd["d0"]) * 1.2) + 0.01
            sd["dripo"].scale = (1 + sd["r"], 1, ln); sd["dripo"].location.z = o.location.z - ln / 2
    show(M["pud"], hit)
    if hit:
        s = 0.2 + 1.3 * min(1.0, tau / 1.2); M["pud"].scale = (s, s * 0.8, 1)
        for pf in M["puffs"]:
            u = (tau - pf["d0"]) / pf["life"]
            if 0 < u < 1:
                pos = Vector((0, MY, 3.1)) + pf["v"] * pf["life"] * (1 - (1 - u) ** 2)
                puffs.append((pos, pf["s0"] + (pf["s1"] - pf["s0"]) * u ** 0.6, pf["a"] * min(1.0, u / 0.08) * (1 - u) ** 1.2, "r"))


# ------------------------------------------------------------------ the shooter
STANCE = dict(pistol=dict(yaw=0.0, grip=(0.0, -0.80, 3.16), x=0.0), deagle=dict(yaw=0.0, grip=(0.0, -0.80, 3.1), x=0.0))
for _k, _dy in (("smg", 0.0), ("ak", -0.4), ("rifle", -0.5), ("sniper", -2.1)): STANCE[_k] = dict(yaw=0.85, grip=(0.42, -0.42, 3.16), x=0.42, dy=_dy)


def recoil_env(tau, a=0.03, d=0.18):
    if tau is None or tau < 0: return 0.0
    return tau / a if tau < a else math.exp(-(tau - a) / d)


def build_hero(ctx, sc):
    rig = base.build_hero(sc); ctx["rig"] = rig
    rig["root"].rotation_mode = 'XYZ'
    guns = {}
    for L in T.TL:
        g, muz, port, front = build_gun(L["gun"], rig["root"])
        guns[L["gun"]] = dict(o=g, muz=muz, port=port, front=front)
    ctx["guns"] = guns
    ctx["faces"] = {n: Bd.face_plane(rig, n) for n in ("grin", "smug", "shock", "happy", "squeeze", "laugh", "neutral", "angry")}
    fl = build_flash(); ctx["flash"] = fl
    ctx["flash_l"] = K._light("POINT", "flashl", (0, 0, 0), energy=0, color="#FFB040", shadow_soft_size=0.5)
    brass = mat("#D9A441", rough=0.25, metal=1.0)
    ctx["cases"] = [cyl(f"case{k}", 0.05, 0.22, (0, 0, -5), brass, n=8) for k in range(5)]
    ctx["case_cache"] = {}
    # spare guns laid out on the bench (set dressing)
    for k, kind in enumerate(("deagle", "smg", "ak", "rifle")):
        g, *_ = build_gun(kind); g.location = (2.5 + 0.28 * k, HY + 1.1 - 0.5 * k if k < 2 else HY + 0.6, 2.47 + 0.0); g.rotation_euler = (0, PI / 2, PI + 0.06 * k)
        if k >= 2: g.location = (2.5 + 0.45 * (k - 2) + 0.5, HY + 0.2, 2.47)
    # helmet pieces (they fly off with the .50)
    ctx["helmet"] = [c for c in rig["neck"].children if c.name in ("hero_helm", "hero_hbrim", "hero_hshield")]
    for c in ctx["helmet"]: c["rest"] = tuple(c.location)


def arm_to(rig, side, target, yaw):
    """Point the (rigid) arm at `target`, given in the hero's root frame; the torso is turned by `yaw`."""
    sx = 1.2 if side == "R" else -1.2
    c, s = math.cos(-yaw), math.sin(-yaw)
    tx, ty = target[0] * c - target[1] * s, target[0] * s + target[1] * c       # target in the torso frame
    d = Vector((tx - sx, ty, target[2] - 3.1)).normalized()
    th, ph = base.arm_angles(d)
    rig["arm" + side].rotation_euler = (th, 0, ph)


def apply_hero(ctx, st, puffs):
    rig = ctx["rig"]; L = st["L"]; t = st["t"]; p = st["phase"]; kind = L["gun"]; S = STANCE[kind]; G_ = ctx["guns"][kind]
    root = rig["root"]; kick = L["kick"]; tau = st["gun"]; HY = T.HERO_Y + S.get("dy", 0.0); ctx["hy"] = HY
    for k_, gd in ctx["guns"].items(): set_tree(gd["o"], k_ == kind)
    # recoil: the gun kicks up and back, the body rocks; the SMG adds one kick per round
    env = sum(recoil_env(tau - s * 0.075) for s in range(L["shots"])) if tau is not None else 0.0
    env = min(env, 1.6); slow_env = recoil_env(tau, 0.07, 0.32) if tau is not None else 0.0
    up = 1.6 * kick * env / (1 + 1.2 * abs(G_["muz"])); back = 0.4 * kick * env; lean = 0.2 * kick * slow_env
    fall = 0.0; slide = 0.0
    if L["final"] and tau is not None:
        fall = (PI / 2) * min(1.0, max(0.0, (tau - 0.05) / 0.5) ** 1.7)
        if tau > 0.55: fall -= 0.12 * math.exp(-(tau - 0.55) / 0.12) * abs(math.sin((tau - 0.55) * 14))      # bounces once on the sand
        slide = 1.3 * (1 - math.exp(-tau / 0.2))
    # raising the gun at the start of the level
    raise_u = smooth((t - L["t0"] - 0.15) / 0.7) if p == "A" else 1.0
    rack = math.exp(-((t - L["t0"] - 0.35) / 0.07) ** 2) if p == "A" else 0.0
    down = (1 - raise_u) * 1.0
    root.location = (S["x"], HY - slide, 0.0 + (0.42 * math.sin(fall) if fall else 0.0))
    root.rotation_euler = (-(lean + fall), 0, PI)       # -x tips the body backwards (the root is turned to face +Y)
    rig["torso"].rotation_euler = (0, 0, S["yaw"])
    gx, gy, gz = S["grip"]
    grip = Vector((gx, gy + back + 0.25 * down, gz - 0.9 * down + 0.05 * rack))
    g = G_["o"]; g.location = grip; g.rotation_euler = (-up + 1.0 * down - 0.12 * rack, 0, 0)
    arm_to(rig, "R", grip, S["yaw"])
    if G_["front"] is None: arm_to(rig, "L", grip + Vector((-0.12, -0.05, -0.1)), S["yaw"])
    else:
        fr_ = Vector((0, G_["front"], 0.02)); fr_.rotate(Euler(g.rotation_euler)); arm_to(rig, "L", grip + fr_, S["yaw"])
    if L["final"] and p == "W":      # lying on his back, one arm up (thumbs up)
        u = smooth((t - L["tw"] - 0.8) / 0.5)
        rig["armL"].rotation_euler = (rig["armL"].rotation_euler[0] * (1 - u) + (-PI / 2 - 0.2) * u, 0, rig["armL"].rotation_euler[2] * (1 - u))
    # head: looks down the sights; flinches with the shot
    rig["neck"].rotation_euler = (0.05 - 0.35 * lean / max(0.05, 0.2 * kick) * 0.2 - 0.25 * min(1.0, env) * kick, 0.12 if S["yaw"] else 0.0, -S["yaw"])
    # face
    if p == "A": e = "happy" if t - L["t0"] < 0.9 else "smug"
    elif p == "B": e = "smug" if tau is None else ("squeeze" if tau < 0.5 else "shock")
    elif p == "C": e = "smug" if tau is None else "squeeze"
    elif p == "D": e = "shock" if L["i"] >= 3 else "happy"
    elif p == "E": e = ("happy", "laugh", "laugh", "shock", "laugh")[L["i"]]
    elif p == "K": e = "smug" if tau is None else ("squeeze" if tau < 0.25 else "shock")
    else: e = "shock" if t - L["tw"] < 1.0 else "laugh"
    for n, pl in ctx["faces"].items(): show(pl, n == e)
    # helmet flies off with the .50
    for c in ctx["helmet"]:
        rest = Vector(c["rest"])
        if L["final"] and tau is not None and tau > 0.04:
            tt = min(tau - 0.04, 0.6); done = tau - 0.04 >= 0.6
            c.location = rest + Vector((0.6 * tt, 2.2 * tt, 5.0 * tt - 9.0 * tt * tt)) if not done else rest + Vector((0.5, 0.3, 1.5))
            c.rotation_euler = (-6 * tt, 0, 0) if not done else (-1.2, 0, 0.3)
        else: c.location = rest; c.rotation_euler = (0, 0, 0)
    # muzzle position in the world (root turned by pi: world = (x_root - lx, HY - ly, lz), ignoring the lean)
    bpy.context.view_layer.update()
    mw = g.matrix_world @ Vector((0, G_["muz"], 0.14))
    ctx["muzzle"] = mw; ctx["muzzle_rest_y"] = HY - (gy + G_["muz"])
    fl = ctx["flash"]; fon = tau is not None and any(0 <= tau - s * 0.075 < 0.04 for s in range(L["shots"]))
    set_tree(fl, fon); ctx["flash_l"].data.energy = 0
    if fon:
        tf = min(tau - s * 0.075 for s in range(L["shots"]) if tau - s * 0.075 >= 0)
        u = tf / 0.04; sc_ = (0.28 + 0.5 * kick) * (0.35 + 0.65 * math.sin(min(1.0, u * 1.6) * PI / 2)) * (1 - 0.5 * max(0.0, u - 0.6) / 0.4)
        fl.matrix_world = g.matrix_world @ Matrix.Translation((0, G_["muz"], 0.14)) @ Matrix.Scale(sc_, 4)
        ctx["flash_l"].location = mw + Vector((0, 0.4, 0)); ctx["flash_l"].data.energy = 110 * kick * (1 - u)
    # gun smoke + dust kicked up by the blast
    if tau is not None and tau < 1.2:
        g_ = random.Random(L["i"] * 31)
        mr = Vector((0, ctx["muzzle_rest_y"], Z0))
        for j in range(8 + int(10 * kick)):
            d0 = g_.uniform(0, 0.03) + (g_.randrange(L["shots"]) * 0.075); life = g_.uniform(0.25, 0.7); u = (tau - d0) / life
            v = Vector((g_.uniform(-1.6, 1.6), g_.uniform(1.0, 5.0), g_.uniform(-0.8, 1.6))) * (0.5 + kick)
            if 0 < u < 1: puffs.append((mr + v * life * (1 - (1 - u) ** 2) * 0.5, 0.12 + (0.35 + 0.6 * kick) * u ** 0.6, (0.2 + 0.1 * kick) * min(1, u / 0.1) * (1 - u) ** 1.3, "g"))
        if kick >= 0.4:
            for j in range(int(26 * kick)):
                d0 = g_.uniform(0.01, 0.06); life = g_.uniform(0.5, 1.1); u = (tau - d0) / life
                a = g_.uniform(0, 2 * PI); r0 = g_.uniform(0.3, 1.2)
                v = Vector((math.cos(a) * 2.2, math.sin(a) * 2.2 - 0.8, g_.uniform(0.3, 1.0))) * kick
                if 0 < u < 1: puffs.append((Vector((r0 * math.cos(a), mr.y - 0.6 + r0 * math.sin(a), 0.15)) + v * life * (1 - (1 - u) ** 2), 0.25 + 0.7 * kick * u ** 0.6, 0.36 * min(1, u / 0.1) * (1 - u) ** 1.2, "d"))
        if L["final"] and tau > 0.5:      # he lands on the sand
            for j in range(14):
                life = g_.uniform(0.5, 1.0); u = (tau - 0.55) / life; a = g_.uniform(0, 2 * PI)
                if 0 < u < 1: puffs.append((Vector((S["x"] + 1.4 * math.cos(a) * (0.3 + u), HY - 3.2 + 2.0 * math.sin(a) * (0.3 + u), 0.3 + 0.6 * u)), 0.4 + 0.9 * u, 0.4 * (1 - u), "d"))
    # brass
    for k_, c in enumerate(ctx["cases"]):
        on = tau is not None and G_["port"] is not None and k_ < L["shots"] and tau - k_ * 0.075 > 0.01
        if on:
            tt = tau - k_ * 0.075 - 0.01; g_ = random.Random(L["i"] * 7 + k_)
            p0 = (0.12, HY - (gy + G_["port"]), Z0 + 0.05); v = (g_.uniform(2.2, 3.4), g_.uniform(-1.2, 0.2), g_.uniform(2.6, 3.8))
            pp, rest = fly(ctx["case_cache"], (L["i"], k_), p0, v, tt)
            c.location = pp; c.rotation_euler = (9 * tt, 13 * tt, 0) if not rest else (0, PI / 2, g_.uniform(0, 3))
        show(c, on)


# ------------------------------------------------------------------ bullets, cameras, per-frame state
MM = T.MM; BULLETS = T.BULLETS; GUN_BULLET = T.GUN_BULLET; bullet_profile = T.bullet_profile


def build_bullets(ctx):
    br = mat("#E0B050", rough=0.25, metal=1.0); lead = mat("#7C7F86", rough=0.45, metal=0.9); dark = mat("#3A2A20", rough=0.6, metal=0.6)
    tm_ = mat("#FFFFFF", emit=2.5)
    allb = {}
    for kind, B in BULLETS.items():
        pr = bullet_profile(B); me = lathe_mesh("bullet_" + kind, [(r * MM, z * MM) for r, z in pr], seg=28, cap=False)
        me.materials.append(mat(B["jacket"], rough=0.22, metal=1.0)); me.materials.append(lead if B.get("lead") else dark)
        zs = [z * MM for r, z in pr]
        for poly in me.polygons:      # second material: the exposed lead tip (soft point) or the dark cavity (hollow point)
            zc = sum(me.vertices[v].co.z for v in poly.vertices) / len(poly.vertices)
            if B.get("lead") and zc > -B["lead"] * MM: poly.material_index = 1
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
    for name, lens, fst in (("F", 42, 2.8), ("O", 26, 5.6), ("U", 50, 2.8), ("T", 38, 2.4), ("M", 34, 3.2), ("K", 30, 4.0), ("W", 26, 8.0)):
        c = bpy.data.objects.new("cam" + name, bpy.data.cameras.new("cam" + name)); link(c); c.data.lens = lens
        c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 24 * 16 / 9; c.data.sensor_width = 24; c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fst
        cams[name] = c
    ctx["cams"] = cams


def place_cam(ctx, st):
    L = st["L"]; t = st["t"]; name = st["cam"]; c = ctx["cams"][name]; i = L["i"]
    mz = ctx["muzzle_rest_y"]; HY = ctx["hy"]; long_gun = STANCE[L["gun"]]["yaw"] > 0
    if name == "F":
        t0 = L["t0"] if st["phase"] == "A" else L["tf"]; u = (t - t0) / 2.0
        if st["phase"] == "A": pos = Vector(((-6.4 if long_gun else 2.0) * (1 - 0.1 * u), HY + (5.2 if long_gun else 5.6) - 0.5 * u, 3.8)); tgt = Vector((0.0, HY + (0.0 if not long_gun else 1.2 + 0.2 * i), 3.2))
        else: pos = Vector((-1.9, HY + 5.2 - 0.4 * u, 3.9)); tgt = Vector((0.2, HY, 3.3))
        foc = (Vector((0, HY, 3.6)) - pos).length
    elif name == "O":
        u = (t - (L["tA"] if st["phase"] == "B" else L["tr"])) / 1.5
        sh = 0.0
        if st["gun"] is not None and st["gun"] < 0.4: sh = 0.06 * L["kick"] * math.exp(-st["gun"] / 0.1) * math.sin(st["gun"] * 90)
        pos = Vector((-3.5, T.HERO_Y - 3.4 + 0.3 * u, 5.8 + sh)); tgt = Vector((0.95, 4.0, 2.4 + sh)); foc = 8.0
    elif name == "U":
        u = (t - L["ts"]) / T.MUZ
        pos = Vector((-2.9 + 0.2 * u, mz + 1.3, Z0 + 0.4)); tgt = Vector((0, mz - 0.15, Z0)); foc = (tgt - pos).length
    elif name == "T":
        by = st["bullet"] if st["bullet"] is not None else -0.9
        yc = by
        if L["stop"] is not None: yc = min(by, L["stop"] * SP - 0.1)
        pos = Vector((-2.45, yc + 1.9, Z0 + 0.6)); tgt = Vector((0.0, yc - 0.55, Z0 - 0.08)); foc = (Vector((0, yc, Z0)) - pos).length
    elif name == "M":
        u = (t - L["tman"]) / 4.0
        pos = Vector((-3.3 + 0.3 * u, MY - 4.4 + 0.5 * u, 3.7)); tgt = Vector((0.1, MY + 0.2, 3.0)); foc = (Vector((0, MY, 3.0)) - pos).length
    elif name == "K":
        u = (t - L["tk"]) / T.KNOCK
        pos = Vector((-9.4 + 0.5 * u, HY + 1.2, 3.0)); tgt = Vector((0.2, HY + 1.0 - 2.8 * smooth(u * 1.25), 2.5)); foc = (tgt - pos).length
    else:
        u = (t - L["tw"]) / T.FINALE
        pos = Vector((-5.4 + 0.5 * u, HY - 11.5 + 0.8 * u, 7.2)); tgt = Vector((0.3, -7.5, 1.0)); foc = 11.0
    c.location = pos; K.aim(c, tgt); c.data.dof.focus_distance = foc
    return c


def apply(ctx, t):
    """Pose the whole scene for video time t. Returns (camera, puffs)."""
    st = T.state(t); L = st["L"]; puffs = []
    apply_hero(ctx, st, puffs)
    for b in ctx["bots"]: apply_bottle(ctx, b, st["tau"][b["k"]], st["mode"][b["k"]], L, st, puffs)
    apply_man(ctx, st["man"], puffs)
    mz = ctx["muzzle_rest_y"]
    # bullets (slow motion only)
    by = st["bullet"]
    if st["cam"] == "U" and t >= L["sfire"]: by = mz + 0.25 + 3.2 * (t - L["sfire"] - 0.03)
    mine = GUN_BULLET[L["gun"]]
    for kind, bl in ctx["bullets"].items():
        if kind != mine:
            for bd in bl: set_tree(bd["o"], False)
    for k, bd in enumerate(ctx["bullets"][mine]):
        y = None if by is None else by - k * 1.25 * (1 if st["cam"] != "U" else 1.6)
        on = y is not None and k < min(3, L["shots"]) and y > mz + 0.2
        if on and L["stop"] is not None and k > 0: on = y < (L["stop"] - 0.5) * SP
        set_tree(bd["o"], on)
        if not on: continue
        z = Z0
        if k == 0 and st["sink"]: z = Z0 - (Z0 - TZ - 0.5 * BULLETS[mine]["D"] * MM - 0.02) * smooth(st["sink"])
        bd["o"].location = (0, y, z); bd["o"].rotation_euler = (-(PI / 2) * smooth(st["sink"]) if k == 0 else 0, t * 25, 0)
        stopped = L["stop"] is not None and k == 0 and y > L["stop"] * SP - BR
        show(bd["trail"], not stopped)
    tr = ctx["tracer"]; ton = st["phase"] == "B" and st["gun"] is not None and st["gun"] < 0.04
    show(tr, ton)
    if ton:
        y1 = (L["stop"] * SP if L["stop"] is not None else MY); tr.scale = (1, 1, y1 - mz); tr.location = (0, (y1 + mz) / 2, Z0)
    cam = place_cam(ctx, st)
    return cam, puffs


def project(sc, cam, puffs):
    from bpy_extras.object_utils import world_to_camera_view
    out = []; right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
    for pos, s, al, kind in puffs:
        c = world_to_camera_view(sc, cam, pos)
        if c.z <= 0.05: continue
        e = world_to_camera_view(sc, cam, pos + right * s)
        out.append([round(c.x, 4), round(1 - c.y, 4), round(math.hypot(e.x - c.x, e.y - c.y), 4), round(al, 3), kind, round(c.z, 2)])
    return out


def build():
    sc = Bd.setup_scene(); random.seed(2)
    ctx = {}
    build_range(sc)
    build_bottles(ctx)
    build_hero(ctx, sc)
    build_mannequin(ctx)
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
        t0 = time.time(); t = (f - 1) / FPS
        cam, puffs = apply(ctx, t); sc.camera = cam
        bpy.context.view_layer.update()
        json.dump(project(sc, cam, puffs), open(os.path.join(a.out, f"f{f:05d}.json"), "w"))
        sc.render.filepath = os.path.join(a.out, f"f{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
