"""Musicas de fondo originales para shorts. Genera MIDI y lo renderiza con fluidsynth."""
import os, subprocess, sys
import mido

SF = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/user/music/out"
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
KICK, RIM, SNARE, CLAP, HAT, OHAT, TAMB, COW, SHAKER, WOODH, WOODL, CRASH, TOM = 36, 37, 38, 39, 42, 46, 54, 56, 70, 76, 77, 49, 45


def p(name):
    n = NOTE[name[0]]
    i = 1
    while name[i] in "#b":
        n += 1 if name[i] == "#" else -1
        i += 1
    return 12 * (int(name[i:]) + 1) + n


CH = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10)}


def chord(c):
    i = 2 if len(c) > 1 and c[1] in "#b" else 1
    root = p(c[:i] + "0") % 12
    return root, CH[c[i:]]


class Song:
    def __init__(self, name, bpm):
        self.name, self.bpm, self.ev, self.prog = name, bpm, [], {}

    def inst(self, ch, program, vol=100, pan=64):
        self.prog[ch] = (program, vol, pan)

    def n(self, ch, t, d, pitch, vel=90):
        self.ev.append((t, d, pitch, vel, ch))

    def mel(self, ch, t, s, vel=95, tr=0, gate=0.9, double=None):
        """s: 'E5:.5 G5:1 r:1 | ...' duraciones en negras. Devuelve el tiempo final."""
        for tok in s.replace("|", " ").split():
            nm, d = tok.split(":")
            d = float(d)
            if nm != "r":
                self.n(ch, t, d * gate, p(nm) + tr, vel)
                if double:
                    self.n(double[0], t, d * gate, p(nm) + tr + double[1], vel - 12)
            t += d
        return t

    def bars(self, t, chords):
        """chords: lista por compas; 'F,G' = dos acordes. Devuelve (t, dur, nombre)."""
        out = []
        for b, c in enumerate(chords):
            parts = c.split(",")
            for k, cc in enumerate(parts):
                out.append((t + b * 4 + k * 4 / len(parts), 4 / len(parts), cc))
        return out

    def oompah(self, t, chords, bch, cch, boct=2, coct=4, bv=95, cv=62, bd=0.45):
        for st, d, c in self.bars(t, chords):
            r, iv = chord(c)
            for k in range(int(d)):
                if k % 2 == 0:
                    b = r if k % 4 == 0 else r + 7
                    self.n(bch, st + k, bd, 12 * (boct + 1) + b - (12 if b % 12 + 0 > 9 and k % 4 else 0), bv)
                else:
                    for x in iv:
                        self.n(cch, st + k, 0.3, 12 * (coct + 1) + r + x, cv)

    def offbeat(self, t, chords, cch, oct=4, vel=60, step=1.0, off=0.5, dur=0.25):
        for st, d, c in self.bars(t, chords):
            r, iv = chord(c)
            k = off
            while k < d:
                for x in iv:
                    self.n(cch, st + k, dur, 12 * (oct + 1) + r + x, vel)
                k += step

    def bass(self, t, chords, ch, pat, oct=2, vel=100):
        """pat: lista (beat, dur, intervalo) por compas."""
        for st, d, c in self.bars(t, chords):
            r, _ = chord(c)
            for b, dd, iv in pat:
                if b < d:
                    self.n(ch, st + b, dd, 12 * (oct + 1) + r + iv, vel)

    def arp(self, t, chords, ch, oct=5, vel=55, step=0.25, order=(0, 1, 2, 1)):
        for st, d, c in self.bars(t, chords):
            r, iv = chord(c)
            k = 0
            while k * step < d:
                x = iv[order[k % len(order)] % len(iv)]
                self.n(ch, st + k * step, step * 0.8, 12 * (oct + 1) + r + x, vel)
                k += 1

    def drums(self, t, nbars, pat, fill_every=4):
        """pat: {nota: [(beat, vel), ...]} por compas."""
        for b in range(nbars):
            fill = fill_every and (b + 1) % fill_every == 0
            for note, hits in pat.items():
                for beat, v in hits:
                    if fill and beat >= 3 and note in (KICK, SNARE, CLAP, RIM):
                        continue
                    self.n(9, t + b * 4 + beat, 0.1, note, v)
            if fill:
                for k, v in enumerate((85, 95, 105, 115)):
                    self.n(9, t + b * 4 + 3 + k * 0.25, 0.1, SNARE if k < 3 else TOM, v)

    def hit(self, t, c, chans, oct=4):
        r, iv = chord(c)
        for ch in chans:
            for x in iv:
                self.n(ch, t, 0.6, 12 * (oct + 1) + r + x, 110)
        self.n(9, t, 0.2, CRASH, 110)
        self.n(9, t, 0.2, KICK, 120)

    def write(self):
        tpb = 480
        mid = mido.MidiFile(ticks_per_beat=tpb)
        tr = mido.MidiTrack()
        mid.tracks.append(tr)
        msgs = [(0, 0, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(self.bpm)))]
        for ch, (pr, vol, pan) in self.prog.items():
            if ch != 9:
                msgs.append((0, 0, mido.Message("program_change", channel=ch, program=pr)))
            msgs.append((0, 0, mido.Message("control_change", channel=ch, control=7, value=vol)))
            msgs.append((0, 0, mido.Message("control_change", channel=ch, control=10, value=pan)))
            msgs.append((0, 0, mido.Message("control_change", channel=ch, control=91, value=30)))
        for t, d, pitch, vel, ch in self.ev:
            pitch = max(0, min(127, int(pitch)))
            msgs.append((int(t * tpb), 2, mido.Message("note_on", channel=ch, note=pitch, velocity=max(1, min(127, int(vel))))))
            msgs.append((int((t + d) * tpb), 1, mido.Message("note_off", channel=ch, note=pitch)))
        msgs.sort(key=lambda m: (m[0], m[1]))
        last = 0
        for tick, _, m in msgs:
            tr.append(m.copy(time=tick - last))
            last = tick
        os.makedirs(OUT, exist_ok=True)
        base = os.path.join(OUT, self.name)
        mid.save(base + ".mid")
        subprocess.run(["fluidsynth", "-ni", "-g", "0.7", "-r", "44100", "-F", base + ".wav", SF, base + ".mid"],
                       check=True, capture_output=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", base + ".wav", "-af",
                        "loudnorm=I=-14:TP=-1.0:LRA=9,afade=t=out:st=%f:d=0.6" % (max(t + d for t, d, *_ in self.ev) * 60 / self.bpm + 0.6),
                        "-b:a", "192k", base + ".mp3"], check=True)
        os.remove(base + ".wav")
        print(self.name, "%.1f s" % (max(t + d for t, d, *_ in self.ev) * 60 / self.bpm))


