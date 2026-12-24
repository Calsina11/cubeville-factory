"""Physics of the BOUNCY BALL MACHINE video (0 % ... 100 % bouncy): one red ball drops into a marble tray, has to bounce over a
spinning gold roller into a second tray, over a taller roller, and finally land in a gold cup.

The ball is a disc in the (x, z) plane with spin. Contacts are spring-dampers, so every bounce takes a real (short) time and the
ball is really pressed against the surface for a few milliseconds: that depth is what scene.py draws as squash.
The damping of the spring gives the restitution of the level.
"""
import math

G = 28.0
R = 0.46                                  # ball radius
HZ = 4800                                 # integration steps per second
REC = 240                                 # recorded samples per second
# ---- geometry shared with scene.py: (x, z), everything is extruded along y ----
TILT1, TILT2 = math.radians(-4.0), math.radians(4.0)          # the trays lean towards their roller
TRAY1 = dict(x0=-3.6, x1=0.70, z=5.55, th=0.34)               # top surface height at x1; tilted by TILT1 around (x1, z)
TRAY2 = dict(x0=0.0, x1=3.6, z=2.55, th=0.34)               # top surface height at x0; tilted by TILT2 around (x0, z)
ROLL1 = dict(x=1.04, z=5.55, r=0.34, w=2.4)                   # lip of tray 1: top 0.34 above the floor
ROLL2 = dict(x=-0.40, z=2.74, r=0.42, w=-2.4)                 # lip of tray 2: top 0.61 above the floor
WALL_L, WALL_R = -2.52, 2.52                                  # marble pillars at the edges of the picture
CUP = dict(x=-1.30, z0=-1.50, w=1.30, h=0.85, t=0.13)         # centre x, base z, inner width, inner depth, wall thickness
FLOOR = -1.50
FIL = 0.07


def prims(cup_x=None):
    """Colliders: ("box", cx, cz, hx, hz, angle, fillet, mu, ke, name) or ("circ", cx, cz, r, w, mu, ke, name).
    ke scales the restitution of the ball on that surface."""
    c = dict(CUP); c["x"] = CUP["x"] if cup_x is None else cup_x
    P = []
    for T, a, piv in ((TRAY1, TILT1, "x1"), (TRAY2, TILT2, "x0")):
        L = T["x1"] - T["x0"]; px = T[piv]; s = -1 if piv == "x1" else 1
        cx = px + s * (L / 2) * math.cos(a) + (T["th"] / 2) * math.sin(a); cz = T["z"] + s * (L / 2) * math.sin(a) - (T["th"] / 2) * math.cos(a)
        P.append(("box", cx, cz, L / 2, T["th"] / 2, a, FIL, 0.30, 1.0, "tray"))
    for Rr in (ROLL1, ROLL2): P.append(("circ", Rr["x"], Rr["z"], Rr["r"], Rr["w"], 0.22, 0.9, "roller"))
    P.append(("box", WALL_L - 1.0, 3.0, 1.0, 8.0, 0.0, 0.0, 0.2, 0.9, "wall"))
    P.append(("box", WALL_R + 1.0, 3.0, 1.0, 8.0, 0.0, 0.0, 0.2, 0.9, "wall"))
    P.append(("box", 0.0, FLOOR - 1.0, 8.0, 1.0, 0.0, 0.0, 0.35, 0.8, "floor"))
    x, z0, w, h, t = c["x"], c["z0"], c["w"], c["h"], c["t"]
    P.append(("box", x - w / 2 - t / 2, z0 + (h + t) / 2, t / 2, (h + t) / 2, 0.0, t / 2 - 0.005, 0.25, 0.62, "cup"))
    P.append(("box", x + w / 2 + t / 2, z0 + (h + t) / 2, t / 2, (h + t) / 2, 0.0, t / 2 - 0.005, 0.25, 0.62, "cup"))
    P.append(("box", x, z0 + t / 2, w / 2 + t, t / 2, 0.0, 0.02, 0.45, 0.72, "cupfloor"))
    return P


def dist(p, x, z):
    """Signed distance and outward normal of one collider."""
    if p[0] == "circ":
        dx, dz = x - p[1], z - p[2]; d = math.hypot(dx, dz) or 1e-9
        return d - p[3], dx / d, dz / d
    _, cx, cz, hx, hz, a, f = p[:7]
    ca, sa = math.cos(a), math.sin(a); lx = (x - cx) * ca + (z - cz) * sa; lz = -(x - cx) * sa + (z - cz) * ca
    qx, qz = abs(lx) - (hx - f), abs(lz) - (hz - f)
    if qx > 0 and qz > 0:
        d = math.hypot(qx, qz); nx, nz = qx / d * (1 if lx > 0 else -1), qz / d * (1 if lz > 0 else -1); d -= f
    elif qx > qz: d = qx - f; nx, nz = (1 if lx > 0 else -1), 0.0
    else: d = qz - f; nx, nz = 0.0, (1 if lz > 0 else -1)
    return d, nx * ca - nz * sa, nx * sa + nz * ca


LEVELS = [
    dict(name="0% BOUNCY",   b=0.00, e=0.10, tc=0.022),
    dict(name="25% BOUNCY",  b=0.25, e=0.44, tc=0.034),
    dict(name="50% BOUNCY",  b=0.50, e=0.62, tc=0.042),
    dict(name="75% BOUNCY",  b=0.75, e=0.77, tc=0.048),
    dict(name="100% BOUNCY", b=1.00, e=0.90, tc=0.054),
]


