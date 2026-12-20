"""DON'T WAKE HIM: a 22 s Short. See timeline.py for the story.

  python experiments/short_giant/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]"""
import sys, os, math, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortkit as SK
from shortkit import (Actor, dust, lerp, clamp, ramp, ease, vlerp, bounce, show, set_tree, make_cam, set_cam, shake_vec, PI,
                      mat, box, cyl, sphere, empty, Batch, tex_mat, K, Bd, Vector)
T = SK.load("giant_timeline", os.path.join(HERE, "timeline.py"))
import bpy

S = 7.0                              # the giant is seven times a townsperson
Y0 = -8.0                            # his heels (he lies on his back along +Y, head away from the main camera)
ZR = 0.43 * S                        # root height so that his back is on the grass
HS = 0.6                             # Nib
DUCK = Vector((-0.75, 6.2))
P_START = Vector((1.1, 6.4))
ON = DUCK + Vector((0.42, 0.2))      # where Nib stands when his front foot is on the duck
P_PHONE = Vector((0.6, 8.6))
P_KEY = Vector((0.3, 10.2))
KEY0 = Vector((-1.2, 11.2))           # where the key lies on his chest
CH = Vector((-15.0, 8.5, 0))          # the chest, on the grass by his arm
P_CHEST = Vector((-12.4, 8.1))


def build_duck():
    e = empty("duck", (0, 0, 0)); y = mat("#FFD21F", rough=0.3, coat=0.6)
    sphere("dbody", 0.42, (0, 0, 0.34), y, e, scale=(1.15, 0.9, 0.8)); sphere("dhead", 0.26, (0.3, 0, 0.72), y, e)
    box("dbeak", (0.24, 0.2, 0.08), (0.56, 0, 0.68), "#FF8A1E", e, 0.03); box("dtail", (0.16, 0.2, 0.16), (-0.5, 0, 0.5), None, e, 0.05, y)
    for sy in (-1, 1): sphere("deye", 0.045, (0.47, sy * 0.13, 0.8), mat("#111118", rough=0.2), e)
    return e


def build_key():
    e = empty("key", (0, 0, 0)); e.scale = (2.2, 2.2, 2.2); g = mat("#FFC93B", rough=0.22, metal=0.9, emit=0.25)
    cyl("kring", 0.36, 0.1, (0, 0, 0), g, e, n=20); cyl("khole", 0.17, 0.12, (0, 0, 0), mat("#7A5A14", rough=0.5), e, n=16)
    box("kshaft", (0.12, 0.95, 0.1), (0, -0.8, 0), None, e, 0.02, g)
    for k, w in enumerate((0.3, 0.22)): box(f"ktooth{k}", (w, 0.12, 0.1), (w / 2, -1.2 + 0.24 * k, 0), None, e, 0.02, g)
    return e


