"""DON'T PRESS IT: a 22 s Short. See timeline.py for the story.

  python experiments/short_button/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]"""
import sys, os, math, random, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortkit as SK
from shortkit import (Actor, dust, fly, lerp, clamp, ramp, ease, vlerp, bounce, show, set_tree, smooth, make_cam, set_cam, shake_vec, PI, G,
                      mat, box, cyl, sphere, empty, Batch, tex_mat, K, Bd, Vector)
T = SK.load("button_timeline", os.path.join(HERE, "timeline.py"))
import bpy

PIM_P = Vector((0.0, 1.62, 0))       # where she stands (she faces the camera, -Y)
PIM_S = 0.72
BIG_P = Vector((4.6, 3.4, 0))        # where the bigger button lands
BTN_Z = 1.25                         # top of the pedestal
HOUSES = [(-19.0, 9.0, 0.9), (-14.5, 17.0, 0.5), (-7.5, 21.0, 0.2), (0.5, 22.5, 0.0), (8.5, 21.0, -0.2), (15.0, 17.0, -0.5), (19.5, 9.0, -0.9), (-11.0, 30.0, 0.25), (4.0, 32.0, 0.0), (13.5, 29.0, -0.3)]
ORDER = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]      # left to right across the screen, then the back row
LOOKS = [dict(skin="#F6C27E", shirt="#E8553A", pants="#2F4A7A", hat="#FFD43B", hat_style="cap"), dict(skin="#C68A55", shirt="#3BB273", pants="#4A3A2A", hat="#3A6FE8", hat_style="beanie"),
         dict(skin="#F2CFA4", shirt="#8E5AC8", pants="#2E2E3A", hat_style="hair", hair="#D9A441"), dict(skin="#8D5A3A", shirt="#FFD43B", pants="#2F4A7A", hat_style="hair", hair="#1E1A18"),
         dict(skin="#E9B07A", shirt="#3A6FE8", pants="#6E4424", hat="#23232C", hat_style="tophat"), dict(skin="#F6C27E", shirt="#F4A7C0", pants="#5A4A8A", hat_style="hair", hair="#8A4B2A"),
         dict(skin="#C68A55", shirt="#FF8C3A", pants="#2E2E3A", hat="#FFFFFF", hat_style="chef"), dict(skin="#F2CFA4", shirt="#2FB5A8", pants="#7A4B2A", hat="#E8553A", hat_style="cap"),
         dict(skin="#8D5A3A", shirt="#FFFFFF", pants="#C8323C", hat_style="hair", hair="#3A2A1E")]
CROWD = [(-6.4, 6.2), (-4.3, 8.0), (-2.2, 6.6), (2.3, 6.9), (-0.1, 8.6), (6.6, 6.4), (4.4, 8.4), (-8.3, 9.0), (8.6, 9.2)]


def sign_tex(lines, name, fg=(255, 255, 255), bg=(224, 32, 42)):
    from PIL import Image, ImageDraw, ImageFont
    font = os.path.join(HERE, "..", "..", "assets", "fonts", "LuckiestGuy-Regular.ttf")
    im = Image.new("RGBA", (768, 512), bg + (255,)); d = ImageDraw.Draw(im); d.rectangle((14, 14, 753, 497), outline=fg, width=14)
    n = len(lines)
    for i, s in enumerate(lines):
        size = 170 if n == 2 else 200; f = ImageFont.truetype(font, size)
        while d.textlength(s, font=f) > 680: size -= 8; f = ImageFont.truetype(font, size)
        d.text((384, 256 + (i - (n - 1) / 2) * 200 + 14), s, font=f, fill=fg, anchor="mm")
    p = os.path.join(tempfile.gettempdir(), f"sign_{name}.png"); im.save(p); return p


