"""THE BUSH: a 23 s trench-war Short. See timeline.py for the story.

  python experiments/short_trench/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]"""
import sys, os, math, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortkit as SK
from shortkit import (Actor, soldier, Boom, dust, fly, lerp, clamp, ramp, ease, vlerp, bounce, path, show, set_tree, smooth, make_cam, set_cam, shake_vec, PI, G,
                      mat, box, cyl, sphere, empty, Batch, tex_mat, K, Bd, GS, Vector)
T = SK.load("trench_timeline", os.path.join(HERE, "timeline.py"))
import bpy

BY, RY = -10.5, 10.5            # the two parapets (blue near the camera's home side, red far)
BSY, RSY = -12.3, 12.3          # where the soldiers stand
BLUE_X = [-8.6, -5.6, 5.4, 8.2]
RED_X = [-8.6, -5.8, -3.0, -0.3]
LOOK = Vector((5.7, RSY, 0))    # the red lookout
HOME_P = Vector((1.3, BSY, 0))  # Bo's place in the blue trench
COST_P = Vector((3.9, -13.0, 0))    # the bush he borrows
BUSH2_P = Vector((-2.2, -13.0, 0))  # the bush nobody looked at
A_P, B_P = Vector((0.4, -3.6, 0)), Vector((3.4, 2.6, 0))      # where he freezes
GRAB_P = Vector((3.3, 15.3, 0))
CRATE_P = Vector((2.1, 14.0, 0))
PILE = Vector((-4.2, 15.4, 0))
FREEZE_DROP = 1.42


# ------------------------------------------------------------------ set
def sandbags(B, x0, x1, y, rows, rnd, m):
    n = int((x1 - x0) / 0.92)
    for r in range(rows):
        for k in range(n + (r % 2)):
            x = x0 + (k + 0.5 - 0.5 * (r % 2)) * 0.92
            if x < x0 - 0.3 or x > x1 + 0.3: continue
            B.sphere(0.5, (x + rnd.uniform(-0.04, 0.04), y + rnd.uniform(-0.05, 0.05), 0.2 + r * 0.4), m[(k + r) % len(m)], scale=(0.98, 0.62, 0.46), n=10, solid=False)


