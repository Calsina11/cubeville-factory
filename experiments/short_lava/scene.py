"""WHO CROSSES THE LAVA?: a 33 s Short. See timeline.py for the story.

  python experiments/short_lava/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]"""
import sys, os, math, random, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortkit as SK
from shortkit import (Actor, dust, fly, lerp, clamp, ramp, ease, vlerp, bounce, show, set_tree, make_cam, set_cam, shake_vec, PI,
                      mat, box, cyl, sphere, empty, Batch, tex_mat, K, Bd, Vector)
T = SK.load("lava_timeline", os.path.join(HERE, "timeline.py"))
import bpy

CS = 0.8                                   # the four cubes
FAR = 16.0                                 # the far bank starts here (they start there, facing the camera); the near bank is y <= 0
XS = (-4.5, -1.5, 1.5, 4.5)
YS = 17.4
STONE = Vector((-1.0, 8.0, 0))
BX = -1.5                                  # the bridge
PL = 1.9
BUB = Vector((1.5, 10.0, 0))
L_END = Vector((1.5, -3.0, 0))
DOORP = Vector((10.0, -3.0, 0))
LZ0, LZ1 = -0.7, -0.2                      # lava level before / after it rises


def lava_z(t): return lerp(LZ0, LZ1, ease(t, T.S_RISE, T.S_BURN + 0.3))
def plank_y(k): return FAR - 0.9 - PL * k


def tag_tex(name, col):
    from PIL import Image, ImageDraw, ImageFont
    font = os.path.join(HERE, "..", "..", "assets", "fonts", "LuckiestGuy-Regular.ttf")
    im = Image.new("RGBA", (640, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, 635, 195), 60, fill=(20, 16, 24, 255)); d.rounded_rectangle((16, 16, 623, 183), 50, fill=col + (255,))
    d.text((320, 108), name, font=ImageFont.truetype(font, 124), fill=(255, 255, 255), anchor="mm", stroke_width=6, stroke_fill=(20, 16, 24))
    p = os.path.join(tempfile.gettempdir(), f"tag_{name}.png"); im.save(p); return p


def sign_tex(text):
    from PIL import Image, ImageDraw, ImageFont
    font = os.path.join(HERE, "..", "..", "assets", "fonts", "LuckiestGuy-Regular.ttf")
    im = Image.new("RGBA", (640, 220), (35, 30, 40, 255)); d = ImageDraw.Draw(im); d.rectangle((8, 8, 631, 211), outline=(255, 212, 59), width=10)
    d.text((320, 118), text, font=ImageFont.truetype(font, 130), fill=(255, 212, 59), anchor="mm")
    p = os.path.join(tempfile.gettempdir(), "sign_room2.png"); im.save(p); return p