def build_chest():
    e = empty("chest", tuple(CH)); wood = tex_mat("noise", "#8A5A33", "#7A4B28", scale=0.5, rough=0.8); gold = mat("#FFC93B", rough=0.25, metal=0.9)
    box("cbase", (3.4, 2.3, 1.5), (0, 0, 0.75), None, e, 0.08, wood); box("cin", (3.1, 2.0, 0.06), (0, 0, 1.46), "#3A2414", e)
    for sx in (-1.25, 0, 1.25): box("cband", (0.24, 2.36, 1.56), (sx, 0, 0.76), None, e, 0.03, gold)
    lid = empty("lid", (0, 1.15, 1.5), e)
    box("clid", (3.4, 2.3, 0.7), (0, -1.15, 0.35), None, lid, 0.2, wood)
    for sx in (-1.25, 0, 1.25): box("lband", (0.24, 2.36, 0.74), (sx, -1.15, 0.36), None, lid, 0.06, gold)
    box("lock", (0.5, 0.14, 0.56), (0, -1.2, 1.3), None, e, 0.05, gold); cyl("lhole", 0.09, 0.16, (0, -1.21, 1.3), mat("#23232C"), e, rot=(PI / 2, 0, 0), n=10)
    # the treasure
    c = empty("clock", (0, 0, 1.56), e); red = mat("#F0202C", rough=0.25, coat=0.8); steel = mat("#C9CED6", rough=0.25, metal=0.9)
    body = empty("clockb", (0, 0, 0.72), c)
    cyl("ccase", 0.62, 0.42, (0, 0, 0), red, body, rot=(PI / 2, 0, 0), n=28); cyl("cface", 0.52, 0.44, (0, -0.01, 0), mat("#FFFFFF", rough=0.4, emit=0.3), body, rot=(PI / 2, 0, 0), n=28)
    for k in range(12):
        a = k * PI / 6; box("ctick", (0.05, 0.02, 0.12 if k % 3 == 0 else 0.07), (0.44 * math.sin(a), -0.235, 0.44 * math.cos(a)), "#23232C", body, rot=(0, a, 0))
    hh = empty("hhour", (0, -0.24, 0), body); box("hh", (0.07, 0.02, 0.28), (0, 0, 0.12), "#23232C", hh); hh.rotation_euler = (0, 7 * PI / 6 - 0.04, 0)
    hm = empty("hmin", (0, -0.25, 0), body); box("hm", (0.05, 0.02, 0.42), (0, 0, 0.19), "#23232C", hm)
    sphere("hpin", 0.05, (0, -0.25, 0), "#F0202C", body)
    bells = []
    for sx in (-1, 1):
        b = sphere("bell", 0.28, (sx * 0.4, 0, 0.62), steel, body, scale=(1, 1, 0.7)); bells.append(b)
        box("cfoot", (0.1, 0.1, 0.3), (sx * 0.36, 0, -0.66), None, body, 0.03, steel, rot=(0, -sx * 0.4, 0))
    ham = empty("ham", (0, 0, 0.66), body); box("hams", (0.05, 0.05, 0.3), (0, 0, 0.12), None, ham, 0, steel); sphere("hamb", 0.09, (0, 0, 0.3), steel, ham)
    return dict(o=e, lid=lid, clock=c, body=body, hm=hm, ham=ham, bells=bells)


def build_set(sc, ctx):
    K.outdoor_light(sc, "day")
    B = Batch(); rnd = random.Random(21)
    B.box((500, 500, 0.2), (0, 0, -0.1), tex_mat("noise", "#8CC063", "#7AB356", scale=0.45, rough=0.95), 0, solid=False)
    try:
        K.hills(B, rnd, y=120, n=8); K.clouds(B, rnd, "day")
    except Exception as e: print("bg", e)
    for (x, y, s) in ((-17, 30, 2.6), (15, 36, 3.0), (-24, 14, 2.2), (25, 20, 2.4), (-13, 42, 2.8), (4, 46, 3.2), (-30, 34, 2.5), (31, 40, 2.7)): K.tree(B, (x, y, 0), s=s, rnd=rnd)
    for (x, y, s) in ((-11, 2, 1.3), (14, 15, 1.1), (-13, 19, 1.5), (17, -2, 1.2)): K.bush(B, (x, y, 0), s=s)
    K.rock(B, (0, 21.5, 0), s=5.2); K.rock(B, (-4.5, 22.5, 0), s=3.0); K.rock(B, (4.6, 22.8, 0), s=3.3)      # his pillow
    K.flowers(B, rnd, -22, 22, -12, 28, n=70); K.grass_tufts(B, rnd, -24, 24, -14, 30, n=80)
    B.flush("meadow")
    ctx["duck"] = build_duck(); ctx["key"] = build_key(); ctx["chest"] = build_chest()


