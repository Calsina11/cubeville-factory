"""Shared timeline for "GUNS vs 5L WATER BOTTLES" (ASMR levels). Scene, HUD and sound all read it. Pure python.

Six weapons, one shot each at a row of 20 five-litre water bottles with a shop mannequin behind them. Every level is
shown twice: the shot at real speed, then the same shot in slow motion following the bullet. Nothing here is keyframed:
`state(t)` gives, for a video time t, the camera, the local (simulation) time of every bottle, the bullet, the gun's
recoil and the mannequin, so the scene and the sound are always in step."""
import math

FPS = 30
NB = 20                 # bottles in the row
SP = 0.8                # spacing along +Y (the firing line)
BR, BH = 0.27, 1.12     # bottle radius / height
Z0 = 3.3                # height of the firing line
TABLE_Z = Z0 - BH * 0.5
HERO_Y = -4.4           # shooter's feet (he faces +Y)
MUZ0 = HERO_Y + 0.8     # where the hands hold the grip
MAN_Y = (NB - 1) * SP + 2.4
SLOW = 0.13             # slow motion: simulation seconds per video second
INTRO, REAL, MUZ, TAIL, RES, REACT = 1.9, 1.5, 0.9, 1.0, 1.1, 1.0
FIRE_AT = 0.4           # the trigger, inside the real-speed shot
RIPPLE = 0.011          # real speed: delay between consecutive bottles

LEVELS = [
    dict(name="9mm PISTOL",    cal="9×19 mm",    n=2,  dt=1.10, power=0.55, mps=375, gun="pistol",  kick=0.30, shots=1, blen=0.16, brad=0.050),
    dict(name="DESERT EAGLE",  cal=".50 AE",     n=4,  dt=0.85, power=0.75, mps=470, gun="deagle",  kick=0.55, shots=1, blen=0.20, brad=0.066),
    dict(name="SUBMACHINE GUN", cal="9 mm ×5",   n=6,  dt=0.62, power=0.70, mps=400, gun="smg",     kick=0.22, shots=5, blen=0.16, brad=0.050),
    dict(name="AK-47",         cal="7.62×39 mm", n=9,  dt=0.46, power=0.95, mps=715, gun="ak",      kick=0.40, shots=1, blen=0.24, brad=0.048),
    dict(name="HUNTING RIFLE", cal=".308 WIN",   n=13, dt=0.36, power=1.10, mps=850, gun="rifle",   kick=0.60, shots=1, blen=0.28, brad=0.050),
    dict(name="SNIPER RIFLE",  cal=".50 BMG",    n=20, dt=0.27, power=1.55, mps=900, gun="sniper",  kick=1.00, shots=1, blen=0.42, brad=0.080, final=True),
]
MAN_SLOW, KNOCK, FINALE = 3.2, 2.8, 3.4      # level 6 extras: the mannequin, the shooter's recoil replay, the last wide shot


MM = 0.017      # scene units per millimetre: every bullet is built from its real measurements at this one scale
#        length, diameter, boat tail (length, base diameter), nose start, tip diameter, nose shape, extras
BULLETS = {
    "9mm":   dict(L=15.5, D=9.01,  bt=(0.0, 9.01),  nose=8.5,  tip=3.4, shape="round",  jacket="#C8743A"),                    # 9x19 FMJ round nose
    "50ae":  dict(L=20.0, D=12.7,  bt=(0.0, 12.7),  nose=10.5, tip=7.4, shape="cone",   jacket="#C8743A", hollow=True),       # .50 AE jacketed hollow point
    "762":   dict(L=26.5, D=7.92,  bt=(3.0, 6.9),   nose=12.5, tip=1.4, shape="ogive",  jacket="#A8623A", groove=10.5),       # 7.62x39 FMJ, copper-washed steel
    "308":   dict(L=30.0, D=7.82,  bt=(4.5, 6.4),   nose=14.5, tip=2.0, shape="ogive",  jacket="#C8743A", groove=12.5, lead=3.2),   # .308 soft point boat tail
    "50bmg": dict(L=58.7, D=12.98, bt=(8.5, 10.6),  nose=27.0, tip=1.8, shape="ogive",  jacket="#B96A34", groove=22.0),       # .50 BMG M33 ball
}
GUN_BULLET = dict(pistol="9mm", deagle="50ae", smg="9mm", ak="762", rifle="308", sniper="50bmg")