def build_set(sc, ctx):
    K.outdoor_light(sc, "day")
    B = Batch(); rnd = random.Random(31)
    rock = tex_mat("noise", "#8A7F78", "#756A64", scale=0.5, rough=0.95); cliff = tex_mat("noise", "#5E544F", "#4A413D", scale=0.4, rough=1.0)
    for (y0, y1) in ((FAR, 140.0), (-120.0, 0.0)):
        B.box((400, y1 - y0, 0.5), (0, (y0 + y1) / 2, -0.25), rock, 0, solid=False); B.box((400, y1 - y0, 6), (0, (y0 + y1) / 2, -3.5), cliff, 0, solid=False)
    try:
        K.mountains(B, rnd, y=130, n=7, color="#6B5A66"); K.clouds(B, rnd, "day")
    except Exception as e: print("bg", e)
    for (x, y, s) in ((-9, 20, 1.6), (9.5, 22, 2.0), (-13, 26, 2.6), (14, 30, 3.0), (-7.5, -5, 1.3), (-11, -9, 1.8), (0, 30, 2.4), (6, 36, 3.0), (-20, 40, 3.4)): K.rock(B, (x, y, 0), s=s, color="#6E645E")
    B.flush("banks")
    ctx["lava"] = box("lava", (400, FAR + 2, 0.1), (0, FAR / 2, LZ0), None, None, 0.0, tex_mat("noise", "#D92A06", "#FF8A14", scale=0.22, rough=0.6, emit=1.1)); ctx["lava"].visible_shadow = False
    ctx["crust"] = box("crust", (400, FAR + 2, 0.1), (0, FAR / 2, -3.0), None, None, 0.0, tex_mat("noise", "#3A3230", "#57463E", scale=0.3, rough=1.0))
    ctx["glow"] = K._light("AREA", "lavaglow", (0, FAR / 2, 0.5), energy=1500, color="#FF7A2A", size=14); ctx["glow"].rotation_euler = (PI, 0, 0)
    g = random.Random(5); ctx["bubbles"] = []
    bm = mat("#FFC23A", emit=3.5)
    for j in range(16):
        o = sphere(f"bub{j}", 1.0, (0, 0, -5), bm, None, n=12); o.visible_shadow = False
        ctx["bubbles"].append(dict(o=o, x=g.uniform(-11, 11), y=g.uniform(1.2, FAR - 1.2), ph=g.uniform(0, 1), per=g.uniform(1.1, 2.3), r=g.uniform(0.25, 0.6)))
    ctx["stone"] = cyl("stone", 1.25, 1.6, tuple(STONE + Vector((0, 0, -0.75))), tex_mat("noise", "#4A4340", "#3A3432", scale=0.6, rough=1.0), n=9)
    wood = tex_mat("noise", "#B5713A", "#9C5E2E", scale=0.8, rough=0.8); ctx["planks"] = []
    for k in range(T.NPL):
        e = empty(f"plank{k}", (BX, plank_y(k), 0)); box("pl", (1.7, PL - 0.12, 0.2), (0, 0, -0.1), None, e, 0.04, wood)
        for sx in (-0.6, 0.6): box("nail", (0.1, 0.1, 0.04), (sx, 0, 0.01), "#C9CED6", e)
        ctx["planks"].append(e)
    ctx["trip"] = sphere("triprock", 0.32, (XS[2], FAR + 0.55, 0.14), "#5E544F", None, scale=(1.2, 1, 0.7), n=8)
    ctx["bigbub"] = sphere("bigbub", 1.0, tuple(BUB), mat("#FFB52A", rough=0.25, emit=3.0, coat=0.5), None, n=24); ctx["bigbub"].visible_shadow = False
    ctx["rock"] = SK.ico("boulder", 1.7, tex_mat("noise", "#5E544F", "#4A413D", scale=0.6, rough=1.0), sub=2, bump=0.12, seed=4)
    ctx["shadow"] = cyl("shadow", 1.0, 0.02, (L_END.x, L_END.y, 0.02), mat("#2A2524", rough=1.0), n=24); ctx["shadow"].visible_shadow = False
    ctx["cap"] = empty("lostcap", (0, 0, -9)); box("lc", (1.25, 1.2, 0.38), (0, 0, 0.19), "#B8261F", ctx["cap"], 0.15); box("lb", (1.1, 0.55, 0.08), (0, -0.8, 0.06), "#B8261F", ctx["cap"], 0.03)
    # the door on the near bank
    d = empty("doorway", tuple(DOORP)); d.rotation_euler = (0, 0, -PI / 2); stone = mat("#5A5560", rough=0.9)
    for sx in (-1.5, 1.5): box("jamb", (0.6, 0.8, 5.6), (sx, 0, 2.8), None, d, 0.08, stone)
    box("lintel", (3.6, 0.8, 0.7), (0, 0, 5.75), None, d, 0.08, stone); box("dark", (2.4, 0.3, 5.4), (0, 0.3, 2.7), None, d, 0.0, mat("#08070A", rough=1.0))
    Bd.plane("room2", 3.0, 1.03, (0, -0.45, 6.75), Bd.decal_mat(sign_tex("ROOM 2")), d)
    leaf = empty("leaf", (-1.2, -0.1, 0), d); box("lf", (2.4, 0.18, 5.3), (1.2, 0, 2.7), None, leaf, 0.04, tex_mat("noise", "#7A4B28", "#653C1E", scale=0.6, rough=0.8))
    for z in (1.0, 2.7, 4.4): box("iron", (2.4, 0.2, 0.22), (1.2, -0.02, z), None, leaf, 0.03, mat("#3A3F4A", rough=0.4, metal=0.8))
    sphere("knob", 0.16, (2.05, -0.18, 2.6), mat("#FFC93B", rough=0.25, metal=0.9), leaf)
    eyes = []
    for sx in (-0.42, 0.42):
        o = sphere("eye", 0.2, (sx, 0.12, 3.9), mat("#FF2A1E", emit=9.0), d, scale=(1.3, 0.5, 0.75)); o.visible_shadow = False; eyes.append(o)
    ctx["door"] = dict(o=d, leaf=leaf, eyes=eyes)


