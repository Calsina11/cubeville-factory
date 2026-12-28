"""ASMR sound for the PENDULUM video, synthesised from what the simulation recorded (cache.json):
every impact, how hard it was, how much the ball slides, how the rollers squeeze it and how fast it deforms.
The harder the ball, the more it rings; the softer, the more it thuds, squelches and pops.

    python experiments/asmr_pendulum/sound.py OUT.wav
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


def main(out):
    N = int((T.DURATION + 0.3) * SR); buf = np.zeros((2, N), np.float32); F = T.FPS
    room = lp(rng.standard_normal(N), 250) * 0.004
    buf += room.astype(np.float32)
    for r in T.ROUNDS:
        st = r["stats"]; soft = r["soft"]; t0 = r["start"] / F; n = len(st["imp"])
        imp = np.array(st["imp"]); slide = np.array(st["slide"]); con = np.array(st["contact"]); roll = np.array(st["roll"]); width = np.array(st["width"])
        stretch = np.array(st["stretch"]); comx = np.array(st["comx"])
        # round marker: a tiny glass tick when the label changes
        L = int(SR * 0.09); t_ = np.arange(L) / SR
        add(buf, np.sin(2 * np.pi * 1760 * t_) * np.exp(-t_ / 0.02) + 0.5 * np.sin(2 * np.pi * 2637 * t_) * np.exp(-t_ / 0.015), t0 + 0.02, 0.10)
        # impacts
        last = -10
        for f in range(n):
            if imp[f] < 0.9: continue
            prev = imp[max(0, f - 4):f].max() if f else 0.0
            if imp[f] < prev * 1.25 or f - last < 3: continue
            last = f; s = min(1.0, imp[f] / 9.0) ** 0.8; t = t0 + f / F; pan = float(np.clip(comx[f] / 3.0, -0.8, 0.8))
            add(buf, clink(soft, s), t, 0.60, pan); add(buf, tock(s, soft), t, 0.55 * (1 - 0.5 * soft), pan)
            if soft > 0.1: add(buf, bop(soft, s), t, 0.3 + 0.6 * soft, pan)
            if soft >= 0.5: add(buf, squelch(0.18 + 0.35 * soft * s, soft), t + 0.01, (0.12 + 0.5 * (soft - 0.5)) * (0.5 + s), pan)
        # the rollers: a soft mechanical purr with a tick for every stripe; silent when the ball jams them
        L = n * SR // F; turn = np.interp(np.arange(L) / SR * F, np.arange(n), np.array(st["turn"])); ph = turn / 0.50; run = np.clip(np.gradient(turn) * SR / 3.6, 0, 1)
        add(buf, bp(rng.standard_normal(L), 90, 380) * (0.7 + 0.3 * np.sin(2 * np.pi * ph)) * run, t0, 0.07)
        for k in np.nonzero(np.diff(np.floor(ph)) > 0)[0]: add(buf, tock(1.0, 0.5), t0 + k / SR, 0.035, 0.0)
        stop = np.nonzero((run[1:] < 0.02) & (run[:-1] >= 0.02))[0]
        if len(stop): add(buf, tock(1.0, 0.2), t0 + stop[0] / SR, 0.30, 0.0); add(buf, bop(0.6, 1.0), t0 + stop[0] / SR, 0.35, 0.0)      # the jam: a dull clunk
        # the bell: every touch of the ball rings it
        cup = np.array(st["cup"])
        for h in range(1, n):
            if cup[h] > 0 and cup[h - 1] == 0 and not cup[max(0, h - 12):h].any(): add(buf, bell(1.0 if not cup[:h].any() else 0.6), t0 + h / F, 0.42, 0.55)
        # the squeeze between the rollers: stretched rubber creaks, then pops free
        nip = roll * np.clip((1.05 - width) / 0.5, 0, 1); fs = np.nonzero(nip > 0.03)[0]
        if soft > 0.1 and len(fs):
            f0, f1 = fs[0], fs[-1]; L = (f1 - f0 + 1) * SR // F; u = np.linspace(0, 1, L); g = np.interp(np.arange(L) / SR * F, np.arange(f1 - f0 + 1), np.clip(nip[f0:f1 + 1] * 5, 0, 1))
            grains = signal.sawtooth(2 * np.pi * np.cumsum((26 + 38 * u) * (1 + 0.15 * np.sin(9 * u))) / SR) * 0.5 + rng.standard_normal(L) * 0.25
            add(buf, bp(grains, 420, 2100) * g, t0 + f0 / F, 0.42 * (1.1 - 0.5 * soft), 0.15)
            if soft >= 0.7: add(buf, squelch(L / SR, 1.5 * soft), t0 + f0 / F, 0.45 * soft, 0.15)
            add(buf, pop(soft, 1.0), t0 + f1 / F, 0.8, 0.15)
        elif soft == 0:                                     # steel resting on the marble: a low purr with tiny ticks
            g = np.interp(np.arange(n * SR // F) / SR * F, np.arange(n), (roll > 0).astype(float)); g = lp(g, 6)
            add(buf, 0.0 * g * (1 + 0.6 * np.sin(2 * np.pi * 21 * np.arange(len(g)) / SR)), t0, 0.22, 0.1)
        # continuous layers at audio rate
        tt = np.arange(n * SR // F) / SR * F
        sl = np.interp(tt, np.arange(n), slide * np.minimum(con * 12, 1.0)); pan = float(np.clip(comx.mean() / 3, -0.5, 0.5))
        L = len(tt)
        if soft < 0.4:      # hard gold skating over polished marble: thin, glassy hiss
            g = np.clip(sl / 6.0, 0, 1) ** 1.3
            sc = bp(rng.standard_normal(L), 3200, 9000) * g * (1 + 0.5 * np.sin(2 * np.pi * 37 * np.arange(L) / SR)) * (1 - 2 * soft)
            add(buf, sc, t0, 0.10, pan)
        if soft >= 0.25:    # soft skin dragging: low rubbery rub, and wet pops while the shape changes
            g = np.clip(sl / 4.0, 0, 1)
            rub = bp(rng.standard_normal(L), 180, 900) * g * (0.6 + 0.4 * np.sin(2 * np.pi * (9 + 6 * soft) * np.arange(L) / SR) ** 2)
            add(buf, rub, t0, 0.10 + 0.12 * soft, pan)
            ds = np.abs(np.gradient(stretch)) * F
            act = np.convolve(ds, np.ones(5) / 5, mode="same") * np.minimum(con * 10 + 0.15, 1.0)
            f = 0.0
            while f < n - 1:
                a = act[int(f)]
                if a > 0.25 and soft >= 0.5:
                    add(buf, squelch(rng.uniform(0.10, 0.22) + 0.15 * soft, soft), t0 + f / F, min(0.5, 0.10 + 0.12 * a) * (soft - 0.3), float(np.clip(comx[int(f)] / 3, -0.8, 0.8)))
                    f += rng.uniform(5, 9) / max(0.6, min(a, 2.0))
                else:
                    f += 1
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