def build_set(sc, ctx):
    K.outdoor_light(sc, "day")
    B = Batch(); rnd = random.Random(7)
    grass = tex_mat("noise", "#8CC063", "#7AB356", scale=0.45, rough=0.95)
    mud = tex_mat("noise", "#B08A5E", "#9C774E", scale=0.5, rough=1.0)
    B.box((300, 300, 0.2), (0, 0, -0.1), grass, 0, solid=False)
    B.box((60, 15, 0.04), (0, 0, 0.0), mud, 0, solid=False)                    # no man's land
    for sy in (-1, 1): B.box((60, 4.6, 0.05), (0, sy * 13.2, 0.0), mud, 0, solid=False)      # trench floors
    try:
        K.hills(B, rnd, y=90, n=8); K.clouds(B, rnd, "day")
        K.hills(B, rnd, y=-95, n=8)
    except Exception as e: print("bg", e)
    bags = [mat(c, rough=0.95) for c in ("#C9B487", "#BBA574", "#D2BE93")]
    sandbags(B, -11.5, 11.5, BY, 5, rnd, bags)
    sandbags(B, -11.5, 7.6, RY, 5, rnd, bags)
    sandbags(B, -11.5, 11.5, -16.4, 2, rnd, bags)      # low back wall (blue side only: the camera goes behind the red line)
    dark = mat("#7A5C3C", rough=1.0)
    for k in range(9):      # craters
        x = rnd.uniform(-13, 13); y = rnd.uniform(-6.5, 6.5)
        if abs(x - 2) < 4.5 and abs(y) < 7: x += 7 if x > 2 else -7
        r = rnd.uniform(0.9, 1.8); B.cyl(r, 0.05, (x, y, 0.03), dark, n=18, solid=False); B.cyl(r * 0.7, 0.05, (x, y, 0.035), mat("#5F4630", rough=1.0), n=16, solid=False)
    post = mat("#6B4A2E", rough=0.9); wire = mat("#55585F", rough=0.4, metal=0.8)
    for y in (-7.6, 7.6):      # barbed wire, with a gap where Bo walks
        for x in range(-14, 15, 2):
            if -1.5 < x < 5.5 and y < 0: continue
            if 1.5 < x < 9.5 and y > 0: continue
            B.box((0.12, 0.12, 1.5), (x, y, 0.75), post, 0.01, rot=(rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 0), solid=False)
            if x < 14 and not ((-3.5 < x < 5.5 and y < 0) or (-0.5 < x < 9.5 and y > 0)):
                for z in (0.6, 1.2): B.box((2.0, 0.035, 0.035), (x + 1, y, z), wire, 0, solid=False)
    for (x, y, s, c) in ((-6.5, -3.2, 1.6, "#4CB050"), (7.6, -1.5, 1.4, "#58B85A"), (-3.2, 4.2, 1.7, "#4CB050"), (10.5, 3.5, 1.5, "#46A84C"), (-10.5, 1.0, 1.5, "#58B85A"),
                         (-9.0, -6.0, 1.2, "#46A84C"), (12.0, -5.0, 1.3, "#4CB050"), (-12.5, 6.0, 1.4, "#58B85A")):
        K.bush(B, (x, y, 0), s=s, color=c)
    for k in range(14): K.rock(B, (rnd.uniform(-14, 14), rnd.uniform(-6.8, 6.8), 0), s=rnd.uniform(0.3, 0.7), color=rnd.choice(("#A89684", "#96826E")))
    for sy, col in ((-1, "#2F6FD6"), (1, "#D83A34")):      # flags
        for x in (-10.5, 10.2 if sy < 0 else -1.2):
            B.cyl(0.07, 7.0, (x, sy * 15.2, 3.5), "#C9CED6", n=8, solid=False); B.box((1.9, 0.05, 1.2), (x + 1.0, sy * 15.2, 6.3), mat(col, rough=0.6), 0.01, solid=False)
    try:
        for k, (x, y) in enumerate(((-9.6, -14.6), (9.5, -14.8), (-9.8, 14.6))): K.crate(B, (x, y, 0), s=1.2, rnd=rnd)
    except Exception as e: print("crate", e)
    B.flush("trench")
    # the red ammo pile (goes up with the explosion)
    pile = []; g = random.Random(5); red = mat("#B8261F", rough=0.5); ol = mat("#5C7A3A", rough=0.6); ye = mat("#FFD43B", rough=0.5)
    for k, (dx, dy, dz, kind) in enumerate(((-0.9, 0, 0, "c"), (0.5, 0.1, 0, "c"), (-0.2, 0.05, 0.9, "c"), (1.7, -0.3, 0, "b"), (-2.0, 0.3, 0, "b"), (0.9, 0.9, 0, "b"), (-0.6, -0.9, 0, "c"))):
        e = empty(f"pile{k}", (0, 0, 0))
        if kind == "c":
            box("pc", (1.3, 1.0, 0.86), (0, 0, 0.43), None, e, 0.04, ol); box("pl", (1.32, 0.3, 0.2), (0, 0, 0.5), None, e, 0.0, ye)
        else:
            cyl("pb", 0.5, 1.5, (0, 0, 0.75), red, e, n=14); cyl("pr", 0.52, 0.1, (0, 0, 1.1), ye, e, n=14)
        p0 = PILE + Vector((dx, dy, dz)); a = g.uniform(0, 2 * PI); sp = g.uniform(3, 8)
        pile.append(dict(o=e, p0=p0, v=(sp * math.cos(a), sp * math.sin(a) - 2, g.uniform(11, 19)), w=(g.uniform(-9, 9), g.uniform(-9, 9), g.uniform(-9, 9))))
    ctx["pile"] = pile
    # the grenade crate (on a second crate, so a hand can reach it)
    box("crate_base", (1.5, 1.2, 1.0), (CRATE_P.x, CRATE_P.y, 0.5), None, None, 0.04, mat("#8A6A42", rough=0.8))
    cr = empty("crate", (0, 0, 0)); ctx["crate"] = cr
    box("cr", (1.5, 1.15, 0.9), (0, 0, 0.45), None, cr, 0.05, ol); box("crs", (1.52, 0.34, 0.22), (0, 0, 0.5), None, cr, 0.0, ye)
    for k in range(6): sphere("crg", 0.2, (-0.5 + 0.2 * k, 0.1 * (k % 2) - 0.05, 0.98), mat("#3F6B2E", rough=0.4), cr, scale=(1, 1, 1.2), n=10)
    # the one he leaves
    gr = empty("grenade", (0, 0, -5)); ctx["grenade"] = gr
    sphere("gb", 0.3, (0, 0, 0), mat("#3F6B2E", rough=0.4), gr, scale=(1, 1, 1.25), n=12); cyl("gt", 0.1, 0.2, (0, 0, 0.42), mat("#C9CED6", rough=0.3, metal=0.9), gr, n=8)
    box("gl", (0.06, 0.3, 0.5), (0.14, 0, 0.3), None, gr, 0.01, mat("#C9CED6", rough=0.3, metal=0.9))
    ctx["pin"] = cyl("gpin", 0.12, 0.03, (0, 0, -5), mat("#FFD43B", rough=0.3, metal=0.9), None, n=10)