def build_cast(ctx):
    g = Actor("giant", (0, Y0, ZR), 0.0, faces=("calm", "angry", "shock"), size=S, skin="#9CCB6E", shirt="#8A5A33", pants="#5A4630", hat_style="hair", hair="#3A2A1E",
              hair_style="spiky", shoes="#3A2A1E", sleeves="short")
    ctx["giant"] = g
    n = Actor("nib", (0, 0, 0), 0.0, faces=("scared", "shock", "happy", "grin", "squeeze", "neutral", "laugh"), size=HS, skin="#F6C27E", shirt="#FF5A3C", pants="#2F4A7A",
              hat="#3A6FE8", hat_style="cap", hair="#5A3A1E", shoes="#FFFFFF")
    ctx["nib"] = n; ctx["phone"] = Bd.prop("phone", n.rig, "R")
    ctx["belly"] = sphere("nib_balloon", 1.0, (0, 0, 0.85), mat("#FF5A3C", rough=0.45, coat=0.4), n.rig["torso"])
    ctx["cam"] = make_cam()


# ------------------------------------------------------------------ per frame
def breath(t):
    return 0.5 + 0.5 * math.sin(2 * PI * t / 2.6)


def apply_giant(ctx, t, bt, puffs):
    g = ctx["giant"]; b = breath(t) if t < T.T_EYE else 0.6
    g.rig["torso"].scale = (1.0, 1.0 + 0.07 * b, 1.0)
    head = (0.95 + 0.04 * b, 0.0); face = "calm"; armR = None; armL = None
    stir = max([math.exp(-(t - x) / 0.35) for x in [T.T_SQUEAK] + T.RINGS + [T.T_SLAP] if t >= x] + [0.0])
    head = (head[0] + 0.05 * stir * math.sin(t * 38), 0.08 * stir * math.sin(t * 31))
    if T.T_LIFT <= t < T.T_EYE:      # scratches his belly in his sleep; the hand stays there
        u = ease(t, T.T_LIFT, T.T_SLAP - 0.08); v = ease(t, T.T_SLAP - 0.08, T.T_SLAP)
        d = vlerp(vlerp((0.0, 0.0, -1.0), (0.1, -1.0, -0.5), u), (-0.5, -0.42, -0.75), v)
        if t >= T.T_SLAP: w = t - T.T_SLAP; d = d + Vector((0.08 * math.sin(w * 22), 0, 0.06 * math.sin(w * 22))) * (1 - ramp(w, 0.5, 0.7))
        d = vlerp(d, vlerp((0.1, -1.0, -0.5), (0.0, 0.0, -1.0), ease(t, T.T_SLAP + 1.0, T.KEY[0] + 0.5)), ease(t, T.T_SLAP + 0.7, T.T_SLAP + 1.0))
        armR = tuple(d) if t < T.KEY[0] + 0.5 else None
    if t >= T.T_FACE and t < T.T_EYE: head = (0.95 + 0.03 * math.sin(t * 55), 0.03 * math.sin(t * 47))      # the eyelids tremble
    if t >= T.T_EYE:
        u = ease(t, T.T_EYE, T.T_EYE + 0.25); face = "shock" if t < T.T_EYE + 0.22 else "angry"; head = (0.95 + 0.25 * u, 0.25 * ease(t, T.T_RUN - 0.2, T.T_RUN + 0.3))
        v = ease(t, T.T_RUN - 0.1, T.DURATION); armL = tuple(vlerp((0.0, 0.0, -1.0), (-0.35, -1.0, -0.15), v)); armR = tuple(vlerp((0, 0, -1), (0.4, -0.9, -0.5), v))
    g.place((0, Y0, ZR), 0.0, lean=-PI / 2); g.pose(armL=armL, armR=armR, head=head); g.face(face)
    if t < T.T_EYE:      # zzz: little white puffs from his nose, one per breath
        ph = (t / 2.6) % 1.0
        if ph < 0.6: puffs.append((Vector((0.6 + 1.5 * ph, 15.5 - 1.0 * ph, 12.5 + 5.0 * ph)), 0.5 + 1.2 * ph, 0.3 * (1 - ph / 0.6), "w"))
    return ZR + 0.43 * S * (1.0 + 0.07 * b)      # where the top of his belly is right now


