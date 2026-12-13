"""Procedural animation library for Cubeville rigs.

Every action keys the full pose every 2 frames between f0 and f1, so actions never leak into each other.
Rotation conventions (rig faces -Y):
  arm rot.x  negative = raise forward, positive = swing back
  arm rot.y  left arm +, right arm -  = raise sideways (outward)
  neck rot.x positive = nod down; rot.z = turn head
  hips rot.x positive = lean forward
"""
import math, random

LIMBS = ("armL", "armR", "legL", "legR", "neck")
HIPS_Z = 1.6


def _pose(rig, f, hips_z=HIPS_Z, hips_rx=0.0, hips_ry=0.0, armL=(0, 0, 0), armR=(0, 0, 0), legL=(0, 0, 0), legR=(0, 0, 0),
          neck=(0, 0, 0), root=None, root_rz=None, root_rx=None):
    rig["hips"].location = (0, 0, hips_z)
    rig["hips"].rotation_euler = (hips_rx, hips_ry, 0)
    rig["armL"].rotation_euler = armL; rig["armR"].rotation_euler = armR
    rig["legL"].rotation_euler = legL; rig["legR"].rotation_euler = legR
    rig["neck"].rotation_euler = neck
    for k in LIMBS:
        rig[k].keyframe_insert("rotation_euler", frame=f)
    rig["hips"].keyframe_insert("location", frame=f); rig["hips"].keyframe_insert("rotation_euler", frame=f)
    if root is not None:
        rig["root"].location = root; rig["root"].keyframe_insert("location", frame=f)
    if root_rz is not None or root_rx is not None:
        r = rig["root"].rotation_euler
        rig["root"].rotation_euler = (root_rx if root_rx is not None else r.x, r.y, root_rz if root_rz is not None else r.z)
        rig["root"].keyframe_insert("rotation_euler", frame=f)


def _frames(f0, f1, step=2):
    fs = list(range(f0, f1 + 1, step))
    if fs[-1] != f1: fs.append(f1)
    return fs


def _t(f, fps):  # seconds
    return f / fps


# ---------------------------------------------------------------- actions

def idle(rig, f0, f1, fps=24, phase=0.0, **_):
    for f in _frames(f0, f1, 3):
        t = _t(f, fps) + phase
        b = math.sin(t * 2.4) * 0.03
        _pose(rig, f, hips_z=HIPS_Z + b, armL=(0.05 + b, 0.06, 0), armR=(0.05 - b, -0.06, 0),
              neck=(math.sin(t * 0.9) * 0.05, 0, math.sin(t * 0.6) * 0.15))


def talk(rig, f0, f1, fps=24, phase=0.0, **_):
    rnd = random.Random(int(phase * 1000))
    for f in _frames(f0, f1, 3):
        t = _t(f, fps) + phase
        g = math.sin(t * 5.0)
        _pose(rig, f, hips_z=HIPS_Z + abs(g) * 0.04, armL=(-0.5 - 0.35 * g, 0.25, 0), armR=(-0.4 + 0.3 * math.sin(t * 4.3), -0.3, 0),
              neck=(0.06 * math.sin(t * 7), 0, 0.12 * math.sin(t * 1.7)))


def walk(rig, f0, f1, fps=24, phase=0.0, start=None, end=None, speed=1.0, **_):
    root = rig["root"]
    sx, sy = start if start else (root.location.x, root.location.y)
    ex, ey = end if end else (sx, sy - 3)
    z = root.location.z
    yaw = math.atan2(ex - sx, -(ey - sy)) if (ex, ey) != (sx, sy) else root.rotation_euler.z
    for f in _frames(f0, f1):
        t = (f - f0) / max(1, f1 - f0)
        ph = (_t(f - f0, fps) * 2.3 * speed + phase) * math.pi
        a = math.sin(ph) * 0.62 * speed ** 0.5
        _pose(rig, f, hips_z=HIPS_Z + abs(math.cos(ph)) * 0.13, hips_rx=0.05 * speed,
              armL=(-a * 0.9, 0.05, 0), armR=(a * 0.9, -0.05, 0), legL=(a, 0, 0), legR=(-a, 0, 0),
              neck=(0, 0, 0), root=(sx + (ex - sx) * t, sy + (ey - sy) * t, z), root_rz=yaw)


