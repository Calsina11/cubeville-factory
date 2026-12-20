"""ASMR sound for 6 WEAPONS vs WATERMELONS, built from the shared timeline: the bazooka explosion the video opens with,
every shot at real speed and slowed down, each melon (a hole is a wet 'thock', a crack is a crunch, a burst is a crunch
plus a splash), and the bazooka: launch whoosh, a long deep explosion and the rain of pieces.

  python experiments/asmr_melons/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
import soundfile as sf
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


GN = _load("guns_sound", os.path.join(HERE, "..", "asmr_guns", "sound.py"))      # the guns themselves, splashes, bubbles
T = _load("melons_timeline", os.path.join(HERE, "timeline.py"))
S = GN.S; SR = S.SR; rng = np.random.default_rng(77)
GUN_IDX = [0, 1, 2, 3, 5]      # asmr_guns sound of each of our first five levels
slowed, splash, trickle, click = GN.slowed, GN.splash, GN.trickle, GN.click


def crunch(e=1.0, dur=0.28):
    """A watermelon giving way: a hollow knock, the rind cracking, wet flesh."""
    L = int(SR * dur); n = rng.standard_normal(L); t = np.arange(L) / SR
    x = np.sin(2 * np.pi * 135 * t * (1 - 0.6 * t)) * S.env_exp(L, 0.05) * 1.3                 # hollow body
    x += S.bp(n, 900, 4200) * S.env_exp(L, 0.02) * 1.0                                          # rind snap
    for k in range(int(5 + 6 * e)):                                                             # fibres tearing
        p = rng.integers(0, int(L * 0.7)); m = int(SR * rng.uniform(0.004, 0.012))
        x[p:p + m] += S.hp(rng.standard_normal(m), 1500) * rng.uniform(0.3, 0.9) * np.linspace(1, 0, m)
    x += S.bp(n, 300, 2500) * np.clip(t / 0.02, 0, 1) * np.exp(-t / 0.09) * 0.7                # wet
    return (x * e).astype(np.float32)


def thock(e=1.0):
    """A bullet going clean through: short, hollow, wet."""
    L = int(SR * 0.16); n = rng.standard_normal(L); t = np.arange(L) / SR
    x = np.sin(2 * np.pi * 190 * t * (1 - 0.8 * t)) * S.env_exp(L, 0.03) * 1.2 + S.bp(n, 1200, 5000) * S.env_exp(L, 0.008) * 0.8
    x += S.bp(n, 400, 2500) * np.exp(-t / 0.05) * np.clip(t / 0.01, 0, 1) * 0.5
    return (x * e).astype(np.float32)


def melon(mode, e):
    if mode == "H": return thock(e)
    c = crunch(e)
    if mode == "B":
        sp = splash(e, 0.45); c = np.pad(c, (0, max(0, len(sp) - len(c)))); c[: len(sp)] += sp * 0.8
    return c


def explosion(g=1.0):
    dur = 3.2; L = int(SR * dur); n = rng.standard_normal(L); t = np.arange(L) / SR
    x = S.hp(n, 1500) * S.env_exp(L, 0.015) * 1.4                                               # the crack
    x += S.bp(n, 120, 1800) * S.env_exp(L, 0.22) * 1.6                                          # the body
    x += np.sin(2 * np.pi * 46 * t * (1 - 0.18 * np.minimum(t, 1.0))) * S.env_exp(L, 0.55) * 2.2    # the sub
    x += np.sin(2 * np.pi * 29 * t) * S.env_exp(L, 0.9) * 1.0
    x += S.lp(n, 600) * S.env_exp(L, 0.9) * np.clip(t / 0.05, 0, 1) * 0.9                       # the rumble that rolls away
    for d, gg in ((0.23, 0.3), (0.52, 0.2), (0.95, 0.12)):
        k = int(d * SR); x[k:] += S.lp(x[: L - k], 1800) * gg
    return (np.tanh(x * 1.4) * g).astype(np.float32)


def launch():
    L = int(SR * 0.7); n = rng.standard_normal(L); t = np.arange(L) / SR
    x = S.bp(n, 200, 6000) * np.clip(t / 0.01, 0, 1) * np.exp(-t / 0.16) * 1.3 + np.sin(2 * np.pi * 70 * t) * S.env_exp(L, 0.08) * 1.2
    x += S.hp(n, 3000) * np.exp(-t / 0.3) * 0.4
    return np.tanh(x * 1.3).astype(np.float32)


def rain(dur, n):
    """Pieces landing on the sand: soft wet thuds."""
    buf = np.zeros(int(SR * (dur + 0.5)), np.float32)
    for k in range(n):
        p = int(rng.uniform(0, dur) * SR); th = S.thud(rng.uniform(90, 170), 0.05, 0.8) * rng.uniform(0.2, 0.7)
        m = min(len(th), len(buf) - p); buf[p:p + m] += th[:m]
    return buf


def main(out):
    N = int((T.DURATION + 0.8) * SR); buf = np.zeros((2, N), np.float32); tt = np.arange(N) / SR
    w = S.lp(rng.standard_normal(N), 420); gust = S.lp(rng.standard_normal(N), 0.35); gust = 0.6 + 0.4 * gust / (np.abs(gust).max() + 1e-9)
    w = (w / (np.abs(w).max() + 1e-9) * gust * 0.05).astype(np.float32); buf[0] += w; buf[1] += np.roll(w, 811)
    splash_s = S.load("splash"); drip_s = S.load("drip")
    shots = [GN.shot(i) for i in GUN_IDX]
    boom = explosion(1.0); boom_slow = slowed(boom[: int(SR * 1.4)], 3.2, 1400); boom_slow = (boom_slow * np.exp(-np.arange(len(boom_slow)) / SR / 1.6)).astype(np.float32)
    # ---- cold open: the explosion in slow motion from the very first sample, pieces whistling past, then a rewind into the range
    S.add(buf, boom[: int(SR * 0.9)], 0.0, 0.9); S.add(buf, boom_slow, 0.02, 1.0)
    for k in range(6): S.add(buf, slowed(crunch(1.2), 3, 2200), 0.05 + 0.13 * k, 0.5, pan=rng.uniform(-0.6, 0.6))
    S.add(buf, S.whoosh(0.3, 300, 5000)[::-1].copy(), T.COLD - 0.3, 0.5); S.add(buf, S.thud(55, 0.3, 0.3), T.COLD, 0.6)
    # the bazooka on its rack: two sonar-like pings and a metallic pat
    for k, f in enumerate((660, 990)):
        Lb = int(SR * 0.25); t_ = np.arange(Lb) / SR
        S.add(buf, (np.sin(2 * np.pi * f * t_) * S.env_exp(Lb, 0.07)).astype(np.float32), T.COLD + 0.25 + 0.3 * k, 0.1)
    S.add(buf, S.steel_ring(0.5)[: int(SR * 0.4)], T.COLD + 0.95, 0.12)
    for L in T.TL:
        i = L["i"]; fin = L["final"]
        if i > 0:
            Lb = int(SR * 0.12); t_ = np.arange(Lb) / SR
            S.add(buf, (np.sin(2 * np.pi * 880 * t_ * (1 + 2 * t_)) * S.env_exp(Lb, 0.03)).astype(np.float32), L["t0"] + 0.05, 0.08)
        S.add(buf, click(1800, 1.0), L["t0"] + 0.28, 0.35); S.add(buf, click(2600, 1.0), L["t0"] + 0.42, 0.45); S.add(buf, S.thud(200, 0.03, 0.5), L["t0"] + 0.42, 0.15)
        rv = S.whoosh(0.3, 300, 5000)[::-1].copy(); S.add(buf, rv, L["ts"] - 0.3, 0.35); S.add(buf, S.thud(40, 0.35, 0.2), L["ts"], 0.5)
        if fin:
            # real speed: launch, the rocket, the explosion, everything raining down
            S.add(buf, launch(), L["fire"], 1.0, pan=-0.1); S.add(buf, boom, L["boom"], 1.5)
            for k in range(T.NB): S.add(buf, crunch(1.4), L["boom"] + 0.01 * k, 0.35, pan=rng.uniform(-0.5, 0.5))
            S.add(buf, rain(1.2, 26), L["boom"] + 0.35, 0.6)
            # slow motion: the launch stretched, the rocket's roar, then the long version of the blast
            S.add(buf, slowed(launch(), 4, 1800), L["sfire"], 0.9)
            Lw = int(SR * (L["hboom"] - L["sfire"])); tw = np.arange(Lw) / SR
            roar = S.bp(rng.standard_normal(Lw), 120, 1200) * (0.7 + 0.3 * np.sin(2 * np.pi * 17 * tw)) * np.clip(tw / 0.2, 0, 1)
            S.add(buf, roar.astype(np.float32), L["sfire"], 0.35)
            S.add(buf, boom[: int(SR * 0.6)], L["hboom"], 0.9); S.add(buf, boom_slow, L["hboom"] + 0.02, 1.5)
            for k in range(T.NB): S.add(buf, slowed(crunch(1.3), 3, 2200), L["hboom"] + 0.05 + 0.03 * k / T.SLOWB * 0.2, 0.5, pan=rng.uniform(-0.6, 0.6))
            for k in range(10): S.add(buf, slowed(splash_s[: int(SR * 0.5)], 3, 2500), L["hboom"] + 0.4 + rng.uniform(0, 2.5), 0.2, pan=rng.uniform(-0.6, 0.6))
            S.add(buf, slowed(rain(1.0, 30), 3, 1500), L["hboom"] + 2.2, 0.7)
            # the last shot: pieces still landing, drips, the half melon next to him, ding
            S.add(buf, rain(1.6, 14), L["tw"] + 0.1, 0.5); S.add(buf, crunch(0.9), L["tw"] + 1.05, 0.7, pan=0.3); S.add(buf, S.thud(110, 0.08, 0.8), L["tw"] + 1.05, 0.5)
            for k in range(9): S.add(buf, drip_s[: int(SR * 0.4)], L["tw"] + 0.2 + rng.uniform(0, 2.8), 0.25, pan=rng.uniform(-0.5, 0.5))
            Ld = int(SR * 0.9); t_ = np.arange(Ld) / SR
            S.add(buf, ((np.sin(2 * np.pi * 1320 * t_) + 0.6 * np.sin(2 * np.pi * 1980 * t_)) * S.env_exp(Ld, 0.25)).astype(np.float32), L["tw"] + 0.3, 0.07)
            continue
        for s in range(L["shots"]):
            S.add(buf, shots[i], L["fire"] + s * 0.075, 1.0, pan=-0.1)
            S.add(buf, S.steel_ring(0.25)[: int(SR * 0.25)], L["fire"] + s * 0.075 + 0.45 + 0.05 * s, 0.05, pan=-0.5)
        for k in range(L["n"]):
            tb = L["fire"] + 0.02 + T.RIPPLE * k; e = T.energy(L, k)
            S.add(buf, melon(L["dmg"][k], e), tb, 0.55, pan=0.1 + 0.04 * k)
            if L["dmg"][k] == "B" and k % 2 == 0: S.add(buf, splash_s[: int(SR * 0.9)], tb + 0.03, 0.2 * e)
        S.add(buf, trickle(0.9), L["fire"] + 0.25, 0.1 + 0.015 * L["n"])
        ss = slowed(shots[i][: int(SR * 0.5)], 5, 1500); ss = ss * np.exp(-np.arange(len(ss)) / SR / 0.9)
        S.add(buf, ss.astype(np.float32), L["sfire"], 1.1)
        t_end = L["hit"][L["stop"]] if L["stop"] is not None else L["hit"][T.NB - 1] + 0.4
        Lw = int(SR * (t_end - L["sfire"])); tw = np.arange(Lw) / SR
        wh = S.bp(rng.standard_normal(Lw), 260, 900) * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * tw)) * np.clip(tw / 0.3, 0, 1) * np.clip((Lw / SR - tw) / 0.15, 0, 1)
        S.add(buf, wh.astype(np.float32), L["sfire"], 0.16 + 0.05 * i)
        for k in range(L["n"]):
            e = T.energy(L, k); pan = 0.25 * math.sin(k * 1.7); md = L["dmg"][k]
            g = 0.8 if L["dt"] > 0.5 else 0.6
            S.add(buf, slowed(melon(md, e), 4.5 if md != "H" else 3.5, 2600), L["hit"][k], g * (1.0 if md != "H" else 0.8), pan=pan)
            S.add(buf, S.thud(70 if md == "B" else 100, 0.18, 0.5), L["hit"][k], 0.5 * e)
            if md == "B": S.add(buf, slowed(splash_s[: int(SR * 0.5)], 3, 2500), L["hit"][k] + 0.1, 0.2 * e, pan=-pan)
            if md == "C": S.add(buf, S.thud(120, 0.06, 0.7), L["hit"][k] + 0.55, 0.3, pan=pan)      # the halves land on the table
            for q in range(3 if md == "H" else 5): S.add(buf, slowed(S.bubble(rng.uniform(500, 1400)), 4, 3000), L["hit"][k] + 0.12 + rng.uniform(0, 0.6), 0.22, pan=-pan)
        if L["stop"] is not None:
            th = L["hit"][L["stop"]]
            S.add(buf, S.thud(90, 0.12, 0.4), th, 0.7); S.add(buf, slowed(thock(1.0), 4, 2000), th, 0.7)
            for k in range(6): S.add(buf, slowed(S.bubble(rng.uniform(500, 1200)), 4, 3000), th + 0.1 + k * 0.13, 0.3)
            S.add(buf, trickle(L["te"] - th), th + 0.15, 0.2)
        S.add(buf, trickle(1.5), L["tr"], 0.14)
        for k in range(5): S.add(buf, drip_s[: int(SR * 0.4)], L["tr"] + 0.2 + rng.uniform(0, 1.4), 0.25, pan=rng.uniform(-0.5, 0.5))
        Ld = int(SR * 0.5); t_ = np.arange(Ld) / SR
        S.add(buf, (np.sin(2 * np.pi * 1320 * t_) * S.env_exp(Ld, 0.12)).astype(np.float32), L["tr"] + 0.02, 0.07)
    x = np.tanh(buf * 1.3) / 1.3
    x = x * (0.13 / (np.sqrt(np.mean(x ** 2)) + 1e-12))
    try:      # the owner's theme ("Saltarín") quietly under everything; duller in slow motion
        import tempfile, subprocess
        mp = os.path.join(tempfile.mkdtemp(), "bed.wav"); track = os.path.join(HERE, "..", "..", "assets", "music", "saltarin.mp3")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", track, "-t", "%.2f" % (T.DURATION + 1.0), "-ac", "2", "-ar", "44100", mp], check=True)
        m, sr = sf.read(mp, dtype="float32", always_2d=True); m = signal.resample_poly(m, SR, sr, axis=0).astype(np.float32).T[:, :N]
        m = np.pad(m, ((0, 0), (0, N - m.shape[1])))
        slow = np.zeros(N, np.float32); slow[: int(T.COLD * SR)] = 1.0
        for L in T.TL: slow[int(L["ts"] * SR): int(L["te"] * SR)] = 1.0
        k = int(0.25 * SR); slow = np.convolve(slow, np.ones(k, np.float32) / k, mode="same")
        dull = np.stack([S.lp(m[0], 900), S.lp(m[1], 900)]).astype(np.float32)
        m = m * (1 - slow) + dull * slow * 0.8
        m *= 0.042 / (np.sqrt(np.mean(m ** 2)) + 1e-12)
        x = x + m * np.clip((T.DURATION + 0.6 - tt) / 1.2, 0, 1)
    except Exception as e:
        print("no music bed:", e)
    pk = np.abs(x).max()
    if pk > 0.97: x = np.tanh(x / 0.97 * 1.2) / np.tanh(1.2) * 0.97 if pk < 2.5 else x * 0.97 / pk
    sf.write(out, x.T, SR, subtype="PCM_16"); print("audio", out, "%.1f s" % (N / SR), "peak %.2f" % np.abs(x).max())


if __name__ == "__main__":
    main(sys.argv[1])