def build_button(name, r, sign_lines):
    """Pedestal with hazard stripes, a fat red dome, and a sign on a post behind it. Returns dict(root, dome)."""
    e = empty(name, (0, 0, 0)); h = BTN_Z * r
    cyl("ped", 1.25 * r, h, (0, 0, h / 2), mat("#8E95A3", rough=0.4, metal=0.5), e, n=28)
    for k in range(12):
        a = k * PI / 6; box("hz", (0.42 * r, 0.1, 0.34 * r), (1.26 * r * math.cos(a), 1.26 * r * math.sin(a), h - 0.24 * r), None, e, 0.0, mat("#FFD43B" if k % 2 else "#23232C", rough=0.5), rot=(0, 0, a + PI / 2))
    cyl("ring", 1.12 * r, 0.12 * r, (0, 0, h + 0.03 * r), mat("#3A3F4A", rough=0.3, metal=0.8), e, n=28)
    dome = sphere("dome", 1.0 * r, (0, 0, h + 0.05 * r), mat("#F0202C", rough=0.18, coat=1.0, emit=0.15), e, scale=(1, 1, 0.5), n=28)
    sg = empty(name + "_sign", (-2.1 * r, 1.5 * r, 0), e); sg.rotation_euler = (0, 0, -0.35)
    box("post", (0.16 * r, 0.16 * r, 2.6 * r), (0, 0, 1.3 * r), "#6B4A2E", sg, 0.02)
    box("board", (2.3 * r, 0.12 * r, 1.5 * r), (0, 0, 3.1 * r), "#FFFFFF", sg, 0.05)
    Bd.plane("txt", 2.2 * r, 1.42 * r, (0, -0.07 * r, 3.1 * r), Bd.decal_mat(sign_tex(sign_lines, name)), sg)
    return dict(o=e, dome=dome, h=h, r=r)


def build_set(sc, ctx):
    K.outdoor_light(sc, "day")
    B = Batch(); rnd = random.Random(11)
    grass = tex_mat("noise", "#8CC063", "#7AB356", scale=0.45, rough=0.95)
    B.box((400, 400, 0.2), (0, 0, -0.1), grass, 0, solid=False)
    B.cyl(17.5, 0.06, (0, 6, 0.0), tex_mat("noise", "#E4D9C4", "#D8CCB4", scale=0.6, rough=0.9), n=48, solid=False)      # the square
    B.cyl(4.6, 0.02, (0, 0, 0.05), mat("#FFD43B", rough=0.6), n=40, solid=False); B.cyl(4.25, 0.02, (0, 0, 0.06), mat("#E4D9C4", rough=0.9), n=40, solid=False)   # the line nobody crosses
    try:
        K.hills(B, rnd, y=110, n=8); K.clouds(B, rnd, "day")
    except Exception as e: print("bg", e)
    for k in range(10):
        a = rnd.uniform(0.2, PI - 0.2); r = rnd.uniform(26, 40); K.tree(B, (r * math.cos(a) * 1.2, 6 + r * math.sin(a), 0), s=rnd.uniform(1.3, 1.9), rnd=rnd)
    for (x, y) in ((-10.5, 2.5), (10.5, 2.5)): K.lamp_post(B, (x, y, 0), light=False)
    for (x, y, rz) in ((-9.5, 12.5, 0.6), (9.8, 12.5, -0.6)): K.bench(B, (x, y, 0), rz=rz)
    K.flowers(B, rnd, -16, 16, -9, -4, n=30)
    B.flush("square")
    # houses: one object each, so they can leave
    walls = ("#F4E3C1", "#F7C9A9", "#CFE3F2", "#F2D7E3", "#DDEBC8", "#FFE3A3"); roofs = ("#C8553D", "#3F6FB5", "#7A4B8A", "#3B8E6B", "#D98A2B")
    hs = []
    for k, (x, y, rz) in enumerate(HOUSES):
        Bh = Batch(); g = random.Random(40 + k); s = 1.9 if k < 7 else 2.1
        K.house(Bh, (0, 0, 0), w=g.choice((5, 6, 7)), d=5, h=g.choice((4.5, 5.6, 6.4)), wall=walls[k % 6], roof=roofs[k % 5], rnd=g, s=s)
        e = empty(f"house{k}", (x, y, 0)); e.rotation_euler = (0, 0, rz)
        for o in Bh.flush(f"h{k}"): o.parent = e
        fl = empty(f"flame{k}", (0, 0, 0), e)
        cyl("fo", 2.6, 6.0, (0, 0, -3.0), mat("#FF8A1E", emit=5.0), fl, r2=0.2, n=14, rot=(PI, 0, 0)); cyl("fi", 1.4, 3.6, (0, 0, -1.8), mat("#FFE9A0", emit=9.0), fl, r2=0.1, n=12, rot=(PI, 0, 0))
        for o in fl.children: o.visible_shadow = False
        sc_m = cyl(f"scorch{k}", 5.5, 0.02, (x, y, 0.04), mat("#5E564C", rough=1.0), n=24); sc_m.visible_shadow = False
        hs.append(dict(o=e, flame=fl, scorch=sc_m, p=Vector((x, y, 0)), rz=rz, t=T.LAUNCH[ORDER.index(k)], seed=k))
    ctx["houses"] = hs
    ctx["btn"] = build_button("button", 1.0, ["DO NOT", "PRESS"])
    ctx["big"] = build_button("bigbutton", 2.1, ["REALLY", "DON'T"]); ctx["big"]["o"].location = (BIG_P.x, BIG_P.y, 80)


