"""ASMR sound for the LAYERS video, synthesised from what the simulation recorded (cache.json):
the ball landing on the rubber, the rubber creaking as it stretches, every snap of the tear (lower and longer in slow
motion), the gold ball on the marble floor, and the drum-like bounces on the thick stacks.
The music bed (saltarin) is mixed here, quiet under the ASMR.

    python experiments/asmr_layers/sound.py OUT.wav
"""
import os, sys, math, subprocess
import numpy as np
import soundfile as sf
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

SR = 48000
rng = np.random.default_rng(11)
MUSIC = os.environ.get("LAYERS_MUSIC", "1") != "0"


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


def tick(slow=1.0):
    """One strand of rubber letting go: a tiny dry click. slow < 1 = slow motion: lower and longer."""
    L = int(SR * 0.02 / slow); f = rng.uniform(2200, 5200) * (0.45 + 0.55 * slow)
    x = bp(rng.standard_normal(L + 256), f * 0.6, min(f * 1.6, 20000))[256:] * env(L, 0.0022 / slow)
    return x


def crack(strength, slow=1.0):
    """The sheet ripping open: whip crack + rubbery slap."""
    L = int(SR * 0.35 / slow); t = np.arange(L) / SR
    x = hp(rng.standard_normal(L), 1800 * (0.5 + 0.5 * slow)) * env(L, 0.012 / slow)
    x += bp(rng.standard_normal(L), 300, 1400) * env(L, 0.05 / slow) * 0.9
    f0 = 210 * (0.6 + 0.4 * slow); x += np.sin(2 * np.pi * f0 * t * (1 - 0.3 * np.minimum(t * 8 * slow, 1))) * np.exp(-t * slow / 0.05) * 0.8
    x[:32] *= np.linspace(0, 1, 32)
    return x * strength


def bop(strength, f0=120, tau=0.07):
    """The ball landing on rubber: round and low."""
    L = int(SR * 0.6); t = np.arange(L) / SR
    x = np.sin(2 * np.pi * f0 * t * (1 - 0.3 * np.minimum(t * 6, 1))) * np.exp(-t / tau)
    x += lp(rng.standard_normal(L), 600) * env(L, 0.025) * 0.6
    x[:48] *= np.linspace(0, 1, 48)
    return x * strength


def drum(strength, f0, tau):
    """A thick stack answering like a big soft drum."""
    L = int(SR * 1.2); t = np.arange(L) / SR
    x = sum(a * np.sin(2 * np.pi * f0 * m * t * (1 - 0.12 * np.exp(-t / 0.05))) * np.exp(-t / (tau / m)) for m, a in [(1, 1.0), (1.59, 0.5), (2.14, 0.3), (2.65, 0.15)])
    x += lp(rng.standard_normal(L), 900) * env(L, 0.02) * 0.7
    x[:48] *= np.linspace(0, 1, 48)
    return x * strength


