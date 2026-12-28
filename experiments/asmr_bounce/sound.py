"""ASMR sound for the BOUNCY BALL MACHINE video, synthesised from what the simulation recorded (cache.json): every bounce, how hard
it was and what it hit. The bouncier the ball, the higher and longer its rubber "boing"; the dead ball only thuds.
Marble answers with a dry tock, the gold cup with a bright ring. The music bed goes underneath.

    python experiments/asmr_bounce/sound.py OUT.wav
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




def boing(b, strength, rate=1.0):
    """Rubber ball voice: a round note that drops a little, higher and longer the bouncier the ball. rate < 1 = slow motion: lower, longer."""
    dur = (0.10 + 0.30 * b) / rate; L = int(SR * dur); t = np.arange(L) / SR; j = rng.uniform(0.97, 1.03)
    f0 = (150 + 330 * b) * j * (0.8 + 0.2 * rate) * (0.85 + 0.3 * strength)
    f = f0 * (1 + 0.55 * np.exp(-t / (0.018 / rate))) * (1 - 0.10 * np.minimum(t / dur, 1))
    ph = 2 * np.pi * np.cumsum(f) / SR; tau = (0.03 + 0.085 * b) / rate
    x = (np.sin(ph) + 0.35 * np.sin(2 * ph) * np.exp(-t / (tau * 0.5)) + 0.12 * np.sin(3 * ph) * np.exp(-t / (tau * 0.3))) * np.exp(-t / tau)
    x += lp(rng.standard_normal(L), 900) * env(L, 0.006) * 0.5
    x[:32] *= np.linspace(0, 1, 32); return x * strength


def chime():
    """It stayed in the cup: a small gold chord."""
    L = int(SR * 1.6); t = np.arange(L) / SR; x = np.zeros(L)
    for k, f in enumerate((1318.5, 1661.2, 1975.5, 2637.0)):
        d = int(0.055 * k * SR); tt = t[: L - d]; x[d:] += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt / 0.08)) * np.exp(-tt / 0.42) * 0.5
    return x


def main(out):
    N = int((T.DURATION + 0.3) * SR); buf = np.zeros((2, N), np.float32); F = T.FPS
    buf += (lp(rng.standard_normal(N), 250) * 0.004).astype(np.float32)
    purr = bp(rng.standard_normal(N), 70, 300) * (1 + 0.5 * np.sin(2 * np.pi * 14 * np.arange(N) / SR)) * 0.012      # the rollers never stop
    buf += purr.astype(np.float32)
    for i, r in enumerate(T.ROUNDS):
        st = r["stats"]; b = r["b"]; t0 = r["start"] / F; n = r["frames"]; rate = np.array(st["rate"]); xs = np.array(st["x"])
        L = int(SR * 0.09); t_ = np.arange(L) / SR
        add(buf, np.sin(2 * np.pi * 1760 * t_) * np.exp(-t_ / 0.02) + 0.5 * np.sin(2 * np.pi * 2637 * t_) * np.exp(-t_ / 0.015), t0 + 0.02, 0.10)
        for h in st["hits"]:
            k = min(n - 1, int(h["f"])); s = min(1.0, h["v"] / 12.0) ** 0.7; t = t0 + h["f"] / F; pan = float(np.clip(h["x"] / 3.0, -0.8, 0.8)); rt = float(rate[k])
            if h["v"] < 0.9: continue
            if h["on"] in ("cup", "cupfloor"):
                add(buf, clink(0.15, s), t, 0.75, pan)
            elif h["on"] == "roller":
                add(buf, tock(s, 0.0), t, 0.5, pan); add(buf, clink(0.55, s), t, 0.30, pan)
            else:
                add(buf, tock(s, 0.2 + 0.5 * b), t, 0.55 - 0.2 * b, pan)
            if b < 0.1: add(buf, bop(0.7, s), t, 0.9, pan)
            else:
                add(buf, boing(b, s, rt), t, 0.55 + 0.25 * b, pan); add(buf, bop(0.3, s), t, 0.35 * (1 - b), pan)
        tt = np.arange(n * SR // F) / SR * F; sl = np.interp(tt, np.arange(n), np.array(st["slide"])); g = np.clip(sl / 5.0, 0, 1) ** 1.2
        add(buf, bp(rng.standard_normal(len(tt)), 250, 1400) * g * (0.6 + 0.4 * np.sin(2 * np.pi * 11 * np.arange(len(tt)) / SR) ** 2), t0, 0.10, float(np.clip(xs.mean() / 3, -0.5, 0.5)))
        if r.get("where") == "cup": add(buf, chime(), t0 + n / F - 1.25, 0.16)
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
