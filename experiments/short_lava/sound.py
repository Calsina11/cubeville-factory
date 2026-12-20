"""Sound for WHO CROSSES THE LAVA?: bubbling lava under everything, one little theme per cube (a run and a jump, a
hammer, a slide whistle, a yawn), a low "out" note every time one is gone, and three knocks on the door of ROOM 2.

  python experiments/short_lava/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortsound as SS
_spec = importlib.util.spec_from_file_location("lava_timeline", os.path.join(HERE, "timeline.py"))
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


def main(out):
    N = int((T.DURATION + 0.4) * SR); buf = np.zeros((2, N), np.float32)
    lv = lava(T.Z_COOL + 0.6); tt = np.arange(len(lv)) / SR; lv *= np.clip((T.Z_COOL + 0.6 - tt) / 0.6, 0, 1).astype(np.float32); add(buf, lv, 0.0, 0.3)
    # cold open: he hangs in the air
    add(buf, SS.whoosh(1.2, 200, 1200), 0.0, 0.35); add(buf, riser(T.COLD[1], 220, 1100), 0.0, 0.5); add(buf, SS.thud(55, 0.3, 0.3), T.COLD[1], 0.8)
    for k in range(4): add(buf, SS.blip(440 * 2 ** (k * 3 / 12), 0.12), T.INTRO[0] + 0.25 + 0.3 * k, 0.4)      # the four of them, one note each
    # BRAVE
    steps(buf, T.BRAVE[0] + 0.1, T.B_RUN, 5, 0.25); steps(buf, T.B_RUN, T.B_JUMP, 9, 0.45)
    add(buf, slide(T.B_LAND - T.B_JUMP, 350, 1100), T.B_JUMP, 0.5); add(buf, SS.whoosh(0.9, 300, 2000), T.B_JUMP, 0.4)
    add(buf, SS.thud(90, 0.12, 0.5), T.B_LAND, 1.0); add(buf, win()[: int(SR * 0.6)], T.B_LAND + 0.1, 0.4); add(buf, SS.sfx("crowd_cheer")[: int(SR * 0.7)], T.B_LAND + 0.1, 0.15)
    add(buf, slide(T.B_GONE - T.B_SINK, 520, 130), T.B_SINK, 0.5); add(buf, sizzle(1.2), T.B_SINK + 0.5, 0.6); add(buf, SS.tone(300, 0.2, 0.08, f2=160), T.B_GONE - 0.1, 0.5)
    add(buf, out_note(), T.B_GONE, 0.9)
    # SMART
    steps(buf, T.SMART[0] + 0.1, T.S_BUILD, 5, 0.25)
    for k, tp in enumerate(T.S_PLANK):
        add(buf, SS.thud(240, 0.03, 0.7), tp, 0.7); add(buf, SS.click(1200, 1.0), tp + 0.02, 0.8); add(buf, SS.tone(392 * 2 ** (k * 2 / 12), 0.2, 0.07, harm=0.3), tp, 0.45)
        add(buf, SS.click(2400, 1.0), tp + 0.14, 0.6)
    add(buf, win(), T.S_PROUD, 0.45)
    L = int((T.S_BURN - T.S_RISE + 0.4) * SR); tr = np.arange(L) / SR
    add(buf, (S.lp(rng.standard_normal(L), 110) * (tr / tr[-1]) ** 1.5 * 7).astype(np.float32), T.S_RISE, 0.8); add(buf, riser(T.S_BURN - T.S_RISE, 150, 600), T.S_RISE, 0.5)
    for k in range(T.NPL - 1): add(buf, sizzle(0.5), T.S_BURN + 0.11 * k, 0.5); add(buf, SS.tone(700 - 60 * k, 0.12, 0.04), T.S_BURN + 0.11 * k, 0.3)
    add(buf, slide(T.S_GONE - T.S_DRIFT, 600, 200), T.S_DRIFT, 0.35); add(buf, sizzle(0.9), T.S_GONE - 0.6, 0.5); add(buf, out_note(), T.S_GONE - 0.5, 0.9)
    # LUCKY
    steps(buf, T.LUCKY[0] + 0.1, T.L_TRIP, 4.8, 0.25)
    for k in range(4): add(buf, SS.tone((784, 880, 988, 880)[k], 0.14, 0.06), T.LUCKY[0] + 0.1 + 0.13 * k, 0.25)      # he whistles
    add(buf, SS.thud(200, 0.04, 0.8), T.L_TRIP, 0.9); add(buf, slide(T.L_BUBBLE - T.L_TRIP, 900, 300), T.L_TRIP + 0.05, 0.5)
    add(buf, SS.boing(), T.L_BUBBLE, 1.1); add(buf, SS.sfx("pop")[: int(SR * 0.4)], T.L_BUBBLE, 0.8); add(buf, slide(T.L_LAND - T.L_BUBBLE, 300, 1300), T.L_BUBBLE, 0.5)
    add(buf, SS.thud(110, 0.1, 0.5), T.L_LAND, 0.9); add(buf, win()[: int(SR * 0.6)], T.L_LAND + 0.4, 0.4)
    add(buf, slide(T.L_ROCK - T.L_SHADOW, 1500, 250) * np.linspace(0.2, 1, int(SR * (T.L_ROCK - T.L_SHADOW)), dtype=np.float32), T.L_SHADOW, 0.45)
    add(buf, SS.explosion(0.6)[: int(SR * 1.0)], T.L_ROCK, 0.8); add(buf, SS.thud(42, 0.45, 0.4), T.L_ROCK, 1.4); add(buf, out_note(), T.L_ROCK + 0.15, 0.9)
    # LAZY
    for t0 in (T.LAZY[0] + 0.1,): add(buf, slide(0.8, 420, 240), t0, 0.35)      # a yawn
    add(buf, sizzle(2.0), T.Z_COOL, 0.9); add(buf, SS.whoosh(1.4, 400, 3000), T.Z_COOL, 0.3)
    for k in range(6): add(buf, SS.click(900 + 150 * k, 1.0), T.Z_COOL + 0.3 + 0.13 * k, 0.4)      # the crust cracks
    add(buf, slide(0.7, 260, 520), T.Z_UP + 0.5, 0.35)
    steps(buf, T.Z_WALK, T.Z_THERE, 4.6, 0.4, 130)
    add(buf, win(), T.Z_THERE, 0.7); add(buf, SS.sfx("crowd_cheer")[: int(SR * 0.8)], T.Z_THERE + 0.05, 0.2)
    # ROOM 2
    for k in T.D_KNOCK: add(buf, SS.thud(70, 0.16, 0.8), k, 1.5); add(buf, SS.click(600, 1.0), k, 0.8)
    add(buf, SS.sting(), T.D_EYES - 0.1, 1.0); add(buf, riser(T.DURATION - T.D_EYES, 200, 1200), T.D_EYES, 0.6)
    L = int(0.5 * SR); tr = np.arange(L) / SR; add(buf, (np.sign(np.sin(2 * np.pi * np.cumsum(160 + 200 * tr) / SR)) * 0.1 * np.sin(np.pi * tr / 0.5)).astype(np.float32), T.D_EYES - 0.15, 1.0)      # the hinge
    quiet = [(0.0, T.COLD[1]), (T.B_SINK, T.B_GONE + 0.5), (T.S_RISE, T.S_GONE), (T.L_SHADOW, T.L_ROCK + 0.6), (T.DOOR[0] + 0.5, T.DURATION + 1)]
    SS.mix(T, buf, out, os.path.join(HERE, "voice"), quiet=quiet)


if __name__ == "__main__":
    main(sys.argv[1])
