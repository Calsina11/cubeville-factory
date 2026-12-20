"""WHO SURVIVES ROOM 2?: a 33 s Short, the sequel of WHO CROSSES THE LAVA?. See timeline.py for the story.

  python experiments/short_room2/scene.py OUTDIR [--frames A-B] [--list f1,f2] [--step N] [--res 720] [--samples 10]"""
import sys, os, math, random, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortkit as SK
from shortkit import (Actor, dust, lerp, clamp, ramp, ease, vlerp, bounce, show, set_tree, make_cam, set_cam, shake_vec, PI,
                      mat, box, cyl, sphere, empty, Batch, tex_mat, K, Bd, Vector)
T = SK.load("room2_timeline", os.path.join(HERE, "timeline.py"))
import bpy

CS = 0.8                                   # the four cubes
TALL = 3.85                                # how tall one of them is
XS = (-4.5, -1.5, 1.5, 4.5)                # the four lanes
SY = 0.0                                   # where they stand
CY = 1.0; CW = 2.7; CD = 5.0; CH = 1.5     # a crusher: centre y, width, depth, thickness
FACE_Y = CY - CD / 2 - 0.04                # its front face
TILE_X = XS[1] - 0.4; PIL_X = XS[1] + 0.95
LZY = -1.0                                 # LAZY's feet (he lies towards +y)
Z_END = Vector((XS[3], -8.6))
DOORP = Vector((8.6, -6.6, 0)); DOOR_ROT = -0.6


def _font(): return os.path.join(HERE, "..", "..", "assets", "fonts", "LuckiestGuy-Regular.ttf")


def tag_tex(name, col):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (640, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, 635, 195), 60, fill=(20, 16, 24, 255)); d.rounded_rectangle((16, 16, 623, 183), 50, fill=col + (255,))
    d.text((320, 108), name, font=ImageFont.truetype(_font(), 124), fill=(255, 255, 255), anchor="mm", stroke_width=6, stroke_fill=(20, 16, 24))
    p = os.path.join(tempfile.gettempdir(), f"r2tag_{name}.png"); im.save(p); return p


def sign_tex(text, key, fg=(255, 212, 59), bg=(35, 30, 40), size=130):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (640, 220), bg + (255,)); d = ImageDraw.Draw(im); d.rectangle((8, 8, 631, 211), outline=fg, width=10)
    d.text((320, 118), text, font=ImageFont.truetype(_font(), size), fill=fg, anchor="mm")
    p = os.path.join(tempfile.gettempdir(), f"r2sign_{key}.png"); im.save(p); return p


# ------------------------------------------------------------------ the machines
def fall(t, t0, t1, a, b): return lerp(a, b, ramp(t, t0, t1) ** 2)


def crusher_z(k, t):
    """Height of the underside of crusher k."""
    if k == 0:
        if t < T.COLD[1]: return T.HOLD - 0.25 - 0.2 * (t / T.COLD[1]) + 0.02 * math.sin(t * 50)
        if t < T.B_CATCH: return fall(t, T.B_DROP, T.B_CATCH, T.HI, T.HOLD)
        if t < T.B_SLIP: return T.HOLD - 0.75 * ramp(t, T.B_CATCH, T.B_SLIP) ** 1.5 + 0.02 * math.sin(t * 50)
        if t < T.B_UP: return lerp(T.HOLD - 0.75, T.STOP, ramp(t, T.B_SLIP, T.B_FLAT) ** 2)
        return lerp(T.STOP, T.HI, ease(t, T.B_UP, T.B_UP + 1.0))
    if k == 1: return fall(t, T.S_DROP, T.S_HIT, T.HI, T.PIL)
    if k == 2:
        if t < T.L_UP: return fall(t, T.L_DROP, T.L_HIT, T.HI, T.STOP)
        return lerp(T.STOP, T.HI + 9.0, ramp(t, T.L_UP, T.L_GONE + 0.4) ** 1.6)
    if t < T.Z_RISE: return fall(t, T.Z_DROP, T.Z_HIT, T.HI, T.STOP)
    return lerp(T.STOP, T.HI, ease(t, T.Z_RISE, T.Z_RISE + 1.0))


