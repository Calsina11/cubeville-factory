"""Sound of the POWER video (from the sound of the HOOPS loop; not a loop here: the music runs from its start and fades out).

Old notes: sound of the HOOPS loop, synthesised from what the simulation recorded (cache.npz / cache.json), and made to loop:
everything that still rings when the video ends is folded onto its start, and the music is six whole bars of "saltarin"
(160 BPM: 6 bars = 9 s), so picture, sound and music all close at the same sample.

    python experiments/asmr_hoops/sound.py OUT.wav
"""
import os, sys, math, json, subprocess
import numpy as np
import soundfile as sf
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

SR = 48000
MUSIC_DB = -11.0            # same level as the other ASMR videos: quiet but clearly there
BAR = 4 * 60 / 160.0
ROLL = 0.035               # level of the rolling rumble against the loudest pop
rng = np.random.default_rng(11)


def bp(x, lo, hi, order=2): return signal.sosfilt(signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos"), x)
def lp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, btype="low", fs=SR, output="sos"), x)
def hp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, btype="high", fs=SR, output="sos"), x)
def smooth(x, sec): n = max(1, int(sec * SR)); return np.convolve(x, np.ones(n) / n, "same")


def up(track, n):
    """A 600 Hz track of the simulation at audio rate."""
    return np.interp(np.arange(n) / SR, np.arange(len(track)) / C_AUD, track)


def periodic_noise(n, lo, hi):
    """Noise that repeats exactly every n samples (shaped in the frequency domain): no click where the loop closes."""
    S_ = np.fft.rfft(rng.standard_normal(n)); f = np.fft.rfftfreq(n, 1 / SR)
    S_ *= 1 / (1 + (lo / np.maximum(f, 1e-6)) ** 4) / (1 + (f / hi) ** 4); return np.fft.irfft(S_, n)


def pop(strength, low):
    """The hole lets go of the ball: a round, rubbery pop, deeper and bigger for the tight ones."""
    L = int(SR * 0.22); t = np.arange(L) / SR; f = (520 - 300 * low) * (1 + 1.4 * np.exp(-t / 0.02))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (0.03 + 0.05 * low)) + bp(rng.standard_normal(L), 900, 5000) * np.exp(-t / 0.006) * (0.5 + 0.8 * low)
    x[:24] *= np.linspace(0, 1, 24); return x * strength


def boing(strength, f0, dur=0.9):
    """The membrane snaps back flat and wobbles."""
    L = int(SR * dur); t = np.arange(L) / SR; f = f0 * (1 + 0.5 * np.exp(-t / 0.05)) * (1 + 0.04 * np.sin(2 * np.pi * 9 * t))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.2) * (0.6 + 0.4 * np.cos(2 * np.pi * 13 * t))
    x += 0.5 * lp(rng.standard_normal(L), 500) * np.exp(-t / 0.03); x[:48] *= np.linspace(0, 1, 48); return x * strength


def thud(strength):
    L = int(SR * 0.12); t = np.arange(L) / SR
    x = np.sin(2 * np.pi * 150 * t * (1 + 0.5 * np.exp(-t / 0.02))) * np.exp(-t / 0.03) + lp(rng.standard_normal(L), 900) * np.exp(-t / 0.012) * 0.6
    x[:24] *= np.linspace(0, 1, 24); return x * strength


def music(n):
    """"saltarin" from its first note, faded out at the end."""
    src = os.path.join(HERE, "..", "music", "asmr_bg.mp3")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-stream_loop", "2", "-i", src, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2).T.astype(np.float64)
    mono = np.abs(a).sum(0); t0 = max(0, int(np.argmax(mono > 0.02 * mono.max())) - int(0.006 * SR)); seg = a[:, t0:t0 + n].copy()
    k = int(1.2 * SR); seg[:, -k:] *= np.linspace(1, 0, k); return seg


def clack(strength):
    """The gold head of the piston hits the marble ball."""
    L = int(SR * 0.16); t = np.arange(L) / SR
    x = (np.sin(2 * np.pi * 1900 * t) * 0.5 + np.sin(2 * np.pi * 3100 * t) * 0.3) * np.exp(-t / 0.012) + np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.035) * 0.9
    x += bp(rng.standard_normal(L), 1500, 8000) * np.exp(-t / 0.004) * 0.8; x[:12] *= np.linspace(0, 1, 12); return x * strength


