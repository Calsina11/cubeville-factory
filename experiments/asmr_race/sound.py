"""Sound for the BALL RACE video, synthesised from the hits the simulation recorded (cache.json): gold pegs ting, marble tocks,
the balls clack against each other, they rumble while they roll, and the cup rings when the winner lands.
Mixes the music bed itself ("saltarin", experiments/music/asmr_bg.mp3), quiet under the hits.

    python experiments/asmr_race/sound.py OUT.wav
"""
import os, sys, math, subprocess
import numpy as np
import soundfile as sf
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T
import sim as S

SR = 48000
rng = np.random.default_rng(11)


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


def ting(pitch=1.0, ring=1.0):
    """Gold peg or gold bar: a bright little bell."""
    j = rng.uniform(0.94, 1.06) * pitch; f = np.array([1870, 3050, 4720, 7100]) * j
    return modal(f, [1.0, 0.6, 0.4, 0.2], np.array([0.16, 0.11, 0.07, 0.04]) * ring, 0.7, click=0.7)


def tock(low=1.0):
    """Marble: short, dry, low."""
    L = int(SR * 0.25); t = np.arange(L) / SR; f0 = rng.uniform(250, 330) * low
    x = np.sin(2 * np.pi * f0 * t) * np.exp(-t / 0.02) + 0.5 * np.sin(2 * np.pi * f0 * 2.6 * t) * np.exp(-t / 0.009)
    return x + bp(rng.standard_normal(L), 900, 5000) * env(L, 0.004) * 0.8


def clack():
    """Two hard balls: a billiard click."""
    j = rng.uniform(0.95, 1.05); return modal(np.array([2900, 4300, 6100]) * j, [1.0, 0.7, 0.4], [0.03, 0.02, 0.012], 0.2, click=1.3)


def chime(t0, buf):
    """The winner lands in the gold cup: a rising three-note sparkle."""
    for i, f in enumerate((1318.5, 1661.2, 1975.5, 2637.0)):
        add(buf, modal([f, f * 2.01, f * 3.0], [1.0, 0.35, 0.15], [0.55, 0.3, 0.2], 1.6), t0 + 0.085 * i, 0.20)


def main(out):
    C = T.C; N = int((T.DURATION + 0.3) * SR); buf = np.zeros((2, N), np.float32); F = T.FPS
    buf += (lp(rng.standard_normal(N), 250) * 0.004).astype(np.float32)
    for e in C["events"]:
        s = min(1.0, e["j"] / 7.0) ** 0.7; pan = float(np.clip(e["x"] / 3.0, -0.8, 0.8)); k = e["kind"]; t = e["t"]
        if k == S.PEG: add(buf, ting(1.0 + 0.08 * e["ball"]), t, 0.55 * s, pan); add(buf, tock(1.4), t, 0.15 * s, pan)
        elif k == S.MARBLE: add(buf, tock(), t, 0.75 * s, pan)
        elif k == S.WHEEL: add(buf, tock(0.75), t, 0.85 * s, pan)
        elif k == S.ROCKER: add(buf, ting(0.55, 1.6), t, 0.40 * s, pan); add(buf, tock(0.9), t, 0.35 * s, pan)
        elif k == S.GOLD: add(buf, ting(0.42, 2.6), t, 0.75 * s, pan); add(buf, tock(0.7), t, 0.5 * s, pan)
        elif k == 9 and e["ball"] == 0: add(buf, clack(), t, 0.8 * s, pan)
    # rolling rumble of each ball at audio rate
    sl = np.array(C["slide"]); Pp = np.array(C["P"]); n = len(sl); tt = np.arange(int(n * SR / F)) / SR * F
    for b in range(2):
        g = np.clip(lp(np.clip(np.interp(tt, np.arange(n), sl[:, b]) / 7.0, 0, 1), 12), 0, 1) ** 1.2; L = len(tt)
        x = bp(rng.standard_normal(L), 140 + 40 * b, 900) * g * (1 + 0.4 * np.sin(2 * np.pi * (23 + 5 * b) * np.arange(L) / SR))
        add(buf, x, 0.0, 0.22, float(np.clip(Pp[:, b, 0].mean() / 3, -0.5, 0.5)))
    chime(C["land_frame"] / F, buf)
    rms = float(np.sqrt((buf ** 2).mean()))
    buf = np.tanh(buf * (0.105 / max(rms, 1e-6))) * 0.92
    mp3 = os.path.join(HERE, "..", "music", "asmr_bg.mp3")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    m = np.frombuffer(raw, np.float32).reshape(-1, 2).T
    m = np.tile(m, (1, N // m.shape[1] + 1))[:, :N] * 10 ** (-10 / 20)
    fi, fo = int(0.3 * SR), int(1.2 * SR); m[:, :fi] *= np.linspace(0, 1, fi); m[:, -fo:] *= np.linspace(1, 0, fo)
    buf = np.clip(buf + m, -0.97, 0.97)
    sf.write(out, buf.T, SR)
    print("wrote", out, round(N / SR, 2), "s")


if __name__ == "__main__":
    main(sys.argv[1])