# ---------------------------------------------------------------- 1. Saltarin
def saltarin(name="01_saltarin", form="ABC"):
    s = Song(name, 160)
    s.inst(0, 13, 115)        # xilofono
    s.inst(1, 45, 105, 50)    # pizzicato
    s.inst(2, 58, 110)        # tuba
    s.inst(3, 73, 80, 80)     # flauta
    s.inst(4, 9, 90, 40)      # glockenspiel
    s.inst(9, 0, 95)
    A = ["C", "C", "F", "G", "C", "C", "F,G", "C"]
    B = ["Am", "F", "C", "G", "Am", "F", "C", "G"]
    mA = ("E5:.5 G5:.5 C6:.5 G5:.5 E5:.5 G5:.5 C6:1 | D6:.5 C6:.5 A5:.5 G5:.5 E5:1 r:1 |"
          "F5:.5 A5:.5 C6:.5 A5:.5 F5:.5 A5:.5 C6:1 | B5:.5 A5:.5 G5:.5 F5:.5 D5:1 G5:1 |"
          "E5:.5 G5:.5 C6:.5 G5:.5 E5:.5 G5:.5 C6:1 | D6:.5 C6:.5 A5:.5 G5:.5 E5:1 r:1 |"
          "A5:.5 A5:.5 C6:.5 A5:.5 B5:.5 B5:.5 D6:.5 B5:.5 | C6:1 G5:.5 E5:.5 C5:1 r:1")
    mB = ("A5:1 C6:1 E6:.5 D6:.5 C6:1 | A5:1 C6:1 F6:.5 E6:.5 C6:1 | G5:1 C6:1 E6:.5 D6:.5 C6:1 | D6:.5 D6:.5 B5:.5 G5:.5 D6:1 r:1 |"
          "A5:1 C6:1 E6:.5 D6:.5 C6:1 | A5:1 C6:1 F6:.5 E6:.5 C6:1 | G5:1 C6:1 E6:.5 D6:.5 C6:1 | G5:.5 A5:.5 B5:.5 C6:.5 D6:.5 E6:.5 F6:.5 G6:.5")
    wood = {WOODH: [(0, 70), (1.5, 60), (2, 70)], WOODL: [(1, 65), (3, 65), (3.5, 55)], SHAKER: [(i * .5, 45 + 15 * (i % 2)) for i in range(8)]}
    full = {KICK: [(0, 105), (2, 100)], SNARE: [(1, 80), (3, 85)], HAT: [(i * .5, 50 + 20 * (i % 2 == 0)) for i in range(8)], WOODH: [(1.5, 60), (3.5, 60)]}
    t = 0
    s.oompah(t, ["C", "C"], 2, 1); s.drums(t, 2, wood, 0); t += 8
    for k, sec in enumerate(form):
        if sec == "A":
            s.oompah(t, A, 2, 1); s.drums(t, 8, wood if k == 0 else full); s.mel(0, t, mA, 105, gate=.6)
        elif sec == "B":
            s.oompah(t, B, 2, 1); s.drums(t, 8, full); s.mel(3, t, mB, 95, gate=.8, double=(4, 12))
        else:
            s.oompah(t, A, 2, 1); s.drums(t, 8, full); s.mel(0, t, mA, 108, gate=.6, double=(3, 0)); s.arp(t, A, 4, 6, 42, .5)
        t += 32
    s.hit(t, "C", (0, 1, 2))
    s.write()


