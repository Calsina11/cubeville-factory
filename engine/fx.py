"""Particles and little cartoon effects. Everything is a handful of tiny objects with 2-4 keyframes: no simulation cost."""
import bpy, math
from mathutils import Vector
from build import box, sphere, cyl, mat, empty

FALLING = ("confetti", "money_rain", "snow", "rain")
FLOATING = ("zzz", "hearts", "sweat", "exclaim", "question", "sparkles", "music", "anger")
AMBIENT = ("dust", "pollen", "leaves", "fireflies", "snow", "birds")


def _key(o, f, loc=None, rot=None, scale=None):
    if loc is not None: o.location = loc; o.keyframe_insert("location", frame=f)
    if rot is not None: o.rotation_euler = rot; o.keyframe_insert("rotation_euler", frame=f)
    if scale is not None: o.scale = scale if isinstance(scale, tuple) else (scale, scale, scale); o.keyframe_insert("scale", frame=f)


def fall(kind, frames, center, rnd, fps=24, count=None, t0=0.0, ceiling=None, area=(9, 7)):
    """Confetti / money / snow / rain around `center`. Loops seamlessly across cuts thanks to the story-time offset t0."""
    cols = {"confetti": ["#E8553A", "#FFD43B", "#3A6FE8", "#3BB273", "#8E5AC8", "#F4A7C0"], "money_rain": ["#3BB273", "#56C98A"],
            "snow": ["#FFFFFF"], "rain": ["#BFE3FF"]}[kind]
    size = {"confetti": (0.2, 0.02, 0.3), "money_rain": (0.9, 0.02, 0.45), "snow": (0.14, 0.14, 0.14), "rain": (0.03, 0.03, 0.7)}[kind]
    speed = {"confetti": (2.6, 4.2), "money_rain": (2.4, 3.6), "snow": (1.2, 2.0), "rain": (22, 28)}[kind]
    count = count or {"confetti": 110, "money_rain": 70, "snow": 110, "rain": 90}[kind]
    cx, cy, cz = center; top = (ceiling - 0.4) if ceiling else cz + 13.0; H = top - cz
    dur = frames / fps
    for i in range(count):
        m = mat(rnd.choice(cols), rough=0.4, emit=0.25 if kind in ("snow", "rain") else 0.0)
        o = box("fx", size, (0, 0, 0), None, bevel=0.05 if kind == "snow" else 0.0, material=m)
        x, y = cx + rnd.uniform(-area[0], area[0]), cy + rnd.uniform(-area[1] * 0.8, area[1])
        v = rnd.uniform(*speed); ph = rnd.uniform(0, H)
        z0 = cz + (ph - v * t0) % H; drop = v * dur
        r0 = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6)) if kind != "rain" else (0, 0, 0)
        sw = rnd.uniform(0.3, 0.9) if kind != "rain" else 0.0
        if z0 - drop < cz:      # would hit the floor mid-shot: wrap it back to the top (the wrap frame is hidden by scale)
            fa = max(2, int((z0 - cz) / v * fps))
            _key(o, 1, (x, y, z0), r0, 1.0); _key(o, fa, (x + sw, y, cz + 0.02), (r0[0] + 3, r0[1] + 2, r0[2]), 1.0)
            if fa + 1 < frames:
                _key(o, fa + 1, (x - sw, y + 0.5, top), None, 1.0)
                _key(o, frames, (x, y + 0.5, top - v * (frames - fa - 1) / fps), (r0[0] + 9, r0[1] + 6, r0[2]))
        else:
            _key(o, 1, (x, y, z0), r0); fm = max(2, frames // 2)
            _key(o, fm, (x + sw, y, z0 - drop * (fm - 1) / max(1, frames - 1)), (r0[0] + 4, r0[1] + 3, r0[2]))
            _key(o, frames, (x - sw * 0.5, y, z0 - drop), (r0[0] + 9, r0[1] + 6, r0[2] + 1))


_FONT = {}


def font():
    """Lilita One (the chunky caption font in assets/fonts): Blender's built-in Bfont draws "1" as a bare bar that reads
    as "I" on the floating numbers. Loaded once per scene; None (= Bfont) if no font file is found."""
    if "f" not in _FONT:
        import os
        here = os.path.dirname(os.path.abspath(__file__))
        _FONT["f"] = None
        for p in (os.path.join(here, "..", "assets", "fonts", "LilitaOne-Regular.ttf"), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
            if not os.path.exists(p): continue
            try: _FONT["f"] = bpy.data.fonts.load(os.path.abspath(p), check_existing=True); break
            except Exception: pass
    f = _FONT["f"]
    if f is None: return None
    try: f.name
    except Exception: _FONT.pop("f", None); return font()     # the datablock was freed by a scene reset
    return f


def _text(body, size, color, emit=0.6):
    cu = bpy.data.curves.new("txt", 'FONT'); cu.body = body; cu.size = size; cu.extrude = 0.06; cu.align_x = 'CENTER'
    if font(): cu.font = font()
    o = bpy.data.objects.new("txt", cu); bpy.context.scene.collection.objects.link(o)
    cu.materials.append(mat(color, emit=emit)); o.rotation_euler.x = math.pi / 2
    return o


MARK_SPOTS = ((0.0, 0.0, 2.35), (1.45, 0.0, 1.45), (-1.45, 0.0, 1.45), (1.3, 0.0, 0.85), (-1.3, 0.0, 0.85))     # over the head, then beside it
MARK_H = 0.66    # glyph height of "!"/"?" per unit of text size (Lilita One bound box: 0.62; +margin)


def floaters(kind, frames, rig, rnd, fps=24, tagged=False, spot=None):
    """Cartoon symbols around the hero's head. They ride on the neck so they follow the character.
    tagged: a number plate floats right over the head, so the symbols move out to the sides and stay below it.
    spot: neck-space position for "!"/"?" chosen by the director (director.mark_spot keeps it out of the headline band)."""
    n = rig["neck"]
    if kind in ("exclaim", "question"):
        o = _text("!" if kind == "exclaim" else "?", 1.5 if not tagged else 1.2, "#FFD43B" if kind == "exclaim" else "#FFFFFF", 1.2); o.parent = n
        o.location = spot if spot else (0.0, 0.0, 2.35) if not tagged else (1.55, 0.0, 1.35)
        _key(o, 1, scale=0.01); _key(o, 4, scale=1.35); _key(o, 7, scale=1.0)
        _key(o, min(frames, 30), scale=1.0);
        if frames > 34: _key(o, min(frames, 34), scale=0.01)
        return
    count = {"zzz": 3, "hearts": 4, "sweat": 4, "sparkles": 7, "music": 3, "anger": 3}[kind]
    for i in range(count):
        delay = int(i * (0.35 if kind not in ("sparkles",) else 0.12) * fps)
        if kind == "zzz":
            o = _text("Z", 0.55 + 0.2 * i, "#FFFFFF", 0.8)
            a = Vector((0.9 + 0.3 * i, -0.4, 1.2 + 0.5 * i)); b = a + Vector((0.7, 0, 1.7))
        elif kind == "music":
            o = empty("note", (0, 0, 0)); nm = mat(("#FFD43B", "#6BC7FF", "#FF6BD6")[i % 3], emit=1.0)
            sphere("n", 0.2, (0, 0, 0), nm, o).scale = (1.2, 0.6, 0.85); box("n", (0.07, 0.07, 0.7), (0.2, 0, 0.35), None, o, material=nm)
            box("n", (0.32, 0.07, 0.16), (0.36, 0, 0.64), None, o, material=nm)
            s = 1 if i % 2 else -1; a = Vector((1.0 * s, -0.3, 1.0)); b = a + Vector((0.8 * s, 0, 1.6))
        elif kind == "hearts":
            o = empty("heart", (0, 0, 0)); hm = mat("#FF4D6D", emit=0.5)
            for sx in (-0.13, 0.13): sphere("h", 0.17, (sx, 0, 0.1), hm, o)
            c = cyl("h", 0.27, 0.34, (0, 0, -0.14), hm, o, r2=0.0, n=4); c.rotation_euler = (math.pi, 0, 0.785); c.scale = (1, 0.6, 1)
            a = Vector((rnd.uniform(-1.0, 1.0), -0.5, 1.3)); b = a + Vector((rnd.uniform(-0.6, 0.6), 0, 2.0))
        elif kind == "sweat":
            o = sphere("sweat", 0.11, (0, 0, 0), mat("#7FD3F5", rough=0.15, emit=0.2)); o.scale = (1, 1, 1.5)
            s = 1 if i % 2 else -1; a = Vector((0.75 * s, -0.4, 1.05)); b = a + Vector((0.9 * s, -0.2, -0.5))
        elif kind == "anger":
            o = sphere("puff", 0.2, (0, 0, 0), mat("#FFFFFF", rough=1.0, emit=0.3))
            s = 1 if i % 2 else -1; a = Vector((0.6 * s, 0, 1.4)); b = a + Vector((0.5 * s, 0, 1.2))
        else:  # sparkles
            o = cyl("spark", 0.2, 0.06, (0, 0, 0), mat("#FFF3A0", emit=6.0), r2=0.0, n=4); o.rotation_euler = (math.pi / 2, 0, 0)
            ang = i * 0.9; a = Vector((1.5 * math.cos(ang), -0.3, 0.7 + 1.3 * math.sin(ang))); b = a * 1.15
        if tagged:      # keep clear of the number plate (|x| < ~1.5, z 1.9-3.0 over the neck): out to the sides
            def _clear(v, i=i):
                sx = 1 if (v.x > 0.05 or (abs(v.x) <= 0.05 and i % 2)) else -1
                return Vector((sx * max(abs(v.x), 1.75), v.y, v.z))
            a = _clear(a); b = _clear(b)
        o.parent = n
        f0 = 1 + delay; f1 = min(frames, f0 + int((1.3 if kind != "sparkles" else 0.5) * fps))
        if f0 >= frames: f0 = max(1, frames - 4); f1 = frames
        _key(o, max(1, f0 - 1), loc=tuple(a), scale=0.01); _key(o, f0 + 3, scale=1.0)
        _key(o, f1, loc=tuple(b), scale=1.0 if kind not in ("sparkles", "anger") else 0.01)
        if kind in ("sweat", "zzz", "hearts", "music") and f1 + 2 <= frames: _key(o, f1 + 2, scale=0.01)


def ambient(kind, frames, center, rnd, fps=24, t0=0.0, bounds=None):
    """Background life: dust motes in rooms, pollen / leaves outdoors, fireflies at night, gentle snowfall."""
    cx, cy, cz = center
    if kind == "snow":
        return fall("snow", frames, center, rnd, fps, count=90, t0=t0, area=(11, 12))
    if kind == "birds":     # a small flock crossing the far sky, wings flapping
        dur = frames / fps; d = rnd.choice((-1, 1)); x0 = ((rnd.uniform(0, 120) + t0 * 5.0) % 120 - 60) * d
        y0 = cy + rnd.uniform(45, 70); z0 = cz + rnd.uniform(16, 26); m = mat("#2E2E3A", rough=1.0)
        for i in range(rnd.randint(4, 7)):
            b = empty("bird", (0, 0, 0)); ox, oz = -abs(i - 3) * 1.6 * d + rnd.uniform(-0.4, 0.4), (i - 3) * 0.9 + rnd.uniform(-0.3, 0.3)
            wings = [box("fx", (1.1, 0.5, 0.1), (sx * 0.5, 0, 0), None, b, material=m) for sx in (-1, 1)]
            _key(b, 1, (x0 + ox, y0 + i, z0 + oz)); _key(b, frames, (x0 + ox + d * 5.0 * dur, y0 + i, z0 + oz + 0.3 * dur))
            ph = rnd.uniform(0, 6)
            for f in range(1, frames + 1, 3):
                a = 0.55 * math.sin(ph + (t0 + f / fps) * 9.0)
                for sx, w in zip((-1, 1), wings): _key(w, f, rot=(0, -sx * a, 0))
        return
    n = {"dust": 22, "pollen": 26, "leaves": 14, "fireflies": 14}[kind]
    for i in range(n):
        x = cx + rnd.uniform(-7, 7); y = cy + rnd.uniform(-7, 9); z = cz + rnd.uniform(0.6, 7.0)
        if bounds:
            x = min(max(x, bounds[0] + 0.5), bounds[1] - 0.5); z = min(z, bounds[4] - 0.3)
        if kind == "leaves":
            o = box("fx", (0.3, 0.02, 0.2), (0, 0, 0), None, material=mat(rnd.choice(("#E0912F", "#C8553D", "#FFD43B", "#7BC05A")), rough=0.8))
            dx, dz = rnd.uniform(2.0, 4.5), -rnd.uniform(1.0, 2.4); dur = frames / fps
            ph = (rnd.uniform(0, 8) + t0 * 0.4) % 8
            z = cz + 1.0 + ph
            _key(o, 1, (x, y, z), (rnd.uniform(0, 6), rnd.uniform(0, 6), 0)); _key(o, frames, (x + dx * dur * 0.5, y, max(cz + 0.05, z + dz * dur * 0.5)), (rnd.uniform(6, 12), rnd.uniform(4, 9), 2))
        else:
            col, em, r = {"dust": ("#FFF6DC", 2.5, 0.035), "pollen": ("#FFFDE8", 1.8, 0.04), "fireflies": ("#E8FF8A", 7.0, 0.04)}[kind]
            o = sphere("fx", r, (0, 0, 0), mat(col, emit=em), n=8)
            dr = Vector((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.4, 0.4), rnd.uniform(-0.15, 0.4))) * (frames / fps) * (2.2 if kind == "fireflies" else 1.0)
            _key(o, 1, (x, y, z)); _key(o, max(2, frames // 2), (x + dr.x * 0.6, y + dr.y * 0.3, z + dr.z * 0.7)); _key(o, frames, (x + dr.x, y + dr.y, z + dr.z))
            if kind == "fireflies":
                f = rnd.randint(1, max(2, frames - 6)); _key(o, max(1, f - 1), scale=1.0); _key(o, f + 2, scale=0.05); _key(o, min(frames, f + 5), scale=1.0)


def traffic(tr, frames, fps=24, t0=0.0):
    """Cars driving through the background (street). Position depends on story time, so they stay continuous across cuts."""
    from build import Batch
    import kit as K
    span = tr["x1"] - tr["x0"]; d = tr["dir"]
    for i, col in enumerate(tr["colors"]):
        B = Batch(); K.car(B, (0, 0, 0), col, rz=0.0 if d > 0 else math.pi, night=tr.get("night", False))
        root = empty("traffic", (0, 0, 0))
        for o in B.flush(f"car{i}"): o.parent = root
        def x_at(f):
            u = ((t0 + (f - 1) / fps) * tr["speed"] + i * span / len(tr["colors"])) % span
            return tr["x0"] + u if d > 0 else tr["x1"] - u
        prev = None
        for f in range(1, frames + 1):
            x = x_at(f)
            if prev is not None and abs(x - prev) > 5:      # wrapped around: jump while off screen
                _key(root, f - 1, (prev + d * tr["speed"] / fps, tr["y"], tr["z"]))
            if f in (1, frames) or (prev is not None and abs(x - prev) > 5): _key(root, f, (x, tr["y"], tr["z"]))
            prev = x


def spinners(items, frames, fps=24, t0=0.0, maker=None):
    """Rollers that turn around their own axis (set_hill). One prototype mesh per colour, shared by every roller (cheap), each
    roller = a root empty with the slope orientation + a child empty that spins about local Z. The angle depends on story time
    (t0), so a roller keeps turning continuously across cuts. 2 keyframes per roller (linear)."""
    from build import Batch
    import sets as S
    protos = {}
    for i, it in enumerate(items):
        col = it["color"]
        if col not in protos:
            B = Batch(); (maker or S._peg_person)(B, (0, 0, 0), s=1.0, color=col, lean=0.0, ang=math.pi / 2)
            obs = B.flush(f"roller{len(protos)}"); protos[col] = obs
            for o in obs: bpy.context.scene.collection.objects.unlink(o)       # prototypes are only mesh holders
        root = empty("roller", it["loc"]); root.rotation_euler = it["rot"]; root.scale = (it["s"],) * 3
        hub = empty("roller_spin", (0, 0, 0), parent=root)
        for po in protos[col]:
            o = bpy.data.objects.new("roller_part", po.data); bpy.context.scene.collection.objects.link(o); o.parent = hub
            for md in po.modifiers:
                m2 = o.modifiers.new(md.name, md.type)
                for a in ("width", "segments", "limit_method", "angle_limit", "harden_normals"):
                    try: setattr(m2, a, getattr(md, a))
                    except Exception: pass
        a0 = it["phase"] + it["speed"] * t0
        _key(hub, 1, rot=(0, 0, a0)); _key(hub, frames, rot=(0, 0, a0 + it["speed"] * (frames - 1) / fps))


TAG_NUMS = ("5,000", "12,000", "25,000", "40,000", "80,000", "120,000", "250,000", "310,000", "500,000", "75,000", "8,000", "150,000")


def tag(rig, text, cam, size=1.0, frames=24, fps=24, seed=0, tall=False, close=False, shift=(0.0, 0.0, 0.0), text2=None, switch=None):
    """A number floating over somebody's head (what they are worth, their score, their level...).
    It rides on the neck (so it follows walks, bows and jumps) but stays upright and always turns its face to the camera
    (Track To with world-Z up), bobs gently and casts no shadow. Text: digits / , . ? + - $ (max 13 chars)."""
    text = str(text)[:13] or "?"
    # close: close-up / low angle. The plate would sit right under the headline at the top of the frame
    # (ci 49688301126): smaller and lower, just over the hair; a tall hat would hide it, so then it floats in front of the crown.
    # shift: world offset chosen by director.declutter_tags when the plate would cover a readable set sign
    e = empty("tag", (shift[0], shift[1], (2.08 if close else (2.95 if tall else 2.42)) * size + shift[2]))
    c = e.constraints.new('COPY_LOCATION'); c.target = rig["neck"]; c.use_offset = True
    t = e.constraints.new('TRACK_TO'); t.target = cam; t.track_axis = 'TRACK_NEGATIVE_Y'; t.up_axis = 'UP_Z'
    try: t.use_target_z = False
    except Exception: pass
    s = (0.62 + 0.38 * min(1.0, size)) * (0.72 if close else 1.0)
    mystery = "?" in text
    neg = text.startswith("-") or text in ("0", "$0")
    fg = "#FFFFFF" if mystery else ("#FF6B6B" if neg else "#FFE14D")
    cu = bpy.data.curves.new("tagtxt", 'FONT'); cu.body = text; cu.size = 0.6 * s; cu.extrude = 0.02
    if font(): cu.font = font()
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    o = bpy.data.objects.new("tagtxt", cu); bpy.context.scene.collection.objects.link(o)
    texts = [(o, cu, text)]
    if text2 and switch and 1 < int(switch) < frames:      # 18-dic (double_road): the number changes ON the jump (1 -> 2, 512 -> 1,024)
        text2 = str(text2)[:13]
        cu2 = bpy.data.curves.new("tagtxt2", 'FONT'); cu2.body = text2; cu2.size = cu.size; cu2.extrude = 0.02
        if font(): cu2.font = font()
        cu2.align_x = 'CENTER'; cu2.align_y = 'CENTER'
        o2 = bpy.data.objects.new("tagtxt2", cu2); bpy.context.scene.collection.objects.link(o2); texts.append((o2, cu2, text2))
    w = max((0.34 * len(t_) - 0.1 * t_.count(",") + 0.5) * s for (_, _, t_) in texts)
    try:      # plate width from the real glyphs (DejaVu digits are wider than Bfont's)
        bpy.context.view_layer.update(); tw = max(ob_.dimensions.x for (ob_, _, _) in texts)
        if tw > 0.05: w = tw + 0.42 * s
    except Exception: pass
    plate = box("tagplate", (w, 0.1, 0.7 * s), (0, 0, 0), None, e, 0.06, mat("#1B1B26", rough=0.6, emit=0.15))
    rim = box("tagrim", (w + 0.12 * s, 0.06, 0.82 * s), (0, 0.03, 0), None, e, 0.06, mat(fg, rough=0.5, emit=0.6))
    # pin: a short stalk down to the head. When declutter_tags slid the plate aside/up (shift), the stalk becomes a leader
    # line that leans back to where the plate would have been, so the number still clearly belongs to its owner.
    dx = dz = 0.0
    if any(abs(v) > 1e-4 for v in shift):
        try:
            rv = cam.matrix_world.col[0]; dx = shift[0] * rv[0] + shift[1] * rv[1]; dz = shift[2]
        except Exception: dx, dz = 0.0, shift[2]
    if math.hypot(dx, dz) > 0.05:
        dn = 0.31 * s + max(0.0, dz); L = min(2.6, math.hypot(dx, dn)) * 0.9
        th = math.atan2(dx, dn); cx, cz = -math.sin(th) * L / 2, -0.35 * s - math.cos(th) * L / 2
        pin = box("tagpin", (0.1 * s, 0.06, L), (cx, 0.0, cz), None, e, 0.0, mat(fg, rough=0.5, emit=0.6), rot=(0.0, th, 0.0))
    else:
        pin = box("tagpin", (0.12 * s, 0.06, 0.32 * s), (0, 0.0, -0.5 * s), None, e, 0.0, mat(fg, rough=0.5, emit=0.6))
    for (ob_, cu_, _) in texts:
        cu_.materials.append(mat(fg, emit=1.1)); ob_.parent = e; ob_.location = (0, -0.075, 0); ob_.rotation_euler = (math.pi / 2, 0, 0)
    if len(texts) > 1:      # swap the text on frame `switch`, the plate pops (x1.35) as the new number lands
        sw = int(switch); o2 = texts[1][0]
        for f_, a_, b_ in ((1, False, True), (sw - 1, False, True), (sw, True, False)):
            o.hide_render = a_; o.hide_viewport = a_; o.keyframe_insert("hide_render", frame=f_); o.keyframe_insert("hide_viewport", frame=f_)
            o2.hide_render = b_; o2.hide_viewport = b_; o2.keyframe_insert("hide_render", frame=f_); o2.keyframe_insert("hide_viewport", frame=f_)
        for f_, k_ in ((sw - 1, 1.0), (sw + 1, 1.35), (sw + 5, 1.0)):
            e.scale = (k_, k_, k_); e.keyframe_insert("scale", frame=f_)
        e.scale = (1.0, 1.0, 1.0)
    for ob in (plate, rim, pin) + tuple(t_[0] for t_ in texts):
        if close and tall: ob.location.y -= 0.9      # -Y faces the camera (Track To)
        try: ob.visible_shadow = False
        except Exception: pass
    import random as _r
    rnd = _r.Random(seed); ph = rnd.uniform(0, 6.3); base = e.location.z
    for f in range(1, frames + 1, 4):      # gentle float
        e.location.z = base + 0.07 * math.sin(ph + 2.4 * (f - 1) / fps); e.keyframe_insert("location", index=2, frame=f)
    if mystery and frames > 12:      # question marks flicker now and then (the "unknown number" look)
        for f in range(1, frames + 1, 3):
            on = rnd.random() > 0.12
            o.scale = (1.0, 1.0, 1.0) if on else (1.08, 1.08, 1.08); o.keyframe_insert("scale", frame=f)
    return e