def build_bush(name, parent, eye_col="#1A1A22", helm=None):
    """The disguise: a bush with an eye slot. Local frame = the character's (front is -Y). Returns dict of parts."""
    e = empty(name, (0, 0, 0), parent); g = random.Random(sum(map(ord, name)))
    greens = [mat(c, rough=0.9) for c in ("#4CB050", "#58B85A", "#46A84C", "#63C266")]
    box("bm", (3.3, 2.5, 2.9), (0, 0, 2.95), None, e, 0.5, greens[0]); box("bt", (2.3, 2.0, 1.4), (0.1, 0, 4.75), None, e, 0.45, greens[1])
    for k, (x, y, z, s) in enumerate(((-1.5, 0.2, 2.6, 1.3), (1.55, -0.2, 3.2, 1.2), (-0.9, -0.9, 4.3, 1.0), (1.0, 0.8, 4.4, 1.1), (0.2, 1.1, 2.6, 1.3), (-0.3, -1.15, 2.2, 1.1), (1.2, -1.0, 2.0, 0.9), (-1.3, 0.9, 3.9, 0.9))):
        box("bl", (s, s, s * 0.85), (x, y, z), None, e, 0.3, greens[(k + 2) % 4])
    for k in range(10): box("lf", (0.3, 0.3, 0.3), (g.uniform(-1.6, 1.6), g.uniform(-1.3, 1.3), g.uniform(1.7, 5.3)), None, e, 0.1, greens[3])
    eyes = empty(name + "_eyes", (0, -1.26, 3.95), e)
    box("slot", (1.5, 0.08, 0.62), (0, 0, 0), None, eyes, 0.12, mat("#17301A", rough=0.9))
    pup = []
    for sx in (-0.36, 0.36):
        sphere("ew", 0.25, (sx, -0.04, 0), mat("#FFFFFF", rough=0.3, emit=0.25), eyes, scale=(1, 0.5, 1.05), n=14)
        pup.append(sphere("ep", 0.12, (sx, -0.15, 0), mat(eye_col, rough=0.2), eyes, scale=(1, 0.5, 1), n=10))
    hl = None
    if helm:
        hl = empty(name + "_helm", (0, 0, 5.2), e)
        sphere("hd", 1.0, (0, 0, 0), mat(helm, rough=0.35, coat=0.5), hl, scale=(1.0, 1.0, 0.62), n=16); cyl("hb", 1.08, 0.08, (0, 0, -0.06), mat(helm, rough=0.35, coat=0.5), hl, n=18)
    for o in e.children_recursive: o.visible_shadow = True
    return dict(o=e, eyes=eyes, pup=pup, helm=hl)


def build_cast(ctx):
    ctx["blue"] = [soldier(f"blue{k}", "blue", (x, BSY, 0), PI, k=k) for k, x in enumerate(BLUE_X)]
    ctx["red"] = [soldier(f"red{k}", "red", (x, RSY, 0), 0.0, k=k + 2) for k, x in enumerate(RED_X)]
    lk = soldier("lookout", "red", tuple(LOOK), 0.0, k=1, gun=None, faces=("angry", "shock", "neutral", "scared")); ctx["lookout"] = lk
    bn = empty("binoc", (0, -0.2, -0.2), lk.rig["handR"]); ctx["binoc"] = bn
    for sx in (-0.22, 0.22): cyl("bn", 0.19, 0.7, (sx, -0.2, 0.1), mat("#23232C", rough=0.4), bn, n=12, rot=(PI / 2, 0, 0))
    q = empty("qmark", (0, 0, 0)); ctx["qmark"] = q; wm = mat("#FFFFFF", emit=1.5)
    box("q1", (0.7, 0.12, 0.2), (0, 0, 1.3), None, q, 0.03, wm); box("q2", (0.2, 0.12, 0.5), (0.25, 0, 1.0), None, q, 0.03, wm); box("q3", (0.45, 0.12, 0.2), (0.1, 0, 0.75), None, q, 0.03, wm)
    box("q4", (0.2, 0.12, 0.35), (-0.05, 0, 0.5), None, q, 0.03, wm); box("q5", (0.22, 0.12, 0.22), (-0.05, 0, 0.1), None, q, 0.03, wm)
    for o in q.children: o.visible_shadow = False
    bo = soldier("bo", "blue", tuple(HOME_P), PI, k=0, faces=("neutral", "happy", "grin", "shock", "smug"), extras=("glasses",)); ctx["bo"] = bo
    ctx["bush"] = build_bush("bush", bo.rig["root"])
    cost = empty("costume", tuple(COST_P)); ctx["costume"] = cost; build_bush("costbush", cost); set_tree(bpy.data.objects["costbush_eyes"], False)
    b2 = empty("bush2root", tuple(BUSH2_P)); b2.rotation_euler = (0, 0, PI); ctx["bush2"] = build_bush("bush2", b2, eye_col="#C81E1E", helm="#B8261F"); ctx["bush2"]["root"] = b2
    bulb = empty("bulb", (0, 0, 0)); ctx["bulb"] = bulb
    sphere("bu", 0.5, (0, 0, 0.3), mat("#FFE45C", emit=6.0), bulb, n=14); cyl("bb", 0.26, 0.34, (0, 0, -0.3), mat("#C9CED6", rough=0.3, metal=0.9), bulb, n=10)
    for k in range(6):
        a = k * PI / 3 + 0.3; box("br", (0.08, 0.08, 0.4), (0.95 * math.cos(a), 0, 0.3 + 0.95 * math.sin(a)), None, bulb, 0.0, mat("#FFE45C", emit=4.0), rot=(0, PI / 2 - a, 0))
    for o in bulb.children: o.visible_shadow = False
    # flashes and tracers: one per shooter
    tm = mat("#FFE9A8", emit=40.0)
    for a in ctx["blue"] + ctx["red"]:
        a.flash = GS.build_flash(); set_tree(a.flash, False)
        a.tracer = cyl(a.name + "_tr", 0.045, 1.0, (0, 0, -5), tm, n=6, rot=(PI / 2, 0, 0)); a.tracer.visible_shadow = False
        sh = T.SHOOTERS[(ctx["blue"] + ctx["red"]).index(a)]; a.period, a.phase, a.dx, a.fv, a.fw = sh["period"], sh["phase"], sh["dx"], sh["fv"], sh["fw"]
    ctx["leaves"] = [box(f"leaf{k}", (0.22, 0.22, 0.08), (0, 0, -5), None, None, 0.03, mat("#63C266", rough=0.9)) for k in range(10)]
    ctx["boom"] = Boom(PILE + Vector((0, 0, 0.8)), n=26, size=2.3, seed=4, debris=34)
    ctx["cam"] = make_cam()