# ---------------------------------------------------------------- 2. Silbidito
def silbidito():
    s = Song("02_silbidito", 150)
    s.inst(0, 78, 120)        # silbido
    s.inst(1, 24, 105, 45)    # guitarra nylon (ukelele)
    s.inst(2, 32, 115)        # contrabajo
    s.inst(3, 9, 85, 85)      # glockenspiel
    s.inst(4, 24, 90, 85)
    s.inst(9, 0, 95)
    A = ["F", "Bb", "F", "C", "F", "Bb", "F,C", "F"]
    B = ["Dm", "Bb", "F", "C", "Dm", "Bb", "F", "C"]
    mA = ("C6:1 A5:.5 C6:.5 F6:1 r:.5 A5:.5 | Bb5:.5 D6:.5 F6:.5 D6:.5 Bb5:1 r:1 | C6:1 A5:.5 C6:.5 F6:1 r:.5 E6:.5 | E6:.5 D6:.5 C6:.5 D6:.5 C6:1.5 r:.5 |"
          "C6:1 A5:.5 C6:.5 F6:1 r:.5 A5:.5 | D6:.5 F6:.5 G6:.5 F6:.5 D6:1 r:1 | C6:.5 A5:.5 F5:.5 A5:.5 G5:.5 C6:.5 E6:.5 G6:.5 | F6:2 r:2")
    mB = ("D6:1.5 F6:.5 A6:1 F6:1 | D6:1.5 F6:.5 Bb5:2 | C6:1.5 F6:.5 A6:1 F6:1 | G6:.5 E6:.5 C6:.5 E6:.5 G6:2 |"
          "D6:1.5 F6:.5 A6:1 F6:1 | D6:1.5 F6:.5 Bb5:2 | C6:1.5 F6:.5 A6:1 F6:1 | C6:.5 D6:.5 E6:.5 F6:.5 G6:1 r:1")
    bp = [(0, .9, 0), (1.5, .4, 7), (2, .9, 7), (3.5, .4, 0)]
    d1 = {CLAP: [(1, 85), (3, 90)], SHAKER: [(i * .5, 40 + 20 * (i % 2)) for i in range(8)], KICK: [(0, 95), (2.5, 80)]}
    d2 = dict(d1); d2[TAMB] = [(i * .5 + .5, 60) for i in range(0, 8, 2)]; d2[KICK] = [(0, 100), (2, 85), (2.5, 80)]

    def strum(t, ch):
        for st, d, c in s.bars(t, ch):
            r, iv = chord(c)
            for k, v in ((0, 70), (1, 80), (1.5, 60), (2.5, 65), (3, 80), (3.5, 60)):
                if k < d:
                    for j, x in enumerate(iv + (12,)):
                        s.n(1, st + k + j * .012, .3, 60 + (r + x) % 12 if (r + x) < 12 + 5 else 60 + r + x - 12, v)
    t = 0
    strum(t, ["F", "F"]); s.drums(t, 2, {SHAKER: d1[SHAKER]}, 0); t += 8
    strum(t, A); s.bass(t, A, 2, bp); s.drums(t, 8, d1); s.mel(0, t, mA, 105); t += 32
    strum(t, B); s.bass(t, B, 2, bp); s.drums(t, 8, d2); s.mel(0, t, mB, 100, double=(3, 0)); t += 32
    strum(t, A); s.bass(t, A, 2, bp); s.drums(t, 8, d2); s.mel(0, t, mA, 110, double=(3, 0)); s.arp(t, A, 4, 5, 45, .5); t += 32
    s.hit(t, "F", (1, 2))
    s.write()


