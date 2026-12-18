"""Cubeville set library (17 sets). Each builder fills a Batch with scenery, sets up lighting and returns anchors.

Conventions: the camera looks towards +Y, the hero stands near the origin facing -Y, the crowd is behind/around him.
Vertical 9:16 framing means only ~7 units of width are visible at the hero's depth, so sets are dressed in depth and
height (tall backdrops, hanging decoration, sky) rather than sideways.

Anchors:
  hero        (x, y, z) hero mark                     spots   explicit crowd positions, best first (tiered seating)
  zone        [(x0, x1, y0, y1, z)] areas the director packs bystanders into (sides of the hero first, never in front of him)
  seats       [(x, y, z, yaw, seat_h)] seated crowd   hero_seat  same tuple for the hero's own chair
  lanes       [(x0, y0, x1, y1)] obstacle-free travel corridors ending at the hero mark (walk / run)
  bounds      (x0, x1, y0, y1, z1) volume the camera must stay in (rooms)     indoor   bool
  wide        point a wide shot looks at              ambient   particles that fit the place
  audience_front  True when the crowd stands between camera and hero (stage)
"""
import math, random
from build import mat, tex_mat, shade, emissive
import kit as K
from kit import PAL, WOOD, WOOD_D, METAL, DARK


def _sky_dressing(B, rnd, time, hills=True, n_clouds=9):
    K.clouds(B, rnd, time, n=n_clouds)
    if time == "night": K.stars(B, rnd)
    K.sun_disc(B, time)
    if hills: K.hills(B, rnd)


def _amb(time, day=(), night=("fireflies",)):
    return list(night if time == "night" else tuple(day) + ("birds",))


# ================================================================ outdoor
def set_street(sc, B, time="day", seed=0, opts=None):
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    B.box((400, 400, 0.4), (0, 60, -0.2), tex_mat("noise", "#86CC74", "#79C168", scale=3), 0, solid=False)
    B.box((400, 8, 0.1), (0, 9.5, 0.0), tex_mat("noise", "#5D6168", "#565A61", scale=0.4, rough=0.8), 0, solid=False)          # road
    for x in range(-60, 61, 6):
        if abs(x) > 4: B.box((2.6, 0.3, 0.02), (x, 9.5, 0.055), "#F2F2F2", 0, solid=False)
    for k in range(7): B.box((0.6, 7.0, 0.02), (-2.7 + k * 0.9, 9.5, 0.056), "#FFFFFF", 0, solid=False)                          # zebra crossing
    pav = tex_mat("tiles", "#D6D1C8", "#CBC5BB", scale=1.5, c3="#B9B3A8")
    B.box((400, 5, 0.12), (0, 3.0, 0.0), pav, 0, solid=False); B.box((400, 4, 0.12), (0, 15.5, 0.0), pav, 0, solid=False)
    for y in (5.5, 13.5): B.box((400, 0.25, 0.14), (0, y, 0.02), "#A9A398", 0, solid=False)
    walls = ["#F4E3C1", "#CFE8F7", "#F7D6E0", "#D9F2D0", "#FFE7A8", "#E5D9F7", "#FFD9B8"]
    roofs = ["#C8553D", "#3A6FE8", "#8E5AC8", "#3BB273", "#E0912F", "#4A4E69"]
    HS = 2.1                                      # life-size houses (door ~5 units next to 4.7-unit people)
    x = -52.0; i = seed
    while x < 52:
        w = rnd.uniform(5.2, 7.0); h = rnd.choice((4.2, 4.8, 6.4, 7.4))
        K.house(B, (x + w * HS / 2, 24.2, 0), w=w, d=5.5, h=h, wall=walls[i % 7], roof=roofs[(i * 2 + 1) % 6], night=night and i % 2 == 0, rnd=rnd,
                shop=PAL[i % 6] if rnd.random() < 0.4 else None, s=HS)
        x += w * HS + rnd.uniform(1.2, 3.0); i += 1
    for k in range(5): K.tower(B, (-64 + k * 32 + rnd.uniform(-5, 5), 62 + rnd.uniform(0, 18), 0), w=rnd.uniform(11, 15), d=12, h=rnd.uniform(26, 44),
                               wall=("#C9D3E0", "#E3D5C3", "#BFD3C9")[k % 3], night=night, rnd=rnd)
    for k, tx in enumerate((-27, -19, -11.5, 11.5, 19, 27)):      # no tree in |x| < 10: room for passers-by
        K.tree(B, (tx + rnd.uniform(-1, 1), 16.4, 0), rnd.uniform(0.9, 1.2), rnd=rnd)
    for tx in (-13.5, -4.6, 4.6, 13.5): K.lamp_post(B, (tx, 13.75, 0), night=night, light=abs(tx) < 6)      # at the kerb
    K.traffic_light(B, (3.9, 13.75, 0), night)
    K.hydrant(B, (-5.4, 1.3, 0)); K.mailbox(B, (5.6, 4.7, 0), PAL[seed % 6]); K.trash_can(B, (8.6, 1.4, 0)); K.bench(B, (-9.5, 4.6, 0))
    K.car(B, (-10.5 - rnd.uniform(0, 4), 12.3, 0), PAL[(seed + 1) % 6], night=night); K.car(B, (11 + rnd.uniform(0, 5), 6.7, 0), PAL[(seed + 4) % 6], rz=math.pi, night=night)
    traffic = None
    if (opts or {}).get("traffic", True):      # cars drive along the middle of the road (the lane is reserved in the collision world)
        traffic = dict(y=9.5, x0=-48.0, x1=48.0, z=0.0, speed=9.0, dir=1 if seed % 2 else -1, colors=[PAL[(seed + 2) % 6], PAL[(seed + 5) % 6]], night=night)
        B.block(-60, 60, 8.3, 10.7, 0.0, 2.7, "traffic")
    K.fence(B, -40, -6.5, -1.2); K.fence(B, 6.5, 40, -1.2)
    for bx in (-12.5, -8.5, 8.5, 12.5, 16.5): K.bush(B, (bx, -2.6, 0), rnd.uniform(0.9, 1.3), flowers=PAL[int(bx) % 6])
    K.flowers(B, rnd, -14, -6, -6, -3.4, 14); K.flowers(B, rnd, 6, 14, -6, -3.4, 14); K.grass_tufts(B, rnd, -16, 16, -12, -2, 40)
    K.flowers(B, rnd, -4.5, 4.5, -9, 0.0, 26)
    for hx_, hw in ((-15, PAL[2]), (15, PAL[0])): K.house(B, (hx_ * 1.3, -24, 0), w=7, d=6, h=4.6, wall=walls[(seed + 3) % 7], roof=roofs[seed % 6], rz=math.pi, night=night, rnd=rnd, s=2.0)
    _sky_dressing(B, rnd, time)
    z = 0.06
    return dict(hero=(0, 2.8, z), zone=[(-11, 11, 3.2, 16.5, z)], lanes=[(0, 14.8, 0, 0.8)], wide=(0, 9, 2.5), ambient=_amb(time), traffic=traffic,
                strolls=[(16.2, -7.5, 7.5, 0.0)])      # passers-by on the far pavement, in front of the shops


def set_park(sc, B, time="day", seed=0, opts=None):
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    B.box((400, 400, 0.4), (0, 60, -0.2), tex_mat("noise", "#86CC74", "#74C063", scale=3), 0, solid=False)
    path = tex_mat("noise", "#E8D7B0", "#DEC99C", scale=0.5)
    B.box((5, 46, 0.06), (0, -14, 0.0), path, 0, solid=False); B.cyl(7.6, 0.06, (0, 16.5, 0.0), path, n=24, solid=False)
    B.cyl(4.0, 1.0, (0, 16.5, 0.5), "#B8B2A8", n=20, tag="fountain"); B.cyl(4.25, 0.22, (0, 16.5, 1.0), "#CFCAC2", n=20, solid=False)
    B.cyl(3.6, 0.1, (0, 16.5, 1.02), tex_mat("water", "#6FC3EA", "#9ADDF7", emit=0.25), n=20, solid=False)
    B.cyl(0.6, 2.6, (0, 16.5, 2.0), "#B8B2A8", n=10, solid=False); B.cyl(1.6, 0.25, (0, 16.5, 3.2), "#CFCAC2", n=14, solid=False)
    B.sphere(0.5, (0, 16.5, 3.8), tex_mat("water", "#9ADDF7", "#FFFFFF", emit=0.4), solid=False)
    for k in range(8):
        a = k * math.tau / 8; B.box((0.12, 0.12, 1.3), (1.2 * math.cos(a), 16.5 + 1.2 * math.sin(a), 2.5), mat("#BFEFFF", emit=0.6), 0.03, rot=(0.5 * math.sin(a), -0.5 * math.cos(a), 0), solid=False)
    kinds = ["round", "round", "pine", "round"]
    for k in range(22):
        a = k / 22 * math.tau; r = rnd.uniform(13, 30); tx, ty = math.cos(a) * r, 18 + math.sin(a) * r * 0.75
        if abs(tx) < 5.5 and ty < 12: continue
        K.tree(B, (tx, ty, 0), rnd.uniform(0.95, 1.5), kinds[k % 4], rnd=rnd)
    K.bench(B, (-4.6, 5.0, 0), rz=-math.pi / 2); K.bench(B, (4.6, 7.4, 0), rz=math.pi / 2)
    for lx, ly in ((-3.5, 9.6), (3.5, 2.0)): K.lamp_post(B, (lx, ly, 0), night=night)
    K.trash_can(B, (4.4, 4.2, 0), "#3A6FE8")
    for side in (-1, 1):
        K.flowers(B, rnd, side * 3.0 - 0.6, side * 3.0 + 0.6, -6, 1.0, 16); K.bush(B, (side * 7.5, 9.5, 0), 1.2, flowers="#F4A7C0"); K.bush(B, (side * 9.0, 2.0, 0), 1.0)
    B.cyl(4.2, 0.08, (-13, 9, 0.02), tex_mat("water", "#6FC3EA", "#8AD3F2", emit=0.15), n=18, solid=False); B.block(-17, -9, 5, 13, 0, 1, "pond")   # pond
    for k in range(4): K.rock(B, (-13 + 4.4 * math.cos(k * 1.7), 9 + 4.4 * math.sin(k * 1.7), 0), rnd.uniform(0.6, 1.0))
    # playground
    with B.at((12.5, 11.5, 0)):
        for sx in (-2.2, 2.2):
            B.box((0.2, 0.2, 4.6), (sx, 0, 2.3), "#E8553A", 0.03, rot=(0, 0, 0), tag="swing")
        B.box((4.8, 0.22, 0.22), (0, 0, 4.6), "#E8553A", 0.03, solid=False)
        for sx in (-1.0, 1.0):
            for dxx in (-0.35, 0.35): B.box((0.05, 0.05, 3.2), (sx + dxx, 0, 3.0), "#555B66", 0, solid=False)
            B.box((0.9, 0.5, 0.1), (sx, 0, 1.4), "#FFD43B", 0.03, solid=False)
        B.block(-2.6, 2.6, -1.2, 1.2, 0, 4.8, "swing")
    with B.at((13.5, 3.5, 0)):
        B.box((1.8, 1.8, 3.0), (0, 1.5, 1.5), "#3A6FE8", 0.07, tag="slide"); B.box((1.5, 5.0, 0.2), (0, -1.6, 1.6), "#FFD43B", 0.07, rot=(-0.55, 0, 0), tag="slide")
        B.block(-1.0, 1.0, -4.2, 2.5, 0, 3.2, "slide")
    B.box((3.4, 2.6, 0.05), (-8.5, 0.5, 0.03), tex_mat("checker", "#E8553A", "#FFFFFF", scale=0.45), 0, solid=False)        # picnic blanket
    K.crate(B, (-8.9, 0.8, 0.05), 0.7, fill="#E8553A", rnd=rnd)
    K.grass_tufts(B, rnd, -18, 18, -12, 12, 70); K.flowers(B, rnd, -17, -6, 1, 5, 10); K.flowers(B, rnd, 6, 12, -6, 0, 10)
    _sky_dressing(B, rnd, time)
    return dict(hero=(0, 0, 0.03), zone=[(-12, 12, 0.6, 12.0, 0.03)], lanes=[(0, 8.6, 0, -3.0)], wide=(0, 9, 2.5),
                ambient=_amb(time, day=("leaves",)), strolls=[(23.0, -16, 16, 0.03), (25.5, -16, 16, 0.03)])      # walkers behind the fountain


def set_bleachers(sc, B, time="sunset", seed=0, opts=None):
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    B.box((400, 400, 0.4), (0, 60, -0.2), tex_mat("checker", "#7EC66F", "#73BC64", scale=5.0), 0, solid=False)
    B.box((60, 5.0, 0.05), (0, -3.5, 0.0), tex_mat("noise", "#C96A4A", "#BF6142", scale=0.4), 0, solid=False)             # running track
    for k in range(4): B.box((60, 0.12, 0.02), (0, -5.6 + k * 1.4, 0.03), "#FFFFFF", 0, solid=False)
    B.box((60, 0.2, 0.02), (0, 2.2, 0.03), "#FFFFFF", 0, solid=False); B.cyl(3.0, 0.02, (0, -12, 0.02), "#FFFFFF", n=24, solid=False); B.cyl(2.8, 0.03, (0, -12, 0.02), "#7EC66F", n=24, solid=False)
    spots = []
    SD = 3.5                                              # step depth: a cheering person needs ~3.2 front-to-back
    for st in range(5):
        y = 6.65 + st * SD; top = 1.1 * (st + 1)
        B.box((38, SD, top), (0, y, top / 2), tex_mat("planks", "#B3AAA0", "#A79E93", scale=1.0), 0.03, tag="bleacher")
        B.box((38, 0.18, 0.16), (0, y - SD / 2, top + 0.02), PAL[(st + seed) % 6], 0.03, solid=False)
        for k in range(9):
            x = -15.2 + k * 4.4 + (2.2 if st % 2 else 0)
            if abs(x) < 17: spots.append((x + rnd.uniform(-0.15, 0.15), y - 0.05, top))
    spots.sort(key=lambda p: abs(p[0]) * 0.8 + p[1] * 0.9)
    yb = 4.9 + 5 * SD
    for sx in (-19.2, 19.2):
        B.box((0.3, 18.5, 0.3), (sx, 4.9 + 2.5 * SD, 6.9), METAL, 0.03, rot=(0.3, 0, 0), solid=False)
        for k in range(5): B.box((0.2, 0.2, 1.6 + k * 1.1), (sx, 5.4 + k * SD, (1.6 + k * 1.1) / 2 + 1.1 * k), METAL, 0, solid=False)
    B.box((38, 0.3, 3.4), (0, yb + 0.15, 7.2), "#8E95A3", 0.03, tag="bleacher")
    # scoreboard
    for sx in (-4.5, 4.5): B.box((0.5, 0.5, 15), (sx, 24.5, 7.5), DARK, 0.03, solid=False)
    B.box((12, 0.8, 5), (0, 24.5, 14.5), "#1E2233", 0.07, solid=False)
    for k, (dx, col) in enumerate(((-3.6, "#FFD43B"), (3.6, "#FF6B6B"))):
        B.box((2.4, 0.2, 2.6), (dx, 24.05, 14.3), mat(col, emit=3.0), 0.03, solid=False)
    B.box((1.0, 0.2, 0.3), (0, 24.05, 14.3), mat("#FFFFFF", emit=3), 0, solid=False); B.box((9, 0.2, 0.5), (0, 24.05, 16.3), mat("#6BC7FF", emit=2.5), 0, solid=False)
    # floodlight towers
    for sx in (-17.5, 17.5):
        B.box((0.6, 0.6, 20), (sx, 26.5, 10), METAL, 0.03, solid=False); B.box((5, 0.6, 2.6), (sx, 26.3, 20.5), DARK, 0.07, solid=False)
        for i in range(4):
            for j in range(2): B.box((0.9, 0.2, 0.9), (sx - 1.65 + i * 1.1, 25.9, 20.0 + j * 1.1), mat("#FFF5D6", emit=14 if time != "day" else 2), 0.03, solid=False)
        if time != "day": K.spot((sx, 24.5, 20), (sx * 0.2, 4, 0), "#FFF3DC", 75000, 1.1)
    K.bunting(B, -18, 0, 23.5, 12.2); K.bunting(B, 0, 18, 23.5, 12.2)
    for i, x in enumerate((-18.6, -17.4, 17.4, 18.6)): K.balloon(B, (x, 4.6, 5.6 + (i % 2) * 0.9), PAL[i], string=3.5)
    for sx in (-1, 1):
        B.box((0.25, 0.25, 4.4), (sx * 9, -11, 2.2), "#FFFFFF", 0.03, tag="goal")
    B.box((18, 0.25, 0.25), (0, -11, 4.4), "#FFFFFF", 0.03, solid=False)
    for k in range(6): K.tree(B, (-32 + k * 13 + rnd.uniform(-2, 2), 34 + rnd.uniform(0, 4), 0), rnd.uniform(1.3, 1.8), rnd=rnd)
    _sky_dressing(B, rnd, time)
    return dict(hero=(0, 0, 0.03), spots=spots, lanes=[(0, 3.0, 0, -9.0)], wide=(0, 9, 4.0), ambient=_amb(time, day=()), tiered=True)


def set_stage(sc, B, time="night", seed=0, opts=None):
    rnd = random.Random(seed); day = time == "day"
    if day: K.outdoor_light(sc, "day")
    else:
        K.world_sky(sc, "night", strength=0.5)
        K.sun_dir(K._light("SUN", "fill", energy=0.5, color=(0.6, 0.65, 1.0), angle=1.4), (0.3, 0.8, -0.5))
    B.box((400, 400, 0.4), (0, 60, -0.2), tex_mat("noise", "#2B2F45", "#33384F", scale=1.5) if not day else tex_mat("noise", "#86CC74", "#79C168", scale=3), 0, solid=False)
    B.box((22, 10, 1.2), (0, 6, 0.6), tex_mat("planks", "#5A4632", "#4D3B2A", scale=0.9), 0.03, tag="stage")
    B.box((22.2, 0.3, 0.3), (0, 0.95, 1.25), mat("#FFD43B", emit=2.5), 0.07, solid=False)
    B.box((22.4, 0.5, 1.2), (0, 0.8, 0.6), "#2A2140", 0.03, solid=False)
    for k in range(11): B.box((0.5, 0.1, 0.5), (-10 + k * 2, 0.52, 0.6), mat(PAL[k % 6], emit=2.0), 0.07, solid=False)
    # led wall + curtains + truss
    B.box((24, 0.6, 12), (0, 11.6, 6), "#14162B", 0, tag="wall")
    cols = ["#FF6BD6", "#6BC7FF", "#FFD43B", "#8E5AC8", "#3FB6A8"]
    for i in range(9):
        for j in range(4):
            if (i + j + seed) % 3 == 0: continue
            B.box((1.7, 0.12, 1.7), (-8 + i * 2, 11.25, 3.0 + j * 2.0), mat(cols[(i * 2 + j + seed) % 5], emit=1.4), 0.07, solid=False)
    B.box((9, 0.2, 2.0), (0, 11.15, 9.6), mat("#FFFFFF", emit=1.6), 0.07, solid=False)
    for k in range(5): B.cyl(0.55, 0.24, (-3 + k * 1.5, 11.0, 9.6), mat("#FFD43B", emit=3.0), r2=0.0, n=5, rot=(math.pi / 2, 0, 0), solid=False)
    cur = mat("#B3262E", rough=0.9)
    for sx in (-1, 1):
        for k in range(5): B.box((0.75, 0.9, 11), (sx * (9.6 + k * 0.62), 10.4 - k * 0.12, 6.7), cur if k % 2 else mat("#C8323C", rough=0.9), 0.26, tag="curtain")
    for k in range(16): B.box((1.6, 0.8, 1.6 + 0.4 * (k % 2)), (-12 + k * 1.6, 10.3, 11.4), cur if k % 2 else mat("#C8323C", rough=0.9), 0.26, solid=False)
    B.box((24, 0.5, 0.5), (0, 2.0, 11.6), METAL, 0.03, solid=False)
    for sx in (-11.5, 11.5): B.box((0.5, 0.5, 11.6), (sx, 2.0, 5.8), METAL, 0.03, tag="truss")
    for k, x in enumerate((-8, -4.8, -1.6, 1.6, 4.8, 8)):
        B.cyl(0.38, 0.9, (x, 2.0, 11.0), DARK, r2=0.5, rot=(0.5, 0, 0), solid=False)
        B.cyl(0.42, 0.06, (x, 2.2, 10.62), mat(cols[k % 5], emit=12), rot=(0.5, 0, 0), solid=False)
    for sx in (-1, 1):
        B.box((2.0, 1.8, 2.6), (sx * 9.2, 2.6, 2.5), "#1B1B22", 0.07, tag="speaker"); B.box((1.8, 1.6, 1.8), (sx * 9.2, 2.6, 4.7), "#1B1B22", 0.07, tag="speaker")
        for zz in (2.0, 3.0, 4.7): B.cyl(0.5, 0.1, (sx * 9.2, 1.68, zz), "#3A3A48", rot=(math.pi / 2, 0, 0), solid=False)
    for sx in (-6.5, 6.5): B.box((1.4, 0.9, 0.6), (sx, 2.0, 1.5), "#23232C", 0.07, rot=(0.4, 0, 0), tag="monitor")
    # barrier + side decoration on the floor
    for k in range(12): B.box((1.9, 0.14, 1.5), (-11 + k * 2, -0.3, 0.75), METAL, 0.03, solid=False)
    B.block(-12, 12, -0.45, -0.15, 0, 1.5, "barrier")
    for sx in (-14, 14):
        for k in range(3): K.balloon(B, (sx + k * 0.7, 0.5 - k, 6 + k * 0.8), PAL[(k + seed) % 6], string=5.5)
    if not day:
        for x, c in ((-5.5, "#FF6BD6"), (0, "#FFF1C1"), (5.5, "#6BC7FF")):
            K.spot((x, 0.5, 11), (x * 0.3, 5, 1.2), c, 5000, 0.75)
        l = K._light("AREA", "key", (1.5, -3.5, 8.5), energy=2600, color="#FFE8CC", size=7); K.aim(l, (0, 5, 3.5))
        l = K._light("AREA", "rim", (-5, 10.2, 9.5), energy=4500, color="#BBA8FF", size=4); K.aim(l, (0, 5, 3.5))
        l = K._light("AREA", "crowd", (0, 3.0, 9.0), energy=5000, color="#FFD9B8", size=14); K.aim(l, (0, -6, 2.5))
        K.stars(B, rnd, 40)
    else:
        _sky_dressing(B, rnd, "day")
    z = 0.0
    return dict(hero=(0, 5, 1.2), zone=[(-10.5, 10.5, -13.0, -2.4, 0.0)], lanes=[(0, 9.0, 0, 3.4)], wide=(0, 5, 4.0), audience_front=True, ambient=[])


def set_beach(sc, B, time="day", seed=0, opts=None):
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    B.box((400, 120, 0.4), (0, -42, -0.2), tex_mat("sand", "#F3DFA7", "#EBD398", scale=1.0, rough=0.95), 0, solid=False)
    B.box((400, 5, 0.1), (0, 19.5, -0.03), tex_mat("sand", "#DDC68C", "#D2BB80", scale=1.0), 0, solid=False)                 # wet sand
    sea = tex_mat("water", "#3FB6D9", "#63CBE8", scale=2.5, emit=0.12 if not night else 0.03)
    B.box((500, 300, 0.2), (0, 171, -0.05), sea, 0, solid=False); B.block(-200, 200, 21, 300, -1, 2, "sea")
    for k in range(3): B.box((500, 0.5, 0.06), (0, 21.5 + k * 3.2 + rnd.uniform(-0.3, 0.3), 0.07), mat("#FFFFFF", rough=0.3, emit=0.3), 0.03, solid=False)
    for (ux, uy, c) in ((-6.5, 7.5, "#E8553A"), (7.5, 10.5, "#3A6FE8"), (-12, 14, "#FFD43B")):
        K.umbrella(B, (ux, uy, 0), c)
        B.box((2.0, 4.0, 0.08), (ux + 2.0, uy - 0.4, 0.04), tex_mat("checker", PAL[int(ux) % 6], "#FFFFFF", scale=0.35), 0, solid=False)
        B.box((0.9, 0.5, 0.7), (ux - 1.4, uy + 0.6, 0.35), PAL[(int(uy) + 2) % 6], 0.07, tag="bag")
    for (px, py, s) in ((-11, 6, 1.2), (12, 4.5, 1.35), (-16, 12, 1.5), (17, 14, 1.25), (-19, 1, 1.1)): K.tree(B, (px, py, 0), s, "palm", rnd=rnd)
    with B.at((4.8, 4.2, 0)):   # sandcastle
        sand = mat("#E3C987", rough=0.95)
        B.box((2.4, 2.4, 0.8), (0, 0, 0.4), sand, 0.07, tag="castle")
        for sx in (-1, 1):
            for sy in (-1, 1): B.cyl(0.42, 1.5, (sx * 1.0, sy * 1.0, 0.75), sand, n=10, solid=False); B.cyl(0.5, 0.5, (sx * 1.0, sy * 1.0, 1.7), sand, r2=0.0, n=10, solid=False)
        B.box((0.9, 0.9, 1.0), (0, 0, 1.3), sand, 0.07, solid=False); B.box((0.05, 0.05, 0.9), (0, 0, 2.2), "#8A5A33", 0, solid=False); B.box((0.5, 0.04, 0.3), (0.27, 0, 2.5), "#E8553A", 0, solid=False)
    B.sphere(0.6, (-3.9, 5.4, 0.6), tex_mat("checker", "#E8553A", "#FFFFFF", scale=0.25), tag="ball")
    with B.at((13.5, 15.5, 0)):  # lifeguard tower
        for sx in (-1.2, 1.2):
            for sy in (-1.2, 1.2): B.box((0.25, 0.25, 4.0), (sx, sy, 2.0), "#FFFFFF", 0.03, solid=False)
        B.box((3.2, 3.2, 0.25), (0, 0, 4.0), "#FFFFFF", 0.03, solid=False); B.box((2.8, 2.6, 2.2), (0, 0.2, 5.2), "#E8553A", 0.07, solid=False)
        B.box((3.4, 3.4, 0.3), (0, 0, 6.5), "#FFFFFF", 0.07, solid=False); B.box((1.4, 0.1, 1.0), (0, -1.12, 5.3), mat("#BFE6F7", rough=0.1), 0, solid=False)
        B.block(-1.6, 1.6, -1.6, 1.6, 0, 6.6, "tower")
    for k, (sx, c) in enumerate(((-9.3, "#3FB6A8"), (-8.3, "#FF8C3A"))):
        B.box((0.9, 0.18, 4.4), (sx, 2.6 + k * 0.3, 2.1), c, 0.14, rot=(0.12, 0, 0), tag="board"); B.box((0.14, 0.2, 4.0), (sx, 2.55 + k * 0.3, 2.1), "#FFFFFF", 0, rot=(0.12, 0, 0), solid=False)
    B.box((1.4, 1.0, 0.9), (8.6, 2.2, 0.45), "#3A6FE8", 0.07, tag="cooler"); B.box((1.46, 1.06, 0.2), (8.6, 2.2, 0.95), "#FFFFFF", 0.07, solid=False)
    for k in range(10):
        x, y = rnd.uniform(-16, 16), rnd.uniform(-8, 14)
        if abs(x) < 2.5: continue
        (B.cyl(0.25, 0.08, (x, y, 0.05), rnd.choice(("#FF8C6B", "#F4A7C0", "#FFFFFF")), n=5, solid=False) if k % 2 else K.rock(B, (x, y, -0.1), 0.35, "#C9B88A"))
    with B.at((-30, 85, 0)):    # sailing boat
        B.box((9, 3, 1.6), (0, 0, 0.6), "#FFFFFF", 0.26, solid=False); B.box((0.3, 0.3, 11), (0, 0, 6), WOOD_D, 0, solid=False)
        B.cyl(5.5, 0.2, (2.0, 0, 6.5), "#E8553A", r2=0.0, n=3, rot=(math.pi / 2, 0, 0.52), solid=False)
    B.sphere(24, (70, 190, -8), mat("#6FBF67", rough=1.0), scale=(1.8, 1, 0.6), solid=False)
    for k in range(5): B.sphere(0.5, (-20 + k * 10, 34 + (k % 2) * 6, 0.25), "#E8553A", solid=False)
    K.clouds(B, rnd, time, n=10, y0=90, y1=200, z0=14, z1=55, spread=160)
    if night: K.stars(B, rnd)
    K.sun_disc(B, time)
    return dict(hero=(0, 0, 0.0), zone=[(-12, 12, 0.6, 17.0, 0.0)], lanes=[(0, 16.0, 0, -3.0)], wide=(0, 10, 2.5), ambient=_amb(time, day=()),
                strolls=[(18.9, -30, 30, 0.0)])      # people strolling along the wet sand


