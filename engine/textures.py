"""Procedural textures for Cubeville: 2D faces (expressions) and clothing patterns, drawn with cairo."""
import math, os, random
import cairocffi as cairo

OUT = os.path.join(os.path.dirname(__file__), "..", "build", "tex")


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _surface(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    return s, cairo.Context(s)


def _rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()


# ---------------------------------------------------------------- faces
INK = _hex("#1B1B22")
MOUTH = _hex("#C4161C")
TONGUE = _hex("#FF7A7A")


def _eye_dot(c, x, y, s):
    _rrect(c, x - 0.07 * s, y - 0.11 * s, 0.14 * s, 0.22 * s, 0.07 * s)
    c.set_source_rgb(*INK); c.fill()
    c.arc(x - 0.025 * s, y - 0.05 * s, 0.03 * s, 0, 2 * math.pi)
    c.set_source_rgb(1, 1, 1); c.fill()


def _eye_happy(c, x, y, s):  # ^ shape
    c.set_line_width(0.045 * s); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(x - 0.09 * s, y + 0.04 * s); c.line_to(x, y - 0.06 * s); c.line_to(x + 0.09 * s, y + 0.04 * s)
    c.set_source_rgb(*INK); c.stroke()


def _eye_x(c, x, y, s):  # > < squeezed
    c.set_line_width(0.045 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    d = 1 if x < 0.5 * s else -1
    c.move_to(x - 0.08 * s * d, y - 0.07 * s); c.line_to(x + 0.08 * s * d, y); c.line_to(x - 0.08 * s * d, y + 0.07 * s)
    c.set_source_rgb(*INK); c.stroke()


def _eye_round(c, x, y, s):  # shocked
    c.arc(x, y, 0.1 * s, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill_preserve()
    c.set_line_width(0.03 * s); c.set_source_rgb(*INK); c.stroke()
    c.arc(x, y, 0.045 * s, 0, 2 * math.pi); c.set_source_rgb(*INK); c.fill()


def _eye_closed(c, x, y, s):  # sleepy / content
    c.set_line_width(0.04 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.arc(x, y - 0.02 * s, 0.08 * s, 0.15 * math.pi, 0.85 * math.pi); c.set_source_rgb(*INK); c.stroke()


def _brow(c, x, y, s, tilt):
    c.set_line_width(0.04 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x - 0.08 * s, y + tilt * s); c.line_to(x + 0.08 * s, y - tilt * s)
    c.set_source_rgb(*INK); c.stroke()


def _mouth_open(c, x, y, s, w=0.34, h=0.26):  # big D-shaped laugh
    c.move_to(x - w / 2 * s, y - 0.02 * s)
    c.curve_to(x - w / 2 * s, y + h * s, x + w / 2 * s, y + h * s, x + w / 2 * s, y - 0.02 * s)
    c.close_path(); c.set_source_rgb(*MOUTH); c.fill_preserve()
    c.set_line_width(0.025 * s); c.set_source_rgb(*INK); c.stroke()
    c.save(); c.move_to(x - w / 2 * s, y - 0.02 * s)
    c.curve_to(x - w / 2 * s, y + h * s, x + w / 2 * s, y + h * s, x + w / 2 * s, y - 0.02 * s); c.close_path(); c.clip()
    c.arc(x, y + h * 0.95 * s, w * 0.33 * s, 0, 2 * math.pi); c.set_source_rgb(*TONGUE); c.fill(); c.restore()


def _mouth_smile(c, x, y, s, w=0.3):
    c.set_line_width(0.04 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.arc(x, y - 0.1 * s, w / 2 * s * 1.1, 0.2 * math.pi, 0.8 * math.pi); c.set_source_rgb(*INK); c.stroke()


def _mouth_o(c, x, y, s):
    c.save(); c.translate(x, y + 0.04 * s); c.scale(1, 1.25)
    c.arc(0, 0, 0.07 * s, 0, 2 * math.pi); c.restore()
    c.set_source_rgb(*MOUTH); c.fill_preserve(); c.set_line_width(0.025 * s); c.set_source_rgb(*INK); c.stroke()


def _mouth_sad(c, x, y, s):
    c.set_line_width(0.04 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.arc(x, y + 0.12 * s, 0.11 * s, 1.2 * math.pi, 1.8 * math.pi); c.set_source_rgb(*INK); c.stroke()


def _mouth_flat(c, x, y, s):
    c.set_line_width(0.04 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x - 0.1 * s, y + 0.04 * s); c.line_to(x + 0.1 * s, y + 0.04 * s); c.set_source_rgb(*INK); c.stroke()


def _mouth_grin(c, x, y, s):  # teeth grin
    _rrect(c, x - 0.16 * s, y - 0.01 * s, 0.32 * s, 0.14 * s, 0.06 * s)
    c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_line_width(0.025 * s); c.set_source_rgb(*INK); c.stroke()
    c.move_to(x - 0.15 * s, y + 0.06 * s); c.line_to(x + 0.15 * s, y + 0.06 * s); c.set_line_width(0.015 * s); c.stroke()


def _eye_blink(c, x, y, s):  # eyelid down (blink frame)
    c.set_line_width(0.045 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.arc(x, y - 0.07 * s, 0.09 * s, 0.2 * math.pi, 0.8 * math.pi); c.set_source_rgb(*INK); c.stroke()


def _eye_smug(c, x, y, s):  # half-lidded
    _eye_dot(c, x, y + 0.02 * s, s)
    c.rectangle(x - 0.12 * s, y - 0.14 * s, 0.24 * s, 0.1 * s); c.set_operator(cairo.OPERATOR_CLEAR); c.fill(); c.set_operator(cairo.OPERATOR_OVER)
    c.set_line_width(0.04 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x - 0.1 * s, y - 0.04 * s); c.line_to(x + 0.1 * s, y - 0.04 * s); c.set_source_rgb(*INK); c.stroke()


def _eye_cry(c, x, y, s):  # closed + tear stream
    _eye_blink(c, x, y + 0.03 * s, s)
    _rrect(c, x - 0.035 * s, y + 0.04 * s, 0.07 * s, 0.3 * s, 0.035 * s); c.set_source_rgb(*_hex("#6FC8F5")); c.fill()


def _eye_wink_pair(c, x, y, s):
    (_eye_dot if x < 0.5 * s else _eye_happy)(c, x, y, s)


def _mouth_smirk(c, x, y, s):
    c.set_line_width(0.04 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x - 0.1 * s, y + 0.05 * s); c.curve_to(x, y + 0.07 * s, x + 0.08 * s, y + 0.05 * s, x + 0.13 * s, y - 0.03 * s)
    c.set_source_rgb(*INK); c.stroke()


def _mouth_wavy(c, x, y, s):
    c.set_line_width(0.04 * s); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(x - 0.14 * s, y + 0.05 * s)
    for k in range(1, 8): c.line_to(x - 0.14 * s + k * 0.04 * s, y + (0.02 if k % 2 else 0.08) * s)
    c.set_source_rgb(*INK); c.stroke()


def _mouth_talk(c, x, y, s):  # small open mouth for speech frames
    _mouth_open(c, x, y + 0.02 * s, s, w=0.2, h=0.17)


def _mouth_talk_small(c, x, y, s):  # open-mouth expressions close a bit while talking
    _mouth_open(c, x, y + 0.02 * s, s, w=0.26, h=0.12)


EXPRESSIONS = {
    #            eyes          brows tilt   mouth
    "laugh":    (_eye_happy,   None,        _mouth_open),
    "happy":    (_eye_dot,     0.0,         _mouth_smile),
    "grin":     (_eye_dot,     -0.02,       _mouth_grin),
    "shock":    (_eye_round,   0.03,        _mouth_o),
    "sad":      (_eye_dot,     0.035,       _mouth_sad),
    "angry":    (_eye_dot,     -0.04,       _mouth_flat),
    "squeeze":  (_eye_x,       None,        _mouth_open),
    "calm":     (_eye_closed,  None,        _mouth_smile),
    "neutral":  (_eye_dot,     0.0,         _mouth_flat),
    "smug":     (_eye_smug,    -0.015,      _mouth_smirk),
    "cry":      (_eye_cry,     0.04,        _mouth_sad),
    "scared":   (_eye_round,   0.045,       _mouth_wavy),
    "wink":     (_eye_wink_pair, None,      _mouth_grin),
}
NO_BLINK = ("laugh", "squeeze", "calm", "cry", "wink")          # eyes already closed
OPEN_MOUTH = ("laugh", "squeeze", "shock")


GAZE_EYES = (_eye_dot, _eye_round, _eye_smug)                    # eyes that can glance sideways (lookl / lookr)
GAZE_DX = 0.085


def _gaze(eyes, d):
    def g(c, x, y, s):
        if eyes is _eye_round:            # white stays, the pupil slides to the edge
            c.arc(x, y, 0.1 * s, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill_preserve()
            c.set_line_width(0.03 * s); c.set_source_rgb(*INK); c.stroke()
            c.arc(x + d * 0.045 * s, y, 0.042 * s, 0, 2 * math.pi); c.set_source_rgb(*INK); c.fill()
            return
        c.save(); c.translate(x + d * GAZE_DX * s, y); c.scale(0.86, 1.0)    # slide + slight squash = side-eye
        eyes(c, 0, 0, s); c.restore()
    return g


def can_glance(expr):
    return EXPRESSIONS.get(expr, EXPRESSIONS["happy"])[0] in GAZE_EYES


def face_variant(name, size=512):
    """'happy' | 'happy_blink' | 'happy_talk' | 'happy_lookl' | 'happy_lookr_talk' -> face surface."""
    expr, *vs = name.split("_")
    if expr not in EXPRESSIONS: expr = "happy"
    eyes, brow, mouth = EXPRESSIONS[expr]
    if "blink" in vs and expr not in NO_BLINK: eyes = _eye_blink
    elif eyes in GAZE_EYES and ("lookl" in vs or "lookr" in vs): eyes = _gaze(eyes, -1 if "lookl" in vs else 1)
    if "talk" in vs: mouth = _mouth_talk_small if expr in OPEN_MOUTH else (_mouth_o if expr in ("sad", "cry", "angry", "scared", "neutral") else _mouth_talk)
    return face(expr, size, parts=(eyes, brow, mouth))


def face(expr, size=512, blush=True, parts=None):
    """Transparent PNG with the face drawn on it (applied as a decal on the head's front)."""
    s, c = _surface(size, size)
    eyes, brow, mouth = parts or EXPRESSIONS[expr]
    ey = 0.42 * size
    for ex in (0.33 * size, 0.67 * size):
        eyes(c, ex, ey, size)
        if brow is not None:
            _brow(c, ex, ey - 0.19 * size, size, brow if ex < 0.5 * size else -brow)
    if blush:
        for bx in (0.2 * size, 0.8 * size):
            c.save(); c.translate(bx, 0.6 * size); c.scale(1.6, 1)
            c.arc(0, 0, 0.05 * size, 0, 2 * math.pi); c.restore()
            c.set_source_rgba(1, 0.45, 0.45, 0.35); c.fill()
    mouth(c, 0.5 * size, 0.62 * size, size)
    return s


# ---------------------------------------------------------------- clothing patterns (tileable)
def pattern(kind, base, accent, size=512, seed=0):
    rnd = random.Random(seed)
    s, c = _surface(size, size)
    c.set_source_rgb(*_hex(base)); c.paint()
    a = _hex(accent)
    if kind == "stripes":
        for i in range(0, size, size // 4):
            c.rectangle(0, i, size, size // 8); c.set_source_rgb(*a); c.fill()
    elif kind == "stars":
        for _ in range(14):
            x, y, r = rnd.uniform(0, size), rnd.uniform(0, size), rnd.uniform(0.025, 0.05) * size
            for dx in (-size, 0, size):
                for dy in (-size, 0, size):
                    c.save(); c.translate(x + dx, y + dy); c.rotate(rnd.uniform(0, 1))
                    for k in range(10):
                        rr = r if k % 2 == 0 else r * 0.45; ang = k * math.pi / 5 - math.pi / 2
                        (c.move_to if k == 0 else c.line_to)(rr * math.cos(ang), rr * math.sin(ang))
                    c.close_path(); c.restore()
            c.set_source_rgb(*a); c.fill()
    elif kind == "dots":
        step = size // 4
        for y in range(0, size, step):
            for x in range(0, size, step):
                off = step // 2 if (y // step) % 2 else 0
                c.arc(x + off, y + step / 2, step * 0.16, 0, 2 * math.pi); c.set_source_rgb(*a); c.fill()
    elif kind == "knit":  # festive sweater: zigzag bands + snowflake crosses
        band = size // 4
        for y0 in (0, size // 2):
            c.rectangle(0, y0, size, band // 3); c.set_source_rgb(*a); c.fill()
            c.set_line_width(size * 0.02)
            c.move_to(0, y0 + band * 0.75)
            for x in range(0, size + 1, size // 8):
                c.line_to(x, y0 + (band * 0.55 if (x // (size // 8)) % 2 else band * 0.95))
            c.set_source_rgb(1, 1, 1); c.stroke()
        for (x, y) in ((size * 0.25, size * 0.38), (size * 0.75, size * 0.88)):
            c.set_line_width(size * 0.018)
            for ang in range(0, 180, 45):
                r = size * 0.06; t = math.radians(ang)
                c.move_to(x - r * math.cos(t), y - r * math.sin(t)); c.line_to(x + r * math.cos(t), y + r * math.sin(t))
            c.set_source_rgb(1, 1, 1); c.stroke()
    elif kind == "checker":
        st = size // 4
        for y in range(0, size, st):
            for x in range(0, size, st):
                if (x // st + y // st) % 2:
                    c.rectangle(x, y, st, st); c.set_source_rgb(*a); c.fill()
    # subtle fabric noise
    for _ in range(1400):
        x, y = rnd.uniform(0, size), rnd.uniform(0, size)
        c.rectangle(x, y, 2, 2); c.set_source_rgba(0, 0, 0, 0.05); c.fill()
    return s


def chest_logo(text, color="#FFD43B", size=512):
    """Transparent decal with a short text + cube emblem for the torso front."""
    s, c = _surface(size, size)
    c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size * 0.13)
    xb, yb, tw, th, xa, ya = c.text_extents(text)
    c.move_to(size / 2 - tw / 2 - xb, size * 0.62)
    c.set_source_rgb(*_hex(color)); c.show_text(text)
    # little cube emblem
    cx, cy, r = size / 2, size * 0.33, size * 0.1
    top = [(cx, cy - r), (cx + r, cy - r / 2), (cx, cy), (cx - r, cy - r / 2)]
    left = [(cx - r, cy - r / 2), (cx, cy), (cx, cy + r), (cx - r, cy + r / 2)]
    right = [(cx + r, cy - r / 2), (cx, cy), (cx, cy + r), (cx + r, cy + r / 2)]
    for poly, sh in ((top, 1.0), (left, 0.8), (right, 0.62)):
        c.move_to(*poly[0]); [c.line_to(*p) for p in poly[1:]]; c.close_path()
        r_, g_, b_ = _hex(color); c.set_source_rgb(r_ * sh, g_ * sh, b_ * sh); c.fill()
    return s


def save(surface, name):
    """Write the PNG atomically (several render processes may share the texture folder)."""
    os.makedirs(OUT, exist_ok=True)
    p = os.path.abspath(os.path.join(OUT, name + ".png"))
    tmp = f"{p}.{os.getpid()}.tmp"
    surface.write_to_png(tmp); os.replace(tmp, p)
    return p


if __name__ == "__main__":
    for e in EXPRESSIONS:
        save(face(e), "face_" + e)
    for k in ("stripes", "stars", "dots", "knit", "checker"):
        save(pattern(k, "#2F5BD3", "#FFD43B"), "pat_" + k)
    save(chest_logo("cubeville"), "logo_cubeville")
    print("ok")