# ---------------------------------------------------------------- 3. Sigiloso
def sigiloso():
    s = Song("03_sigiloso", 132)
    s.inst(0, 71, 115)        # clarinete
    s.inst(1, 45, 110, 45)    # pizzicato
    s.inst(2, 70, 115)        # fagot (bajo)
    s.inst(3, 13, 95, 85)     # xilofono
    s.inst(4, 59, 85, 80)     # trompeta con sordina
    s.inst(9, 0, 90)
    A = ["Dm", "Dm", "Gm", "A7", "Dm", "Dm", "Gm,A7", "Dm"]
    B = ["Bb", "A7", "Bb", "A7", "Bb", "A7", "Gm", "A7"]
    mA = ("D5:.67 E5:.33 F5:.67 E5:.33 D5:1 r:1 | A4:.67 Bb4:.33 A4:.67 G#4:.33 A4:1 r:1 | G5:.67 A5:.33 Bb5:.67 A5:.33 G5:1 r:1 | E5:.67 F5:.33 E5:.67 C#5:.33 A4:1 A5:1 |"
          "D5:.67 E5:.33 F5:.67 E5:.33 D5:1 r:1 | A4:.67 Bb4:.33 A4:.67 G#4:.33 A4:1 r:1 | Bb5:.67 A5:.33 G5:.67 F5:.33 E5:.67 F5:.33 G5:.67 E5:.33 | D5:1 A4:1 D4:1 r:1")
    mB = ("F5:1 F5:1 E5:1 D5:1 | C#5:2 E5:1 A5:1 | D6:1 D6:1 C6:1 Bb5:1 | A5:.67 G#5:.33 A5:.67 B5:.33 C#6:1 r:1 |"
          "F5:1 F5:1 E5:1 D5:1 | C#5:2 E5:1 A5:1 | Bb5:.67 A5:.33 G5:.67 F5:.33 E5:.67 D5:.33 C#5:.67 D5:.33 | E5:1 A5:1 A4:1 r:1")
    walk = [(0, .5, 0), (1, .5, 3), (2, .5, 7), (3, .5, 8)]
    walkM = [(0, .5, 0), (1, .5, 4), (2, .5, 7), (3, .5, 10)]
    d1 = {RIM: [(1, 80), (3, 85)], HAT: [(0, 55), (1, 60), (1.67, 40), (2, 55), (3, 60), (3.67, 40)]}
    d2 = dict(d1); d2[KICK] = [(0, 90), (2, 80)]

    def walkb(t, ch):
        for st, d, c in s.bars(t, ch):
            r, iv = chord(c)
            pat = walk if iv[1] == 3 else walkM
            for b, dd, x in pat:
                if b < d:
                    s.n(2, st + b, dd, 36 + r + x, 100)
                    s.n(1, st + b, .3, 48 + r + x, 80)
    t = 0
    walkb(t, ["Dm", "Dm"]); s.drums(t, 2, d1, 0); t += 8
    walkb(t, A); s.drums(t, 8, d1); s.mel(0, t, mA, 100, gate=.8); s.offbeat(t, A, 3, 5, 45, 2, 1.67, .2); t += 32
    walkb(t, B); s.drums(t, 8, d2); s.mel(4, t, mB, 95, gate=.7, double=(3, 12)); t += 32
    walkb(t, A); s.drums(t, 8, d2); s.mel(0, t, mA, 108, gate=.8, double=(3, 12)); s.offbeat(t, A, 4, 4, 55, 2, 1.67, .2); t += 32
    s.hit(t, "Dm", (1, 4)); s.n(2, t, .6, 38, 115)
    s.write()