def nib_state(t, zb):
    """Everything about Nib at time t. z is absolute (feet)."""
    st = dict(pos=P_START.copy(), z=zb, yaw=-PI / 2, walk=None, amp=0.4, face="scared", armL=None, armR=None, head=(0.0, 0.0), lean=0.0, roll=0.0, sc=(1.0, 1.0), crouch=0.0, bend=0.0, phone=False)
    tip = dict(armL=(-0.55, -0.25, 0.8), armR=(0.55, -0.25, 0.8))
    if t < T.T_SQUEAK:      # the step that should not happen: in the air, one foot over the duck
        u = t / T.T_SQUEAK; st.update(tip); st["pos"] = vlerp(P_START, ON, u ** 1.5); st["z"] = zb + 0.9 * (1 - u ** 2.2) + 0.5
        st["walk"] = 0.25; st["amp"] = 0.75; st["head"] = (0.1, 0.7); st["face"] = "scared"; st["lean"] = 0.0
    elif t < T.T_GO:        # on the duck. Frozen.
        w = t - T.T_SQUEAK; st.update(tip); st["pos"] = ON.copy(); st["z"] = zb + 0.5 * (0.45 + 0.1 * math.exp(-w / 0.1))
        st["walk"] = 0.25; st["amp"] = 0.75; st["face"] = "shock"; st["head"] = (0.0, 0.7 + 0.03 * math.sin(t * 50))
    elif t < T.RINGS[0]:    # tiptoes on
        u = ease(t, T.T_GO, T.RINGS[0] - 0.1); q, yaw = SK.path([tuple(ON) + (0,), (-0.2, 7.4, 0), tuple(P_PHONE) + (0,)], u)
        st["pos"] = Vector((q.x, q.y)); st["yaw"] = yaw; st["walk"] = t * 2.2; st["amp"] = 0.5; st["z"] = zb + 0.18 * abs(math.sin(2 * PI * t * 2.2))
        st["armL"] = (-0.35, -0.85, 0.15); st["armR"] = (0.35, -0.85, 0.15); st["head"] = (0.0, 0.5 * math.sin(t * 4)); st["face"] = "scared"
    elif t < T.KEY[0]:      # the phone
        st["pos"] = P_PHONE.copy(); st["yaw"] = lerp(2.9, 0.0, ease(t, T.RINGS[0], T.RINGS[0] + 0.25)); st["face"] = "shock"
        st["z"] = zb + (0.7 * math.sin(PI * ramp(t, T.RINGS[0], T.RINGS[0] + 0.3)) if t < T.RINGS[0] + 0.3 else 0.0)
        if t < T.T_OUT: st["armL"] = (-0.6, -0.3, 0.8); st["armR"] = (0.6, -0.3, 0.8)
        elif t < T.T_GULP:
            u = ease(t, T.T_GULP - 0.4, T.T_GULP); st["phone"] = True; sh = 0.06 * math.sin(t * 60)
            st["armR"] = tuple(vlerp((0.35 + sh, -0.9, 0.25), (0.12, -0.5, 0.95), u)); st["armL"] = (-0.7, -0.4, 0.6)
            st["head"] = (-0.25 * u, 0.9 * math.sin((t - T.T_OUT) * 5.5) * (1 - u)); st["face"] = "scared" if u < 0.3 else "squeeze"
        elif t < T.BUZZ[1]:
            bz = 1.0 if T.BUZZ[0] <= t else 0.0; st["pos"] = P_PHONE + Vector((0.07 * bz * math.sin(t * 150), 0)); st["roll"] = 0.05 * bz * math.sin(t * 150)
            st["armL"] = (-0.3, -0.9, -0.35); st["armR"] = (0.3, -0.9, -0.35); st["face"] = "squeeze" if t < T.BUZZ[0] else "scared"; st["head"] = (0.25, 0.0)
        elif t < T.T_SLAP: st["face"] = "happy"; st["head"] = (-0.3 * ease(t, T.BUZZ[1], T.T_SLAP), 0.0)      # ...then a shadow comes over him
        else:
            w = t - T.T_SLAP; st["z"] = zb + (1.1 * math.sin(PI * w / 0.45) if w < 0.45 else 0.0); st["face"] = "shock"; st["armL"] = (-0.6, -0.3, 0.8); st["armR"] = (0.6, -0.3, 0.8)
            st["head"] = (0.0, 0.9 * ease(t, T.T_SLAP + 0.4, T.T_SLAP + 0.7))
    elif t < T.T_GRAB:      # on to the key
        u = ease(t, T.KEY[0], T.T_GRAB - 0.3); st["pos"] = vlerp(P_PHONE, P_KEY, u); st["yaw"] = PI; st["walk"] = t * 3.0 if u < 1 else None; st["amp"] = 0.5
        st["z"] = zb + (0.15 * abs(math.sin(2 * PI * t * 3.0)) if u < 1 else 0.0); st["armL"] = (-0.35, -0.85, 0.15); st["armR"] = (0.35, -0.85, 0.15)
        if u >= 1: v = ease(t, T.T_GRAB - 0.3, T.T_GRAB); st["bend"] = 0.7 * v; st["armR"] = (0.2, -0.9, -0.4); st["face"] = "happy"
    elif t < T.T_FLOAT:     # got it... and the sneeze
        st["pos"] = P_KEY.copy(); st["yaw"] = lerp(PI, 0.0, ease(t, T.T_GRAB, T.T_GRAB + 0.3)); st["face"] = "laugh"; st["armR"] = (0.55, -0.2, 1.0); st["armL"] = (-0.7, -0.3, 0.6)
        st["z"] = zb + (0.6 * math.sin(PI * ramp(t, T.T_GRAB, T.T_GRAB + 0.35)) if t < T.T_GRAB + 0.35 else 0.0)
        for k, a in enumerate(T.AH):
            if t >= a: u = ease(t, a, a + 0.45); st["head"] = (-0.3 - 0.25 * k * u - 0.3 * u * (1 - k), 0.0); st["lean"] = 0.12 * (k + u); st["face"] = "shock"; st["armL"] = (-0.5, -0.5, 0.5)
        if t >= T.T_PINCH: st["face"] = "squeeze"; st["armL"] = (0.05, -0.6, 0.85); st["head"] = (-0.2, 0.0); st["lean"] = 0.1
        if t >= T.T_PUFF: u = bounce(ramp(t, T.T_PUFF, T.T_PUFF + 0.35)); st["sc"] = (1 + 0.95 * u, 1 + 0.3 * u); st["armL"] = (-1, 0, 0.1); st["armR"] = (1, 0, 0.1); st["head"] = (-0.3, 0); st["lean"] = 0
    elif t < T.T_FLAT:      # a balloon with a key
        u = ease(t, T.T_FLOAT, T.T_LAND); q = vlerp(tuple(P_KEY) + (0,), tuple(P_CHEST) + (0,), u ** 1.2)
        zt = zb + 5.0 * math.sin(PI * min(1.0, u * 1.25) * 0.5) if u < 0.55 else lerp(zb + 4.6, 0.0, ease(u, 0.55, 1.0))
        if u < 0.55: zt = zb + 4.6 * math.sin(PI * 0.5 * u / 0.55)
        st["pos"] = Vector((q.x, q.y)); st["z"] = zt + 0.25 * math.sin(t * 3); st["yaw"] = 0.6 * math.sin(t * 1.3); st["roll"] = 0.18 * math.sin(t * 2.1)
        st["sc"] = (1.95, 1.3); st["armL"] = (-1, 0, 0.1); st["armR"] = (1, 0, 0.1); st["face"] = "squeeze"
        if t >= T.T_LAND: v = ramp(t, T.T_LAND, T.T_FLAT); st["sc"] = (1.95 - 0.95 * v + 0.12 * math.sin(v * 30) * (1 - v), 1.3 - 0.3 * v); st["z"] = 0.0; st["yaw"] = 0.0; st["roll"] = 0.0; st["face"] = "happy"
    elif t < T.T_RING:      # the chest
        st["pos"] = P_CHEST.copy(); st["z"] = 0.0; st["yaw"] = lerp(0.0, -1.25, ease(t, T.T_FLAT, T.T_FLAT + 0.3)); st["face"] = "grin"
        st["armR"] = tuple(vlerp((0.4, -0.5, 0.6), (0.15, -1.0, 0.0), ease(t, T.T_FLAT + 0.1, T.T_INSERT)))
        if t >= T.T_OPEN: st["armR"] = (0.6, -0.3, 0.8); st["armL"] = (-0.6, -0.3, 0.8); st["z"] = 0.5 * abs(math.sin((t - T.T_OPEN) * 9)) * (1 if t < T.T_OPEN + 0.35 else 0)
        if t >= T.T_OPEN + 0.45: st["face"] = "neutral"; st["armR"] = None; st["armL"] = None; st["head"] = (0.3, 0.0); st["bend"] = 0.25
        if t >= T.T_TICK: st["face"] = "scared"
    elif t < T.T_RUN:       # 7:00
        w = t - T.T_RING; st["pos"] = P_CHEST.copy(); st["yaw"] = -1.25; st["face"] = "shock"; st["z"] = 1.2 * math.sin(PI * w / 0.4) if w < 0.4 else 0.0
        st["armL"] = (-0.6, -0.3, 0.8); st["armR"] = (0.6, -0.3, 0.8)
        if w > 0.5: st["armL"] = (-0.3, -0.9, -0.2 + 0.15 * math.sin(t * 30)); st["armR"] = (0.3, -0.9, -0.2 - 0.15 * math.sin(t * 30)); st["bend"] = 0.5; st["face"] = "scared"      # tries to shut it up
        if w > 1.0: st["head"] = (-0.2, 1.0 * ease(t, T.T_RING + 1.0, T.T_RING + 1.2))                                                                                  # and looks at the giant
    else:                   # run
        u = ramp(t, T.T_RUN, T.DURATION); st["pos"] = vlerp(P_CHEST + Vector((-0.5, -2.0)), P_CHEST + Vector((-1.2, -10.0)), u); st["yaw"] = -0.1; st["walk"] = t * 3.6; st["amp"] = 1.0
        st["z"] = 0.25 + 1.0 * abs(math.sin(2 * PI * (t - T.T_RUN) * 1.3 + 0.9)); st["face"] = "scared"; st["armL"] = (-0.5, -0.2, 1.0); st["armR"] = (0.5, -0.2, 1.0); st["lean"] = -0.25
    return st


