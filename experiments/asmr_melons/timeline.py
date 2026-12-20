"""Shared timeline for "6 WEAPONS vs WATERMELONS" (ASMR levels). Scene, HUD and sound all read it. Pure python.

Five guns and a bazooka, one shot each at a row of 12 watermelons. The damage grows with the level: the 9 mm drills a
clean hole, the Desert Eagle splits a melon in two, the SMG and the AK burst the first ones, the .50 BMG bursts the
whole row and the bazooka blows everything (table included) into the air. Every level is shown twice: at real speed and
then in slow motion. The video OPENS with one second of the bazooka explosion (cold open: the craziest moment is frame
0), then shows the bazooka waiting on its rack, then level 1. Nothing is keyframed: `state(t)` gives everything."""
import math

FPS = 30
NB = 12                 # melons in the row
SP = 15.2 / (NB - 1)    # spacing along +Y (the firing line)
RX, RY, RZ = 0.45, 0.58, 0.45      # melon half-axes (long axis along the firing line)
Z0 = 3.3                # height of the firing line
TABLE_Z = Z0 - RZ - 0.04
HERO_Y = -4.4
BOARD_Y = (NB - 1) * SP + 2.4
SLOW = 0.13             # slow motion: simulation seconds per video second
SLOWB = 0.20            # the explosion is slowed a little less so everything has time to fly and land
COLD, TEASE = 1.0, 1.7  # cold open (the explosion), then the bazooka on its rack
INTRO, REAL, MUZ, TAIL, RES, REACT = 1.4, 1.3, 0.7, 0.6, 1.0, 0.7
FIRE_AT = 0.35
RIPPLE = 0.011
Y_START = -0.9          # slow motion: where the tracking camera picks the bullet up

# dmg: what happens to each melon the bullet goes through: H = clean hole, C = cracks in two, B = bursts.
LEVELS = [
    dict(name="9mm PISTOL",     cal="9×19 mm",    dmg="HH",       dt=0.95, power=0.55, mps=375, gun="pistol", kick=0.30, shots=1, word="CLEAN HOLES"),
    dict(name="DESERT EAGLE",   cal=".50 AE",     dmg="CHH",      dt=0.80, power=0.80, mps=470, gun="deagle", kick=0.55, shots=1, word="SPLIT IN TWO"),
    dict(name="SUBMACHINE GUN", cal="9 mm ×5",    dmg="BBCHH",    dt=0.62, power=0.85, mps=400, gun="smg",    kick=0.22, shots=5, word="2 BURST"),
    dict(name="AK-47",          cal="7.62×39 mm", dmg="BBBBCCHH", dt=0.50, power=1.05, mps=715, gun="ak",     kick=0.40, shots=1, word="4 BURST"),
    dict(name="SNIPER RIFLE",   cal=".50 BMG",    dmg="B" * NB,   dt=0.40, power=1.50, mps=900, gun="sniper", kick=1.00, shots=1, word="ALL OF THEM", through=True),
    dict(name="BAZOOKA",        cal="85 mm HEAT", dmg="B" * NB,   dt=0.80, power=2.60, mps=115, gun="bazooka", kick=0.50, shots=1, word="EVERYTHING", final=True),
]
BOOM, FINALE = 4.4, 3.2      # bazooka: the slow-motion explosion (wide), the last shot of the shooter
ROCKET_Y0 = -2.2             # where the rocket leaves the tube
FLIGHT = 0.11                # real speed: rocket flight time

MM = 0.017
BULLETS = {
    "9mm":   dict(L=15.5, D=9.01,  bt=(0.0, 9.01),  nose=8.5,  tip=3.4, shape="round",  jacket="#C8743A"),
    "50ae":  dict(L=20.0, D=12.7,  bt=(0.0, 12.7),  nose=10.5, tip=7.4, shape="cone",   jacket="#C8743A", hollow=True),
    "762":   dict(L=26.5, D=7.92,  bt=(3.0, 6.9),   nose=12.5, tip=1.4, shape="ogive",  jacket="#A8623A", groove=10.5),
    "50bmg": dict(L=58.7, D=12.98, bt=(8.5, 10.6),  nose=27.0, tip=1.8, shape="ogive",  jacket="#B96A34", groove=22.0),
}
GUN_BULLET = dict(pistol="9mm", deagle="50ae", smg="9mm", ak="762", sniper="50bmg", bazooka=None)
MODE = dict(H="hole", C="crack", B="burst")


