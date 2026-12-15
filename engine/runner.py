"""Endless-runner gameplay clip (original game, Cubeville look) for the bottom half of split-screen videos.

A blocky kid runs down a 3-lane railway, dodging parked trains, jumping low barriers, rolling under high ones and
collecting coins. Everything is planned from the seed, so any frame range can be rendered by any job (shards).

Usage:  python runner.py OUT_DIR --seed N --seconds 90 [--frames A-B] [--preview] [--still]
"""
import sys, os, math, random, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from build import setup_scene, character, Batch, mat, emissive, cyl
import kit as K
import actions as AC
from director import render_settings

FPS = 30
SPEED = 17.0                    # units / s (a character is ~4.7 units tall)
LANES = (-3.4, 0.0, 3.4)
TRAIN_COLS = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#FF8C3A", "#3FB6A8"]
WALLS = ["#F4E3C1", "#CFE8F7", "#F7D6E0", "#D9F2D0", "#FFE7A8", "#E5D9F7", "#FFD9B8"]
GRAFFITI = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#F4A7C0", "#FF8C3A", "#2E2E3A"]


# ---------------------------------------------------------------- plan (pure python, deterministic)
def plan(seed, seconds):
    rnd = random.Random(seed)
    L = SPEED * seconds + 80
    lane = 1; y = 45.0
    trains, barriers, coins, moves, actions = [], [], [], [], []     # moves: (y0, y1, lane_from, lane_to); actions: (y0, y1, kind)
    while y < L - 30:
        r = rnd.random()
        if r < 0.55:                                   # trains on 1-2 lanes, at least one lane free
            n = 1 if rnd.random() < 0.45 else 2
            blocked = set(rnd.sample(range(3), n))
            if lane in blocked or rnd.random() < 0.25:   # dodge (sometimes the kid changes lane anyway, for variety)
                free = [k for k in range(3) if k not in blocked]
                target = min(free, key=lambda k: (abs(k - lane), rnd.random()))
                cur = lane; yy = y - 15.0
                while cur != target:
                    nxt = cur + (1 if target > cur else -1)
                    moves.append((yy, yy + 4.2, cur, nxt)); cur = nxt; yy += 5.5
                lane = target
            length = rnd.uniform(22, 42)
            for k in blocked:
                trains.append((k, y + rnd.uniform(0, 6), length, rnd.choice(TRAIN_COLS)))
            seg_end = y + length + 6
            for j in range(int((seg_end - y) / 3.2)):           # coin line alongside the train
                coins.append((lane, y + 2 + j * 3.2, 1.5))
            y = seg_end + rnd.uniform(14, 26)
        elif r < 0.85:                                 # barrier in the kid's lane: jump (low) or roll (high)
            kind = "low" if rnd.random() < 0.6 else "high"
            barriers.append((lane, y, kind))
            other = [k for k in range(3) if k != lane]
            if rnd.random() < 0.5: barriers.append((rnd.choice(other), y + rnd.uniform(-1, 1), rnd.choice(("low", "high"))))
            if kind == "low":
                actions.append((y - 6.5, y + 5.0, "jump"))
                for j in range(5): coins.append((lane, y - 4 + j * 2.0, 1.4 + 3.2 * math.sin(math.pi * (j + 0.5) / 5)))
            else:
                actions.append((y - 5.0, y + 5.0, "roll"))
                for j in range(4): coins.append((lane, y + 8 + j * 3.0, 1.4))
            y += rnd.uniform(24, 34)
        else:                                          # open stretch: coin snake + a lane change
            target = rnd.choice([k for k in range(3) if abs(k - lane) == 1])
            moves.append((y + 6, y + 10.2, lane, target))
            for j in range(10):
                yy = y + j * 3.0
                coins.append((lane if yy < y + 8 else target, yy, 1.4))
            lane = target; y += rnd.uniform(34, 44)
    return dict(L=L, trains=trains, barriers=barriers, coins=coins, moves=moves, actions=actions)


def lane_x(P, y):
    x = LANES[1]
    for y0, y1, a, b in P["moves"]:
        if y >= y1: x = LANES[b]
        elif y > y0:
            u = (y - y0) / (y1 - y0); u = u * u * (3 - 2 * u); return LANES[a] + (LANES[b] - LANES[a]) * u
        else: break
    return x


def act_at(P, y):
    for y0, y1, kind in P["actions"]:
        if y0 <= y <= y1: return kind, (y - y0) / (y1 - y0)
    return None, 0.0