def build_cast(ctx):
    looks = [dict(skin="#F6C27E", shirt="#E8392E", pants="#3A3A44", hat="#B8261F", hat_style="cap", hair="#3A2A1E", shoes="#23232C"),
             dict(skin="#F2CFA4", shirt="#3A78EB", pants="#27406E", hat_style="hair", hair="#2A2422", hair_style="flat", shoes="#FFFFFF"),
             dict(skin="#C68A55", shirt="#3CBE5A", pants="#4A3A2A", hat="#FFD43B", hat_style="party", hair="#1E1A18", shoes="#FFFFFF"),
             dict(skin="#E9B07A", shirt="#A05FD7", pants="#6A3FA0", hat="#A05FD7", hat_style="nightcap", hair="#8A4B2A", shoes="#F4A7C0")]
    cast = []
    for k, name in enumerate(T.NAMES):
        a = Actor(name.lower(), (XS[k], YS, 0), 0.0, faces=("happy", "grin", "smug", "shock", "scared", "laugh", "neutral", "calm", "squeeze"), size=CS, variant=k, **looks[k])
        a.tag = Bd.plane(f"tag{k}", 2.5, 0.78, (0, 0, 0), Bd.decal_mat(tag_tex(name, T.COLS[k]), emit=0.6)); a.tag.visible_shadow = False
        cast.append(a)
    ctx["cast"] = cast
    ctx["glasses"] = Bd.prop("sunglasses", cast[1].rig)
    ctx["cam"] = make_cam()


# ------------------------------------------------------------------ per frame
def D(**kw):
    d = dict(pos=Vector((0, YS)), z=0.0, yaw=0.0, walk=None, amp=0.55, face="happy", armL=None, armR=None, head=(0.0, 0.0), lean=0.0, roll=0.0, sz=1.0, bend=0.0, crouch=0.0, vis=True, tag=True)
    d.update(kw); return d


def brave_arc(u):
    p = vlerp((XS[0], FAR + 0.2, 0), tuple(STONE), u); return Vector((p.x, p.y)), 4.6 * 4 * u * (1 - u)


def st_brave(t, bt):
    if bt == "COLD":
        u = T.cold_u(t); p, z = brave_arc(u)
        return D(pos=p, z=z, walk=0.25, amp=0.9, face="grin", armL=(-0.6, -0.2, 0.9), armR=(0.6, -0.5, 0.8), lean=-0.25)
    if t < T.BRAVE[0]: return D(pos=Vector((XS[0], YS)), face="grin", armL=(-0.9, -0.2, -0.3), armR=(0.9, -0.2, -0.3))      # hands on hips
    if t < T.B_RUN: u = ease(t, T.BRAVE[0], T.B_RUN); return D(pos=Vector((XS[0], lerp(YS, YS + 2.2, u))), walk=-t * 2.5, face="grin", crouch=0.35 * u)
    if t < T.B_JUMP: u = ramp(t, T.B_RUN, T.B_JUMP); return D(pos=Vector((XS[0], lerp(YS + 2.2, FAR + 0.2, u ** 1.4))), walk=t * 4.5, amp=0.9, face="grin", lean=-0.3, armL=(-0.3, 0.6, -0.5), armR=(0.3, 0.6, -0.5))
    if t < T.B_LAND: u = ramp(t, T.B_JUMP, T.B_LAND); p, z = brave_arc(u); return D(pos=p, z=z, walk=0.25, amp=0.9, face="grin", armL=(-0.6, -0.2, 0.9), armR=(0.6, -0.5, 0.8), lean=-0.25 + 0.25 * u)
    p = Vector((STONE.x, STONE.y)); sink = 0.0 if t < T.B_SINK else 3.6 * ((t - T.B_SINK) / (T.B_GONE - T.B_SINK)) ** 1.3
    if t < T.B_SINK:
        w = t - T.B_LAND; return D(pos=p, z=0.05 * math.exp(-w / 0.1), face="laugh", armL=(-0.5, -0.2, 1), armR=(0.5, -0.2, 1), crouch=0.4 * math.exp(-w / 0.12))
    if t < T.B_GONE + 0.3:
        w = t - T.B_SINK; return D(pos=p, z=-sink, face="neutral" if w < 0.45 else "scared", head=(0.45 if w < 0.45 else -0.2, 0.0), armL=(-0.8, -0.2, 0.6 + 0.4 * math.sin(t * 22)), armR=(0.8, -0.2, 0.6 - 0.4 * math.sin(t * 22)), tag=sink < 2.4)
    return D(vis=False, tag=False)