def tile_z(t):
    top = T.PIL - 0.28
    if t < T.S_DOWN: return top * ramp(t, T.S_FLOOR, T.S_SQUASH) ** 1.3
    return top * (1 - ease(t, T.S_DOWN, T.S_DOWN + 0.7))


def build_crusher(k):
    e = empty(f"crusher{k}", (XS[k], CY, T.HI)); steel = tex_mat("noise", "#4A4F5A", "#3C4049", scale=0.7, rough=0.45)
    col = "#%02X%02X%02X" % T.COLS[k]
    if k == 2:      # LUCKY's has a hole over the spot where he stands
        hx, hy0, hy1 = 0.95, SY - CY - 0.8, SY - CY + 0.8
        parts = [((CW / 2 - hx, CD), (-(CW / 2 + hx) / 2, 0)), ((CW / 2 - hx, CD), ((CW / 2 + hx) / 2, 0)),
                 ((2 * hx, hy0 + CD / 2), (0, (hy0 - CD / 2) / 2)), ((2 * hx, CD / 2 - hy1), (0, (hy1 + CD / 2) / 2))]
    else: parts = [((CW, CD), (0, 0))]
    for (sx, sy), (px, py) in parts:
        box("cr", (sx, sy, CH), (px, py, CH / 2), None, e, 0.0, steel); box("hz", (sx + 0.03, sy + 0.03, 0.28), (px, py, 0.14), "#F2C21B", e); box("top", (sx + 0.03, sy + 0.03, 0.22), (px, py, CH - 0.11), col, e)
    for j in range(5): box("stripe", (0.22, 0.05, 0.3), (-CW / 2 + 0.3 + j * 0.52, -CD / 2 - 0.01, 0.14), "#1E1C22", e)
    cyl("shaft", 0.34, 40.0, (0, 0.9, CH + 20.0), "#8E96A3", e, n=14); box("collar", (1.2, 1.2, 0.3), (0, 0.9, CH + 0.15), "#2E3138", e, 0.04)
    return e


