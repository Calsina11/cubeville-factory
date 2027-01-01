"""ASMR sound for the PRESSURE video, synthesised from timeline.state(): the steel ball on the marble steps, the clank on the plunger,
the air rushing into the balloons, the rubber creaking as it stretches, and the bang at 10000.

    python experiments/asmr_pressure/sound.py OUT.wav
"""
import os, sys, math, subprocess
import numpy as np
import soundfile as sf
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

MUSIC = True                # the owner wants the music bed in every video (22-dic)

SR = 48000
rng = np.random.default_rng(7)


def bp(x, lo, hi, order=2): return signal.sosfilt(signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos"), x)
def lp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, btype="low", fs=SR, output="sos"), x)
def hp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, btype="high", fs=SR, output="sos"), x)
def env(n, tau): return np.exp(-np.arange(n) / (tau * SR))


def add(buf, x, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= buf.shape[1] or i < 0: return
    x = x[: buf.shape[1] - i]
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[0, i:i + len(x)] += x * gain * l * 1.41; buf[1, i:i + len(x)] += x * gain * r * 1.41


def modal(freqs, amps, taus, dur, click=0.0):
    L = int(SR * dur); t = np.arange(L) / SR; x = np.zeros(L)
    for f, a, tau in zip(freqs, amps, taus):
        x += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
    if click: x += hp(rng.standard_normal(L), 2500) * env(L, 0.0025) * click
    x[:24] *= np.linspace(0, 1, 24)
    return x


def clink(soft, strength):
    """Gold ball on marble: bright ring that shortens and dulls as the ball gets softer."""
    k = (1 - soft) ** 1.6; j = rng.uniform(0.96, 1.04)
    f = np.array([2140, 3370, 5230, 7810, 10400]) * j
    x = modal(f, [1.0, 0.7, 0.5, 0.3, 0.15], np.array([0.22, 0.16, 0.10, 0.06, 0.04]) * (0.15 + 0.85 * k), 0.9, click=0.9) * k
    return x * strength


def pop(soft, strength):
    """The ball springs back out of the rollers: a round, corky pop."""
    L = int(SR * 0.16); t = np.arange(L) / SR; f = (420 - 170 * soft) * (1 + 1.6 * np.minimum(t / 0.035, 1.0))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.035) + bp(rng.standard_normal(L), 700, 3200) * env(L, 0.004) * 0.5
    x[:24] *= np.linspace(0, 1, 24); return x * strength


def bell(strength):
    """Small brass bell: a clear strike and a long, slightly beating ring."""
    f0 = 1480.0; ratios = [1.0, 2.0, 2.4, 3.0, 4.07, 5.2, 6.6]; amps = [1.0, 0.55, 0.35, 0.45, 0.25, 0.14, 0.08]; taus = [1.1, 0.8, 0.5, 0.55, 0.3, 0.18, 0.1]
    x = modal([f0 * r for r in ratios] + [f0 * 1.006], amps + [0.6], taus + [1.0], 2.2, click=0.35)
    return x * strength / 2.2


def tock(strength, soft):
    """Marble answering the hit: short, dry, low."""
    L = int(SR * 0.25); t = np.arange(L) / SR; f0 = rng.uniform(260, 330)
    x = np.sin(2 * np.pi * f0 * t) * np.exp(-t / 0.018) + 0.5 * np.sin(2 * np.pi * f0 * 2.6 * t) * np.exp(-t / 0.008)
    x += bp(rng.standard_normal(L), 900, 5000) * env(L, 0.004) * 0.8 * (1 - 0.7 * soft)
    return x * strength


def bop(soft, strength):
    """Soft body landing: round, low, with a little air."""
    L = int(SR * 0.5); t = np.arange(L) / SR; f0 = 150 - 70 * soft
    x = np.sin(2 * np.pi * f0 * t * (1 - 0.35 * np.minimum(t * 6, 1))) * np.exp(-t / (0.05 + 0.07 * soft))
    x += lp(rng.standard_normal(L), 700 - 350 * soft) * env(L, 0.02 + 0.03 * soft) * 0.7
    x[:48] *= np.linspace(0, 1, 48)
    return x * strength


