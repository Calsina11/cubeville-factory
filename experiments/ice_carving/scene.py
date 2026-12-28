"""Ice carving short: a 1.9 m koi of ice, carved in close shots and revealed at the end.

    python experiments/ice_carving/scene.py OUT --frames 1-24 [--list 3,9] [--res 720] [--samples 48] [--geo 1.0]
"""
import bpy, bmesh, math, os, sys, time, argparse, numpy as np
from mathutils import Vector, Matrix, Euler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib as A
import sculpt as K
import timeline as T
rng = np.random.default_rng(5)
V = Vector


def mesh_from(name, verts, faces, mat, attrs):
    me = bpy.data.meshes.new(name)
    v = np.asarray(verts, np.float32); f = np.asarray(faces, np.int32)
    me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel())
    me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel())
    me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, f.size, 4, dtype=np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
    me.update(); me.validate()
    for k, val in attrs.items():
        a = me.attributes.new(k, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.broadcast_to(np.asarray(val, np.float32), (len(v),)).copy())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def set_mesh(ob, verts, frost):
    me = ob.data
    me.vertices.foreach_set('co', np.asarray(verts, np.float32).ravel())
    me.attributes['frost'].data.foreach_set('value', np.asarray(frost, np.float32))
    me.update()


def fin_arrays(f, b, fr):
    return np.vstack([f.reshape(-1, 3), b.reshape(-1, 3)]), np.concatenate([fr.ravel(), fr.ravel()])


def build(res, w, h, samples):
    sc = A.reset()
    ice = A.ice_material()
    S = dict(sc=sc, res=res)
    koi = K.Koi(res); S['koi'] = koi
    v, fr = koi.state()
    S['body'] = mesh_from('body', v, koi.tube.faces(), ice, dict(frost=fr, raw=0.0))
    S['fins'] = {}
    for name, f, b, frf, nr in K.fins(res):
        vv, ff = fin_arrays(f, b, frf)
        S['fins'][name] = mesh_from(name, vv, K.sheet_faces(f.shape[0], f.shape[1]), ice, dict(frost=ff, raw=0.0))
        if name == 'dorsal': S['dorsal_grid'] = (f, b)
    for i, t in enumerate(K.wave_tubes(res)):
        fr = np.clip(0.03 + 0.10 * K.sstep(0.004, 0.0, t.edge), 0, 1).ravel()
        mesh_from(f'wave{i}', t.verts(t.h_facet), t.faces(), ice, dict(frost=fr, raw=0.0))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.08, 0.0, 0.10)); pl = bpy.context.object; pl.scale = (1.15, 0.62, 0.24)
    bpy.ops.object.transform_apply(scale=True)
    me = pl.data
    for k, val in (('frost', 0.0), ('raw', 1.0)):
        a = me.attributes.new(k, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.full(len(me.vertices), val, np.float32))
    me.materials.append(ice)
    # trapped air: a cloudy core along the spine
    bm = bmesh.new()
    for _ in range(3500):
        s = rng.uniform(0.06, 0.95); Tt, B, N = K.frame(np.array(s)); r = K.prof(np.array(s))
        p = K.spine(s) + B * rng.normal() * 0.05 * r + N * rng.normal() * 0.03 * r
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rng.uniform(0.0008, 0.003), matrix=Matrix.Translation(p))
    me = bpy.data.meshes.new('bubbles'); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new('air'); t_, N_, L_ = A.nt(m)
    o = N_.new('ShaderNodeOutputMaterial'); g = N_.new('ShaderNodeBsdfGlass'); g.inputs['IOR'].default_value = 1 / 1.31
    L_.new(g.outputs[0], o.inputs['Surface']); me.materials.append(m)
    ob = bpy.data.objects.new('bubbles', me); sc.collection.objects.link(ob); ob.visible_shadow = False
    snow = A.add_environment(sc)
    S['ch'] = A.add_chisel()
    S['chipmat'] = A.chip_material()
    pts = [((rng.uniform(-0.7, 0.85), rng.uniform(-0.75, 0.5), rng.uniform(-0.01, 0.02)), rng.uniform(0.003, 0.014)) for _ in range(450)]
    pts += [((rng.uniform(-0.45, 0.6), rng.uniform(-0.28, 0.28), 0.225), rng.uniform(0.003, 0.012)) for _ in range(200)]
    A.add_chips(snow, snow, pts)
    S['cam'] = A.camera(sc, (0, -3, 1), (0, 0, 1))
    A.render_setup(sc, w, h, samples)
    sc.cycles.seed = 1; sc.cycles.use_animated_seed = False
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 94
    # which flank / eye faces the camera side (-Y)
    S['th_cam'] = max((0.5 * np.pi, 1.5 * np.pi), key=lambda th: -koi.surf(0.45, th)[1][1])
    S['eye_sgn'] = 1 if S['th_cam'] < np.pi else -1
    S['c0'] = int(S['th_cam'] / (2 * np.pi) * koi.MCOLS)
    S['fin_side'] = 1 if K.frame(np.array(0.5))[2][1] < 0 else -1          # +N or -N faces the camera
    S['fly'] = Flying(S)
    return S