def floor_hit(strength):
    """Heavy gold ball on polished marble: dry knock, a short metallic ring and the weight underneath."""
    L = int(SR * 0.9); t = np.arange(L) / SR; j = rng.uniform(0.97, 1.03)
    x = np.sin(2 * np.pi * 290 * j * t) * np.exp(-t / 0.02) + 0.5 * np.sin(2 * np.pi * 760 * j * t) * np.exp(-t / 0.01)
    for f, a, tau in [(1740, 0.5, 0.16), (2950, 0.35, 0.11), (4620, 0.22, 0.07), (7100, 0.12, 0.04)]:
        x += a * np.sin(2 * np.pi * f * j * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
    x += np.sin(2 * np.pi * 62 * t) * np.exp(-t / 0.09) * 1.2
    x += bp(rng.standard_normal(L), 900, 6000) * env(L, 0.004) * 0.9
    x[:24] *= np.linspace(0, 1, 24)
    return x * strength


def main(out):
    N = int((T.DURATION + 0.05) * SR); buf = np.zeros((2, N), np.float32); F = T.FPS
    buf += (lp(rng.standard_normal(N), 250) * 0.004).astype(np.float32)
    for r in T.ROUNDS:
        st = r["stats"]; t0 = r["start"] / F; n = r["frames"]; nl = r["n"]
        z = np.array(st["z"]); vz = np.array(st["vz"]); snaps = np.array(st["snaps"]); spd = np.array(st["speed"]); strain = np.array(st["strain"])
        # round marker: a tiny glass tick when the label changes
        L = int(SR * 0.09); t_ = np.arange(L) / SR
        add(buf, np.sin(2 * np.pi * 1760 * t_) * np.exp(-t_ / 0.02) + 0.5 * np.sin(2 * np.pi * 2637 * t_) * np.exp(-t_ / 0.015), t0 + 0.02, 0.10)
        # landings on the layers: every time the ball comes down onto them
        thick = nl >= 1000; on = z < 0.34; land = [k for k in range(1, n) if on[k] and not on[k - 1] and vz[k] < -0.8]
        for k in land:
            s = min(1.0, abs(vz[k]) / 7.5) ** 0.9
            if nl >= 1000000: add(buf, drum(s, 58, 0.55), t0 + k / F, 1.0); add(buf, floor_hit(s * 0.25), t0 + k / F, 0.5)
            elif thick: add(buf, drum(s, 82, 0.35), t0 + k / F, 0.8)
            else: add(buf, bop(s, 150 - 12 * math.log2(nl + 1)), t0 + k / F, 0.55 + 0.05 * math.log2(nl + 1))
        # rubber creaking while it stretches (audio rate)
        L = n * SR // F; tt = np.arange(L) / SR * F
        ds = np.clip(np.gradient(strain) * F / np.maximum(spd, 0.2), 0, None); g = np.interp(tt, np.arange(n), np.clip(ds / 4.0, 0, 1) * (z < 0.4))
        pitch = np.interp(tt, np.arange(n), (240 + 520 * np.clip(strain, 0, 1.6)) * (0.55 + 0.45 * spd))
        ph = 2 * np.pi * np.cumsum(pitch * (1 + 0.03 * lp(rng.standard_normal(L), 40) * 10)) / SR
        grain = (np.sin(2 * np.pi * np.cumsum(np.interp(tt, np.arange(n), 38 + 60 * np.clip(strain, 0, 1.6))) / SR) > 0.2).astype(float)      # stick-slip
        creak = (signal.sawtooth(ph) * 0.5 + bp(rng.standard_normal(L), 700, 3200) * 0.6) * g * (0.35 + 0.65 * lp(grain, 400))
        if not thick: add(buf, bp(creak, 250, 5000), t0, 0.22)
        # the tear: ticks for every snapped strand, a crack when it bursts
        if snaps.sum() > 0:
            big = int(np.argmax(snaps)); first = int(np.argmax(snaps > 0)); done = False
            for k in np.nonzero(snaps)[0]:
                s = float(spd[k]); m = int(min(14, 1 + math.sqrt(snaps[k])))
                for _ in range(m): add(buf, tick(max(s, 0.3)), t0 + (k + rng.uniform(0, 1)) / F, rng.uniform(0.10, 0.28), rng.uniform(-0.5, 0.5))
                if not done and (snaps[k] >= 0.25 * snaps[big] or k == big):
                    done = True; add(buf, crack(1.0, max(s, 0.35)), t0 + k / F, 0.5 + 0.06 * math.log2(nl + 1))
        # the ball on the marble floor (first landing and the small bounces after it)
        if st["floor_frame"] >= 0:
            fl = z < z.min() + 0.004; hits = [k for k in range(1, n) if fl[k] and not fl[k - 1]]
            for j, k in enumerate(hits[:4]):
                s = min(1.0, abs(vz[k - 1]) / 9.0) if j else min(1.0, st["floor_v"] / 11.0)
                if s > 0.04: add(buf, floor_hit(s ** 0.8), t0 + k / F, 0.85)
        # the million layers send it back up: air
        if nl >= 1000000 and land:
            k = land[0]; L2 = int(SR * 0.7); u = np.arange(L2) / L2
            add(buf, bp(rng.standard_normal(L2), 300, 2400) * np.sin(np.pi * u) ** 2 * (0.4 + 0.6 * u), t0 + k / F + 0.08, 0.16)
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
