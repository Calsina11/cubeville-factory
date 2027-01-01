"""Shows the best candidates of search.py per level: python pick.py -> /tmp/pick_<level>.png and a printed list."""
import json
import sim as S
A = json.load(open("/tmp/bounce_search_01.json")); B = json.load(open("/tmp/bounce_search.json"))
want = {0: lambda q: q["where"] == "tray1" and q["rest"] and abs(q["end"][0] - 0.3) < 0.25 and len(q["hits"]) >= 3,
        1: lambda q: q["where"] == "tray2" and q["rest"] and q["end"][0] < 0.8,
        2: lambda q: q["where"] == "floor" and q["seen"]["rim"] and not q["seen"]["cup"],
        3: lambda q: q["where"] == "floor" and q["seen"]["entries"] == 1,
        4: lambda q: q["where"] == "cup" and q["seen"]["entries"] >= 2}
for l in range(5):
    c = sorted([q for q in (A if l < 2 else B) if q["l"] == l and want[l](q)], key=lambda q: q["t"])[:6]; outs = []
    for q in c:
        o = S.simulate(S.LEVELS[l], q["init"], 10.0); outs.append(o)
        print(l, q["k"], q["t"], q["end"], q["seen"].get("entries"), [h[1][0] + str(h[2]) for h in q["hits"]][:14])
    if outs: S.draw(outs, f"/tmp/pick_{l}.png", sc=42)
