"""Random search over the throw, per softness level: python search.py <level> <n>. Writes /tmp/balls_<level>.json and a contact sheet."""
import sys, json
import numpy as np
import sim as S
from multiprocessing import Pool


def run(job):
    l, k, init = job; o = S.simulate(S.LEVELS[l], init, 5.5); st = o["stats"]
    S.sheet(o["verts"], f"/tmp/balls_{l}_{k}.png", step=10, cols=33, size=60)
    thr = next((i for i, q in enumerate(st) if q["below"] > .95), None); land = next((i for i, q in enumerate(st) if max(q["on"][1:3]) > 0), None)
    zr = [q['com'][2] for q in st if q['on'][1] > 0 and q['on'][2] > 0]
    return dict(both=len(zr), zlow=round(min(zr), 2) if zr else None, k=k, init=init, frames=len(st), gone=bool(st[-1].get("gone")), land=land, through=thr, end=[round(c, 1) for c in st[-1]["com"]],
                xmax=round(max(q["com"][0] for q in st), 2), wmin=round(min(q["width"] for q in st), 2))


if __name__ == "__main__":
    n = int(sys.argv[1]); np.random.seed(5); jobs = []
    for l in [int(a) for a in sys.argv[2:]] or range(5):
        r = np.random.default_rng(40 + l)
        jobs += [(l, k, dict(pos=(float(r.uniform(-2.3, -1.9)), 0, 8.6), vel=(float(r.uniform(0.9, 2.6)), 0, float(r.uniform(-4, 0))), spin=float(r.uniform(0, 4)))) for k in range(n)]
    with Pool(4) as p:
        for j, r in zip(jobs, p.imap(run, jobs)): print(j[0], json.dumps(r), flush=True)