def simulate(lv, init, seconds=9.0, cup_x=None, record=True):
    """init: pos (x, z), vel (vx, vz), spin. Returns samples at REC Hz and a summary."""
    P = prims(cup_x); cx = CUP["x"] if cup_x is None else cup_x
    x, z = init["pos"]; vx, vz = init["vel"]; th = 0.0; om = init.get("spin", 0.0)
    dt = 1.0 / HZ; w0 = math.pi / lv["tc"]; k = w0 * w0; inert = 0.4 * R * R
    zeta = {}
    for p in P:
        e = max(0.03, min(0.97, lv["e"] * p[-2])); le = math.log(e); zeta[p[-1]] = -le / math.hypot(math.pi, le)
    touching = set(); S = []; hits = []; still = 0.0; every = HZ // REC
    seen = dict(tray1=False, tray2=False, over1=False, over2=False, cup=False, rim=0, entries=0); was_in = False
    mouth = CUP["z0"] + CUP["t"] + CUP["h"]
    for i in range(int(seconds * HZ)):
        fx, fz, tq = 0.0, -G, 0.0; dep = 0.0; dn = (0.0, 1.0); now = set(); slide = 0.0
        for j, p in enumerate(P):
            if p[-1] == "floor" and abs(x - cx) < CUP["w"] / 2: continue      # inside the cup only the cup's own floor counts
            d, nx, nz = dist(p, x, z); d -= R
            if d >= 0: continue
            now.add(j)
            if p[0] == "circ": sx, sz = -p[4] * (z + (-R) * nz - p[2]), p[4] * (x + (-R) * nx - p[1])
            else: sx = sz = 0.0
            rx, rz = -R * nx, -R * nz                              # ball centre -> contact point
            ux, uz = vx - om * rz - sx, vz + om * rx - sz          # ball surface relative to the collider's surface
            vn = ux * nx + uz * nz
            if j not in touching and vn < -0.6: hits.append(dict(t=i / HZ, v=-vn, on=p[-1], x=x, z=z))
            fn = max(0.0, -k * d - 2 * zeta[p[-1]] * w0 * vn)
            tx, tz = ux - vn * nx, uz - vn * nz; vt = math.hypot(tx, tz); mu = p[-3]
            ft = mu * fn / max(vt, 0.25)
            Fx, Fz = fn * nx - ft * tx, fn * nz - ft * tz
            fx += Fx; fz += Fz; tq += rx * Fz - rz * Fx
            if -d > dep: dep = -d; dn = (nx, nz)
            slide = max(slide, vt)
            if p[-1] == "tray": seen["tray1" if j == 0 else "tray2"] = True
            if p[-1] == "cup" and z > mouth - 0.1: seen["rim"] += 1
        if now:                                                    # rolling resistance: a ball left alone comes to rest
            om -= om * 2.5 * dt; vx -= vx * 1.0 * dt
        touching = now
        vx += fx * dt; vz += fz * dt; om += tq / inert * dt; x += vx * dt; z += vz * dt; th += om * dt
        if x > ROLL1["x"] and z > TRAY2["z"] + 1.0: seen["over1"] = True
        if seen["over1"] and x < ROLL2["x"] and z < ROLL2["z"] + 2.5: seen["over2"] = True
        inside = abs(x - cx) < CUP['w'] / 2 and z < mouth
        if inside and not was_in: seen['cup'] = True; seen['entries'] += 1
        was_in = inside
        if record and i % every == 0:
            S.append((x, z, th, dep, dn[0], dn[1], slide if now else 0.0, len(now)))
        sp = math.hypot(vx, vz)
        still = still + dt if (now and sp < 0.12 and abs(om) < 0.5) else 0.0
        if still > 0.35: break
    incup = abs(x - cx) < CUP["w"] / 2 and z < mouth
    where = "cup" if incup else "floor" if z < TRAY2["z"] - 0.5 else "tray2" if z < TRAY1["z"] - 0.5 else "tray1"
    return dict(samples=S, hits=hits, end=(x, z), where=where, t=i / HZ, rest=still > 0.35, seen=seen)


VIEW = (-2.85, 2.85, -1.9, 8.2)


def draw(outs, path, cup_x=None, sc=70):
    """Debug picture: the machine and the path of every ball."""
    from PIL import Image, ImageDraw
    x0, x1, z0, z1 = VIEW; W, H = int((x1 - x0) * sc), int((z1 - z0) * sc); P = prims(cup_x)
    im = Image.new("RGB", (W * len(outs), H), (24, 28, 34))
    for n, o in enumerate(outs):
        px = im.load()
        for iy in range(0, H - 1, 2):
            for ix in range(0, W - 1, 2):
                X, Z = x0 + ix / sc, z1 - iy / sc
                if min(dist(p, X, Z)[0] for p in P) < 0:
                    for a in (0, 1):
                        for b in (0, 1): px[n * W + ix + a, iy + b] = (130, 130, 136)
        d = ImageDraw.Draw(im); S = o["samples"]
        for k in range(0, len(S), 2): d.point((n * W + (S[k][0] - x0) * sc, (z1 - S[k][1]) * sc), fill=(255, 200, 60))
        for k in range(0, len(S), 24):
            X, Z = n * W + (S[k][0] - x0) * sc, (z1 - S[k][1]) * sc; r = R * sc; d.ellipse([X - r, Z - r, X + r, Z + r], outline=(200, 60, 50))
        d.text((n * W + 6, 6), f"{o['where']} {o['t']:.1f}s", fill=(255, 255, 255))
    im.save(path)


if __name__ == "__main__":
    import time
    t0 = time.time(); outs = [simulate(lv, dict(pos=(-1.9, 8.6), vel=(1.6, -1.0), spin=0.0)) for lv in LEVELS]
    for o in outs: print(o["where"], round(o["t"], 2), o["seen"], len(o["hits"]), [round(c, 2) for c in o["end"]])
    print(round(time.time() - t0, 1), "s"); draw(outs, "/tmp/bounce.png")