def run(rig, f0, f1, fps=24, phase=0.0, start=None, end=None, **_):
    root = rig["root"]
    sx, sy = start if start else (root.location.x, root.location.y)
    ex, ey = end if end else (sx, sy - 6)
    z = root.location.z
    yaw = math.atan2(ex - sx, -(ey - sy)) if (ex, ey) != (sx, sy) else root.rotation_euler.z
    for f in _frames(f0, f1):
        t = (f - f0) / max(1, f1 - f0)
        ph = (_t(f - f0, fps) * 4.2 + phase) * math.pi
        a = math.sin(ph) * 1.0
        _pose(rig, f, hips_z=HIPS_Z + abs(math.cos(ph)) * 0.35, hips_rx=0.22,
              armL=(-a * 1.1 - 0.2, 0.1, 0), armR=(a * 1.1 - 0.2, -0.1, 0), legL=(a * 0.9, 0, 0), legR=(-a * 0.9, 0, 0),
              neck=(-0.15, 0, 0), root=(sx + (ex - sx) * t, sy + (ey - sy) * t, z), root_rz=yaw)


def jump(rig, f0, f1, fps=24, phase=0.0, **_):
    base = tuple(rig["root"].location)
    period = int(fps * 0.75)
    for f in _frames(f0, f1):
        p = ((f - f0) % period) / period
        h = max(0.0, math.sin(p * math.pi * 1.25 - 0.25 * math.pi)) * 1.6
        crouch = 0.35 if p < 0.15 else 0.0
        up = 2.4 if h > 0.2 else 0.5
        _pose(rig, f, hips_z=HIPS_Z - crouch, armL=(-0.3, up, 0), armR=(-0.3, -up, 0),
              legL=(-0.3 if h > 0.2 else 0, 0, 0), legR=(0.3 if h > 0.2 else 0, 0, 0),
              root=(base[0], base[1], base[2] + h))


def cheer(rig, f0, f1, fps=24, phase=0.0, **_):
    base = tuple(rig["root"].location)
    for f in _frames(f0, f1):
        t = _t(f, fps) * 2.6 + phase
        b = abs(math.sin(t * math.pi))
        _pose(rig, f, hips_z=HIPS_Z + b * 0.25, armL=(-0.35, 2.55 - 0.25 * b, 0), armR=(-0.35, -2.55 + 0.25 * b, 0),
              neck=(-0.2, 0, 0), root=(base[0], base[1], base[2] + b * 0.35))


def dance(rig, f0, f1, fps=24, phase=0.0, **_):
    for f in _frames(f0, f1):
        t = _t(f, fps) * 2.0 + phase
        s = math.sin(t * math.pi); c = math.cos(t * math.pi)
        _pose(rig, f, hips_z=HIPS_Z + abs(s) * 0.18, hips_ry=s * 0.18,
              armL=(-1.6 - 0.9 * s, 0.6, 0), armR=(-1.6 + 0.9 * s, -0.6, 0),
              legL=(0.35 * max(0, s), 0, 0), legR=(0.35 * max(0, -s), 0, 0), neck=(0.12 * c, 0.15 * s, 0))


def huss(rig, f0, f1, fps=24, phase=0.0, **_):
    """Heavy grind breathing: hunched, shoulders heave on each 'huss'."""
    beat = fps * 0.42
    for f in _frames(f0, f1, 1):
        p = ((f - f0) % beat) / beat
        h = math.exp(-((p - 0.18) ** 2) / 0.01)
        _pose(rig, f, hips_z=HIPS_Z - 0.08 + h * 0.18, hips_rx=0.32 - h * 0.12,
              armL=(-0.25 - h * 0.25, 0.12, 0), armR=(-0.25 - h * 0.25, -0.12, 0),
              legL=(-0.05, 0, 0), legR=(0.05, 0, 0), neck=(-0.25 + h * 0.2, 0, 0))