def bullet_profile(B):
    """[(radius, z)] in mm from the base (z = -L) to the tip (z = 0)."""
    L, R = B["L"], B["D"] / 2; btl, btd = B["bt"]; rt = B["tip"] / 2; pr = [(0.0, -L), (btd / 2 * 0.92, -L), (btd / 2, -L + 0.4)]
    if btl: pr.append((R, -L + btl))
    if B.get("groove"):      # cannelure: a shallow knurled groove where the case mouth is crimped
        g = -L + B["groove"]; pr += [(R, g - 0.7), (R * 0.95, g - 0.45), (R * 0.95, g + 0.45), (R, g + 0.7)]
    zn = -L + B["nose"]; pr.append((R, zn)); n = 14
    for k in range(1, n + 1):
        u = k / n; z = zn + (0 - zn) * u
        if B["shape"] == "cone": r = R + (rt - R) * u
        elif B["shape"] == "round": r = rt + (R - rt) * math.sqrt(max(0.0, 1 - u ** 2.2)) if u < 1 else rt * 0.0
        else: r = rt + (R - rt) * (1 - u ** 1.75)
        pr.append((r, z))
    if B["shape"] == "round":      # close the dome
        pr = pr[:-1] + [(rt * 0.75, -0.45), (rt * 0.4, -0.1), (0.0, 0.0)]
    elif B.get("hollow"): pr += [(rt * 0.78, 0.0), (rt * 0.6, -2.6), (0.0, -3.0)]      # the cavity of the hollow point
    else: pr += [(rt * 0.6, 0.18), (0.0, 0.25)]
    return pr


def build():
    t = 0.0; out = []
    for i, L in enumerate(LEVELS):
        L = dict(L); L["i"] = i; L["final"] = L.get("final", False); L["t0"] = t
        L["tA"] = t + INTRO                    # real-speed shot starts (over the shoulder)
        L["fire"] = L["tA"] + FIRE_AT
        L["ts"] = L["tA"] + REAL               # slow motion starts: muzzle close-up
        L["sfire"] = L["ts"] + 0.22            # the shot again, slowed down
        L["tc"] = L["ts"] + MUZ                # the camera now rides with the bullet
        L["v"] = SP / L["dt"]                  # bullet speed on screen (units per video second)
        L["hit"] = [L["tc"] + (0.9 - BR + k * SP) / L["v"] for k in range(NB)]      # slow-motion time the bullet enters bottle k
        if L["final"]:
            L["stop"] = None
            L["hman"] = L["tc"] + (0.9 + MAN_Y - 0.35) / L["v"]
            L["tman"] = L["hit"][NB - 1] + 0.35           # cut to the mannequin
            L["te"] = L["hman"] + MAN_SLOW
            L["tk"] = L["te"]; L["tw"] = L["tk"] + KNOCK  # recoil replay, then the last wide shot
            L["tr"] = L["tw"]; L["tf"] = L["tw"]
            L["t1"] = L["tw"] + FINALE
        else:
            L["stop"] = L["n"]                 # the bottle the bullet stays in
            L["te"] = L["hit"][L["n"]] + 0.75 + TAIL
            L["tr"] = L["te"]; L["tf"] = L["tr"] + RES
            L["t1"] = L["tf"] + REACT
        out.append(L); t = L["t1"]
    return out


TL = build()
DURATION = TL[-1]["t1"]
FRAMES = int(round(DURATION * FPS))
BIG = 9.0       # "long ago" local time: everything has landed


def level_at(t):
    for L in TL:
        if t < L["t1"]: return L
    return TL[-1]


def phase(L, t):
    if t < L["tA"]: return "A"          # he raises the gun (front camera)
    if t < L["ts"]: return "B"          # the shot at real speed
    if t < L["te"]: return "C"          # slow motion
    if L["final"]: return "K" if t < L["tw"] else "W"
    return "D" if t < L["tf"] else "E"  # result, reaction


def cam(L, t):
    p = phase(L, t)
    if p == "A": return "F"
    if p == "B": return "O"
    if p == "C":
        if t < L["tc"]: return "U"
        if L["final"] and t >= L["tman"]: return "M"
        return "T"
    return dict(D="O", E="F", K="K", W="W")[p]


def energy(L, k):
    """How hard bottle k bursts (the bullet loses energy on the way)."""
    return L["power"] * (1.0 - 0.55 * k / max(1, L["n"]))