# ---------------------------------------------------------------- 4. Arcade
def arcade():
    s = Song("04_arcade", 172)
    s.inst(0, 80, 100)        # onda cuadrada
    s.inst(1, 80, 70, 35)     # arpegio
    s.inst(2, 38, 115)        # bajo sintetico
    s.inst(3, 81, 75, 90)     # diente de sierra
    s.inst(9, 0, 100)
    P = ["Am", "F", "C", "G"] * 2
    mA = ("E6:1 E6:.5 D6:.5 C6:1 A5:1 | C6:1 C6:.5 D6:.5 C6:1 A5:1 | E6:1 E6:.5 D6:.5 C6:.5 D6:.5 E6:1 | D6:1.5 B5:.5 G5:1 r:1 |"
          "E6:1 E6:.5 D6:.5 C6:1 A5:1 | C6:1 C6:.5 D6:.5 C6:1 F6:1 | E6:.5 G6:.5 E6:.5 C6:.5 E6:.5 G6:.5 C7:1 | B6:.5 G6:.5 D6:.5 G6:.5 B6:1 r:1")
    mB = ("A5:.5 C6:.5 E6:.5 A5:.5 C6:.5 E6:.5 A6:1 | A5:.5 C6:.5 F6:.5 A5:.5 C6:.5 F6:.5 A6:1 | G5:.5 C6:.5 E6:.5 G5:.5 C6:.5 E6:.5 G6:1 | B5:.5 D6:.5 G6:.5 F6:.5 E6:.5 D6:.5 B5:1 |"
          "A6:1 E6:.5 A6:.5 C7:1 A6:1 | A6:1 F6:.5 A6:.5 C7:1 A6:1 | G6:1 E6:.5 G6:.5 C7:1 G6:1 | G6:.5 A6:.5 B6:.5 G6:.5 B6:.5 D7:.5 G7:1")
    bp = [(i * .5, .35, 0 if i % 2 == 0 else 12) for i in range(8)]
    d1 = {KICK: [(0, 110), (1, 105), (2, 110), (3, 105)], HAT: [(i * .5 + .5, 65) for i in range(0, 8, 2)], CLAP: [(1, 80), (3, 85)]}
    t = 0
    s.arp(t, ["Am", "Am"], 1, 5, 70); s.drums(t, 2, {HAT: [(i * .5, 55) for i in range(8)]}, 0); t += 8
    s.arp(t, P, 1); s.bass(t, P, 2, bp); s.drums(t, 8, d1); s.mel(0, t, mA, 100, gate=.8); t += 32
    s.arp(t, P, 1, order=(0, 2, 1, 2)); s.bass(t, P, 2, bp); s.drums(t, 8, d1); s.mel(0, t, mB, 100, gate=.7); t += 32
    s.arp(t, P, 1); s.bass(t, P, 2, bp); s.drums(t, 8, d1); s.mel(0, t, mA, 105, gate=.8, double=(3, 12)); t += 32
    s.hit(t, "Am", (0, 1)); s.n(2, t, .6, 45, 115)
    s.write()


