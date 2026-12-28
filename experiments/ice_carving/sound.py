"""Procedural ASMR track of the ice-carving short: chisel shoves on ice, chips tinkling, cold air, a soft swell on the reveal.

    python experiments/ice_carving/sound.py OUT.wav
"""
import os, sys, wave
import numpy as np
from scipy.signal import butter, sosfilt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timeline as T
SR = 44100


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], btype='band', fs=SR, output='sos'), x)


def make(path):
    r = np.random.default_rng(4)
    n = int(T.DUR * SR); t = np.arange(n) / SR
    ctl = np.arange(0, T.DUR, 0.004)
    st = [T.stroke(x) for x in ctl]
    speed = np.interp(t, ctl, [s[5] if s[4] is None else 0.0 for s in st]); speed = np.clip(speed / 3.0, 0, 1)
    shot = np.interp(t, ctl, [dict(scales=0, fin=1, eye=2, reveal=3)[s[0]] for s in st]).round()
    noise = r.normal(size=n)
    grain = (r.random(n) < 0.02) * r.normal(size=n) * 6
    crisp = bp(noise, 2500, 9000) * 0.5 + bp(grain, 3000, 12000) * 0.5
    body = bp(noise, 700, 1600) * 0.35
    ring = bp(noise, 1700, 2300, 3) * 0.5                       # thin sheet singing: the fin
    out = (crisp + body * np.where(shot == 1, 0.5, 1.0) + ring * (shot == 1)) * speed ** 0.8 * 0.5
    # bite at the start of every shove, tinkles after it
    prev = 0.0
    for i in range(0, n, 64):
        v = speed[i]
        if v > 0.12 and prev <= 0.12 and i + 4000 < n:
            e = np.exp(-np.arange(4000) / 260.0)
            out[i:i + 4000] += bp(r.normal(size=4000), 1200, 5000) * e * 0.5
            for _ in range(5):
                j = i + int(r.uniform(0.06, 0.6) * SR); L = int(SR * 0.06)
                if j + L >= n: continue
                tt = np.arange(L) / SR
                out[j:j + L] += np.sin(2 * np.pi * r.uniform(3500, 9500) * tt) * np.exp(-tt * r.uniform(90, 220)) * r.uniform(0.02, 0.08)
        prev = v
    out += bp(noise, 80, 500) * 0.012                           # outdoor air
    t0 = T.SHOTS[-1][1]                                         # reveal: wind swell
    sw = np.clip((t - t0 - 0.4) / 2.5, 0, 1) * np.clip((T.DUR - t) / 1.5, 0, 1)
    out += bp(r.normal(size=n), 200, 900) * 0.05 * sw
    out = np.tanh(out * 1.6) * 0.8
    out *= np.minimum(1, np.minimum(t / 0.03, (T.DUR - t) / 0.3))
    w = wave.open(path, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((out * 32000).astype('<i2').tobytes()); w.close()


if __name__ == '__main__':
    make(sys.argv[1])