# ------------------------------------------------------------------ per frame
def bo_track(t):
    """Where the bush is and how it moves: (pos, yaw, walk phase or None, speed)."""
    f0, f1 = T.FREEZES
    if t < T.CROSS[0]: return Vector((HOME_P.x, -8.6, 0)), PI, None, 0
    if t < f0[0]: u = ease(t, T.CROSS[0], f0[0] - 0.1); p = vlerp((HOME_P.x, -8.6, 0), A_P, u); return p, PI + 0.15, t * 3.2 if u < 1 else None, 1
    if t < f0[1]: return A_P.copy(), PI + 0.15, None, 0
    if t < f1[0]: u = ease(t, f0[1] + 0.1, f1[0] - 0.1); p = vlerp(A_P, B_P, u); return p, PI - 0.4, t * 3.4 if 0 < u < 1 else None, 1
    if t < f1[1]: return B_P.copy(), PI - 0.4, None, 0
    if t < T.GRAB[0]:
        u = ramp(t, f1[1] + 0.08, T.GRAB[0] - 0.12); u = u * u * (3 - 2 * u) if u > 0.85 else u * 1.02
        p, yaw = path([B_P, (8.9, 8.3, 0), (9.3, 12.6, 0), (6.6, 16.0, 0), GRAB_P], clamp(u))
        if u >= 1: yaw = 0.0
        return p, yaw, t * 5.5 if u < 1 else None, 2
    if t < T.DROP[0] + 0.15: return GRAB_P.copy(), 0.0, None, 0
    if t < T.BOOM[0]:
        u = ramp(t, T.DROP[0] + 0.15, T.BOOM[0]); p, yaw = path([GRAB_P, (6.4, 16.4, 0), (9.4, 13.0, 0), (8.8, 8.0, 0)], u); return p, yaw, t * 3.6, 1
    if t < T.HOME[0]:
        u = ramp(t, T.BOOM[0], T.HOME[0]); p = vlerp((8.0, 1.5, 0), (8.5, -3.6, 0), u); return p, 0.1, t * 1.7, 1      # he walks at the camera and never looks back
    u = ease(t, T.HOME[0], T.T_ARRIVE); p = vlerp((HOME_P.x, -8.4, 0), HOME_P, u); p.z = 2.6 * math.sin(PI * u) if u < 1 else 0
    return p, 0.0, None, 0