def apply_nib(ctx, t, zb, puffs):
    n = ctx["nib"]; st = nib_state(t, zb)
    n.place(tuple(st["pos"]) + (st["z"],), st["yaw"], lean=st["lean"], roll=st["roll"])
    b = st["sc"][0] - 1.0; ctx["belly"].scale = (1.9 * b, 1.9 * b, 1.6 * b); show(ctx["belly"], b > 0.02)
    n.pose(walk=st["walk"], amp=st["amp"], armL=st["armL"], armR=st["armR"], head=st["head"], bob=1.0, crouch=st["crouch"], bend=st["bend"]); n.face(st["face"])
    set_tree(ctx["phone"], st["phone"])
    if T.T_LAND <= t < T.T_FLAT + 0.2: dust(puffs, tuple(st["pos"]) + (1.2,), t - T.T_LAND, n=8, r=1.6, life=0.6, seed=3, kind="w", a=0.35)
    dust(puffs, tuple(P_KEY) + (zb + 2.0,), t - T.T_PUFF, n=7, r=1.4, life=0.4, seed=4, kind="w", a=0.3)
    return st


def apply_props(ctx, t, zb, st, puffs):
    d = ctx["duck"]; sq = 1.0
    if t >= T.T_SQUEAK: w = t - T.T_SQUEAK; sq = 0.45 + 0.1 * math.exp(-w / 0.1) if t < T.T_GO else 1.0 - 0.4 * math.exp(-(t - T.T_GO) / 0.08) * math.cos((t - T.T_GO) * 30)
    d.location = (DUCK.x, DUCK.y, zb); d.scale = (1.0 + 0.35 * (1 - sq), 1.0 + 0.35 * (1 - sq), sq); d.rotation_euler = (0, 0, -2.2)
    k = ctx["key"]
    if t < T.T_GRAB: k.location = (KEY0.x, KEY0.y, zb + 0.08); k.rotation_euler = (0, 0, PI / 2 + 0.25); k.scale = (2.2, 2.2, 2.2)
    elif t < T.T_INSERT:      # in his right hand: over his head, then hanging from the balloon
        yaw = st["yaw"]; hang = ease(t, T.T_PUFF, T.T_PUFF + 0.3) * (1 - ease(t, T.T_LAND, T.T_FLAT))
        off = vlerp((0.62, -0.25, 3.3), (1.75, 0.0, 1.9), hang); off.rotate(SK.Euler((0, 0, yaw)))
        k.location = Vector((st["pos"].x, st["pos"].y, st["z"])) + off; k.rotation_euler = (PI / 2, 0.3 * math.sin(t * 3) * hang, yaw + 0.3)
        k.scale = (2.2, 2.2, 2.2)
        if t >= T.T_FLAT: u = ease(t, T.T_FLAT + 0.1, T.T_INSERT); k.location = vlerp(k.location, CH + Vector((0, -2.75, 1.3)), u); k.rotation_euler = (lerp(PI / 2, 0.0, u), 0, lerp(yaw + 0.3, PI, u)); sk = lerp(2.2, 1.0, u); k.scale = (sk, sk, sk)
    else:
        u = ease(t, T.T_INSERT, T.T_INSERT + 0.2); k.location = CH + Vector((0, -2.75 + 0.6 * u, 1.3)); k.rotation_euler = (0, 1.5 * ease(t, T.T_INSERT + 0.2, T.T_OPEN), PI); k.scale = (1, 1, 1)
    show_k = t < T.T_OPEN + 0.12
    for o in [k] + list(k.children): show(o, show_k)
    c = ctx["chest"]; c["lid"].rotation_euler = (1.95 * bounce(ramp(t, T.T_OPEN, T.T_OPEN + 0.5), n=1.5) if t >= T.T_OPEN else 0.0, 0, 0)
    set_tree(c["clock"], t >= T.T_OPEN - 0.05)
    c["hm"].rotation_euler = (0, (-0.2 if t < T.T_TICK else 0.0), 0)
    ring = t >= T.T_RING
    c["body"].location = (0.06 * math.sin(t * 120) if ring else 0, 0, 0.72 + (0.12 * abs(math.sin(t * 34)) if ring else 0)); c["body"].rotation_euler = (0, 0.12 * math.sin(t * 60) if ring else 0, 0)
    c["ham"].rotation_euler = (0, 0.55 * math.sin(t * 140) if ring else 0, 0)
    if ring:
        ph = ((t - T.T_RING) * 5) % 1.0
        for sx in (-1, 1): puffs.append((CH + Vector((sx * (1.2 + 1.5 * ph), -0.6, 3.3 + 0.8 * ph)), 0.25 + 0.3 * ph, 0.3 * (1 - ph), "w"))