def build_cast(ctx):
    pim = Actor("pim", tuple(PIM_P), 0.0, faces=("happy", "grin", "smug", "shock", "neutral", "laugh"), skin="#F6C27E", shirt="#FF7AB6", pants="#4A5AA8", hat_style="hair", hair="#E8553A",
                hair_style="ponytail", shoes="#FFFFFF", size=PIM_S)
    ctx["pim"] = pim
    ice = Bd.prop("icecream", pim.rig, "L"); ctx["ice"] = ice
    crowd = []
    for k, (x, y) in enumerate(CROWD):
        a = Actor(f"town{k}", (x, y, 0), 0.0, faces=("happy", "shock", "scared", "neutral", "laugh"), variant=k, **LOOKS[k % len(LOOKS)])
        g = random.Random(70 + k); a.home = Vector((x, y, 0)); a.ph = g.uniform(0, 1); a.k = k
        a.stroll = Vector((x + g.uniform(-9, 9), y + g.uniform(3, 6), 0))      # where he was walking before she showed up
        crowd.append(a)
    ctx["crowd"] = crowd
    ctx["cam"] = make_cam()


# ------------------------------------------------------------------ per frame
def apply_pim(ctx, t, bt):
    pim = ctx["pim"]; h, pressed = T.hand(t)
    if bt == "TOWN": pim.visible(False); return h, pressed
    pim.visible(True)
    yaw = 0.0; walk = None; pos = PIM_P.copy(); head = (0.0, 0.0); face = "happy"; lean = 0.0; armL = (-0.5, -0.55, 0.3)      # the ice cream, held up
    if bt == "COME":
        u = ease(t, T.COME[0], T.T_STOP); pos = vlerp((-13.5, -2.5, 0), PIM_P, u); yaw = lerp(-PI / 2 - 0.25, 0.0, ease(t, T.T_STOP - 0.5, T.T_STOP))
        walk = t * 2.6 if u < 1 else None; face = "happy"; head = (0.0, 0.0)
        if u >= 1: head = (0.25, 0.0); face = "smug"      # she looks down at it
    elif bt in ("COLD", "TEASE", "PRESS"):
        lean = -0.34 * h; head = (0.3 * h, 0.0); face = "smug" if h > 0.3 else "happy"
        for a, b, c in T.FAKES:
            if c <= t < c + 0.75: face = "laugh"; head = (-0.1, 0.5 * math.sin((t - c) * 4))      # just kidding
        if bt == "PRESS" and t >= T.T_CLICK: face = "smug" if t < T.T_CLICK + 0.6 else "neutral"; head = (0.15, 0.6 * math.sin((t - T.T_CLICK - 0.6) * 3.5)) if t > T.T_CLICK + 0.6 else head
        if bt == "COLD": face = "smug"
    elif bt == "GO":
        tk = max(0.0, t - T.LAUNCH[0]); yaw = PI * ease(t, T.LAUNCH[0] + 0.1, T.LAUNCH[0] + 0.5); face = "shock"; head = (-0.45 * ease(t, T.LAUNCH[0] + 0.3, T.LAUNCH[0] + 0.8), 0.0)
    elif bt == "SKY":
        yaw = PI * (1 - ease(t, T.T_STARE, T.T_STARE + 0.4)); face = "shock" if t < T.T_STARE + 0.4 else "happy"; head = (-0.45 * (1 - ease(t, T.T_STARE - 0.2, T.T_STARE + 0.2)), 0.0)
        if t > T.T_STARE + 0.5: armL = (-1, -0.2, 0.3)      # the shrug (one hand has the ice cream)
    else:
        face = "smug" if t < T.T_WHISTLE + 0.4 else ("shock" if t < T.T_TURN else "smug")
        u = ease(t, T.T_TURN, T.T_TURN + 0.35); yaw = -1.05 * u; head = (-0.3 * ease(t, T.T_WHISTLE + 0.2, T.T_WHISTLE + 0.5) * (1 - ease(t, T.T_LAND, T.T_LAND + 0.2)), 0.0)
        if t >= T.T_HAND: v = ease(t, T.T_HAND, T.DURATION - 0.1); pos = vlerp(PIM_P, PIM_P + Vector((1.4, 0.5, 0)), v); walk = t * 2.2 if v < 1 else None; face = "smug"
    armR = None
    if h > 0.02: armR = vlerp((0.25, -0.15, -1), (-0.55, -1.0, -0.62), h)
    if bt == "BIG" and t >= T.T_HAND: armR = vlerp((0.25, -0.15, -1), (0.1, -1, 0.35), ease(t, T.T_HAND, T.DURATION))
    if bt == "SKY" and t > T.T_STARE + 0.5: armR = (1, -0.2, 0.3)
    hop = 0.0
    if bt == "BIG" and 0 <= t - T.T_LAND < 0.4: hop = 0.9 * math.sin(PI * (t - T.T_LAND) / 0.4)      # the landing bounces her
    pim.place(pos, yaw, lean=lean, z=hop); pim.pose(walk=walk, amp=0.55, armL=armL, armR=armR, head=head, bob=1.0); pim.face(face)
    return h, pressed