def apply_bo(ctx, t, bt, puffs):
    bo = ctx["bo"]; bush = ctx["bush"]; beat = bt
    cold = beat == "COLD"
    st = T.T_REACH - 0.02 if cold else t            # the cold open is the grab, held just before the hand lands
    disguised = cold or t >= T.T_POP
    set_tree(bush["o"], disguised); show(bush["o"], False)
    set_tree(ctx["costume"], not disguised)
    set_tree(ctx["bulb"], False); bo.gun and set_tree(bo.gun["o"], False)
    fz = 0.0 if cold else T.frozen(t)
    if not disguised:      # in the trench: thinking, light bulb, looks at the bush
        bo.visible(True); bo.place(HOME_P, PI)
        think = ease(t, T.IDEA[0], T.IDEA[0] + 0.3) * (1 - ease(t, T.T_BULB - 0.05, T.T_BULB + 0.1))
        look = ease(t, T.T_LOOKBUSH, T.T_LOOKBUSH + 0.2); grab = ease(t, T.T_POP - 0.3, T.T_POP)
        armR = vlerp((0.25, -0.2, -1), (-0.5, -0.9, 0.55), think) if think > 0.02 else None
        if t >= T.T_BULB and grab <= 0: armR = (0.1, -0.5, 1.0)      # finger up: idea!
        armL = vlerp((-0.3, 0, -1), (-1.0, -0.3, 0.1), grab) if grab > 0 else None
        if grab > 0: armR = None
        bo.pose(armL=armL, armR=armR, head=(0.12 * think - 0.1 * look, -0.75 * look), crouch=0.0, twist=-0.5 * grab)
        bo.face("neutral" if t < T.T_BULB else ("happy" if t < T.T_LOOKBUSH else "smug"))
        if t >= T.T_BULB:
            u = bounce(ramp(t, T.T_BULB, T.T_BULB + 0.3)); set_tree(ctx["bulb"], True); show(ctx["bulb"], False)
            ctx["bulb"].location = (HOME_P.x, HOME_P.y, 6.05 + 0.1 * math.sin(t * 6)); ctx["bulb"].scale = (u, u, u)
        return
    # ---- he is a bush
    if cold: pos, yaw, walk, speed = GRAB_P.copy(), 0.0, None, 0
    elif t < T.CROSS[0]:      # pop, then the hop over the sandbags
        u = ease(t, T.T_POP + 0.35, T.CROSS[0]); pos = vlerp(HOME_P, (HOME_P.x, -8.6, 0), u); pos.z = 3.4 * math.sin(PI * u); yaw = PI; walk = None; speed = 0
    else: pos, yaw, walk, speed = bo_track(t)
    pop = bounce(ramp(t, T.T_POP, T.T_POP + 0.3)) if (not cold and t < T.T_POP + 0.4) else 1.0
    wob = 0.06 * math.sin(2 * PI * walk * 2) if walk is not None else 0.0
    shiver = 0.05 * math.sin(t * 70) * math.exp(-(t - T.T_LEAF) / 0.25) if 0 <= t - T.T_LEAF < 1 and not cold else 0.0
    bo.visible(True)
    bo.place(pos, yaw, lean=wob * 0.6 + (0.12 if speed == 2 else 0.0) * (-1), roll=wob + shiver, z=-FREEZE_DROP * fz)
    # arms: reaching for the crate (cold open + grab), then carrying it on his head
    armL = armR = None
    if cold: r = 0.25 + 0.6 * smooth(t / T.COLD[1]); armL = vlerp((-0.2, -0.3, -1), (0.0, -1.3, -0.72), r)
    elif T.GRAB[0] - 0.1 <= t < T.T_LIFT: armL = (0.0, -1.3, -0.72)
    carrying = (not cold) and t >= T.T_LIFT
    if carrying and T.frozen(t) < 0.5 and t < T.T_RELEASE + 0.2: armL, armR = (-0.35, 0, 1), (0.35, 0, 1)
    if T.T_RELEASE - 0.35 <= t < T.T_RELEASE + 0.15 and not cold: armR = (0.9, 0.4, -0.4)      # he lets one go
    bo.pose(walk=walk, amp=0.75 if speed == 2 else 0.5, armL=armL, armR=armR, bob=1.0)
    bush["o"].scale = (pop, pop, pop)
    # eyes: shut when frozen; one peeks when the bullet clips him
    peek = (not cold) and T.T_LEAF + 0.25 <= t < T.FREEZES[1][1]
    eyes_on = fz < 0.5 or peek
    set_tree(bush["eyes"], eyes_on); show(bush["eyes"], False)
    if eyes_on:
        look = (0.0, 0.0)
        if cold: look = (-0.08, -0.02)
        elif peek: look = (0.09 * math.sin(t * 9), 0.0)
        elif T.GRAB[0] <= t < T.T_TURN[0]: look = (-0.08, -0.03)
        elif speed: look = (0.05 * math.sin(t * 5), 0.0)
        for k, p in enumerate(bush["pup"]):
            sx = (-0.36, 0.36)[k]; p.location = (sx + look[0], -0.15, look[1])
    # dust behind a sprinting bush, leaves when the bullet clips him
    if speed == 2 and walk is not None:
        for j in range(5): dust(puffs, pos + Vector((0, 0, 0.1)), (t * 7 + j / 5) % 1 * 0.45, n=2, r=1.1, life=0.45, seed=j + int(t * 7), a=0.28)
    if not cold:
        for k, lf in enumerate(ctx["leaves"]):
            tau = t - T.T_LEAF; on = 0 <= tau < 1.2
            show(lf, on)
            if on:
                g = random.Random(k); p, rest, tr = fly(B_P + Vector((g.uniform(-0.5, 0.5), 0.9, 4.6)), (g.uniform(-3, 3), g.uniform(1, 4), g.uniform(2, 6)), tau, 0.05, g=9.0)
                lf.location = p; lf.rotation_euler = (tr * 9, tr * 7, k)
    else:
        for lf in ctx["leaves"]: show(lf, False)
    # the crate
    cr = ctx["crate"]; top = Vector((CRATE_P.x, CRATE_P.y, 1.0))
    if cold or t < T.T_LIFT: cr.location = top; cr.rotation_euler = (0, 0, 0.1); set_tree(cr, True)
    elif t < T.HOME[1] + 1:
        u = ease(t, T.T_LIFT, T.T_LIFT + 0.3); bpy.context.view_layer.update()
        head = Vector((pos.x, pos.y, pos.z - FREEZE_DROP * fz + 5.42))
        cr.location = vlerp(top, head, u) + Vector((0, 0, 1.2 * math.sin(PI * u))); cr.rotation_euler = (wob * 1.5, wob, 0.1 + yaw * u)
    show(cr, False)