def place_cam(ctx, t, bt, st, zb):
    c = ctx["cam"]; hp = Vector((st["pos"].x, st["pos"].y, st["z"]))
    if bt == "COLD":
        u = t / T.COLD[1]; set_cam(c, (-2.7 + 0.2 * u, 1.3 + 0.4 * u, 7.2), (0.1, 7.5, 9.1), lens=29 + 3 * u, fstop=8)
    elif bt == "FREEZE":
        u = ramp(t, T.FREEZE[0], T.FREEZE[1]); set_cam(c, (-2.5, 1.7 + 0.3 * u, 7.2), (0.0, 7.5, 9.0), lens=33 + 2 * u, fstop=8, shake=shake_vec(t - T.T_SQUEAK, 0.12, 0.12))
    elif bt == "WIDE":
        u = ramp(t, T.WIDE[0], T.WIDE[1]); set_cam(c, (15.0 - 2.0 * u, -24.0 + 2.0 * u, 17.0), (2.5, 7.0, 4.0), lens=24, fstop=11)
    elif bt == "PHONE":
        if t < T.T_LIFT + 0.2: u = ramp(t, T.PHONE[0], T.T_LIFT); set_cam(c, (1.4 - 0.5 * u, 2.9 + 0.6 * u, 8.0), (0.6, 8.6, 7.9), lens=36 + 3 * u, fstop=6.3, shake=shake_vec(max([t - r for r in T.RINGS if t >= r] + [9]) if t < T.T_GULP else None, 0.06, 0.15))
        else: set_cam(c, (-4.0, -2.5, 10.5), (1.2, 8.5, 6.8), lens=26, fstop=8, shake=shake_vec(t - T.T_SLAP, 0.35, 0.2))
    elif bt == "KEY":
        if t < T.T_PUFF + 0.05: u = ramp(t, T.KEY[0], T.T_PUFF); set_cam(c, (-1.6 + 0.6 * u, 3.4 + 1.2 * u, 8.3), (0.3, 10.4, 7.9 + 0.2 * u), lens=30 + 6 * u, fstop=6.3)
        else: u = ease(t, T.T_FLOAT, T.KEY[1]); set_cam(c, (-3.0 - 6.0 * u, -1.5 - 1.0 * u, 8.6 - 2.0 * u), hp + Vector((-0.4, 0, 1.3)), lens=30, fstop=8)
    elif bt == "CHEST":
        if t < T.T_CLOCK: u = ramp(t, T.CHEST[0], T.T_CLOCK); set_cam(c, (-12.8 - 0.6 * u, -2.6 + 1.2 * u, 3.3), vlerp(hp + Vector((-0.8, 0, 1.4)), CH + Vector((1.0, 0, 1.6)), ease(t, T.T_LAND - 0.3, T.T_FLAT)), lens=30 + 4 * u, fstop=6.3)
        else: u = ramp(t, T.T_CLOCK, T.CHEST[1]); set_cam(c, (CH.x - 0.4, 4.6 + 0.5 * u, 3.6), CH + Vector((0, 0, 2.25)), lens=58 + 8 * u, fstop=5.6)
    else:
        if t < T.T_FACE: u = ramp(t, T.ALARM[0], T.T_FACE); set_cam(c, (-17.0 + 0.6 * u, -1.5, 2.6), (-10.5, 10.5, 4.4), lens=26, fstop=9, shake=shake_vec(t - T.T_RING, 0.3, 0.3))
        elif t < T.T_RUN: u = ramp(t, T.T_FACE, T.T_RUN); set_cam(c, (0.0, 2.0 + 2.5 * u, 10.5), (0.0, 17.0, 10.3), lens=62 + 10 * u, fstop=8, shake=shake_vec(t - T.T_EYE, 0.25, 0.15))
        else: u = ramp(t, T.T_RUN, T.DURATION); set_cam(c, (hp.x - 1.6, hp.y - 5.0, 1.2), (hp.x + 1.6, hp.y + 4.0, 4.6), lens=22, fstop=9)
    return c


def apply(ctx, t):
    bt = T.beat(t); puffs = []
    zb = apply_giant(ctx, t, bt, puffs)
    st = apply_nib(ctx, t, zb, puffs)
    apply_props(ctx, t, zb, st, puffs)
    return place_cam(ctx, t, bt, st, zb), puffs


def build():
    sc = Bd.setup_scene(); random.seed(2); ctx = {}
    build_set(sc, ctx); build_cast(ctx)
    return sc, ctx


if __name__ == "__main__":
    SK.run(T, build, apply)
