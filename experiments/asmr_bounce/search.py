"""Random search over the throw of every level: python search.py N [cup_x]. Prints what each level can do and writes /tmp/bounce_search.json."""
import sys, json, random
from multiprocessing import Pool
import sim as S


def throw(r):
    return dict(pos=(r.uniform(-2.2, -0.3), 8.75), vel=(r.uniform(0.8, 4.2), r.uniform(-4.0, 0.0)), spin=r.uniform(-5, 5))


def run(job):
    l, k, init, cx = job; o = S.simulate(S.LEVELS[l], init, 10.0, cup_x=cx, record=False)
    return dict(l=l, k=k, init=init, where=o["where"], t=round(o["t"], 2), rest=o["rest"], seen=o["seen"], end=[round(c, 2) for c in o["end"]],
                hits=[(round(h["t"], 2), h["on"], round(h["v"], 1)) for h in o["hits"]])


if __name__ == "__main__":
    n = int(sys.argv[1]); cx = float(sys.argv[2]) if len(sys.argv) > 2 else None; jobs = []
    for l in range(5):
        r = random.Random(100 + l); jobs += [(l, k, throw(r), cx) for k in range(n if l > 1 else 0)]
    with Pool(4) as p: res = p.map(run, jobs, chunksize=8)
    json.dump(res, open("/tmp/bounce_search.json", "w"))
    for l in range(5):
        rr = [q for q in res if q["l"] == l and q['seen']['over2']]; c = {}
        for q in rr:
            key = q["where"] + ("+rim" if q["seen"]["rim"] else "") + ("+in%d" % q["seen"]["entries"] if q["seen"]["cup"] else "") + ("" if q["rest"] else " moving"); c.setdefault(key, []).append(q["t"])
        print(l, {k: (len(v), round(min(v), 1), round(sorted(v)[len(v) // 2], 1)) for k, v in sorted(c.items())})
