"""Collision system: nothing in Cubeville may pass through anything else.

Placement time (cheap, analytic): every character has an oriented footprint rectangle that depends on its action
(arms up, legs forward, a whole body length when it falls...). Spots, walking lanes and camera positions are tested
against the set's obstacle boxes and against each other before anything is animated.

Audit time (tests only, `director.py --audit`): real geometry check. Every mesh part of every character is compared,
as an oriented 3D box, with the obstacle boxes and with the parts of every other character on sampled frames.
"""
import math


def rect(cx, cy, yaw, foot, pad=0.0):
    """Corners of a character footprint. foot = (half width, front reach, back reach); the character faces local -Y."""
    hx, yf, yb = foot
    sn, cs = math.sin(yaw), math.cos(yaw)
    pts = []
    for lx, ly in ((-hx - pad, -yf - pad), (hx + pad, -yf - pad), (hx + pad, yb + pad), (-hx - pad, yb + pad)):
        pts.append((cx + cs * lx - sn * ly, cy + sn * lx + cs * ly))
    return pts


def box_rect(o, pad=0.0):
    return [(o[0] - pad, o[2] - pad), (o[1] + pad, o[2] - pad), (o[1] + pad, o[3] + pad), (o[0] - pad, o[3] + pad)]


def overlap(A, B):
    """Separating-axis test for two convex quads."""
    for P in (A, B):
        for i in range(len(P)):
            x0, y0 = P[i]; x1, y1 = P[(i + 1) % len(P)]
            nx, ny = y1 - y0, x0 - x1
            a = [nx * x + ny * y for x, y in A]; b = [nx * x + ny * y for x, y in B]
            if max(a) <= min(b) or max(b) <= min(a): return False
    return True


class World:
    def __init__(self, obs, bounds=None):
        self.obs = list(obs); self.bounds = bounds; self.chars = []      # chars: (rect, z0, z1, name)

    def hits(self, r, z, ignore=(), h=4.9, zpad=0.25):
        """Names of what the footprint rect r (character standing at height z) would intersect."""
        out = []
        xs = [p[0] for p in r]; ys = [p[1] for p in r]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        for o in self.obs:
            if o[6] in ignore or o[5] < z + zpad or o[4] > z + h: continue
            if o[0] >= x1 or o[1] <= x0 or o[2] >= y1 or o[3] <= y0: continue
            if overlap(r, box_rect(o)): out.append(o[6] or "obj")
        for (cr, cz0, cz1, name) in self.chars:
            if name in ignore or cz1 < z or cz0 > z + h: continue
            if overlap(r, cr): out.append(name)
        if self.bounds:
            bx0, bx1, by0, by1 = self.bounds[:4]
            if x0 < bx0 - 0.9 or x1 > bx1 + 0.9 or y1 > by1 + 1.0: out.append("bounds")
        return out

    def free(self, x, y, z, yaw, foot, pad=0.12, ignore=()):
        return not self.hits(rect(x, y, yaw, foot, pad), z, ignore)

    def add(self, name, x, y, z, yaw, foot, pad=0.0):
        self.chars.append((rect(x, y, yaw, foot, pad), z, z + 4.9, name))

    def add_path(self, name, a, b, z, foot):
        yaw = math.atan2(b[0] - a[0], -(b[1] - a[1]))
        L = math.hypot(b[0] - a[0], b[1] - a[1]); hx = foot[0]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        self.chars.append((rect(mx, my, yaw, (hx, L / 2 + foot[1], L / 2 + foot[2])), z, z + 4.9, name))

    def path_free(self, a, b, z, foot, ignore=(), pad=0.1):
        yaw = math.atan2(b[0] - a[0], -(b[1] - a[1]))
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        return not self.hits(rect(mx, my, yaw, (foot[0], L / 2 + foot[1], L / 2 + foot[2]), pad), z, ignore)

    def find_spot(self, x, y, z, yaw, foot, rnd, tries=60, step=0.35, ignore=(), fwd_bias=0.0):
        """Nearest free spot around (x, y) on a growing spiral. None if the area is packed."""
        if self.free(x, y, z, yaw, foot, ignore=ignore): return (x, y, z)
        a0 = rnd.uniform(0, 6.28)
        for k in range(1, tries):
            r = step * k ** 0.75 * 1.6; a = a0 + k * 2.4
            q = (x + r * math.cos(a), y + r * math.sin(a) * 0.8 + fwd_bias * r, z)
            if self.free(q[0], q[1], z, yaw, foot, ignore=ignore): return q
        return None

    def segment_blocked(self, p, q, skip=(), radius=0.15, tall_only=0.0):
        """Does the straight segment p->q (3D) pass through an obstacle or a character? (camera line of sight)"""
        boxes = [(o[0], o[1], o[2], o[3], o[4], o[5], o[6]) for o in self.obs if o[6] not in skip and o[5] - o[4] >= tall_only]
        for (cr, z0, z1, name) in self.chars:
            if name in skip or ("npc" in skip and name.startswith("npc")) or ("with" in skip and name.startswith("with")): continue
            xs = [c[0] for c in cr]; ys = [c[1] for c in cr]
            boxes.append((min(xs) + 0.5, max(xs) - 0.5, min(ys), max(ys), z0, z1 - 0.2, name))
        for b in boxes:
            t0, t1 = 0.0, 1.0; ok = True
            for i, (lo, hi) in enumerate(((b[0], b[1]), (b[2], b[3]), (b[4], b[5]))):
                d = q[i] - p[i]; lo -= radius; hi += radius
                if abs(d) < 1e-9:
                    if p[i] < lo or p[i] > hi: ok = False; break
                else:
                    a, c = (lo - p[i]) / d, (hi - p[i]) / d
                    if a > c: a, c = c, a
                    t0, t1 = max(t0, a), min(t1, c)
                    if t0 > t1: ok = False; break
            if ok: return b[6] or "obj"
        return None

    def lift_needed(self, p, pad=0.5):
        """How far a point must be raised to clear every obstacle it is inside of (0 if it is in free space)."""
        up = 0.0
        for o in self.obs:
            if o[0] - pad < p[0] < o[1] + pad and o[2] - pad < p[1] < o[3] + pad and o[4] - pad < p[2] < o[5] + pad and o[5] - o[4] < 4.0:
                up = max(up, o[5] + pad + 0.1 - p[2])
        return up

    def point_inside(self, p, pad=0.5, min_h=0.0):
        for o in self.obs:
            if o[5] - o[4] < min_h: continue
            if o[0] - pad < p[0] < o[1] + pad and o[2] - pad < p[1] < o[3] + pad and o[4] - pad < p[2] < o[5] + pad: return o[6] or "obj"
        return None


