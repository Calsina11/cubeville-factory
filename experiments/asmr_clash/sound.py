"""ASMR sound for the SOFT CLASH video, synthesised from what the simulation recorded (cache.json): every hit between
the two balls and against the track, how hard it was, how the balls slide and how fast they deform.
Hard balls clack like billiard balls; the softer they get, the more they thud, squelch and pop. In slow motion the
sounds stretch and drop in pitch. The music bed (saltarin) is mixed here, quiet under the ASMR.

    python experiments/asmr_clash/sound.py OUT.wav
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


def bp(x, lo, hi, order=2): return signal.sosfilt(signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos"), x)
def lp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, btype="low", fs=SR, output="sos"), x)
def hp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, btype="high", fs=SR, output="sos"), x)
def env(n, tau): return np.exp(-np.arange(n) / (tau * SR))


def add(buf, x, t, gain=1.0):
    i = int(t * SR)
    if i >= buf.shape[1] or i < 0: return
    x = x[: buf.shape[1] - i]
    buf[:, i:i + len(x)] += x * gain


def slowed(x, rate):
    """Slow motion: the sound stretches and drops in pitch (not all the way, it must stay pleasant)."""
    k = rate ** 0.55
    if k > 0.97: return x
    n = int(len(x) / k); return np.interp(np.arange(n) * k, np.arange(len(x)), x)


def modal(freqs, amps, taus, dur, click=0.0):
    L = int(SR * dur); t = np.arange(L) / SR; x = np.zeros(L)
    for f, a, tau in zip(freqs, amps, taus):
        x += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
    if click: x += hp(rng.standard_normal(L), 2500) * env(L, 0.0018) * click
    x[:16] *= np.linspace(0, 1, 16)
    return x


def clack(soft, strength):
    """Two hard glossy balls: the dry, bright click of billiard balls; shorter and duller as they soften."""
    k = (1 - soft) ** 1.8; j = rng.uniform(0.97, 1.03)
    f = np.array([1850, 2960, 4420, 6900, 9800]) * j
    x = modal(f, [1.0, 0.9, 0.6, 0.35, 0.2], np.array([0.020, 0.014, 0.009, 0.006, 0.004]) * (0.4 + 0.6 * k), 0.25, click=1.4)
    L = len(x); t = np.arange(L) / SR
    x += 0.8 * np.sin(2 * np.pi * 240 * t) * np.exp(-t / 0.012)          # the body of the knock
    return x * k * strength


def tock(strength, soft):
    """The track answering a landing ball: short, dry, low."""
    L = int(SR * 0.25); t = np.arange(L) / SR; f0 = rng.uniform(190, 240)
    x = np.sin(2 * np.pi * f0 * t) * np.exp(-t / 0.022) + 0.5 * np.sin(2 * np.pi * f0 * 2.6 * t) * np.exp(-t / 0.009)
    x += bp(rng.standard_normal(L), 700, 4000) * env(L, 0.004) * 0.6 * (1 - 0.7 * soft)
    return x * strength


def bop(soft, strength):
    """Soft bodies meeting: round, low, with a little air."""
    L = int(SR * 0.6); t = np.arange(L) / SR; f0 = 140 - 70 * soft
    x = np.sin(2 * np.pi * f0 * t * (1 - 0.35 * np.minimum(t * 6, 1))) * np.exp(-t / (0.06 + 0.08 * soft))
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


def onsets(imp, thr, gap=3):
    out = []; last = -10
    for f in range(len(imp)):
        if imp[f] < thr: continue
        prev = imp[max(0, f - 4):f].max() if f else 0.0
        if imp[f] < prev * 1.25 or f - last < gap: continue
        last = f; out.append(f)
    return out


def main(out):
    N = int((T.DURATION + 0.3) * SR); buf = np.zeros((2, N), np.float32); F = T.FPS
    buf += (lp(rng.standard_normal(N), 250) * 0.004).astype(np.float32)
    for r in T.ROUNDS:
        st = r["stats"]; soft = r["soft"]; t0 = r["start"] / F; n = len(st["imp_ball"])
        ib = np.array(st["imp_ball"]); it = np.array(st["imp_track"]); slide = np.array(st["slide"]); ct = np.array(st["con_track"]); cb = np.array(st["con_ball"])
        stretch = np.array(st["stretch"]); rate = np.array(st["rate"]); comz = np.array(st["comz"])
        # round marker: a tiny glass tick when the label changes
        L = int(SR * 0.09); t_ = np.arange(L) / SR
        add(buf, np.sin(2 * np.pi * 1760 * t_) * np.exp(-t_ / 0.02) + 0.5 * np.sin(2 * np.pi * 2637 * t_) * np.exp(-t_ / 0.015), t0 + 0.02, 0.10)
        # air: the balls rushing in before the first hit
        fi = int(r["impact"] * F); L = int(SR * (fi / F + 0.05))
        if L > 2000:
            u = np.linspace(0, 1, L); add(buf, bp(rng.standard_normal(L), 300, 1800) * u ** 2.5 * np.minimum(1, (1 - u) * 30), t0, 0.05)
        # ball against ball
        for f in onsets(ib, 1.0):
            s = min(1.0, ib[f] / 16.0) ** 0.7; t = t0 + f / F; rt = float(rate[f])
            add(buf, slowed(clack(soft, s), rt), t, 0.95)
            if soft > 0.1: add(buf, slowed(bop(soft, s), rt), t, 0.45 + 0.75 * soft)
            if soft >= 0.5: add(buf, slowed(squelch(0.22 + 0.45 * soft * s, soft), rt), t + 0.01, (0.16 + 0.6 * (soft - 0.5)) * (0.5 + s))
        # ball landing on the track
        for f in onsets(it, 2.0):
            s = min(1.0, it[f] / 14.0) ** 0.8; t = t0 + f / F; rt = float(rate[f])
            add(buf, slowed(tock(s, soft), rt), t, 0.5 * (1 - 0.5 * soft))
            if soft > 0.1: add(buf, slowed(bop(soft, s), rt), t, 0.25 + 0.4 * soft)
        # continuous layers at audio rate
        L = n * SR // F; tt = np.arange(L) / SR * F
        sl = np.interp(tt, np.arange(n), slide * np.minimum(ct * 12, 1.0) * rate)
        if soft < 0.4:      # hard ball rolling over the polished track: smooth low rumble with a glassy edge
            g = np.clip(sl / 18.0, 0, 1) ** 1.2
            x = bp(rng.standard_normal(L), 90, 420) * g * 1.6 + bp(rng.standard_normal(L), 2500, 7000) * g * 0.25
            add(buf, x * (1 - 2 * soft), t0, 0.16)
        if soft >= 0.25:    # soft skin dragging and wet pops while the shape changes
            g = np.clip(sl / 6.0, 0, 1)
            rub = bp(rng.standard_normal(L), 180, 900) * g * (0.6 + 0.4 * np.sin(2 * np.pi * (9 + 6 * soft) * np.arange(L) / SR) ** 2)
            add(buf, rub, t0, 0.08 + 0.10 * soft)
            ds = np.abs(np.gradient(stretch)) * F
            act = np.convolve(ds, np.ones(5) / 5, mode="same") * np.minimum((ct + cb) * 10 + 0.15, 1.0)
            f = 0.0
            while f < n - 1:
                a = act[int(f)]
                if a > 0.25 and soft >= 0.5:
                    add(buf, slowed(squelch(rng.uniform(0.10, 0.22) + 0.15 * soft, soft), float(rate[int(f)])), t0 + f / F, min(0.5, 0.10 + 0.12 * a) * (soft - 0.3))
                    f += rng.uniform(5, 9) / max(0.6, min(a, 2.0))
                else:
                    f += 1
    rms = float(np.sqrt((buf ** 2).mean()))
    buf = np.tanh(buf * (0.115 / max(rms, 1e-6))) * 0.92          # same loudness as the other ASMR videos, soft-clipped peaks
    if T.MUSIC:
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