def build_set(sc, ctx):
    K.outdoor_light(sc, "day")
    B = Batch(); rnd = random.Random(31)
    floor = tex_mat("noise", "#8B8791", "#7A7680", scale=0.5, rough=0.9); wall = tex_mat("noise", "#5F5A68", "#514C59", scale=0.4, rough=1.0)
    B.box((400, 300, 0.5), (0, 0, -0.25), floor, 0, solid=False)
    B.box((60, 1.2, 30), (0, 6.2, 15), wall, 0, solid=False); B.box((1.2, 12, 30), (8.2, 0.8, 15), wall, 0, solid=False)
    for z in (4.0, 8.0, 12.0): B.box((60, 0.3, 0.3), (0, 5.55, z), mat("#454150", rough=0.9), 0, solid=False)
    try: K.clouds(B, rnd, "day")
    except Exception as e: print("bg", e)
    for k in range(4):
        r, g, b = T.COLS[k]; dim = "#%02X%02X%02X" % (int(r * 0.55 + 60), int(g * 0.55 + 60), int(b * 0.55 + 60))
        B.box((CW, CD, 0.04), (XS[k], CY, 0.02), mat(dim, rough=0.8), 0, solid=False)
        for sx in (-1, 1):
            for yy in (CY - CD / 2 + 0.2, CY + CD / 2 - 0.2):
                B.box((0.26, 0.26, T.STOP), (XS[k] + sx * (CW / 2 - 0.16), yy, T.STOP / 2), mat("#F2C21B", rough=0.5), 0, solid=False)
                B.box((0.28, 0.28, 0.2), (XS[k] + sx * (CW / 2 - 0.16), yy, T.STOP - 0.35), mat("#1E1C22", rough=0.5), 0, solid=False)
    B.flush("room")
    ctx["crushers"] = [build_crusher(k) for k in range(4)]
    ctx["under"] = K._light("POINT", "under", (XS[3] + 0.5, -3.0, 0.7), energy=160, color="#FFE2C0"); ctx["under"].data.shadow_soft_size = 0.8
    ctx["tile"] = box("tile", (1.5, 1.5, 12.0), (TILE_X, SY, -6.0), None, None, 0.02, tex_mat("noise", "#6A6672", "#5B5763", scale=0.6, rough=0.9))
    ctx["blocks"] = []
    for j in range(3):
        h = T.PIL / 3; ctx["blocks"].append(box(f"blk{j}", (0.62, 0.62, h - 0.03), (PIL_X, SY, -9), "#B9C0CC" if j % 2 == 0 else "#8E96A3", None, 0.04))
    ctx["shoe"] = box("shoe", (0.42, 0.75, 0.3), (XS[2], SY, -9), "#FFFFFF", None, 0.08)
    # the door of ROOM 3
    d = empty("doorway", tuple(DOORP)); d.rotation_euler = (0, 0, DOOR_ROT); stone = mat("#5A5560", rough=0.9)
    for sx in (-1.5, 1.5): box("jamb", (0.6, 0.8, 5.6), (sx, 0, 2.8), None, d, 0.08, stone)
    box("lintel", (3.6, 0.8, 0.7), (0, 0, 5.75), None, d, 0.08, stone)
    Bd.plane("room3", 3.0, 1.03, (0, -0.45, 6.75), Bd.decal_mat(sign_tex("ROOM 3", "room3")), d)
    box("lf", (2.4, 0.18, 5.3), (0, -0.1, 2.7), None, d, 0.04, tex_mat("noise", "#7A4B28", "#653C1E", scale=0.6, rough=0.8))
    for z in (1.0, 4.6): box("iron", (2.4, 0.2, 0.22), (0, -0.12, z), None, d, 0.03, mat("#3A3F4A", rough=0.4, metal=0.8))
    sphere("knob", 0.16, (0.95, -0.28, 2.0), mat("#FFC93B", rough=0.25, metal=0.9), d)
    ctx["nosleep"] = Bd.plane("nosleep", 2.36, 1.0, (0, -0.3, 12), Bd.decal_mat(sign_tex("NO SLEEPING", "nosleep", fg=(255, 255, 255), bg=(200, 40, 30), size=104), emit=0.5), d)
    ctx["lamp"] = sphere("lamp", 0.3, (0, -0.2, 7.75), mat("#FF2A1E", emit=12.0), d); ctx["lamp"].visible_shadow = False
    box("lampbase", (0.5, 0.5, 0.2), (0, -0.2, 7.4), "#2E3138", d)


def build_cast(ctx):
    looks = [dict(skin="#F6C27E", shirt="#E8392E", pants="#3A3A44", hat="#B8261F", hat_style="cap", hair="#3A2A1E", shoes="#23232C"),
             dict(skin="#F2CFA4", shirt="#3A78EB", pants="#27406E", hat_style="hair", hair="#2A2422", hair_style="flat", shoes="#FFFFFF"),
             dict(skin="#C68A55", shirt="#3CBE5A", pants="#4A3A2A", hat="#FFD43B", hat_style="party", hair="#1E1A18", shoes="#FFFFFF"),
             dict(skin="#E9B07A", shirt="#A05FD7", pants="#6A3FA0", hat="#A05FD7", hat_style="nightcap", hair="#8A4B2A", shoes="#F4A7C0")]
    cast = []
    for k, name in enumerate(T.NAMES):
        a = Actor(name.lower(), (XS[k], SY, 0), 0.0, faces=("happy", "grin", "smug", "shock", "scared", "laugh", "neutral", "calm", "squeeze"), size=CS, variant=k, **looks[k])
        a.tag = Bd.plane(f"tag{k}", 2.5, 0.78, (0, 0, 0), Bd.decal_mat(tag_tex(name, T.COLS[k]), emit=0.6)); a.tag.visible_shadow = False
        cast.append(a)
    ctx["cast"] = cast
    ctx["glasses"] = Bd.prop("sunglasses", cast[1].rig)
    ctx["cam"] = make_cam()


# ------------------------------------------------------------------ per frame
UP_L, UP_R = (-0.5, -0.2, 1), (0.5, -0.2, 1)
HIPS_L, HIPS_R = (-0.9, -0.2, -0.3), (0.9, -0.2, -0.3)


