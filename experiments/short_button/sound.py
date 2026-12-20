"""Sound for DON'T PRESS IT: heartbeat and risers for every fake-out, the click, the silence, ten houses taking off on a
rising scale, the bigger button landing, the narrator and the theme.

  python experiments/short_button/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortsound as SS
_spec = importlib.util.spec_from_file_location("button_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
SR = SS.SR; add = SS.add; rng = np.random.default_rng(8)


def riser(dur, f0=180, f1=900):
    L = int(SR * dur); t = np.arange(L) / SR; ph = 2 * np.pi * np.cumsum(f0 + (f1 - f0) * (t / dur) ** 2) / SR
    return ((np.sin(ph) + 0.4 * np.sin(2 * ph)) * (t / dur) ** 1.5 * 0.6).astype(np.float32)


def main(out):
    N = int((T.DURATION + 0.4) * SR); buf = np.zeros((2, N), np.float32)
    panic = SS.sfx("crowd_panic"); cheer = SS.sfx("crowd_cheer")
    def crowd(t0, dur, g):
        L = int(dur * SR); x = panic[:L] * np.clip(np.arange(L) / (0.05 * SR), 0, 1) * np.clip((L - np.arange(L)) / (0.1 * SR), 0, 1); add(buf, x.astype(np.float32), t0, g)
    # cold open
    for q in range(3): add(buf, SS.heartbeat(), 0.1 + q * 0.52, 1.0)
    add(buf, riser(1.5), T.COLD[1] - 1.5, 0.5); add(buf, SS.thud(50, 0.3, 0.3), T.COLD[1], 0.9)
    # she walks up; everybody stops
    t = T.COME[0] + 0.1
    while t < T.T_STOP: add(buf, SS.thud(180, 0.03, 0.6), t, 0.25); t += 1 / 5.2
    crowd(T.COME[0] + 0.3, 0.7, 0.22); add(buf, SS.tone(520, 0.22, 0.08, f2=140), T.COME[0] + 0.25, 0.3)
    # fake-outs
    for a, b, c in T.FAKES:
        add(buf, riser(b - a, 200, 1100), a, 0.7); crowd(a + 0.15, c - a - 0.15, 0.35)
        t = b
        while t < c - 0.2: add(buf, SS.heartbeat(), t, 1.1); t += 0.5
        add(buf, SS.tone(900, 0.35, 0.12, f2=250), c, 0.4); add(buf, SS.boing(), c + 0.1, 0.3); add(buf, SS.whoosh(0.5, 300, 1500), c + 0.05, 0.25)
    # the real one
    add(buf, riser(T.T_CLICK - T.T_DOWN, 200, 1500), T.T_DOWN, 0.8); crowd(T.T_DOWN, T.T_CLICK - T.T_DOWN, 0.4)
    add(buf, SS.click(700, 1.0), T.T_CLICK, 1.3); add(buf, SS.thud(120, 0.06, 0.6), T.T_CLICK, 1.0); add(buf, SS.click(1500, 1.0), T.T_CLICK + 0.06, 0.7)
    for q in range(2): add(buf, SS.blip(2600, 0.05), T.T_CLICK + 0.75 + 0.22 * q, 0.1)      # a cricket
    # rumble, then the houses: every launch one note higher
    L = int((T.LAUNCH[0] - T.GO[0] + 0.2) * SR); tt = np.arange(L) / SR
    add(buf, (SS.S.lp(rng.standard_normal(L), 90) * (tt / tt[-1]) ** 2 * 6).astype(np.float32), T.GO[0] - 0.2, 0.9)
    scale = [0, 2, 4, 5, 7, 9, 11, 12, 14, 16]
    for k, tl in enumerate(T.LAUNCH):
        add(buf, SS.ML.launch(), tl, 0.9, pan=-0.6 + 1.2 * k / 9); add(buf, SS.explosion(0.5)[: int(SR * 1.2)], tl, 0.5, pan=-0.6 + 1.2 * k / 9)
        Lr = int(SR * 1.6); tr = np.arange(Lr) / SR; roar = SS.S.bp(rng.standard_normal(Lr), 150, 2500 + 200 * k) * np.exp(-tr / 0.6); add(buf, roar.astype(np.float32), tl + 0.05, 0.35)
        add(buf, SS.tone(440 * 2 ** (scale[k] / 12), 0.5, 0.16, harm=0.3), tl, 0.55)
    crowd(T.LAUNCH[0] + 0.2, T.GO[1] - T.LAUNCH[0], 0.3)
    # the sky, the stare
    add(buf, SS.whoosh(1.2, 150, 900), T.SKY[0], 0.25); add(buf, SS.boing(), T.T_STARE + 0.1, 0.3); add(buf, SS.blip(330, 0.3), T.T_STARE + 0.1, 0.3)
    # the bigger one
    add(buf, SS.tone(1900, T.T_LAND - T.T_WHISTLE, 2.0, f2=260) * np.linspace(0.2, 1, int(SR * (T.T_LAND - T.T_WHISTLE)), dtype=np.float32), T.T_WHISTLE, 0.3)
    add(buf, SS.explosion(0.8)[: int(SR * 1.5)], T.T_LAND, 1.0); add(buf, SS.thud(40, 0.5, 0.2), T.T_LAND, 1.3); crowd(T.T_LAND + 0.1, 0.6, 0.25)
    add(buf, riser(T.DURATION - T.T_HAND, 220, 1300), T.T_HAND, 0.7); crowd(T.T_HAND + 0.2, T.DURATION - T.T_HAND - 0.2, 0.4)
    quiet = [(0.0, T.COLD[1])] + [(b - 0.05, c) for a, b, c in T.FAKES] + [(T.T_DOWN, T.LAUNCH[0]), (T.SKY[0], T.T_STARE + 0.5), (T.T_HAND + 0.2, T.DURATION + 1)]
    SS.mix(T, buf, out, os.path.join(HERE, "voice"), quiet=quiet)


if __name__ == "__main__":
    main(sys.argv[1])