def shooters(ctx, t, bt, puffs, tb):
    """Both trenches firing: recoil, flash, a tracer across the field, dust where it lands. tb = time since the bang."""
    k = 0
    for team, xs, sy, yaw in (("blue", BLUE_X, BSY, PI), ("red", RED_X, RSY, 0.0)):
        for i, a in enumerate(ctx[team]):
            red = team == "red"; p0 = Vector((xs[i], sy, 0)); k += 1
            flying = red and tb is not None and tb > 0.02 + 0.012 * abs(xs[i] - PILE.x)
            cheering = (not red) and tb is not None
            n = math.floor((t - a.phase) / a.period); ts = n * a.period + a.phase; tau = t - ts
            firing = not flying and not cheering and bt != "HOME"
            if bt == "COLD": tau = (t + a.phase * 2) % 0.9      # slowed: a couple of lazy shots
            rec = GS.recoil_env(tau, 0.03, 0.12) if firing else 0.0
            if flying and bt == "HOME": a.place((xs[i], 60, -30), 0); set_tree(a.flash, False); show(a.tracer, False); continue
            if flying:
                d = tb - (0.02 + 0.012 * abs(xs[i] - PILE.x)); away = (xs[i] - PILE.x); v = (away * 1.3 + a.fv[0] * 0.3, -6.5 - abs(a.fv[1]) * 0.5, a.fv[2] * (1.25 - 0.04 * abs(away)))
                p, rest, tr = fly(p0 + Vector((0, 0, 0.4)), v, d, 0.5)
                a.place(p, yaw=a.fw[2] * tr, lean=a.fw[0] * tr if not rest else PI / 2, roll=a.fw[1] * tr * 0.4 if not rest else 0.0)
                a.pose(armL=(-1, 0, 0.6), armR=(1, 0, 0.6), walk=tr * 3, amp=0.9); a.face("shock"); set_tree(a.gun["o"], False); a.helmet_off(d, v=(a.fv[0] * 0.2, -3, 9))
                if rest: dust(puffs, p, d - tr, n=5, r=1.2, life=0.5, seed=k)
            elif cheering:
                j = abs(math.sin((t + 0.13 * i) * 9)) if (tb > 0.5) else 0.0
                a.place(p0, yaw, z=0.7 * j); a.pose(armL=(-0.5, 0, 1), armR=(0.5, 0, 1), head=(-0.2, 0.0)); a.face("laugh" if tb > 0.5 else "shock"); set_tree(a.gun["o"], False); a.helmet_off(None)
                if bt == "HOME" and t >= T.T_EYES:      # they all look at the other bush
                    a.place(p0, yaw); a.pose(armL=None, armR=None, head=(0.0, clamp((BUSH2_P.x - xs[i]) * 0.25, -1.1, 1.1) * -1)); a.face("shock")
            else:
                a.place(p0, yaw); a.pose(); a.aim(recoil=rec); a.face("angry"); set_tree(a.gun["o"], True); show(a.gun["o"], False)
                hl = (t - T.T_HELMET) if (team == "blue" and i == 1 and bt in ("WAR", "IDEA")) else None
                a.helmet_off(hl, v=(1.2, -2.5, 8.0))
                if hl is not None and hl >= 0: a.face("shock"); a.aim(lowered=ease(hl, 0, 0.2)); rec = 0; firing = False
            fl = firing and 0 <= tau < 0.05
            set_tree(a.flash, fl); show(a.flash, False); tr_on = firing and 0.0 <= tau < 0.16
            show(a.tracer, tr_on)
            if fl or tr_on:
                bpy.context.view_layer.update(); mz = a.muzzle()
                if fl:
                    from mathutils import Matrix
                    s = 0.55 * (0.5 + 0.5 * math.sin(min(1.0, tau / 0.03) * PI / 2)); a.flash.matrix_world = a.gun["o"].matrix_world @ Matrix.Translation((0, a.gun["muz"], 0.14)) @ Matrix.Scale(s, 4)
                tgt = Vector((xs[i] + a.dx + 2.0 * math.sin(n * 2.3), -sy * 0.86, 2.6 + 0.5 * math.sin(n * 1.7)))
                if tr_on:
                    u0 = clamp(tau / 0.16 - 0.25); u1 = clamp(tau / 0.16 + 0.05); pa = mz.lerp(tgt, u0); pb = mz.lerp(tgt, u1); mid = (pa + pb) / 2; dv = pb - pa
                    a.tracer.location = mid; a.tracer.scale = (1, 1, max(0.05, dv.length)); a.tracer.rotation_euler = dv.to_track_quat('Z', 'Y').to_euler()
            if firing:
                tgt = Vector((xs[i] + a.dx + 2.0 * math.sin(n * 2.3), -sy * 0.86, 2.2))
                dust(puffs, tgt, tau - 0.14, n=3, r=0.6, life=0.35, seed=k * 7 + n % 5, a=0.22)
                dust(puffs, Vector((xs[i], sy * 0.82, 3.4)), tau, n=2, r=0.45, life=0.3, seed=k, kind="g", a=0.16)