def bullet_y(L, t):
    """Slow motion: Y of the bullet's nose at video time t (None when it is not flying)."""
    if t < L["sfire"]: return None
    if t < L["tc"]:                      # leaving the muzzle (close-up)
        return None
    y = -0.9 + L["v"] * (t - L["tc"])
    if L["stop"] is not None:
        ys = L["stop"] * SP              # comes to rest in the middle of the stop bottle
        y_in = ys - BR
        if y > y_in:
            u = t - L["hit"][L["stop"]]
            y = y_in + (BR + 0.02) * (1 - math.exp(-u / 0.22))
    else:
        y = min(y, MAN_Y + 3.0)
    return y


def state(t):
    """Everything that depends on time, for the frame at video time t."""
    L = level_at(t); p = phase(L, t); n = L["n"]
    tau = [None] * NB            # local time since each bottle was hit (None = intact)
    mode = ["burst" if k < n else ("leak" if k == L["stop"] else "none") for k in range(NB)]
    gun = None; man = None; slow = 1.0; by = None; sink = 0.0
    if p == "A":
        pass
    elif p == "B":
        if t >= L["fire"]:
            gun = t - L["fire"]
            for k in range(NB):
                if mode[k] != "none" and t >= L["fire"] + 0.02 + RIPPLE * k: tau[k] = t - (L["fire"] + 0.02 + RIPPLE * k)
            if L["final"] and t >= L["fire"] + 0.27: man = t - (L["fire"] + 0.27)
    elif p == "C":
        slow = SLOW
        if t >= L["sfire"]: gun = SLOW * (t - L["sfire"])
        for k in range(NB):
            if mode[k] != "none" and t >= L["hit"][k]: tau[k] = SLOW * (t - L["hit"][k])
        by = bullet_y(L, t)
        if L["stop"] is not None and t > L["hit"][L["stop"]] + 0.5: sink = min(1.0, (t - L["hit"][L["stop"]] - 0.5) / 1.6)
        if L["final"] and t >= L["hman"]: man = SLOW * 1.6 * (t - L["hman"])
    elif p == "K":               # level 6: the shot once more, on the shooter
        slow = 0.16
        u = t - L["tk"]
        gun = slow * (u - 0.45) if u >= 0.45 else None
        if gun is not None and gun > 0.27: gun = 0.27 + (gun - 0.27) * 3.0      # speeds back up once he is falling
        for k in range(NB): tau[k] = BIG
        man = BIG
    else:                        # D / E / W: the aftermath
        gun = BIG
        for k in range(NB):
            if mode[k] != "none": tau[k] = BIG + (t - L["tr"])
        if L["final"]: man = BIG + (t - L["tr"])
        if L["stop"] is not None: sink = 1.0
    done = sum(1 for k in range(NB) if tau[k] is not None and mode[k] == "burst")
    return dict(L=L, phase=p, cam=cam(L, t), tau=tau, mode=mode, gun=gun, man=man, slow=slow, bullet=by, sink=sink, done=done, t=t)


def events():
    """Sound cues: (time, kind, level index, extra)."""
    ev = []
    for L in TL:
        i = L["i"]
        ev.append((L["t0"] + 0.35, "rack", i, None))
        for s in range(L["shots"]): ev.append((L["fire"] + s * 0.075, "shot", i, None))
        for k in range(NB):
            if k < L["n"]: ev.append((L["fire"] + 0.02 + RIPPLE * k, "burst", i, k))
        ev.append((L["ts"] - 0.12, "rewind", i, None))
        ev.append((L["sfire"], "slowshot", i, None))
        for k in range(NB):
            if k < L["n"]: ev.append((L["hit"][k], "slowburst", i, k))
        if L["stop"] is not None:
            ev.append((L["hit"][L["stop"]], "slowstop", i, L["stop"]))
            ev.append((L["tr"], "result", i, None))
        else:
            ev.append((L["fire"] + 0.27, "man", i, None)); ev.append((L["hman"], "slowman", i, None))
            ev.append((L["tk"] + 0.45, "slowshot", i, None)); ev.append((L["tk"] + 0.45 + 0.27 / 0.16 + 0.3, "fall", i, None))
            ev.append((L["tw"], "result", i, None))
    return sorted(ev)


if __name__ == "__main__":
    for L in TL:
        print("%-15s t0 %6.2f fire %6.2f slow %6.2f track %6.2f end %6.2f t1 %6.2f  (%d bottles)" % (L["name"], L["t0"], L["fire"], L["ts"], L["tc"], L["te"], L["t1"], L["n"]))
    print("duration %.2f s, %d frames" % (DURATION, FRAMES))
