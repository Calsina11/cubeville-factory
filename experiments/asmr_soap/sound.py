"""ASMR sound for the ball-vs-soap video (story audio + the cold open cut from its own climax), built sample by sample from the shared timeline: the sizzle follows the ball's
heat, every pierced sheet cracks, the wood crackles while it chars, the steel ball rings when it hits the floor.
Procedural layers + the factory's CC0 steam / fire / drip samples (assets/sfx, see credits.json).

  python experiments/asmr_soap/sound.py OUT.wav"""
import os, sys, math
import numpy as np
import soundfile as sf
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as TLm
from timeline import TL

SR = 48000
SFX = os.path.join(HERE, "..", "..", "assets", "sfx")
rng = np.random.default_rng(11)


def load(name):
    a, sr = sf.read(os.path.join(SFX, name + ".ogg"), dtype="float32", always_2d=True)
    a = a.mean(axis=1)
    if sr != SR: a = signal.resample_poly(a, SR, sr).astype(np.float32)
    return a / (np.abs(a).max() + 1e-9)


def bp(x, lo, hi, order=4):
    sos = signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos"); return signal.sosfilt(sos, x)


def hp(x, f, order=4):
    return signal.sosfilt(signal.butter(order, f, btype="high", fs=SR, output="sos"), x)


def lp(x, f, order=4):
    return signal.sosfilt(signal.butter(order, f, btype="low", fs=SR, output="sos"), x)


