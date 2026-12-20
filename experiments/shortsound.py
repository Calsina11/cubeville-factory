"""Shared sound helpers for the 20-25 s Shorts: small synth effects, the narrator's recorded lines, and the channel's
theme ("Saltarín") clearly audible under everything, ducked under the voice and wherever the short asks for silence."""
import os, sys, math, subprocess, tempfile, importlib.util
import numpy as np
import soundfile as sf
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


ML = _load("melons_sound", os.path.join(HERE, "asmr_melons", "sound.py"))      # explosion, guns, clicks
GN = ML.GN; S = ML.S; SR = S.SR; rng = np.random.default_rng(5)
add, thud, whoosh, click, explosion, shot = S.add, S.thud, S.whoosh, GN.click, ML.explosion, GN.shot


def tone(f, dur, tau=0.12, f2=None, harm=0.0):
    L = int(SR * dur); t = np.arange(L) / SR; fr = f if f2 is None else f + (f2 - f) * t / dur
    ph = 2 * np.pi * np.cumsum(fr if f2 is not None else np.full(L, f)) / SR
    return ((np.sin(ph) + harm * np.sin(2 * ph)) * S.env_exp(L, tau)).astype(np.float32)


def ding(): return tone(1320, 0.9, 0.25) + 0.6 * tone(1980, 0.9, 0.2)
def blip(f=880, d=0.16): return tone(f, d, 0.05)
def boing(): return tone(220, 0.45, 0.14, f2=520, harm=0.4)
def ping(): return (tone(2900, 0.5, 0.1) + 0.5 * tone(4350, 0.5, 0.07)) * 0.8
def sting(): return np.tanh((tone(73, 1.6, 0.6, harm=0.8) + tone(110, 1.6, 0.5, harm=0.6) + 0.5 * tone(146, 1.6, 0.4)) * 1.5).astype(np.float32)


def rustle(dur=0.25, g=1.0):
    L = int(SR * dur); t = np.arange(L) / SR
    return (S.bp(rng.standard_normal(L), 1800, 7000) * np.clip(t / 0.02, 0, 1) * np.exp(-t / (dur * 0.35)) * g).astype(np.float32)


def heartbeat():
    x = np.zeros(int(SR * 0.5), np.float32); a = thud(52, 0.09, 0.1); b = thud(46, 0.08, 0.1) * 0.7
    x[: len(a)] += a[: len(x)]; k = int(0.2 * SR); x[k:k + len(b)] += b[: len(x) - k]; return x


def sfx(name):
    return S.load(name)


def mix(T, buf, out, voice_dir, quiet=(), music_gain=0.075, sfx_rms=0.11):
    """buf: stereo effects. quiet: [(t0, t1)] where the music drops out (tension). Adds voice + music, writes out."""
    N = buf.shape[1]; tt = np.arange(N) / SR
    x = np.tanh(buf * 1.2) / 1.2; x = x * (sfx_rms / (np.sqrt(np.mean(x ** 2)) + 1e-12))
    duck = np.ones(N, np.float32); vo = np.zeros(N, np.float32)
    for t0, name, _ in T.VOICE:
        p = os.path.join(voice_dir, name + ".wav")
        if not os.path.exists(p): raise RuntimeError("narrator line missing: " + p + " (never ship a fallback voice)")
        a, sr = sf.read(p, dtype="float32"); a = signal.resample_poly(a, SR, sr).astype(np.float32); a = a / (np.abs(a).max() + 1e-9) * 0.85
        i = int(t0 * SR); a = a[: N - i]; vo[i:i + len(a)] += a; duck[max(0, i - 2000): i + len(a) + 4000] = 0.45
    k = int(0.06 * SR); duck = np.convolve(duck, np.ones(k, np.float32) / k, mode="same")
    x = x * (0.55 + 0.45 * duck)[None, :] + vo[None, :] * 0.8
    mp = os.path.join(tempfile.mkdtemp(), "bed.wav"); track = os.path.join(HERE, "..", "assets", "music", "saltarin.mp3")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", track, "-t", "%.2f" % (T.DURATION + 1.0), "-ac", "2", "-ar", "44100", mp], check=True)
    m, sr = sf.read(mp, dtype="float32", always_2d=True); m = signal.resample_poly(m, SR, sr, axis=0).astype(np.float32).T[:, :N]; m = np.pad(m, ((0, 0), (0, N - m.shape[1])))
    m *= music_gain / (np.sqrt(np.mean(m ** 2)) + 1e-12)
    q = np.ones(N, np.float32)
    for t0, t1 in quiet: q[int(t0 * SR): int(t1 * SR)] = 0.0
    k = int(0.05 * SR); q = np.convolve(q, np.ones(k, np.float32) / k, mode="same")
    dull = np.stack([S.lp(m[0], 500), S.lp(m[1], 500)]).astype(np.float32)
    m = m * q + dull * (1 - q) * 0.35
    x = x + m * (0.6 + 0.4 * duck)[None, :] * np.clip((T.DURATION + 0.3 - tt) / 0.3, 0, 1)
    pk = np.abs(x).max()
    if pk > 0.97: x = np.tanh(x / pk * 1.6) / np.tanh(1.6) * 0.97
    sf.write(out, x.T, SR, subtype="PCM_16"); print("audio", out, "%.1f s" % (N / SR), "peak %.2f" % np.abs(x).max())