def bubble(f0, dur=None):
    L = int(SR * (dur or rng.uniform(0.012, 0.04))); t = np.arange(L) / SR
    f = f0 * (1 + 1.8 * t / t[-1]); return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.hanning(L)


def squelch(dur, wet):
    """Sticky wet squish: filtered noise with a moving formant + a spray of tiny bubbles."""
    L = int(SR * dur); n = rng.standard_normal(L + 4096); out = np.zeros(L); seg = 480
    f_a, f_b = rng.uniform(500, 900), rng.uniform(1300, 2600)
    for i in range(0, L, seg):
        u = i / L; fc = f_a + (f_b - f_a) * (0.5 - 0.5 * math.cos(2 * math.pi * u * rng.uniform(0.8, 1.6)))
        out[i:i + seg] = bp(n[i:i + seg + 2048], fc * 0.7, fc * 1.4)[1024:1024 + len(out[i:i + seg])]
    out *= np.hanning(L) ** 0.6
    for _ in range(int(wet * dur * 60)):
        b = bubble(rng.uniform(400, 1900)); p = rng.integers(0, max(1, L - len(b) - 1)); out[p:p + len(b)] += b * rng.uniform(0.15, 0.6)
    return out


def boing(strength, f0=92.0):
    """The plunger's spring."""
    L = int(SR * 0.7); t = np.arange(L) / SR; x = sum(a * np.sin(2 * np.pi * f0 * r * t * (1 + 0.02 * np.sin(2 * np.pi * 9 * t))) * np.exp(-t / tau) for r, a, tau in ((1, 1, 0.22), (2.76, 0.5, 0.12), (5.4, 0.3, 0.07), (8.9, 0.15, 0.04)))
    x[:48] *= np.linspace(0, 1, 48); return x * strength * 0.5


def bang():
    """A big balloon bursting: a crack, a slap of air and a low thump."""
    L = int(SR * 0.9); t = np.arange(L) / SR; n = rng.standard_normal(L)
    x = hp(n, 1800) * np.exp(-t / 0.012) * 1.6 + bp(n, 250, 2400) * np.exp(-t / 0.045) * 1.2 + lp(n, 300) * np.exp(-t / 0.16) * 0.9
    x += np.sin(2 * np.pi * (70 - 30 * np.minimum(t / 0.2, 1)) * t) * np.exp(-t / 0.13) * 1.4
    return np.tanh(x * 1.5)