# ------------------------------------------------------------------ what the chisel does
ROW0 = 15
RAYS = [5, 6, 7, 8, 9]


def scale_param(S, k, u):
    koi = S['koi']
    r = ROW0 + k // 4; c = (S['c0'] - 2 + k % 4) % koi.MCOLS
    s = (r + 0.97 - 0.62 * u) / koi.KROWS; th = (c + 0.5 - 0.5 * (r % 2)) / koi.MCOLS * 2 * np.pi
    return r, c, s, th


def pose_scales(S, k, u):
    r, c, s, th = scale_param(S, k, u)
    p, n, ts, tt = S['koi'].surf(s, th, h=-0.005 * math.sin(math.pi * min(u, 1)))
    return V(p), V(n), V(-ts + tt * 0.15)


def pose_fin(S, k, u):
    f, b = S['dorsal_grid']; npp, nq = f.shape[:2]
    pi = int(round(RAYS[min(k, len(RAYS) - 1)] / 16 * (npp - 1))); q = 0.95 - 0.86 * u; qi = int(q * (nq - 1))
    g = f if S['fin_side'] > 0 else b
    p = g[pi, qi]; d = g[pi, max(qi - 3, 0)] - g[pi, min(qi + 3, nq - 1)]
    pp, dirs, N = K.dorsal_info(npp)
    return V(p), V(N[pi] * S['fin_side']), V(d)


def pose_eye(S, k, u):
    koi = S['koi']; se, te = koi.eye[S['eye_sgn']]
    rl = 0.5 * (0.150 + 0.215) * float(K.prof(np.array(se)))
    def P(al):
        return koi.surf(se + K.EYE_R * math.cos(al) / K.LBODY, te + K.EYE_R * math.sin(al) / rl, h=-0.007)
    al = 2 * math.pi * (k + u) / 4
    p, n, _, _ = P(al); p2 = P(al + 0.05)[0]
    return V(p), V(n), V(p2 - p)


POSE = dict(scales=pose_scales, fin=pose_fin, eye=pose_eye)
NSTROKES = {sh[0]: sh[5] for sh in T.SHOTS}


def tool(S, t):
    """-> (pos, normal, travel dir, lift, speed) or None when the chisel is out of the picture."""
    name, tl, k, u, rep, sp = T.stroke(t)
    if name == 'reveal':
        p, n, d = pose_eye(S, 3, 1.0)
        if tl > 0.9: return None
        v = float(T.sstep(0, 0.9, tl))
        return p - d.normalized() * 0.5 * v, n, d, 0.02 + 0.45 * v, 0.0
    f = POSE[name]
    if rep is None:
        p, n, d = f(S, k, u); return p, n, d, 0.0, sp
    p0, n0, d0 = f(S, k, 1.0)
    if k + 1 >= NSTROKES[name]:
        return p0, n0, d0, 0.03 * rep, 0.0
    p1, n1, d1 = f(S, k + 1, 0.0)
    return p0.lerp(p1, rep), n0.lerp(n1, rep).normalized(), d0.lerp(d1, rep), 0.035 * math.sin(math.pi * rep), 0.0


