"""Bakes the CLOTH video: a square sheet with 1 ... 1,000,000 faces falls on a gold ball (Blender's own cloth solver).

Each level is simulated once here and stored in cache_<level>.npz (vertices per frame, int16); scene.py only reads them,
so the render can be split in shards.

    python experiments/asmr_cloth/bake.py [level ...]
"""
import os, sys, json, math, time
import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T


def coarse(lv):
    """Own solver for the few-face sheets: rigid panels hinged along the grid lines (springs on edges and both diagonals),
    with contact tested at many points inside every panel so the ball never pokes through a big face."""
    n = lv["grid"]; N = n + 1; rng = np.random.default_rng(5)
    g = (np.arange(N) / n - 0.5) * T.SIZE; X0 = np.array([(x, y, 0.0) for y in g for x in g])
    ya, ti = math.radians(lv.get("yaw", 0)), math.radians(lv.get("tilt", 0))
    Rz = np.array([[math.cos(ya), -math.sin(ya), 0], [math.sin(ya), math.cos(ya), 0], [0, 0, 1]]); Rx = np.array([[1, 0, 0], [0, math.cos(ti), -math.sin(ti)], [0, math.sin(ti), math.cos(ti)]])
    X = X0 @ (Rz @ Rx).T + np.array([lv.get("dx", 0), lv.get("dy", 0), T.DROP_Z]); V = np.zeros_like(X); V[:, 2] = -1.0
    idx = lambda i, j: j * N + i
    quads = np.array([(idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)) for j in range(n) for i in range(n)])
    E = set()
    for a, b, c, d in quads: E |= {(a, b), (b, c), (c, d), (min(a, d), max(a, d)), (a, c), (b, d)}
    E = np.array(sorted(E)); L0 = np.linalg.norm(X0[E[:, 0]] - X0[E[:, 1]], axis=1)
    # weak hinge springs across two panels (a little stiffness so the folds do not flap for ever)
    Hs = [(idx(i, j), idx(i + 2, j)) for j in range(N) for i in range(N - 2)] + [(idx(i, j), idx(i, j + 2)) for j in range(N - 2) for i in range(N)]
    Hs = np.array(Hs) if Hs else np.zeros((0, 2), int); H0 = np.linalg.norm(X0[Hs[:, 0]] - X0[Hs[:, 1]], axis=1) if len(Hs) else np.zeros(0)
    mass = 1.0 / N ** 2; ks = 900.0 * mass * N; kh = lv.get("hinge", 0.02) * ks; m_ = 9
    u = np.arange(m_) / (m_ - 1); uu, vv = np.meshgrid(u, u); uu = uu.ravel(); vv = vv.ravel()
    W = np.stack([(1 - uu) * (1 - vv), uu * (1 - vv), uu * vv, (1 - uu) * vv], 1)            # bilinear weights of the sample points
    kc = 1200.0 / (m_ * m_) * (16 / n ** 2); mu = lv.get("mu", 0.45); G = 9.8; dt = 1.0 / T.FPS / 200
    C = np.array([0, 0, T.BALL_Z]); half = 0.035
    out = np.zeros((lv["frames"], len(X), 3), np.float32)
    for f in range(lv["frames"]):
        for s in range(200):
            A = np.zeros_like(X); A[:, 2] -= G * mass
            for (EE, LL, k) in ((E, L0, ks), (Hs, H0, kh)):
                if not len(EE): continue
                d = X[EE[:, 1]] - X[EE[:, 0]]; L = np.linalg.norm(d, axis=1); un = d / L[:, None]
                rel = ((V[EE[:, 1]] - V[EE[:, 0]]) * un).sum(1); fm = k * (L - LL) / LL + 0.15 * math.sqrt(k * mass) * rel * 2
                np.add.at(A, EE[:, 0], un * fm[:, None]); np.add.at(A, EE[:, 1], -un * fm[:, None])
            P = np.einsum("sk,qkc->qsc", W, X[quads]); PV = np.einsum("sk,qkc->qsc", W, V[quads]); Fp = np.zeros_like(P)
            q = P - C; dist = np.linalg.norm(q, axis=2); pen = T.RB + half - dist; hit = pen > 0
            if hit.any():
                nrm = q[hit] / dist[hit, None]; vn = (PV[hit] * nrm).sum(1); fn = (kc * pen[hit] * 60 - 0.25 * vn * kc).clip(0)
                vt = PV[hit] - nrm * vn[:, None]; vtn = np.linalg.norm(vt, axis=1) + 1e-9
                Fp[hit] += nrm * fn[:, None] - vt / vtn[:, None] * (mu * fn * np.minimum(1, vtn / 0.05))[:, None]
            low = P[:, :, 2] < T.FLOOR + half
            if low.any():
                pen2 = T.FLOOR + half - P[low][:, 2]; fn = (kc * pen2 * 60 - 0.5 * PV[low][:, 2] * kc).clip(0)
                vt = PV[low].copy(); vt[:, 2] = 0; vtn = np.linalg.norm(vt, axis=1) + 1e-9
                F2 = -vt / vtn[:, None] * (0.6 * fn * np.minimum(1, vtn / 0.05))[:, None]; F2[:, 2] += fn; Fp[low] += F2
            np.add.at(A, quads, np.einsum("sk,qsc->qkc", W, Fp))
            A -= 1.2 * mass * V
            V += dt * A / mass; X += dt * V
        out[f] = X
    return out, quads


