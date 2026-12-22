"""Bakes the rounds (one per number of layers) into cache.npz + cache.json, with the slow motion around every tear.

    python experiments/asmr_layers/bake.py
"""
import os, json, math
import numpy as np
from multiprocessing import Pool
import sim as S
import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
SLOW = 0.22                 # speed of the slow motion
PRE, POST, RAMP = 0.03, 0.20, 0.05      # seconds of simulated time around the first snap shown slowly, and the ramps in and out
TAIL = 0.50                 # video seconds after the ball lands on the floor
ENTER = 1.95                # ball height at which it enters the picture from above
TOP = 2.25                  # ball height at which it has left the picture


def speed(t, t0):
    if t0 is None: return 1.0
    a, b = t0 - PRE, t0 + POST
    if t < a - RAMP or t > b + RAMP: return 1.0
    if t < a: u = (a - t) / RAMP
    elif t > b: u = (t - b) / RAMP
    else: u = 0.0
    u = u * u * (3 - 2 * u)
    return SLOW + (1 - SLOW) * u


def run(l):
    lv = S.LEVELS[l]; o = S.simulate(lv)
    V, B, eb = o["verts"], o["ball"], o["ebreak"]; hz = T.FPS * S.SUB; n = len(V)
    snapped = eb[eb >= 0]
    t0 = float(np.percentile(snapped, 2)) / hz if len(snapped) > 30 else None       # when the tear really starts (ignores a stray early snap)
    if lv["n"] >= 1000000: t0 = float(np.argmax(B[:, 2] < S.RB + 0.01)) / hz      # the last hit is shown slowly too
    floor = np.nonzero(B[:, 2] <= S.FLOOR + S.RB + 1e-4)[0]
    if len(floor): t_end_sim = floor[0] / hz; tail = TAIL
    elif lv["n"] >= 1000000:
        k0 = int(B[:, 2].argmin()); up = np.nonzero(B[k0:, 2] > TOP)[0]; t_end_sim = (k0 + up[0]) / hz if len(up) else (n - 1) / hz; tail = 0.05
    else: t_end_sim = (n - 1) / hz; tail = 0.0
    ts = []; t = float(np.argmax(B[:, 2] < ENTER)) / hz; extra = None      # the round opens with the ball already coming into the picture
    while t < (n - 1) / hz:
        ts.append(t); t += speed(t, t0) / T.FPS
        if t >= t_end_sim and extra is None: extra = len(ts) + int(tail * T.FPS)
        if extra is not None and len(ts) >= extra: break
    ts = np.array(ts); x = ts * hz; i0 = np.minimum(x.astype(int), n - 2); w = (x - i0)[:, None, None].astype(np.float32)
    Vv = V[i0] * (1 - w) + V[i0 + 1] * w; Bv = B[i0] * (1 - w[:, :, 0]) + B[i0 + 1] * w[:, :, 0]
    sub_of = np.append(x, 1e18)
    fb = np.where(o["face_break"] >= 0, np.searchsorted(x, o["face_break"], side="left"), -1)      # video frame at which a face is gone
    fb[fb >= len(ts)] = -1
    cnt = np.bincount(np.searchsorted(x, snapped, side="left").clip(0, len(ts) - 1), minlength=len(ts)) if len(snapped) else np.zeros(len(ts), int)
    vz = np.gradient(B[:, 2]) * hz
    st60 = o["stats"]; f60 = np.minimum((ts * T.FPS).astype(int), len(st60) - 1)
    stats = dict(t=[round(float(a), 4) for a in ts], speed=[round(speed(a, t0), 3) for a in ts], z=[round(float(a), 3) for a in Bv[:, 2]],
                 vz=[round(float(vz[k]), 2) for k in i0], snaps=[int(c) for c in cnt],
                 strain=[round(st60[k]["strain"], 3) for k in f60], imp=[round(st60[k]["imp"], 3) for k in f60],
                 t_snap=t0, floor_frame=int(np.searchsorted(ts, t_end_sim)) if len(floor) else -1,
                 floor_v=float(max(q["floor"] for q in st60)), touch_frame=int(np.argmax(Bv[:, 2] < S.RB + 0.02)))
    return Vv, Bv, fb, stats, o["faces"], int(o["pinned"].sum())


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(len(S.LEVELS)))
    out = {}; rounds = []; start = 0
    for l, (V, B, fb, stats, F, nrim) in enumerate(res):
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16); out[f"b{l}"] = B.astype(np.float32); out[f"fb{l}"] = fb.astype(np.int32)
        lv = S.LEVELS[l]
        rounds.append(dict(name=lv["name"], n=lv["n"], thick=lv["thick"], frames=len(V), start=start, stats=stats)); start += len(V)
        print(lv["name"], len(V), "frames; tear at", stats["t_snap"], "floor frame", stats["floor_frame"], "torn", round(float((fb >= 0).mean()), 3))
    out["F"] = res[0][4].astype(np.int32); out["nrim"] = np.array(res[0][5])
    np.savez_compressed(os.path.join(HERE, "cache.npz"), **out)
    json.dump(dict(rounds=rounds), open(os.path.join(HERE, "cache.json"), "w"))
    print("total", start, "frames", round(start / T.FPS, 2), "s", os.path.getsize(os.path.join(HERE, "cache.npz")) // 1000000, "MB")