def lift(rig, f0, f1, fps=24, phase=0.0, **_):
    """Overhead press reps (gym)."""
    period = fps * 1.1
    for f in _frames(f0, f1):
        p = 0.5 - 0.5 * math.cos(((f - f0) / period) * 2 * math.pi + phase)
        _pose(rig, f, hips_z=HIPS_Z - 0.1 * (1 - p), armL=(-1.8 - 1.2 * p, 0.55 - 0.3 * p, 0), armR=(-1.8 - 1.2 * p, -0.55 + 0.3 * p, 0),
              neck=(-0.15, 0, 0))


def point(rig, f0, f1, fps=24, phase=0.0, **_):
    for f in _frames(f0, f1, 3):
        t = _t(f, fps) + phase
        _pose(rig, f, hips_z=HIPS_Z + math.sin(t * 3) * 0.02, armR=(-1.55 + 0.05 * math.sin(t * 6), -0.05, 0),
              armL=(0.05, 0.08, 0), neck=(-0.05, 0, 0))


def clap(rig, f0, f1, fps=24, phase=0.0, **_):
    for f in _frames(f0, f1, 1):
        t = _t(f, fps) * 3.2 + phase
        o = abs(math.sin(t * math.pi))
        _pose(rig, f, hips_z=HIPS_Z + o * 0.05, armL=(-1.2, -0.25 + 0.5 * o, 0), armR=(-1.2, 0.25 - 0.5 * o, 0), neck=(-0.08, 0, 0))


def shrug(rig, f0, f1, fps=24, phase=0.0, **_):
    for f in _frames(f0, f1):
        p = min(1.0, (f - f0) / (fps * 0.3))
        _pose(rig, f, hips_z=HIPS_Z + 0.08 * p, armL=(-0.6 * p, 0.6 * p, 0), armR=(-0.6 * p, -0.6 * p, 0), neck=(0, 0.25 * p, 0))


def facepalm(rig, f0, f1, fps=24, phase=0.0, **_):
    for f in _frames(f0, f1):
        p = min(1.0, (f - f0) / (fps * 0.35))
        _pose(rig, f, hips_rx=0.1 * p, armR=(-2.35 * p, -0.45 * p, 0), armL=(0.05, 0.05, 0), neck=(0.35 * p, 0, 0.1 * math.sin(_t(f, fps) * 5) * p))


def shock(rig, f0, f1, fps=24, phase=0.0, **_):
    base = tuple(rig["root"].location)
    for f in _frames(f0, f1):
        p = min(1.0, (f - f0) / (fps * 0.2))
        sh = 0.04 * math.sin(_t(f, fps) * 40)
        _pose(rig, f, hips_z=HIPS_Z + 0.1 * p, hips_rx=-0.12 * p, armL=(-0.9 * p, 0.9 * p, 0), armR=(-0.9 * p, -0.9 * p, 0),
              neck=(-0.15 * p, 0, sh), root=(base[0], base[1] + 0.4 * p, base[2]))


def sit(rig, f0, f1, fps=24, phase=0.0, seat_h=1.35, **_):
    """Seated idle (chair seat height in world units)."""
    for f in _frames(f0, f1, 3):
        t = _t(f, fps) + phase
        _pose(rig, f, hips_z=seat_h + 0.25, legL=(-1.5, 0, 0), legR=(-1.5, 0, 0),
              armL=(-0.9, 0.05, 0), armR=(-0.9 + 0.05 * math.sin(t * 2), -0.05, 0), neck=(0.05 * math.sin(t), 0, 0.1 * math.sin(t * 0.7)))


def study(rig, f0, f1, fps=24, phase=0.0, seat_h=1.35, **_):
    for f in _frames(f0, f1, 2):
        t = _t(f, fps) + phase
        _pose(rig, f, hips_z=seat_h + 0.25, hips_rx=0.25, legL=(-1.5, 0, 0), legR=(-1.5, 0, 0),
              armL=(-1.3, 0.1, 0), armR=(-1.25 + 0.08 * math.sin(t * 14), -0.1, 0), neck=(0.45, 0, 0.05 * math.sin(t * 2)))