def main():
    global C_AUD
    out = sys.argv[1]; C = T.load_cache(); J = json.load(open(os.path.join(HERE, "cache.json"))); C_AUD = J["aud"]
    n = T.FRAMES * SR // T.FPS; buf = np.zeros(n + 2 * SR); roll = np.zeros(n)
    for k, R in enumerate(T.ROUNDS):
        o = R.start * SR // T.FPS; m = R.frames * SR // T.FPS; power = (k + 1) / T.NR; tight = 0.9
        st = up(C["a_stretch"][:, k], m); touch = up(C["a_touch"][:, k], m); hole = up(C["a_hole"][:, k], m)
        on = smooth((touch > 0.01).astype(float), 0.02)
        rate = smooth(np.abs(np.gradient(st)) * SR, 0.03) * on
        f = 95 * st ** 0.9 * (1 + 0.015 * np.sin(2 * np.pi * 5.3 * np.arange(m) / SR)); ph = 2 * np.pi * np.cumsum(f) / SR
        saw = np.sin(ph + 1.6 * np.sin(ph * 2.01)) * 0.6 + 0.4 * np.sin(2.99 * ph)
        grit = bp(rng.standard_normal(m), 700, 3600) * (0.5 + 0.5 * np.sign(np.sin(ph * 0.5)))
        amp = np.minimum(rate / 6.0, 1.0) ** 0.7 * (0.35 + 0.65 * tight) + 0.05 * on * np.clip(st - 1.5, 0, 3) * tight
        buf[o:o + m] += lp(saw * 0.5 + grit * 0.55, 5200) * amp * 0.75
        dh = smooth(np.abs(np.gradient(hole)) * SR, 0.02) * on
        buf[o:o + m] += bp(rng.standard_normal(m), 1800, 7000) * np.minimum(dh / 2.0, 1.0) * 0.22
        i0 = o + int(R.lv["tw"] * SR); x = clack(0.35 + 0.65 * power); buf[i0:i0 + len(x)] += x
        i0 = o + int(J["touch"][k] * SR); x = thud(0.3 + 0.5 * power); buf[i0:i0 + len(x)] += x
        i1 = o + int(J["left"][k] * SR)
        if J["through"][k]:
            x = pop(1.25, tight); buf[i1:i1 + len(x)] += x
            x = boing(1.0, 90, 1.0); buf[i1 + 600:i1 + 600 + len(x)] += x
        else:
            x = boing(0.25 + 0.6 * power, 170 - 60 * power, 0.5 + 0.4 * power); buf[i1:i1 + len(x)] += x
            i2 = o + int((R.frames / T.FPS - T.REST - 0.12) * SR); x = clack(0.10 + 0.08 * power); buf[i2:i2 + len(x)] += x      # it rolls back against the piston
        v = np.abs(R.x(np.arange(m) / SR, 1)) / 6.0; roll[o:o + m] = np.minimum(v, 1.8)
    a = buf[:n]
    roll = smooth(roll, 0.01); rn = periodic_noise(n, 35, 260) * (0.03 + 0.97 * roll) * 0.9 + periodic_noise(n, 900, 4200) * roll ** 2 * 0.05
    db = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
    print("stems: rubber and pops %.1f dB (peak %.2f), rolling %.1f dB" % (db(a), np.abs(a).max(), db(rn)))
    a = a / np.abs(a).max() + rn / np.sqrt((rn ** 2).mean()) * ROLL
    a = a / np.abs(a).max(); a = np.tanh(a * 1.7) / np.tanh(1.7) * 0.75
    st2 = np.stack([a, a])
    mu = music(n) * 10 ** (MUSIC_DB / 20)
    mix = st2 + mu; pk = np.abs(mix).max()
    if pk > 0.97: mix *= 0.97 / pk
    sf.write(out, mix.T.astype(np.float32), SR, subtype="PCM_16")
    print("sound %.3f s, peak %.2f, asmr rms %.1f dB, music rms %.1f dB" % (mix.shape[1] / SR, np.abs(mix).max(), db(st2), db(mu)))


if __name__ == "__main__":
    main()