def place_tool(S, t):
    r = tool(S, t)
    if r is None:
        S['ch'].matrix_world = Matrix.Translation((0, 50, -50)); return
    p, n, d, lift, sp = r
    n = n.normalized(); d = (d - n * d.dot(n)).normalized()
    pitch = 0.46 + lift * 3 + 0.02 * math.sin(t * 29) * min(1, sp)
    axis = (-d * math.cos(pitch) + n * math.sin(pitch)).normalized()
    side = n.cross(d).normalized(); side = Matrix.Rotation(0.1 + 0.05 * math.sin(t * 2.7), 3, axis) @ side
    nrm = side.cross(axis).normalized()
    M = Matrix((side, axis, nrm)).transposed().to_4x4(); M.translation = p + n * lift
    S['ch'].matrix_world = M


def carve_state(S, t):
    """Updates the meshes to the state of the carving at time t."""
    koi = S['koi']; name, tl, k, u, rep, sp = T.stroke(t)
    order = {'scales': 0, 'fin': 1, 'eye': 2, 'reveal': 3}[name]
    sprog = np.zeros((koi.KROWS, koi.MCOLS)); sprog[:ROW0] = 1.0
    if order == 0:
        for j in range(NSTROKES['scales']):
            r, c, _, _ = scale_param(S, j, 0)
            sprog[r, c] = 1.0 if j < k else (u if j == k else 0.0)
        sprog[ROW0 + 2:] = 0.0
    else:
        sprog[:] = 1.0
    eye = {S['eye_sgn']: 1.0 if order == 3 else ((k + u) / 4 if order == 2 else 0.0)}
    v, fr = koi.state(scale_prog=sprog, eye_prog=eye); set_mesh(S['body'], v, fr)
    rp = np.full(17, 1.2)
    if order <= 1:
        for j, ray in enumerate(RAYS):
            rp[ray] = 0.0 if order == 0 or j > k else (1.2 if j < k else 0.05 + 0.86 * u)
    key = (order, round(float(rp.sum()), 4))
    if S.get('fin_key') != key:
        S['fin_key'] = key
        name_, f, b, frf, nr = K.fins(S['res'], ray_prog={'dorsal': rp}, only='dorsal')[0]
        vv, ff = fin_arrays(f, b, frf); set_mesh(S['fins']['dorsal'], vv, ff)


class Flying:
    """Chips thrown by the chisel: one mesh, positions recomputed per frame from fixed events."""
    def __init__(self, S):
        r = np.random.default_rng(21); ev = []
        for name, t0, t1, P, push, n, off in T.SHOTS:
            if not P: continue
            for k in range(n):
                for _ in range(40 if name != 'fin' else 60):
                    te = t0 - off + k * P + r.uniform(0.01, push)
                    if te < 0: continue
                    res = tool(S, te)
                    if res is None: continue
                    p, nn, d, lift, sp = res
                    if sp < 0.15 and r.random() < 0.85: continue
                    d = d.normalized(); side = nn.cross(d)
                    vel = d * r.uniform(0.15, 0.9) + nn * r.uniform(0.15, 0.8) + side * r.normal() * 0.25
                    pos = p + side * r.uniform(-0.022, 0.022)
                    big = 3 if r.random() < 0.06 else 1
                    ev.append((te, np.array(pos), np.array(vel), r.uniform(0.0012, 0.0055) * big, r.normal(size=3) * 14, r.uniform(0, 6.3, 3), r.uniform(0.3, 1, 2)))
        self.ev = ev
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        base = np.array([v.co[:] for v in bm.verts]); faces = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
        self.nv = len(base)
        self.shapes = [base * np.array([1, e[6][0] * 0.7, e[6][1] * 0.45]) * e[3] + r.normal(size=base.shape) * e[3] * 0.2 for e in ev]
        me = bpy.data.meshes.new('fly')
        Fs = np.vstack([faces + i * self.nv for i in range(len(ev))])
        me.from_pydata(np.zeros((len(ev) * self.nv, 3)).tolist(), [], Fs.tolist()); me.materials.append(S['chipmat'])
        self.ob = bpy.data.objects.new('fly', me); bpy.context.scene.collection.objects.link(self.ob)

    def update(self, t):
        out = np.empty((len(self.ev) * self.nv, 3), np.float32)
        for i, (tb, p, vel, rad, spin, ph, _) in enumerate(self.ev):
            dt = t - tb
            if dt < 0 or dt > 1.6:
                out[i * self.nv:(i + 1) * self.nv] = (0, 50, -50); continue
            pos = p + vel * dt + np.array([0, 0, -4.9 * dt * dt])
            R = np.array(Euler(tuple(ph + spin * dt)).to_matrix())
            out[i * self.nv:(i + 1) * self.nv] = self.shapes[i] @ R.T + pos
        self.ob.data.vertices.foreach_set('co', out.ravel()); self.ob.data.update()