def apply_crowd(ctx, t, bt, puffs):
    mood = T.crowd_mood(t)
    for a in ctx["crowd"]:
        k = a.k; d = 0.06 * k; pos = a.home.copy(); yaw = 0.0; head = (0.0, 0.0); armL = armR = None; walk = None; face = "neutral"; lean = 0.0; z = 0.0; crouch = 0.0
        look = math.atan2(-a.home.x, a.home.y) * -1 * 0.6      # head yaw towards the button
        if mood == "walk":
            u = ease(t, T.TOWN[0] - 2.0 + d, T.COME[0] + 0.6); pos = vlerp(a.stroll, a.home, u); dv = a.home - a.stroll; yaw = math.atan2(dv.x, -dv.y) * (1 - ease(t, T.COME[0], T.COME[0] + 0.6))
            walk = t * 1.6 + a.ph; face = "happy"
            if t > T.COME[0] + 0.25: head = (0.0, look); face = "shock"; walk = None
        elif mood == "stop": head = (0.0, look); face = "scared"; armL, armR = (-0.4, -0.7, 0.2), (0.4, -0.7, 0.2)
        elif mood == "gasp":
            s = 0.04 * math.sin(t * 40 + k); head = (-0.15, look + s); face = "shock"; armL, armR = (-0.55, -0.25, 1), (0.55, -0.25, 1); lean = 0.16      # hands on their heads
        elif mood == "phew": head = (0.25, look); face = "happy"; armL, armR = (-0.2, -0.3, -1), (0.5, -0.8, 0.5); lean = -0.1
        elif mood == "hide": head = (0.35, 0.0); face = "scared"; armL, armR = (-0.1, -0.8, 0.75), (0.1, -0.8, 0.75); crouch = 0.5      # hands over their eyes
        elif mood == "peek": head = (0.1, look); face = "scared"; armL, armR = (-0.1, -0.8, 0.75), (0.6, -0.5, 0.2); crouch = 0.25
        elif mood == "up":
            gone = sum(1 for x in T.LAUNCH if t >= x); u = ease(t, T.LAUNCH[0] + d, T.LAUNCH[0] + 0.35 + d); yaw = PI * u      # they turn around to watch
            head = (-0.55 * u, 0.5 * math.sin(t * 2 + k)); face = "shock"; armL, armR = (-0.55, -0.25, 1), (0.55, -0.25, 1); z = 0.25 * abs(math.sin(t * 11 + k)) * (1 if gone > 3 else 0)
        elif mood == "stare": u = ease(t, T.T_STARE + d * 0.5, T.T_STARE + 0.3 + d * 0.5); yaw = PI * (1 - u); head = (0.0, look * u); face = "neutral"; armL, armR = (-0.9, -0.2, -0.4), (0.9, -0.2, -0.4)
        elif mood == "duck": head = (-0.5, 0.0) if t < T.T_LAND else (0.2, 0.0); face = "scared"; armL, armR = (-0.4, -0.2, 1), (0.4, -0.2, 1); crouch = 0.7 * ease(t, T.T_LAND - 0.3, T.T_LAND)
        if bt == "BIG" and t >= T.T_LAND + 0.5:
            lk = math.atan2(-(a.home.x - BIG_P.x), a.home.y - BIG_P.y) * -1 * 0.6; head = (0.1, lk)
        if bt == "BIG" and 0 <= t - T.T_LAND < 0.4: z = 0.7 * math.sin(PI * (t - T.T_LAND) / 0.4)
        a.place(pos, yaw, lean=lean, z=z); a.pose(walk=walk, amp=0.5, armL=armL, armR=armR, head=head, bob=1.0, crouch=crouch); a.face(face)