def bullet_profile(B):
    """[(radius, z)] in mm from the base (z = -L) to the tip (z = 0)."""
    L, R = B["L"], B["D"] / 2; btl, btd = B["bt"]; rt = B["tip"] / 2; pr = [(0.0, -L), (btd / 2 * 0.92, -L), (btd / 2, -L + 0.4)]
    if btl: pr.append((R, -L + btl))
    if B.get("groove"):
        g = -L + B["groove"]; pr += [(R, g - 0.7), (R * 0.95, g - 0.45), (R * 0.95, g + 0.45), (R, g + 0.7)]
    zn = -L + B["nose"]; pr.append((R, zn)); n = 14
    for k in range(1, n + 1):
        u = k / n; z = zn + (0 - zn) * u
        if B["shape"] == "cone": r = R + (rt - R) * u
        elif B["shape"] == "round": r = rt + (R - rt) * math.sqrt(max(0.0, 1 - u ** 2.2)) if u < 1 else rt * 0.0
        else: r = rt + (R - rt) * (1 - u ** 1.75)
        pr.append((r, z))
    if B["shape"] == "round": pr = pr[:-1] + [(rt * 0.75, -0.45), (rt * 0.4, -0.1), (0.0, 0.0)]
    elif B.get("hollow"): pr += [(rt * 0.78, 0.0), (rt * 0.6, -2.6), (0.0, -3.0)]
    else: pr += [(rt * 0.6, 0.18), (0.0, 0.25)]
    return pr


def build():
    t = COLD + TEASE; out = []
    for i, L in enumerate(LEVELS):
        L = dict(L); L["i"] = i; L["final"] = L.get("final", False); L["through"] = L.get("through", False); L["n"] = len(L["dmg"]); L["t0"] = t
        intro = INTRO + (0.3 if L["final"] else 0.0)
        L["tA"] = t + intro
        L["fire"] = L["tA"] + FIRE_AT
        L["ts"] = L["tA"] + REAL + (0.6 if L["final"] else 0.0)
        L["sfire"] = L["ts"] + 0.2
        L["tc"] = L["ts"] + MUZ + (0.2 if L["final"] else 0.0)
        L["v"] = SP / L["dt"]
        y0 = ROCKET_Y0 if L["final"] else Y_START; L["y0"] = y0
        L["hit"] = [L["tc"] + (-y0 - RY + k * SP) / L["v"] for k in range(NB)]      # slow-motion time the bullet enters melon k
        if L["final"]:
            L["stop"] = None
            L["boom"] = L["fire"] + FLIGHT          # real speed: the rocket lands
            L["hboom"] = L["hit"][0]                # slow motion: the rocket touches the first melon
            L["te"] = L["hboom"] + BOOM
            L["tw"] = L["te"]; L["tr"] = L["tw"]; L["tf"] = L["tw"]
            L["t1"] = L["tw"] + FINALE
        elif L["through"]:
            L["stop"] = None
            L["te"] = L["hit"][NB - 1] + 1.3
            L["tr"] = L["te"]; L["tf"] = L["tr"] + RES
            L["t1"] = L["tf"] + REACT
        else:
            L["stop"] = L["n"]                      # the melon the bullet stays in
            L["te"] = L["hit"][L["n"]] + 0.7 + TAIL
            L["tr"] = L["te"]; L["tf"] = L["tr"] + RES
            L["t1"] = L["tf"] + REACT
        out.append(L); t = L["t1"]
    return out


TL = build()
DURATION = TL[-1]["t1"]
FRAMES = int(round(DURATION * FPS))
BIG = 9.0       # "long ago" local time: everything has landed
T_COLD = TL[-1]["hboom"] + 0.55      # the moment of the explosion the video opens with


def remap(t):
    """Video time -> timeline time. The first COLD seconds replay the slow-motion explosion of the last level."""
    return T_COLD + t if t < COLD else t


def level_at(t):
    for L in TL:
        if t < L["t1"]: return L
    return TL[-1]