# ---------------------------------------------------------------- scene
def build_world(P, seed):
    rnd = random.Random(seed * 7 + 1)
    B = Batch(); L = P["L"]; y0 = -40
    B.box((16, L - y0 + 60, 0.4), (0, (L + y0) / 2, -0.25), K.tex_mat("noise", "#8F8A84", "#7E7973", scale=2.5, rough=0.95), 0, solid=False)   # gravel bed
    for x in LANES:
        for s in (-0.78, 0.78):
            B.box((0.2, L - y0 + 60, 0.28), (x + s, (L + y0) / 2, 0.14), K.mat("#B9C0CC", rough=0.3, metal=0.8), 0.02, solid=False)
        y = y0
        while y < L + 20:
            B.box((2.4, 0.5, 0.14), (x, y, 0.02), "#7A5638", 0, solid=False); y += 1.5
    for side in (-1, 1):                               # concrete walls with graffiti panels, houses and towers behind
        B.box((0.6, L - y0 + 60, 3.2), (side * 7.6, (L + y0) / 2, 1.6), "#C9C4BC", 0.04, solid=False)
        y = y0
        while y < L + 20:
            w = rnd.uniform(4, 9)
            if rnd.random() < 0.6:
                c = rnd.choice(GRAFFITI)
                B.box((0.08, w, rnd.uniform(1.4, 2.6)), (side * 7.28, y + w / 2, 1.6), c, 0, solid=False)
                if rnd.random() < 0.5: B.box((0.09, w * 0.5, 0.5), (side * 7.25, y + w * 0.45, rnd.uniform(1.0, 2.4)), rnd.choice(GRAFFITI), 0, solid=False)
            y += w + rnd.uniform(0.5, 4)
        y = y0
        while y < L + 40:
            w = rnd.uniform(5.0, 6.5); h = rnd.choice((4.4, 5.2, 6.4, 7.6))
            K.house(B, (side * 17, y, 0), w=w, d=5, h=h, wall=rnd.choice(WALLS), roof=rnd.choice(K.PAL), rz=-side * math.pi / 2, rnd=rnd, s=1.8)
            y += w * 1.8 + rnd.uniform(1, 4)
        y = y0 + rnd.uniform(0, 30)
        while y < L + 120:
            K.tower(B, (side * rnd.uniform(40, 60), y, 0), w=rnd.uniform(10, 15), d=12, h=rnd.uniform(24, 48), wall=rnd.choice(("#C9D3E0", "#E3D5C3", "#BFD3C9")), rnd=rnd)
            y += rnd.uniform(28, 45)
    for k, ys, length, col in P["trains"]:             # parked commuter trains
        x = LANES[k]; yc = ys + length / 2
        B.box((2.9, length, 3.6), (x, yc, 2.25), col, 0.12)
        B.box((2.94, length - 0.4, 0.35), (x, yc, 2.9), "#FFFFFF", 0.02, solid=False)
        B.box((2.6, length - 0.6, 0.35), (x, yc, 4.18), shade(col, 0.75), 0.08, solid=False)
        n = int(length / 3.2)
        for i in range(n):
            wy = ys + 1.6 + i * (length - 3.2) / max(1, n - 1)
            for s in (-1, 1): B.box((0.06, 1.7, 1.0), (x + s * 1.46, wy, 2.35), "#26303F", 0, solid=False)
        B.box((2.4, 0.06, 1.2), (x, ys - 0.03, 2.6), "#26303F", 0, solid=False)                     # windscreen
        for s in (-0.85, 0.85): B.box((0.5, 0.07, 0.3), (x + s, ys - 0.04, 1.15), "#FFF2B0", 0, solid=False)  # lamps
        for wy in (ys + 3, ys + length - 3):
            for s in (-0.95, 0.95): B.cyl(0.42, 0.3, (x + s, wy, 0.42), "#2E2E3A", rot=(0, math.pi / 2, 0), n=12, solid=False)
    for k, y, kind in P["barriers"]:
        x = LANES[k]
        top = 1.35 if kind == "low" else 3.9
        for s in (-1.25, 1.25): B.box((0.22, 0.22, top), (x + s, y, top / 2), "#E9E9E9", 0.03)
        zb = 1.0 if kind == "low" else 3.3
        for i in range(5):
            B.box((0.56, 0.2, 0.6), (x - 1.12 + i * 0.56, y, zb), "#E8553A" if i % 2 == 0 else "#FFFFFF", 0.02, solid=False)
    B.flush("runner")


def shade(h, k):
    from build import shade as _s
    return _s(h, k)