def apply_houses(ctx, t, puffs):
    for hd in ctx["houses"]:
        tau = t - hd["t"]; o = hd["o"]; g = random.Random(hd["seed"])
        rumble = clamp((tau + 0.35) / 0.35) if tau < 0 else 0.0
        if tau < 0:
            o.location = hd["p"] + Vector((0.12 * rumble * math.sin(t * 80 + hd["seed"]), 0, 0.1 * rumble * abs(math.sin(t * 60))))
            o.rotation_euler = (0.02 * rumble * math.sin(t * 70), 0.02 * rumble * math.sin(t * 90 + 1), hd["rz"]); set_tree(hd["flame"], False); show(hd["scorch"], False)
            if rumble > 0: dust(puffs, hd["p"], (t * 3) % 1 * 0.4, n=5, r=4.0, life=0.4, seed=hd["seed"], a=0.2)
            continue
        z = 9.0 * tau * tau + 16.0 * tau ** 3 + 0.6 * tau; wob = 0.04 * math.sin(tau * 9 + hd["seed"])
        o.location = hd["p"] + Vector((wob * z * 0.2, 0, z)); o.rotation_euler = (wob, wob * 0.7, hd["rz"] + 0.25 * tau)
        set_tree(hd["flame"], True); show(hd["flame"], False); f = 0.8 + 0.3 * math.sin(t * 90 + hd["seed"]); hd["flame"].scale = (1, 1, f * min(1.6, 0.6 + tau))
        show(hd["scorch"], True)
        # the smoke column it leaves, and the cloud at the bottom
        n = 26
        for j in range(n):
            zz = z * (j + 0.5) / n
            if zz > z: break
            age = tau * (1 - (j + 0.5) / n); s = 1.4 + 1.6 * min(1.0, age) + 0.02 * zz; al = 0.42 * math.exp(-age / 3.5)
            puffs.append((hd["p"] + Vector((g.uniform(-0.8, 0.8) + 0.6 * math.sin(zz * 0.3 + hd["seed"]), g.uniform(-0.8, 0.8), zz)), s, al, "w"))
        for j in range(10):
            a = j * 0.63 + hd["seed"]; r = (3.0 + 6.5 * (1 - math.exp(-tau / 0.5))) * g.uniform(0.6, 1.0)
            puffs.append((hd["p"] + Vector((r * 0.6 * math.cos(a), r * 0.6 * math.sin(a), 0.8 + 0.5 * tau)), 1.6 + 1.2 * min(1, tau), 0.3 * math.exp(-tau / 0.7), "w"))
        if tau < 0.6:
            for j in range(6): puffs.append((hd["p"] + Vector((g.uniform(-2, 2), g.uniform(-2, 2), max(0.3, z - 2 - j))), 1.2, 0.5 * (1 - tau / 0.6), "f"))


def apply_buttons(ctx, t, bt, pressed, puffs):
    b = ctx["btn"]; b["dome"].location.z = b["h"] + 0.05 - (0.26 if pressed else 0.0) + (0.02 * math.sin(t * 60) if (t >= T.GO[0] and t < T.SKY[0]) else 0.0)
    big = ctx["big"]
    if t < T.T_WHISTLE: big["o"].location = (BIG_P.x, BIG_P.y, 90); return
    u = ramp(t, T.T_WHISTLE, T.T_LAND); z = 70 * (1 - u) ** 1.6
    if t >= T.T_LAND: w = t - T.T_LAND; z = 0.5 * math.exp(-w / 0.1) * abs(math.sin(w * 16))
    big["o"].location = (BIG_P.x, BIG_P.y, z); big["o"].rotation_euler = (0, 0, -0.5)
    dust(puffs, BIG_P, t - T.T_LAND, n=16, r=5.0, life=0.9, seed=5, a=0.4, kind="d")


