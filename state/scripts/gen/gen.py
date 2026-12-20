import json
def S(set_, cam, move, who, action, expr, prop=None, n=1, state=None, time="night", with_=(), crowd=0, cact="idle", fx=(), **extra):
    d = {"set": set_, "level": extra.pop("level", None), "time": time,
         "hero": {"who": who, "action": action, "expr": expr, "expr2": None, "action2": None, "prop": prop, "prop_count": n, "state": state},
         "with": [dict(who=w[0], action=w[1], expr=w[2], prop=(w[3] if len(w) > 3 else None), state=(w[4] if len(w) > 4 else None)) for w in with_],
         "interact": None, "crowd": {"count": crowd, "action": cact, "expr": "happy", "hats": "none"}, "camera": cam, "move": move, "fx": list(fx)}
    if "tag" in extra: d["hero"]["tag"] = extra.pop("tag")
    d.update(extra); return d
def Ln(text, delivery, shots, emph=(), badge=None, pause=0):
    return {"text": text, "delivery": delivery, "emph": list(emph), "silence": False, "pause_after": pause,
            "badge": ({"label": badge[0], "value": badge[1]} if badge else None), "shots": shots}
def save(path, d):
    json.dump(d, open(path, "w"), indent=1, ensure_ascii=False)
    print(path, sum(len(l["text"].split()) for l in d["lines"]), "words", len(d["lines"]), "lines")