def D(**kw):
    d = dict(pos=Vector((0, SY)), z=0.0, yaw=0.0, walk=None, amp=0.55, face="happy", armL=None, armR=None, head=(0.0, 0.0), lean=0.0, roll=0.0, sz=1.0, bend=0.0, crouch=0.0, vis=True, tag=True)
    d.update(kw); return d


def st_brave(t, bt):
    p = Vector((XS[0], SY)); cz = crusher_z(0, t)
    if bt == "INTRO": return D(pos=p, face="grin", armL=HIPS_L, armR=HIPS_R)
    if bt != "COLD" and t < T.B_DROP:
        u = ease(t, T.BRAVE[0] + 0.2, T.BRAVE[0] + 0.6); return D(pos=p, face="grin", head=(-0.35 * u, 0.0), armL=(-0.9, -0.2, 0.75 * u - 0.3), armR=(0.9, -0.2, 0.75 * u - 0.3), z=0.2 * abs(math.sin(t * 9)) * u)      # he flexes
    if bt != "COLD" and t < T.B_CATCH: return D(pos=p, face="grin", head=(-0.3, 0.0), armL=UP_L, armR=UP_R)
    if t < T.B_SLIP or bt == "COLD":
        sz = clamp((cz - 0.3) / (T.HOLD - 0.3)); late = bt != "COLD" and t > T.B_SLIP - 0.9
        return D(pos=p, sz=sz, face="scared" if late else "squeeze", armL=UP_L, armR=UP_R, roll=0.035 * math.sin(t * 43), head=(0.15, 0.0), crouch=0.5 * (1 - sz) * 4)
    if t < T.B_FLAT: return D(pos=p, sz=lerp(0.8, 0.07, ramp(t, T.B_SLIP, T.B_FLAT)), face="scared", armL=UP_L, armR=UP_R)
    return D(pos=p, sz=0.07, face="squeeze", tag=cz > 2.6)


def st_smart(t, bt):
    p = Vector((TILE_X, SY))
    if t < T.SMART[0]:
        look = bt in ("COLD", "BRAVE") and t < T.B_UP
        return D(pos=p, face="shock" if bt == "COLD" or (T.B_SLIP < t < T.B_UP + 0.6) else "smug", head=(0.0, -0.55) if look else (0.0, 0.0), armR=(0.25, -0.6, 0.75) if bt == "INTRO" else None)
    if t < T.S_DROP:
        pt = max([math.exp(-(t - b) / 0.18) for b in T.S_BLOCK if t >= b] + [0.0]); return D(pos=p, face="smug", head=(0.0, 0.45), armR=(0.9, -0.3, 0.2 + 0.6 * pt))      # one snap of the fingers per block
    if t < T.S_PROUD: return D(pos=p, face="smug", head=(-0.3, 0.2), armL=HIPS_L, armR=HIPS_R)
    if t < T.S_FLOOR: return D(pos=p, face="laugh", armL=HIPS_L, armR=HIPS_R, z=0.12 * abs(math.sin((t - T.S_PROUD) * 10)))
    tz = tile_z(t)
    if t < T.S_SQUASH:
        u = ramp(t, T.S_FLOOR, T.S_SQUASH); sz = clamp((T.PIL - tz) / TALL, 0.07, 1.0)
        return D(pos=p, z=tz, sz=sz, face="neutral" if u < 0.3 else "scared", head=(0.45 if u < 0.3 else -0.3, 0.0), armL=(-0.7, -0.3, 0.5) if u > 0.3 else None, armR=(0.7, -0.3, 0.5) if u > 0.3 else None)
    return D(pos=p, z=tz, sz=0.07, face="squeeze", tag=False)