def apply_lookout(ctx, t, bt):
    lk = ctx["lookout"]; q = ctx["qmark"]; set_tree(q, False)
    tb = (t - T.T_BANG) * (0.55 if bt == "BOOM" else 1.0)
    if bt == "HOME": lk.place((0, 60, -30)); return
    if bt in ("BOOM", "HOME") and tb > 0.06:
        v = (5.0, -7.0, 17.0); p, rest, tr = fly(LOOK + Vector((0, 0, 0.4)), v, tb - 0.06, 0.5)
        lk.place(p, yaw=5 * tr, lean=6 * tr if not rest else PI / 2); lk.pose(armL=(-1, 0, 0.6), armR=(1, 0, 0.6)); lk.face("shock"); lk.helmet_off(tb - 0.06, v=(2, -3, 10)); set_tree(ctx["binoc"], False)
        return
    lk.helmet_off(None)
    yaw = 0.0; head = 0.0; binoc = True; face = "angry"; arms = ((-0.25, -0.75, 0.55), (0.25, -0.75, 0.55))
    if bt == "COLD": head = 0.25 + 0.5 * smooth(t / T.COLD[1]); binoc = False; arms = (None, None); face = "neutral"      # his head has started to turn...
    elif bt in ("WAR", "IDEA"): head = 0.5 * math.sin(t * 1.3)
    elif bt == "CROSS":
        f0, f1 = T.FREEZES; pos = bo_track(t)[0]
        want = math.atan2(pos.x - LOOK.x, -(pos.y - LOOK.y))      # head yaw that looks at the bush
        w = max(ease(t, f0[0] - 0.25, f0[0]) * (1 - ease(t, f0[1] - 0.1, f0[1] + 0.15)), ease(t, f1[0] - 0.25, f1[0]) * (1 - ease(t, f1[1] - 0.1, f1[1] + 0.15)))
        head = lerp(0.9 + 0.2 * math.sin(t * 2), -want, w)
    elif bt in ("GRAB", "DROP"):
        a, b = T.T_TURN; w = ease(t, a, a + 0.25) * (1 - ease(t, b - 0.05, b + 0.25))
        yaw = PI * 0.82 * w; binoc = w < 0.3; head = 0.2 * (1 - w)
        if w > 0.5:
            arms = (None, None); face = "neutral"
            if t > a + 0.75: arms = ((-1, -0.3, 0.25), (1, -0.3, 0.25))      # the shrug
            set_tree(q, True); show(q, False); q.location = (LOOK.x, LOOK.y, 5.9 + 0.12 * math.sin(t * 7)); q.rotation_euler = (0, 0, 0.0); s = bounce(ramp(t, a + 0.3, a + 0.55)); q.scale = (s, s, s)
        elif w <= 0.3 and t > b: arms = ((-0.25, -0.75, 0.55), (0.25, -0.75, 0.55))
    lk.place(LOOK, yaw); lk.pose(armL=arms[0], armR=arms[1], head=(0.0, head)); lk.face(face)
    set_tree(ctx["binoc"], binoc); show(ctx["binoc"], False)


def apply_grenade(ctx, t, bt, puffs):
    gr = ctx["grenade"]; pin = ctx["pin"]; on = T.T_RELEASE <= t < T.T_BANG and bt != "COLD"
    set_tree(gr, on); show(gr, False); show(pin, on and t >= T.T_PIN)
    pos = None
    if on:
        tau = t - T.T_RELEASE; x0 = GRAB_P.x + 1.4; x1 = PILE.x + 1.9; u = 1 - (1 - ramp(tau, 0, 1.25)) ** 2
        x = lerp(x0, x1, u); y = lerp(GRAB_P.y + 0.6, PILE.y - 0.2, u); z = 0.32 + 1.6 * abs(math.cos(tau * 7)) * math.exp(-tau / 0.28)
        pos = Vector((x, y, z)); gr.location = pos; gr.rotation_euler = (0.3, -(x - x0) / 0.33, 0.4)
        if t >= T.T_PIN:
            p, rest, tr = fly((lerp(x0, x1, 1 - (1 - ramp(T.T_PIN - T.T_RELEASE, 0, 1.25)) ** 2), GRAB_P.y + 0.3, 0.8), (1.5, 2.5, 5.0), t - T.T_PIN, 0.04); pin.location = p; pin.rotation_euler = (PI / 2 + 9 * tr, 5 * tr, 0)
    return pos


def apply_end(ctx, t, bt):
    b2 = ctx["bush2"]; op = bt == "HOME" and t >= T.T_EYES
    set_tree(b2["eyes"], op); show(b2["eyes"], False); set_tree(b2["helm"], True); show(b2["helm"], False)
    u = bounce(ramp(t, T.T_EYES, T.T_EYES + 0.25)) if op else 0.0
    b2["helm"].location.z = 4.2 + 1.25 * u      # the red helmet rises out of the leaves
    b2["root"].location.z = 0.0; b2["o"].rotation_euler = (0, 0, 0.04 * math.sin(t * 40) * math.exp(-(t - T.T_EYES) / 0.2) if op else 0.0)