def bake(l):
    lv = T.LEVELS[l]; n = lv["grid"]
    if n <= 8:
        t0 = time.time(); out, faces = coarse(lv); finish(l, lv, out, faces, t0); return
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    sc.render.fps = T.FPS; sc.frame_start = 1; sc.frame_end = lv["frames"]
    # colliders: the ball and the floor
    bpy.ops.mesh.primitive_uv_sphere_add(radius=T.RB, segments=64, ring_count=32, location=(0, 0, T.BALL_Z)); ball = bpy.context.object
    c = ball.modifiers.new("c", "COLLISION"); ball.collision.thickness_outer = 0.02; ball.collision.thickness_inner = 0.2; ball.collision.cloth_friction = lv.get("friction", 12)
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, T.FLOOR)); fl = bpy.context.object
    fl.modifiers.new("c", "COLLISION"); fl.collision.thickness_outer = 0.02; fl.collision.cloth_friction = 20
    # the sheet
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=n, y_subdivisions=n, size=T.SIZE, location=(lv.get("dx", 0.0), lv.get("dy", 0.0), T.DROP_Z)); sh = bpy.context.object
    sh.rotation_euler = (math.radians(lv.get("tilt", 0.0)), 0, math.radians(lv.get("yaw", 0.0)))
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=False)
    m = sh.modifiers.new("cloth", "CLOTH"); s = m.settings; cs = m.collision_settings
    s.quality = lv.get("quality", 10); s.mass = 0.3 * (33 * 33) / ((n + 1) ** 2) if n < 32 else 0.3      # same weight per area at every resolution
    s.tension_stiffness = 15; s.compression_stiffness = 15; s.shear_stiffness = 5; s.bending_stiffness = lv.get("bend", 0.5)
    s.tension_damping = 5; s.compression_damping = 5; s.shear_damping = 5; s.bending_damping = 0.5; s.air_damping = 1.0
    cs.use_collision = True; cs.collision_quality = lv.get("cq", 4); cs.distance_min = 0.012
    cs.use_self_collision = n >= 16; cs.self_distance_min = min(0.012, T.SIZE / n * 0.35); cs.self_friction = 5
    m.point_cache.frame_start = 1; m.point_cache.frame_end = lv["frames"]
    out = np.zeros((lv["frames"], (n + 1) ** 2, 3), np.float32); t0 = time.time()
    for f in range(1, lv["frames"] + 1):
        sc.frame_set(f)
        ev = sh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.data
        co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); out[f - 1] = co.reshape(-1, 3)
        if f % 30 == 0: print(lv["name"], "frame", f, round(time.time() - t0), "s", "zmin", round(float(out[f - 1][:, 2].min()), 2), flush=True)
    faces = np.zeros(len(sh.data.polygons) * 4, np.int32); sh.data.polygons.foreach_get("vertices", faces)
    finish(l, lv, out, faces.reshape(-1, 4), t0)


def finish(l, lv, out, faces, t0):
    step = lv.get("store", 1)
    np.savez_compressed(os.path.join(HERE, f"cache_{l}.npz"), v=np.clip(np.round(out[::step] * T.QUANT), -32000, 32000).astype(np.int16), f=np.asarray(faces, np.int32), step=np.array(step))
    z = out[:, :, 2]; sp = np.sqrt((np.diff(out, axis=0) ** 2).sum(2)).mean(1) * T.FPS
    touch = int(np.argmax(z.min(1) < T.BALL_Z + T.RB + 0.03))
    json.dump(dict(touch=touch, speed=[round(float(x), 3) for x in sp], zmin=[round(float(x), 3) for x in z.min(1)], floor=int(np.argmax(z.min(1) < T.FLOOR + 0.05)) if (z.min(1) < T.FLOOR + 0.05).any() else -1),
              open(os.path.join(HERE, f"stats_{l}.json"), "w"))
    print(lv["name"], "done", round(time.time() - t0), "s; touch", touch, "final zmin", round(float(z[-1].min()), 2), "final zmax", round(float(z[-1].max()), 2))


if __name__ == "__main__":
    for l in ([int(x) for x in sys.argv[1:]] or range(len(T.LEVELS))): bake(l)
