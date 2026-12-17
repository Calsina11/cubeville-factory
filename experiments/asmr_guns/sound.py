"""ASMR sound for GUNS vs 5L WATER BOTTLES, built from the shared timeline: every shot at real speed (crack, boom and
the echo of the open range), then the same shot slowed down (deep boom, the bullet's whoosh, each bottle bursting as a
slow wet swell with bubbles and drips).

  python experiments/asmr_guns/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
import soundfile as sf
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "asmr_ball"))
import sound as S
_spec = importlib.util.spec_from_file_location("guns_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
SR = S.SR; rng = np.random.default_rng(50)
#          crack  body f  boom f  tail s  gain
GUNS = [(0.9, 900, 110, 0.5, 0.55), (1.0, 600, 80, 0.8, 0.75), (0.8, 950, 115, 0.45, 0.5), (1.0, 500, 75, 1.0, 0.85), (1.1, 420, 62, 1.4, 0.95), (1.3, 260, 42, 2.2, 1.3)]


def shot(i):
    cr, bf, lf, tail, gain = GUNS[i]
    L = int(SR * (tail + 0.6)); n = rng.standard_normal(L); t = np.arange(L) / SR
    x = S.hp(n, 1800) * S.env_exp(L, 0.012) * cr * 1.2                    # the crack
    x += S.bp(n, bf * 0.4, bf * 3.5) * S.env_exp(L, 0.07 + tail * 0.05) * 1.3      # the body
    x += np.sin(2 * np.pi * lf * t * (1 - 0.25 * np.minimum(t, 0.4))) * S.env_exp(L, 0.1 + tail * 0.08) * 1.6      # the thump
    roll = S.lp(rng.standard_normal(L), 900 + 300 / tail) * S.env_exp(L, tail * 0.35) * np.clip(t / 0.04, 0, 1)     # open-air rumble
    x += roll * 0.45
    for d, g in ((0.19, 0.28), (0.41, 0.16), (0.73, 0.08)):                 # echoes off the berms
        k = int(d * SR); e = S.lp(x[: L - k], 2500) * g; x[k:] += e
    return (np.tanh(x * 1.5) * gain).astype(np.float32)


def slowed(x, f, cut):
    """Slow a sound down f times (pitch drops with it)."""
    y = signal.resample_poly(x, int(f * 10), 10).astype(np.float32)
    return S.lp(y, cut).astype(np.float32)


def splash(e=1.0, dur=0.5):
    L = int(SR * dur); n = rng.standard_normal(L)
    x = S.bp(n, 500, 7000) * S.env_exp(L, dur / 3.5) + S.hp(n, 4000) * S.env_exp(L, 0.02) * 0.8
    x += S.thud(150, 0.05, 0.6)[:L] * 0.7
    for k in range(int(10 * e)):
        b = S.bubble(rng.uniform(300, 1400)); p = rng.integers(0, max(1, L - len(b) - 1)); x[p:p + len(b)] += b * rng.uniform(0.2, 0.7)
    return (x * e).astype(np.float32)


def plastic(strength=1.0):
    L = int(SR * 0.12); t = np.arange(L) / SR
    x = S.bp(rng.standard_normal(L), 700, 5000) * S.env_exp(L, 0.012)
    for f in rng.uniform(500, 1900, size=3): x += 0.4 * np.sin(2 * np.pi * f * t) * S.env_exp(L, rng.uniform(0.01, 0.03))
    return (x * strength).astype(np.float32)


def slow_burst(e=1.0):
    """One bottle bursting in slow motion: a deep swell, a slowed plastic crack, fat bubbles."""
    dur = 1.5; L = int(SR * dur); t = np.arange(L) / SR; n = rng.standard_normal(L)
    sw = S.lp(n, 1400) * (np.clip(t / 0.05, 0, 1) * np.exp(-t / 0.45))
    sw += S.bp(n, 1500, 5500) * np.clip(t / 0.15, 0, 1) * np.exp(-t / 0.6) * 0.35
    x = sw * 0.9 + np.sin(2 * np.pi * 58 * t * (1 - 0.2 * t)) * S.env_exp(L, 0.22) * 0.9
    pc = slowed(plastic(1.0), 5, 1800); x[: len(pc)] += pc[:L] * 0.8
    for k in range(int(18 * e)):
        b = slowed(S.bubble(rng.uniform(500, 1600)), 4, 3000); p = rng.integers(int(0.05 * SR), L - len(b) - 1); x[p:p + len(b)] += b * rng.uniform(0.15, 0.5) * math.exp(-p / SR / 0.7)
    return (x * (0.6 + 0.5 * e)).astype(np.float32)


def trickle(dur):
    L = int(SR * dur); t = np.arange(L) / SR
    x = S.bp(rng.standard_normal(L), 1200, 6000) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t + rng.uniform(0, 6))) * np.clip(t / 0.1, 0, 1) * np.exp(-t / (dur * 0.6))
    for k in range(int(dur * 14)):
        b = S.bubble(rng.uniform(700, 2400)); p = rng.integers(0, L - len(b) - 1); x[p:p + len(b)] += b * 0.5
    return x.astype(np.float32)


def click(f=2400, g=1.0):
    L = int(SR * 0.05); t = np.arange(L) / SR
    return ((S.hp(rng.standard_normal(L), 2000) * S.env_exp(L, 0.004) + 0.5 * np.sin(2 * np.pi * f * t) * S.env_exp(L, 0.012)) * g).astype(np.float32)


def main(out):
    N = int((T.DURATION + 0.8) * SR); buf = np.zeros((2, N), np.float32); tt = np.arange(N) / SR
    # desert air: a soft wind that never stops
    w = S.lp(rng.standard_normal(N), 420); gust = S.lp(rng.standard_normal(N), 0.35); gust = 0.6 + 0.4 * gust / (np.abs(gust).max() + 1e-9)
    w = (w / (np.abs(w).max() + 1e-9) * gust * 0.05).astype(np.float32); buf[0] += w; buf[1] += np.roll(w, 811)
    splash_s = S.load("splash"); drip_s = S.load("drip")
    shots = [shot(i) for i in range(len(T.TL))]
    S.add(buf, S.whoosh(0.45, 250, 3000), 0.0, 0.3); S.add(buf, S.thud(55, 0.3, 0.3), 0.12, 0.4)
    for L in T.TL:
        i = L["i"]; e0 = L["power"]
        if i > 0:
            Lb = int(SR * 0.12); t_ = np.arange(Lb) / SR
            S.add(buf, (np.sin(2 * np.pi * 880 * t_ * (1 + 2 * t_)) * S.env_exp(Lb, 0.03)).astype(np.float32), L["t0"] + 0.05, 0.08)
        # he readies the gun: slide / bolt
        S.add(buf, click(1800, 1.0), L["t0"] + 0.33, 0.35); S.add(buf, click(2600, 1.0), L["t0"] + 0.47, 0.45); S.add(buf, S.thud(200, 0.03, 0.5), L["t0"] + 0.47, 0.15)
        # ---- real speed
        for s in range(L["shots"]):
            S.add(buf, shots[i], L["fire"] + s * 0.075, 1.0, pan=-0.1)
            if L["gun"] != "rifle": S.add(buf, S.steel_ring(0.25)[: int(SR * 0.25)], L["fire"] + s * 0.075 + 0.45 + 0.05 * s, 0.05, pan=-0.5)      # brass on the ground
        for k in range(L["n"]):
            tb = L["fire"] + 0.02 + T.RIPPLE * k; e = T.energy(L, k)
            S.add(buf, splash(e, 0.45), tb, 0.5, pan=0.1 + 0.03 * k); S.add(buf, plastic(e), tb, 0.45, pan=0.1)
            if k % 2 == 0: S.add(buf, splash_s[: int(SR * 0.9)], tb + 0.03, 0.22 * e)
        S.add(buf, trickle(0.9), L["fire"] + 0.25, 0.12 + 0.02 * L["n"])
        # ---- into slow motion: reverse swell, then the deep version of the shot
        rv = S.whoosh(0.3, 300, 5000)[::-1].copy(); S.add(buf, rv, L["ts"] - 0.3, 0.35)
        S.add(buf, S.thud(40, 0.35, 0.2), L["ts"], 0.5)
        ss = slowed(shots[i][: int(SR * 0.5)], 5, 1500); ss = ss * np.exp(-np.arange(len(ss)) / SR / 0.9)
        S.add(buf, ss.astype(np.float32), L["sfire"], 1.1)
        # the bullet in the air: a low whistle that follows it
        t_end = L["hit"][L["stop"]] if L["stop"] is not None else L["hman"]
        Lw = int(SR * (t_end - L["sfire"])); tw = np.arange(Lw) / SR
        wh = S.bp(rng.standard_normal(Lw), 260, 900) * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * tw)) * np.clip(tw / 0.3, 0, 1) * np.clip((Lw / SR - tw) / 0.15, 0, 1)
        S.add(buf, wh.astype(np.float32), L["sfire"], 0.16 + 0.05 * i)
        for k in range(L["n"]):
            e = T.energy(L, k); pan = 0.25 * math.sin(k * 1.7)
            g = 0.75 if L["dt"] > 0.5 else 0.55
            S.add(buf, slow_burst(e), L["hit"][k], g, pan=pan)
            S.add(buf, slowed(splash_s[: int(SR * 0.5)], 3, 2500), L["hit"][k] + 0.1, 0.16 * e, pan=-pan)
        if L["stop"] is not None:
            th = L["hit"][L["stop"]]
            S.add(buf, S.thud(90, 0.12, 0.4), th, 0.6); S.add(buf, slowed(plastic(0.8), 4, 2000), th, 0.5)
            for k in range(8): S.add(buf, slowed(S.bubble(rng.uniform(500, 1200)), 4, 3000), th + 0.1 + k * 0.13, 0.35)
            S.add(buf, trickle(L["te"] - th), th + 0.15, 0.22)
            # result + reaction
            S.add(buf, trickle(1.6), L["tr"], 0.14)
            for k in range(5): S.add(buf, drip_s[: int(SR * 0.4)], L["tr"] + 0.2 + rng.uniform(0, 1.6), 0.25, pan=rng.uniform(-0.5, 0.5))
            Ld = int(SR * 0.5); t_ = np.arange(Ld) / SR
            S.add(buf, (np.sin(2 * np.pi * 1320 * t_) * S.env_exp(Ld, 0.12)).astype(np.float32), L["tr"] + 0.02, 0.07)
        else:
            # the mannequin, real speed then slowed
            S.add(buf, splash(1.4, 0.6), L["fire"] + 0.27, 0.8); S.add(buf, S.thud(70, 0.15, 1.0), L["fire"] + 0.27, 0.7); S.add(buf, plastic(1.5), L["fire"] + 0.27, 0.6)
            hm = L["hman"]
            S.add(buf, slow_burst(1.8), hm, 1.1); S.add(buf, S.thud(45, 0.5, 0.5), hm, 1.0); S.add(buf, slowed(plastic(1.5), 6, 1500), hm, 0.9)
            S.add(buf, slowed(splash(1.5, 0.6), 4, 2500), hm + 0.05, 0.7)
            for k in range(14): S.add(buf, slowed(S.bubble(rng.uniform(300, 900)), 4, 2500), hm + 0.3 + rng.uniform(0, 2.4), 0.3, pan=rng.uniform(-0.6, 0.6))
            for k in range(4): S.add(buf, S.thud(110, 0.08, 0.8), hm + 1.4 + k * 0.4, 0.25, pan=rng.uniform(-0.4, 0.4))      # pieces landing
            # the recoil replay: the shot once more, then he hits the sand
            S.add(buf, S.whoosh(0.3, 300, 5000)[::-1].copy(), L["tk"] - 0.3, 0.3)
            ks = slowed(shots[i][: int(SR * 0.5)], 4.5, 1800); ks = ks * np.exp(-np.arange(len(ks)) / SR / 0.8)
            S.add(buf, ks.astype(np.float32), L["tk"] + 0.45, 1.0)
            tf = L["tk"] + 0.45 + 0.27 / 0.16 + (0.55 - 0.27) / 0.48
            S.add(buf, S.thud(60, 0.2, 1.0), tf, 1.0); S.add(buf, S.lp(S.whoosh(0.6, 200, 1500), 1500).astype(np.float32), tf, 0.4)
            S.add(buf, S.steel_ring(0.5)[: int(SR * 0.4)], tf + 0.25, 0.08); S.add(buf, S.thud(140, 0.05, 0.6), tf + 0.3, 0.3)      # the helmet
            # last wide shot: dripping, a last piece falls, ding
            S.add(buf, trickle(2.5), L["tw"], 0.2)
            for k in range(9): S.add(buf, drip_s[: int(SR * 0.4)], L["tw"] + 0.2 + rng.uniform(0, 2.8), 0.25, pan=rng.uniform(-0.5, 0.5))
            Ld = int(SR * 0.9); t_ = np.arange(Ld) / SR
            S.add(buf, ((np.sin(2 * np.pi * 1320 * t_) + 0.6 * np.sin(2 * np.pi * 1980 * t_)) * S.env_exp(Ld, 0.25)).astype(np.float32), L["tw"] + 0.3, 0.07)
    x = np.tanh(buf * 1.3) / 1.3
    x = x * (0.13 / (np.sqrt(np.mean(x ** 2)) + 1e-12))
    # a fast, light music bed under everything (the factory's own synth); quieter and duller in slow motion
    try:
        import tempfile
        sys.path.insert(0, os.path.join(HERE, "..", "..", "pipeline"))
        import audio as A
        mp = os.path.join(tempfile.mkdtemp(), "bed.wav"); track = os.path.join(HERE, "..", "..", "assets", "music", "saltarin.mp3")
        if os.path.exists(track):      # the owner's chosen theme ("Saltarín", 17-dic): looped to length
            import subprocess
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", track, "-t", "%.2f" % (T.DURATION + 1.0), "-ac", "2", "-ar", "44100", mp], check=True)
        else: A.music(T.DURATION + 1.0, mp, seed=7, bpm=150, mood="upbeat")
        m, sr = sf.read(mp, dtype="float32", always_2d=True); m = signal.resample_poly(m, SR, sr, axis=0).astype(np.float32).T[:, :N]
        m = np.pad(m, ((0, 0), (0, N - m.shape[1])))
        slow = np.zeros(N, np.float32)
        for L in T.TL: slow[int(L["ts"] * SR): int((L["tw"] if L["final"] else L["te"]) * SR)] = 1.0
        k = int(0.25 * SR); slow = np.convolve(slow, np.ones(k, np.float32) / k, mode="same")
        dull = np.stack([S.lp(m[0], 900), S.lp(m[1], 900)]).astype(np.float32)
        m = m * (1 - slow) + dull * slow * 0.8
        m *= 0.042 / (np.sqrt(np.mean(m ** 2)) + 1e-12)
        fade = np.clip((T.DURATION + 0.6 - tt) / 1.2, 0, 1)
        x = x + m * fade
    except Exception as e:
        print("no music bed:", e)
    pk = np.abs(x).max()
    if pk > 0.97: x = np.tanh(x / 0.97 * 1.2) / np.tanh(1.2) * 0.97 if pk < 2.5 else x * 0.97 / pk
    sf.write(out, x.T, SR, subtype="PCM_16"); print("audio", out, "%.1f s" % (N / SR), "peak %.2f" % np.abs(x).max())


if __name__ == "__main__":
    main(sys.argv[1])