# ---------------------------------------------------------------- 5. Marimba pop
def marimba():
    s = Song("05_marimba_bounce", 156)
    s.inst(0, 12, 120)        # marimba
    s.inst(1, 108, 105, 40)   # kalimba
    s.inst(2, 38, 120)        # bajo sintetico
    s.inst(3, 114, 85, 90)    # steel drum
    s.inst(4, 12, 85, 90)
    s.inst(9, 0, 105)
    A = ["G", "Em", "C", "D"] * 2
    B = ["Em", "C", "G", "D"] * 2
    mA = ("B5:.75 B5:.75 D6:.5 B5:.5 G5:.5 A5:1 | B5:.75 B5:.75 E6:.5 B5:.5 G5:.5 A5:1 | C6:.75 C6:.75 E6:.5 C6:.5 G5:.5 A5:1 | D6:.75 D6:.75 F#6:.5 E6:.5 D6:.5 A5:1 |"
          "B5:.75 B5:.75 D6:.5 B5:.5 G5:.5 A5:1 | B5:.75 B5:.75 E6:.5 B5:.5 G5:.5 A5:1 | C6:.75 C6:.75 E6:.5 C6:.5 G5:.5 A5:1 | D6:.5 E6:.5 F#6:.5 A6:.5 G6:2")
    mB = ("G6:1 F#6:.5 E6:.5 D6:1 B5:1 | E6:1 D6:.5 C6:.5 G5:2 | D6:1 B5:.5 D6:.5 G6:1 D6:1 | F#6:.5 E6:.5 D6:.5 E6:.5 F#6:1 A6:1 |"
          "G6:1 F#6:.5 E6:.5 D6:1 B5:1 | E6:1 D6:.5 C6:.5 G5:2 | D6:1 B5:.5 D6:.5 G6:1 D6:1 | A5:.5 B5:.5 D6:.5 E6:.5 F#6:.5 A6:.5 D7:1")
    bp = [(0, .7, 0), (1.5, .4, 0), (2.5, .4, 7), (3, .7, 12)]
    d1 = {KICK: [(0, 115), (1.5, 95), (2.5, 100)], CLAP: [(1, 90), (3, 95)], HAT: [(i * .5, 50 + 20 * (i % 2)) for i in range(8)]}
    d2 = dict(d1); d2[COW] = [(.5, 50), (2, 55), (3.5, 50)]; d2[OHAT] = [(3.5, 60)]
    t = 0
    s.offbeat(t, ["G", "G"], 1, 5, 70, .5, .25, .2); s.drums(t, 2, {HAT: d1[HAT]}, 0); t += 8
    s.offbeat(t, A, 1, 5, 60, 1, .5); s.bass(t, A, 2, bp); s.drums(t, 8, d1); s.mel(0, t, mA, 108, gate=.7); t += 32
    s.offbeat(t, B, 1, 5, 60, 1, .5); s.bass(t, B, 2, bp); s.drums(t, 8, d2); s.mel(3, t, mB, 100, gate=.8, double=(0, 0)); t += 32
    s.offbeat(t, A, 1, 5, 60, 1, .5); s.bass(t, A, 2, bp); s.drums(t, 8, d2); s.mel(0, t, mA, 112, gate=.7, double=(3, 0)); s.arp(t, A, 4, 6, 40, .5); t += 32
    s.hit(t, "G", (0, 1)); s.n(2, t, .6, 43, 115)
    s.write()