def main(out):
    N = int((T.DURATION + 0.3) * SR); buf = np.zeros((2, N), np.float32); F = T.FPS
    buf += (lp(rng.standard_normal(N), 250) * 0.004).astype(np.float32)
    for i, r in enumerate(T.ROUNDS):
        t0 = r["start"] / F; n = r["frames"]; lv = T.LEVELS[i]; st = [T.state(i, k) for k in range(n)]; tp = T.pop_time(i)
        L = int(SR * 0.09); t_ = np.arange(L) / SR                                  # round marker: a tiny glass tick when the label changes
        add(buf, np.sin(2 * np.pi * 1760 * t_) * np.exp(-t_ / 0.02) + 0.5 * np.sin(2 * np.pi * 2637 * t_) * np.exp(-t_ / 0.015), t0 + 0.02, 0.10)
        for j in range(3):                                                          # steel on marble, three steps down
            t = t0 + (j + 0.5) * T.HOP; pan = -0.7 + 0.25 * j
            add(buf, clink(0.0, 0.8), t, 0.55, pan); add(buf, tock(0.9, 0.0), t, 0.55, pan)
        t = t0 + T.T_LAND                                                           # the seat: metal, and the spring under it
        add(buf, clink(0.15, 1.0), t, 0.5, 0.0); add(buf, tock(1.0, 0.3), t, 0.6, 0.0); add(buf, boing(0.5 + 0.5 * lv["depth"]), t, 0.55, 0.0); add(buf, bop(0.3, 1.0), t, 0.35, 0.0)
        # the air: a hiss that follows how fast the balloons fill, darker as they get bigger
        a = np.array([s["a"] if not s["popped"] else 0.0 for s in st]); L = n * SR // F; tt = np.arange(L) / SR * F
        rate = np.interp(tt, np.arange(n), np.clip(np.gradient(a) * F, 0, None)); big = np.interp(tt, np.arange(n), a); nz = rng.standard_normal(L)
        g = np.clip(rate / 0.5, 0, 1) ** 0.6; hiss = bp(nz, 900, 5200) * (1 - 0.6 * np.clip(big, 0, 1)) + bp(nz, 250, 1400) * (0.3 + 0.9 * np.clip(big, 0, 1))
        add(buf, hiss * g * (1 + 0.12 * np.sin(2 * np.pi * 31 * np.arange(L) / SR)), t0, 0.26, 0.0)
        # the rubber: creaks while it stretches, faster and higher as it tightens
        tens = np.clip(rate / 0.35, 0, 1) * np.clip(big / 0.25, 0, 1) + np.interp(tt, np.arange(n), np.array([s["tremble"] for s in st])) * 1.1
        ph = np.cumsum((18 + 50 * np.clip(big, 0, 1.2) + 60 * np.clip(tens - 0.9, 0, 1)) * (1 + 0.2 * np.sin(2 * np.pi * 2.3 * np.arange(L) / SR))) / SR
        creak = bp(signal.sawtooth(2 * np.pi * ph) * 0.6 + nz * 0.2, 380, 2600) * (0.5 + 0.5 * np.sin(2 * np.pi * 5.5 * np.arange(L) / SR) ** 2)
        add(buf, creak * np.clip(tens, 0, 1.6), t0, 0.20, 0.0)
        if tp is None:                                                              # it settles: a round rubbery wobble
            add(buf, bop(0.8, 1.0), t0 + T.T_LAND + lv["T"], 0.25 + 0.5 * lv["a"], 0.0)
            if lv["a"] > 0.2: add(buf, squelch(0.25, 0.4), t0 + T.T_LAND + lv["T"] * 0.5, 0.10, 0.0)
        else:
            t = t0 + tp; add(buf, bang(), t, 1.5, 0.0); add(buf, boing(1.0, 120.0), t + 0.03, 0.5, 0.0)
            for _ in range(26):                                                     # scraps slapping the marble
                d = rng.uniform(0.25, 1.25); add(buf, bop(0.9, rng.uniform(0.3, 0.8)), t + d, 0.11, rng.uniform(-0.8, 0.8)); add(buf, tock(rng.uniform(0.2, 0.5), 0.9), t + d, 0.22, rng.uniform(-0.8, 0.8))
    rms = float(np.sqrt((buf ** 2).mean()))
    buf = np.tanh(buf * (0.115 / max(rms, 1e-6))) * 0.92          # same loudness as the other ASMR videos, soft-clipped peaks
    if MUSIC:          # music bed (saltarin) under the ASMR, quiet but audible (owner, 17-dic)
        mp3 = os.path.join(HERE, "..", "music", "asmr_bg.mp3")
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
        m = np.frombuffer(raw, np.float32).reshape(-1, 2).T
        m = np.tile(m, (1, N // m.shape[1] + 1))[:, :N] * 10 ** (-11 / 20)
        fi, fo = int(0.3 * SR), int(1.5 * SR); m[:, :fi] *= np.linspace(0, 1, fi); m[:, -fo:] *= np.linspace(1, 0, fo)
        buf = np.clip(buf + m, -0.97, 0.97)
    sf.write(out, buf.T, SR)
    print("wrote", out, round(N / SR, 2), "s")


if __name__ == "__main__":
    main(sys.argv[1])