def set_snow(sc, B, time="day", seed=0, opts=None):
    """Christmas village square."""
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    B.box((400, 400, 0.4), (0, 60, -0.2), tex_mat("noise", "#F4F8FF", "#E6EEF8", scale=2.0, rough=0.9), 0, solid=False)
    B.box((5, 34, 0.05), (0, -6, 0.0), tex_mat("noise", "#D3E3F2", "#C6D8EA", scale=0.6), 0, solid=False); B.cyl(6.4, 0.05, (0, 16, 0.0), tex_mat("noise", "#D3E3F2", "#C6D8EA", scale=0.6), n=24, solid=False)
    # the big tree
    B.box((1.0, 1.0, 2.0), (0, 16, 1.0), WOOD_D, 0.07, tag="xmas")
    for i, (r, zz) in enumerate(((4.2, 3.2), (3.4, 5.6), (2.6, 7.8), (1.8, 9.8), (1.0, 11.5))):
        B.cyl(r, 3.0, (0, 16, zz), mat(("#2F8F5B", "#38A067")[i % 2], rough=0.9), r2=0.25, n=10, solid=False)
        B.cyl(r * 0.6, 0.7, (0, 16, zz + 1.25), mat("#FFFFFF", rough=1.0), r2=0.3, n=10, solid=False)
        for k in range(int(6 + r * 2)):
            a = k * math.tau / int(6 + r * 2) + i
            B.sphere(0.24, (math.cos(a) * r * 0.78, 16 + math.sin(a) * r * 0.78, zz - 0.9), mat(PAL[(k + i) % 6], rough=0.2, emit=4.0 if night else 0.8), solid=False, n=8)
    B.cyl(0.9, 0.3, (0, 16, 13.4), mat("#FFD43B", emit=8 if night else 2), r2=0.0, n=5, rot=(math.pi / 2, 0, 0), solid=False)
    B.block(-4.0, 4.0, 12.2, 19.8, 0, 12, "xmas")
    if night: K.point((0, 11.5, 5), "#FFD9A0", 2500, 1.5)
    for k in range(7): K.gift(B, (-3.4 + k * 1.15 + rnd.uniform(-0.2, 0.2), 11.4 + rnd.uniform(-0.5, 0.3), 0), rnd.uniform(0.7, 1.2), PAL[k % 6], ("#FFD43B", "#FFFFFF")[k % 2])
    walls = ["#C8553D", "#F4E3C1", "#7FA7D9", "#E5D9F7", "#D9B38C"]
    x = -46.0; i = seed
    while x < 46:
        w = rnd.uniform(5.5, 7.0)
        K.house(B, (x + w, 31, 0), w=w, d=5.5, h=rnd.choice((4.4, 5.2, 6.6)), wall=walls[i % 5], roof="#8A4B3A", night=True, rnd=rnd, snow=True, s=2.0)
        K.string_lights(B, x + 0.8, x + 2 * w - 0.8, 25.2, 8.4, n=12, night=True)
        x += 2 * w + rnd.uniform(1.2, 2.6); i += 1
    for (tx, ty, s) in ((-8, 9, 1.3), (8.5, 11, 1.4), (-13, 15, 1.6), (13.5, 17, 1.5), (-17, 6, 1.2), (17, 5, 1.3), (-10.5, 20, 1.3), (10, 21, 1.3), (-22, 13, 1.7), (22, 12, 1.6)):
        K.tree(B, (tx, ty, 0), s, "pine", rnd=rnd, snow=True)
    K.snowman(B, (-5.6, 5.6, 0)); K.snowman(B, (6.4, 3.2, 0))
    for lx, ly in ((-3.6, 8.6), (3.6, 1.0)):
        K.lamp_post(B, (lx, ly, 0), night=night); B.cyl(0.5, 0.16, (lx, ly - 0.2, 3.2), "#2F8F5B", rot=(math.pi / 2, 0, 0), n=12, solid=False); B.box((0.4, 0.1, 0.3), (lx, ly - 0.3, 2.8), "#E8553A", 0.07, solid=False)
    K.fence(B, -40, -6, -1.5, WOOD_D); K.fence(B, 6, 40, -1.5, WOOD_D)
    for k in range(16):
        px, py = rnd.uniform(-18, 18), rnd.uniform(-10, 12)
        if abs(px) < 3.4: continue
        B.sphere(rnd.uniform(0.7, 1.6), (px, py, -0.25), mat("#FFFFFF", rough=0.95), scale=(1.3, 1.1, 0.55), solid=False)
    with B.at((9.5, -0.5, 0), rz=0.4):   # sled
        B.box((1.2, 2.6, 0.14), (0, 0, 0.5), "#C8323C", 0.03, tag="sled")
        for sx in (-0.5, 0.5): B.box((0.1, 2.9, 0.1), (sx, 0, 0.12), WOOD_D, 0.03, solid=False); B.box((0.1, 0.1, 0.4), (sx, 0.8, 0.3), WOOD_D, 0, solid=False); B.box((0.1, 0.1, 0.4), (sx, -0.8, 0.3), WOOD_D, 0, solid=False)
    K.string_lights(B, -3.6, 3.6, 5.0, 6.4, n=14, sag=1.0, night=True)
    K.mountains(B, rnd); K.hills(B, rnd, ("#F4F8FF", "#E4EDF7"))
    K.clouds(B, rnd, time, n=8)
    if night: K.stars(B, rnd)
    K.sun_disc(B, time)
    return dict(hero=(0, 0, 0.03), zone=[(-12, 12, 0.6, 11.0, 0.03)], lanes=[(0, 9.6, 0, -3.0)], wide=(0, 10, 4.0), ambient=["snow"], festive=True,
                strolls=[(12.6, -15, -4.6, 0.0), (12.6, 4.6, 15, 0.0), (23.4, -16, 16, 0.0)])      # 17-dic: villagers strolling either side of the big tree / past the lit houses


def set_pool(sc, B, time="day", seed=0, opts=None):
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    B.box((400, 400, 0.4), (0, 60, -3.2), tex_mat("noise", "#86CC74", "#79C168", scale=3), 0, solid=False)   # below the pool basin
    for (sx, sy, cx, cy) in ((400, 160, 0, -93), (400, 160, 0, 113.5), (170, 47, -115, 10), (170, 47, 115, 10)):                # lawn around the deck
        B.box((sx, sy, 0.4), (cx, cy, -0.3), tex_mat("noise", "#86CC74", "#79C168", scale=3), 0, solid=False)
    deck = tex_mat("tiles", "#EFE6D3", "#E6DCC6", scale=1.6, c3="#CFC4AB")
    for (sx, sy, cx, cy) in ((60, 24.5, 0, -7.7), (60, 12, 0, 27.5), (21, 17, -19.5, 13), (21, 17, 19.5, 13)):
        B.box((sx, sy, 0.5), (cx, cy, -0.25), deck, 0, solid=False)
    water = tex_mat("water", "#1E9BE0", "#4FC3F5", scale=1.2, emit=1.0 if time != "day" else 0.45)
    B.box((18, 17, 0.1), (0, 13, -0.4), water, 0, solid=False); B.box((18, 17, 0.2), (0, 13, -2.4), tex_mat("tiles", "#7FD3F5", "#6FC8EE", scale=1.0), 0, solid=False)
    wall = tex_mat("tiles", "#9ADDF7", "#8AD3F2", scale=0.8, axis="y")
    B.box((18, 0.2, 2.2), (0, 4.6, -1.3), wall, 0, solid=False); B.box((18, 0.2, 2.2), (0, 21.4, -1.3), wall, 0, solid=False)
    for sx in (-9.1, 9.1): B.box((0.2, 17, 2.2), (sx, 13, -1.3), wall, 0, solid=False)
    for (sx, sy, cx, cy) in ((19, 0.5, 0, 4.4), (19, 0.5, 0, 21.6), (0.5, 17.5, -9.25, 13), (0.5, 17.5, 9.25, 13)):
        B.box((sx, sy, 0.12), (cx, cy, 0.05), "#FFFFFF", 0.03, solid=False)
    B.block(-9.3, 9.3, 4.3, 21.7, -3, 0.8, "water")
    for lx in (-3.0, 3.0):
        for k in range(22): B.cyl(0.14, 0.7, (lx, 5 + k * 0.76, -0.3), ("#E8553A", "#FFFFFF")[k % 2], rot=(math.pi / 2, 0, 0), n=8, solid=False)
    for k, (fx_, fy_, c) in enumerate(((-6, 9, "#F4A7C0"), (6.2, 16, "#FFD43B"), (5.5, 7.5, "#3BB273"))):
        B.sphere(0.9, (fx_, fy_, -0.25), mat(c, rough=0.3), scale=(1, 1, 0.38), solid=False); B.sphere(0.45, (fx_, fy_, -0.2), water, scale=(1, 1, 0.5), solid=False)
    with B.at((-6, 22.6, 0)):   # diving board
        B.box((1.6, 2.0, 1.2), (0, 0.6, 0.6), "#D9DCE3", 0.07, tag="dive"); B.box((1.2, 5.2, 0.16), (0, -1.6, 1.3), "#3A6FE8", 0.03, solid=False)
    with B.at((9.3, 8.5, 0)):
        for sy in (-0.4, 0.4): B.box((0.1, 0.1, 1.6), (0.3, sy, 0.5), METAL, 0, solid=False); B.box((0.8, 0.1, 0.1), (0, sy, 1.3), METAL, 0, solid=False)
    with B.at((12.5, 12.0, 0)):  # lifeguard chair
        for sx in (-0.9, 0.9):
            for sy in (-0.9, 0.9): B.box((0.2, 0.2, 4.2), (sx, sy, 2.1), "#FFFFFF", 0.03, solid=False)
        B.box((2.2, 2.2, 0.2), (0, 0, 4.2), "#FFFFFF", 0.03, solid=False); B.box((2.0, 0.2, 1.6), (0, 0.9, 5.0), "#E8553A", 0.07, solid=False)
        B.box((2.6, 2.6, 0.16), (0, 0, 6.4), "#E8553A", 0.07, solid=False); B.block(-1.2, 1.2, -1.2, 1.2, 0, 6.5, "chair")
    for k, sx in enumerate((-13.5, -10.9, 13.2, 15.8)):
        with B.at((sx, 1.5 + (k % 2) * 0.4, 0)):
            B.box((1.5, 4.0, 0.2), (0, 0, 0.7), "#FFFFFF", 0.07, tag="lounger"); B.box((1.5, 1.6, 0.2), (0, 2.2, 1.2), "#FFFFFF", 0.07, rot=(0.8, 0, 0), solid=False)
            B.box((1.3, 3.6, 0.1), (0, -0.1, 0.84), PAL[k % 6], 0.03, solid=False)
            for sy in (-1.6, 1.4): B.box((1.3, 0.15, 0.6), (0, sy, 0.3), METAL, 0, solid=False)
            B.block(-0.8, 0.8, -2.1, 3.0, 0, 1.6, "lounger")
    K.umbrella(B, (-12.2, 4.4, 0), "#3FB6A8"); K.umbrella(B, (14.5, 4.6, 0), "#FF8C3A")
    for k in range(30):  # hedge + fence
        B.box((2.1, 1.4, 2.6 + 0.3 * (k % 2)), (-30 + k * 2.05, 31, 1.3), mat(("#3F9E48", "#4CB050")[k % 2], rough=0.9), 0.26, solid=False)
    for (px, py, s) in ((-15, 24, 1.3), (15.5, 25, 1.4), (-22, 9, 1.2), (22.5, 10, 1.25), (-5, 28, 1.2), (6, 28.5, 1.3)): K.tree(B, (px, py, 0), s, "palm", rnd=rnd)
    for k in range(5):
        B.box((3.0, 2.6, 4.2), (-13 + k * 3.3, 27.5, 2.1), PAL[k % 6], 0.07, solid=False); B.box((3.2, 2.9, 0.4), (-13 + k * 3.3, 27.4, 4.4), "#FFFFFF", 0.07, solid=False)
        B.box((1.2, 0.1, 2.6), (-13 + k * 3.3, 26.18, 1.3), "#FFFFFF", 0.03, solid=False)
    B.sphere(0.6, (4.4, 1.6, 0.6), tex_mat("checker", "#FFD43B", "#3A6FE8", scale=0.25), tag="ball")
    if night:
        for sx in (-10.5, 10.5): K.lamp_post(B, (sx, 23, 0), night=True)
        K.point((0, 13, 1.5), "#7FD3F5", 3000, 3.0)
    _sky_dressing(B, rnd, time, n_clouds=8)
    return dict(hero=(0, -2.6, 0.0), zone=[(-14, 14, -2.2, 3.0, 0.0)],
                lanes=[(0, 3.2, 0, -10.0)], swim=[(0, 15.5, 0, 6.0)], water_z=-0.35, wide=(0, 11, 1.5), ambient=_amb(time, day=()),
                strolls=[(25.0, -13, 13, 0.0)])      # 17-dic: bathers walking along the far deck, between the pool and the cabanas


# ================================================================ indoor
def _hero_desk(B, x, y, opts, laptop=True, color=WOOD, chair_col="#FFD43B", night=False):
    """The hero's own desk + chair exist only in shots where he sits."""
    if (opts or {}).get("hero_sits"):
        K.desk(B, (x, y - 1.5, 0), color=color); K.chair(B, (x, y, 0), color=chair_col, tag="hero_seat")
        if laptop: K.laptop(B, (x, y - 1.6, 2.0), rz=math.pi, night=night)
        else:
            B.box((0.9, 1.2, 0.08), (x - 0.3, y - 1.5, 2.03), "#FFFFFF", 0.03, solid=False); B.box((0.1, 0.7, 0.1), (x + 0.5, y - 1.4, 2.05), "#FFD43B", 0.03, rz=0.4, solid=False)
    return (x, y, 0.0, 0.0, 1.35)