def st_smart(t, bt):
    p0 = Vector((XS[1], YS))
    if t < T.SMART[0]:
        face = "smug" if bt != "COLD" else "shock"; return D(pos=p0, face=face, armR=(0.25, -0.6, 0.75) if bt == "INTRO" else None, head=(0.0, -0.5) if bt in ("COLD", "BRAVE") and t < T.B_GONE else (0.0, 0.0))
    if t < T.S_BUILD: u = ease(t, T.SMART[0], T.S_BUILD); return D(pos=vlerp(p0, (BX, FAR + 0.6), u), walk=t * 2.5, face="smug")
    if t < T.S_PROUD:
        k = sum(1 for x in T.S_PLANK if t >= x); w = t - T.S_PLANK[k - 1]; ya = FAR + 0.6 if k <= 1 else plank_y(k - 2); yb = plank_y(k - 1) if k >= 1 else FAR + 0.6
        if k == T.NPL and w > 0.3: return D(pos=Vector((BX, plank_y(T.NPL - 1))), face="smug", armL=(-0.9, -0.2, -0.3), armR=(0.9, -0.2, -0.3))
        u = ease(w, 0.12, 0.4); return D(pos=Vector((BX, lerp(ya, yb, u) if k >= 1 else ya)), walk=t * 4.0 if 0.12 < w < 0.4 else None, face="smug", bend=0.75 * (1 - ramp(w, 0.0, 0.12)) if k < T.NPL else 0.0, armL=(-0.3, -0.9, -0.3), armR=(0.3, -0.9, -0.3))
    yl = plank_y(T.NPL - 1)
    if t < T.S_RISE: return D(pos=Vector((BX, yl)), face="laugh", armL=(-0.5, -0.2, 1), armR=(0.5, -0.2, 1), z=0.3 * abs(math.sin((t - T.S_PROUD) * 10)))
    if t < T.S_DRIFT:
        look = ease(t, T.S_BURN, T.S_BURN + 0.25); return D(pos=Vector((BX, yl)), face="neutral" if t < T.S_BURN else "scared", head=(0.4 * (1 - look), 0.0), yaw=PI * 0.85 * look * (1 - ease(t, T.S_DRIFT - 0.3, T.S_DRIFT)), armL=(-0.7, -0.3, 0.5) if t >= T.S_BURN else None, armR=(0.7, -0.3, 0.5) if t >= T.S_BURN else None)
    u = ramp(t, T.S_DRIFT, T.S_GONE); x = BX - 13.0 * u ** 1.5; z = -2.6 * ease(t, T.S_DRIFT + 0.5, T.S_GONE + 0.3)
    return D(pos=Vector((x, yl)), z=z, face="neutral", armR=(0.35, -0.35, 0.9), roll=0.06 * math.sin(t * 5), tag=z > -1.6, vis=z > -2.55)      # he salutes


def lucky_path(t):
    """Tumble from the edge onto the bubble, then the big arc to the near bank. Returns (pos, z, spin)."""
    if t < T.L_BUBBLE:
        u = ramp(t, T.L_TRIP, T.L_BUBBLE); p = vlerp((XS[2], FAR + 0.3), (BUB.x, BUB.y), u); return p, 0.4 + 2.4 * math.sin(PI * u) * (1 - 0.5 * u) + 1.4 * u, -2 * PI * 1.5 * u
    u = ramp(t, T.L_BUBBLE, T.L_LAND); p = vlerp((BUB.x, BUB.y), (L_END.x, L_END.y), u); return p, 1.8 * (1 - u) + 8.5 * 4 * u * (1 - u), -2 * PI * 2 * u