def make_coins(P, frame_of_y):
    gold = mat("#FFC93C", rough=0.25, metal=0.85, emit=0.15)
    proto = None; out = []
    for i, (k, y, z) in enumerate(P["coins"]):
        o = cyl(f"coin{i}", 0.55, 0.16, (LANES[k], y, z), gold, n=20, rot=(0, math.pi / 2, 0))
        o.keyframe_insert("rotation_euler", frame=1)
        o.rotation_euler.z += math.radians(360 * 30)
        o.keyframe_insert("rotation_euler", frame=FPS * 300)
        for fc in _fcurves(o):
            for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        f = frame_of_y(y - 0.4)
        o.scale = (1, 1, 1); o.keyframe_insert("scale", frame=max(1, f - 1))
        o.scale = (0.01, 0.01, 0.01); o.location.z += 1.5; o.keyframe_insert("scale", frame=max(2, f + 3)); o.keyframe_insert("location", frame=max(2, f + 3))
        o.location.z -= 1.5; o.keyframe_insert("location", frame=max(1, f - 1))
        out.append(o)
    return out


def _fcurves(o):
    ad = o.animation_data
    if not ad or not ad.action: return []
    try: return list(ad.action.fcurves)
    except AttributeError:                     # Blender 5 layered actions
        fcs = []
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags: fcs.extend(bag.fcurves)
        return fcs


def build(seed, seconds, f_lo, f_hi):
    sc = setup_scene()
    P = plan(seed, seconds)
    K.outdoor_light(sc, ("day", "day", "sunset")[seed % 3])
    build_world(P, seed)
    nfr = int(seconds * FPS)
    y_of_f = lambda f: (f - 1) / FPS * SPEED
    frame_of_y = lambda y: int(round(y / SPEED * FPS)) + 1
    make_coins(P, frame_of_y)
    rnd = random.Random(seed)
    from director import SKINS, SHIRTS, PANTS, HAIRS
    rig = character("runner", (0, 0, 0.06), skin=rnd.choice(SKINS), shirt=rnd.choice(SHIRTS), pants=rnd.choice(PANTS),
                    hat=rnd.choice(SHIRTS), hat_style=rnd.choice(("cap", "beanie", "none")), hair=rnd.choice(HAIRS), expr="grin", variant=seed)
    a, b = max(1, f_lo - 2), min(nfr, f_hi + 2)
    t0 = (a - 1) / FPS
    AC.animate(rig, "run", a, b, fps=FPS, seed=seed, t0=t0, start=(0, y_of_f(a)), end=(0, y_of_f(b)))
    root = rig["root"]
    cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    cam_d.lens = 24; cam_d.clip_end = 900
    for f in range(a, b + 1):
        y = y_of_f(f); x = lane_x(P, y)
        kind, u = act_at(P, y)
        jz = 3.4 * 4 * u * (1 - u) if kind == "jump" else 0.0
        sq = 1.0 - 0.45 * math.sin(math.pi * min(1, u * 1.25)) if kind == "roll" else 1.0
        sc.frame_set(f)
        root.location = (x, y, 0.06 + jz); root.keyframe_insert("location", frame=f)
        root.scale = (1.0 + (1 - sq) * 0.3, 1.0, sq); root.keyframe_insert("scale", frame=f)
        lean = (lane_x(P, y + 1.0) - lane_x(P, y - 1.0)) * 0.12
        pitch = 0.55 * math.sin(math.pi * min(1, u * 1.25)) if kind == "roll" else (-0.12 * math.sin(math.pi * u) if kind == "jump" else 0.0)
        root.rotation_euler = (root.rotation_euler.x + pitch, -lean, root.rotation_euler.z); root.keyframe_insert("rotation_euler", frame=f)
        cx = x * 0.6
        cam.location = (cx, y - 11.5, 6.6 + 0.35 * jz)
        tgt = Vector((x * 0.75, y + 14, 2.2 + 0.2 * jz))
        cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
    render_settings(sc)
    sc.render.resolution_x, sc.render.resolution_y = 720, 640
    sc.cycles.samples = int(os.environ.get("CV_SAMPLES", 5))
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = f_lo, f_hi
    return sc, nfr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--seconds", type=float, default=90)
    ap.add_argument("--frames"); ap.add_argument("--preview", action="store_true"); ap.add_argument("--still", type=int)
    a = ap.parse_args()
    nfr = int(a.seconds * FPS)
    lo, hi = (1, nfr)
    if a.frames: lo, hi = map(int, a.frames.split("-"))
    if a.still: lo = hi = a.still
    sc, _ = build(a.seed, a.seconds, lo, hi)
    if a.preview: sc.render.resolution_x, sc.render.resolution_y = 360, 320; sc.cycles.samples = 3
    os.makedirs(a.out, exist_ok=True)
    sc.render.filepath = os.path.join(os.path.abspath(a.out), "f")
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 92
    if a.still:
        sc.frame_set(a.still); sc.render.filepath = os.path.join(os.path.abspath(a.out), f"still_{a.still:05d}.jpg")
        bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