def sleep(rig, f0, f1, fps=24, phase=0.0, bed=None, **_):
    """Lying on the back (on a bed if given)."""
    bx, by, bz = bed if bed else (rig["root"].location.x, rig["root"].location.y, 0.3)
    for f in _frames(f0, f1, 3):
        t = _t(f, fps) + phase
        b = math.sin(t * 1.8) * 0.04
        _pose(rig, f, hips_z=HIPS_Z + b, root=(bx, by + 1.2, bz + 0.7), root_rx=-math.pi / 2, root_rz=math.pi,
              armL=(0, 0.1, 0), armR=(0, -0.1, 0), neck=(0, 0, 0.1 * math.sin(t * 0.5)))


def fall(rig, f0, f1, fps=24, phase=0.0, **_):
    base = tuple(rig["root"].location)
    for f in _frames(f0, f1):
        p = min(1.0, (f - f0) / (fps * 0.5)); e = p * p
        _pose(rig, f, armL=(-2.5 * e, 0.6 * e, 0), armR=(-2.5 * e, -0.6 * e, 0), legL=(-0.5 * e, 0, 0),
              root=(base[0], base[1] + 1.8 * e, base[2] + 0.4 * e), root_rx=-1.45 * e)


def spin(rig, f0, f1, fps=24, phase=0.0, **_):
    rz0 = rig["root"].rotation_euler.z
    for f in _frames(f0, f1):
        p = (f - f0) / max(1, f1 - f0)
        _pose(rig, f, hips_z=HIPS_Z + 0.15 * math.sin(p * math.pi), armL=(-1.4, 1.2, 0), armR=(-1.4, -1.2, 0),
              root_rz=rz0 + p * 2 * math.pi)


def wave(rig, f0, f1, fps=24, phase=0.0, **_):
    for f in _frames(f0, f1, 2):
        t = _t(f, fps) * 3 + phase
        _pose(rig, f, hips_z=HIPS_Z + 0.02 * math.sin(t * 2), armR=(-2.7, -0.3 + 0.35 * math.sin(t * math.pi), 0),
              armL=(0.05, 0.05, 0), neck=(0, 0, 0.1))


def stare(rig, f0, f1, fps=24, phase=0.0, **_):
    """Frozen, slightly leaning in - for crowds watching the hero."""
    for f in _frames(f0, f1, 4):
        _pose(rig, f, hips_rx=0.06, armL=(0.02, 0.04, 0), armR=(0.02, -0.04, 0), neck=(-0.05, 0, 0))


def laugh(rig, f0, f1, fps=24, phase=0.0, **_):
    for f in _frames(f0, f1, 1):
        t = _t(f, fps) * 6 + phase
        s = abs(math.sin(t * math.pi))
        _pose(rig, f, hips_z=HIPS_Z + s * 0.06, hips_rx=-0.1 + 0.25 * s, armL=(-0.6, 0.1, 0), armR=(-0.7, -0.1, 0), neck=(-0.25 + 0.2 * s, 0, 0))


def phone(rig, f0, f1, fps=24, phase=0.0, **_):
    """Scrolling a phone held in the right hand."""
    for f in _frames(f0, f1, 2):
        t = _t(f, fps) + phase
        _pose(rig, f, armR=(-1.45, 0.35, 0), armL=(-1.0, -0.2 + 0.05 * math.sin(t * 9), 0), neck=(0.4, 0, 0))


ACTIONS = {
    "idle": idle, "talk": talk, "walk": walk, "run": run, "jump": jump, "cheer": cheer, "dance": dance,
    "huss": huss, "lift": lift, "point": point, "clap": clap, "shrug": shrug, "facepalm": facepalm, "shock": shock,
    "sit": sit, "study": study, "sleep": sleep, "fall": fall, "spin": spin, "wave": wave, "stare": stare,
    "laugh": laugh, "phone": phone,
}
