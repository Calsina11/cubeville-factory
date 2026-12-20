"""Random search over how the capsule is dropped, per softness level. Writes /tmp/search_<level>.json."""
import sys, json, math
import numpy as np
import sim as S
from multiprocessing import Pool


def sample(rng):
    a = rng.uniform(-0.25, 0.25) + math.pi / 2
    return dict(pos=(float(rng.uniform(-1.85, -1.35)), float(rng.uniform(-0.05, 0.05)), 9.0), tilt_axis=(math.cos(a), math.sin(a), 0.0),
                tilt=float(rng.uniform(-0.5, 0.5)), vel=(0, 0, float(rng.uniform(-5, -1))), omega=(0, float(rng.uniform(-2, 2)), 0))


def run(job):
    l, k, init, over = job
    lv = dict(S.LEVELS[l]); lv.update(over)
    o = S.simulate(lv, init, 8.0, want_verts=False, stop_rest=True); st = o["stats"]
    return dict(level=l, k=k, init=init, mu=lv["mu"], over=over, frames=len(st), gone=bool(st[-1].get("gone")), stuck=bool(st[-1].get("stuck")),
                inside=[round(q["inside"], 3) for q in st], comx=[round(q["com"][0], 2) for q in st], comz=[round(q["com"][2], 2) for q in st])


if __name__ == "__main__":
    l = int(sys.argv[1]); n = int(sys.argv[2]); rng = np.random.default_rng(100 + l)
    def over():
        if l == 4: return dict(mu=float(rng.uniform(0.06, 0.3)), idamp=float(rng.uniform(0.04, 0.09)))
        if l == 3: return dict(mu=float(rng.uniform(0.12, 0.35)))
        return {}
    jobs = [(l, k, sample(rng), over()) for k in range(n)]
    with Pool(4) as p: res = p.map(run, jobs, chunksize=1)
    json.dump(res, open(f"/tmp/search_{l}.json", "w"))
    for r in res:
        print(l, r["k"], "frames", r["frames"], "gone" if r["gone"] else ("stuck" if r["stuck"] else "timeout"), "maxin", max(r["inside"]), "exit x", r["comx"][-1], "over", {k: round(v, 3) for k, v in r["over"].items()})