def st_lucky(t, bt):
    p = Vector((XS[2], SY)); cz = crusher_z(2, t)
    if t < T.LUCKY[0]:
        return D(pos=p, face="scared" if bt == "COLD" else "happy", head=(0.0, -0.6) if bt in ("COLD", "BRAVE") and t < T.B_UP else ((0.0, -0.3) if bt == "SMART" and t < T.S_DOWN else (0.0, 0.0)))
    if t < T.L_HIT: return D(pos=p, face="happy", head=(-0.3, 0.6 * math.sin(t * 5)), armL=(-0.25, 0.1, -1), armR=(0.25, 0.1, -1), z=0.08 * abs(math.sin(t * 6)))      # whistling at the clouds
    if t < T.L_UP:
        w = t - T.L_HIT; return D(pos=p, face="neutral" if w < 0.5 else "laugh", head=(0.35 if 0.25 < w < 0.6 else 0.0, 0.5 * math.sin(w * 9) if w > 0.6 else 0.0), roll=0.03 * math.exp(-w / 0.15) * math.sin(w * 50))
    z = cz - T.STOP; return D(pos=p, z=z, face="shock" if t < T.L_UP + 0.5 else "scared", walk=t * 7, amp=0.8, head=(0.3, 0.0), vis=z < 16, tag=z < 5)


def st_lazy(t, bt):
    p0 = Vector((XS[3], LZY))
    if t < T.Z_UP: return D(pos=p0, z=0.43 * CS, lean=-PI / 2, face="calm", armL=(-0.7, 0.0, 0.7), armR=(0.7, 0.0, 0.7))      # on his back, asleep, from the first frame
    if t < T.Z_WALK:
        u = ease(t, T.Z_UP, T.Z_UP + 0.4); v = ramp(t, T.Z_UP + 0.4, T.Z_WALK)
        return D(pos=p0 + Vector((0, -1.6 * u)), z=0.43 * CS * (1 - u), lean=-PI / 2 * (1 - u), face="calm" if v < 0.5 else "neutral", armL=UP_L if 0 < v < 0.8 else None, armR=UP_R if 0 < v < 0.8 else None, head=(-0.2 if v < 0.8 else 0, 0))      # the stretch
    if t < T.Z_THERE:
        u = ramp(t, T.Z_WALK, T.Z_THERE); return D(pos=vlerp(p0 + Vector((0, -1.6)), Z_END, u), walk=t * 2.6, amp=0.45, face="neutral", head=(0.05, 0.25 * math.sin(t * 1.7)), armL=(-0.25, 0.1, -1), armR=(0.25, 0.1, -1))
    p = Z_END.copy()
    if t < T.DOOR[0]: return D(pos=p, face="smug", armL=(-0.9, -0.3, 0.35), armR=(0.9, -0.3, 0.35))      # the shrug
    turn = ease(t, T.DOOR[0] + 0.2, T.DOOR[0] + 0.6)
    if t < T.D_SIGN: return D(pos=p, yaw=0.9 * turn + 0.0, face="smug", armL=(-0.25, 0.1, -1), armR=(0.25, 0.1, -1))
    w = t - T.D_SIGN
    if t < T.D_RING: return D(pos=p, yaw=0.9, face="shock", z=0.3 * math.exp(-w / 0.12))
    return D(pos=p + Vector((0.0, 0.25 * ease(t, T.D_RING, T.D_RING + 0.4))), yaw=0.9 - 0.7 * ease(t, T.D_RING + 0.15, T.D_RING + 0.5), face="scared", armL=(-0.6, -0.3, 0.8), armR=(0.6, -0.3, 0.8), lean=0.12)


def apply_cast(ctx, t, bt):
    sts = [st_brave(t, bt), st_smart(t, bt), st_lucky(t, bt), st_lazy(t, bt)]
    for k, (a, st) in enumerate(zip(ctx["cast"], sts)):
        a.visible(st["vis"]); show(a.tag, st["tag"] and st["vis"])
        if not st["vis"]: continue
        a.place((st["pos"].x, st["pos"].y, st["z"]), st["yaw"], lean=st["lean"], roll=st["roll"]); a.rig["root"].scale = (CS * (1 + 0.5 * (1 - st["sz"])), CS * (1 + 0.5 * (1 - st["sz"])), CS * st["sz"])
        a.pose(walk=st["walk"], amp=st["amp"], armL=st["armL"], armR=st["armR"], head=st["head"], bob=1.0, crouch=st["crouch"], bend=st["bend"]); a.face(st["face"])
        lying = abs(st["lean"]) > 1.2
        tx, ty = st["pos"].x, st["pos"].y + (1.6 if lying else 0.0); tz = (st["z"] + (2.2 if lying else TALL * st["sz"] + 0.75)) if st["sz"] > 0.5 else st["z"] + 1.4
        cz = crusher_z(k, t)
        if abs(st["pos"].x - XS[k]) < 1.4 and st["pos"].y > CY - CD / 2 - 0.3 and cz < tz + 0.45: tx, ty, tz = XS[k], FACE_Y - 0.03, cz + 0.8      # stuck on the front of his crusher
        a.tag.location = (tx, ty, tz)
    set_tree(ctx["glasses"], sts[1]["vis"] and sts[1]["sz"] > 0.2)
    return sts


