"""ASMR sound for the CLOTH video, synthesised from what the bake recorded (stats_<level>.json):
the sheet coming down through the air, how it lands on the gold ball (a hard board knocks and makes the ball ring;
a fine cloth lands with a soft whump) and the rustle while it keeps moving. The music bed (saltarin) is mixed here.

    python experiments/asmr_cloth/sound.py OUT.wav
"""
import os, sys, math, json, subprocess
import numpy as np
import soundfile as sf
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

SR = 48000
rng = np.random.default_rng(11)
MUSIC = os.environ.get("CLOTH_MUSIC", "1") != "0"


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


def ting(strength):
    """The gold ball ringing under something hard."""
    L = int(SR * 1.4); t = np.arange(L) / SR; j = rng.uniform(0.98, 1.02); x = np.zeros(L)
    for f, a, tau in [(1180, 1.0, 0.55), (2630, 0.55, 0.35), (4310, 0.3, 0.2), (6480, 0.15, 0.12)]:
        x += a * np.sin(2 * np.pi * f * j * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
    x[:24] *= np.linspace(0, 1, 24)
    return x * strength


def knock(strength, f0=420):
    """A stiff panel landing: short woody knock."""
    L = int(SR * 0.25); t = np.arange(L) / SR; f0 *= rng.uniform(0.9, 1.1)
    x = np.sin(2 * np.pi * f0 * t) * np.exp(-t / 0.02) + 0.5 * np.sin(2 * np.pi * f0 * 2.3 * t) * np.exp(-t / 0.01)
    x += bp(rng.standard_normal(L), 1200, 6000) * env(L, 0.004) * 0.7
    x[:16] *= np.linspace(0, 1, 16)
    return x * strength


def whump(strength):
    """Fine cloth landing: soft, low, airy."""
    L = int(SR * 0.6); t = np.arange(L) / SR
    x = np.sin(2 * np.pi * 95 * t * (1 - 0.3 * np.minimum(t * 5, 1))) * np.exp(-t / 0.07)
    x += lp(rng.standard_normal(L), 1500) * np.exp(-t / 0.06) * 0.9
    x[:96] *= np.linspace(0, 1, 96)
    return x * strength


def main(out):
    N = int((T.DURATION + 0.05) * SR); buf = np.zeros((2, N), np.float32); F = T.FPS; nl = len(T.LEVELS)
    buf += (lp(rng.standard_normal(N), 250) * 0.004).astype(np.float32)
    for i, r in enumerate(T.ROUNDS):
        st = json.load(open(os.path.join(HERE, f"stats_{i}.json"))); t0 = r["start"] / F; n = r["frames"]
        soft = i / (nl - 1); sp = np.array(st["speed"] + [st["speed"][-1]])[:n]; touch = st["touch"]
        L = int(SR * 0.09); t_ = np.arange(L) / SR      # tiny glass tick when the label changes
        add(buf, np.sin(2 * np.pi * 1760 * t_) * np.exp(-t_ / 0.02) + 0.5 * np.sin(2 * np.pi * 2637 * t_) * np.exp(-t_ / 0.015), t0 + 0.02, 0.10)
        # landing
        add(buf, ting(1.0), t0 + touch / F, 0.55 * (1 - soft) ** 1.5)
        add(buf, knock(1.0, 420 + 500 * soft), t0 + touch / F, 0.9 * (1 - soft) ** 1.2)
        add(buf, whump(1.0), t0 + touch / F, 0.25 + 0.75 * soft)
        # movement at audio rate: air before it lands, then cloth on gold and cloth on cloth
        LL = n * SR // F; tt = np.arange(LL) / SR * F; s = np.interp(tt, np.arange(n), sp); after = (tt > touch).astype(float)
        air = bp(rng.standard_normal(LL), 250, 1800) * np.clip(s / 5.0, 0, 1) ** 1.5 * (1 - after)
        add(buf, air, t0, 0.20)
        g = np.clip(s / 2.5, 0, 1) ** 1.2 * lp(after, 30)
        rustle = bp(rng.standard_normal(LL), 1800 + 1500 * soft, 9000) * g * (0.55 + 0.45 * lp(rng.standard_normal(LL), 25) * 8).clip(0, 1.5)
        add(buf, rustle, t0, 0.10 + 0.30 * soft)
        if soft < 0.7:              # stiff panels clack against each other and the ball while they settle
            acc = np.abs(np.gradient(sp)) * F; last = -99
            for k in range(touch + 4, n - 1):
                if acc[k] > 6 and acc[k] >= acc[k - 1] and acc[k] >= acc[k + 1] and k - last > 5:
                    last = k; a = min(1.0, acc[k] / 40) ** 0.7
                    add(buf, knock(a, 520 + 600 * soft), t0 + k / F, 0.5 * (1 - soft), rng.uniform(-0.4, 0.4)); add(buf, ting(a), t0 + k / F, 0.12 * (1 - soft))
    rms = float(np.sqrt((buf ** 2).mean()))
    buf = np.tanh(buf * (0.115 / max(rms, 1e-6))) * 0.92          # same loudness as the other ASMR videos, soft-clipped peaks
    if MUSIC:            # music bed (saltarin) under the ASMR, quiet but audible (owner, 17-dic)
        mp3 = os.path.join(HERE, "..", "music", "asmr_bg.mp3")
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
        m = np.frombuffer(raw, np.float32).reshape(-1, 2).T
        m = np.tile(m, (1, N // m.shape[1] + 1))[:, :N] * 10 ** (-11 / 20)
        fi, fo = int(0.3 * SR), int(0.5 * SR); m[:, :fi] *= np.linspace(0, 1, fi); m[:, -fo:] *= np.linspace(1, 0, fo)
        buf = np.clip(buf + m, -0.97, 0.97)
    sf.write(out, buf.T, SR)
    print("wrote", out, round(N / SR, 2), "s")


if __name__ == "__main__":
    main(sys.argv[1])
