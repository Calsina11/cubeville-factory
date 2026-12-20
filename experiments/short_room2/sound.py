"""Sound for WHO SURVIVES ROOM 2?: a machine hum under everything, a chain rattle and a slam per crusher, one little
theme per cube, a low "out" note every time one is gone, and an alarm bell behind the door of ROOM 3.

  python experiments/short_room2/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortsound as SS
_spec = importlib.util.spec_from_file_location("room2_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
SR = SS.SR; add = SS.add; S = SS.S; rng = np.random.default_rng(23)


def _t(dur): return np.arange(int(SR * dur)) / SR


def riser(dur, f0=180, f1=900):
    t = _t(dur); ph = 2 * np.pi * np.cumsum(f0 + (f1 - f0) * (t / dur) ** 2) / SR
    return ((np.sin(ph) + 0.4 * np.sin(2 * ph)) * (t / dur) ** 1.5 * 0.6).astype(np.float32)


def lava(dur):
    t = _t(dur); x = S.lp(rng.standard_normal(len(t)), 160) * 3.0 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.4 * t))
    for _ in range(int(dur * 5)):
        k = int(rng.uniform(0, dur - 0.3) * SR); f = rng.uniform(140, 420); b = SS.tone(f, 0.16, 0.05, f2=f * 1.9) * rng.uniform(0.3, 0.8); x[k:k + len(b)] += b
    return x.astype(np.float32)


def out_note(): return (SS.tone(196, 0.7, 0.25, f2=98, harm=0.5) + 0.5 * SS.tone(147, 0.7, 0.3, f2=73)).astype(np.float32)
def win(): return np.concatenate([SS.tone(f, 0.13, 0.08, harm=0.3) for f in (523, 659, 784)] + [SS.tone(1047, 0.6, 0.25, harm=0.3)]).astype(np.float32)


def sizzle(dur=0.9):
    t = _t(dur); return (S.bp(rng.standard_normal(len(t)), 3000, 11000) * np.exp(-t / (dur * 0.35)) * 0.6).astype(np.float32)


def slide(dur, f0, f1):
    t = _t(dur); ph = 2 * np.pi * np.cumsum(f0 + (f1 - f0) * (t / dur)) / SR
    return (np.sin(ph) * np.sin(np.pi * t / dur) ** 0.4 * 0.4).astype(np.float32)


def steps(buf, t0, t1, rate, g=0.3, f=170):
    t = t0
    while t < t1: add(buf, SS.thud(f, 0.03, 0.6), t, g); t += 1 / rate


def hum(dur):
    t = _t(dur); x = 0.5 * np.sin(2 * np.pi * 55 * t) + 0.25 * np.sin(2 * np.pi * 110 * t + 0.6 * np.sin(2 * np.pi * 3 * t)) + S.lp(rng.standard_normal(len(t)), 300) * 1.5
    return (x * 0.5).astype(np.float32)


def chain(buf, t0, t1, g=0.5):
    t = t0
    while t < t1: add(buf, SS.click(float(rng.uniform(1500, 3200)), 1.0), t, g * float(rng.uniform(0.6, 1.0))); t += 0.045


def slam(buf, t, g=1.0):
    add(buf, SS.thud(45, 0.4, 0.4), t, 1.5 * g); add(buf, SS.explosion(0.5)[: int(SR * 0.7)], t, 0.6 * g); add(buf, SS.tone(180, 0.5, 0.2, harm=0.6) + SS.tone(271, 0.5, 0.15), t, 0.5 * g)


def squish(): return (slide(0.18, 700, 180) + 0.6 * SS.sfx("pop")[: int(SR * 0.18)]).astype(np.float32)


def main(out):
    N = int((T.DURATION + 0.4) * SR); buf = np.zeros((2, N), np.float32)
    hm = hum(T.Z_THERE); tt = np.arange(len(hm)) / SR; hm *= np.clip((T.Z_THERE - tt) / 1.0, 0, 1).astype(np.float32); add(buf, hm, 0.0, 0.22)
    # cold open: he is holding it
    add(buf, riser(T.COLD[1], 220, 1100), 0.0, 0.5); chain(buf, 0.0, T.COLD[1], 0.25); add(buf, SS.thud(55, 0.3, 0.3), T.COLD[1], 0.8)
    for k in range(4): add(buf, SS.blip(440 * 2 ** (k * 3 / 12), 0.12), T.INTRO[0] + 0.25 + 0.3 * k, 0.4)
    # BRAVE
    for k in range(3): add(buf, SS.tone((392, 494, 587)[k], 0.16, 0.07, harm=0.3), T.BRAVE[0] + 0.25 + 0.16 * k, 0.4)      # the flex
    chain(buf, T.B_DROP, T.B_CATCH); add(buf, SS.whoosh(0.7, 300, 1500), T.B_DROP, 0.4)
    add(buf, SS.thud(90, 0.15, 0.5), T.B_CATCH, 1.1); add(buf, win()[: int(SR * 0.6)], T.B_CATCH + 0.15, 0.4); add(buf, SS.sfx("crowd_cheer")[: int(SR * 0.8)], T.B_CATCH + 0.15, 0.15)
    add(buf, riser(T.B_SLIP - T.B_CATCH - 0.8, 160, 520), T.B_CATCH + 0.8, 0.45); chain(buf, T.B_CATCH + 0.9, T.B_SLIP, 0.2)
    slam(buf, T.B_FLAT); add(buf, squish(), T.B_FLAT, 0.9); add(buf, out_note(), T.B_FLAT + 0.2, 0.9); chain(buf, T.B_UP, T.B_UP + 1.0, 0.3)
    # SMART
    for k, tb in enumerate(T.S_BLOCK):
        add(buf, SS.click(2600, 1.0), tb - 0.03, 0.7); add(buf, SS.thud(240, 0.03, 0.7), tb, 0.7); add(buf, SS.tone(392 * 2 ** (k * 4 / 12), 0.22, 0.08, harm=0.3), tb, 0.5)
    chain(buf, T.S_DROP, T.S_HIT); add(buf, SS.tone(620, 0.9, 0.3, harm=0.7) + SS.tone(931, 0.9, 0.25), T.S_HIT, 0.7); add(buf, SS.thud(70, 0.2, 0.5), T.S_HIT, 1.2)
    add(buf, win(), T.S_PROUD, 0.45)
    L = int((T.S_SQUASH - T.S_FLOOR) * SR); tr = np.arange(L) / SR
    add(buf, (S.lp(rng.standard_normal(L), 120) * (0.3 + tr / tr[-1]) * 6).astype(np.float32), T.S_FLOOR, 0.8); add(buf, riser(T.S_SQUASH - T.S_FLOOR, 150, 700), T.S_FLOOR, 0.55)
    slam(buf, T.S_SQUASH, 0.8); add(buf, squish(), T.S_SQUASH, 0.9); add(buf, out_note(), T.S_SQUASH + 0.2, 0.9)
    add(buf, slide(0.7, 500, 200), T.S_DOWN, 0.3)
    # LUCKY
    for k in range(6): add(buf, SS.tone((784, 880, 988, 880, 784, 988)[k], 0.14, 0.06), T.LUCKY[0] + 0.15 + 0.15 * k, 0.28)      # he whistles
    chain(buf, T.L_DROP, T.L_HIT); slam(buf, T.L_HIT, 0.9); add(buf, SS.boing(), T.L_HIT + 0.05, 0.5)
    add(buf, win()[: int(SR * 0.7)], T.L_HIT + 0.6, 0.45)
    chain(buf, T.L_UP, T.L_GONE + 0.3, 0.35); add(buf, slide(T.L_GONE - T.L_UP, 300, 1400), T.L_UP, 0.45)
    add(buf, out_note(), T.L_GONE - 0.1, 0.9); add(buf, SS.thud(300, 0.04, 0.8), T.L_SHOE + 0.47, 0.8); add(buf, SS.click(900, 1.0), T.L_SHOE + 0.47, 0.6)
    # LAZY
    for t0 in (T.LAZY[0] + 0.1, T.Z_HIT + 0.5): add(buf, slide(0.8, 300, 180), t0, 0.35); add(buf, slide(0.6, 180, 260), t0 + 0.85, 0.2)      # he snores
    chain(buf, T.Z_DROP, T.Z_HIT); slam(buf, T.Z_HIT)
    chain(buf, T.Z_RISE, T.Z_RISE + 1.0, 0.3); add(buf, slide(0.7, 260, 520), T.Z_UP + 0.3, 0.35)      # the yawn
    steps(buf, T.Z_WALK, T.Z_THERE, 4.6, 0.4, 130)
    add(buf, win(), T.Z_THERE, 0.7); add(buf, SS.sfx("crowd_cheer")[: int(SR * 0.8)], T.Z_THERE + 0.05, 0.2)
    # ROOM 3
    add(buf, SS.whoosh(0.25, 800, 300), T.D_SIGN - 0.25, 0.4); add(buf, SS.thud(160, 0.08, 0.7), T.D_SIGN, 1.2); add(buf, SS.click(700, 1.0), T.D_SIGN, 0.8)
    t = T.D_RING
    while t < T.DURATION: add(buf, SS.tone(1870, 0.07, 0.04) + 0.6 * SS.tone(2810, 0.07, 0.03), t, 0.5); t += 0.055      # the alarm bell
    add(buf, SS.sting(), T.D_RING - 0.05, 0.9); add(buf, riser(T.DURATION - T.D_RING, 200, 1200), T.D_RING, 0.5)
    quiet = [(0.0, T.COLD[1]), (T.B_CATCH + 0.8, T.B_FLAT + 0.8), (T.S_FLOOR, T.S_SQUASH + 0.8), (T.L_UP, T.L_SHOE + 0.8), (T.DOOR[0] + 0.5, T.DURATION + 1)]
    SS.mix(T, buf, out, os.path.join(HERE, "voice"), quiet=quiet)


if __name__ == "__main__":
    main(sys.argv[1])