# ---------------------------------------------------------------- geometric audit (tests only)
def _obb(o):
    """World-space oriented box of a mesh object: centre, 3 axes (unit), half sizes."""
    from mathutils import Vector
    bb = [Vector(c) for c in o.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    M = o.matrix_world; c = M @ ((lo + hi) / 2)
    axes = []; half = []
    for i in range(3):
        a = M.to_3x3().col[i]; L = a.length
        axes.append(a / L if L > 1e-9 else a); half.append((hi[i] - lo[i]) / 2 * L)
    return c, axes, half


def _aabb_obb(b):
    from mathutils import Vector
    c = Vector(((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2))
    return c, [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))], [(b[1] - b[0]) / 2, (b[3] - b[2]) / 2, (b[5] - b[4]) / 2]


def _penetration(A, B):
    """Penetration depth of two OBBs (0 = separated)."""
    ca, aa, ha = A; cb, ab, hb = B
    d = cb - ca; best = 1e9
    axes = list(aa) + list(ab)
    for i in range(3):
        for j in range(3):
            x = aa[i].cross(ab[j])
            if x.length > 1e-4: axes.append(x.normalized())
    for ax in axes:
        ra = sum(abs(ax.dot(aa[i])) * ha[i] for i in range(3)); rb = sum(abs(ax.dot(ab[i])) * hb[i] for i in range(3))
        pen = ra + rb - abs(d.dot(ax))
        if pen <= 0: return 0.0
        best = min(best, pen)
    return best


def audit(sc, chars, obs, frames, tol=0.12, allow=None):
    """chars: {name: root object}. Returns a list of (frame, a, b, depth) for every interpenetration deeper than tol.
    allow: {char name: set of obstacle tags it may touch (its own chair, its bed...)}."""
    import bpy
    allow = allow or {}
    parts = {}
    for name, root in chars.items():
        parts[name] = [o for o in root.children_recursive if o.type == 'MESH' and "_face_" not in o.name and "_logo" not in o.name]
    found = []; seen = set()
    solid = [(_aabb_obb(o), o[6] or "obj") for o in obs if o[5] - o[4] > 0.3]
    for f in frames:
        sc.frame_set(f); bpy.context.view_layer.update()
        obbs = {n: [(_obb(o), o.name) for o in ps if not o.hide_render] for n, ps in parts.items()}
        cents = {n: (chars[n].matrix_world.translation.copy()) for n in chars}
        names = list(chars)
        for i, a in enumerate(names):
            for (bx, tag) in solid:
                if tag in allow.get(a, ()): continue
                if (bx[0] - cents[a]).length > max(bx[2]) * 1.8 + 7: continue
                for (pa, pn) in obbs[a]:
                    dep = _penetration(pa, bx)
                    if dep > tol and (a, tag) not in seen:
                        seen.add((a, tag)); found.append((f, pn, tag, round(dep, 2)))
            for b in names[i + 1:]:
                if (cents[a] - cents[b]).length > 8: continue
                for (pa, pn) in obbs[a]:
                    for (pb, pm) in obbs[b]:
                        dep = _penetration(pa, pb)
                        if dep > tol and (a, b) not in seen:
                            seen.add((a, b)); found.append((f, pn, pm, round(dep, 2)))
    return found
