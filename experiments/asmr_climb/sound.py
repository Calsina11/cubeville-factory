"""Sound of the CLIMB loop, synthesised from what the simulation recorded (cache.npz / cache.json), and made to loop:
everything that still rings when the video ends is folded onto its start, and the music is six whole bars of "saltarin"
(160 BPM: 6 bars = 9 s), so picture, sound and music all close at the same sample.

    python experiments/asmr_climb/sound.py OUT.wav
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
    """Bars 1-4 and 7-8 of the first tune of "saltarin" (C C F G | F-G C): a six bar phrase that resolves into its own start."""
    src = os.path.join(HERE, "..", "music", "asmr_bg.mp3")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2).T.astype(np.float64)
    mono = np.abs(a).sum(0); t0 = int(np.argmax(mono > 0.02 * mono.max())) - int(0.006 * SR)       # first note of the intro, a hair early to keep attacks whole
    bar = int(round(BAR * SR)); A = t0 + 2 * bar; seg = np.concatenate([a[:, A:A + 4 * bar], a[:, A + 6 * bar:A + 8 * bar]], 1)
    assert seg.shape[1] == n, (seg.shape, n)
    k = int(0.004 * SR); w = np.linspace(0, 1, k)                 # 4 ms ramps at the two joins (inside and where the loop closes)
    for j in (0, 4 * bar): seg[:, j:j + k] *= w; seg[:, j - k:j or None] *= w[::-1] if j else 1
    seg[:, -k:] *= w[::-1]
    return seg


def main():
    global C_AUD
    out = sys.argv[1]; C = T.load_cache(); J = json.load(open(os.path.join(HERE, "cache.json"))); C_AUD = J["aud"]
    n = int(round(T.DURATION * SR)); n2 = 2 * n + SR; buf = np.zeros(n2)
    tightk = [min(1.0, max(0.0, (0.95 - h) / 0.83)) for h in T.HOLES]              # 1 for the tiny hole, 0.18 for the widest
    for k in range(T.NH):
        tight = tightk[k]
        st = up(C["a_stretch"][:, k], n2); touch = up(C["a_touch"][:, k], n2); hole = up(C["a_hole"][:, k], n2)
        on = smooth((touch > 0.01).astype(float), 0.02)
        rate = smooth(np.abs(np.gradient(st)) * SR, 0.03) * on                 # how fast the rubber is being pulled
        # rubber creak: a pitched rasp that climbs as the sheet tightens, loud while it moves and a murmur while it holds
        f = 95 * st ** 0.9 * (1 + 0.015 * np.sin(2 * np.pi * 5.3 * np.arange(n2) / SR)); ph = 2 * np.pi * np.cumsum(f) / SR
        saw = np.sin(ph + 1.6 * np.sin(ph * 2.01)) * 0.6 + 0.4 * np.sin(2.99 * ph)
        grit = bp(rng.standard_normal(n2), 700, 3600) * (0.5 + 0.5 * np.sign(np.sin(ph * 0.5)))
        amp = np.minimum(rate / 6.0, 1.0) ** 0.7 * (0.35 + 0.65 * tight) + 0.05 * on * np.clip(st - 1.5, 0, 3) * tight
        buf += lp(saw * 0.5 + grit * 0.55, 5200) * amp * 0.75
        # the edge of the hole rubbing round the ball as it opens
        dh = smooth(np.abs(np.gradient(hole)) * SR, 0.02) * on
        buf += bp(rng.standard_normal(n2), 1800, 7000) * np.minimum(dh / 2.0, 1.0) * 0.22
    last = {}
    def put(i, x):
        if 0 <= i < n2 - len(x): buf[i:i + len(x)] += x
    for kind, k, t, val in J["events"]:
        if t - last.get((kind, k), -1) < 0.08: continue                          # the contact flickers for a few ms: one sound
        last[(kind, k)] = t; tight = tightk[k]; i = int(t * SR); hard = min(val / 18.0, 1.0)
        if kind == "hit": put(i, thud(0.25 + 0.3 * tight))                         # the ball runs into a membrane from below
        elif kind == "land": put(i, thud(0.2 + 0.45 * hard))                       # it lands on one
        elif kind == "pop": put(i, pop(0.5 + 0.65 * tight, tight)); put(i + 600, boing(0.2 + 0.8 * tight, 150 - 60 * tight, 0.5 + 0.5 * tight))
        elif kind == "drop": put(i, boing(0.45, 120, 0.6))                         # the tiny one throws the ball back and snaps flat
        elif kind == "throw" and val > 10: put(i, boing(0.3 + 0.25 * tight, 170 - 50 * tight, 0.45))      # trampoline
    a = buf[:n] + buf[n:2 * n]; a[: SR] += buf[2 * n:]                         # fold the second loop (tails, the wobble of the tiny one) onto the first
    # the ball flying: a soft rush of air that follows its speed, periodic by construction
    v = np.abs(T.ball_v(np.arange(n) / SR)); v = v / 7.0
    roll = periodic_noise(n, 120, 700) * np.minimum(v, 1.6) ** 2 * 0.9 + periodic_noise(n, 900, 4200) * np.minimum(v, 1.6) ** 2 * 0.08
    db = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
    print("stems: rubber and pops %.1f dB (peak %.2f), rolling %.1f dB" % (db(a), np.abs(a).max(), db(roll)))
    a = a / np.abs(a).max() + roll / np.sqrt((roll ** 2).mean()) * ROLL
    a = a / np.abs(a).max(); a = np.tanh(a * 1.7) / np.tanh(1.7) * 0.75         # the pops are far louder than the rest: round them off
    st2 = np.stack([a, a])
    m = music(n) * 10 ** (MUSIC_DB / 20)
    mix = st2 + m; pk = np.abs(mix).max()
    if pk > 0.97: mix *= 0.97 / pk
    sf.write(out, mix.T.astype(np.float32), SR, subtype="PCM_16")
    print("sound %.3f s, peak %.2f, asmr rms %.1f dB, music rms %.1f dB" % (mix.shape[1] / SR, np.abs(mix).max(), 20 * np.log10(np.sqrt((st2 ** 2).mean())), 20 * np.log10(np.sqrt((m ** 2).mean()))))


if __name__ == "__main__":
    main()