# ---------------------------------------------------------------- 6. Circo loco
def circo():
    s = Song("06_circo_loco", 178)
    s.inst(0, 72, 115)        # piccolo
    s.inst(1, 21, 95, 45)     # acordeon
    s.inst(2, 58, 115)        # tuba
    s.inst(3, 13, 100, 85)    # xilofono
    s.inst(4, 56, 90, 80)     # trompeta
    s.inst(9, 0, 95)
    A = ["G", "G", "D7", "D7", "D7", "D7", "G", "G"]
    B = ["C", "G", "D7", "G", "C", "G", "D7", "G"]
    mA = ("G5:.5 B5:.5 D6:.5 B5:.5 G5:.5 B5:.5 D6:.5 B5:.5 | E6:.5 D6:.5 B5:.5 G5:.5 D6:1 r:1 | F#5:.5 A5:.5 C6:.5 A5:.5 F#5:.5 A5:.5 C6:.5 A5:.5 | D6:.5 C6:.5 A5:.5 F#5:.5 C6:1 r:1 |"
          "A5:.25 B5:.25 C6:.25 D6:.25 E6:.5 D6:.5 C6:.5 A5:.5 F#5:1 | D5:.5 F#5:.5 A5:.5 C6:.5 E6:.5 D6:.5 C6:.5 A5:.5 | B5:.5 D6:.5 G6:1 B5:.5 D6:.5 G6:1 | G6:.5 F#6:.5 E6:.5 D6:.5 G5:1 r:1")
    mB = ("E6:1 C6:.5 E6:.5 G6:1 E6:1 | D6:1 B5:.5 D6:.5 G6:1 D6:1 | C6:.5 D6:.5 C6:.5 A5:.5 F#5:.5 A5:.5 C6:.5 D6:.5 | B5:1 G5:1 G6:1 r:1 |"
          "E6:1 C6:.5 E6:.5 G6:1 E6:1 | D6:1 B5:.5 D6:.5 G6:1 D6:1 | C6:.5 D6:.5 E6:.5 F#6:.5 A6:.5 F#6:.5 D6:.5 C6:.5 | B5:.5 D6:.5 G6:.5 D6:.5 G6:1 r:1")
    d1 = {KICK: [(0, 105), (2, 100)], SNARE: [(1, 85), (3, 90)], HAT: [(i * .5, 50 + 20 * (i % 2)) for i in range(8)]}
    d2 = dict(d1); d2[CRASH] = []; d2[TAMB] = [(1, 70), (3, 70)]
    t = 0
    s.oompah(t, ["G", "G"], 2, 1); s.drums(t, 2, {SNARE: [(i * .5, 50 + i * 7) for i in range(8)]}, 0); t += 8
    s.oompah(t, A, 2, 1); s.drums(t, 8, d1); s.mel(0, t, mA, 105, gate=.6, double=(3, -12)); t += 32
    s.oompah(t, B, 2, 1); s.drums(t, 8, d2); s.mel(4, t, mB, 100, gate=.7, double=(3, 0)); t += 32
    s.oompah(t, A, 2, 1); s.drums(t, 8, d2); s.mel(0, t, mA, 110, gate=.6, double=(3, -12)); s.mel(4, t, mA, 80, gate=.5, tr=-12); t += 32
    s.hit(t, "G", (1, 4)); s.n(2, t, .6, 43, 115)
    s.write()


