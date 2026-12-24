"""Looks for a close race: python search.py <races> <seed>. Prints the best drops and writes /tmp/race_<k>.png (paths) for the top ones.

A good race: nobody gets stuck, both balls stay in the same camera frame, the lead changes hands several times, and the two
reach the funnel together so the last second decides it.
"""
import sys, json
import numpy as np
import sim as S


def score(P, K=None):
    """P: (S, 2, 2) of one race. Returns None if unusable, else a dict."""
    z = P[:, :, 1]; fin = [int(np.argmax(z[:, b] < S.FINISH_Z)) if (z[:, b] < S.FINISH_Z).any() else None for b in range(2)]
    if fin[0] is None and fin[1] is None: return None
    w = 0 if (fin[1] is None or (fin[0] is not None and fin[0] < fin[1])) else 1; end = fin[w]
    if np.abs(P[:end + 60]).max() > 40: return None
    gap = np.abs(z[:end, 0] - z[:end, 1])
    if gap.max() > 6.8: return None                                   # one ball would leave the picture
    # stuck: almost no movement for 1.2 s before the finish
    step = np.linalg.norm(P[S.HZ:end] - P[:end - S.HZ], axis=-1)
    if end > S.HZ and step.min() < 0.25: return None
    lead = np.sign(z[:end, 1] - z[:end, 0]); lead = lead[np.abs(z[:end, 0] - z[:end, 1]) > 0.35]         # +1: yellow (ball 0) is lower = ahead
    changes = int((np.diff(lead) != 0).sum())
    i_f = int(np.argmax(z.min(1) < S.FUN_TOP)); gap_f = float(gap[i_f])       # how far apart when the first one reaches the funnel
    lose_z = float(z[end, 1 - w])                                      # where the loser is when the winner is through
    return dict(win=w, t=round(end / S.HZ, 2), changes=changes, gap_funnel=round(gap_f, 2), gap_max=round(float(gap.max()), 2), loser_z=round(lose_z, 2),
                lead_at_funnel=int(np.argmin(z[i_f])))


def sheet(P, path, end):
    from PIL import Image, ImageDraw
    sc = 26; W = int(5.6 * sc); H = int(35.5 * sc); im = Image.new("RGB", (W, H), (20, 40, 46)); d = ImageDraw.Draw(im)
    X = lambda x, z: ((x + 2.8) * sc, (1.5 - z) * sc)
    A, B, rad, kind, piv, om = S.colliders(0.0)
    for a, b, r in zip(A, B, rad):
        d.line([X(*a), X(*b)], fill=(200, 200, 205), width=max(1, int(2 * r * sc)))
        d.ellipse([X(a[0] - r, a[1] + r), X(a[0] + r, a[1] - r)], fill=(230, 190, 90))
    for b, col in ((0, (255, 220, 40)), (1, (190, 90, 255))):
        d.line([X(*p) for p in P[:end + 120:4, b]], fill=col, width=2)
        for s in range(0, end + 120, S.HZ):
            if s < len(P): x, y = X(*P[s, b]); d.ellipse([x - 4, y - 4, x + 4, y + 4], outline=col)
    im.save(path)


if __name__ == "__main__":
    n = int(sys.argv[1]); seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    P0, V0 = S.drops(n, seed); oP, oT, oI, oK, oS = S.simulate(P0, V0, 26.0)
    res = []
    for k in range(n):
        r = score(oP[:, k])
        if r: r["k"] = k; res.append(r)
    print("usable", len(res), "of", n, "times", np.percentile([r["t"] for r in res], [10, 50, 90]) if res else None)
    good = sorted(res, key=lambda r: (-(r["changes"] >= 3), abs(r["gap_funnel"] - 0.9) + 0.25 * abs(r["t"] - 19) - 0.3 * min(r["changes"], 6)))
    for r in good[:12]: print(json.dumps(r))
    for r in good[:4]: sheet(oP[:, r["k"]], f"/tmp/race_{seed}_{r['k']}.png", int(r["t"] * S.HZ))
    json.dump(dict(seed=seed, n=n, good=good[:12]), open(f"/tmp/race_search_{seed}.json", "w"))