def place_cam(ctx, t, bt, bo_pos, gren, tb):
    c = ctx["cam"]; sh = shake_vec(tb, 0.5, 0.3) if tb is not None else None
    if bt == "COLD":
        u = t / T.COLD[1]; set_cam(c, (0.9 + 0.2 * u, 1.0 + 1.2 * u, 7.4), (2.7, 14.0, 4.1), lens=50 + 5 * u, fstop=6.3)
    elif bt == "WAR":
        if t < T.T_HELMET - 0.25: u = ramp(t, T.WAR[0], T.T_HELMET); set_cam(c, (-6.5 + 1.2 * u, -19.5 + 0.8 * u, 7.6), (1.0, 5.0, 1.6), lens=23, fstop=8)
        else: u = ramp(t, T.T_HELMET - 0.25, T.WAR[1]); set_cam(c, (-3.2, -5.2 + 0.3 * u, 4.4), (-5.2, -12.3, 4.3), lens=38, fstop=4)
    elif bt == "IDEA":
        u = ramp(t, T.IDEA[0], T.IDEA[1]); push = ease(t, T.T_BULB - 0.1, T.T_BULB + 0.15)
        if t < T.T_POP + 0.35: set_cam(c, (0.6, -5.2 + 0.8 * push, 4.4), (1.9, -12.3, 4.7), lens=36 + 4 * push, fstop=4)
        else: set_cam(c, (-6.5, -9.5, 2.2), (1.5, -9.6, 3.0), lens=30, fstop=5.6)      # side view: the bush hops over the sandbags
    elif bt == "CROSS":
        f0, f1 = T.FREEZES; p = bo_pos
        if t < f0[0]: set_cam(c, (p.x + 3.2, p.y + 8.5, 1.9), (p.x, p.y, 2.9), lens=32, fstop=4)
        elif t < f0[1]: u = ramp(t, f0[0], f0[1]); set_cam(c, (9.4, 17.2, 6.6), (A_P.x + 2.0, A_P.y + 6, 2.2), lens=40 + 3 * u, fstop=9)      # over the lookout's shoulder
        elif t < f1[0]: set_cam(c, (p.x + 5.5, p.y + 7.0, 2.4), (p.x, p.y, 2.9), lens=34, fstop=4)
        elif t < f1[1]: u = ramp(t, f1[0], f1[1]); set_cam(c, (p.x - 1.2, p.y + 6.6 - 0.5 * u, 2.3), (p.x, p.y, 2.3), lens=27 + 3 * u, fstop=4)
        else: set_cam(c, (17.5, 1.0, 9.0), (lerp(6.5, 7.5, ramp(t, f1[1], T.GRAB[0])), lerp(5, 12, ramp(t, f1[1], T.GRAB[0])), 1.5), lens=27, fstop=8)
    elif bt == "GRAB":
        u = ramp(t, T.GRAB[0], T.GRAB[1]); set_cam(c, (0.8, 1.6 + 0.6 * u, 9.2), (3.0, 14.0, 3.9), lens=52 + 4 * u, fstop=6.3)
    elif bt == "DROP":
        g = gren if gren is not None else Vector((GRAB_P.x + 1.4, GRAB_P.y + 0.6, 0.4))
        if t < T.T_RELEASE: set_cam(c, (2.0, 21.5, 3.2), (GRAB_P.x + 0.6, GRAB_P.y, 2.8), lens=34, fstop=4)
        else: set_cam(c, (g.x + 1.7, g.y + 3.6, 1.0), (g.x - 1.6, g.y - 0.8, 0.8), lens=28, fstop=3.2)
    elif bt == "BOOM":
        u = ramp(t, T.BOOM[0], T.BOOM[1]); set_cam(c, (10.2 - 0.4 * u, -9.6 - 0.6 * u, 2.0), (3.2, 9.0, 5.4 + 0.8 * u), lens=24, fstop=8, shake=sh)
    else:
        if t < T.T_EYES - 0.12: u = ramp(t, T.HOME[0], T.T_EYES); set_cam(c, (0.2, -3.4 + 0.5 * u, 4.4), (0.2, -12.6, 3.9), lens=22, fstop=6.3)
        else: u = ramp(t, T.T_EYES - 0.12, T.HOME[1]); set_cam(c, (-1.6, -6.6 + 0.6 * u, 4.0), (-2.2, -13.0, 3.9), lens=52 + 8 * u, fstop=4)
    return c


def apply(ctx, t):
    """Pose everything for video time t. Returns (camera, puffs)."""
    bt = T.beat(t); puffs = []
    tb = (t - T.T_BANG) if t >= T.T_BANG else None
    if tb is not None and bt == "BOOM": tb *= 0.55      # the explosion plays in slow motion
    apply_bo(ctx, t, bt, puffs)
    shooters(ctx, t, bt, puffs, tb)
    apply_lookout(ctx, t, bt)
    gren = apply_grenade(ctx, t, bt, puffs)
    apply_end(ctx, t, bt)
    ctx["boom"].apply(tb, puffs)
    for pd in ctx["pile"]:
        if tb is None: pd["o"].location = pd["p0"]; pd["o"].rotation_euler = (0, 0, 0); continue
        p, rest, tr = fly(pd["p0"], pd["v"], tb, 0.1); pd["o"].location = p; pd["o"].rotation_euler = (pd["w"][0] * tr, pd["w"][1] * tr, pd["w"][2] * tr)
    bpy.context.view_layer.update()
    bo_pos = ctx["bo"].rig["root"].location.copy()
    cam = place_cam(ctx, t, bt, bo_pos, gren, tb)
    return cam, puffs


def build():
    sc = Bd.setup_scene(); random.seed(2); ctx = {}
    build_set(sc, ctx); build_cast(ctx)
    return sc, ctx


if __name__ == "__main__":
    SK.run(T, build, apply)