def st_lucky(t, bt):
    p0 = Vector((XS[2], YS))
    if t < T.LUCKY[0]:
        return D(pos=p0, face="happy" if bt != "COLD" else "shock", armR=(0.6, -0.2, 0.9) if bt == "INTRO" and math.sin(t * 14) > -2 else None, head=(0.0, -0.6) if bt in ("COLD", "BRAVE") and t < T.B_GONE else ((0.0, -0.3) if bt == "SMART" else (0.0, 0.0)))
    if t < T.L_TRIP: u = ramp(t, T.LUCKY[0], T.L_TRIP); return D(pos=Vector((XS[2], lerp(YS, FAR + 0.75, u))), walk=t * 2.4, face="happy", head=(-0.3, 0.6 * math.sin(t * 5)))      # looking at the clouds
    if t < T.L_LAND:
        p, z, spin = lucky_path(t); return D(pos=p, z=z, lean=spin, face="scared" if t < T.L_BUBBLE else "shock", armL=(-0.8, -0.2, 0.6), armR=(0.8, -0.2, 0.6), walk=t * 3)
    p = Vector((L_END.x, L_END.y))
    if t < T.L_ROCK:
        w = t - T.L_LAND; sq = 1 - 0.35 * math.exp(-w / 0.08)
        if t < T.L_SHADOW: return D(pos=p, sz=sq, face="neutral" if w < 0.35 else "laugh", armL=(-0.5, -0.2, 1) if w > 0.35 else (-0.9, -0.3, 0.2), armR=(0.5, -0.2, 1) if w > 0.35 else (0.9, -0.3, 0.2), z=0.5 * abs(math.sin((w - 0.35) * 9)) if w > 0.35 else 0.0)
        return D(pos=p, face="neutral" if t < T.L_SHADOW + 0.4 else "scared", head=(-0.55 * ease(t, T.L_SHADOW + 0.3, T.L_SHADOW + 0.55), 0.0))
    return D(pos=p, sz=0.07, face="squeeze", tag=False)


def st_lazy(t, bt):
    p0 = Vector((XS[3], YS + 0.6))
    if t < T.Z_UP:      # on his back, asleep, from the first frame
        return D(pos=p0, z=0.43 * CS, lean=-PI / 2, face="calm", armL=(-0.7, 0.0, 0.7), armR=(0.7, 0.0, 0.7))
    if t < T.Z_WALK:
        u = ease(t, T.Z_UP, T.Z_UP + 0.45); v = ramp(t, T.Z_UP + 0.45, T.Z_WALK)
        return D(pos=p0 + Vector((0, -1.6 * u)), z=0.43 * CS * (1 - u), lean=-PI / 2 * (1 - u), face="calm" if v < 0.5 else "neutral", armL=(-0.5, -0.1, 1) if 0 < v < 0.7 else None, armR=(0.5, -0.1, 1) if 0 < v < 0.7 else None, head=(-0.2 if v < 0.7 else 0, 0))      # the stretch
    if t < T.Z_THERE:
        u = ramp(t, T.Z_WALK, T.Z_THERE); return D(pos=Vector((XS[3], lerp(YS - 1.0, -2.6, u))), walk=t * 2.3, amp=0.42, face="neutral", head=(0.05, 0.25 * math.sin(t * 1.7)), armL=(-0.25, 0.1, -1), armR=(0.25, 0.1, -1))      # hands in his pockets
    p = Vector((XS[3], -2.6))
    if t < T.DOOR[0]: return D(pos=p, face="smug", armL=(-0.9, -0.3, 0.35), armR=(0.9, -0.3, 0.35))      # the shrug
    turn = ease(t, T.DOOR[0] + 0.2, T.DOOR[0] + 0.6); kn = max([math.exp(-(t - k) / 0.12) for k in T.D_KNOCK if t >= k] + [0.0])
    if t < T.D_EYES: return D(pos=p, yaw=1.3 * turn, face="neutral" if kn < 0.3 else "shock", z=0.25 * kn)
    w = t - T.D_EYES; return D(pos=p + Vector((-0.9 * ease(t, T.D_EYES, T.D_EYES + 0.4), 0)), yaw=1.3 - 1.0 * ease(t, T.D_EYES + 0.15, T.D_EYES + 0.5), face="scared", armL=(-0.6, -0.3, 0.8), armR=(0.6, -0.3, 0.8), lean=0.12, head=(0.0, 0.0))


def apply_cast(ctx, t, bt):
    sts = [st_brave(t, bt), st_smart(t, bt), st_lucky(t, bt), st_lazy(t, bt)]
    for a, st in zip(ctx["cast"], sts):
        a.visible(st["vis"]); show(a.tag, st["tag"] and st["vis"])
        if not st["vis"]: continue
        a.place((st["pos"].x, st["pos"].y, st["z"]), st["yaw"], lean=st["lean"], roll=st["roll"]); a.rig["root"].scale = (CS * (1 + 0.5 * (1 - st["sz"])), CS * (1 + 0.5 * (1 - st["sz"])), CS * st["sz"])
        a.pose(walk=st["walk"], amp=st["amp"], armL=st["armL"], armR=st["armR"], head=st["head"], bob=1.0, crouch=st["crouch"], bend=st["bend"]); a.face(st["face"])
        lying = abs(st["lean"]) > 1.2 and a.name == "lazy"
        a.tag.location = (st["pos"].x, st["pos"].y + (1.6 if lying else 0.0), (st["z"] + (2.2 if lying else 4.75 * CS * st["sz"] + 0.75)) if st["sz"] > 0.5 else 1.4)
    set_tree(ctx["glasses"], sts[1]["vis"])
    return sts