def apply_world(ctx, t, bt, sts, puffs):
    for k, e in enumerate(ctx["crushers"]): e.location.z = crusher_z(k, t)
    hits = ((0, T.B_FLAT), (1, T.S_HIT), (2, T.L_HIT), (3, T.Z_HIT))
    for k, th in hits:
        for sx in (-1, 1): dust(puffs, (XS[k] + sx * 1.3, CY - CD / 2, 0.3 if k != 1 else T.PIL), t - th, n=6, r=1.6, life=0.5, seed=k * 3 + sx, a=0.35)
    ctx["tile"].location.z = tile_z(t) - 6.0
    dust(puffs, (TILE_X, SY - 0.6, T.PIL - 0.2), t - T.S_SQUASH, n=8, r=1.5, life=0.5, seed=21, a=0.4)
    if T.S_FLOOR < t < T.S_SQUASH:
        for j in range(4): ph = (t * 3 + j * 0.25) % 1; puffs.append((Vector((TILE_X + 0.8 * math.cos(j * 1.6), SY - 0.8, 0.1 + 0.5 * ph)), 0.3, 0.3 * (1 - ph), "d"))
    h = T.PIL / 3
    for j, b in enumerate(ctx["blocks"]):
        tb = T.S_BLOCK[j]
        if t < tb: b.location = (PIL_X, SY, -9); continue
        s = bounce(ramp(t, tb, tb + 0.22)); b.scale = (s, s, 1); b.location = (PIL_X, SY, h * j + h / 2)
    sh = ctx["shoe"]; w = t - T.L_SHOE
    if w < 0: sh.location = (XS[2], SY, -9)
    else:
        z = max(0.0, 13.0 - 60 * w * w) if w < 0.47 else 0.9 * abs(math.sin((w - 0.47) * 7)) * math.exp(-(w - 0.47) / 0.25)
        sh.location = (XS[2] + 0.3, SY - 0.4, 0.15 + z); sh.rotation_euler = (min(w, 0.47) * 9, 0, 0.5)
    dust(puffs, (XS[2] + 0.3, SY - 0.4, 0.2), w - 0.47, n=4, r=0.7, life=0.3, seed=5, a=0.25)
    if t < T.Z_UP:      # Zzz
        ph = (t / 2.2) % 1.0
        if ph < 0.6: puffs.append((Vector((XS[3] + 0.5 + 0.8 * ph, FACE_Y - 0.4, 1.6 + 2.4 * ph)), 0.25 + 0.4 * ph, 0.3 * (1 - ph / 0.6), "w"))
    if T.Z_THERE <= t < T.DOOR[0]:      # confetti for the winner
        g = random.Random(3); w = t - T.Z_THERE
        for j in range(26): puffs.append((Vector((Z_END.x + g.uniform(-2.5, 2.5), Z_END.y + g.uniform(-1, 1), 6.5 - 5.0 * w * g.uniform(0.5, 1.0))), 0.14, 0.6, "c" if j % 2 else "w"))
    ns = ctx["nosleep"]; w = t - (T.D_SIGN - 0.22)
    show(ns, w >= 0); ns.location.z = 3.6 + (5.0 * (1 - (w / 0.22) ** 2) if 0 <= w < 0.22 else 0.25 * math.exp(-(w - 0.22) / 0.1) * abs(math.sin((w - 0.22) * 18)))
    dust(puffs, (DOORP.x - 0.3, DOORP.y - 0.6, 3.2), t - T.D_SIGN, n=5, r=1.2, life=0.3, seed=11, a=0.25)
    show(ctx["lamp"], t >= T.D_RING and math.sin((t - T.D_RING) * 28) > -0.2)