def place_cam(ctx, t, bt):
    c = ctx["cam"]; sh = None
    if bt == "GO": tl = max([t - x for x in T.LAUNCH if t >= x] + [9.0]); sh = shake_vec(min(tl, t - T.GO[0]) if t > T.LAUNCH[0] else None, 0.22, 0.3)
    if bt == "BIG": sh = shake_vec(t - T.T_LAND, 0.4, 0.25) if t >= T.T_LAND else None
    if bt == "COLD":
        u = t / T.COLD[1]; set_cam(c, (1.5 - 0.2 * u, -4.3 + 0.5 * u, 1.9), (0.1, 1.4, 2.1), lens=30 + 4 * u, fstop=4.5)
    elif bt == "TOWN":
        u = ramp(t, T.TOWN[0], T.TOWN[1]); set_cam(c, (-6.0 + 3.0 * u, -11.5 + 1.5 * u, 5.2 - 0.8 * u), (0, 4.0, 2.6), lens=25, fstop=8)
    elif bt == "COME":
        u = ramp(t, T.COME[0], T.COME[1]); set_cam(c, (2.6 - 0.6 * u, -8.2 + 1.2 * u, 2.6), (-1.6 + 1.6 * u, 1.5, 2.2), lens=28, fstop=5.6)
    elif bt == "TEASE":
        h, _ = T.hand(t)
        if any(a + 0.25 <= t < c_ for a, b, c_ in T.FAKES): set_cam(c, (0.9, -2.9 + 0.3 * h, 2.0), (0.0, 0.5, 1.55), lens=40 + 8 * h, fstop=3.6)      # close: hand and button
        else: set_cam(c, (0.3, -7.6, 2.9), (0.0, 3.5, 2.5), lens=26, fstop=5.6)                                                                      # wide: the town reacts
    elif bt == "PRESS":
        if t < T.T_CLICK + 0.5: u = ramp(t, T.T_DOWN, T.T_CLICK); set_cam(c, (0.8, -2.5 + 0.2 * u, 1.9), (0.0, 0.3, 1.5), lens=44 + 10 * u, fstop=3.2)
        else: u = ramp(t, T.T_CLICK + 0.5, T.PRESS[1]); set_cam(c, (0.3, -8.0 - 0.6 * u, 3.0), (0.0, 3.5, 2.6), lens=25, fstop=5.6)
    elif bt == "GO":
        u = ease(t, T.GO[0], T.GO[1] - 0.3); set_cam(c, (0.5, -12.0 - 3.0 * u, 2.2), (0.0, 12.0, 6.0 + 11.0 * u), lens=22 - 3 * u, fstop=8, shake=sh)
    elif bt == "SKY":
        if t < T.T_STARE - 0.1: u = ramp(t, T.SKY[0], T.T_STARE); set_cam(c, (0.5, -15.0, 2.0), (0.0, 14.0, 26.0 + 4 * u), lens=19, fstop=8)
        else: u = ramp(t, T.T_STARE, T.SKY[1]); set_cam(c, (0.4, -7.0 + 0.5 * u, 2.8), (0.0, 3.5, 2.5), lens=27, fstop=5.6)
    else:
        if t < T.T_LAND - 0.3: u = ramp(t, T.BIG[0], T.T_LAND); set_cam(c, (0.4, -7.0, 2.6), (0.6, 3.5, 2.7 + 3.5 * math.sin(PI * u * 0.5)), lens=25, fstop=5.6)
        else: u = ramp(t, T.T_LAND, T.BIG[1]); set_cam(c, (0.2 - 0.6 * u, -8.2 + 1.4 * u, 2.6), (2.5, 2.6, 2.7), lens=26 + 3 * u, fstop=5.6, shake=sh)
    return c


def apply(ctx, t):
    bt = T.beat(t); puffs = []
    h, pressed = apply_pim(ctx, t, bt)
    apply_crowd(ctx, t, bt, puffs)
    apply_houses(ctx, t, puffs)
    apply_buttons(ctx, t, bt, pressed, puffs)
    return place_cam(ctx, t, bt), puffs


def build():
    sc = Bd.setup_scene(); random.seed(2); ctx = {}
    build_set(sc, ctx); build_cast(ctx)
    return sc, ctx


if __name__ == "__main__":
    SK.run(T, build, apply)