def apply_world(ctx, t, bt, sts, puffs):
    lz = lava_z(t); cool = ease(t, T.Z_COOL, T.Z_COOL + 0.9)
    ctx["lava"].location.z = lz - 0.05; ctx["crust"].location.z = lerp(-3.0, lz + 0.02, cool) if t >= T.Z_COOL else -3.0
    ctx["glow"].data.energy = 1500 * (1 - cool) * (1.0 + 0.15 * math.sin(t * 7))
    for b in ctx["bubbles"]:
        u = ((t / b["per"]) + b["ph"]) % 1.0; s = b["r"] * math.sin(PI * min(1.0, u / 0.8)) if u < 0.8 else 0.0
        b["o"].location = (b["x"], b["y"], lz - 0.05); b["o"].scale = (s, s, s * 0.8) if cool < 0.3 else (0, 0, 0)
        if 0.8 <= u < 0.9 and cool < 0.3: puffs.append((Vector((b["x"], b["y"], lz + 0.3)), 0.35, 0.25, "f"))
    if cool > 0 and t < T.Z_COOL + 2.5:      # steam when it cools
        g = random.Random(9)
        for j in range(26):
            a = (t - T.Z_COOL) - g.uniform(0, 0.8)
            if 0 < a < 1.6: puffs.append((Vector((g.uniform(-9, 9), g.uniform(1, FAR - 1), 0.2 + 2.2 * a)), 0.9 + 0.9 * a, 0.3 * (1 - a / 1.6), "w"))
    # BRAVE's stone, and what is left of him
    sink = 0.0 if t < T.B_SINK else 3.6 * (min(t, T.B_GONE + 0.3) - T.B_SINK) / (T.B_GONE - T.B_SINK)
    ctx["stone"].location = (STONE.x, STONE.y, -0.8 - sink + (0.05 * math.exp(-(t - T.B_LAND) / 0.1) * -1 if t >= T.B_LAND else 0))
    if T.B_SINK < t < T.B_GONE + 0.6:
        for j in range(5): puffs.append((STONE + Vector((0.9 * math.cos(j * 1.3 + t * 3), 0.9 * math.sin(j * 1.3 + t * 3), lz + 0.4 + 0.5 * ((t * 2 + j * 0.2) % 1))), 0.4, 0.35 * (1 - ((t * 2 + j * 0.2) % 1)), "f"))
    cap = ctx["cap"]
    if t >= T.B_GONE: cap.location = (STONE.x + 0.4 * math.sin(t * 0.8) * (1 - cool), STONE.y - 0.3, lz + 0.02 + (0.03 * math.sin(t * 3) * (1 - cool))); cap.rotation_euler = (0, 0, 0.6 + 0.2 * math.sin(t * 0.6) * (1 - cool))
    else: cap.location = (0, 0, -9)
    # SMART's bridge
    for k, e in enumerate(ctx["planks"]):
        tp = T.S_PLANK[k]; burn = T.S_BURN + 0.11 * k; last = k == T.NPL - 1
        if t < tp: e.location = (BX, plank_y(k), -9); continue
        s = bounce(ramp(t, tp, tp + 0.25)); e.scale = (s, s, 1); x = BX; z = 0.0; e.rotation_euler = (0, 0, 0)
        if last and t >= T.S_DRIFT: x = sts[1]["pos"].x; z = sts[1]["z"]; e.rotation_euler = (0, sts[1]["roll"], 0.25 * ramp(t, T.S_DRIFT, T.S_GONE))
        elif not last and t >= burn:
            w = t - burn; z = -1.4 * w; e.rotation_euler = (0.5 * w, 0.8 * w * (1 if k % 2 else -1), 0)
            if w < 0.5: puffs.append((Vector((BX, plank_y(k), 0.3 + w)), 0.7, 0.5 * (1 - w / 0.5), "f")); puffs.append((Vector((BX, plank_y(k), 0.8 + 2 * w)), 0.8, 0.25 * (1 - w / 0.5), "k"))
        e.location = (x, plank_y(k), z if z > -4 else -9)
    # LUCKY's bubble, rock and shadow
    bb = ctx["bigbub"]; s = 2.1 * ease(t, T.L_TRIP + 0.2, T.L_BUBBLE) if t < T.L_BUBBLE else 0.0
    bb.location = (BUB.x, BUB.y, lz - 0.2); bb.scale = (s, s, s * 0.85)
    if 0 <= t - T.L_BUBBLE < 0.4:
        w = t - T.L_BUBBLE
        for j in range(12): a = j * 0.52; puffs.append((BUB + Vector((2.6 * w / 0.4 * math.cos(a), 2.6 * w / 0.4 * math.sin(a), 0.6 + 2.5 * w)), 0.5, 0.5 * (1 - w / 0.4), "f"))
    rk = ctx["rock"]
    if t < T.L_BUBBLE: rk.location = (0, 0, -12)
    elif t < T.L_ROCK:
        u = ramp(t, T.L_BUBBLE, T.L_ROCK); p = vlerp((BUB.x, BUB.y, 0), (L_END.x, L_END.y, 1.3), u); rk.location = (p.x, p.y, p.z + 26.0 * 4 * u * (1 - u)); rk.rotation_euler = (t * 3, t * 2, 0)
    else: w = t - T.L_ROCK; rk.location = (L_END.x, L_END.y, 1.3 + 0.25 * math.exp(-w / 0.08) * abs(math.sin(w * 20))); rk.rotation_euler = (T.L_ROCK * 3, T.L_ROCK * 2, 0)
    dust(puffs, tuple(L_END) [:2] + (0.3,), t - T.L_ROCK, n=14, r=3.2, life=0.8, seed=7, a=0.45)
    dust(puffs, tuple(L_END)[:2] + (0.2,), t - T.L_LAND, n=8, r=1.6, life=0.5, seed=8, a=0.3)
    sh = ctx["shadow"]; ss = 2.2 * ease(t, T.L_SHADOW, T.L_ROCK) if T.L_SHADOW <= t < T.L_ROCK else 0.0; sh.scale = (ss, ss, 1); show(sh, ss > 0.02)
    # Zzz
    if t < T.Z_UP:
        ph = (t / 2.2) % 1.0
        if ph < 0.6: puffs.append((Vector((XS[3] + 0.5 + 0.8 * ph, YS + 4.0, 1.6 + 2.4 * ph)), 0.25 + 0.4 * ph, 0.3 * (1 - ph / 0.6), "w"))
    if T.Z_THERE <= t < T.DOOR[0]:      # confetti for the winner
        g = random.Random(3); w = t - T.Z_THERE
        for j in range(26): puffs.append((Vector((XS[3] + g.uniform(-2.5, 2.5), -2.6 + g.uniform(-1, 1), 6.5 - 5.0 * w * g.uniform(0.5, 1.0))), 0.14, 0.6, "c" if j % 2 else "w"))
    # the door
    d = ctx["door"]; kn = max([math.exp(-(t - k) / 0.1) for k in T.D_KNOCK if t >= k] + [0.0])
    d["leaf"].rotation_euler = (0, 0, 0.07 * kn * math.sin(t * 60) + (-0.5 * ease(t, T.D_EYES - 0.15, T.D_EYES + 0.25) if t >= T.D_EYES - 0.15 else 0.0))
    for o in d["eyes"]: show(o, t >= T.D_EYES)
    for k in T.D_KNOCK: dust(puffs, (DOORP.x - 0.6, DOORP.y, 2.5), t - k, n=5, r=1.2, life=0.3, seed=int(k * 10), a=0.25)