def place_cam(ctx, t, bt, sts):
    c = ctx["cam"]; hp = [Vector((s["pos"].x, s["pos"].y, s["z"])) for s in sts]
    if bt == "COLD":
        u = t / T.COLD[1]; set_cam(c, (-8.3 + 0.3 * u, -7.2 + 0.4 * u, 1.7), (XS[0] + 0.9, 0.6, 3.5), lens=25, fstop=8, shake=Vector((0.02 * math.sin(t * 47), 0, 0.02 * math.cos(t * 53))))
    elif bt == "INTRO":
        u = ramp(t, T.INTRO[0], T.INTRO[1]); set_cam(c, (-1.0 + 2.0 * u, -12.5, 3.4), (0.0, 0.5, 5.2), lens=19, fstop=8)
    elif bt == "BRAVE":
        if t < T.B_CATCH: u = ramp(t, T.BRAVE[0], T.B_CATCH); set_cam(c, (-2.2, -9.0 + 0.6 * u, 2.6), (XS[0], 0.2, 3.9), lens=24, fstop=6.3, shake=shake_vec(t - T.B_CATCH, 0.2, 0.15))
        elif t < T.B_SLIP: u = ramp(t, T.B_CATCH, T.B_SLIP); set_cam(c, (-7.4 + 0.5 * u, -6.0, 1.6), (XS[0] + 0.3, 0.3, 3.2), lens=27 + 3 * u, fstop=6.3, shake=shake_vec(t - T.B_CATCH, 0.25, 0.2))
        else: u = ramp(t, T.B_SLIP, T.BRAVE[1]); set_cam(c, (-2.6 + 0.4 * u, -8.0, 2.8), (XS[0], 0.2, 2.6), lens=25 + 2 * u, fstop=6.3, shake=shake_vec(t - T.B_FLAT, 0.4, 0.2))
    elif bt == "SMART":
        u = ramp(t, T.SMART[0], T.SMART[1]); sk = shake_vec(t - T.S_HIT, 0.25, 0.18) if t < T.S_FLOOR else (shake_vec(t - T.S_SQUASH, 0.35, 0.2) if t >= T.S_SQUASH else Vector((0.03 * math.sin(t * 40), 0, 0.03 * math.cos(t * 37))))
        set_cam(c, (1.4 - 0.5 * u, -9.0 + 0.8 * u, 3.0), (XS[1] + 0.1, 0.2, 3.0), lens=25, fstop=7.1, shake=sk)
    elif bt == "LUCKY":
        lift = clamp(hp[2].z / 12.0); back = ease(t, T.L_GONE + 0.1, T.L_SHOE + 0.3)
        set_cam(c, (4.6, -8.8, 2.4), (XS[2], 0.2, 2.7 + 7.0 * lift * (1 - back)), lens=25, fstop=6.3, shake=shake_vec(t - T.L_HIT, 0.3, 0.18))
    elif bt == "LAZY":
        if t < T.Z_RISE: u = ramp(t, T.LAZY[0], T.Z_RISE); set_cam(c, (1.6 + 0.3 * u, -6.8, 1.5), (XS[3] - 0.2, 0.2, 1.7), lens=27, fstop=6.3, shake=shake_vec(t - T.Z_HIT, 0.3, 0.18))
        elif t < T.Z_WALK: set_cam(c, (2.4, -9.0, 2.5), (XS[3], -1.2, 2.6), lens=26, fstop=6.3)
        else: set_cam(c, (hp[3].x + 1.8, hp[3].y - 6.2, 2.3), hp[3] + Vector((0, 0, 2.2)), lens=27, fstop=7.1)
    else:
        u = ramp(t, T.DOOR[0], T.DOOR[1]); set_cam(c, (5.2 + 0.3 * u, -18.0 + 1.0 * u, 2.9), (6.9, -7.6, 3.7), lens=27 + 3 * ease(t, T.D_RING, T.D_RING + 0.3), fstop=7.1, shake=shake_vec(t - T.D_SIGN, 0.15, 0.1))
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