def phase(L, t):
    if t < L["t0"]: return "Z"          # before level 1: the bazooka on its rack
    if t < L["tA"]: return "A"          # he raises the gun (front camera)
    if t < L["ts"]: return "B"          # the shot at real speed
    if t < L["te"]: return "C"          # slow motion
    if L["final"]: return "W"
    return "D" if t < L["tf"] else "E"  # result, reaction


def cam(L, t):
    p = phase(L, t)
    if p == "Z": return "Z"
    if p == "A": return "F"
    if p == "B": return "O"
    if p == "C":
        if t < L["tc"]: return "U"
        if L["final"] and t >= L["hboom"] - 0.05: return "X"
        return "T"
    return dict(D="O", E="F", W="W")[p]


def energy(L, k):
    """How hard melon k is hit (the bullet loses energy on the way)."""
    return L["power"] * (1.0 - 0.5 * k / max(1, L["n"]))


def bullet_y(L, t):
    """Slow motion: Y of the bullet's nose at video time t (None when it is not flying)."""
    if t < L["tc"]: return None
    y = L["y0"] + L["v"] * (t - L["tc"])
    if L["final"]: return min(y, -RY + 0.05)
    if L["stop"] is not None:
        y_in = L["stop"] * SP - RY
        if y > y_in:
            u = t - L["hit"][L["stop"]]
            y = y_in + 0.16 * (1 - math.exp(-u / 0.2))      # it stays lodged in the rind, its base sticking out
    else:
        y = min(y, BOARD_Y + 1.5)
    return y


def state(t):
    """Everything that depends on time, for the frame at timeline time t (see remap)."""
    L = level_at(t); p = phase(L, t); n = L["n"]
    tau = [None] * NB            # local time since each melon was hit (None = intact)
    mode = [MODE[L["dmg"][k]] if k < n else ("stop" if k == L["stop"] else "none") for k in range(NB)]
    if L["final"]: mode = ["blast"] * NB
    gun = None; slow = 1.0; by = None; boom = None
    if p in ("Z", "A"):
        pass
    elif p == "B":
        if t >= L["fire"]:
            gun = t - L["fire"]
            if L["final"]:
                if t >= L["boom"]: boom = t - L["boom"]
            else:
                for k in range(NB):
                    if mode[k] != "none" and t >= L["fire"] + 0.02 + RIPPLE * k: tau[k] = t - (L["fire"] + 0.02 + RIPPLE * k)
    elif p == "C":
        slow = SLOW
        if t >= L["sfire"]: gun = SLOW * (t - L["sfire"])
        by = bullet_y(L, t)
        if L["final"]:
            if t >= L["hboom"]: boom = SLOWB * (t - L["hboom"]); slow = SLOWB; by = None
        else:
            for k in range(NB):
                if mode[k] != "none" and t >= L["hit"][k]: tau[k] = SLOW * (t - L["hit"][k])
    else:                        # D / E / W: the aftermath
        gun = BIG
        if L["final"]: boom = BIG + (t - L["tr"])
        else:
            for k in range(NB):
                if mode[k] != "none": tau[k] = BIG + (t - L["tr"])
    if boom is not None:
        for k in range(NB):
            d = boom - 0.006 * k            # the blast runs down the row
            if d >= 0: tau[k] = d
    done = sum(1 for k in range(NB) if tau[k] is not None and mode[k] not in ("none", "stop"))
    return dict(L=L, phase=p, cam=cam(L, t), tau=tau, mode=mode, gun=gun, slow=slow, bullet=by, boom=boom, done=done, t=t)


def events():
    """Sound cues: (time, kind, level index, extra)."""
    ev = []
    for L in TL:
        for s in range(L["shots"]): ev.append((L["fire"] + s * 0.075, "shot", L["i"], None))
    return sorted(ev)


if __name__ == "__main__":
    for L in TL:
        print("%-15s t0 %6.2f fire %6.2f slow %6.2f track %6.2f end %6.2f t1 %6.2f  (%s)" % (L["name"], L["t0"], L["fire"], L["ts"], L["tc"], L["te"], L["t1"], L["dmg"]))
    print("duration %.2f s, %d frames, cold open at %.2f" % (DURATION, FRAMES, T_COLD))