def add(buf, x, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= buf.shape[1]: return
    x = x[: buf.shape[1] - i]
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[0, i:i + len(x)] += x * gain * l * 1.41; buf[1, i:i + len(x)] += x * gain * r * 1.41


def env_exp(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def crackle(n, rate, lo=2500, hi=11000, seed=0):
    """Poisson clicks: the fizz of water flashing to steam."""
    g = np.random.default_rng(seed)
    x = np.zeros(n, np.float32)
    k = g.poisson(rate * n / SR)
    pos = g.integers(0, n - 400, size=k)
    amp = g.exponential(1.0, size=k) * g.choice([-1, 1], size=k)
    for p, a in zip(pos, amp):
        L = g.integers(30, 160)
        x[p:p + L] += a * np.exp(-np.arange(L) / (L / 4)) * g.standard_normal(L)
    return bp(x, lo, hi)


def bubble(f0=None):
    f0 = f0 or rng.uniform(350, 1100)
    L = int(SR * rng.uniform(0.012, 0.035)); t = np.arange(L) / SR
    f = f0 * (1 + 2.2 * t / t[-1])
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.hanning(L)).astype(np.float32)


def ice_crack(strength=1.0):
    L = int(SR * 0.16)
    x = rng.standard_normal(L).astype(np.float32) * env_exp(L, 0.006)
    x = hp(x, 1800)
    for fr in rng.uniform(1800, 5200, size=3):   # glassy ring of the sheet
        t = np.arange(L) / SR
        x += 0.35 * np.sin(2 * np.pi * fr * t) * env_exp(L, rng.uniform(0.02, 0.06))
    tok = np.sin(2 * np.pi * rng.uniform(150, 260) * np.arange(L) / SR) * env_exp(L, 0.025) * 0.6
    return (x + tok) * strength


def soap_blup(strength=1.0):
    """A bar of soap giving way: a low wet "blup" plus a short squelch."""
    L = int(SR * rng.uniform(0.07, 0.12)); t = np.arange(L) / SR
    f0 = rng.uniform(170, 380)
    ph = 2 * np.pi * np.cumsum(f0 * (1 + 1.6 * t / t[-1])) / SR
    x = np.sin(ph) * np.hanning(L)
    sq = lp(rng.standard_normal(L), 1800) * np.hanning(L) * 0.35
    return ((x + sq) * strength).astype(np.float32)


def thud(f=62, tau=0.22, n=0.5):
    L = int(SR * 0.9); t = np.arange(L) / SR
    x = np.sin(2 * np.pi * f * t * (1 - 0.15 * t)) * env_exp(L, tau) + 0.5 * np.sin(2 * np.pi * f * 2.1 * t) * env_exp(L, tau * 0.5)
    x += lp(rng.standard_normal(L), 1200) * env_exp(L, 0.015) * n
    return x.astype(np.float32)


def steel_ring(g=1.0):
    L = int(SR * 1.2); t = np.arange(L) / SR
    x = np.zeros(L)
    for fr, a, tau in ((1180, 1.0, 0.35), (2870, 0.6, 0.22), (4710, 0.35, 0.15), (6930, 0.2, 0.1)):
        x += a * np.sin(2 * np.pi * fr * t + rng.uniform(0, 6)) * env_exp(L, tau)
    x += hp(rng.standard_normal(L), 3000) * env_exp(L, 0.004) * 1.5
    return (x * g).astype(np.float32)


def whoosh(dur=0.35, lo=300, hi=2500):
    L = int(SR * dur); x = rng.standard_normal(L)
    out = np.zeros(L)
    seg = 512
    for i in range(0, L, seg):
        u = i / L; fc = lo + (hi - lo) * math.sin(u * math.pi)
        out[i:i + seg] = bp(x[i:i + seg + 2048], max(60, fc * 0.6), min(18000, fc * 1.6), 2)[:len(out[i:i + seg])]
    return (out * np.hanning(L)).astype(np.float32)


def main(out):
    N = int((TLm.DURATION + 0.6) * SR)
    buf = np.zeros((2, N), np.float32)
    tt = np.arange(N) / SR
    # ---- room tone + furnace roar
    room = lp(rng.standard_normal(N), 300) * 0.015 + lp(np.cumsum(rng.standard_normal(N)) * 0.001, 120) * 0.3
    room = room / (np.abs(room).max() + 1e-9) * 0.03
    buf += room
    hiss_s = load("hiss"); fire_s = load("fire"); drip_s = load("drip"); pop_s = load("pop")
    # ---- heat curve per sample (piecewise from the timeline at 200 Hz)
    hz = 200
    ts = np.arange(0, TLm.DURATION + 0.6, 1 / hz)
    heat = np.array([TLm.heat(TLm.round_at(t), t) for t in ts])
    burn = np.zeros_like(ts)
    for r in TL:
        if r["through"]:
            m = (ts >= r["sink_end"]) & (ts < r["burn_end"] + 0.6)
            u = np.clip((ts - r["sink_end"]) / r["burn"], 0, 1)
            burn = np.maximum(burn, m * (np.minimum(1, u * 4) * np.clip((r["burn_end"] + 0.6 - ts) / 0.6, 0, 1)))
    H = np.interp(tt, ts, heat).astype(np.float32); Bn = np.interp(tt, ts, burn).astype(np.float32)
    # ---- the sizzle bed: band noise with a fast flutter + dense crackle + bubbles
    noise = rng.standard_normal(N).astype(np.float32)
    bed = bp(noise, 1600, 8000) * 0.5 + bp(noise, 500, 1600) * 0.32      # foamier, less glassy than ice
    flutter = lp(rng.standard_normal(N), 18); flutter = 0.65 + 0.35 * flutter / (np.abs(flutter).max() + 1e-9)
    bed = bed * flutter
    cr = crackle(N, 900, seed=3) * 0.9 + crackle(N, 250, 900, 4000, seed=5) * 0.5
    sizzle = (bed * H ** 1.2 + cr * H ** 0.9).astype(np.float32)
    buf[0] += sizzle * 0.32; buf[1] += np.roll(sizzle, 37) * 0.32
    add(buf, whoosh(0.45, 250, 3000), 0.0, 0.35); add(buf, thud(55, 0.3, 0.3), 0.12, 0.5)
    for r in TL:
        t = r["contact"]
        # bubbles while boiling
        tb = r["contact"]
        while tb < (r["sink_end"] if r["through"] else r["sink_end"] + 3):
            h = TLm.heat(r, tb)
            add(buf, bubble(), tb, 0.13 * (0.3 + h), pan=rng.uniform(-0.4, 0.4))
            if rng.random() < 0.07: add(buf, pop_s[: int(SR * 0.12)], tb + 0.4, 0.10, pan=rng.uniform(-0.5, 0.5))     # a soap bubble pops
            tb += rng.exponential(1 / (14 + 70 * h))
        # the first touch: violent TSSSS + crack + steam sample
        L = int(SR * 0.9)
        burst = hp(rng.standard_normal(L), 1800) * (env_exp(L, 0.25) * (1 - env_exp(L, 0.004)))
        add(buf, burst.astype(np.float32), t, 0.5)
        add(buf, soap_blup(1.0), t + 0.01, 0.7); add(buf, thud(90, 0.06, 0.8), t, 0.3)
        add(buf, hiss_s * np.linspace(1, 0.3, len(hiss_s)), t, 0.35, pan=0.1)
        # every pierced sheet cracks (quieter as the ball cools)
        for k, ts_ in enumerate(r["sheet_t"]):
            T = TLm.temp(r, ts_)
            add(buf, soap_blup(rng.uniform(0.6, 1.0)), ts_ + rng.uniform(-0.03, 0.03), 0.42 * (0.5 + 0.5 * T / 1000), pan=rng.uniform(-0.3, 0.3))
        # release: soft whoosh + the hot metal ticking before
        add(buf, whoosh(0.3, 400, 2200), r["release"] - 0.05, 0.12)
        for k in range(6):
            add(buf, ice_crack(0.15)[:2000], r["t0"] + 0.2 + k * 0.2 + rng.uniform(0, 0.1), 0.06)
        # holding the glowing ball: it crackles and roars softly (heat radiating, the furnace behind)
        Lh = int(SR * (r["contact"] - r["t0"] + 0.3))
        off = int(rng.uniform(0, len(fire_s) - Lh - 1))
        seg = fire_s[off:off + Lh] * np.clip(np.arange(Lh) / (0.15 * SR), 0, 1) * np.clip((Lh - np.arange(Lh)) / (0.3 * SR), 0, 1)
        add(buf, seg.astype(np.float32), r["t0"], 0.28)
        hum = bp(rng.standard_normal(Lh), 90, 420) * np.clip((Lh - np.arange(Lh)) / (0.3 * SR), 0, 1)
        add(buf, hum.astype(np.float32), r["t0"], 0.22)
        # round start: tiny soft pop for the title
        if r["i"] > 0:
            L = int(SR * 0.12); tp = np.arange(L) / SR
            add(buf, (np.sin(2 * np.pi * 880 * tp * (1 + 2 * tp)) * env_exp(L, 0.03)).astype(np.float32), r["t0"] + 0.05, 0.08)
        if r["through"]:
            # wood charring: fire crackle sample + low hiss + pops
            seg = fire_s[: int(SR * (r["burn"] + 1.2))]
            e = np.clip(np.arange(len(seg)) / (0.2 * SR), 0, 1) * np.clip((len(seg) - np.arange(len(seg))) / (0.5 * SR), 0, 1)
            add(buf, seg * e, r["sink_end"], 0.5)
            L = int(SR * (r["burn"] + 0.6))
            wh = bp(rng.standard_normal(L), 400, 3000) * np.clip(np.arange(L) / (0.3 * SR), 0, 1) * np.clip((L - np.arange(L)) / (0.4 * SR), 0, 1)
            add(buf, wh.astype(np.float32), r["sink_end"], 0.12)
            for k in range(int(r["burn"] * 9)):
                add(buf, crackle(int(SR * 0.05), 400, 800, 6000, seed=k + 50 * r["i"]), r["sink_end"] + rng.uniform(0, r["burn"]), 0.35)
            # breaks through: crack of wood + whoosh down + floor impact + steel ring + small bounce
            add(buf, ice_crack(0.8), r["burn_end"], 0.35)
            add(buf, thud(110, 0.08, 1.2), r["burn_end"], 0.25)
            add(buf, whoosh(0.25, 200, 1200), r["burn_end"] + 0.03, 0.1)
            add(buf, thud(), r["floor"], 0.85)
            add(buf, steel_ring(), r["floor"], 0.16, pan=-0.1)
            dt2 = 2 * 0.9 / 9.8
            add(buf, thud(70, 0.12, 0.4), r["floor"] + dt2, 0.35); add(buf, steel_ring(0.5), r["floor"] + dt2, 0.08)
            # rolling rumble + floor sizzle
            L = int(SR * 1.0)
            roll = lp(rng.standard_normal(L), 250) * np.linspace(1, 0, L) * 0.5
            add(buf, roll.astype(np.float32), r["floor"] + dt2 + 0.05, 0.3)
            L = int(SR * 1.1)
            fz = bp(rng.standard_normal(L), 2500, 9000) * env_exp(L, 0.4)
            add(buf, fz.astype(np.float32), r["floor"], 0.12)
        # drips at the end of each round
        for k in range(3 if r["through"] else 6):
            add(buf, drip_s, (r["sink_end"] if not r["through"] else r["floor"]) + 0.6 + k * rng.uniform(0.5, 0.9), 0.18, pan=rng.uniform(-0.3, 0.3))
    # ---- master: gentle compression via soft clip, loudness target ~ -14 LUFS-ish by RMS
    # ---- cold open: the video starts ON the climax, with that moment's own sound and a hit on frame 0
    a, b = int(TLm.COLD_AT * SR), int((TLm.COLD_AT + TLm.COLD) * SR)
    cold = buf[:, a:b].copy() * 1.25
    cold[:, :int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR)); cold[:, -int(0.06 * SR):] *= np.linspace(1, 0, int(0.06 * SR))
    add(cold, thud(58, 0.25, 0.6), 0.0, 0.6); add(cold, whoosh(0.3, 300, 3000), TLm.COLD - 0.3, 0.25)
    buf = np.concatenate([cold, buf], axis=1); N = buf.shape[1]
    x = buf
    x = np.tanh(x * 1.4) / 1.4
    rms = np.sqrt(np.mean(x ** 2) + 1e-12)
    x = x * (0.12 / rms)
    pk = np.abs(x).max()
    if pk > 0.97: x = x * 0.97 / pk
    sf.write(out, x.T, SR, subtype="PCM_16")
    print("audio", out, "%.1f s" % (N / SR))


if __name__ == "__main__":
    main(sys.argv[1])