def set_classroom(sc, B, time="indoor", seed=0, opts=None):
    rnd = random.Random(seed); W, D, H = 24, 15, 8.5
    hero = (0, 0, 0)
    night = K.indoor_light(sc, time, W, D, H, hero)
    wall = ("#DCEFE4", "#E8E4F4", "#F6ECD6", "#DDEBF7")[seed % 4]
    bounds = K.room(B, W, D, H, wall=wall, floor=tex_mat("planks", "#C9A27A", "#BC9469", scale=1.1), wain=shade(wall, 0.86))
    seats = []
    cols = ["#3A6FE8", "#E8553A", "#3BB273", "#8E5AC8"]
    for r, y in enumerate((4.2, 7.6, 11.0)):
        for c, x in enumerate((-8.0, -3.5, 3.5, 8.0)):
            K.desk(B, (x, y - 1.5, 0)); K.chair(B, (x, y, 0), color=cols[(r + seed) % 4])
            if rnd.random() < 0.6: B.box((0.8, 1.0, 0.07), (x + rnd.uniform(-0.5, 0.5), y - 1.5, 2.03), rnd.choice(("#FFFFFF", "#FFF3B0", "#CFE8F7")), 0.03, rz=rnd.uniform(-0.3, 0.3), solid=False)
            if rnd.random() < 0.5: B.box((0.7, 0.45, 0.9), (x + 1.25, y + 0.3, 0.45), rnd.choice(PAL), 0.14, solid=False)          # backpack
            seats.append((x, y, 0.0, 0.0, 1.35))
    seats.sort(key=lambda s: abs(s[0]) * 0.5 + s[1])
    # back wall: lockers, bulletin board, bookshelf, door, alphabet strip, clock
    K.lockers(B, -11.6, -5.2, D - 0.5)
    B.box((6.2, 0.14, 3.2), (-0.8, D - 0.07, 4.6), WOOD_D, 0.03, solid=False); B.box((5.8, 0.16, 2.8), (-0.8, D - 0.08, 4.6), "#C9A57A", 0, solid=False)
    for k in range(9):
        B.box((rnd.uniform(0.7, 1.1), 0.18, rnd.uniform(0.8, 1.1)), (-3.2 + (k % 5) * 1.2, D - 0.1, 5.3 - (k // 5) * 1.3), rnd.choice(("#FFFFFF", "#FFF3B0", "#F7D6E0", "#CFE8F7", "#D9F2D0")), 0, rot=(0, rnd.uniform(-0.12, 0.12), 0), solid=False)
    K.bookshelf(B, (4.6, D - 0.5, 0), w=3.2, h=4.4, rnd=rnd, toys=True)
    B.sphere(0.5, (4.2, D - 0.6, 5.15), "#3A8FE0", solid=False); B.cyl(0.3, 0.3, (4.2, D - 0.6, 4.55), WOOD_D, solid=False)              # globe
    B.box((2.6, 0.2, 5.2), (9.3, D - 0.1, 2.6), WOOD_D, 0.03, solid=False); B.box((2.2, 0.22, 4.8), (9.3, D - 0.12, 2.5), "#B5713A", 0.03, solid=False)
    B.box((1.2, 0.24, 1.4), (9.3, D - 0.13, 3.9), mat("#CFEBFF", emit=1.0), 0, solid=False); B.box((0.14, 0.2, 0.14), (8.5, D - 0.3, 2.4), "#FFD43B", 0.03, solid=False)
    for k in range(13): B.box((1.3, 0.1, 1.1), (-9.6 + k * 1.6, D - 0.06, 7.3), PAL[k % 8], 0, solid=False)
    for k in range(13): B.box((0.5, 0.12, 0.5), (-9.6 + k * 1.6, D - 0.08, 7.3), "#FFFFFF", 0, rot=(0, 0.78 if k % 2 else 0, 0), solid=False)
    K.clock(B, (6.9, D - 0.08, 6.2))
    # left wall: windows; right wall: chalkboard + posters
    for wy in (2.5, 9.5): K.window(B, (-W / 2 + 0.05, wy, 4.8), w=4.2, h=3.4, axis="x", time=time, light=(wy == 2.5))
    B.box((0.14, 8.4, 4.0), (W / 2 - 0.07, 4.5, 4.6), WOOD_D, 0.03, solid=False); B.box((0.18, 8.0, 3.6), (W / 2 - 0.09, 4.5, 4.6), "#2F5D46", 0, solid=False)
    for k in range(5): B.box((0.2, 1.0 + k * 0.35, 0.1), (W / 2 - 0.1, 3.0 + k * 0.6, 5.6 - k * 0.5), "#F2F2F2", 0, solid=False)
    B.box((0.3, 8.0, 0.12), (W / 2 - 0.2, 4.5, 2.7), WOOD_D, 0.03, solid=False)
    K.poster(B, (W / 2 - 0.05, 11.5, 4.8), axis="x", kind=seed); K.poster(B, (W / 2 - 0.05, -4, 4.8), axis="x", kind=seed + 2)
    K.plant(B, (10.6, 13.6, 0), 1.2); K.trash_can(B, (-10.8, -2.5, 0), "#8E95A3")
    with B.at((-8.5, -6.0, 0), rz=0.25):   # teacher desk at the front
        K.desk(B, (0, 0, 0), w=3.4, color=WOOD_D, legs=DARK, tag="tdesk"); B.box((0.9, 0.7, 0.5), (-0.9, 0, 2.25), "#E8553A", 0.07, solid=False); B.sphere(0.3, (0.9, 0.1, 2.3), "#E8553A", solid=False)
    K.strip_lights(B, W, D, H, 2, 2, emit=6.0 if night else 4.0, y0=2.0)
    for k, yy in enumerate((1.0, 6.0, 11.0)): K.bunting(B, -W / 2 + 0.3, W / 2 - 0.3, yy, H - 0.5, sag=1.6, n=20)
    seat = _hero_desk(B, 0, 0, opts, laptop=bool(seed % 2))
    zone = [(-1.2, 1.2, 3.4, 12.8, 0.0), (-12, 12, 0.4, 1.4, 0.0)]
    return dict(hero=hero, seats=seats, zone=zone, hero_seat=seat, lanes=[(0, 1.6, 0, -6.0)], bounds=bounds, indoor=True, wide=(0, 6, 3.0), ambient=[])


def set_bedroom(sc, B, time="indoor", seed=0, opts=None):
    rnd = random.Random(seed); W, D, H = 17, 12, 8
    hero = (0, 1.0, 0)
    night = K.indoor_light(sc, time, W, D, H, hero, key=0.8 if time == "night" else 1.0)
    wall = ("#E5D9F7", "#CFE8F7", "#FBE3C8", "#D9F2D0")[seed % 4]
    bounds = K.room(B, W, D, H, wall=wall, floor=tex_mat("planks", "#B98B5E", "#AC7F53", scale=1.2))
    acc = PAL[seed % 6]
    # bed (sideways against the back wall, pillow on the right)
    bx, by = 4.3, 9.9
    B.box((7.8, 4.0, 0.9), (bx, by, 0.55), WOOD_D, 0.07, tag="bed"); B.box((7.6, 3.8, 0.6), (bx, by, 1.15), "#FFFFFF", 0.14, tag="bed")
    B.box((4.9, 3.9, 0.3), (bx - 1.3, by, 1.5), acc, 0.14, solid=False); B.box((1.7, 3.0, 0.5), (bx + 2.8, by, 1.62), "#FFFFFF", 0.26, solid=False)
    B.box((0.4, 4.2, 3.0), (bx + 4.0, by, 1.5), WOOD_D, 0.07, tag="bed"); B.box((0.3, 4.2, 1.6), (bx - 3.95, by, 0.8), WOOD_D, 0.07, tag="bed")
    # desk corner (hero studies facing the camera)
    K.desk(B, (-5.2, 5.6, 0)); K.chair(B, (-5.2, 7.1, 0), color=acc, tag="hero_seat"); K.laptop(B, (-5.2, 5.5, 2.0), rz=math.pi, night=night)
    B.cyl(0.3, 0.12, (-6.0, 5.9, 2.05), DARK, solid=False); B.box((0.08, 0.08, 1.0), (-6.0, 5.9, 2.5), DARK, 0, solid=False)
    B.cyl(0.2, 0.4, (-6.0, 5.75, 3.0), acc, r2=0.42, rot=(0.6, 0, 0), solid=False)
    if night: K.point((-5.9, 5.2, 3.3), "#FFE2B0", 110, 0.3); K.point((-5.2, 6.0, 2.7), "#9FE3FF", 45, 0.3)
    K.bookshelf(B, (-1.9, D - 0.5, 0), w=3.0, h=5.6, rnd=rnd, toys=True)
    B.box((3.0, 1.6, 6.2), (-6.7, D - 0.85, 3.1), "#F4F4F4", 0.07, tag="wardrobe")
    for sx in (-0.75, 0.75): B.box((1.36, 0.08, 5.6), (-6.7 + sx, D - 1.68, 3.1), shade(wall, 0.9), 0.03, solid=False); B.box((0.1, 0.12, 0.7), (-6.7 + sx * 0.12, D - 1.74, 3.0), METAL, 0.03, solid=False)
    K.window(B, (4.0, D - 0.05, 5.2), w=4.0, h=3.0, time=time, curtains=acc)
    K.poster(B, (0.6, D - 0.04, 6.3), 1.6, 2.0, kind=seed + 1); K.poster(B, (W / 2 - 0.05, 4.5, 5.0), 2.2, 3.0, axis="x", kind=seed + 3); K.poster(B, (-W / 2 + 0.05, 1.0, 5.0), 2.0, 2.6, axis="x", kind=seed)
    K.string_lights(B, -8, 8, D - 0.25, 7.4, n=18, sag=0.5, night=True)
    K.rug(B, (0.3, 3.0), 6.2, 4.6, shade(acc, 1.15))
    B.sphere(1.25, (-6.7, 0.6, 0.55), mat(PAL[(seed + 2) % 6], rough=0.9), scale=(1, 1, 0.62), tag="beanbag")
    B.box((1.4, 1.4, 1.7), (-0.2 + bx - 4.9 + 0.2, by + 0.9, 0.85), WOOD, 0.07, tag="nightstand")
    for k in range(6):
        tx, ty = rnd.choice(((-7.4, 2.6), (7.3, 0.6), (-7.2, 0.2), (6.2, 6.6), (-3.2, 9.6), (7.4, -2.5)))
        B.box((0.5, 0.5, 0.5), (tx + rnd.uniform(-0.5, 0.5), ty + rnd.uniform(-0.5, 0.5), 0.25 + (0.5 if k % 3 == 0 else 0)), PAL[k % 6], 0.07, rz=rnd.uniform(0, 1), solid=False)
    B.sphere(0.5, (6.6, -1.2, 0.5), "#E0912F", solid=False)
    for k in range(3): B.box((0.5, 0.3, 0.9 + 0.3 * k), (-7.9, 9.0 - k * 0.6, 3.3 + 0.0), mat("#FFC93B", rough=0.3, metal=0.8), 0.07, solid=False)
    B.box((0.5, 2.4, 0.12), (-8.2, 8.4, 2.8), WOOD_D, 0.03, solid=False)
    K.ceiling_lamp(B, (0, 3.5, H), night=night, shade_col=acc)
    zone = [(-6.5, 7.0, 1.6, 7.0, 0.0)]
    return dict(hero=hero, zone=zone, hero_seat=(-5.2, 7.1, 0.0, 0.0, 1.35), bed=dict(pos=(bx - 3.0, by, 1.66), yaw=-math.pi / 2, turn=1.0, tags=("bed",)),
                lanes=[(0, 6.6, 0, -1.0)], bounds=bounds, indoor=True, wide=(0, 6, 3.0), ambient=[])


def set_gym(sc, B, time="indoor", seed=0, opts=None):
    rnd = random.Random(seed); W, D, H = 24, 15, 8.5
    hero = (0, 0.5, 0)
    night = K.indoor_light(sc, time, W, D, H, hero, warm="#F4F7FF")
    acc = ("#E8553A", "#3A6FE8", "#FFD43B", "#3BB273")[seed % 4]
    bounds = K.room(B, W, D, H, wall="#D6DCE6", floor=tex_mat("tiles", "#4A4E59", "#434752", scale=2.0, c3="#383C46"), wain=shade(acc, 0.9))
    B.box((10, 8, 0.12), (0, 2.5, 0.06), tex_mat("tiles", "#2F5BD3", "#2A52C2", scale=2.0, c3="#2348AE"), 0.03, solid=False)
    B.box((15, 0.12, 4.6), (0, D - 0.06, 4.6), mat("#DDE9F5", rough=0.04, metal=1.0), 0, solid=False)                    # mirror
    B.box((15.4, 0.1, 0.2), (0, D - 0.07, 6.95), METAL, 0, solid=False); B.box((15.4, 0.1, 0.2), (0, D - 0.07, 2.25), METAL, 0, solid=False)
    with B.at((0, D - 1.0, 0)):   # dumbbell rack
        B.box((12, 1.2, 0.2), (0, 0, 1.0), DARK, 0.03, tag="rack"); B.box((12, 1.2, 0.2), (0, 0, 1.9), DARK, 0.03, tag="rack")
        for sx in (-5.8, 5.8): B.box((0.3, 1.2, 2.0), (sx, 0, 1.0), DARK, 0.03, solid=False)
        for k in range(10):
            for zz in (1.3, 2.2):
                x = -5.0 + k * 1.1; s = 0.24 + 0.02 * (k % 5)
                B.box((0.7, 0.14, 0.14), (x, -0.1, zz), METAL, 0, solid=False)
                for dxx in (-0.32, 0.32): B.cyl(s, 0.2, (x + dxx, -0.1, zz), (DARK, acc)[(k + int(zz)) % 2], rot=(0, math.pi / 2, 0), n=8, solid=False)
        B.block(-6, 6, -0.7, 0.7, 0, 2.5, "rack")
    for sx in (-1, 1):   # benches with barbells on stands
        with B.at((sx * 7.4, 7.0, 0)):
            B.box((1.3, 4.0, 0.35), (0, 0, 1.2), DARK, 0.07, tag="bench"); B.box((1.0, 0.3, 1.2), (0, -1.4, 0.6), METAL, 0, solid=False); B.box((1.0, 0.3, 1.2), (0, 1.4, 0.6), METAL, 0, solid=False)
            for dxx in (-1.1, 1.1): B.box((0.16, 0.16, 3.2), (dxx, 1.5, 1.6), METAL, 0, solid=False)
            B.cyl(0.07, 4.6, (0, 1.5, 3.2), METAL, rot=(0, math.pi / 2, 0), n=8, solid=False)
            for dxx in (-2.0, -1.75, 1.75, 2.0): B.cyl(0.62, 0.2, (dxx, 1.5, 3.2), (DARK, acc)[int(abs(dxx) * 4) % 2], rot=(0, math.pi / 2, 0), n=14, solid=False)
            B.block(-2.3, 2.3, -2.1, 2.1, 0, 3.4, "bench")
    for k, ty in enumerate((2.5, 7.5)):   # treadmills on the left
        with B.at((-10.0, ty, 0)):
            B.box((2.0, 4.4, 0.5), (0, 0, 0.3), DARK, 0.07, tag="treadmill"); B.box((1.6, 4.0, 0.06), (0, 0, 0.58), "#55596A", 0, solid=False)
            for sx in (-0.9, 0.9): B.box((0.14, 0.14, 3.0), (sx, -1.7, 1.9), METAL, 0, rot=(0.15, 0, 0), solid=False)
            B.box((2.0, 0.5, 0.9), (0, -1.95, 3.5), DARK, 0.07, solid=False); B.box((1.2, 0.1, 0.5), (0, -1.68, 3.55), mat("#6BC7FF", emit=2.5), 0, solid=False)
            B.block(-1.1, 1.1, -2.4, 2.3, 0, 4.0, "treadmill")
    B.box((0.08, 0.08, 2.4), (8.8, 1.8, H - 1.2), METAL, 0, solid=False)                                        # punching bag
    B.cyl(0.75, 3.0, (8.8, 1.8, 4.5), mat(acc, rough=0.5), n=14, tag="bag"); B.cyl(0.78, 0.3, (8.8, 1.8, 5.2), "#FFFFFF", n=14, solid=False)
    for k, (kx, ky) in enumerate(((-5.6, 11.6), (-4.6, 12.3), (5.0, 12.0))):
        B.sphere(0.42, (kx, ky, 0.42), DARK, tag="kettle"); B.box((0.5, 0.14, 0.4), (kx, ky, 0.95), DARK, 0.07, solid=False)
    for k, (ex, ey, r) in enumerate(((10.4, 12.8, 1.0), (9.0, 13.4, 0.8), (10.6, 10.8, 0.7))): B.sphere(r, (ex, ey, r), mat(PAL[(k + seed) % 6], rough=0.35), tag="ball")
    with B.at((-10.9, 13.3, 0)):   # water cooler
        B.box((1.0, 1.0, 2.8), (0, 0, 1.4), "#F4F4F4", 0.07, tag="cooler"); B.cyl(0.42, 1.2, (0, 0, 3.4), mat("#9ADDF7", rough=0.1, emit=0.3), n=12, solid=False)
    B.box((9, 0.12, 1.3), (0, D - 0.06, 7.75), acc, 0.03, solid=False)
    for k in range(5): B.cyl(0.4, 0.16, (-3 + k * 1.5, D - 0.12, 7.75), "#FFFFFF", r2=0.0, n=(3, 4, 5, 4, 3)[k], rot=(math.pi / 2, 0, 0), solid=False)
    K.clock(B, (10.2, D - 0.08, 6.6)); K.poster(B, (-W / 2 + 0.05, 9.5, 5.0), 2.6, 3.4, axis="x", kind=seed + 1)
    for wy in (0.5, 8.5): K.window(B, (W / 2 - 0.05, wy, 6.0), w=5.0, h=2.2, axis="x", time=time, light=(wy == 0.5))
    K.strip_lights(B, W, D, H, 3, 2, emit=6.0, y0=1.5)
    for k, bx_ in enumerate((-7.0, 0.0, 7.0)):
        B.box((3.2, 0.1, 2.6), (bx_, 6.0 + (k % 2) * 3, H - 1.6), PAL[(k + seed) % 6], 0.03, solid=False); B.box((2.0, 0.14, 0.4), (bx_, 5.96 + (k % 2) * 3, H - 1.3), "#FFFFFF", 0, solid=False)
        B.cyl(0.5, 0.16, (bx_, 5.94 + (k % 2) * 3, H - 2.1), "#FFFFFF", r2=0.0, n=5, rot=(math.pi / 2, 0, 0), solid=False)
    zone = [(-8.0, 8.5, 1.0, 12.0, 0.0)]
    return dict(hero=hero, zone=zone, lanes=[(0, 11.0, 0, -1.5)], bounds=bounds, indoor=True, wide=(0, 6, 3.0), ambient=[])


def set_shop(sc, B, time="indoor", seed=0, opts=None):
    rnd = random.Random(seed); W, D, H = 19, 12.5, 7.8
    hero = (0, 1.5, 0)
    night = K.indoor_light(sc, time, W, D, H, hero)
    acc = ("#C8553D", "#3A6FE8", "#3BB273", "#8E5AC8")[seed % 4]
    bounds = K.room(B, W, D, H, wall="#FFF1D6", floor=tex_mat("checker", "#E9E2D2", "#CFC6B2", scale=1.25), wain=shade(acc, 1.25))
    with B.at((5.7, 8.6, 0)):   # counter + register
        B.box((6.4, 1.9, 2.1), (0, 0, 1.05), acc, 0.07, tag="counter"); B.box((6.8, 2.2, 0.2), (0, 0, 2.2), "#F4F4F4", 0.07, solid=False)
        B.box((6.4, 0.06, 0.5), (0, -0.97, 1.3), "#FFFFFF", 0, solid=False)
        B.box((1.2, 1.0, 0.7), (1.6, 0, 2.65), DARK, 0.07, solid=False); B.box((0.9, 0.1, 0.6), (1.6, -0.35, 3.2), mat("#7CE38B", emit=2.0), 0.03, rot=(-0.3, 0, 0), solid=False)
        for k in range(4): B.cyl(0.16, 0.5, (-2.4 + k * 0.45, -0.3, 2.55), PAL[k], n=8, solid=False)
        B.cyl(0.5, 0.5, (-0.6, 0.1, 2.55), mat("#CFEBFF", rough=0.1), n=12, solid=False)
        for k in range(6): B.sphere(0.14, (-0.6 + rnd.uniform(-0.25, 0.25), 0.1 + rnd.uniform(-0.25, 0.25), 2.7 + rnd.uniform(0, 0.3)), PAL[k % 6], solid=False, n=8)
    K.shelf_unit(B, (-W / 2 + 0.75, 5.0, 0), rz=-math.pi / 2, w=11.0, h=5.6, levels=4, rnd=rnd)
    K.shelf_unit(B, (-3.2, D - 0.7, 0), rz=math.pi, w=7.0, h=5.6, levels=4, rnd=rnd)
    K.shelf_unit(B, (W / 2 - 0.75, 1.5, 0), rz=math.pi / 2, w=7.5, h=5.0, levels=4, rnd=rnd)
    with B.at((6.6, D - 0.9, 0)):   # glowing drinks fridge
        B.box((3.2, 1.5, 5.6), (0, 0, 2.8), "#E9EDF2", 0.07, tag="fridge"); B.box((2.8, 0.1, 4.6), (0, -0.74, 2.9), mat("#D8F3FF", emit=1.6), 0, solid=False)
        for i in range(4):
            for k in range(6): B.cyl(0.18, 0.7, (-1.1 + k * 0.44, -0.84, 1.1 + i * 1.1), PAL[(k + i) % 8], n=8, solid=False)
            B.box((2.8, 0.3, 0.08), (0, -0.85, 0.7 + i * 1.1), METAL, 0, solid=False)
    K.crate(B, (-4.4, 4.4, 0), 1.3, fill="#E8553A", rnd=rnd); K.crate(B, (-4.4, 5.9, 0), 1.3, fill="#FF8C3A", rnd=rnd); K.crate(B, (-4.2, 5.1, 0.98), 1.1, fill="#FFD43B", rnd=rnd)
    B.box((3.4, 0.12, 1.3), (0, 2.5, H - 1.4), acc, 0.07, solid=False); B.box((2.4, 0.16, 0.3), (0, 2.44, H - 1.3), "#FFFFFF", 0.03, solid=False)
    for sx in (-1.4, 1.4): B.box((0.05, 0.05, 0.9), (sx, 2.5, H - 0.45), "#333333", 0, solid=False)
    B.box((5.0, 0.14, 1.5), (4.8, D - 0.07, 6.7), mat("#3BB273", emit=1.4), 0.07, solid=False); B.box((3.4, 0.18, 0.4), (4.8, D - 0.1, 6.7), mat("#FFFFFF", emit=1.5), 0.03, solid=False)
    for k in range(3): K.ceiling_lamp(B, (-5 + k * 5, 4.0, H), night=night, drop=1.0, shade_col=acc)
    for k in range(4): B.box((1.3, 0.9, 0.5), (8.4, -2.6, 0.25 + k * 0.5), ("#E8553A", "#3A6FE8")[k % 2], 0.07, tag="baskets")
    K.plant(B, (-8.3, -3.2, 0), 1.1)
    zone = [(-7.0, 7.5, 2.0, 10.0, 0.0)]
    return dict(hero=hero, zone=zone, clerk=(5.7, 10.6, 0), lanes=[(0, 8.6, 0, -1.5)], bounds=bounds, indoor=True, wide=(0, 6, 3.0), ambient=[])


def set_kitchen(sc, B, time="indoor", seed=0, opts=None):
    rnd = random.Random(seed); W, D, H = 18, 11.5, 7.8
    hero = (0.6, 1.5, 0)
    night = K.indoor_light(sc, time, W, D, H, hero)
    cab = ("#7FB7A3", "#E8A87C", "#8FA9D9", "#F2D06B")[seed % 4]
    bounds = K.room(B, W, D, H, wall="#FBF3E4", floor=tex_mat("checker", "#F3ECDD", "#D9C9A8", scale=1.2))
    B.box((W, 0.1, 2.3), (0, D - 0.05, 3.5), tex_mat("tiles", "#FFFFFF", "#F1F6F8", scale=0.55, axis="y", c3="#C9D3D8"), 0, solid=False)   # backsplash
    y = D - 1.0
    for k in range(7):   # lower cabinets + counter
        x = -7.7 + k * 2.2
        B.box((2.14, 1.9, 2.1), (x, y, 1.05), cab, 0.03, solid=False); B.box((1.8, 0.08, 1.5), (x, y - 0.96, 1.05), shade(cab, 1.12), 0.03, solid=False); B.box((0.5, 0.1, 0.1), (x, y - 1.02, 1.75), METAL, 0.03, solid=False)
    B.box((15.6, 2.1, 0.2), (-1.1, y - 0.05, 2.2), "#F4F1EA", 0.03, solid=False); B.block(-8.9, 6.7, y - 1.05, y + 1, 0, 2.3, "counter")
    with B.at((-3.3, y, 0)):   # stove + hood
        B.box((2.2, 2.0, 2.2), (0, 0, 1.1), "#D9DCE3", 0.03, solid=False); B.box((1.7, 0.08, 1.1), (0, -1.0, 1.0), mat("#23232C", rough=0.15), 0.03, solid=False); B.box((1.5, 0.1, 0.1), (0, -1.08, 1.75), METAL, 0, solid=False)
        for sx in (-0.5, 0.5):
            for sy in (-0.45, 0.45): B.cyl(0.32, 0.06, (sx, sy, 2.33), DARK, n=12, solid=False)
        B.cyl(0.42, 0.5, (0.5, 0.45, 2.6), mat("#C8323C", rough=0.3), n=14, solid=False); B.box((0.7, 0.1, 0.1), (1.0, 0.45, 2.75), DARK, 0, solid=False)
        B.cyl(0.9, 1.0, (0, 0.1, 6.0), mat("#C9CED6", rough=0.3, metal=0.8), r2=0.45, n=4, rot=(0, 0, 0.785), solid=False); B.box((0.7, 0.7, 1.4), (0, 0.2, 7.0), mat("#C9CED6", rough=0.3, metal=0.8), 0, solid=False)
    with B.at((2.4, y, 0)):    # sink under the window
        B.box((2.0, 1.2, 0.12), (0, -0.1, 2.27), mat("#C9CED6", rough=0.25, metal=0.9), 0.03, solid=False)
        B.box((0.12, 0.12, 0.8), (0, 0.6, 2.7), METAL, 0, solid=False); B.box((0.12, 0.6, 0.12), (0, 0.3, 3.1), METAL, 0, solid=False)
    K.window(B, (2.4, D - 0.05, 5.4), w=3.4, h=2.6, time=time, curtains=("#E8553A", "#FFD43B", "#3A6FE8")[seed % 3])
    with B.at((7.5, y - 0.1, 0)):   # fridge
        B.box((2.6, 2.2, 6.2), (0, 0, 3.1), "#E9EDF2", 0.14, tag="fridge"); B.box((2.5, 0.06, 0.06), (0, -1.11, 4.2), "#B8BCC6", 0, solid=False)
        for zz in (5.0, 3.2): B.box((0.12, 0.14, 1.0), (-0.9, -1.16, zz), METAL, 0.03, solid=False)
        for k in range(4): B.box((0.4, 0.05, 0.4), (-0.1 + (k % 2) * 0.6, -1.13, 5.5 - (k // 2) * 0.6), PAL[k], 0.03, solid=False)
    for k in range(3):   # upper cabinets
        x = -7.4 + k * 2.4
        B.box((2.3, 1.1, 2.0), (x, D - 0.55, 6.0), cab, 0.03, solid=False); B.box((1.0, 0.06, 1.7), (x - 0.55, D - 1.12, 6.0), shade(cab, 1.12), 0.03, solid=False); B.box((1.0, 0.06, 1.7), (x + 0.55, D - 1.12, 6.0), shade(cab, 1.12), 0.03, solid=False)
    B.box((3.4, 0.3, 0.12), (-0.2, D - 0.2, 5.4), WOOD_D, 0.03, solid=False)
    for k in range(4): B.cyl(0.3, 0.5, (-1.3 + k * 0.75, D - 0.55, 4.9), mat(("#C8323C", "#3A3A48", "#B5713A", "#C9CED6")[k], rough=0.3), n=12, solid=False); B.box((0.05, 0.05, 0.35), (-1.3 + k * 0.75, D - 0.3, 5.2), DARK, 0, solid=False)
    # things on the counter
    B.box((0.9, 0.6, 0.6), (-6.6, y - 0.2, 2.6), mat("#C9CED6", rough=0.3, metal=0.7), 0.07, solid=False); B.box((0.25, 0.4, 0.3), (-6.75, y - 0.2, 2.95), "#E0A85A", 0.03, solid=False)
    B.cyl(0.3, 0.7, (-5.2, y - 0.1, 2.65), "#F4F4F4", n=12, solid=False); B.sphere(0.3, (-5.2, y - 0.1, 3.05), "#F4F4F4", solid=False)
    for k in range(3): B.cyl(0.2, 0.55 + 0.15 * k, (4.5 + k * 0.5, y + 0.3, 2.6 + 0.07 * k), PAL[k + 2], n=8, solid=False)
    K.plant(B, (5.9, y + 0.2, 2.3), 0.5)
    # dining table with stools on the left
    with B.at((-5.0, 3.6, 0)):
        B.box((4.2, 2.8, 0.22), (0, 0, 2.0), WOOD, 0.07, tag="table")
        for sx in (-1.8, 1.8):
            for sy in (-1.1, 1.1): B.box((0.2, 0.2, 1.9), (sx, sy, 0.95), WOOD_D, 0.03, solid=False)
        B.block(-2.1, 2.1, -1.4, 1.4, 0, 2.1, "table")
        B.cyl(0.55, 0.3, (0.2, 0, 2.25), "#FFFFFF", r2=0.75, n=14, solid=False)
        for k in range(5): B.sphere(0.24, (0.2 + 0.3 * math.cos(k * 1.4), 0.3 * math.sin(k * 1.4), 2.5), ("#E8553A", "#FFD43B", "#FF8C3A", "#3BB273", "#E8553A")[k], solid=False, n=8)
        B.box((0.7, 0.3, 1.0), (-1.3, 0.5, 2.6), PAL[(seed + 1) % 6], 0.03, rz=0.3, solid=False); B.cyl(0.4, 0.2, (1.3, -0.4, 2.2), "#FFFFFF", r2=0.5, n=12, solid=False)
        for (sx, sy) in ((-1.2, -2.2), (1.2, -2.2), (-1.2, 2.2), (1.2, 2.2)):
            B.cyl(0.55, 0.2, (sx, sy, 1.3), cab, n=12, tag="stool"); B.cyl(0.12, 1.2, (sx, sy, 0.6), METAL, n=8, solid=False)
    K.rug(B, (0.6, 2.0), 5.0, 3.6, shade(cab, 1.1)); K.clock(B, (-W / 2 + 0.08, 2.0, 6.0), axis="x"); K.poster(B, (W / 2 - 0.05, 3.0, 5.2), 2.2, 2.8, axis="x", kind=seed)
    for k in range(2): K.ceiling_lamp(B, (-3 + k * 6, 3.0, H), night=night, shade_col=cab)
    B.box((0.8, 0.8, 1.4), (7.9, 1.0, 0.7), "#8E95A3", 0.14, tag="bin")
    zone = [(-7.5, 7.5, 2.0, 8.6, 0.0)]
    return dict(hero=hero, zone=zone, lanes=[(0.6, 7.4, 0.6, -1.5)], bounds=bounds, indoor=True, wide=(0, 6, 3.0), ambient=[])


def set_supermarket(sc, B, time="indoor", seed=0, opts=None):
    rnd = random.Random(seed); W, D, H = 28, 24, 9.5
    hero = (0, 1.5, 0)
    night = K.indoor_light(sc, time, W, D, H, hero, warm="#F8FAFF", key=0.55)
    acc = ("#E8553A", "#3BB273", "#3A6FE8", "#FF8C3A")[seed % 4]
    bounds = K.room(B, W, D, H, wall="#F4F6F8", floor=tex_mat("tiles", "#F2F0EA", "#E7E4DC", scale=2.2, c3="#D4D0C6", rough=0.25), wain=shade(acc, 1.2))
    for sx in (-1, 1):
        for k in range(4):   # gondolas on both sides of the centre aisle, products face the aisle and the outside
            yy = 5.0 + k * 4.4
            K.shelf_unit(B, (sx * 4.3, yy, 0), rz=-sx * math.pi / 2, w=4.2, h=5.4, levels=4, rnd=rnd, depth=1.1, solid=False)
            K.shelf_unit(B, (sx * 5.45, yy, 0), rz=sx * math.pi / 2, w=4.2, h=5.4, levels=4, rnd=rnd, depth=1.1, solid=False)
            K.shelf_unit(B, (sx * 11.6, yy, 0), rz=-sx * math.pi / 2, w=4.2, h=5.4, levels=4, rnd=rnd, depth=1.1, solid=False)
        B.block(sx * 4.875 - 1.15, sx * 4.875 + 1.15, 2.9, 20.3, 0, 5.5, "shelf"); B.block(sx * 11.6 - 0.6, sx * 11.6 + 0.6, 2.9, 20.3, 0, 5.5, "shelf")
        with B.at((sx * 4.875, 1.6, 0)):   # end cap: pyramid of cans
            B.box((2.2, 1.6, 0.5), (0, 0, 0.25), acc, 0.07, tag="display")
            for lv in range(4):
                for k in range(4 - lv): B.cyl(0.26, 0.6, (-0.26 * (3 - lv) + k * 0.52, 0, 0.8 + lv * 0.6), PAL[(lv + seed) % 8], n=10, solid=False)
        for k, yy in enumerate((7.0, 15.0)):   # hanging aisle signs
            B.box((2.6, 0.12, 1.1), (sx * 2.2 * 0 + sx * 8.2, yy, H - 1.9), acc, 0.07, solid=False); B.box((1.6, 0.16, 0.3), (sx * 8.2, yy - 0.02, H - 1.8), "#FFFFFF", 0.03, solid=False)
            for dxx in (-1.0, 1.0): B.box((0.04, 0.04, 1.4), (sx * 8.2 + dxx, yy, H - 0.7), "#555555", 0, solid=False)
    for k, yy in enumerate((6.0, 13.0)):
        B.box((3.0, 0.12, 1.2), (0, yy, H - 1.8), ("#3A6FE8", "#3BB273")[k], 0.07, solid=False); B.box((1.9, 0.16, 0.34), (0, yy - 0.02, H - 1.7), "#FFFFFF", 0.03, solid=False)
        for dxx in (-1.2, 1.2): B.box((0.04, 0.04, 1.3), (dxx, yy, H - 0.65), "#555555", 0, solid=False)
    # back wall: fridges
    for k in range(7):
        x = -10.5 + k * 3.5
        B.box((3.3, 1.4, 6.0), (x, D - 0.8, 3.0), "#E9EDF2", 0.07, solid=False); B.box((2.9, 0.1, 4.8), (x, D - 1.52, 3.2), mat("#D8F3FF", emit=1.5), 0, solid=False)
        for i in range(4):
            B.box((2.9, 0.4, 0.08), (x, D - 1.6, 1.0 + i * 1.2), METAL, 0, solid=False)
            for j in range(6): B.box((0.36, 0.3, 0.75), (x - 1.15 + j * 0.46, D - 1.62, 1.45 + i * 1.2), PAL[(j + i + k) % 8], 0.03, solid=False)
    B.block(-13, 13, D - 1.7, D, 0, 6.1, "fridge")
    B.box((16, 0.16, 1.6), (0, D - 0.08, 7.6), acc, 0.07, solid=False); B.box((10, 0.2, 0.5), (0, D - 0.12, 7.6), mat("#FFFFFF", emit=1.4), 0.03, solid=False)
    for sx, cy in ((7.6, -1.2), (-7.4, -3.0)):   # shopping carts
        with B.at((sx, cy, 0), rz=0.3 * (1 if sx > 0 else -1)):
            B.box((1.5, 2.3, 0.1), (0, 0, 0.9), METAL, 0, tag="cart")
            for (a, b_, c_, d_) in ((1.5, 0.08, 0, -1.15), (1.5, 0.08, 0, 1.15), (0.08, 2.3, -0.75, 0), (0.08, 2.3, 0.75, 0)): B.box((a, b_, 1.2), (c_, d_, 1.5), METAL, 0, solid=False)
            for wx in (-0.6, 0.6):
                for wy in (-0.9, 0.9): B.cyl(0.18, 0.1, (wx, wy, 0.2), DARK, rot=(0, math.pi / 2, 0), n=8, solid=False)
            B.box((1.7, 0.12, 0.12), (0, 1.4, 2.2), acc, 0.03, solid=False)
            for k in range(5): B.box((0.5, 0.5, 0.6), (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.7, 0.7), 1.3 + 0.2 * k), PAL[k], 0.07, rz=rnd.uniform(0, 1), solid=False)
            B.block(-0.9, 0.9, -1.3, 1.5, 0, 2.3, "cart")
    for k in range(3):
        K.crate(B, (-9.5 + k * 1.5, -5.5, 0), 1.2, fill=("#E8553A", "#FFD43B", "#3BB273")[k], rnd=rnd)
    K.strip_lights(B, W, D, H, 3, 4, emit=7.0, y0=0.0)
    zone = [(-3.0, 3.0, 2.2, 20.0, 0.0), (-13, 13, 0.0, 2.0, 0.0)]
    return dict(hero=hero, zone=zone, lanes=[(0, 17.0, 0, -1.5)], bounds=bounds, indoor=True, wide=(0, 9, 3.0), ambient=[])


def set_bus(sc, B, time="indoor", seed=0, opts=None):
    """Inside a town bus, looking from the front towards the back: passengers face the camera."""
    rnd = random.Random(seed); W, D, H = 11.4, 21, 7.2
    hero = (0, 0.8, 0)
    night = K.indoor_light(sc, time, W, D, H, hero, key=1.5)
    acc = ("#3A6FE8", "#E8553A", "#3BB273", "#8E5AC8")[seed % 4]
    bounds = K.room(B, W, D, H, wall="#E4E8EE", side="#E9EDF2", floor=tex_mat("noise", "#4A4E59", "#434752", scale=0.3, rough=0.9), front=-12.0, ceiling="#F4F4F4", trim="#C9CED6")
    B.box((4.0, D + 12, 0.04), (0, D / 2 - 6, 0.02), "#5A5F6B", 0, solid=False)
    for sy in (-1, 1): B.box((0.14, D + 12, 0.05), (sy * 2.0, D / 2 - 6, 0.03), "#FFD43B", 0, solid=False)
    seats = []
    for r, y in enumerate((3.4, 6.7, 10.0, 13.3, 16.6)):
        for sx in (-1, 1):
            x = sx * 3.8
            B.box((2.4, 1.5, 0.5), (x, y, 1.1), acc, 0.14, tag="seat"); B.box((2.4, 0.5, 2.2), (x, y + 0.75, 2.3), acc, 0.14, tag="seat")
            B.box((1.9, 0.12, 0.9), (x, y + 0.48, 2.7), shade(acc, 1.25), 0.07, solid=False); B.box((2.0, 1.2, 0.9), (x, y, 0.45), DARK, 0.03, solid=False)
            B.box((0.14, 0.14, 0.9), (x - sx * 1.25, y + 0.75, 3.6), "#FFD43B", 0.03, solid=False); B.box((0.9, 0.14, 0.14), (x - sx * 0.85, y + 0.75, 4.0), "#FFD43B", 0.03, solid=False)
            B.block(x - 1.25, x + 1.25, y - 0.8, y + 1.05, 0, 3.4, "seat")
            seats.append((x, y, 0.0, 0.0, 1.35))
    seats.sort(key=lambda s: s[1] + (0.1 if s[0] > 0 else 0))
    for sx in (-1, 1):
        for k, y in enumerate((1.8, 8.4, 15.0)):
            B.cyl(0.07, H, (sx * 2.25, y, H / 2), mat("#FFD43B", rough=0.3, metal=0.4), n=8, solid=False)
        B.cyl(0.06, D + 4, (sx * 2.25, D / 2 - 2, H - 1.0), mat("#FFD43B", rough=0.3, metal=0.4), rot=(math.pi / 2, 0, 0), n=8, solid=False)
        for k in range(8): B.box((0.05, 0.05, 0.6), (sx * 2.25, -1 + k * 2.6, H - 1.3), DARK, 0, solid=False); B.box((0.12, 0.4, 0.3), (sx * 2.25, -1 + k * 2.6, H - 1.7), acc, 0.07, solid=False)
        for k in range(7):   # side windows + ads above
            y = -2.5 + k * 3.3
            K.window(B, (sx * (W / 2 - 0.02), y, 4.4), w=2.6, h=2.3, axis="x", time=time, light=(k == 1 and sx == -1))
            B.box((0.06, 2.4, 0.7), (sx * (W / 2 - 0.04), y, 6.3), PAL[(k + seed + (0 if sx < 0 else 3)) % 8], 0, solid=False); B.box((0.08, 1.4, 0.2), (sx * (W / 2 - 0.05), y, 6.3), "#FFFFFF", 0, solid=False)
        B.box((0.2, 0.2, 0.2), (sx * 2.25, 8.4, 3.6), "#E8553A", 0.07, solid=False)
    K.window(B, (0, D - 0.05, 4.6), w=5.4, h=2.4, time=time, light=False)
    B.box((W, 1.6, 1.4), (0, D - 0.8, 0.7), DARK, 0.07, tag="seat"); B.box((W - 0.4, 1.4, 0.5), (0, D - 0.9, 1.6), acc, 0.14, solid=False)
    K.strip_lights(B, W, D, H, 1, 4, emit=6.0, y0=0.0)
    seat = (3.8, 0.1, 0.0, 0.0, 1.35)
    if (opts or {}).get("hero_sits"):
        B.box((2.4, 1.5, 0.5), (3.8, 0.1, 1.1), acc, 0.14, tag="hero_seat"); B.box((2.4, 0.5, 2.2), (3.8, 0.85, 2.3), acc, 0.14, tag="hero_seat"); B.box((2.0, 1.2, 0.9), (3.8, 0.1, 0.45), DARK, 0.03, solid=False)
    zone = [(-0.6, 0.6, 2.0, 18.0, 0.0)]
    return dict(hero=hero, seats=seats, zone=zone, hero_seat=seat, lanes=[(0, 14.0, 0, -0.5)], bounds=bounds, indoor=True, wide=(0, 8, 3.0), ambient=[], narrow=True, shake=0.6)


def set_office(sc, B, time="indoor", seed=0, opts=None):
    rnd = random.Random(seed); W, D, H = 24, 15, 8
    hero = (0, 0, 0)
    night = K.indoor_light(sc, time, W, D, H, hero, warm="#F8FAFF")
    acc = ("#3A6FE8", "#3FB6A8", "#8E5AC8", "#FF8C3A")[seed % 4]
    bounds = K.room(B, W, D, H, wall="#EEF1F5", floor=tex_mat("noise", "#7A8596", "#6F7A8B", scale=0.25, rough=0.95), wain=None)
    seats = []
    for r, y in enumerate((4.4, 9.0)):
        for c, x in enumerate((-8.3, -3.7, 3.7, 8.3)):
            K.desk(B, (x, y - 1.5, 0), color="#F4F1EA", legs=METAL, w=3.0)
            K.monitor(B, (x + 0.7, y - 1.75, 2.0), rz=math.pi + rnd.uniform(-0.15, 0.15), color=rnd.choice(("#9FE3FF", "#B8F5C8", "#FFE2A8")))
            K.chair(B, (x, y, 0), color=DARK)
            if rnd.random() < 0.7: B.cyl(0.16, 0.36, (x - 1.0, y - 1.4, 2.17), rnd.choice(PAL), n=10, solid=False)
            if rnd.random() < 0.6:
                for k in range(3): B.box((0.9, 0.7, 0.06), (x - 0.5 + 0.03 * k, y - 1.75, 2.02 + k * 0.06), "#FFFFFF", 0, rz=0.1 * k, solid=False)
            B.box((3.0, 0.14, 3.0), (x, y - 2.35, 1.5), shade(acc, 1.3), 0.03, tag="partition")
            seats.append((x, y, 0.0, 0.0, 1.35))
    seats.sort(key=lambda s: abs(s[0]) * 0.5 + s[1])
    # back wall: skyline windows, whiteboard, cooler, plants, printer
    for k, x in enumerate((-8.0, 8.0)):
        K.window(B, (x, D - 0.05, 4.9), w=5.6, h=3.6, time=time, light=(k == 0))
        for j in range(5):
            hh = rnd.uniform(0.9, 2.6); B.box((0.9, 0.24, hh), (x - 2.2 + j * 1.1, D - 0.13, 3.15 + hh / 2), mat(("#6E86B8", "#8CA1CC", "#5A719F")[j % 3], emit=0.5 if time != "night" else 0.1), 0, solid=False)
    B.box((6.4, 0.14, 3.6), (0, D - 0.07, 4.8), METAL, 0.03, solid=False); B.box((6.0, 0.16, 3.2), (0, D - 0.08, 4.8), "#FFFFFF", 0, solid=False)
    for k in range(5): B.box((0.6, 0.18, 0.5 + k * 0.45), (-2.2 + k * 0.9, D - 0.09, 3.6 + (0.5 + k * 0.45) / 2), PAL[k], 0, solid=False)
    B.box((2.0, 0.18, 0.1), (1.6, D - 0.09, 5.9), "#E8553A", 0, rot=(0, -0.4, 0), solid=False)
    with B.at((-11.0, 13.6, 0)):
        B.box((1.0, 1.0, 2.8), (0, 0, 1.4), "#F4F4F4", 0.07, tag="cooler"); B.cyl(0.42, 1.2, (0, 0, 3.4), mat("#9ADDF7", rough=0.1, emit=0.3), n=12, solid=False)
    B.box((2.0, 1.6, 2.4), (11.0, 13.6, 1.2), "#D9DCE3", 0.07, tag="printer"); B.box((1.6, 1.2, 0.5), (11.0, 13.5, 2.65), DARK, 0.07, solid=False); B.box((1.0, 0.8, 0.06), (11.0, 13.0, 2.95), "#FFFFFF", 0, solid=False)
    K.plant(B, (-4.4, 13.8, 0), 1.3, pot="#FFFFFF"); K.plant(B, (4.4, 13.8, 0), 1.3, pot="#FFFFFF"); K.clock(B, (0, D - 0.08, 7.2), r=0.6)
    for k in range(3): B.box((1.4, 1.2, 2.6), (W / 2 - 0.9, -7.0 + k * 1.3, 1.3), ("#8E95A3", "#7B8391")[k % 2], 0.03, tag="cabinet")
    K.poster(B, (-W / 2 + 0.05, 2.5, 5.0), 3.0, 2.2, axis="x", kind=seed + 1); K.poster(B, (W / 2 - 0.05, 8.5, 5.0), 2.4, 3.0, axis="x", kind=seed + 2)
    K.strip_lights(B, W, D, H, 3, 2, emit=6.0, y0=1.5)
    seat = (0, 0, 0.0, 0.0, 1.35)
    if (opts or {}).get("hero_sits"):
        K.desk(B, (0, -1.5, 0), color="#F4F1EA", legs=METAL, w=3.0); K.chair(B, (0, 0, 0), color=acc, tag="hero_seat"); K.laptop(B, (0, -1.6, 2.0), rz=math.pi, night=night)
    zone = [(-1.2, 1.2, 3.4, 12.8, 0.0), (-12, 12, 0.4, 1.4, 0.0)]
    return dict(hero=hero, seats=seats, zone=zone, hero_seat=seat, lanes=[(0, 1.6, 0, -6.0)], bounds=bounds, indoor=True, wide=(0, 6, 3.0), ambient=[])



def set_cafe(sc, B, time="indoor", seed=0, opts=None):
    """Corner coffee shop: espresso bar with a pastry case and glowing menu boards behind the hero, little round tables with
    seated regulars on both sides, a big street window. Fits coffee/breakfast/dates/waiting/gossip/ordering lines."""
    rnd = random.Random(seed); W, D, H = 20, 13, 7.8
    hero = (0, 1.5, 0)
    night = K.indoor_light(sc, time, W, D, H, hero, warm="#FFE2BC")
    acc = ("#2F6B4F", "#8C3B2E", "#2E4A7A", "#B5713A")[seed % 4]
    wall = ("#F6E7D2", "#EFE4F2", "#E4F0EA", "#FBE9DF")[(seed // 4) % 4]
    bounds = K.room(B, W, D, H, wall=wall, floor=tex_mat("planks", "#B98457", "#A8734A", scale=0.7, c3="#8E5E3A"), wain=acc)
    # espresso bar along the back
    y = D - 2.6
    with B.at((1.5, y, 0)):
        B.box((10.0, 1.9, 2.2), (0, 0, 1.1), acc, 0.07, tag="counter"); B.box((10.4, 2.2, 0.2), (0, 0, 2.3), "#3A2A22", 0.07, solid=False)
        for k in range(9): B.box((0.08, 0.06, 1.7), (-4.4 + k * 1.1, -0.97, 1.05), shade(acc, 1.35), 0, solid=False)   # fluted front
        with B.at((-2.6, 0, 2.4)):   # pastry case
            B.box((3.2, 1.6, 0.12), (0, 0, 0.06), "#EDE6DA", 0.03, solid=False)
            B.box((3.2, 0.12, 1.1), (0, 0.74, 0.67), mat("#FFF4E0", emit=0.6), 0, solid=False)          # lit back panel
            B.box((3.3, 1.7, 0.08), (0, 0, 1.24), mat("#E8F6FF", rough=0.05, emit=0.15), 0.02, solid=False)  # glass top
            for sx in (-1.6, 1.6): B.box((0.08, 1.6, 1.1), (sx, 0, 0.67), mat("#E8F6FF", rough=0.05, emit=0.15), 0, solid=False)
            B.box((3.1, 1.4, 0.05), (0, 0, 0.66), "#EDE6DA", 0, solid=False)                           # middle shelf
            for r_, zz in enumerate((0.2, 0.76)):
                for k in range(5):
                    c = ("#E0A85A", "#F4A7C0", "#8B5A2B", "#FFE7A8", "#C8553D")[(k + r_ + seed) % 5]
                    B.cyl(0.22, 0.16, (-1.2 + k * 0.6, -0.2, zz), c, n=10, solid=False)
                    if (k + r_) % 2: B.sphere(0.12, (-1.2 + k * 0.6, -0.2, zz + 0.14), ("#FFFFFF", "#C8323C")[k % 2], solid=False, n=8)
        with B.at((1.8, 0.1, 2.4)):  # espresso machine
            B.box((2.2, 1.2, 1.5), (0, 0, 0.75), mat("#C9CED6", rough=0.25, metal=0.9), 0.07, solid=False)
            B.box((2.0, 0.08, 0.5), (0, -0.62, 1.15), mat("#B8322F" if seed % 2 else "#2E2E3A", rough=0.3), 0.03, solid=False)
            for sx in (-0.5, 0.5):
                B.box((0.18, 0.5, 0.18), (sx, -0.8, 0.55), DARK, 0.03, solid=False); B.cyl(0.14, 0.2, (sx, -0.95, 0.2), "#FFFFFF", n=10, solid=False)
            for k in range(4): B.cyl(0.16, 0.22, (-0.75 + k * 0.5, 0, 1.61), "#FFFFFF", n=10, solid=False)
        B.box((0.9, 0.7, 0.7), (4.0, 0, 2.75), DARK, 0.07, solid=False); B.box((0.7, 0.1, 0.5), (4.0, -0.3, 3.2), mat("#7CE38B", emit=1.6), 0.03, rot=(-0.3, 0, 0), solid=False)
        for k in range(3): B.cyl(0.22, 0.6 + 0.1 * k, (-0.2 + k * 0.5, 0.4, 2.7 + 0.05 * k), ("#F4F1EA", "#3A2A22", "#C9CED6")[k], n=10, solid=False)
    # back wall: menu boards, cup shelves, neon cup sign
    for k, x in enumerate((-1.8, 1.5, 4.8)):
        B.box((3.0, 0.12, 1.9), (x, D - 0.07, 5.3), "#2B2B30", 0.03, solid=False)
        for j in range(4):
            B.box((rnd.uniform(1.2, 2.3), 0.16, 0.12), (x - 0.25, D - 0.1, 5.9 - j * 0.42), mat(("#FFFFFF", "#FFD43B", "#9FE3FF")[(j + k) % 3], emit=0.8), 0, solid=False)
            B.box((0.35, 0.16, 0.12), (x + 1.05, D - 0.1, 5.9 - j * 0.42), mat("#FFD43B", emit=0.8), 0, solid=False)
    for zz in (3.4, 4.2):
        B.box((7.0, 0.5, 0.1), (1.5, D - 0.3, zz), WOOD_D, 0.03, solid=False)
        for k in range(9): B.cyl(0.18, 0.3, (-1.6 + k * 0.78, D - 0.3, zz + 0.2), PAL[(k + seed) % 8] if k % 3 else "#FFFFFF", n=10, solid=False)
    B.cyl(0.55, 0.12, (-6.6, D - 0.1, 5.6), mat("#FF8C3A", emit=3.0), n=16, rot=(math.pi / 2, 0, 0), solid=False)
    B.box((0.3, 0.14, 0.5), (-6.0, D - 0.1, 5.6), mat("#FF8C3A", emit=3.0), 0.03, solid=False)
    B.box((1.6, 0.14, 0.2), (-6.6, D - 0.1, 6.5), mat("#FFFFFF", emit=2.0), 0.03, solid=False)
    # big street window on the left wall, door + plants
    K.window(B, (-W / 2 + 0.05, 4.5, 4.4), w=6.0, h=3.8, axis="x", time=time)
    B.box((0.2, 2.6, 5.2), (W / 2 - 0.08, 9.0, 2.6), WOOD_D, 0.03, solid=False); B.box((0.24, 1.6, 3.2), (W / 2 - 0.1, 9.0, 3.0), mat("#CFEBFF", emit=1.2 if not night else 0.3), 0, solid=False)
    K.plant(B, (-W / 2 + 1.0, D - 1.0, 0), 1.4, pot="#3A2A22"); K.plant(B, (W / 2 - 1.0, 6.6, 0), 1.2, pot=acc)
    # round tables with chairs behind them (regulars face the room)
    seats = []
    # tables are tagged 'desk': seated people rest their hands on them (same allowance as office desks)
    # one small table per pair of chairs; seated people need ~3.5 m side to side and 1 m of knee room (collision footprints)
    tabs = [(-6.4, 3.0), (-6.4, 6.6), (6.4, 3.0)]
    for (tx, ty) in tabs:
        B.cyl(0.8, 0.12, (tx, ty, 2.0), "#F4F1EA" if seed % 2 else "#3A2A22", n=20, tag="desk"); B.cyl(0.12, 1.9, (tx, ty, 0.95), DARK, n=8, solid=False)
        B.cyl(0.55, 0.06, (tx, ty, 0.03), DARK, n=12, solid=False)
        B.block(tx - 0.8, tx + 0.8, ty - 0.8, ty + 0.8, 0.0, 2.1, "desk")
        for sx in (-1.8, 1.8):
            K.chair(B, (tx + sx, ty + 1.85, 0), color=rnd.choice(("#E8553A", "#3A6FE8", "#FFD43B", "#3BB273", acc)))
            seats.append((tx + sx, ty + 1.85, 0.0, 0.0, 1.35))
            B.cyl(0.17, 0.26, (tx + sx * 0.3, ty + 0.2, 2.19), "#FFFFFF", n=10, solid=False); B.cyl(0.13, 0.02, (tx + sx * 0.3, ty + 0.2, 2.33), "#6B3E22", n=10, solid=False)
        if rnd.random() < 0.6: B.cyl(0.32, 0.05, (tx, ty - 0.3, 2.1), "#FFFFFF", n=12, solid=False); B.sphere(0.2, (tx, ty - 0.3, 2.25), "#E0A85A", scale=(1.4, 0.8, 0.6), solid=False, n=8)
    seats.sort(key=lambda s: abs(s[0]) * 0.3 + s[1])
    for k in range(4): K.ceiling_lamp(B, (-3.0 + k * 3.0, y - 0.4, H), night=night, drop=1.6, shade_col=("#2E2E3A", acc)[k % 2], color="#FFD9A0")
    for (tx, ty) in tabs: K.ceiling_lamp(B, (tx, ty, H), night=night, drop=2.2, shade_col=acc, color="#FFD9A0")
    K.poster(B, (W / 2 - 0.05, 3.0, 5.0), 2.2, 2.8, axis="x", kind=seed + 3); K.clock(B, (-W / 2 + 0.08, 9.6, 6.2), axis="x", r=0.55)
    K.rug(B, (0, 1.2), 4.6, 3.4, shade(acc, 1.6))
    for k in range(6): B.box((W, 0.45, 0.4), (0, -1.0 + k * 2.6, H - 0.2), WOOD_D, 0.03, solid=False)   # ceiling beams: low cameras see the ceiling a lot
    seat = (0, 1.5, 0.0, 0.0, 1.35)
    if (opts or {}).get("hero_sits"):
        B.cyl(0.75, 0.12, (0, -0.3, 2.0), "#F4F1EA", n=20, tag="desk"); B.cyl(0.12, 1.9, (0, -0.3, 0.95), DARK, n=8, solid=False)
        B.cyl(0.17, 0.26, (0.3, -0.2, 2.19), "#FFFFFF", n=10, solid=False); B.cyl(0.13, 0.02, (0.3, -0.2, 2.33), "#6B3E22", n=10, solid=False)
        K.chair(B, (0, 1.5, 0), color=acc, tag="hero_seat")
    zone = [(-5.2, 5.4, 2.4, 8.4, 0.0)]
    return dict(hero=hero, seats=seats, zone=zone, hero_seat=seat, clerk=(1.5, D - 1.2, 0), lanes=[(0, 8.4, 0, -1.5)], bounds=bounds,
                indoor=True, wide=(0, 6, 3.0), ambient=[])


def set_city(sc, B, time="day", seed=0, opts=None):
    """The whole town seen from its main square: a long avenue (the camera can dive in along it from the sky), life-size houses
    in blocks, the town hall with its clock tower, apartment towers, a river with a bridge, hills. Hero stands in the square."""
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    B.box((900, 900, 0.4), (0, 60, -0.2), tex_mat("noise", "#86CC74", "#79C168", scale=5), 0, solid=False)
    road = tex_mat("noise", "#5D6168", "#565A61", scale=0.4, rough=0.8); pav = tex_mat("tiles", "#D6D1C8", "#CBC5BB", scale=1.5, c3="#B9B3A8")
    plaza = tex_mat("tiles", "#E6D9C2", "#DCCDB3", scale=2.0, c3="#C7B899")
    B.cyl(16, 0.1, (0, 3, 0.0), plaza, n=32, solid=False); B.cyl(16.6, 0.06, (0, 3, 0.0), "#A9A398", n=32, solid=False)
    B.box((10, 150, 0.08), (0, -88, 0.0), road, 0, solid=False)                                   # the avenue the camera flies along
    for sx in (-1, 1): B.box((3.4, 150, 0.12), (sx * 6.7, -88, 0.0), pav, 0, solid=False)
    for k in range(24): B.box((0.3, 2.6, 0.02), (0, -18 - k * 6, 0.05), "#F2F2F2", 0, solid=False)
    # crossing roads sit a few mm apart in height: coplanar overlapping faces rendered the crossings pitch black in Cycles
    B.box((260, 9, 0.08), (0, 24.5, 0.006), road, 0, solid=False); B.box((260, 3, 0.12), (0, 18.6, 0.0), pav, 0, solid=False)   # street behind the square
    for sx in (-1, 1): B.box((9, 300, 0.08), (sx * 62, 0, 0.003), road, 0, solid=False)
    B.box((300, 9, 0.08), (0, -52, 0.006), road, 0, solid=False)
    # river + bridge
    B.box((900, 13, 0.1), (0, -96, 0.02), tex_mat("water", "#3FA9DD", "#63CBE8", scale=2.5, emit=0.12 if not night else 0.03), 0, solid=False)
    B.box((18, 15, 0.5), (0, -96, 0.25), "#B8B2A8", 0.07, solid=False)
    for sx in (-1, 1): B.box((0.6, 15, 1.6), (sx * 8.6, -96, 1.0), "#CFCAC2", 0.07, solid=False)
    # fountain + statue in the square (behind the hero)
    B.cyl(4.2, 0.9, (0, 11, 0.45), "#B8B2A8", n=20, tag="fountain"); B.cyl(3.8, 0.1, (0, 11, 0.92), tex_mat("water", "#6FC3EA", "#9ADDF7", emit=0.25), n=20, solid=False)
    B.box((1.4, 1.4, 3.0), (0, 11, 1.9), "#CFCAC2", 0.07, solid=False)
    B.box((1.0, 0.6, 1.3), (0, 11, 4.0), mat("#C9A227", rough=0.3, metal=0.9), 0.07, solid=False); B.box((1.0, 0.9, 0.9), (0, 11, 5.1), mat("#C9A227", rough=0.3, metal=0.9), 0.14, solid=False)
    K.town_hall(B, (0, 40, 0), night=night, six=bool((opts or {}).get("six")))
    walls = ["#F4E3C1", "#CFE8F7", "#F7D6E0", "#D9F2D0", "#FFE7A8", "#E5D9F7", "#FFD9B8", "#EAD2C0"]
    roofs = ["#C8553D", "#3A6FE8", "#8E5AC8", "#3BB273", "#E0912F", "#4A4E69"]
    i = seed
    def row(x0, x1, y, rz, depth_dir=1):
        nonlocal i
        x = x0
        while x < x1:
            w = rnd.uniform(5.4, 7.2); s_ = rnd.uniform(1.9, 2.3)
            if x + w * s_ > x1 + 3: break
            K.house(B, (x + w * s_ / 2, y, 0), w=w, d=5.5, h=rnd.choice((4.4, 5.0, 6.4, 7.4)), wall=walls[i % 8], roof=roofs[(i * 2 + 1) % 6], rz=rz,
                    night=night and i % 2 == 0, rnd=rnd, shop=PAL[i % 6] if rnd.random() < 0.3 else None, s=s_)
            x += w * s_ + rnd.uniform(1.5, 4.0); i += 1
    def col(x, y0, y1, rz):
        nonlocal i
        y = y0
        while y < y1:
            w = rnd.uniform(5.4, 7.0); s_ = rnd.uniform(1.9, 2.3)
            if y + w * s_ > y1 + 3: break
            K.house(B, (x, y + w * s_ / 2, 0), w=w, d=5.5, h=rnd.choice((4.4, 5.0, 6.4, 7.4)), wall=walls[i % 8], roof=roofs[(i * 2 + 1) % 6], rz=rz,
                    night=night and i % 3 == 0, rnd=rnd, s=s_)
            y += w * s_ + rnd.uniform(1.5, 4.0); i += 1
    for sx in (-1, 1):
        col(sx * 15.5, -90, -58, -sx * math.pi / 2); col(sx * 15.5, -46, -14, -sx * math.pi / 2)        # both sides of the avenue, facing it
        col(sx * 34, -90, -58, sx * math.pi / 2); col(sx * 34, -46, -10, sx * math.pi / 2); col(sx * 51, -46, 12, -sx * math.pi / 2)
        row(sx * 40 - 18, sx * 40 + 18, 36, 0.0)                                                      # next to the town hall
        col(sx * 78, -80, 60, sx * math.pi / 2 * -1)
    row(-50, 50, 64, 0.0); row(-80, 80, 92, 0.0); row(-70, 70, -122, math.pi); row(-90, 90, -150, math.pi)
    for k in range(9):
        a = rnd.uniform(0, 1)
        K.tower(B, (-112 + k * 28 + rnd.uniform(-5, 5), 118 + a * 30, 0), w=rnd.uniform(11, 16), d=12, h=rnd.uniform(30, 58), wall=("#C9D3E0", "#E3D5C3", "#BFD3C9")[k % 3], night=night, rnd=rnd)
    for sx in (-1, 1):
        for k in range(3): K.tower(B, (sx * (98 + k * 17), -30 + k * 34, 0), w=13, d=13, h=rnd.uniform(26, 46), wall=("#D7CFE6", "#C9D3E0")[k % 2], rz=-sx * math.pi / 2, night=night, rnd=rnd)
    for sx in (-1, 1):                              # street furniture around the square (kept clear of the camera's approach)
        for ty in (-34, -48, -62, -76, -112, -126): K.tree(B, (sx * 9.6, ty + rnd.uniform(-1, 1), 0), rnd.uniform(1.2, 1.6), rnd=rnd)
        for ty in (-30, -55, -80): K.lamp_post(B, (sx * 5.6, ty, 0), night=night, light=False)
        K.lamp_post(B, (sx * 12.5, 9.0, 0), night=night); K.bench(B, (sx * 10.5, 2.0, 0), rz=-sx * math.pi / 2)
        K.tree(B, (sx * 14, 15, 0), 1.5, rnd=rnd); K.bush(B, (sx * 13.2, -5.5, 0), 1.3, flowers=PAL[(seed + (sx > 0)) % 6])
        K.car(B, (sx * 3.0, -60 - sx * 14, 0), PAL[(seed + 2 + (sx > 0)) % 6], rz=sx * math.pi / 2, night=night)
        K.car(B, (sx * 22, 24.5 + sx * 2, 0), PAL[(seed + 4 + (sx > 0)) % 6], rz=0 if sx > 0 else math.pi, night=night)
        for k in range(6): K.tree(B, (sx * (22 + k * 9) + rnd.uniform(-2, 2), -104 + rnd.uniform(-2, 2), 0), rnd.uniform(1.2, 1.7), ("round", "pine")[k % 2], rnd=rnd)
    K.bunting(B, -12, 0, 16.5, 7.5, sag=1.2); K.bunting(B, 0, 12, 16.5, 7.5, sag=1.2)
    K.flowers(B, rnd, -12, -6, -3, 9, 18); K.flowers(B, rnd, 6, 12, -3, 9, 18)
    K.hills(B, rnd, y=210, n=9); K.mountains(B, rnd, y=300, n=7)
    K.clouds(B, rnd, time, n=14, y0=60, y1=260, z0=45, z1=90, spread=200)
    if night: K.stars(B, rnd)
    K.sun_disc(B, time)
    return dict(hero=(0, 0, 0.1), zone=[(-11, 11, 0.8, 6.5, 0.1), (-12, 12, 13.5, 17.0, 0.1)], lanes=[(0, 6.0, 0, -6.0)], wide=(0, 14, 5.0),
                ambient=_amb(time), strolls=[(18.6, -14, 14, 0.12)], dive=True)


def set_tower(sc, B, time="day", seed=0, opts=None):
    """Outside the one-building town: an eight-floor tower with a numbered band per floor, alone on a wide plain.
    The camera can dive in from far away (the whole tower in frame) and land on the hero at its foot."""
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    B.box((900, 900, 0.4), (0, 60, -0.2), tex_mat("noise", "#C9B892", "#BCA982", scale=6), 0, solid=False)
    B.cyl(30, 0.1, (0, 16, 0.0), tex_mat("tiles", "#D6D1C8", "#CBC5BB", scale=1.6, c3="#B9B3A8"), n=36, solid=False)
    K.skyscraper(B, (0, 30, 0), floors=8, night=night)
    for sx in (-1, 1):
        for k in range(3): K.lamp_post(B, (sx * (7 + k * 6), 8 + k * 3, 0), night=night)
        K.bench(B, (sx * 9.5, 3.5, 0), rz=-sx * 0.5)
    for k in range(14):
        a = rnd.uniform(0, 6.28); r = rnd.uniform(48, 130); K.rock(B, (math.cos(a) * r, 30 + math.sin(a) * r, 0), s=rnd.uniform(1, 3), color="#A89C84")
    _sky_dressing(B, rnd, time, hills=False, n_clouds=12)
    K.mountains(B, rnd, y=230, n=7, color="#B7A58A")
    climb = (opts or {}).get("climb")
    if climb:      # somebody is on the facade: a rope from the roof to the ground and a small plank hanging beside the window of floor <climb>
        k = max(1, min(8, int(climb))); rx, ry = -6.5, 30 - 11 - 0.9; z = (8 - k) * 9.0 + 2.2
        B.box((0.16, 0.16, 74), (rx - 1.15, ry + 0.3, 37), "#C9A26B", 0.02, solid=False); B.box((0.16, 0.16, 74 - z), (rx + 1.15, ry + 0.3, z + (74 - z) / 2), "#C9A26B", 0.02, solid=False)
        B.box((3.0, 1.5, 0.18), (rx, ry, z - 0.09), WOOD_D, 0.03, tag="plank")
        return dict(hero=(rx, ry, z), zone=[], lanes=[], wide=(0, 30, 30.0), ambient=_amb(time), climb=True)
    return dict(hero=(0, 0, 0.1), zone=[(-12, 12, 1.0, 7.5, 0.1)], lanes=[(0, 6, 0, -6)], dive=True, wide=(0, 30, 30.0), ambient=_amb(time))


def _peg_person(B, loc, s=1.0, color="#8E8F94", lean=0.0, ang=0.0):
    """One of the posts of the hill (Bernat 16-dic: "tubos horizontales que salgan para fuera y puedan girar sobre sí para empujar"):
    a stone roller sticking straight out of the slope, with a face carved on its tip and two stubby arms as paddles. `lean` is how far
    it has turned around its own axis (every post is caught at a different angle, so the board reads as spinning)."""
    st = mat(color, rough=0.95); x, y, z = loc; Lp = 3.0 * s
    with B.at((x, y, z), rot=(ang - math.pi / 2, 0, 0)):          # local +z = out of the slope, towards the camera
        with B.at((0, 0, 0), rz=lean * 3.0):
            B.cyl(0.62 * s, Lp, (0, 0, Lp / 2), st, n=12, tag="peg")
            B.cyl(0.7 * s, 0.35 * s, (0, 0, Lp), mat(shade(color, 1.1), rough=0.95), n=12, solid=False)      # the head: a cap on the tip
            for sx in (-1, 1):
                B.box((1.15 * s, 0.34 * s, 0.5 * s), (sx * 1.0 * s, 0, Lp * 0.62), st, 0.06, solid=False)      # paddles = arms
                B.box((0.16 * s, 0.1 * s, 0.05), (sx * 0.24 * s, 0.12 * s, Lp + 0.19 * s), "#2B2B30", 0, solid=False)      # eyes on the tip
            B.box((0.34 * s, 0.07 * s, 0.05), (0, -0.22 * s, Lp + 0.19 * s), "#2B2B30", 0, solid=False)       # a flat mouth


def set_hill(sc, B, time="day", seed=0, opts=None):
    """The Drop: a huge rock face studded with stone rollers (the posts of a giant plinko board) and, at its foot, eleven bins with
    their odds on a board: R R R H R [CHAIR] R H R R R  (Bernat 16-dic: the red armchair in the middle, rock at its sides, then hay,
    then three of rock per side). A launch platform on top.
    opts['spot']: None/'foot' (plaza, crowd, the hill behind) | 'far' (the whole mountain from far away, NOBODY on screen) | 'top' |
    'slope' (on a plank half-way) | 'hay' | 'chair' | 'rocks' | 'wall' (the training wall, away from the hill)."""
    rnd = random.Random(seed); night = time == "night"; spot = (opts or {}).get("spot") or "foot"
    K.outdoor_light(sc, time)
    B.box((1400, 1400, 0.4), (0, 60, -0.2), tex_mat("noise", "#7CC46A", "#6DB65E", scale=7), 0, solid=False)
    Y0, Y1, ZT, HW = 16.0, 92.0, 78.0, 38.0            # foot of the slope, top, height, half width
    L = math.hypot(Y1 - Y0, ZT); ang = math.atan2(ZT, Y1 - Y0)
    def on(u, x, lift=0.0):                             # point on the slope: u 0 (foot) .. 1 (top)
        return (x, Y0 + (Y1 - Y0) * u - math.sin(ang) * lift, ZT * u + math.cos(ang) * lift)
    B.box((HW * 2, L, 1.2), (0, (Y0 + Y1) / 2 + math.sin(ang) * 0.6, ZT / 2 - math.cos(ang) * 0.6), tex_mat("noise", "#8B8577", "#787264", scale=2.2), 0, rot=(ang, 0, 0), solid=False, tag="slope")
    for k in range(90):                                 # cracks, grass ledges and boulders: a mountain face, not a ramp
        u = rnd.uniform(0.03, 0.97); x = rnd.uniform(-HW + 1, HW - 1); px, py, pz = on(u, x, 0.05)
        if k % 3 == 0: B.box((rnd.uniform(3, 8), 1.8, 0.5), (px, py, pz), tex_mat("noise", "#6FB85F", "#5FA851", scale=1.5), 0.1, rot=(ang, 0, 0), solid=False)
        elif k % 3 == 1: B.box((rnd.uniform(2, 6), rnd.uniform(1.5, 4.5), 0.7), (px, py, pz), mat(shade("#8B8577", rnd.uniform(0.78, 0.95)), rough=0.95), 0.2, rot=(ang, rnd.uniform(-0.2, 0.2), rnd.uniform(-0.5, 0.5)), solid=False)
        else: B.box((0.3, rnd.uniform(3, 8), 0.3), (px, py, pz), "#5A554B", 0, rot=(ang, 0, rnd.uniform(-0.6, 0.6)), solid=False)
    for sx in (-1, 1):                                  # rocky shoulders
        for k in range(14): K.rock(B, on(k / 13.5, sx * (HW + 2 + rnd.uniform(0, 4))), s=rnd.uniform(5, 9), color="#8C8676")
    B.box((HW * 2 + 20, 40, ZT), (0, Y1 + 20, ZT / 2), tex_mat("noise", "#8C8676", "#7E7869", scale=4), 0, solid=False)
    for k, (px, ph, pw) in enumerate(((-27, 26, 32), (3, 40, 40), (30, 22, 30))):      # peaks above the platform, the middle one with snow
        B.cyl(pw / 2, ph, (px, Y1 + 22, ZT + ph / 2), mat("#7E7869", rough=0.95), r2=0.6, n=6, solid=False)
        if k == 1: B.cyl(pw * 0.2, ph * 0.36, (px, Y1 + 22, ZT + ph * 0.84), "#FFFFFF", r2=0.5, n=6, solid=False)
    rows = 15; spin = []
    for r in range(rows):                               # staggered rows of stone rollers
        u = 0.07 + r * 0.06; n = 12 if r % 2 else 11
        for k in range(n):
            x = (k - (n - 1) / 2) * 6.2 + rnd.uniform(-0.3, 0.3)
            sp = rnd.uniform(1.15, 1.45); col = ("#A2A3A9", "#96979D", "#ADAEB4")[(r + k) % 3]; ph = rnd.uniform(-1.5, 1.5)
            with B.at(on(u, x), rot=(ang - math.pi / 2, 0, 0)):          # its collision volume stays in the static set (it spins in place)
                B.block(-0.72 * sp, 0.72 * sp, -0.72 * sp, 0.72 * sp, 0, 3.0 * sp + 0.35 * sp, tag="peg")
            # Bernat 16-dic: "que puedan girar sobre sí para empujar" -> every roller is a real spinning object (fx.spinners), rows
            # alternate the direction like the gears of one machine and each one has its own speed, so the slope is alive in every shot.
            spin.append(dict(loc=on(u, x), rot=(ang - math.pi / 2, 0, 0), s=sp, color=col, phase=ph, speed=(1 if r % 2 else -1) * rnd.uniform(0.55, 1.05)))
    B.box((11, 6, 0.6), (0, Y1 + 2.0, ZT + 0.3), WOOD, 0.06, tag="platform")
    for sx in (-1, 1): B.box((0.7, 0.7, 6.5), (sx * 5.0, Y1 + 0.5, ZT + 3.8), WOOD_D, 0.05, solid=False)
    B.box((11.4, 0.8, 1.6), (0, Y1 + 0.5, ZT + 7.4), "#E8262A", 0.08, solid=False); K.digit7(B, 1, (-1.6, Y1 + 0.05, ZT + 6.8), h=1.2, color="#FFFFFF"); K.digit7(B, 8, (0.3, Y1 + 0.05, ZT + 6.8), h=1.2, color="#FFFFFF")
    # ---- the eleven bins at the foot
    FY = 11.5; BW = HW * 2 / 11.0; gold = mat("#FFC93B", rough=0.25, metal=0.9); hay_m = tex_mat("noise", "#F2CF55", "#E2BC42", scale=1.0)
    KIND = ("rocks", "rocks", "rocks", "hay", "rocks", "chair", "rocks", "hay", "rocks", "rocks", "rocks"); PCT = (10, 10, 10, 7, 10, 5, 10, 8, 10, 10, 10)
    COL = {"rocks": "#3B3A40", "hay": "#E2BC42", "chair": "#D7263D"}; cxs = [-HW + BW * (k + 0.5) for k in range(11)]
    for k, (kind, pct, cx) in enumerate(zip(KIND, PCT, cxs)):
        if kind == "rocks":
            for q in range(9):
                x = rnd.uniform(cx - BW / 2 + 1.1, cx + BW / 2 - 1.1); K.rock(B, (x, FY + rnd.uniform(-1.4, 3.0), 0), s=rnd.uniform(1.2, 2.2), color="#3B3A40")
                if q % 3 == 0: B.cyl(0.5, 2.4 + rnd.uniform(0, 1.6), (x + 0.4, FY + rnd.uniform(0, 2.5), 1.2), mat("#2E2D33", rough=0.9), r2=0.05, n=6, solid=False)
        elif kind == "hay":
            for q in range(9): B.box((1.9, 1.5, 1.15), (cx - 2.0 + (q % 3) * 2.0, FY + 0.6 - (q // 3) * 0.3 + (1.4 if q >= 6 else 0), 0.58 + (1.15 if 3 <= q < 6 else 0) + (0 if q < 6 else 0), ), hay_m, 0.12, tag="hay")
        else:
            B.box((4.6, 3.6, 0.7), (cx, FY, 0.35), gold, 0.08, tag="plinth"); K.sofa(B, (cx, FY + 0.1, 0.7), w=2.6, color="#D7263D", tag="chair")
            B.box((BW - 1.2, 5.0, 0.06), (cx, FY - 3.8, 0.04), "#B3122A", 0, solid=False)
            for sx in (-1, 1): B.cyl(0.14, 2.6, (cx + sx * 2.6, FY - 1.6, 1.3), gold, n=10, solid=False)
        bw = BW - 1.6                                    # the odds board over the mouth of the bin
        for sx in (-1, 1): B.box((0.25, 0.25, 8.6), (cx + sx * (bw / 2 - 0.2), FY + 4.6, 4.3), WOOD_D, 0, solid=False)
        B.box((bw, 0.3, 2.6), (cx, FY + 4.5, 9.0), COL[kind], 0.08, solid=False); B.box((bw + 0.3, 0.2, 2.9), (cx, FY + 4.62, 9.0), "#FFFFFF", 0.08, solid=False)
        ds = str(pct); n = len(ds) + 1; dw = 1.25; x_ = cx - (n * dw) / 2 + dw / 2
        for ch in ds: K.digit7(B, int(ch), (x_, FY + 4.3, 8.05), h=1.9, color="#FFFFFF"); x_ += dw
        B.box((0.3, 0.06, 0.3), (x_ - 0.3, FY + 4.3, 9.6), "#FFFFFF", 0, solid=False); B.box((0.3, 0.06, 0.3), (x_ + 0.3, FY + 4.3, 8.4), "#FFFFFF", 0, solid=False)
        B.box((0.16, 0.06, 1.9), (x_, FY + 4.3, 9.0), "#FFFFFF", 0, rot=(0, 0.55, 0), solid=False)                 # the % sign
    for k in range(12): B.box((0.7, 9.5, 5.4), (-HW + BW * k, FY + 1.0, 2.7), tex_mat("planks", "#B5803F", "#A27035", scale=1.3), 0.06, tag="divider")
    _sky_dressing(B, rnd, time, hills=False, n_clouds=12); K.mountains(B, rnd, y=330, n=8, color="#8FA3C4")
    wide = (0, 50, 36.0)
    if spot == "far":                                   # the whole machine in one frame and nobody in it: the hero stands unseen far in front
        return dict(hero=(0, -34, 24.0), zone=[], lanes=[], wide=wide, ambient=_amb(time), spin=spin, hide_hero=True, climb=True)
    if spot == "top":
        return dict(hero=(0, Y1 + 1.6, ZT + 0.62), zone=[], lanes=[], wide=wide, ambient=_amb(time), spin=spin, climb=True)
    if spot == "slope":
        hx, hy, hz = on(0.5, 1.6, 1.3); B.box((2.6, 1.5, 0.18), (hx, hy, hz - 0.09), WOOD_D, 0.03, tag="plank")
        return dict(hero=(hx, hy, hz), zone=[], lanes=[], wide=wide, ambient=_amb(time), spin=spin, climb=True)
    if spot == "hay":   return dict(hero=(cxs[3], FY - 4.2, 0.1), zone=[(cxs[3] - 9, cxs[3] + 9, 0.5, 5.0, 0.1)], lanes=[], wide=wide, ambient=_amb(time), spin=spin)
    if spot == "chair": return dict(hero=(0, FY - 3.6, 0.1), zone=[(-9, 9, 0.5, 5.0, 0.1)], lanes=[], wide=wide, ambient=_amb(time), spin=spin)
    if spot == "rocks": return dict(hero=(cxs[6], FY - 4.8, 0.1), zone=[], lanes=[], wide=wide, ambient=_amb(time), spin=spin)
    if spot == "wall":
        wx = 130.0
        B.box((11, 0.5, 9), (wx, 4.2, 4.5), tex_mat("planks", "#B5803F", "#A27035", scale=1.3), 0.04, tag="wall")
        for r in range(5):                              # the same rollers, in wood: they stick out and she spins them by hand
            for k in range(5 if r % 2 else 4):
                px, pz = wx + (k - (1.5 if r % 2 == 0 else 2)) * 2.1, 1.5 + r * 1.6
                B.cyl(0.3, 1.9, (px, 3.0, pz), WOOD_D, n=10, rot=(math.pi / 2, 0, 0), solid=False)
                B.box((1.3, 0.22, 0.3), (px, 2.5, pz), WOOD, 0.04, rot=(0, rnd.uniform(-1.2, 1.2), 0), solid=False)
        B.box((2.4, 1.6, 1.1), (wx + 3.6, 1.6, 0.55), hay_m, 0.12, tag="hay")
        K.tree(B, (wx - 9, 7, 0), s=1.5, rnd=rnd); K.house(B, (wx + 13, 12, 0), w=6, d=5, h=4.2, night=night, rnd=rnd)
        return dict(hero=(wx, 0.4, 0.1), zone=[], lanes=[], wide=(wx, 4, 4.5), ambient=_amb(time))
    return dict(hero=(0, 0, 0.1), zone=[(-13, 13, 1.0, 6.5, 0.1)], lanes=[(0, 5, 0, -5)], wide=wide, ambient=_amb(time), spin=spin)


# ---------------------------------------------------------------- the fog bridge (guion fog_bridge.json, guionista 16-dic)
def _fog_mat(time, side=None, band=None):
    """Cheap fog card (hemeroteca 16-dic, 'fog cards'): emission + transparency, alpha from 3D noise in world space x a vertical
    fade, so stacked cards read as one fog bank. No volume shader, no light sampling (emission only)."""
    import bpy
    from build import _mats, _new_mat, hexcol
    key = f"fogcard:{time}:{side}:{band}"
    if key in _mats: return _mats[key]
    col, strength, a = {"day": ("#EEF2F6", 1.05, 0.5), "sunset": ("#F4D6C4", 0.95, 0.5), "night": ("#5A6480", 0.55, 0.42)}.get(time, ("#EEF2F6", 1.0, 0.5))
    m, nt, b = _new_mat(key)
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
    out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
    geo = nt.nodes.new("ShaderNodeNewGeometry"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Position"], sep.inputs[0])
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.045; nz.inputs["Detail"].default_value = 3.0
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    rmp = nt.nodes.new("ShaderNodeMapRange"); rmp.inputs["From Min"].default_value = 0.3; rmp.inputs["From Max"].default_value = 0.7
    rmp.inputs["To Min"].default_value = 0.35; rmp.inputs["To Max"].default_value = 1.0; nt.links.new(nz.outputs[0], rmp.inputs["Value"])
    b0, b1, t1, t0 = band or (None, None, 6.0, 15.0)      # band: (bottom clear, bottom full, top full, top clear) heights
    vz = nt.nodes.new("ShaderNodeMapRange"); vz.inputs["From Min"].default_value = t0; vz.inputs["From Max"].default_value = t1      # thins out above the booth
    nt.links.new(sep.outputs["Z"], vz.inputs["Value"])
    m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; nt.links.new(rmp.outputs[0], m1.inputs[0]); nt.links.new(vz.outputs[0], m1.inputs[1])
    if b0 is not None:      # a cloud layer in mid air (set_seesaw): also thins out towards its underside, no hard card edge below
        vb = nt.nodes.new("ShaderNodeMapRange"); vb.interpolation_type = "SMOOTHSTEP"; vb.inputs["From Min"].default_value = b0; vb.inputs["From Max"].default_value = b1
        nt.links.new(sep.outputs["Z"], vb.inputs["Value"])
        m1c = nt.nodes.new("ShaderNodeMath"); m1c.operation = "MULTIPLY"; nt.links.new(m1.outputs[0], m1c.inputs[0]); nt.links.new(vb.outputs[0], m1c.inputs[1]); m1 = m1c
    if side:      # (world axis, centre, half length): the bank thins out softly towards its two ends, no hard card edge
        ax, c0, half = side
        d = nt.nodes.new("ShaderNodeMath"); d.operation = "SUBTRACT"; nt.links.new(sep.outputs[ax.upper()], d.inputs[0]); d.inputs[1].default_value = c0
        ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; nt.links.new(d.outputs[0], ab.inputs[0])
        sf = nt.nodes.new("ShaderNodeMapRange"); sf.interpolation_type = "SMOOTHSTEP"; sf.inputs["From Min"].default_value = half
        sf.inputs["From Max"].default_value = half * 0.1; nt.links.new(ab.outputs[0], sf.inputs["Value"])
        m1b = nt.nodes.new("ShaderNodeMath"); m1b.operation = "MULTIPLY"; nt.links.new(m1.outputs[0], m1b.inputs[0]); nt.links.new(sf.outputs[0], m1b.inputs[1]); m1 = m1b
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.inputs[1].default_value = a; nt.links.new(m1.outputs[0], m2.inputs[0])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hexcol(col); em.inputs["Strength"].default_value = strength
    mix = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(m2.outputs[0], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    try: m.cycles.emission_sampling = 'NONE'
    except Exception: pass
    try: m.surface_render_method = 'BLENDED'
    except Exception: pass
    m.diffuse_color = hexcol(col, 0.5)
    _mats[key] = m
    return m


BR_PL, BR_N, BR_Y0, BR_W = 1.2, 100, 2.0, 6.0          # plank depth, planks, cliff edge of town A, deck width


def _plank_y(n):                                        # centre of plank n (1..100)
    return BR_Y0 + (n - 0.5) * BR_PL


def _sign_text(B, body, loc, size, color, face=-1, emit=0.25):
    """Real letters (Lilita One) on a board. face -1 = readable from -Y, +1 = from +Y. Placed through the Batch transform."""
    import bpy, fx as FX
    from mathutils import Matrix, Euler
    o = FX._text(body, size, color, emit=emit)
    o.data.align_y = 'CENTER'
    M = B.stack[-1] @ Matrix.Translation(loc) @ Matrix.Rotation(0.0 if face < 0 else math.pi, 4, 'Z') @ Euler((math.pi / 2, 0, 0)).to_matrix().to_4x4()
    o.matrix_world = M
    o["cv_sign"] = 1                  # director.declutter_tags keeps the number plates off readable set signs
    return o


def _bridge_town(B, rnd, e, dirn, mx, night, time):
    """One end of the bridge. e = cliff edge (y), dirn = -1 town A (towards -Y) / +1 town B, mx mirrors left-right, so B is
    A reflected through the bridge: from inside either town everything is in the same place (the point of the story)."""
    stone = tex_mat("bricks", "#B9B2A3", "#A8A092", scale=0.7, axis="y"); grey_roof = "#7F858F"
    ay = e + dirn * 1.0                                   # the stone arch at the head of the bridge
    for sx in (-1, 1): B.box((1.5, 1.5, 7.6), (sx * 4.4, ay, 3.8), stone, 0.06, tag="arch")
    B.box((10.6, 1.7, 1.6), (0, ay, 8.4), stone, 0.08, solid=False)
    B.box((9.2, 0.35, 2.2), (0, ay + dirn * 0.95, 8.4), "#F2E3C2", 0.05, solid=False)       # the board on the town side of the arch
    B.box((9.5, 0.3, 2.45), (0, ay + dirn * 0.85, 8.4), WOOD_D, 0.05, solid=False)
    _sign_text(B, "1 PLANK = 1 COIN", (0, ay + dirn * 1.16, 8.4), 1.15, "#3A2A1E", face=dirn)
    for sx in (-1, 1):                                    # lanterns on the arch
        B.box((0.6, 0.6, 0.8), (sx * 4.4, ay + dirn * 0.9, 6.4), mat("#FFE28A", emit=6 if night else 1.0), 0.05, solid=False)
        if night: K.point((sx * 4.4, ay + dirn * 2.0, 6.4), "#FFD08A", 600, 0.5)
    # the quarry: a heap of grey stones and a few cut blocks
    qx, qy = -11.0 * mx, e + dirn * 9.0
    for k in range(14):
        K.rock(B, (qx + rnd.uniform(-3.2, 3.2), qy + rnd.uniform(-2.4, 2.4), (k // 5) * 0.55), s=rnd.uniform(1.0, 1.9), color=("#8C8F96", "#9A9DA4", "#7E8189")[k % 3])
    for k in range(4): B.box((1.2, 1.2, 1.2), (qx + mx * (4.6 + (k % 2) * 1.3), qy + dirn * (-1.0 + (k // 2) * 1.4), 0.6 + (0 if k < 3 else 1.2)), "#A4A7AE", 0.08, tag="rock")
    # houses: a U around the plaza, all with grey roofs
    rows = [(x, e + dirn * 7.5) for x in (-34, -23, 23, 34)] + [(x, e + dirn * 19.0) for x in (-30, 30)] + [(x, e + dirn * 40.0) for x in (-26, -13, 0, 13, 26)]
    walls = ("#E8DCC6", "#D9CDB8", "#E4D6BC", "#CFC4B0")
    for k, (x, y) in enumerate(rows):
        K.house(B, (x * mx, y, 0), w=5.5, d=5, h=4.6, wall=walls[k % 4], roof=grey_roof, rz=0.0 if dirn < 0 else math.pi, night=night, rnd=random.Random(k * 13 + 5), s=1.9)
    for sx in (-1, 1): K.lamp_post(B, (sx * 7.2, ay + dirn * 3.0, 0), night=night)
    for k in range(6): K.tree(B, (mx * rnd.choice((-1, 1)) * rnd.uniform(44, 60), e + dirn * rnd.uniform(5, 45), 0), s=1.6, rnd=rnd)


def set_bridge(sc, B, time="day", seed=0, opts=None):
    """The fog bridge: a canyon, a rope bridge of 100 numbered planks, the keeper's booth at plank 50 with two windows and a
    chimney, and at each end the same stone town ('1 PLANK = 1 COIN'). opts['fog'] (default True) hides the middle of the bridge
    in a bank of fog cards; without fog the chimney wears a stone and both towns see each other.
    opts['spot']: 'gate' (default: plaza of town A, the arch and the bridge into the fog behind) | 'far' (the whole canyon from
    the side, NOBODY on screen) | 'plank' (on the bridge at plank 44, numbers legible, fog all around) | 'booth' (in front of
    window A of the booth) | 'roof' (on top of the booth by the chimney) | 'other' (plaza of town B, looking into the town)."""
    import bpy
    rnd = random.Random(seed); night = time == "night"; o = opts or {}
    spot = o.get("spot") or "gate"; fog = o.get("fog") is not False
    K.outdoor_light(sc, time)
    Y1 = BR_Y0 + BR_N * BR_PL; BY = _plank_y(50); DEPTH = 46.0
    far = spot == "far"
    with B.at((0, 0, 0), rz=(-math.pi / 2 if far else 0.0)):          # 'far': the whole canyon turned side-on to the lens (it looks +Y): the bridge runs x=2..122
        rock = tex_mat("noise", "#9C8F7E", "#86796A", scale=2.0); grass = tex_mat("noise", "#83C46E", "#72B460", scale=6)
        for (ya, yb) in ((-420.0, BR_Y0), (Y1, Y1 + 420.0)):           # the two cliffs: rock body, grass on top
            B.box((900, yb - ya, DEPTH), (0, (ya + yb) / 2, -DEPTH / 2 - 0.02), rock, 0, solid=False)
            B.box((900, yb - ya - 0.6, 0.3), ((0), (ya + yb) / 2 + (0.3 if ya < 0 else -0.3) * 0, -0.13), grass, 0, solid=False)
            for k in range(40):                                        # ledges and boulders on the cliff face
                cy = BR_Y0 if ya < 0 else Y1; sgn = -1 if ya < 0 else 1
                B.box((rnd.uniform(4, 12), rnd.uniform(1, 3), rnd.uniform(1.5, 5)), (rnd.uniform(-160, 160), cy + sgn * rnd.uniform(-0.6, 0.8), -rnd.uniform(3, DEPTH - 4)),
                      mat(shade("#8F8272", rnd.uniform(0.8, 1.05)), rough=0.95), 0.2, solid=False)
        B.box((900, Y1 - BR_Y0 + 2, 2), (0, (BR_Y0 + Y1) / 2, -DEPTH - 1), tex_mat("noise", "#6E6458", "#5F564B", scale=3), 0, solid=False)
        B.box((900, 9, 0.3), (0, (BR_Y0 + Y1) / 2 + 12, -DEPTH + 0.2), mat("#4F8FC0", rough=0.2), 0, solid=False)      # the river far below
        for k in range(30): K.rock(B, (rnd.uniform(-150, 150), rnd.uniform(BR_Y0 + 6, Y1 - 6), -DEPTH), s=rnd.uniform(3, 7), color="#7A6F62")
        # ---- the deck: 100 planks, two stringers, posts every 5 planks, two rope rails
        wood = ("#B9864E", "#A9773F", "#C29158", "#9F6E3A")
        for n in range(1, BR_N + 1):
            B.box((BR_W, BR_PL - 0.1, 0.24), (0, _plank_y(n), -0.14), wood[(n * 7) % 4], 0.03, rz=rnd.uniform(-0.012, 0.012), solid=False)
        for sx in (-1, 1):
            B.box((0.45, Y1 - BR_Y0 + 2, 0.55), (sx * (BR_W / 2 - 0.4), (BR_Y0 + Y1) / 2, -0.55), WOOD_D, 0.03, solid=False)
            for n in range(0, BR_N + 1, 5):
                if 45 < n < 56: continue                               # the platform round the booth has its own rail
                B.box((0.28, 0.28, 2.3), (sx * (BR_W / 2 - 0.15), BR_Y0 + n * BR_PL, 1.0), WOOD_D, 0.03, tag="rail")
            for z in (1.1, 2.05):
                B.box((0.1, Y1 - BR_Y0, 0.1), (sx * (BR_W / 2 - 0.15), (BR_Y0 + Y1) / 2, z), "#D8C9A3", 0, solid=False)
        # painted numbers, readable from the A side: every tenth plank and every plank from 40 to 60
        with_n = sorted(set(range(10, 101, 10)) | set(range(40, 61)))
        for n in with_n:
            ds = str(n); dh = 0.78; dw = 0.55; x0 = -BR_W / 2 + 1.0
            for i, ch in enumerate(ds):
                with B.at((x0 + i * dw, _plank_y(n) - 0.02, 0.0), rot=(-math.pi / 2, 0, 0)):
                    K.digit7(B, int(ch), (0, 0, 0), h=dh, color="#F4F1E8", t=0.1)
        # ---- the platform and the keeper's booth at plank 50
        P0, P1 = _plank_y(46) - BR_PL / 2, _plank_y(55) + BR_PL / 2
        for sx in (-1, 1):
            B.box((5.2, P1 - P0, 0.26), (sx * (BR_W / 2 + 2.6), (P0 + P1) / 2, -0.15), "#A9773F", 0.03, solid=False)
            for y in (P0 + 0.2, (P0 + P1) / 2, P1 - 0.2): B.box((0.3, 0.3, 2.3), (sx * (BR_W / 2 + 5.0), y, 1.0), WOOD_D, 0.03, tag="rail")
            B.box((0.1, P1 - P0, 0.1), (sx * (BR_W / 2 + 5.0), (P0 + P1) / 2, 2.05), "#D8C9A3", 0, solid=False)
        bw, bd, bh = 4.6, 4.0, 4.8; wallc = tex_mat("planks", "#5E4632", "#523C2A", scale=0.8, axis="y")
        for sy in (-1, 1):                                             # front (A) and back (B) walls, each with a window and a counter
            y = BY + sy * (bd / 2 - 0.15)
            B.box((bw, 0.3, 2.0), (0, y, 1.0), wallc, 0.03, tag="booth"); B.box((bw, 0.3, 1.2), (0, y, bh - 0.6), wallc, 0.03, tag="booth")
            for sx in (-1, 1): B.box((0.9, 0.3, 1.6), (sx * (bw / 2 - 0.45), y, 2.8), wallc, 0.03, tag="booth")
            B.box((3.0, 0.9, 0.14), (0, y + sy * 0.3, 2.05), "#C29158", 0.03, solid=False)                  # the counter
            B.cyl(0.32, 0.5, (0.85, y + sy * 0.35, 2.37), mat("#FFC93B", rough=0.3, metal=0.8), n=14, solid=False)      # the money box
            B.box((0.3, 0.05, 0.06), (0.85, y + sy * 0.35, 2.63), "#3A2A1E", 0, solid=False)
            B.box((2.9, 0.4, 0.25), (0, y + sy * 0.25, 3.72), "#3B6E4F", 0.03, solid=False)                  # window header
        for sx in (-1, 1): B.box((0.3, bd, bh), (sx * (bw / 2 - 0.15), BY, bh / 2), wallc, 0.03, tag="booth")
        B.box((bw + 0.8, bd + 0.8, 0.36), (0, BY, bh + 0.18), "#3B6E4F", 0.05, tag="roof")
        B.block(-bw / 2, bw / 2, BY - bd / 2, BY + bd / 2, 0, bh, tag="booth")
        sack = mat("#B08A5A", rough=0.9)
        for sx in (-1, 1):                                             # shelves full of the coin bags he never delivered
            for z in (1.0, 2.1, 3.2):
                B.box((0.5, bd - 0.8, 0.08), (sx * (bw / 2 - 0.55), BY, z), WOOD_D, 0, solid=False)
                for k in range(5):
                    yy = BY - bd / 2 + 0.75 + k * 0.62
                    B.sphere(0.24, (sx * (bw / 2 - 0.55), yy, z + 0.26), sack, scale=(1, 1, 1.15), n=8, solid=False)
                    B.cyl(0.07, 0.12, (sx * (bw / 2 - 0.55), yy, z + 0.55), "#6B4A2B", n=6, solid=False)
        cx, cy = 1.25, BY + 0.7                                        # the chimney the fog comes out of
        B.box((0.95, 0.95, 2.1), (cx, cy, bh + 1.2), tex_mat("bricks", "#9A5A43", "#87503B", scale=0.5, axis="y"), 0.04, tag="chimney")
        B.box((1.15, 1.15, 0.25), (cx, cy, bh + 2.3), "#6E4031", 0.03, solid=False)
        if fog:
            fm = _fog_mat(time)
            for k in range(6): B.sphere(0.55 + k * 0.32, (cx + 0.15 * k, cy + 0.1 * k, bh + 2.9 + k * 0.85), fm, n=10, solid=False)
        else:
            K.rock(B, (cx - 0.3, cy, bh + 2.42), s=0.75, color="#8C8F96")
        # ---- both towns
        _bridge_town(B, rnd, BR_Y0, -1, 1, night, time)
        _bridge_town(B, rnd, Y1, 1, -1, night, time)
        # ---- the fog bank: vertical cards across the canyon from plank ~30 to ~70 (and a pocket of clear air around the hero)
        if fog:
            fm = _fog_mat(time)
            hy = {"plank": _plank_y(44), "booth": BY - bd / 2 - 2.6, "roof": BY}.get(spot)
            if far:                                                   # seen from the side: the cards face the lens (local -X)
                fs = _fog_mat(time, side=("x", (_plank_y(30) + _plank_y(70)) / 2, (_plank_y(70) - _plank_y(30)) / 2 + 8))
                for k in range(4): B.box((0.02, _plank_y(70) - _plank_y(30) + 16, 62), (-24 + k * 16.0, (_plank_y(30) + _plank_y(70)) / 2, -16), fs, 0, solid=False)
            for k in range(0 if far else 9):
                y = _plank_y(30) + k * (_plank_y(70) - _plank_y(30)) / 8
                if hy is not None and hy - 22.0 < y < hy + 3.5: continue      # ci-test 49790391508: a card still fell between lens and keeper
                B.box((150, 0.02, 64), (0, y, -32 + 15), fm, 0, solid=False)
            if hy is not None:                                       # inside the fog: thin cards hug the clear pocket left and right
                for sx in (-1, 1): B.box((0.02, 22, 30), (sx * 10.5, hy - 4, 3), fm, 0, solid=False)
            sc["cv_transp"] = 22                                    # every card is a thin box = 2 transparent hits; read by render_settings
    _sky_dressing(B, rnd, time, hills=False, n_clouds=10); K.mountains(B, rnd, y=340, n=8, color="#8FA3C4")
    amb = _amb(time)
    if far:      # rotated world: the bridge runs along -X from x=-2 to x=-122; the lens sits far in front of its middle
        mid = (BR_Y0 + Y1) / 2
        return dict(hero=(mid, -72.0, 12.0), zone=[], lanes=[], wide=(mid, 0, -4.0), ambient=amb, hide_hero=True, climb=True, force_kind="wide")
    if spot == "plank":
        return dict(hero=(0.4, _plank_y(44), 0.1), zone=[], lanes=[], wide=(0, _plank_y(60), 2.0), ambient=amb, narrow=True)
    if spot == "booth":
        return dict(hero=(0, BY - bd / 2 - 2.6, 0.1), zone=[(-7.6, -3.4, BY - bd / 2 - 3.6, BY - bd / 2 - 0.8, 0.1), (3.4, 7.6, BY - bd / 2 - 3.6, BY - bd / 2 - 0.8, 0.1)],
                    lanes=[(0, _plank_y(40), 0, BY - bd / 2 - 2.6)], wide=(0, BY, 3.0), ambient=amb)
    if spot == "roof":
        return dict(hero=(-0.7, BY - 0.5, bh + 0.38), zone=[], lanes=[], wide=(0, BY + 20, 3.0), ambient=amb, climb=True)
    if spot == "other":
        hy = Y1 + 24.0
        return dict(hero=(0, hy, 0.1), zone=[(-12, 12, hy + 2.5, hy + 7.5, 0.1)], lanes=[(0, hy - 12, 0, hy)], wide=(0, Y1 + 40, 3.0), ambient=amb,
                    strolls=[(hy + 8.5, -14.0, 14.0, 0.1)])      # 17-dic: people of the other town walking past behind the crowd
    hy = BR_Y0 - 9.0
    return dict(hero=(0, hy, 0.1), zone=[(-10, -2.4, hy + 2.0, BR_Y0 - 2.2, 0.1), (2.4, 10, hy + 2.0, BR_Y0 - 2.2, 0.1)],
                lanes=[(0, hy - 10, 0, hy)], wide=(0, _plank_y(40), 3.0), ambient=amb)


# ---------------------------------------------------------------- the sun clock (guion sun_hand.json, guionista 16-dic 14:20)
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
MONTH_NAMES = ("JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER")
CK_R, CK_HZ, CK_HL, CK_HERO, CK_ARCH = 84.0, 17.0, 70.0, 74.0, 68.0      # disc radius, hand height, hand tip, hero radius, arch radius
CK_HOUSES = (40.0, 47.5, 55.0, 62.5)


def _month_k(v, default=None):
    v = str(v or "").strip().lower()[:3]
    return MONTHS.index(v) if v in MONTHS else default


def _clock_theta(k):                                    # outward direction of street k: January at twelve o'clock, then clockwise
    return math.pi / 2 - k * math.pi / 6


def _gear(B, loc, s=1.0, color="#B08D57", lean=0.0, ang=0.0):
    """A clock gear around local Z (fx.spinners maker): rim, 16 teeth, 4 spokes, hub."""
    m = mat(color, rough=0.35, metal=0.85); d = mat(shade(color, 0.7), rough=0.4, metal=0.8)
    with B.at(loc, rot=(ang - math.pi / 2, 0, 0)):
        B.cyl(1.0 * s, 0.3 * s, (0, 0, 0), m, n=32, solid=False)
        for k in range(16):
            a = k * math.pi / 8
            B.box((0.26 * s, 0.3 * s, 0.3 * s), (1.08 * s * math.cos(a), 1.08 * s * math.sin(a), 0), m, 0.02, rz=a + math.pi / 2, solid=False)
        B.cyl(0.24 * s, 0.42 * s, (0, 0, 0.02), d, n=14, solid=False)
        for k in range(4): B.box((1.5 * s, 0.14 * s, 0.34 * s), (0, 0, 0.03), d, 0.01, rz=k * math.pi / 4, solid=False)


def _clock_street(B, rnd, k, night, wheat, roof_spot):
    """One month street, in its own frame: local -Y = outwards (the arch end), x = across. Houses face the road."""
    name = MONTHS[k]
    wallc, roofc = {"feb": (("#CFCDC9", "#C2C0BC"), "#8E9098"), "jul": (("#F4D98C", "#F2C66B"), "#E07A2E"),
                    "dec": (("#B3202A", "#E3B341"), "#7A1218")}.get(name, ((PAL[k % 6], shade(PAL[(k + 3) % 6], 1.1)), ("#C8553D", "#3F6FB5", "#5E9E4B", "#8A5AA8")[k % 4]))
    if name == "feb" and wheat: wallc = ("#E9E2D2", "#DCD3BF")
    B.box((6.0, CK_R - 9.0, 0.06), (0, -(CK_R + 9.0) / 2, 0.03), tex_mat("noise", "#A9A49A", "#9A958B", scale=1.5), 0, solid=False)      # the road
    for i, r in enumerate(CK_HOUSES):
        for side in (-1, 1):
            if roof_spot and side == 1 and i == 1:     # the flat roof the hero watches the hand from
                B.box((7.0, 6.6, 7.4), (side * 7.4, -r, 3.7), tex_mat("bricks", wallc[0], shade(wallc[0], 0.92), scale=0.9, axis="y"), 0.05, tag="house")
                B.box((7.4, 7.0, 0.3), (side * 7.4, -r, 7.45), "#9A968E", 0.03, solid=False)
                for sx in (-1, 1): B.box((0.3, 7.0, 0.8), (side * 7.4 + sx * 3.55, -r, 7.9), "#8A867E", 0.02, solid=False)
                B.box((1.0, 0.15, 2.2), (side * 7.4 - 3.55, -r, 1.1), "#5E4632", 0.02, solid=False)
                continue
            K.house(B, (side * 7.4, -r, 0), w=5.5, d=5, h=4.6, wall=wallc[(i + side) % 2], roof=roofc, rz=(-math.pi / 2 if side > 0 else math.pi / 2),
                    night=False, rnd=random.Random(k * 31 + i * 7 + side), s=1.15)
    # the crop beds along the road (the point of the story is to compare them)
    soil = tex_mat("noise", "#5B4636", "#4E3B2D", scale=2)
    for side in (-1, 1): B.box((1.4, 28.0, 0.25), (side * 3.75, -52.0, 0.12), soil, 0.02, solid=False)
    crop = "wheat" if (name == "dec" or (name == "feb" and wheat)) else {"feb": "mush", "jul": "sun"}.get(name, "green")
    for side in (-1, 1):
        for j in range(14):
            y = -39.0 - j * 2.0; x = side * (3.75 + rnd.uniform(-0.2, 0.2))
            if crop == "mush":
                for q in range(2):
                    xx, yy = x + rnd.uniform(-0.4, 0.4), y + q * 1.0; hh = rnd.uniform(0.35, 0.8)
                    B.cyl(0.13, hh, (xx, yy, 0.25 + hh / 2), "#EFE9DD", n=8, solid=False)
                    B.sphere(rnd.uniform(0.32, 0.5), (xx, yy, 0.25 + hh), mat(("#E9E2D3", "#D8CDBA", "#F4F0E8")[q], rough=0.8), scale=(1, 1, 0.5), n=10, solid=False)
            elif crop == "sun":
                if j % 2: continue
                hh = rnd.uniform(7.0, 8.6)
                B.cyl(0.16, hh, (x, y, hh / 2), "#4E8A3A", n=8, solid=False)
                for lz in (0.35, 0.6): B.box((1.2, 0.5, 0.08), (x + side * 0.5, y, hh * lz), "#5FA048", 0.02, rot=(0, side * 0.4, 0), solid=False)
                with B.at((x, y - 0.25, hh), rot=(math.pi / 2 + 0.25, 0, 0)):
                    for p in range(12): B.box((0.5, 0.75, 0.08), (0.95 * math.cos(p * math.pi / 6), 0.95 * math.sin(p * math.pi / 6), 0), "#FFC928", 0.02, rz=p * math.pi / 6 - math.pi / 2, solid=False)
                    B.cyl(0.78, 0.22, (0, 0, 0.05), "#6B3E1E", n=16, solid=False)
            elif crop == "wheat":
                hh = 5.2 if name == "dec" else 3.0
                for q in range(5):
                    xx, yy = x + rnd.uniform(-0.55, 0.55), y + rnd.uniform(-0.8, 0.8); h2 = hh * rnd.uniform(0.85, 1.05)
                    B.box((0.09, 0.09, h2), (xx, yy, h2 / 2), "#D9AE45", 0, rot=(rnd.uniform(-0.08, 0.08), rnd.uniform(-0.08, 0.08), 0), solid=False)
                    B.box((0.24, 0.24, 0.75), (xx, yy, h2 + 0.3), "#F2C94C", 0.05, solid=False)
            else:
                B.box((0.9, 0.9, 0.6), (x, y, 0.55), mat(("#5FA048", "#6DB65E")[j % 2], rough=0.9), 0.2, solid=False)
    if name == "dec":                                   # December eats: tables with bread in front of the houses
        for y in (-44.0, -58.0):
            for side in (-1, 1):
                B.box((1.6, 2.6, 0.18), (side * 5.6, y, 1.35), "#8A5A33", 0.03, solid=False)
                for lx in (-0.5, 0.5): B.box((0.15, 0.15, 1.3), (side * 5.6 + lx, y, 0.65), WOOD_D, 0, solid=False)
                for q in range(3): B.sphere(0.34, (side * 5.6, y - 0.8 + q * 0.8, 1.6), mat("#C98A3E", rough=0.7), scale=(1.4, 0.8, 0.65), n=10, solid=False)
    # the month arch at the end of the street, its name readable from outside
    stone = tex_mat("bricks", "#B9B2A3", "#A8A092", scale=0.7, axis="y")
    for sx in (-1, 1): B.box((1.2, 1.2, 8.0), (sx * 4.6, -CK_ARCH, 4.0), stone, 0.05, tag="arch")
    B.box((10.8, 1.3, 1.3), (0, -CK_ARCH, 8.6), stone, 0.06, solid=False)
    B.box((10.0, 0.25, 2.3), (0, -CK_ARCH - 0.7, 8.6), {"feb": "#E9E7E2", "jul": "#FFD54A", "dec": "#E3B341"}.get(name, "#F2E3C2"), 0.05, solid=False)
    B.box((9.4, 0.3, 1.8), (0, -CK_ARCH - 0.8, 8.6), "#262833", 0.04, solid=False)      # dark board: pale letters stay legible under the lamp (still 16-dic)
    _sign_text(B, MONTH_NAMES[k], (0, -CK_ARCH - 1.0, 8.6), 1.2 if len(MONTH_NAMES[k]) < 8 else 0.95, {"feb": "#F4F1EA", "jul": "#FFD54A", "dec": "#FFC93B"}.get(name, "#FFE7A3"), face=-1, emit=0.9)


def _clock_world(B, rnd, sun_k, night, wheat, roof_k=None):
    """The whole clock in its own coordinates: tower at the origin, street k outward along _clock_theta(k)."""
    import bpy
    B.cyl(CK_R, 0.3, (0, 0, -0.1), tex_mat("noise", "#8C877D", "#7E796F", scale=3), n=72, solid=False)
    for k in range(12):
        th = _clock_theta(k)
        with B.at((0, 0, 0), rz=th + math.pi / 2):
            _clock_street(B, rnd, k, night, wheat and k == 1, roof_k == k)
        bnd = th + math.pi / 12                         # the low wall between two streets
        B.box((CK_R - 9.0, 0.6, 1.1), (((CK_R + 9.0) / 2) * math.cos(bnd), ((CK_R + 9.0) / 2) * math.sin(bnd), 0.55), "#9D978B", 0.04, rz=bnd, solid=False)
    # ---- the tower: square base with the law carved on every side, a twelve-sided drum with the months, a roof
    stone = tex_mat("bricks", "#B5AE9F", "#A39C8E", scale=0.6, axis="y")
    B.box((14, 14, 14), (0, 0, 7), stone, 0.08, tag="tower")
    for q in range(4):
        with B.at((0, 0, 0), rz=q * math.pi / 2):
            B.box((12.4, 0.3, 3.6), (0, -7.05, 10.4), "#5A5550", 0.04, solid=False)
            _sign_text(B, "SHORT MONTH,", (0, -7.3, 11.2), 1.15, "#F3E7C8", face=-1, emit=0.5)
            _sign_text(B, "SHORT SUN", (0, -7.3, 9.6), 1.15, "#F3E7C8", face=-1, emit=0.5)
            B.box((2.4, 0.3, 3.6), (0, -7.05, 1.8), "#4A3A2C", 0.03, solid=False)            # a door
    B.cyl(6.6, 17.0, (0, 0, 22.5), stone, n=12, solid=False)
    for k in range(12):
        th = _clock_theta(k)
        with B.at((0, 0, 0), rz=th + math.pi / 2):
            B.box((2.8, 0.25, 1.3), (0, -6.45, 26.0), "#2E3140" if k != 1 else "#5A5550", 0.03, solid=False)
            _sign_text(B, MONTHS[k].upper(), (0, -6.62, 26.0), 0.8, "#FFE7A3", face=-1, emit=0.8)
    B.cyl(7.6, 7.0, (0, 0, 34.5), "#5C4A6E", r2=0.3, n=12, solid=False)
    # ---- the hand: a walkable beam from the drum to the lamp, over the street of `sun_k`
    th = _clock_theta(sun_k)
    with B.at((0, 0, 0), rz=th + math.pi / 2):
        L = CK_HL - 6.2
        B.box((2.2, L, 0.7), (0, -(6.2 + CK_HL) / 2, CK_HZ - 0.35), tex_mat("planks", "#6E5A44", "#5E4C38", scale=1.0), 0.04, tag="hand")
        for sx in (-1, 1):
            B.box((0.12, L, 0.12), (sx * 1.0, -(6.2 + CK_HL) / 2, CK_HZ + 0.75), "#C9A646", 0, solid=False)
            for j in range(0, int(L), 6): B.box((0.12, 0.12, 0.75), (sx * 1.0, -6.6 - j, CK_HZ + 0.37), "#C9A646", 0, solid=False)
        B.box((2.6, L * 0.55, 0.3), (0, -6.2 - L * 0.275, CK_HZ - 0.85), "#3A3A44", 0.03, solid=False)      # the counterweight rib under it
        lx, ly, lz = 0.0, -CK_HL, CK_HZ - 4.2
        B.box((0.3, 0.3, 3.2), (lx, ly, CK_HZ - 2.0), "#C9A646", 0, solid=False)
        B.cyl(3.3, 1.6, (lx, ly, lz + 1.3), mat("#B8872E", rough=0.3, metal=0.9), r2=1.2, n=20, solid=False)      # the brass shade
        B.sphere(2.3, (lx, ly, lz), emissive("#FFE6A0", 9.0), n=18, solid=False)
        world = B.world((lx, ly, lz - 2.5)); foot = B.world((lx, ly, 0.0))
    K.spot(world, foot, "#FFE2B0", 15000, size=2.1, blend=0.55)
    K.point(world, "#FFD89A", 2500, 2.0)


def set_clock(sc, B, time="night", seed=0, opts=None):
    """The sun clock (sun_hand.json): a disc town of twelve month-streets around a stone tower; the sun is a lamp at the tip of a
    giant clock hand. opts: 'spot' = a month ('feb', 'jul', 'dec'... in the middle of that street, its arch behind the hero) |
    'far' (the whole clock from high up, NOBODY on screen) | 'roof' (flat roof of a February house) | 'hand' (standing on the beam,
    streets below) | 'gears' (inside the tower: twelve gears, February's tiny). 'sun' = the month the hand is over (it lights that
    street only); 'lit' = the hero stands under the lamp (sun defaults to his street); 'wheat' = February grows wheat (the ending);
    'jam' = a loaf stuck between the gears (they stop)."""
    rnd = random.Random(seed); o = opts or {}; night = time == "night"
    spot = str(o.get("spot") or "feb").lower()
    K.outdoor_light(sc, time)
    B.box((1600, 1600, 0.4), (0, 0, -0.45), tex_mat("noise", "#4E7A45", "#466F3E", scale=7), 0, solid=False)
    home = _month_k(spot, 1)
    sun_k = _month_k(o.get("sun"))
    if sun_k is None: sun_k = home if o.get("lit") else (home + 6) % 12
    wheat = bool(o.get("wheat"))
    amb = _amb(time, night=())
    if spot == "gears":
        gx = 420.0
        wall = tex_mat("bricks", "#7C7468", "#6E675C", scale=0.6, axis="y")
        B.box((16, 10, 0.3), (gx, 2.0, -0.15), tex_mat("planks", "#5E4C38", "#544331", scale=1.0), 0, solid=False)
        B.box((16, 0.6, 9), (gx, 7.3, 4.5), wall, 0.03, tag="wall")
        for sx in (-1, 1): B.box((0.6, 10, 9), (gx + sx * 8.3, 2.0, 4.5), wall, 0.03, tag="wall")
        B.box((16.6, 10.6, 0.5), (gx, 2.0, 9.2), "#3E342A", 0.02, solid=False)
        for x in (-5.0, 0.0, 5.0): B.box((0.5, 10, 0.5), (gx + x, 2.0, 8.7), WOOD_D, 0.02, solid=False)
        spin = []; jam = bool(o.get("jam"))
        for k in range(12):
            row, i = divmod(k, 6); x = gx + (i - 2.5) * 2.45; z = 2.3 + row * 3.0
            s = 0.3 if k == 1 else 1.0
            B.box((0.5, 0.5, 0.6), (x, 6.75, z), "#3A332B", 0.02, solid=False)              # the axle in the wall
            with B.at((0, 0, 0)): _sign_text(B, MONTHS[k].upper(), (x, 6.9, z + 1.5), 0.42, "#E8DCC0" if k != 1 else "#FFD54A", face=-1, emit=0.4)
            spin.append(dict(loc=(x, 6.55, z), rot=(math.pi / 2, 0, 0), s=s, color="#B08D57" if k != 1 else "#C9C2B0", phase=rnd.uniform(0, 6.3),
                             speed=0.0 if jam else (1 if (i + row) % 2 else -1) * (0.35 / s)))
        fx_, fz = gx + (1 - 2.5) * 2.45, 2.3
        for q in range(26):                             # the filings under the little gear
            B.box((0.06, 0.06, 0.02), (fx_ + rnd.uniform(-1.0, 1.0), 6.0 - rnd.uniform(0, 1.4), 0.02), emissive("#E8E2D0", 1.5), 0, rz=rnd.uniform(0, 3), solid=False)
        if jam: B.sphere(0.36, (fx_ + 0.75, 6.35, fz + 0.35), mat("#C98A3E", rough=0.7), scale=(1.5, 0.8, 0.7), n=10, solid=False)
        B.box((3.4, 1.6, 0.2), (gx + 5.0, 4.8, 1.8), WOOD, 0.03, tag="bench")
        for sx in (-1, 1): B.box((0.2, 1.4, 1.7), (gx + 5.0 + sx * 1.5, 4.8, 0.85), WOOD_D, 0, solid=False)
        B.cyl(0.25, 0.5, (gx + 4.4, 4.7, 2.15), "#8C8F96", n=8, solid=False)
        B.box((0.35, 0.35, 0.6), (gx - 6.0, 2.6, 6.6), mat("#FFD27A", emit=6.0), 0.04, solid=False)          # the lantern
        B.box((0.06, 0.06, 2.0), (gx - 6.0, 2.6, 7.9), "#2B2B30", 0, solid=False)
        K.point((gx - 6.0, 2.6, 6.4), "#FFC67A", 1400, 0.4); K.point((gx + 2.0, -3.0, 5.0), "#9FB4FF", 350, 2.0)
        return dict(hero=(gx - 1.2, 3.2, 0.0), zone=[], lanes=[(gx + 6.0, 1.0, gx - 1.2, 3.2)], wide=(gx, 6.0, 3.5), ambient=[], spin=spin, spin_maker="gear")
    if spot == "far":
        rz0 = (-math.pi / 2 + 0.38) - _clock_theta(sun_k)      # the lit street comes towards the lens, a little to the right
        with B.at((0, 0, 0), rz=rz0): _clock_world(B, rnd, sun_k, night, wheat)
        _sky_dressing(B, rnd, time, hills=False, n_clouds=8); K.mountains(B, rnd, y=330, n=8, color="#4E5E86" if night else "#8FA3C4")
        return dict(hero=(0, -86.0, 68.0), zone=[], lanes=[], wide=(0, 102.0, -66.6), ambient=amb, hide_hero=True, climb=True, force_kind="wide")
    if spot == "hand":
        th = _clock_theta(sun_k)
        with B.at((-36.0, 0, 0), rz=-th): _clock_world(B, rnd, sun_k, night, wheat)
        _sky_dressing(B, rnd, time, hills=False, n_clouds=8); K.mountains(B, rnd, y=330, n=8, color="#4E5E86" if night else "#8FA3C4")
        return dict(hero=(0.0, 0.0, CK_HZ + 0.02), zone=[], lanes=[], wide=(-20.0, 60.0, 6.0), ambient=amb, climb=True, narrow=True)
    roof = spot == "roof"
    k = 1 if roof else home
    th = _clock_theta(k)
    hr = CK_HOUSES[1] if roof else CK_HERO
    with B.at((-7.4 + 1.2 if roof else 0.0, hr, 0), rz=-(th + math.pi / 2)): _clock_world(B, rnd, sun_k, night, wheat, roof_k=1 if roof else None)
    _sky_dressing(B, rnd, time, hills=False, n_clouds=8); K.mountains(B, rnd, y=330, n=8, color="#4E5E86" if night else "#8FA3C4")
    if roof:
        return dict(hero=(0.0, 0.0, 7.62), zone=[], lanes=[], wide=(-6.0, 40.0, 10.0), ambient=amb, climb=True)
    return dict(hero=(0, 0, 0.1), zone=[(-9, -2.4, 1.5, 4.5, 0.1), (2.4, 9, 1.5, 4.5, 0.1)], lanes=[(0, -10, 0, 0)], wide=(0, 40, 6.0), ambient=amb)


# ---------------------------------------------------------------- the giant seesaw (guion seesaw_town.json, guionista 17-dic 03:44)
SS_N, SS_W, SS_A = 200, 16.0, math.radians(17.0)       # steps (1 m each, horizontal), width, tilt
SS_RISE = math.tan(SS_A)
SS_PZ = 0.4 + 99.5 * SS_RISE                            # height of the pivot: step 1 sits just above the mud when tilted
SS_BELL, SS_MID = (57, 63), (94, 106)                   # flat landings (characters stand level on them)


def _ss_y(k): return k - 100.5                           # centre of step k (1..200)


def _ss_z(k, r): return SS_PZ + _ss_y(k) * r              # top of step k


def _ss_strut(B, p0, p1, w, col):
    """A plank/beam from p0 to p1 (in the y-z plane), w = (width, thickness)."""
    dy, dz = p1[1] - p0[1], p1[2] - p0[2]; L = math.hypot(dy, dz)
    B.box((w[0], L, w[1]), ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2), col, 0.03, rot=(math.atan2(dz, dy), 0, 0), solid=False)


def _ss_world(B, rnd, tilt, time, spot, stampede=0):
    """The seesaw in its own coordinates: step k centred at y = k-100.5, the low end (step 1) at -Y, pivot at y=0."""
    r = SS_RISE if tilt else 0.0; night = time == "night"
    wood = ("#B9864E", "#A9773F", "#C29158", "#9F6E3A")
    land = {k: L for L in (SS_BELL, SS_MID) for k in range(L[0], L[1] + 1)}
    # ---- the steps: each one a block (top flat), so people stand level; the two landings are single flat platforms
    for k in range(1, SS_N + 1):
        if k in land: continue
        h = r + 1.6
        B.box((SS_W, 1.0 - 0.04, h), (0, _ss_y(k), _ss_z(k, r) - h / 2), wood[(k * 7) % 4], 0.03, solid=False)
    for (a, b) in (SS_BELL, SS_MID):
        n = b - a + 1; zc = _ss_z((a + b) / 2.0, r); h = n / 2 * r + r + 1.6
        B.box((SS_W, n * 1.0 - 0.04, h), (0, (_ss_y(a) + _ss_y(b)) / 2, zc - h / 2), "#B07E46", 0.03, solid=False)
    # the plank's underside (a long beam under all the steps) and its iron edge bands
    y0, y1 = _ss_y(1) - 0.5, _ss_y(SS_N) + 0.5
    off = r + 1.6 + 0.4
    _ss_strut(B, (0, y0, SS_PZ + y0 * r - off), (0, y1, SS_PZ + y1 * r - off), (SS_W + 0.6, 1.2), tex_mat("planks", "#7A5534", "#6B4A2D", scale=1.2, axis="y"))
    for sx in (-1, 1): _ss_strut(B, (sx * (SS_W / 2 + 0.32), y0, SS_PZ + y0 * r - off + 0.2), (sx * (SS_W / 2 + 0.32), y1, SS_PZ + y1 * r - off + 0.2), (0.12, 0.5), mat("#4A4C55", rough=0.4, metal=0.8))
    # ---- rails: posts every 5 steps, two ropes along each slope segment; the landings get their own level rails
    for sx in (-1, 1):
        X = sx * (SS_W / 2 - 0.2)
        for k in range(1, SS_N + 1, 5):
            z = _ss_z(land[k][0] + (land[k][1] - land[k][0]) / 2.0, r) if k in land else _ss_z(k, r)
            B.box((0.28, 0.28, 2.3), (X, _ss_y(k), z + 1.15), WOOD_D, 0.03, tag="rail")
        segs = [(1, SS_BELL[0] - 1), (SS_BELL[1] + 1, SS_MID[0] - 1), (SS_MID[1] + 1, SS_N)]
        for (a, b) in segs:
            for dz in (1.1, 2.05):
                _ss_strut(B, (X, _ss_y(a) - 0.5, _ss_z(a, r) - 0.5 * r + dz), (X, _ss_y(b) + 0.5, _ss_z(b, r) + 0.5 * r + dz), (0.1, 0.1), "#D8C9A3")
        for (a, b) in (SS_BELL, SS_MID):
            zc = _ss_z((a + b) / 2.0, r)
            for dz in (1.1, 2.05): B.box((0.1, (b - a + 1) * 1.0, 0.1), (X, (_ss_y(a) + _ss_y(b)) / 2, zc + dz), "#D8C9A3", 0, solid=False)
    # ---- painted step numbers (every tenth, and the ones said aloud: 60, 97, 100), readable from the low end
    for k in sorted(set(range(10, SS_N + 1, 10)) | {60, 97, 100}):
        z = _ss_z((land[k][0] + land[k][1]) / 2.0, r) if k in land else _ss_z(k, r)
        ds = str(k); dh = 0.8; dw = 0.6; x0 = -SS_W / 2 + 1.4
        for i, ch in enumerate(ds):
            with B.at((x0 + i * dw, _ss_y(k), z + 0.005), rot=(-math.pi / 2, 0, 0)):
                K.digit7(B, int(ch), (0, 0, 0), h=dh, color="#F4F1E8", t=0.11)
    # ---- the pivot: a wedge of rock and an iron axle
    pr = SS_PZ - 2.6
    with B.at((0, 0, 0), rot=(math.pi / 4, 0, 0)):
        B.box((26, pr * math.sqrt(2), pr * math.sqrt(2)), (0, 0, 0), tex_mat("noise", "#8F8577", "#7D7366", scale=1.5), 0.3, solid=False)
    B.block(-13, 13, -pr, pr, 0, pr * 0.5, tag="rock")
    B.cyl(1.4, SS_W + 6, (0, 0, SS_PZ - 2.9), mat("#3E4048", rough=0.35, metal=0.9), n=20, rot=(0, math.pi / 2, 0), solid=False)
    for sx in (-1, 1): B.cyl(2.0, 0.5, (sx * (SS_W / 2 + 3.2), 0, SS_PZ - 2.9), mat("#C9A646", rough=0.3, metal=0.9), n=20, rot=(0, math.pi / 2, 0), solid=False)
    # ---- the bell at step 60: a red plate across the landing, an arch with a bronze bell and the limit
    yb = _ss_y(60); zb = _ss_z(60, r)
    B.box((SS_W - 1.2, 1.4, 0.06), (0, yb, zb + 0.03), "#D7263D", 0.01, solid=False)
    for sx in (-1, 1): B.box((0.6, 0.6, 7.4), (sx * 6.4, yb + 2.4, zb + 3.7), "#6E4A2E", 0.04, tag="arch")
    B.box((13.6, 0.7, 0.8), (0, yb + 2.4, zb + 7.6), "#6E4A2E", 0.04, solid=False)
    B.box((4.4, 0.3, 1.5), (0, yb + 2.0, zb + 9.0), "#262833", 0.04, solid=False)
    _sign_text(B, "30 KG", (0, yb + 1.8, zb + 9.0), 1.0, "#FFD54A", face=-1, emit=0.6)
    B.box((0.12, 0.12, 1.2), (0, yb + 2.4, zb + 6.7), "#2B2B30", 0, solid=False)
    B.cyl(0.55, 1.5, (0, yb + 2.4, zb + 5.5), mat("#C9933A", rough=0.3, metal=0.9), r2=1.05, n=20, rot=(math.pi, 0, 0), solid=False)
    B.sphere(0.2, (0, yb + 2.4, zb + 4.65), mat("#6B4A2B", rough=0.5, metal=0.6), n=8, solid=False)
    # ---- Mud End (on the ground round the low tip): mud, puddles, dark houses, the weigh-in scale, trophies, long tables
    mud = tex_mat("noise", "#6B4E36", "#5A402B", scale=2.5)
    B.cyl(70, 0.2, (0, -112, -0.06), mud, n=40, solid=False)
    for q in range(16):
        px, py = rnd.uniform(-40, 40), rnd.uniform(-150, -80)
        if abs(px) < 11 and -130 < py < -98: continue
        B.cyl(rnd.uniform(1.2, 3.2), 0.04, (px, py, 0.05), mat("#7C6A55", rough=0.08), n=18, solid=False)
    hw = ("#5E4632", "#4F3A29", "#6B4F38")
    for i, y in enumerate((-126.0, -114.0, -102.0, -90.0)):
        for side in (-1, 1):
            K.house(B, (side * 25.0, y, 0), w=5.5, d=5, h=4.0, wall=hw[(i + side) % 3], roof="#3E3A36", rz=(-math.pi / 2 if side > 0 else math.pi / 2),
                    night=night, rnd=random.Random(i * 13 + side), s=1.1)
    # the scale (left of the tip) with its law
    sx0, sy0 = -13.5, -104.0
    B.box((4.6, 3.6, 0.5), (sx0, sy0, 0.25), mat("#8C8F96", rough=0.35, metal=0.8), 0.05, tag="scale")
    B.box((0.4, 0.4, 3.6), (sx0, sy0 + 1.5, 2.3), "#5A5D66", 0.03, solid=False)
    B.cyl(1.1, 0.3, (sx0, sy0 + 1.35, 4.6), "#F4F1E8", n=24, rot=(math.pi / 2, 0, 0), solid=False)
    B.box((0.08, 0.05, 0.9), (sx0 + 0.2, sy0 + 1.15, 4.75), "#D7263D", 0, rot=(0, 0.6, 0), solid=False)
    B.box((7.6, 0.3, 2.6), (sx0, sy0 + 2.6, 7.2), "#262833", 0.04, solid=False)
    for sx in (-1, 1): B.box((0.3, 0.3, 6.0), (sx0 + sx * 3.4, sy0 + 2.7, 3.0), WOOD_D, 0.02, tag="post")
    _sign_text(B, "SUNDAY WEIGH-IN", (sx0, sy0 + 2.4, 7.8), 0.62, "#FFE7A3", face=-1, emit=0.6)
    _sign_text(B, "1 KILO = 1 COIN", (sx0, sy0 + 2.4, 6.7), 0.62, "#FFD54A", face=-1, emit=0.6)
    # the podium and Moe's trophy shelf (right of the tip)
    px0 = 13.5
    for i, (w, h) in enumerate(((2.2, 1.6), (2.2, 2.4), (2.2, 1.1))):
        B.box((w, 2.0, h), (px0 + (i - 1) * 2.2, sy0, h / 2), ("#C0C4CC", "#FFC93B", "#C98A3E")[i], 0.04, tag="podium")
    B.box((6.6, 1.0, 0.18), (px0, sy0 + 2.2, 4.4), WOOD_D, 0, solid=False)
    for sx in (-1, 1): B.box((0.2, 0.9, 4.4), (px0 + sx * 3.2, sy0 + 2.2, 2.2), WOOD_D, 0, tag="post")
    for q in range(6):
        tx = px0 - 2.6 + q * 1.04
        B.cyl(0.18, 0.35, (tx, sy0 + 2.2, 4.66), mat("#FFC93B", rough=0.25, metal=0.9), n=10, solid=False)
        B.cyl(0.32, 0.55, (tx, sy0 + 2.2, 5.1), mat("#FFC93B", rough=0.25, metal=0.9), r2=0.16, n=14, rot=(math.pi, 0, 0), solid=False)
    # long tables piled with food, both sides
    for side in (-1, 1):
        tx = side * 17.5
        B.box((2.4, 9.0, 0.22), (tx, -116.0, 1.5), "#8A5A33", 0.03, tag="table")
        for ly in (-119.8, -112.2):
            for lx in (-0.9, 0.9): B.box((0.18, 0.18, 1.4), (tx + lx, ly, 0.7), WOOD_D, 0, solid=False)
        for q in range(8):
            fy = -119.6 + q * 1.0
            kind = q % 3
            if kind == 0: B.sphere(0.36, (tx, fy, 1.85), mat("#C98A3E", rough=0.7), scale=(1.3, 0.9, 0.7), n=10, solid=False)
            elif kind == 1: B.cyl(0.42, 0.45, (tx, fy, 1.83), "#F4D6E0", n=14, solid=False); B.cyl(0.44, 0.08, (tx, fy, 2.08), "#E85C8A", n=14, solid=False)
            else: B.sphere(0.32, (tx, fy, 1.8), mat("#D9472F", rough=0.5), n=10, solid=False)
    # ---- High End (a level deck off the high tip): twelve golden armchairs, three white houses, salad, the basket winch
    ZH = _ss_z(SS_N, r); Y0 = _ss_y(SS_N) + 0.5
    B.box((42, 32, 1.2), (0, Y0 + 16, ZH - 0.6), tex_mat("planks", "#E9DFC8", "#DCCFB3", scale=1.0, axis="y"), 0.04, solid=False)
    for sx in (-1, 1):
        _ss_strut(B, (sx * 14, _ss_y(170), _ss_z(170, r) - off - 0.6), (sx * 14, Y0 + 30, ZH - 1.2), (1.4, 1.4), WOOD_D)
        for q in range(9): B.box((0.22, 0.22, 1.2), (sx * 20.6, Y0 + 1.5 + q * 3.6, ZH + 0.6), "#FFC93B", 0.02, tag="rail")
        B.box((0.12, 30.5, 0.12), (sx * 20.6, Y0 + 16, ZH + 1.15), "#FFC93B", 0, solid=False)
    gold = mat("#FFC93B", rough=0.25, metal=0.85); red = mat("#B3202A", rough=0.6)
    for row, yy in enumerate((Y0 + 10.5, Y0 + 15.0)):
        for i in range(6):
            cx = -12.5 + i * 5.0
            B.box((2.0, 1.8, 0.7), (cx, yy, ZH + 0.75), red, 0.08, tag="seat")
            B.box((2.2, 2.0, 0.3), (cx, yy, ZH + 0.25), gold, 0.05, solid=False)
            B.box((2.2, 0.4, 2.6), (cx, yy + 0.9, ZH + 1.6), gold, 0.08, solid=False)
            for ax in (-1, 1): B.box((0.3, 1.8, 0.6), (cx + ax * 1.05, yy, ZH + 1.35), gold, 0.05, solid=False)
            B.box((0.7, 0.7, 0.1), (cx + 1.8, yy - 0.4, ZH + 0.05), "#F4F7FF", 0.02, solid=False)          # a little bathroom scale by each chair
    for i, x in enumerate((-13.0, 0.0, 13.0)):
        K.house(B, (x, Y0 + 24.5, ZH), w=5.5, d=5, h=4.4, wall="#F7F4EC", roof="#E3B341", rz=0.0, night=night, rnd=random.Random(70 + i), s=1.0)
    for side in (-1, 1):
        tx, ty = side * 16.0, Y0 + 5.5
        B.box((2.4, 3.4, 0.16), (tx, ty, ZH + 1.45), "#F7F4EC", 0.03, tag="table")
        for lx in (-0.9, 0.9): B.box((0.14, 0.14, 1.4), (tx + lx, ty, ZH + 0.7), "#E3B341", 0, solid=False)
        for q in range(3):
            B.cyl(0.42, 0.28, (tx, ty - 1.1 + q * 1.1, ZH + 1.66), "#FFFFFF", r2=0.3, n=14, rot=(math.pi, 0, 0), solid=False)
            for g in range(4): B.sphere(0.16, (tx + rnd.uniform(-0.18, 0.18), ty - 1.1 + q * 1.1 + rnd.uniform(-0.18, 0.18), ZH + 1.86), mat(("#5FA048", "#7CC85E")[g % 2], rough=0.8), n=8, solid=False)
    wx, wy = 18.6, Y0 + 3.0       # the winch at the right edge, its rope going down into the clouds
    for dy in (-1.0, 1.0): B.box((0.3, 0.3, 2.6), (wx, wy + dy, ZH + 1.3), WOOD_D, 0.02, tag="winch")
    B.cyl(0.45, 2.2, (wx, wy, ZH + 2.2), "#8A5A33", n=14, rot=(math.pi / 2, 0, 0), solid=False)
    B.box((1.6, 0.12, 0.12), (wx - 0.8, wy - 1.1, ZH + 2.2), WOOD_D, 0, solid=False)
    B.box((0.06, 0.06, 2.4), (wx + 2.3, wy, ZH + 1.1), "#D8C9A3", 0, solid=False)
    B.box((2.2, 0.5, 0.5), (wx + 1.3, wy, ZH + 2.4), "#D8C9A3", 0, solid=False)
    B.cyl(0.6, 0.6, (wx + 2.3, wy, ZH - 0.3), "#C9A24A", r2=0.75, n=14, solid=False)
    B.box((0.06, 0.06, 30.0), (wx + 2.3, wy, ZH - 15.6), "#D8C9A3", 0, solid=False)
    # ---- the stampede (18-dic, the cold open): the whole Mud End running up the plank after one cake. Block people (they are
    # only seen from far away), thick near the low tip and thinning out towards a pink cake on step 97.
    if stampede:
        pr2 = random.Random(97); shirts = ("#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#F4A7C0", "#3FB6A8", "#FF8C3A", "#C8323C", "#FFFFFF")
        skins = ("#F6C27E", "#E9B07A", "#C98B5A", "#8D5A3B", "#FAD4A6")
        for q in range(int(stampede)):
            k = int(2 + 90 * pr2.random() ** 1.6)
            if k in land: zk = _ss_z((land[k][0] + land[k][1]) / 2.0, r)
            else: zk = _ss_z(k, r)
            x = pr2.uniform(-SS_W / 2 + 1.2, SS_W / 2 - 1.2); y = _ss_y(k) + pr2.uniform(-0.3, 0.3); f = pr2.uniform(0.9, 1.5); ln = pr2.uniform(-0.25, 0.1)
            B.box((0.5 * f, 0.5, 0.9), (x, y, zk + 0.45), "#2F4A7A", 0.02, solid=False)
            B.box((1.0 * f, 0.6, 1.0), (x, y + 0.1, zk + 1.4), shirts[q % len(shirts)], 0.05, rot=(ln, 0, 0), solid=False)
            B.box((0.75, 0.75, 0.75), (x, y + 0.25, zk + 2.3), skins[q % len(skins)], 0.08, solid=False)
            for sx in (-1, 1): B.box((0.3, 0.3, 0.9), (x + sx * (0.5 * f + 0.2), y + 0.3, zk + 1.9), shirts[q % len(shirts)], 0.03, rot=(-1.9, 0, 0), solid=False)
        zc = _ss_z(100, r)
        B.cyl(1.3, 1.1, (0, _ss_y(97), zc + 0.55), "#F4D6E0", n=18, solid=False); B.cyl(1.36, 0.25, (0, _ss_y(97), zc + 1.2), "#E85C8A", n=18, solid=False)
        B.sphere(0.3, (0, _ss_y(97), zc + 1.55), mat("#D9472F", rough=0.4), n=8, solid=False)
    # ---- the cloud bank between steps ~110 and ~140 (only while it is tilted: flat, everybody gets the sun)
    if tilt:
        za, zb2 = _ss_z(110, r), _ss_z(140, r)
        cm = _fog_mat(time, side=("x", 0.0, 95.0), band=(za - 18.0, za - 6.0, zb2 + 2.0, zb2 + 12.0))
        for q in range(7):
            k = 108 + q * 5; yc = _ss_y(k)
            B.box((190, 0.02, 44), (0, yc, _ss_z(k, r)), cm, 0, solid=False)
        B.sc_transp = True
    return ZH, Y0


def set_seesaw(sc, B, time="day", seed=0, opts=None):
    """The giant seesaw (seesaw_town.json): a 200-step plank on a rock wedge; the low end in the mud (400 people, a weigh-in scale,
    food), a cloud bank in the middle, the high end in the sun (twelve golden armchairs, a basket winch). opts['tilt'] (default True)
    = still tilted; False = flat (the ending: no clouds). opts['spot']: 'low' (Mud End plaza, the plank rising behind) | 'far' (the
    whole seesaw, NOBODY on screen) | 'plank' (the bell landing, step 60) | 'mid' (the middle landing, steps 97 and 100) | 'high'."""
    rnd = random.Random(seed); o = opts or {}
    spot = str(o.get("spot") or "low").lower(); tilt = o.get("tilt") is not False
    K.outdoor_light(sc, time)
    B.box((1600, 1600, 0.4), (0, 0, -0.33), tex_mat("noise", "#7FB86A", "#71AA5D", scale=7), 0, solid=False)
    B.sc_transp = False
    far = spot == "far"
    with B.at((1.29, 0.0, 0.0) if far else (0, 0, 0), rz=-0.128 if far else 0.0):      # 'far': the lens (it always looks +Y) stands right of the
        ZH, Y0 = _ss_world(B, rnd, tilt, time, spot, int(o.get("stampede") or 0))                                     # low end looking up along the plank: mud bottom-left, sun top-right
    if B.sc_transp: sc["cv_transp"] = 22
    _sky_dressing(B, rnd, time, hills=False, n_clouds=10); K.mountains(B, rnd, y=360, n=8, color="#8FA3C4")
    amb = _amb(time); r = SS_RISE if tilt else 0.0
    if spot == "far":       # the lens stands in the field right of the low end and looks up along the plank: mud bottom-left, sun top-right
        return dict(hero=(0.0, -134.1, 1.7 if tilt else 33.7), zone=[], lanes=[], wide=(0.0, 114.3, 59.7 if tilt else 25.7), ambient=amb, hide_hero=True, climb=True, force_kind="wide")
    if spot == "plank":
        zb = _ss_z(60, r) + 0.08; yb = _ss_y(60) - 1.0
        return dict(hero=(0.0, yb, zb), zone=[], lanes=[(0, _ss_y(SS_BELL[0]) - 0.2, 0, yb)], wide=(0, _ss_y(90), zb + 4.0), ambient=amb, climb=True)
    if spot == "mid":
        zm = _ss_z((SS_MID[0] + SS_MID[1]) / 2.0, r) + 0.08; ym = -1.0
        return dict(hero=(0.0, ym, zm), zone=[(-7.4, -2.4, ym + 1.0, ym + 5.4, zm), (2.4, 7.4, ym + 1.0, ym + 5.4, zm)],
                    lanes=[(0, _ss_y(SS_MID[0]) + 0.2, 0, ym)], wide=(0, 12.0, zm + 3.0), ambient=amb, climb=True)
    if spot == "high":
        hz = ZH + 0.08; hy = Y0 + 5.0
        return dict(hero=(0.0, hy, hz), zone=[(-11.0, -3.0, hy + 1.6, hy + 3.6, hz), (3.0, 11.0, hy + 1.6, hy + 3.6, hz)],
                    lanes=[(-12.0, hy + 2.6, 0.0, hy)], wide=(0, Y0 + 25.0, hz + 3.0), ambient=amb, climb=True,
                    strolls=[(hy + 13.5, -14.0, 14.0, hz)])      # 17-dic: the rich stroll on the deck between the second row of armchairs and the white houses
    hy = -113.0
    return dict(hero=(0.0, hy, 0.1), zone=[(-10.0, -2.6, hy + 2.0, -101.5, 0.1), (2.6, 10.0, hy + 2.0, -101.5, 0.1)],
                lanes=[(0, hy - 11.0, 0, hy)], wide=(0, -60.0, 8.0), ambient=amb,
                strolls=[(hy + 8.0, -7.5, 6.5, 0.1)])      # 17-dic: Mud End villagers squelching across the mud between the weigh-in and the foot of the plank


FLOOR_STYLE = {      # level 1 = penthouse ... 8 = the pit. wall, floor a/b, light key, window width
    1: ("#FFF6DC", "#F5EFE2", "#E9E0CF", 1.15, 11.0), 2: ("#F1E6FF", "#EFE7DA", "#E2D8C8", 1.1, 8.0), 3: ("#DDEEFA", "#D9B98C", "#CBA878", 1.0, 6.0),
    4: ("#E3F2DA", "#C9A27A", "#B98F66", 0.95, 4.5), 5: ("#EADCC0", "#B98B5E", "#AC7F53", 0.85, 3.4), 6: ("#CFC2A6", "#A68762", "#987A56", 0.7, 2.6),
    7: ("#9F988C", "#8A8378", "#7C766C", 0.6, 1.8), 8: ("#77736D", "#66635E", "#5A5753", 1.05, 0.0)}


def set_floor(sc, B, time="indoor", seed=0, opts=None):
    """One floor of the tower. opts['level'] 1..8 decides everything: the penthouse (1) has marble, gold, a panoramic window, an indoor
    pool and a ball pit; every floor down loses something; floor 8 is bare concrete, one mattress, one weak bulb, no window.
    The floor number is painted huge on the back wall so the viewer always knows where we are."""
    rnd = random.Random(seed); lvl = max(1, min(8, int((opts or {}).get("level") or 4))); W, D, H = 20, 12, 8.5
    wall, fa, fb, key, ww = FLOOR_STYLE[lvl]; hero = (0, 1.0, 0)
    # the poor floors are dim and cold but every face must stay readable on a phone (15-dic CI: with "night" + key 0.34 they rendered almost black)
    night = K.indoor_light(sc, "night" if lvl == 8 else time, W, D, H, hero, key=key, warm="#FFE9CC" if lvl < 7 else "#C9D6FF")
    floor = tex_mat("tiles", fa, fb, scale=2.0, c3=shade(fb, 0.9)) if lvl <= 2 or lvl >= 7 else tex_mat("planks", fa, fb, scale=1.2)
    gold = mat("#FFC93B", rough=0.25, metal=0.9)
    bounds = K.room(B, W, D, H, wall=wall, floor=floor, trim="#FFC93B" if lvl <= 2 else ("#FFFFFF" if lvl <= 5 else shade(wall, 0.7)),
                    wain=shade(wall, 0.9) if lvl in (3, 4) else None)
    K.digit7(B, lvl, (-7.3, D - 0.08, 5.6), h=3.4, color="#B8860B" if lvl <= 2 else ("#FFFFFF" if lvl >= 6 else shade(wall, 0.62)))
    if ww: K.window(B, (2.8 if lvl > 2 else 2.0, D - 0.05, 4.9), w=ww, h=4.6 if lvl <= 2 else 3.0, time="indoor", curtains=PAL[seed % 6] if 3 <= lvl <= 5 else None)
    if lvl <= 3:
        K.sofa(B, (5.6, 8.6, 0), w=5.0 if lvl == 1 else 4.2, color=("#F2D9A0", "#B79AE8", "#3A6FE8")[lvl - 1])
        K.plant(B, (-9.0, 9.9, 0), s=1.5); K.plant(B, (9.0, 0.8, 0), s=1.2); K.rug(B, (0.3, 3.0), 7.5, 5.0, ("#C9A227", "#8F6FD6", "#F4A7C0")[lvl - 1])
    if lvl == 1:
        B.box((6.4, 4.2, 0.5), (-5.6, 7.8, 0.25), "#FFFFFF", 0.1, tag="pool"); B.box((5.8, 3.6, 0.12), (-5.6, 7.8, 0.5), tex_mat("water", "#3FA9DD", "#63CBE8", scale=1.2, emit=0.3), 0, solid=False)
        B.box((3.4, 3.0, 0.9), (-7.6, 1.6, 0.45), "#FF8FB0", 0.1, tag="ballpit")
        for k in range(46): B.sphere(0.24, (-7.6 + rnd.uniform(-1.4, 1.4), 1.6 + rnd.uniform(-1.2, 1.2), 0.95 + rnd.uniform(0, 0.25)), PAL[k % 6], solid=False)
        for sx in (-3.2, 0.2, 3.6): B.cyl(0.5, 0.12, (sx, 3.5, H - 1.3), gold, solid=False); B.sphere(0.34, (sx, 3.5, H - 1.75), mat("#FFF2D6", emit=6.0), solid=False); B.cyl(0.04, 1.2, (sx, 3.5, H - 0.6), gold, solid=False)
        for sx in (-9.3, 9.3): B.cyl(0.55, 5.2, (sx, 10.9, 2.6), "#FFFFFF", solid=False); B.box((1.5, 1.5, 0.4), (sx, 10.9, 5.4), gold, 0.05, solid=False)
        B.box((1.0, 1.0, 1.6), (0.2, 10.6, 0.8), "#FFFFFF", 0.05, tag="plinth"); B.sphere(0.62, (0.2, 10.6, 2.2), gold, solid=False)
    elif lvl == 2:
        B.box((5.0, 0.25, 2.8), (-3.6, D - 0.2, 4.6), DARK, 0.04, solid=False); B.box((4.7, 0.1, 2.5), (-3.6, D - 0.34, 4.6), mat("#9FE3FF", emit=2.2), 0, solid=False)
        K.ceiling_lamp(B, (0, 3.5, H), night=False, shade_col="#C9A227"); B.box((1.0, 1.0, 1.4), (-9.0, 4.0, 0.7), "#FFFFFF", 0.05, tag="plinth"); B.sphere(0.5, (-9.0, 4.0, 1.9), gold, solid=False)
    elif lvl == 3:
        B.box((3.6, 0.25, 2.1), (-3.2, D - 0.2, 4.4), DARK, 0.04, solid=False); B.box((3.3, 0.1, 1.8), (-3.2, D - 0.34, 4.4), mat("#9FE3FF", emit=2.0), 0, solid=False)
        K.bookshelf(B, (-9.0, D - 0.5, 0), w=2.2, h=5.2, rnd=rnd); K.ceiling_lamp(B, (0, 3.5, H), night=False)
    elif lvl == 4:
        K.sofa(B, (5.6, 8.8, 0), w=3.8, color="#3BB273"); K.bookshelf(B, (-3.6, D - 0.5, 0), w=3.0, h=5.0, rnd=rnd); K.rug(B, (0.3, 3.0), 6.0, 4.4, "#9AD0A0")
        K.plant(B, (9.0, 9.8, 0), s=1.1); K.ceiling_lamp(B, (0, 3.5, H), night=False)
    elif lvl == 5:
        K.desk(B, (5.4, 8.0, 0), w=3.0); K.chair(B, (4.4, 9.3, 0), color="#B5713A"); K.chair(B, (6.5, 9.3, 0), color="#B5713A")
        K.bookshelf(B, (-3.8, D - 0.5, 0), w=2.4, h=4.2, rnd=rnd); K.ceiling_lamp(B, (0, 3.5, H), night=False)
    elif lvl == 6:
        K.desk(B, (5.6, 8.4, 0), w=2.2, color="#8A6A48"); K.chair(B, (5.6, 9.7, 0), color="#7A7468"); K.crate(B, (-4.0, 10.4, 0), s=1.2)
        B.cyl(0.03, 1.6, (0, 3.5, H - 0.8), DARK, solid=False); B.sphere(0.26, (0, 3.5, H - 1.75), mat("#FFE9B0", emit=7.0), solid=False)
    else:
        B.box((5.2, 2.6, 0.45), (5.4, 9.6, 0.23), "#B9B2A2" if lvl == 7 else "#8C867B", 0.12, tag="mattress")
        B.box((2.4, 2.4, 0.2), (4.2, 9.6, 0.55), "#7F8FA6" if lvl == 7 else "#5E5A55", 0.1, solid=False)
        K.crate(B, (-4.2, 10.3, 0), s=1.1, color="#6B5A45"); B.cyl(0.55, 0.9, (-8.6, 3.5, 0.45), "#6C7480", r2=0.65, solid=False)
        B.cyl(0.03, 2.0, (0, 3.5, H - 1.0), DARK, solid=False); B.sphere(0.22, (0, 3.5, H - 2.1), mat("#FFD9A0", emit=5.0 if lvl == 7 else 3.2), solid=False)
        K.point((0, 3.5, H - 2.4), "#FFD9A0", 300 if lvl == 7 else 420, 0.3)
        for k in range(7 if lvl == 8 else 3):      # cracks and damp stains
            cx, cz = rnd.uniform(-9, 9), rnd.uniform(1.0, 7.0)
            B.box((rnd.uniform(0.8, 2.4), 0.06, 0.09), (cx, D - 0.04, cz), shade(wall, 0.45), 0, rot=(0, rnd.uniform(-0.9, 0.9), 0), solid=False)
            B.box((rnd.uniform(1.0, 2.2), 0.05, rnd.uniform(0.8, 1.8)), (rnd.uniform(-9, 9), D - 0.03, rnd.uniform(0.6, 3.0)), shade(wall, 0.78), 0, solid=False)
        if lvl == 8:
            B.cyl(1.3, 0.03, (-3.0, 1.5, 0.02), mat("#3E4A5A", rough=0.1), solid=False)                       # a puddle
            for k in range(4): B.box((2.2, 0.2, 0.3), (2.8, D - 0.1, 3.4 + k * 0.6), "#4A3B2E", 0.02, rz=0.0, rot=(0, 0.12 * (k % 2 * 2 - 1), 0), solid=False)   # the boarded-up window
    # the food lift on the right wall of every floor (gold doors at the top, dented grey at the bottom); on floor 8 the big crank that moves it
    dm = mat("#FFC93B", rough=0.25, metal=0.9) if lvl <= 2 else mat("#B8BCC6" if lvl <= 6 else "#7C8088", rough=0.4, metal=0.7)
    xw = W / 2 - 0.02
    B.box((0.3, 3.6, 5.0), (xw - 0.1, 6.0, 2.5), shade(wall, 0.6), 0.04, solid=False)
    for sy in (-0.82, 0.82): B.box((0.16, 1.56, 4.6), (xw - 0.26, 6.0 + sy, 2.3), dm, 0.03, solid=False)
    B.box((0.2, 0.5, 0.5), (xw - 0.2, 6.0, 5.3), mat("#FF5A5A" if lvl >= 7 else "#7CFC9A", emit=3.0), 0.05, solid=False)
    if lvl == 8:
        cm = mat("#C0392B", rough=0.5, metal=0.4)
        B.cyl(1.25, 0.22, (xw - 0.6, 2.6, 2.6), cm, n=24, rot=(0, math.pi / 2, 0), solid=False)
        B.cyl(0.85, 0.3, (xw - 0.6, 2.6, 2.6), shade(wall, 0.7), n=24, rot=(0, math.pi / 2, 0), solid=False)
        for k in range(4): B.box((0.14, 2.3, 0.14), (xw - 0.72, 2.6, 2.6), cm, 0.02, rot=(k * math.pi / 4, 0, 0), solid=False)
        B.box((0.9, 0.16, 0.16), (xw - 1.1, 2.6, 3.75), DARK, 0.04, solid=False); B.sphere(0.2, (xw - 1.55, 2.6, 3.75), "#2E2E3A", solid=False)
        B.box((0.5, 0.7, 2.6), (xw - 0.3, 2.6, 1.3), DARK, 0.04, tag="crankpost")
    zone = [(-5.2, 7.2, 1.8, 6.6, 0.0)] if lvl == 1 else [(-7.5, 7.2, 1.8, 6.6, 0.0)]
    return dict(hero=hero, zone=zone, lanes=[(0, 6.4, 0, -1.0)], bounds=bounds, indoor=True, wide=(0, 6, 3.0), ambient=[], night=night)


def _crib(B, loc, blanket="#9FD8F7", baby=True, skin="#F6C27E"):
    """Hospital cot: white frame, bars, mattress and (optionally) a swaddled newborn: a round head peeking out of a blanket."""
    x, y, z = loc
    B.box((2.4, 1.5, 0.16), (x, y, z + 1.45), "#FFFFFF", 0.04, tag="crib"); B.block(x - 1.25, x + 1.25, y - 0.8, y + 0.8, z, z + 2.3, "crib")
    for sx in (-1.1, 1.1):
        for sy in (-0.65, 0.65): B.box((0.12, 0.12, 2.3), (x + sx, y + sy, z + 1.15), "#E9EDF2", 0.03, solid=False)
    for k in range(9): B.box((0.06, 0.06, 0.8), (x - 1.0 + k * 0.25, y - 0.68, z + 1.9), "#FFFFFF", 0.0, solid=False)
    for sy in (-0.68, 0.68): B.box((2.3, 0.1, 0.1), (x, y + sy, z + 2.3), "#FFFFFF", 0.03, solid=False)
    B.box((2.1, 1.3, 0.2), (x, y, z + 1.6), "#F4F7FA", 0.06, solid=False)
    for sx in (-1.0, 1.0): B.cyl(0.14, 0.12, (x + sx, y, z + 0.08), DARK, n=10, rot=(0, math.pi / 2, 0), solid=False)
    if baby:
        B.box((1.2, 0.8, 0.45), (x + 0.15, y, z + 1.9), blanket, 0.2, solid=False)
        B.sphere(0.36, (x - 0.6, y, z + 2.0), mat(skin, rough=0.55), solid=False)
        for ex in (-0.12, 0.12): B.box((0.06, 0.04, 0.1), (x - 0.62 + ex, y - 0.35, z + 2.05), DARK, 0, solid=False)


def set_hospital(sc, B, time="indoor", seed=0, opts=None):
    """Maternity ward: a hospital bed with rails, a heart monitor that beeps green, a drip stand, a curtain on a ceiling rail,
    a row of cots with swaddled newborns, a red cross on the wall and the nursery window. Mint walls, white tiles."""
    rnd = random.Random(seed); W, D, H = 18, 12, 8
    hero = (0, 1.0, 0)
    night = K.indoor_light(sc, time, W, D, H, hero, warm="#F2FBFF")
    wall = ("#DDF2EC", "#E3EEF9", "#F4ECE1", "#E9F6E4")[seed % 4]
    bounds = K.room(B, W, D, H, wall=wall, floor=tex_mat("tiles", "#F4F7F8", "#E6ECEE", scale=0.8, c3="#C9D3D8"),
                    wain="#BFE3DA" if seed % 2 == 0 else "#CFE0F4")
    acc = ("#3FB6A8", "#3A6FE8", "#F4A7C0", "#8E5AC8")[seed % 4]
    # hospital bed against the back wall (right): head on the right, white sheets, rails, wheels
    bx, by = 4.2, 9.6
    B.box((7.6, 3.6, 0.5), (bx, by, 1.0), "#C9CED6", 0.07, tag="bed"); B.box((7.4, 3.4, 0.6), (bx, by, 1.5), "#FFFFFF", 0.14, tag="bed")
    B.box((4.6, 3.5, 0.3), (bx - 1.4, by, 1.88), acc, 0.12, solid=False); B.box((1.6, 2.8, 0.5), (bx + 2.8, by, 1.95), "#FFFFFF", 0.24, solid=False)
    B.box((0.3, 3.8, 3.2), (bx + 3.95, by, 1.6), "#E9EDF2", 0.08, tag="bed"); B.box((0.3, 3.8, 1.9), (bx - 3.95, by, 0.95), "#E9EDF2", 0.08, tag="bed")
    for sx in (-2.6, 1.2): B.box((2.6, 0.1, 0.3), (bx + sx + 0.7, by - 1.85, 2.05), METAL, 0.04, solid=False)
    for sx in (-3.4, 3.4):
        for sy in (-1.5, 1.5): B.cyl(0.22, 0.16, (bx + sx, by + sy, 0.22), DARK, n=10, rot=(0, math.pi / 2, 0), solid=False)
    # heart monitor on a stand + drip stand
    with B.at((bx + 5.1, by - 1.2, 0)):
        B.box((0.24, 0.24, 4.2), (0, 0, 2.1), METAL, 0.03, tag="monitor"); B.cyl(0.7, 0.12, (0, 0, 0.1), METAL, n=16, solid=False)
        B.box((1.7, 0.9, 1.3), (0, 0, 4.6), "#2E2E3A", 0.08, tag="monitor")
        B.box((1.45, 0.06, 1.0), (0, -0.46, 4.62), mat("#0B2A1E", rough=0.3, emit=0.4), 0.02, solid=False)
        pts = [(-0.62, 0.0), (-0.3, 0.0), (-0.2, 0.25), (-0.1, -0.3), (0.0, 0.38), (0.08, 0.0), (0.62, 0.0)]
        gm = mat("#5CFF9D", emit=4.0)
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            L = math.hypot(x1 - x0, z1 - z0); B.box((L + 0.04, 0.04, 0.05), ((x0 + x1) / 2, -0.5, 4.62 + (z0 + z1) / 2), gm, 0, rot=(0, -math.atan2(z1 - z0, x1 - x0), 0), solid=False)
        B.box((0.35, 0.05, 0.2), (0.45, -0.5, 4.95), mat("#FF5C5C", emit=3.0), 0, solid=False)
    with B.at((bx - 4.9, by - 1.0, 0)):
        B.box((0.12, 0.12, 5.6), (0, 0, 2.8), METAL, 0.0, tag="drip"); B.cyl(0.6, 0.1, (0, 0, 0.1), METAL, n=12, solid=False)
        B.box((1.0, 0.08, 0.08), (0, 0, 5.6), METAL, 0, solid=False)
        B.box((0.6, 0.3, 0.9), (0.4, 0, 5.0), mat("#DFF3FF", rough=0.15, emit=0.3), 0.12, solid=False)
        B.box((0.05, 0.05, 2.6), (0.4, 0, 3.4), "#DFF3FF", 0, solid=False)
    # cots with swaddled newborns (left) and the nursery window behind them
    blankets = ("#9FD8F7", "#F9B8D0", "#FFE68A", "#BDECC5")
    for k, (cx, cy) in enumerate(((-6.6, 8.6), (-3.6, 8.6), (-6.6, 5.4))):
        _crib(B, (cx, cy, 0), blanket=blankets[(k + seed) % 4], skin=("#F6C27E", "#C98B5A", "#FAD4A6")[(k + seed) % 3])
    K.window(B, (-5.0, D - 0.05, 5.0), w=5.4, h=2.8, time=time, curtains=None)
    # red cross sign + "QUIET" plaque + hand gel + clock
    with B.at((0.2, D - 0.08, 6.4)):
        B.box((2.0, 0.12, 2.0), (0, 0, 0), "#FFFFFF", 0.08, solid=False)
        cm = mat("#E23B3B", rough=0.4, emit=0.25)
        B.box((1.4, 0.16, 0.44), (0, -0.04, 0), cm, 0.02, solid=False); B.box((0.44, 0.16, 1.4), (0, -0.04, 0), cm, 0.02, solid=False)
    K.clock(B, (W / 2 - 0.05, 6.0, 6.3), axis="x", r=0.7)
    B.box((0.7, 0.4, 1.0), (-W / 2 + 0.3, 2.0, 3.6), "#FFFFFF", 0.08, solid=False); B.box((0.5, 0.42, 0.3), (-W / 2 + 0.3, 2.0, 3.0), acc, 0.04, solid=False)
    # visitor chairs + flowers + balloon "it's a baby!" on the bed rail
    K.chair(B, (7.4, 4.6, 0), rz=math.pi / 2 + 0.3, color=acc, tag="seat")
    K.plant(B, (8.0, 7.0, 0), s=0.8, pot=acc)
    K.balloon(B, (bx + 3.6, by - 1.9, 2.4), PAL[(seed + 5) % 6], string=2.0)
    K.strip_lights(B, W, D, H, nx=2, ny=2, emit=6.0 if not night else 3.0)
    zone = [(-1.8, 7.2, 1.6, 6.8, 0.0)]
    return dict(hero=hero, zone=zone, bed=dict(pos=(bx - 2.6, by, 2.05), yaw=-math.pi / 2, turn=1.0, tags=("bed",)),
                lanes=[(0, 6.4, 0, -1.0)], bounds=bounds, indoor=True, wide=(0, 6, 3.0), ambient=[])


# ---------------------------------------------------------------- the Double Road (guion double_road.json, guionista 18-dic 11:44)
RD_W, RD_D, RD_Z, RD_Y1 = 30.0, 20.0, 9.0, 22.0         # slab width, depth, rise per slab, front of the slab-2 wall
RD_GY = RD_Y1 + 9 * RD_D                               # back edge of slab 10 = foot of the gate wall (y)
RD_TOP = 9 * RD_Z                                      # top of slab 10 (z)
RD_PIT = (0.0, RD_GY + 120.0, 19.0)                     # square zero: centre x, y and radius of the pit behind the hill
RD_CHX = 72.0                                          # the chalk squares run along x = RD_CHX, from the hill towards the lens


def _rd_y(k):                                           # (front, back) y of slab k (1 = the plaza)
    return (-40.0, RD_Y1) if k == 1 else (RD_Y1 + (k - 2) * RD_D, RD_Y1 + (k - 1) * RD_D)


def _rd_chalk_y(n):                                     # centre of chalk square n (2, 3, ...): the row leaves the foot of the hill towards -Y
    return 14.0 - (n - 2) * 6.6


def _rd_ladder(B, loc, L=10.0, rot=(0, 0, 0), col="#B98A55"):
    """A wooden ladder (two rails, rungs) built along local +z, centred on loc."""
    with B.at(loc, rot=rot):
        for sx in (-1, 1): B.box((0.22, 0.22, L), (sx * 0.75, 0, 0), col, 0.02, solid=False)
        for q in range(int(L / 1.1)): B.box((1.5, 0.16, 0.16), (0, 0, -L / 2 + 0.6 + q * 1.1), shade(col, 0.85), 0, solid=False)


def _rd_lantern(B, loc, lit, night):
    x, y, z = loc
    B.box((0.22, 0.22, 3.6), (x, y, z + 1.8), "#2B2B30", 0, tag="post")
    B.box((0.8, 0.8, 1.0), (x, y, z + 4.0), mat("#FFE28A", emit=7 if lit else 0.6), 0.06, solid=False)
    if lit: K.point((x, y - 1.0, z + 4.0), "#FFC874", 900 if night else 250, 0.5)


def set_road(sc, B, time="day", seed=0, opts=None):
    """The Double Road (double_road.json): ten giant stone slabs up one hill, each 9 units higher than the last with its number and
    its pay painted on the front wall (1, 2, 4 ... 512); no ladders on the hooks (Mr. Toll keeps them all chained by his booth on
    the plaza). The rule is carved on the arch of square one. After square ten, a wall and a big gate ('SQUARES 11-20'); behind it,
    a stone slide down the back of the hill into the pit of square zero. To the right of the plaza, the chalk squares.
    opts['spot']: 'one' (plaza, the arch and the '2' wall behind) | 'far' (the whole hill, NOBODY on screen) | 'three' | 'ten' |
    'ladder' (foot of the 1->2 wall by the booth) | 'gate' | 'gatetop' (astride the wall) | 'behind' (slide + pit, nobody) | 'pit' |
    'chalk' (on the last chalk square). opts['extra']: gate 'shut'/'open', chalk N, ladders 'stack'/'down', cart, cart_full, empty."""
    rnd = random.Random(seed); o = opts or {}; x_ = o.get("extra") or {}
    night = time == "night"; dark = time in ("night", "sunset")
    spot = str(o.get("spot") or "one").lower()
    gate_open = str(x_.get("gate") or "shut").lower() == "open"
    try: chalk_n = max(2, min(40, int(x_.get("chalk") or 2)))
    except (TypeError, ValueError): chalk_n = 2
    K.outdoor_light(sc, time)
    B.box((1600, 1600, 0.4), (0, 0, -0.33), tex_mat("noise", "#83C46E", "#74B562", scale=7), 0, solid=False)
    stone = tex_mat("noise", "#DCD5C6", "#CEC6B5", scale=2.0); face = tex_mat("bricks", "#CFC7B6", "#C2B9A7", scale=0.5, axis="y", c3="#B8AF9C")
    grass = tex_mat("noise", "#7DBE68", "#6CAE5A", scale=4)
    # ---- the plaza (square one): paving, the arch with the rule, huts, the hopscotch Dot draws everywhere
    B.box((RD_W + 30, 62, 0.12), (0, -9, -0.01), tex_mat("noise", "#D9CDB2", "#CDBF9F", scale=3), 0, solid=False)
    ay = 10.0
    for sx in (-1, 1): B.box((1.6, 1.6, 10.2), (sx * 6.6, ay, 5.1), stone, 0.06, tag="arch")
    B.box((15.2, 1.8, 3.2), (0, ay, 11.8), stone, 0.08, solid=False)
    _sign_text(B, "EVERY NEW SQUARE", (0, ay - 0.95, 12.55), 1.05, "#5B4B3A", face=-1, emit=0.05)
    _sign_text(B, "PAYS DOUBLE", (0, ay - 0.95, 11.15), 1.05, "#5B4B3A", face=-1, emit=0.05)
    B.box((3.2, 0.3, 2.0), (-9.6, 3.0, 3.6), "#F4EFE2", 0.04, solid=False); B.box((0.25, 0.25, 3.6), (-9.6, 3.2, 1.8), WOOD_D, 0, tag="post")
    _sign_text(B, "SQUARE 1", (-9.6, 2.8, 4.05), 0.55, "#3A2A1E", face=-1, emit=0.05); _sign_text(B, "PAYS 1", (-9.6, 2.8, 3.25), 0.55, "#B3202A", face=-1, emit=0.05)
    hut = ("#8B6B4A", "#7A5E41", "#957556")
    for i, (hx, hy) in enumerate(((-21.0, -14.0), (-21.0, 2.0), (21.0, -14.0), (25.0, 2.0))):
        K.house(B, (hx, hy, 0), w=5, d=4.5, h=3.6, wall=hut[i % 3], roof="#5B4A3A", rz=(math.pi / 2 if hx < 0 else -math.pi / 2), night=night, rnd=random.Random(i * 7 + 3), s=1.6)
    for k in range(7):                                  # hopscotch: chalk boxes on the paving, left of the hero mark
        for (dx, dy) in (((0, 0),) if k % 3 != 2 else ((-1.15, 0), (1.15, 0))):
            cx, cy = -11.5 + dx, -12.0 + k * 2.3
            for (bx, by, bw, bd) in ((cx, cy - 1.05, 2.2, 0.14), (cx, cy + 1.05, 2.2, 0.14), (cx - 1.05, cy, 0.14, 2.2), (cx + 1.05, cy, 0.14, 2.2)):
                B.box((bw, bd, 0.03), (bx, by, 0.06), "#F7F7F2", 0, solid=False)
    if x_.get("cart"):                                  # the pay cart under the arch, its chest open
        cx, cy = -3.6, ay + 3.0
        B.box((3.8, 2.6, 1.4), (cx, cy, 1.5), WOOD, 0.05, tag="cart")
        for wx in (-1.4, 1.4):
            for wy in (-1.35, 1.35): B.cyl(0.75, 0.3, (cx + wx, cy + wy, 0.75), WOOD_D, n=14, rot=(0, math.pi / 2, 0), solid=False)
        B.box((2.4, 1.6, 0.9), (cx, cy, 2.65), "#6E4A2E", 0.04, solid=False)
        gold = mat("#FFC93B", rough=0.25, metal=0.9)
        for q in range(26 if x_.get("cart_full") else 9):
            B.cyl(0.22, 0.07, (cx + rnd.uniform(-1.0, 1.0), cy + rnd.uniform(-0.6, 0.6), 3.12 + (q // 9) * 0.14), gold, n=10, rot=(rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), 0), solid=False)
    # Mr. Toll's booth (right of the plaza) with every ladder chained in a pile, and the price
    bx, by = 17.0, 15.0
    B.box((6.0, 5.0, 6.0), (bx, by, 3.0), "#1F1F2B", 0.05, tag="booth")
    B.box((7.0, 6.0, 0.5), (bx, by, 6.25), "#3A3A4A", 0.05, solid=False)
    B.box((3.0, 0.2, 1.6), (bx, by - 2.55, 3.4), mat("#FFE28A", emit=2.0 if dark else 0.4), 0.02, solid=False)
    B.box((8.2, 0.3, 2.0), (bx, by - 2.7, 8.2), "#F4EFE2", 0.04, solid=False)
    for sx in (-1, 1): B.box((0.25, 0.25, 2.0), (bx + sx * 3.6, by - 2.6, 6.9), WOOD_D, 0, solid=False)
    _sign_text(B, "1 LADDER = 1,000 DAYS", (bx, by - 2.9, 8.2), 0.62, "#1F1F2B", face=-1, emit=0.05)
    if str(x_.get("ladders") or "stack") != "down":
        for q in range(8):                              # the pile lies along the foot of the wall, left of the booth
            _rd_ladder(B, (bx - 7.2 + (q % 2) * 0.5, RD_Y1 - 2.6 - (q % 3) * 0.2, 0.35 + q * 0.3), L=10.0, rot=(0, math.pi / 2, rnd.uniform(-0.06, 0.06)))
        B.block(bx - 12.4, bx - 1.8, RD_Y1 - 4.0, RD_Y1 - 1.2, 0, 2.8, tag="ladders")
        for cx_ in (bx - 10.0, bx - 4.6): B.box((0.18, 2.4, 2.9), (cx_, RD_Y1 - 2.7, 1.45), mat("#55565E", rough=0.4, metal=0.8), 0.02, solid=False)      # the chain
    # ---- the ten slabs: a stepped mass, numbers and pay on every front wall, empty ladder hooks, houses that get richer
    for k in range(2, 11):
        y0, y1 = _rd_y(k); top = (k - 1) * RD_Z
        B.box((RD_W, y1 - y0, top), (0, (y0 + y1) / 2, top / 2), stone, 0.08, solid=False)
        B.box((RD_W + 0.2, 0.2, RD_Z), (0, y0 - 0.02, top - RD_Z / 2), face, 0.0, solid=False)
        B.block(-RD_W / 2, RD_W / 2, y0, y1, 0, top, tag="slab")
        B.box((RD_W + 0.4, 0.7, 0.5), (0, y0 + 0.2, top + 0.25), "#BDB4A2", 0.05, solid=False)          # a lip on the edge
        ds = str(k); dh = 5.4; dw = dh * 0.78
        for i, ch in enumerate(ds): K.digit7(B, int(ch), (-(len(ds) - 1) * dw / 2 + i * dw, y0 - 0.16, top - RD_Z + 5.7), h=dh, color="#2E3A5C", t=0.75)
        _sign_text(B, f"PAYS {2 ** (k - 1)}", (0, y0 - 0.2, top - RD_Z + 1.5), 1.25, "#B3202A", face=-1, emit=0.05)
        for hx in (8.0, 9.6):                           # two empty hooks where a ladder would hang
            B.box((0.35, 0.8, 0.35), (hx, y0 - 0.4, top - 0.9), "#4A4C55", 0.02, solid=False); B.box((0.35, 0.35, 0.7), (hx, y0 - 0.75, top - 0.6), "#4A4C55", 0.02, solid=False)
        if k <= 3: wall, roof = hut[k % 3], "#5B4A3A"
        elif k <= 7: wall, roof = ("#C0634A", "#B5573F", "#CC7055")[k % 3], "#7A3B2E"
        else: wall, roof = "#F7F4EC", "#E3B341"
        for sx in (-1, 1):
            K.house(B, (sx * 10.2, y0 + RD_D * 0.62, top), w=5, d=4.5, h=3.8, wall=wall, roof=roof, rz=0.0, night=night, rnd=random.Random(k * 11 + sx), s=1.55)
            if k >= 8: _rd_lantern(B, (sx * 5.6, y0 + 3.0, top), dark, night)
    for sx in (-1, 1):                                  # the hill the steps are cut into: grass shoulders both sides
        ya, yb, zb = RD_Y1 - 6.0, RD_GY + 4.0, RD_TOP - 5.0      # the shoulder stays a few units under the edge of every slab
        L = math.hypot(yb - ya, zb); a = math.atan2(zb, yb - ya); sl = lambda y: (y - ya) / (yb - ya) * zb
        B.box((130, L, 8), (sx * (RD_W / 2 + 65), (ya + yb) / 2 + math.sin(a) * 4.0, zb / 2 - math.cos(a) * 4.0), grass, 0, rot=(a, 0, 0), solid=False)
        for q in range(12):
            ty = 30 + (q % 7) * 26; K.tree(B, (sx * rnd.uniform(24, 110), ty, sl(ty) - 0.4), s=1.4, rnd=rnd)
    # ---- the gate wall after square ten
    gz0, gz1, gw, gh = RD_TOP, RD_TOP + 18.0, 10.0, 13.0
    dk = tex_mat("bricks", "#5C5A63", "#4E4C55", scale=0.6, axis="y", c3="#45434B")
    for sx in (-1, 1):
        B.box((RD_W / 2 - gw / 2, 4.0, gz1 - gz0), (sx * (RD_W / 4 + gw / 4), RD_GY + 2.0, (gz0 + gz1) / 2), dk, 0.05, tag="gatewall")
        B.box((5.0, 5.0, gz1 - gz0 + 4), (sx * (RD_W / 2 + 2.5), RD_GY + 2.0, (gz0 + gz1 + 4) / 2), dk, 0.08, tag="gatewall")
    B.box((gw, 4.0, gz1 - gz0 - gh), (0, RD_GY + 2.0, gz0 + gh + (gz1 - gz0 - gh) / 2), dk, 0.05, tag="gatewall")
    _sign_text(B, "SQUARES 11-20", (0, RD_GY - 0.1, gz0 + gh + 2.5), 1.6, "#FFD54A", face=-1, emit=0.5)
    door = tex_mat("planks", "#6E4A2E", "#5E3F27", scale=1.0, axis="z")
    if gate_open:
        for sx in (-1, 1): B.box((0.8, gw / 2, gh), (sx * (gw / 2 - 0.4), RD_GY + 4.0 + gw / 4, gz0 + gh / 2), door, 0.04, solid=False)
        B.box((gw - 0.2, 0.1, gh - 0.1), (0, RD_GY + 4.3, gz0 + gh / 2), mat("#FFFFFF", emit=6.0), 0, solid=False)      # only white light behind
    else:
        for sx in (-1, 1):
            B.box((gw / 2 - 0.05, 0.8, gh), (sx * gw / 4, RD_GY + 0.4, gz0 + gh / 2), door, 0.04, tag="gate")
            for zz in (2.5, gh - 2.5): B.box((gw / 2 - 0.6, 0.15, 0.5), (sx * gw / 4, RD_GY - 0.05, gz0 + zz), "#2B2B30", 0, solid=False)
        B.box((0.5, 0.2, 0.5), (0.5, RD_GY - 0.15, gz0 + gh / 2), "#C9A646", 0, solid=False); B.box((0.5, 0.2, 0.5), (-0.5, RD_GY - 0.15, gz0 + gh / 2), "#C9A646", 0, solid=False)
    for sx in (-1, 1): _rd_lantern(B, (sx * 7.4, RD_GY - 1.2, gz0), dark, night)
    # ---- behind: the back of the hill, the polished slide and the pit of square zero
    px, py, pr = RD_PIT; pz = 8.0
    by0, bz0, by1, bz1 = RD_GY + 4.0, RD_TOP, py - pr - 2.0, pz
    L = math.hypot(by1 - by0, bz0 - bz1); a = -math.atan2(bz0 - bz1, by1 - by0)
    B.box((RD_W + 40, L, 6), (0, (by0 + by1) / 2, (bz0 + bz1) / 2 - 3.2), grass, 0, rot=(a, 0, 0), solid=False)
    B.box((RD_W + 40, by0 - RD_GY + 6, 4), (0, RD_GY + 2, RD_TOP - 2.0), stone, 0, solid=False)
    B.box((6.0, L + 4, 0.6), (0, (by0 + by1) / 2 + 1, (bz0 + bz1) / 2 + 0.35), mat("#E4E6EE", rough=0.08, metal=0.3), 0.1, rot=(a, 0, 0), solid=False)
    for sx in (-1, 1): B.box((0.6, L + 4, 1.4), (sx * 3.2, (by0 + by1) / 2 + 1, (bz0 + bz1) / 2 + 0.9), "#B8B9C2", 0.1, rot=(a, 0, 0), solid=False)
    B.cyl(pr, 0.2, (px, py, 0.02), tex_mat("noise", "#4E3E2E", "#3F3124", scale=1.5), n=40, solid=False)
    for q in range(28):                                 # the pit wall: a ring of earth blocks
        t = q / 28 * 2 * math.pi
        with B.at((px + (pr + 1.2) * math.sin(t), py + (pr + 1.2) * math.cos(t), 0), rz=-t):
            B.box((4.6, 2.6, pz), (0, 0, pz / 2), tex_mat("noise", "#6B563F", "#5A4733", scale=1.2), 0.1, tag="pitwall")
    K.digit7(B, 0, (px, py + pr - 0.2, 4.2), h=5.2, color="#F4F1E8", t=0.7)      # the far wall of the pit: square ZERO
    gold = mat("#FFC93B", rough=0.25, metal=0.9); empty = bool(x_.get("empty"))
    for q in range(10):                                  # half-dug coin heaps, picks and buckets
        cx, cy = px + rnd.uniform(-13, 13), py + rnd.uniform(-6, 13)
        if math.hypot(cx - px, cy - py) > pr - 3 or abs(cx - px) < 4.5 and cy < py + 4: continue
        B.sphere(1.1, (cx, cy, 0.0), mat("#5A4733", rough=0.9), scale=(1.4, 1.2, 0.6), n=10, solid=False)
        for g in range(6): B.cyl(0.2, 0.06, (cx + rnd.uniform(-0.9, 0.9), cy + rnd.uniform(-0.7, 0.7), 0.5 + rnd.uniform(0, 0.25)), gold, n=8, rot=(rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), 0), solid=False)
        if q % 2 == 0:
            r_ = rnd.uniform(0, math.pi)
            with B.at((cx + 1.6, cy, 0.15), rz=r_):
                B.box((0.16, 2.6, 0.16), (0, 0, 0), WOOD_D, 0, solid=False); B.box((1.4, 0.2, 0.22), (0, 1.25, 0), "#6A6C74", 0.02, solid=False)
    if str(x_.get("ladders") or "") == "down":
        for q in range(7):                               # Mr. Toll's ladders against the near and side walls of the pit
            t = (q - 3) * 0.42
            lx, ly = px + (pr - 0.9) * math.sin(t + math.pi), py + (pr - 0.9) * math.cos(t + math.pi)
            with B.at((lx, ly, pz / 2 + 0.6), rz=-(t + math.pi)):
                _rd_ladder(B, (0, 0, 0), L=11.0, rot=(-0.3, 0, 0))
    for q in range(5):                                   # lanterns round the pit
        t = (q - 2) * 0.55
        _rd_lantern(B, (px + (pr - 2.2) * math.sin(t), py + (pr - 2.2) * math.cos(t), 0.0), True, night)
    B.box((6.0, 3.0, 6.5), (px + pr * math.sin(0.9), py + pr * math.cos(0.9), 3.25), "#17130F", 0.05, solid=False)      # the cart tunnel
    # ---- the chalk squares (from the foot of the hill towards the lens, right of the plaza)
    B.box((12, 280, 0.12), (RD_CHX, -110, -0.01), tex_mat("noise", "#E2D6BA", "#D6C9A9", scale=4), 0, solid=False)
    for n in range(2, chalk_n + 1):
        cy = _rd_chalk_y(n)
        for (bx_, by_, bw, bd) in ((RD_CHX, cy - 2.4, 4.9, 0.2), (RD_CHX, cy + 2.4, 4.9, 0.2), (RD_CHX - 2.4, cy, 0.2, 4.9), (RD_CHX + 2.4, cy, 0.2, 4.9)):
            B.box((bw, bd, 0.03), (bx_, by_, 0.07), "#FAFAF5", 0, solid=False)
        ds = str(n); dh = 2.2; dw = dh * 0.7
        for i, ch in enumerate(ds):
            with B.at((RD_CHX - (len(ds) - 1) * dw / 2 + i * dw, cy, 0.08), rot=(-math.pi / 2, 0, 0)): K.digit7(B, int(ch), (0, 0, 0), h=dh, color="#FAFAF5", t=0.22)
    _sky_dressing(B, rnd, time, hills=False, n_clouds=0); K.mountains(B, rnd, y=420, n=8, color="#8FA3C4")
    K.clouds(B, rnd, time, n=9, y0=300, y1=440, z0=120, z1=175, spread=170)      # high and far: never in front of the hill
    amb = _amb(time)
    if spot == "far":       # the whole staircase, from high in front of the plaza: '2' at the bottom, the gate at the top
        return dict(hero=(0.0, -48.0, 46.0), zone=[], lanes=[], wide=(0.0, 140.0, 22.0), ambient=amb, hide_hero=True, climb=True, force_kind="wide")
    if spot == "behind":    # from just over the wall: the slide going down and the pit at its foot
        return dict(hero=(0.0, RD_GY + 32.0, RD_TOP - 10.0), zone=[], lanes=[], wide=(0.0, py, 0.0), ambient=amb, hide_hero=True, climb=True, force_kind="wide")
    if spot == "gatetop":
        return dict(hero=(0.0, RD_GY + 2.0, gz1 + 0.1), zone=[], lanes=[], wide=(0.0, py, 0.0), ambient=amb, climb=True)
    if spot in ("gate", "ten"):
        hy = RD_GY - (5.5 if spot == "gate" else 13.0); hz = RD_TOP + 0.1
        return dict(hero=(0.0, hy, hz), zone=[(-12.5, -2.8, hy - 1.0, hy + 3.0, hz), (2.8, 12.5, hy - 1.0, hy + 3.0, hz)],
                    lanes=[(0.0, RD_GY - 1.5, 0.0, hy)] if spot == "gate" else [(-9.0, hy, 0.0, hy)], wide=(0.0, RD_GY + 10.0, RD_TOP + 9.0), ambient=amb, climb=True,
                    strolls=[(hy + 2.5, -11.0, 11.0, hz)])
    if spot == "three":
        y0, y1 = _rd_y(3); hz = 2 * RD_Z + 0.1; hy = y0 + 5.0
        return dict(hero=(0.0, hy, hz), zone=[(-12.5, -2.8, hy, hy + 4.0, hz), (2.8, 12.5, hy, hy + 4.0, hz)], lanes=[(-9.0, hy, 0.0, hy)],
                    wide=(0.0, y1 + 30.0, hz + 10.0), ambient=amb, climb=True)
    if spot == "ladder":
        hx, hy = 12.5, 8.0      # in front of the booth: the price board, the chained pile and the empty hooks behind (clear of the arch)
        return dict(hero=(hx, hy, 0.1), zone=[], lanes=[(hx + 8.0, hy, hx, hy)], wide=(hx - 3.0, RD_Y1 + 2.0, 7.0), ambient=amb)
    if spot == "pit":
        hy = py - 4.0
        return dict(hero=(px, hy, 0.25), zone=[(px - 13.0, px - 2.8, hy, hy + 10.0, 0.25), (px + 2.8, px + 13.0, hy, hy + 10.0, 0.25)],
                    lanes=[(px - 8.0, hy, px, hy)], wide=(px, py + pr, 4.0), ambient=amb)
    if spot == "chalk":
        hy = _rd_chalk_y(chalk_n)
        return dict(hero=(RD_CHX, hy, 0.1), zone=[(RD_CHX - 16.0, RD_CHX - 4.0, hy - 1.0, hy + 12.0, 0.1), (RD_CHX + 4.0, RD_CHX + 16.0, hy - 1.0, hy + 12.0, 0.1)],
                    lanes=[(RD_CHX, hy + 6.6, RD_CHX, hy)], wide=(RD_CHX - 20.0, 60.0, 20.0), ambient=amb)
    return dict(hero=(0.0, 0.0, 0.1), zone=[(-13.0, -3.0, -1.0, 6.5, 0.1), (3.0, 13.0, -1.0, 6.5, 0.1)], lanes=[(0.0, 8.0, 0.0, 0.0)],
                wide=(0.0, 60.0, 22.0), ambient=amb, strolls=[(5.0, -12.0, 12.0, 0.1)])
def set_sky(sc, B, time="night", seed=0, opts=None):
    """Above the clouds (story 'gravity turns off at 6 PM'): no ground at all, a sea of clouds below, cloud towers far away,
    stars and a big moon at night. People and lost things hang here on the shot's "float" (engine/gravity.py)."""
    rnd = random.Random(seed); night = time == "night"
    K.outdoor_light(sc, time)
    col = {"day": "#FFFFFF", "sunset": "#FFD9C2", "night": "#5A6CB0"}[time]; em = {"day": 0.25, "sunset": 0.3, "night": 0.16}[time]
    m1 = mat(col, rough=1.0, emit=em); m2 = mat(shade(col, 0.9), rough=1.0, emit=em * 0.8)
    for k in range(150):                              # the sea of clouds under everybody's feet
        y = rnd.uniform(-22, 230); x = rnd.uniform(-1, 1) * (50 + y * 0.9); s = rnd.uniform(5, 11) * (1 + y / 160)
        B.sphere(s, (x, y, -5.5 - s * 0.42 + rnd.uniform(-1.2, 0.5)), m1 if k % 3 else m2, scale=(1.5, 1.2, 0.5), n=10, solid=False)
    for k in range(9):                                # cloud towers on the horizon
        x = -150 + k * 37 + rnd.uniform(-8, 8); y = rnd.uniform(150, 230); s = rnd.uniform(12, 22)
        for j in range(4): B.sphere(s * (1 - j * 0.18), (x + rnd.uniform(-5, 5), y, -4 + j * s * 0.55), m1, scale=(1.3, 1.0, 0.8), n=10, solid=False)
    for k in range(7):                                # a few wisps at eye level, far away
        x = rnd.uniform(-70, 70); y = rnd.uniform(60, 140); z = rnd.uniform(6, 30); s = rnd.uniform(3, 6)
        for j in range(3): B.sphere(s * rnd.uniform(0.6, 1.0), (x + (j - 1) * s * 0.8, y, z), m2, scale=(1.4, 0.8, 0.5), n=10, solid=False)
    if night: K.stars(B, rnd, n=110)
    K.sun_disc(B, time)
    z = 0.0
    return dict(hero=(0, 2.8, z), zone=[(-11, 11, 4.2, 17.5, z)], wide=(0, 12, 4.0), ambient=[])


SETS = {
    "sky": set_sky,
    "hospital": set_hospital,
    "tower": set_tower, "floor": set_floor, "hill": set_hill, "bridge": set_bridge, "clock": set_clock, "seesaw": set_seesaw, "road": set_road,
    "street": set_street, "bleachers": set_bleachers, "classroom": set_classroom, "bedroom": set_bedroom,
    "park": set_park, "gym": set_gym, "stage": set_stage, "shop": set_shop,
    "kitchen": set_kitchen, "supermarket": set_supermarket, "beach": set_beach, "snow": set_snow, "bus": set_bus,
    "pool": set_pool, "office": set_office, "city": set_city, "cafe": set_cafe,
}
INDOOR = ("classroom", "bedroom", "gym", "shop", "kitchen", "supermarket", "bus", "office", "cafe", "floor", "hospital")
OUTDOOR = ("sky", "street", "bleachers", "park", "stage", "beach", "snow", "pool", "city", "tower", "hill", "bridge", "clock", "seesaw", "road")


# ---------------------------------------------------------------- mirrored layouts
# Bernat (14-dic): "the same 4 frames with other colours". Half of the set seeds build the room mirrored left<->right
# (bed, desk, counters, shelves swap sides), so the same set looks like a different place in another story.
MIRROR_OK = ("hospital", "classroom", "bedroom", "gym", "shop", "kitchen", "supermarket", "office", "cafe", "street", "park", "beach", "snow", "pool")


def wants_mirror(set_name, seed):
    return set_name in MIRROR_OK and (int(seed) // 7) % 2 == 1


def mirror_set(B, A, new_objects):
    """Reflect a freshly built set in x (before B.flush()). Geometry is truly mirrored (all pieces are plain colours or
    object-space procedurals, no text); lights and other loose objects are reflected by S·M·S, so they keep their
    handedness. The anchor dict A is rewritten in place. Returns A."""
    from mathutils import Matrix
    for vs, fs, mi in B.groups.values():
        vs[:] = [(-v[0], v[1], v[2]) for v in vs]
        fs[:] = [tuple(reversed(f)) for f in fs]          # keep normals pointing out after the reflection
    B.obs[:] = [(-x1, -x0, y0, y1, z0, z1, tag) for (x0, x1, y0, y1, z0, z1, tag) in B.obs]
    S = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))
    for o in new_objects:
        if o.parent is None: o.matrix_world = S @ o.matrix_world @ S
    P = lambda p: (-p[0],) + tuple(p[1:])
    if A.get("hero"): A["hero"] = P(A["hero"])
    if A.get("wide"): A["wide"] = P(A["wide"])
    if A.get("clerk"): A["clerk"] = P(A["clerk"])
    if A.get("spots"): A["spots"] = [P(p) for p in A["spots"]]
    if A.get("zone"): A["zone"] = [(-x1, -x0, y0, y1, z) for (x0, x1, y0, y1, z) in A["zone"]]
    for k in ("lanes", "swim"):
        if A.get(k): A[k] = [(-x0, y0, -x1, y1) for (x0, y0, x1, y1) in A[k]]
    if A.get("strolls"): A["strolls"] = [(y, -x1, -x0, z) for (y, x0, x1, z) in A["strolls"]]
    if A.get("bounds"):
        x0, x1, y0, y1, z1 = A["bounds"]; A["bounds"] = (-x1, -x0, y0, y1, z1)
    seat = lambda s: (-s[0], s[1], s[2], -s[3]) + tuple(s[4:])
    if A.get("hero_seat"): A["hero_seat"] = seat(A["hero_seat"])
    if A.get("seats"): A["seats"] = [seat(s) for s in A["seats"]]
    if A.get("bed"):
        b = dict(A["bed"]); b["pos"] = P(b["pos"]); b["yaw"] = -b.get("yaw", -math.pi / 2); b["turn"] = -b.get("turn", 1.0); A["bed"] = b
    A["mirror"] = True
    return A