# ---------------------------------------------------------------- 7. Funky tonto
def funky():
    s = Song("07_funky_tonto", 116)
    s.inst(0, 87, 105)        # lead bass+lead
    s.inst(1, 7, 105, 45)     # clavinet
    s.inst(2, 36, 120)        # slap bass
    s.inst(3, 61, 100, 85)    # metales
    s.inst(4, 4, 80, 80)      # piano electrico
    s.inst(9, 0, 105)
    A = ["Em7", "Em7", "A7", "A7"] * 2
    B = ["C", "D", "Em", "Em", "C", "D", "B7", "B7"]
    CH["B7x"] = (0, 4, 7, 10)
    mA = ("E5:.5 G5:.5 r:.25 A5:.5 B5:.75 r:.5 D6:.5 B5:.5 | A5:.5 G5:.5 E5:.5 r:.5 G5:.5 A5:.5 E5:1 |"
          "E5:.5 G5:.5 r:.25 A5:.5 C#6:.75 r:.5 E6:.5 C#6:.5 | B5:.5 A5:.5 G5:.5 r:.5 A5:.5 B5:.5 A5:1 |"
          "E5:.5 G5:.5 r:.25 A5:.5 B5:.75 r:.5 D6:.5 B5:.5 | A5:.5 G5:.5 E5:.5 r:.5 G5:.5 A5:.5 E5:1 |"
          "E5:.5 G5:.5 r:.25 A5:.5 C#6:.75 r:.5 E6:.5 C#6:.5 | E6:.5 D6:.5 C#6:.5 B5:.5 A5:.5 G5:.5 E5:1")
    mB = ("E6:1.5 D6:.5 C6:1 G5:1 | F#6:1.5 E6:.5 D6:1 A5:1 | G6:.5 E6:.5 r:.5 G6:.5 E6:.5 r:.5 B5:1 | r:1 E5:.5 G5:.5 B5:.5 D6:.5 E6:1 |"
          "E6:1.5 D6:.5 C6:1 G5:1 | F#6:1.5 E6:.5 D6:1 A5:1 | F#6:.5 D#6:.5 B5:.5 D#6:.5 F#6:1 A6:1 | B6:.5 A6:.5 F#6:.5 D#6:.5 B5:1 r:1")
    bp = [(0, .4, 0), (.75, .2, 0), (1.5, .3, 12), (2, .3, 0), (2.75, .2, 10), (3.25, .2, 7), (3.5, .3, 10)]
    d1 = {KICK: [(0, 115), (.75, 85), (2.5, 105)], SNARE: [(1, 100), (3, 105)], HAT: [(i * .25, 40 + 25 * (i % 4 == 0) + 12 * (i % 2 == 0)) for i in range(16)]}
    d2 = dict(d1); d2[COW] = [(0, 55), (1.5, 50), (2, 55), (3.5, 50)]

    def clav(t, ch):
        for st, d, c in s.bars(t, ch):
            r, iv = chord(c)
            for k in (.5, 1.25, 1.75, 2.5, 3.25, 3.75):
                for x in iv[1:]:
                    s.n(1, st + k, .15, 60 + (r + x) % 12, 75)

    def stabs(t, ch):
        for st, d, c in s.bars(t, ch):
            r, iv = chord(c)
            for k in (0, 3.5):
                for x in iv:
                    s.n(3, st + k, .25, 60 + (r + x) % 12, 85)
    t = 0
    s.bass(t, ["Em7", "Em7"], 2, bp, 1); s.drums(t, 2, {HAT: d1[HAT], KICK: d1[KICK]}, 0); t += 8
    s.bass(t, A, 2, bp, 1); clav(t, A); s.drums(t, 8, d1); s.mel(0, t, mA, 100, gate=.8); t += 32
    s.bass(t, B, 2, bp, 1); clav(t, B); stabs(t, B); s.drums(t, 8, d2); s.mel(3, t, mB, 95, gate=.8, double=(0, 0)); t += 32
    s.bass(t, A, 2, bp, 1); clav(t, A); stabs(t, A); s.drums(t, 8, d2); s.mel(0, t, mA, 105, gate=.8, double=(4, 12)); t += 32
    s.hit(t, "Em", (1, 3)); s.n(2, t, .6, 28, 120)
    s.write()


if __name__ == "__main__":
    saltarin("saltarin_largo", "ABCBABCBC")
    for f in (saltarin, silbidito, sigiloso, arcade, marimba, circo, funky):
        f()