# ------------------------------------------------------------------ camera
def close_cam(S, name):
    """Base camera of a close shot: (location, look-at)."""
    if name == 'scales':
        pa = pose_scales(S, 1, 0.5)[0]; pb = pose_scales(S, 6, 0.5)[0]; c = (pa + pb) / 2
        n = V(S['koi'].surf((ROW0 + 1) / S['koi'].KROWS, S['th_cam'])[1])
        return c + n * 0.40 + V((-0.17, 0.0, -0.15)), c
    if name == 'fin':
        c = pose_fin(S, 2, 0.45)[0]; n = pose_fin(S, 2, 0.5)[1]
        return c + n * 0.52 + V((0.10, 0.0, -0.06)), c
    koi = S['koi']; se, te = koi.eye[S['eye_sgn']]
    c, n, _, _ = koi.surf(se, te); c = V(c); n = V(n)
    return c + n * 0.36 + V((-0.14, 0.0, -0.13)), c


REVEAL_LOC, REVEAL_LOOK = V((-1.0, -2.65, 0.75)), V((0.10, 0.0, 0.98))


def place_camera(S, t):
    name, t0, t1 = T.shot_at(t)[:3]; tl = t - t0
    sh = V((math.sin(t * 2.3) + 0.5 * math.sin(t * 5.9 + 1), math.sin(t * 1.7 + 2) * 0.6, math.sin(t * 2.9 + 4) + 0.4 * math.sin(t * 7.3)))
    co = S['cam']; cam = co.data
    if name != 'reveal':
        loc, look = close_cam(S, name)
        r = tool(S, t)
        if r is not None: look = look.lerp(r[0], 0.35)                    # the eye follows the blade a little
        loc = loc + sh * 0.0035 + (look - loc).normalized() * 0.012 * tl  # slow push in
        look = look + sh * 0.0012
        lens, fstop, focus = 32, 2.0, (look - loc).length
    else:
        l0, k0 = close_cam(S, 'eye'); l0 = l0 + (k0 - l0).normalized() * 0.012 * 3.6
        e = float(T.sstep(0.5, 4.3, tl)); e2 = e * e * (3 - 2 * e) * 0.5 + e * 0.5
        drift = V((0.10, 0.03, 0.02)) * max(0.0, tl - 3.6) / 2.7
        loc = l0.lerp(REVEAL_LOC, e2) + sh * (0.0035 + 0.006 * e) + drift
        look = k0.lerp(REVEAL_LOOK, min(1.0, e2 * 1.25))
        lens, fstop = 32 + 3 * e, 2.0 + 2.5 * e
        focus = (K0_FOCUS(S) - loc).length if e > 0.3 else (look - loc).length
    co.location = loc; co.rotation_euler = (look - loc).to_track_quat('-Z', 'Y').to_euler()
    cam.lens = lens; cam.dof.aperture_fstop = fstop; cam.dof.focus_distance = focus


def K0_FOCUS(S):
    return V((0.12, -0.1, 1.2))


def set_time(S, t):
    carve_state(S, t); place_tool(S, t); S['fly'].update(t); place_camera(S, t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--frames"); ap.add_argument("--list"); ap.add_argument("--res", type=int, default=720)
    ap.add_argument("--samples", type=int, default=48); ap.add_argument("--geo", type=float, default=1.0)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    if a.list: frames = [int(x) for x in a.list.split(",") if x]
    else:
        lo, hi = (a.frames or f"1-{T.FRAMES}").split("-"); frames = list(range(int(lo), int(hi) + 1))
    os.makedirs(a.out, exist_ok=True)
    S = build(a.geo, a.res, a.res * 16 // 9, a.samples)
    for f in frames:
        t0 = time.time()
        set_time(S, (f - 1) / T.FPS)
        S['sc'].render.filepath = os.path.join(a.out, f"{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
