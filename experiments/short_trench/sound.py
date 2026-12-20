"""Sound for THE BUSH: the two trenches firing (same schedule as the scene), the gags, the explosion, the narrator
and the theme. The music drops out every time the bush has to freeze.

  python experiments/short_trench/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortsound as SS
_spec = importlib.util.spec_from_file_location("trench_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
SR = SS.SR; add = SS.add; rng = np.random.default_rng(3)


def main(out):
    N = int((T.DURATION + 0.4) * SR); buf = np.zeros((2, N), np.float32)
    ak = SS.shot(3)[: int(SR * 0.7)]; far = SS.S.lp(ak, 2200).astype(np.float32)
    vol = dict(COLD=0.0, WAR=0.42, IDEA=0.14, CROSS=0.2, GRAB=0.16, DROP=0.14, BOOM=0.0, HOME=0.0)
    for k, sh in enumerate(T.SHOOTERS):
        n = 0
        while True:
            ts = n * sh["period"] + sh["phase"]; n += 1
            if ts >= T.T_BANG: break
            if ts < T.COLD[1]: continue
            if k == 1 and T.T_HELMET <= ts < T.IDEA[1]: continue
            g = vol[T.beat(ts)] * (0.5 if T.frozen(ts) > 0.5 else 1.0)
            add(buf, far if k >= 4 else ak, ts, g * (0.7 if k >= 4 else 1.0), pan=(-0.6 + 0.4 * (k % 4)) * (1 if k < 4 else -1))
    # cold open: a riser into the first cut
    rv = SS.whoosh(1.5, 200, 4000)[::-1].copy(); add(buf, rv, T.COLD[1] - 1.5, 0.5); add(buf, SS.thud(50, 0.3, 0.3), T.COLD[1], 0.9)
    for q in range(3): add(buf, SS.heartbeat(), 0.1 + q * 0.52, 0.9)
    # the helmet
    add(buf, SS.ping(), T.T_HELMET, 0.7, pan=-0.3); add(buf, SS.boing(), T.T_HELMET + 0.05, 0.35)
    # the idea
    add(buf, SS.ding(), T.T_BULB, 0.55); add(buf, SS.whoosh(0.25, 400, 3000), T.T_POP - 0.25, 0.3)
    add(buf, SS.sfx("pop"), T.T_POP, 0.8); add(buf, SS.rustle(0.4), T.T_POP, 0.6)
    add(buf, SS.whoosh(0.4, 300, 2500), T.T_POP + 0.4, 0.3); add(buf, SS.thud(90, 0.1, 0.5), T.CROSS[0], 0.5)
    # steps: a bush shuffling (fast when he sprints)
    f0, f1 = T.FREEZES
    for a, b, rate in ((T.CROSS[0] + 0.1, f0[0] - 0.15, 6.4), (f0[1] + 0.15, f1[0] - 0.15, 6.8), (f1[1] + 0.1, T.GRAB[0] - 0.15, 11.0), (T.DROP[0] + 0.2, T.T_BANG, 7.2), (T.T_BANG + 0.2, T.HOME[0], 3.4)):
        t = a
        while t < b: add(buf, SS.rustle(0.12, 0.8), t, 0.3 if rate < 10 else 0.4, pan=rng.uniform(-0.3, 0.3)); t += 1 / rate
    add(buf, SS.whoosh(1.0, 300, 3500), f1[1] + 0.1, 0.35)
    # freezes: a tape stop, heartbeats, the bush dropping
    for a, b in T.FREEZES + [T.T_TURN]:
        add(buf, SS.tone(520, 0.22, 0.08, f2=140), a - 0.12, 0.35); add(buf, SS.thud(70, 0.08, 0.6), a, 0.5); add(buf, SS.rustle(0.2), a, 0.4)
        t = a + 0.15
        while t < b - 0.3: add(buf, SS.heartbeat(), t, 1.0); t += 0.55
    add(buf, SS.whoosh(0.12, 2000, 9000), T.T_LEAF - 0.1, 0.5, pan=0.5); add(buf, SS.rustle(0.35), T.T_LEAF, 0.9); add(buf, SS.blip(1500, 0.1), T.T_LEAF + 0.25, 0.25)
    # the crate, the lookout, the shrug
    add(buf, SS.sfx("pop"), T.T_LIFT, 0.6); add(buf, SS.click(1800, 1.0), T.T_LIFT + 0.05, 0.5); add(buf, SS.click(2300, 1.0), T.T_LIFT + 0.16, 0.4)
    add(buf, SS.blip(660, 0.14), T.T_TURN[0] + 0.3, 0.4); add(buf, SS.blip(990, 0.2), T.T_TURN[0] + 0.44, 0.4)
    add(buf, SS.boing(), T.T_TURN[0] + 0.8, 0.22)
    # the grenade: bounces, the pin, 3-2-1
    for q, dt in enumerate((0.0, 0.24, 0.45, 0.66)): add(buf, SS.click(900 + 150 * q, 1.0), T.T_RELEASE + 0.08 + dt, 0.6 * (0.8 ** q)); add(buf, SS.thud(140, 0.04, 0.5), T.T_RELEASE + 0.08 + dt, 0.3 * (0.8 ** q))
    add(buf, SS.ping(), T.T_PIN, 0.8)
    for q in range(3): add(buf, SS.blip(880 if q < 2 else 1320, 0.14), T.T_PIN + 0.35 + 0.35 * q, 0.5)
    # boom
    add(buf, SS.explosion(1.4), T.T_BANG, 1.5); add(buf, SS.thud(38, 0.6, 0.2), T.T_BANG, 1.2)
    for q in range(22): add(buf, SS.thud(rng.uniform(80, 170), 0.05, 0.8), T.T_BANG + 0.7 + rng.uniform(0, 1.6), rng.uniform(0.1, 0.35), pan=rng.uniform(-0.7, 0.7))
    for q in range(5): add(buf, SS.boing(), T.T_BANG + 0.25 + 0.3 * q, 0.12, pan=rng.uniform(-0.6, 0.6))
    # home: cheering... and the sting
    ch = SS.sfx("crowd_cheer"); L = int((T.T_EYES - T.T_ARRIVE) * SR); ch = ch[:L] * np.clip((L - np.arange(L)) / (0.06 * SR), 0, 1)
    add(buf, ch.astype(np.float32), T.T_ARRIVE, 0.5); add(buf, SS.thud(90, 0.1, 0.5), T.T_ARRIVE, 0.5)
    add(buf, SS.tone(700, 0.25, 0.09, f2=120), T.T_EYES - 0.14, 0.5); add(buf, SS.sting(), T.T_EYES, 0.9); add(buf, SS.sfx("pop"), T.T_EYES, 0.5)
    quiet = [(a - 0.1, b) for a, b in T.FREEZES] + [(T.T_TURN[0], T.T_TURN[1]), (0.0, T.COLD[1]), (T.T_PIN + 0.3, T.T_BANG + 0.5), (T.T_EYES - 0.1, T.DURATION + 1)]
    SS.mix(T, buf, out, os.path.join(HERE, "voice"), quiet=quiet)


if __name__ == "__main__":
    main(sys.argv[1])