def place_cam(ctx, t, bt, sts):
    c = ctx["cam"]; hp = [Vector((s["pos"].x, s["pos"].y, s["z"])) for s in sts]
    if bt == "COLD":
        u = t / T.COLD[1]; set_cam(c, (1.2 - 0.2 * u, 5.6 - 0.5 * u, 2.3), hp[0] + Vector((0.5, 1.0, 2.0)), lens=27, fstop=8)
    elif bt == "INTRO":
        u = ramp(t, T.INTRO[0], T.INTRO[1]); set_cam(c, (-1.0 + 2.0 * u, 6.2, 3.3), (0.0, YS, 2.7), lens=19, fstop=8)
    elif bt == "BRAVE":
        if t < T.B_JUMP: u = ramp(t, T.BRAVE[0], T.B_JUMP); set_cam(c, (-2.2, 9.5 - 0.8 * u, 2.6), (XS[0], YS + 0.6, 2.3), lens=27, fstop=6.3)
        elif t < T.B_LAND: set_cam(c, (7.0, 6.5, 2.8), hp[0] + Vector((0, 0, 0.8)), lens=28, fstop=8)
        else: u = ramp(t, T.B_LAND, T.BRAVE[1]); set_cam(c, (1.2 - 0.4 * u, 2.6 + 0.6 * u, 2.9), STONE + Vector((0, 0, 2.3 - 1.2 * ease(t, T.B_SINK, T.B_GONE))), lens=24 + 4 * u, fstop=6.3, shake=shake_vec(t - T.B_LAND, 0.12, 0.12))
    elif bt == "SMART":
        if t < T.S_PROUD: u = ramp(t, T.SMART[0], T.S_PROUD); set_cam(c, (3.4 - 0.6 * u, -1.0, 5.6 - 0.8 * u), (BX, 9.0 - 2.0 * u, 0.9), lens=25, fstop=9)
        elif t < T.S_DRIFT: u = ramp(t, T.S_PROUD, T.S_DRIFT); set_cam(c, (1.4, -3.6 + 0.5 * u, 3.4), (BX, plank_y(T.NPL - 1) + 1.5, 1.6), lens=26 + 3 * u, fstop=7.1, shake=shake_vec(t - T.S_RISE, 0.1, 0.4))
        else: set_cam(c, (-3.0, -4.5, 3.2), hp[1] + Vector((1.5, 0, 1.2)), lens=26, fstop=8)
    elif bt == "LUCKY":
        if t < T.L_TRIP + 0.25: u = ramp(t, T.LUCKY[0], T.L_TRIP); set_cam(c, (4.4, 10.8, 2.3), (XS[2], YS - 0.8 * u, 2.3), lens=27, fstop=6.3)
        elif t < T.L_LAND - 0.25: set_cam(c, (4.6, -9.5, 2.4), vlerp((XS[2], 6.0, 4.0), hp[2] + Vector((0, 0, 1.0)), 0.6), lens=24, fstop=9, shake=shake_vec(t - T.L_BUBBLE, 0.25, 0.15))
        else: u = ramp(t, T.L_LAND - 0.25, T.LUCKY[1]); set_cam(c, (4.2 - 0.6 * u, -9.6 + 0.6 * u, 2.2), (L_END.x, L_END.y, 2.4), lens=27 + 3 * u, fstop=6.3, shake=shake_vec(t - T.L_ROCK, 0.45, 0.2))
    elif bt == "LAZY":
        if t < T.Z_COOL: u = ramp(t, T.LAZY[0], T.Z_COOL); set_cam(c, (2.4 + 0.4 * u, 11.6, 2.6), (XS[3], YS + 1.4, 0.9), lens=30, fstop=6.3)
        elif t < T.Z_UP: u = ramp(t, T.Z_COOL, T.Z_UP); set_cam(c, (0.5, -7.0, 7.5 - 0.8 * u), (0.5, 9.0, 0.0), lens=21, fstop=10)
        elif t < T.Z_WALK: set_cam(c, (2.6, 10.4, 2.4), (XS[3], YS - 0.6, 2.0), lens=28, fstop=6.3)
        else: set_cam(c, (hp[3].x + 1.8, hp[3].y - 6.2, 2.3), hp[3] + Vector((0, 0, 2.2)), lens=27, fstop=7.1)
    else:
        u = ramp(t, T.DOOR[0], T.DOOR[1]); set_cam(c, (6.6 + 0.4 * u, -13.0 + 1.0 * u, 2.9), (7.3, -2.9, 3.0), lens=24 + 3 * ease(t, T.D_EYES, T.D_EYES + 0.3), fstop=7.1, shake=shake_vec(max([t - k for k in T.D_KNOCK if t >= k] + [9]), 0.12, 0.08))
    return c


def apply(ctx, t):
    bt = T.beat(t); puffs = []
    sts = apply_cast(ctx, t, bt)
    apply_world(ctx, t, bt, sts, puffs)
    return place_cam(ctx, t, bt, sts), puffs


def build():
    sc = Bd.setup_scene(); random.seed(2); ctx = {}
    build_set(sc, ctx); build_cast(ctx)
    return sc, ctx


if __name__ == "__main__":
    SK.run(T, build, apply)
