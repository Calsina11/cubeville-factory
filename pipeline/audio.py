"""Narration: TTS per line, sped-up + pitched-up narrator, word timings, music + sfx mix."""
import os, re, subprocess, json, math, wave
import numpy as np

SR = 44100
SPEEDUP = float(os.environ.get("CUBE_SPEEDUP", "1.22"))   # narrator sped up + pitched up together (asetrate)
GAP = float(os.environ.get("CUBE_LINE_GAP", "0.14"))     # seconds between lines
# 15-dic, Bernat + the two script skills: the hits talk at 3.5-4.7 words/s with no dead air. Our voice already speaks at ~5 w/s,
# but every line kept ~0.8 s of silence around it (a third of the narration was silence: 3.3 w/s overall). Each line is now
# trimmed to the sound itself (TIGHT) and the only pause is GAP (+ pause_after / silent beats, which stay).
TIGHT = os.environ.get("CUBE_TIGHT", "1") == "1"
LEAD_KEEP, TAIL_KEEP = 0.03, 0.09


def sound_span(wav, thr="-40dB"):
    """(first, last) second with sound in a wav, from ffmpeg silencedetect; (0, duration) when nothing is found."""
    d = _dur(wav)
    try:
        err = subprocess.run(["ffmpeg", "-i", wav, "-af", f"silencedetect=n={thr}:d=0.08", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
    except Exception:
        return 0.0, d
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", err)]
    a, b = 0.0, d
    if st and st[0] <= 0.02 and en: a = en[0]
    if st and (len(en) < len(st) or en[-1] >= d - 0.02): b = st[-1]
    if b - a < 0.2: return 0.0, d
    return max(0.0, a), min(d, b)


def tighten(raw, tw, out):
    """Cut the silence before and after a line; word stamps move with it."""
    a, b = sound_span(raw); d = _dur(raw)
    a = max(0.0, a - LEAD_KEEP); b = min(d, b + TAIL_KEEP)
    if a < 0.02 and b > d - 0.02: return raw, tw
    _run(["ffmpeg", "-y", "-i", raw, "-ss", f"{a:.3f}", "-to", f"{b:.3f}", out])
    L = b - a
    tw2 = [(w, min(max(0.0, s0 - a), max(0.0, L - 0.05)), min(max(0.05, e0 - a), L)) for w, s0, e0 in tw] if tw else tw
    print(f"[tts] tight {os.path.basename(raw)}: {d:.2f}s -> {L:.2f}s", flush=True)
    return out, tw2


def _run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _dur(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(out.strip())


def speakable(text):
    """Normalise text for TTS (numbers like 4AM, symbols)."""
    t = text.replace("&", " and ").replace("%", " percent")
    t = re.sub(r"\b(\d+)\s*A\.?M\.?\b", r"\1 A M", t, flags=re.I)
    t = re.sub(r"\b(\d+)\s*P\.?M\.?\b", r"\1 P M", t, flags=re.I)
    return t


# ---------------------------------------------------------------- TTS backends
_kokoro = None


def tts_kokoro(text, out_wav, voice="am_puck"):
    """Returns word timestamps [(word, start, end)] in seconds of the raw audio (or None)."""
    global _kokoro
    from kokoro import KPipeline
    import soundfile as sf
    if _kokoro is None:
        _kokoro = KPipeline(lang_code="a")
    chunks, words, offset = [], [], 0.0
    for res in _kokoro(text, voice=voice, speed=1.0):
        audio = getattr(res, "audio", None)
        if audio is None: audio = res[2]
        a = audio.numpy() if hasattr(audio, "numpy") else np.asarray(audio)
        for tk in (getattr(res, "tokens", None) or []):
            st, en = getattr(tk, "start_ts", None), getattr(tk, "end_ts", None)
            if st is not None and en is not None and re.search(r"[A-Za-z0-9]", tk.text or ""):
                words.append((tk.text, offset + st, offset + en))
        chunks.append(a); offset += len(a) / 24000
    sf.write(out_wav, np.concatenate(chunks), 24000)
    return words or None


def tts_espeak(text, out_wav, voice="en-us"):
    _run(["espeak-ng", "-v", voice, "-s", "165", "-w", out_wav, text])


# ---------------------------------------------------------------- Gemini TTS (expressive, prompt-directed)
_gem_model = None
GEM_VOICE = os.environ.get("CUBE_VOICE", "Fenrir")   # elegida por Bernat (13/12)
DIRECTION = ("You are the narrator of a viral animated YouTube Short. Voice: a young teen boy, fast, punchy, "
             "deadpan comedic timing, clear articulation, lively and expressive (never monotone). ")


def _gem_pick(key):
    global _gem_model
    if _gem_model: return _gem_model
    import urllib.request
    want = os.environ.get("CUBE_TTS_MODEL")
    try:
        r = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                   headers={"x-goog-api-key": key})
        names = [m["name"].split("/")[-1] for m in json.load(urllib.request.urlopen(r, timeout=60)).get("models", [])]
    except Exception as e:
        print("[tts] list models failed", e); names = []
    tts_models = [n for n in names if "tts" in n]
    pref = [n for n in tts_models if "flash" in n and "lite" not in n] or tts_models
    _gem_model = want or (sorted(pref)[-1] if pref else "gemini-2.5-flash-preview-tts")
    print("[tts] gemini model:", _gem_model, "| available:", tts_models)
    return _gem_model


def tts_gemini(text, out_wav, delivery=""):
    import urllib.request, base64, time as _t
    key = os.environ["GEMINI_API_KEY"]
    model = _gem_pick(key)
    prompt = DIRECTION + (f"Delivery for this line: {delivery}. " if delivery else "") + f"Say: {text}"
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": GEM_VOICE}}}}}
    last = None
    for attempt in range(5):
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                       data=json.dumps(body).encode(),
                                       headers={"Content-Type": "application/json", "x-goog-api-key": key})
            j = json.load(urllib.request.urlopen(r, timeout=120))
            part = j["candidates"][0]["content"]["parts"][0]["inlineData"]
            pcm = base64.b64decode(part["data"])
            rate = int(re.search(r"rate=(\d+)", part.get("mimeType", "")).group(1)) if "rate=" in part.get("mimeType", "") else 24000
            with wave.open(out_wav, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
            return
        except Exception as e:
            last = e; _t.sleep(4 * (attempt + 1))
    raise RuntimeError(f"gemini tts failed: {last}")


# ---------------------------------------------------------------- Gemini: whole story in ONE request (avoids 429 rate limits)
BED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "music")
GEM_SPEED = float(os.environ.get("CUBE_SPEEDUP_GEMINI", "1.10"))
GEM_PITCH = float(os.environ.get("CUBE_PITCH_GEMINI", "1.15"))     # 15-dic, Bernat: "la voz un poco más aguda" (was = speed, 1.10): +0.8 semitones, same speed


def _gem_request(prompt, out_wav, tries=4):
    import urllib.request, base64, time as _t
    key = os.environ["GEMINI_API_KEY"]
    model = _gem_pick(key)
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": GEM_VOICE}}}}}
    last = None
    for attempt in range(tries):
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                       data=json.dumps(body).encode(),
                                       headers={"Content-Type": "application/json", "x-goog-api-key": key})
            j = json.load(urllib.request.urlopen(r, timeout=300))
            part = j["candidates"][0]["content"]["parts"][0]["inlineData"]
            pcm = base64.b64decode(part["data"])
            m = re.search(r"rate=(\d+)", part.get("mimeType", ""))
            with wave.open(out_wav, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(m.group(1)) if m else 24000); w.writeframes(pcm)
            return
        except Exception as e:
            last = e
            wait = 65 if "429" in str(e) else 6 * (attempt + 1)
            print(f"[tts] gemini attempt {attempt + 1} failed ({e}); retry in {wait}s"); _t.sleep(wait)
    raise RuntimeError(f"gemini tts failed: {last}")


def _whisper_words(wav):
    from faster_whisper import WhisperModel
    m = WhisperModel(os.environ.get("CUBE_WHISPER", "base.en"), device="cpu", compute_type="int8")
    pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", wav, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"])
    segs, _ = m.transcribe(np.frombuffer(pcm, np.float32).copy(), word_timestamps=True, language="en", vad_filter=False, beam_size=1)
    return [(w.word.strip(), w.start, w.end) for s in segs for w in (s.words or [])]


def _seq_align(script_words, heard):
    """Global alignment (difflib) of script words to heard words. Returns [(s,e)] per script word (monotonic)."""
    import difflib
    norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())
    A = [norm(w) for w in script_words]; B = [norm(h[0]) for h in heard]
    out = [None] * len(A)
    for blk in difflib.SequenceMatcher(None, A, B, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            out[blk.a + k] = (heard[blk.b + k][1], heard[blk.b + k][2])
    print(f"[tts] aligned {sum(1 for o in out if o)}/{len(A)} words")
    # interpolate gaps
    n = len(out); known = [i for i in range(n) if out[i]]
    if not known: return None
    for i in range(n):
        if out[i]: continue
        a = max([k for k in known if k < i], default=None); b = min([k for k in known if k > i], default=None)
        if a is None: s = max(0.0, out[b][0] - 0.3 * (b - i)); out[i] = (s, s + 0.25)
        elif b is None: s = out[a][1] + 0.3 * (i - a); out[i] = (s, s + 0.25)
        else:
            t0, t1 = out[a][1], out[b][0]; f = (i - a) / (b - a); s = t0 + (t1 - t0) * f
            out[i] = (s, s + max(0.08, (t1 - t0) / (b - a) * 0.9))
    return out


def gemini_story_segments(story, workdir):
    """One TTS call for the whole script; split back into per-line wavs + word stamps (relative to each piece)."""
    lines = story["lines"]
    notes = "\n".join(f"- Line {i + 1}: {l.get('delivery') or 'natural, punchy'}" for i, l in enumerate(lines))
    transcript = "\n".join(speakable(l["text"]) for l in lines)
    prompt = (DIRECTION + "\n### DIRECTOR'S NOTES (never read these aloud)\n"
              "Perform it like a storyteller hooking a viewer: build suspense, land punchlines, sound amazed, shocked "
              "or sarcastic where it fits, with a short beat between lines. Per-line acting cues:\n" + notes +
              "\n\n### TRANSCRIPT (read ONLY this text, exactly once, nothing else)\n" + transcript)
    full = os.path.join(workdir, "gemini_full.wav")
    _gem_request(prompt, full)
    heard = _whisper_words(full)
    print("[tts] heard:", " ".join(h[0] for h in heard)[:1500])
    words, owner = [], []
    for i, l in enumerate(lines):
        for w in l["text"].split(): words.append(w); owner.append(i)
    st = _seq_align(words, heard)
    if not st: raise RuntimeError("alignment failed")
    total = _dur(full); res = []
    spans = []
    for i in range(len(lines)):
        idx = [k for k in range(len(words)) if owner[k] == i]
        spans.append((st[idx[0]][0], st[idx[-1]][1]) if idx else None)
    n = len(lines)
    if any(sp is None for sp in spans): raise RuntimeError("line not aligned")
    # cut points between consecutive lines, forced strictly increasing (min 0.35 s per line)
    cuts = [0.0]
    for i in range(1, n):
        c = (spans[i - 1][1] + spans[i][0]) / 2
        cuts.append(c)
    cuts.append(total)
    for i in range(1, n + 1):
        if cuts[i] < cuts[i - 1] + 0.35: cuts[i] = cuts[i - 1] + 0.35
    if cuts[n] > total + 0.01: raise RuntimeError("alignment not monotonic")
    for i, l in enumerate(lines):
        s0, e0 = spans[i]
        a = max(cuts[i], s0 - 0.12); b = min(cuts[i + 1], max(e0 + 0.18, a + 0.35))
        if not (cuts[i] <= a < b <= cuts[i + 1] + 1e-6): a, b = cuts[i], cuts[i + 1]
        raw = os.path.join(workdir, f"line{i:02d}_raw.wav")
        _run(["ffmpeg", "-y", "-i", full, "-ss", f"{a:.3f}", "-to", f"{b:.3f}", raw])
        tw = [(words[k], max(0.0, st[k][0] - a), max(0.05, st[k][1] - a)) for k in range(len(words)) if owner[k] == i]
        res.append((raw, tw))
    print(f"[tts] gemini single-call OK: {total:.1f}s audio, {len(heard)} words heard / {len(words)} script")
    return res


def tts(text, out_wav, backend, delivery=""):
    if backend == "gemini":
        try:
            tts_gemini(text, out_wav, delivery)
            return None
        except Exception as e:
            print("[tts] gemini failed, falling back to kokoro:", e)
            backend = "kokoro"
    if backend == "kokoro":
        try:
            return tts_kokoro(text, out_wav)
        except Exception as e:  # voice name changes etc. -> fallback voice, then espeak
            print("[tts] kokoro failed:", e)
            try:
                return tts_kokoro(text, out_wav, voice="am_michael")
            except Exception as e2:
                print("[tts] kokoro fallback failed:", e2)
                # 17-dic (run 50111640402): torch 2.16.0 broke Kokoro and a whole video was narrated by espeak (robot voice)
                if os.environ.get("CV_TTS_STRICT") == "1": raise RuntimeError(f"kokoro voice failed and CV_TTS_STRICT=1 (no robot fallback): {e2!r}")
    tts_espeak(text, out_wav)
    return None


def align(text, tts_words, start, dur):
    """Map our caption words onto TTS word timestamps (already scaled); fallback to estimated timing."""
    words = text.split()
    if not tts_words:
        return word_times(text, start, dur)
    norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())
    out, j = [], 0
    for w in words:
        key = norm(w); hit = None
        for k in range(j, min(j + 4, len(tts_words))):
            tw = norm(tts_words[k][0])
            if tw and (tw == key or key.startswith(tw) or tw.startswith(key)):
                hit = k; break
        if hit is None:
            return word_times(text, start, dur)
        # merge following TTS tokens that belong to the same caption word (e.g. "four A M" -> "4AM")
        s_, e_ = tts_words[hit][1], tts_words[hit][2]; j = hit + 1
        out.append({"w": w, "start": round(start + s_, 3), "end": round(start + e_, 3)})
    for k in range(len(out) - 1):  # no gaps: each word stays until the next one starts
        out[k]["end"] = max(out[k]["end"], out[k + 1]["start"])
    return out


# ---------------------------------------------------------------- narration
def _syll(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w: return 1
    v = re.findall(r"[aeiouy]+", w)
    n = len(v) - (1 if w.endswith("e") and len(v) > 1 else 0)
    return max(1, n)


def word_times(text, start, dur):
    """Distribute words over the line duration, weighted by syllables (+ pauses after punctuation)."""
    words = text.split()
    weights = []
    for w in words:
        wt = _syll(w) + 0.6
        if re.search(r"[.,!?…]$", w): wt += 1.2
        weights.append(wt)
    tot = sum(weights); t = start; out = []
    lead = min(0.06, dur * 0.05); t += lead; usable = dur - lead * 2
    for w, wt in zip(words, weights):
        d = usable * wt / tot
        out.append({"w": w, "start": round(t, 3), "end": round(t + d * 0.92, 3)})
        t += d
    return out


def narrate(story, workdir, backend="espeak"):
    """Creates narration.wav and returns timeline: per line start/end + words."""
    os.makedirs(workdir, exist_ok=True)
    parts, timeline, t = [], [], 0.0
    pre, speed = None, SPEEDUP
    if backend == "gemini":
        try:
            pre = gemini_story_segments(story, workdir); speed = GEM_SPEED
        except Exception as e:
            print("[tts] gemini story failed, falling back to kokoro:", e); backend = "kokoro"
    for i, line in enumerate(story["lines"]):
        raw = os.path.join(workdir, f"line{i:02d}_raw.wav")
        fast = os.path.join(workdir, f"line{i:02d}.wav")
        if pre:
            raw, tw = pre[i]
        else:
            tw = tts(speakable(line["text"]), raw, backend, line.get("delivery", ""))
        if TIGHT:      # every backend: Kokoro lines also carried ~0.8 s of silence each (ci 49653629403: 15 pauses > 0.8 s)
            try: raw, tw = tighten(raw, tw, os.path.join(workdir, f"line{i:02d}_tight.wav"))
            except Exception as e: print("[tts] tighten failed, keeping the raw line:", e)
        trim = "" if tw else ("silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:"
                              "stop_threshold=-45dB:stop_duration=0.25,")
        # speed + pitch: asetrate raises both, atempo then gives back the speed we want, so the pitch can be set on its own
        pitch = GEM_PITCH if speed == GEM_SPEED and backend == "gemini" else speed
        _run(["ffmpeg", "-y", "-i", raw, "-af",
              f"{trim}aresample=44100,asetrate={int(44100 * pitch)},aresample=44100,atempo={speed / pitch:.4f},"
              f"highpass=f=90,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,volume=1.6",
              "-ac", "2", fast])
        d = _dur(fast)
        pause = GAP + float(line.get("pause_after", 0))
        timeline.append({"i": i, "start": round(t, 3), "end": round(t + d, 3), "speech_end": round(t + d, 3),
                         "words": align(line["text"], [(w, s / speed, e / speed) for w, s, e in tw] if tw else None, t, d),
                         "silence": bool(line.get("silence")),
                         "pause": pause})
        parts.append((fast, pause)); t += d + pause
    # concat with gaps
    lst = os.path.join(workdir, "concat.txt"); sil = os.path.join(workdir, "sil.wav")
    with open(lst, "w") as f:
        for i, (p, pause) in enumerate(parts):
            s = os.path.join(workdir, f"gap{i:02d}.wav")
            _run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo", "-t", f"{pause:.3f}", s])
            f.write(f"file '{os.path.abspath(p)}'\nfile '{os.path.abspath(s)}'\n")
    out = os.path.join(workdir, "narration.wav")
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-ar", "44100", "-ac", "2", out])
    total = _dur(out)
    for k, seg in enumerate(timeline):  # each line's visual segment lasts until the next line starts
        seg["end"] = timeline[k + 1]["start"] if k + 1 < len(timeline) else round(total + 0.5, 3)
    json.dump(timeline, open(os.path.join(workdir, "timeline.json"), "w"), indent=1)
    return out, timeline, total


# ---------------------------------------------------------------- music (procedural, royalty-free by construction)
def _env(n, a=0.002, d=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


MOODS = ["upbeat", "silly", "tense", "epic", "chill"]
# Each mood is a different groove so consecutive videos never share the same backing track
# (YouTube "inauthentic content": templated, repetitive uploads lose monetization).
STYLES = {
    "upbeat": dict(bpm=(106, 118), scale=[0, 2, 4, 5, 7, 9, 11], mel=[0, 2, 4, 7, 9], kick=(0, 6, 10), snare=(4, 12), hat=2,
                   bass=(0, 3, 8, 11), lead="pluck", swing=0.0, progs=[[0, 5, 3, 4], [0, 4, 5, 3], [3, 4, 0, 0]]),
    "silly": dict(bpm=(118, 130), scale=[0, 2, 4, 5, 7, 9, 11], mel=[0, 4, 7, 9, 12], kick=(0, 8), snare=(4, 12), hat=2,
                  bass=(0, 8), oompah=True, lead="marimba", swing=0.0, progs=[[0, 4, 0, 4], [0, 3, 4, 0], [0, 0, 3, 4]]),
    "tense": dict(bpm=(84, 94), scale=[0, 2, 3, 5, 7, 8, 10], mel=[0, 3, 5, 7, 10], kick=(0, 10), snare=(8,), hat=4,
                  bass=(0, 6, 8, 14), lead="pizz", swing=0.0, progs=[[0, 0, 5, 4], [0, 5, 0, 6], [0, 3, 5, 4]]),
    "epic": dict(bpm=(94, 104), scale=[0, 2, 3, 5, 7, 8, 10], mel=[0, 3, 7, 10, 12], kick=(0, 3, 8, 11), snare=(4, 12), hat=2,
                 bass=(0, 2, 4, 6, 8, 10, 12, 14), lead="square", swing=0.0, pad=True, progs=[[0, 5, 2, 6], [0, 6, 5, 4], [5, 6, 0, 0]]),
    "chill": dict(bpm=(86, 96), scale=[0, 2, 4, 5, 7, 9, 11], mel=[0, 2, 4, 7, 9, 11], kick=(0, 7, 10), snare=(4, 12), hat=2,
                  bass=(0, 7, 10), lead="keys", swing=0.12, pad=True, progs=[[1, 4, 0, 5], [3, 2, 1, 4], [0, 5, 3, 4]]),
}


def _lead(kind, f, L, rnd):
    ts = np.arange(L) / SR
    if kind == "marimba":
        return (np.sin(2 * np.pi * f * ts) + 0.25 * np.sin(2 * np.pi * f * 3.98 * ts) * np.exp(-ts * 40)) * _env(L, 0.001, 0.07)
    if kind == "pizz":
        return (np.sin(2 * np.pi * f * ts) + 0.5 * np.sin(4 * np.pi * f * ts) + 0.2 * np.sin(6 * np.pi * f * ts)) * _env(L, 0.001, 0.05) * 0.8
    if kind == "square":
        sq = np.tanh(4 * np.sin(2 * np.pi * f * ts)) * 0.45 + 0.3 * np.tanh(4 * np.sin(2 * np.pi * f * 1.005 * ts))
        return sq * _env(L, 0.005, 0.22) * 0.55
    if kind == "keys":
        return (np.sin(2 * np.pi * f * ts) + 0.6 * np.sin(2 * np.pi * f * 1.003 * ts) + 0.15 * np.sin(4 * np.pi * f * ts)) * _env(L, 0.004, 0.35) * 0.6
    return (np.sin(2 * np.pi * f * ts) + 0.35 * np.sin(4 * np.pi * f * ts)) * _env(L, 0.002, 0.12)


def _bell(f, L, decay=0.55):
    """Glockenspiel / music-box tone: inharmonic partials (1, 2.76, 5.40, 8.93) with fast-dying overtones."""
    ts = np.arange(L) / SR
    sig = np.sin(2 * np.pi * f * ts) * np.exp(-ts / decay)
    for ratio, amp, d in ((2.76, 0.42, 0.16), (5.40, 0.22, 0.06), (8.93, 0.10, 0.025)):
        if f * ratio < SR / 2 - 500:
            sig += amp * np.sin(2 * np.pi * f * ratio * ts) * np.exp(-ts / d)
    return sig * np.minimum(1, ts / 0.0015)


def _pizz(f, L):
    ts = np.arange(L) / SR
    return (np.sin(2 * np.pi * f * ts) + 0.45 * np.sin(4 * np.pi * f * ts) + 0.18 * np.sin(6 * np.pi * f * ts)) * _env(L, 0.002, 0.085)


def _flute(f, L, rnd):
    ts = np.arange(L) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * ts)
    breath = rnd.standard_normal(L) * 0.03
    sig = np.sin(2 * np.pi * f * vib * ts) + 0.12 * np.sin(4 * np.pi * f * ts) + breath
    return sig * np.minimum(1, ts / 0.02) * np.exp(-ts / 0.16)


def _music_whimsy(duration, seed, bpm=None, silences=()):
    """'tin-tin-tin' carousel music (the vibe of the viral block-town shorts, composed from scratch, royalty-free):
    staccato glockenspiel melody (from the first beat: the hook needs music) over an oom-pah pizzicato bass, woodblock on 2 and 4, a flute answer that enters
    after 4 bars, sections A A' B A with a new layer every 4 bars (library/render_techniques.md, 14-dic: pizzicato +
    mallets, ~90-110 BPM, space between notes, loopable)."""
    rnd = np.random.default_rng(seed + 7)
    bpm = bpm or int(rnd.integers(96, 113))
    beat = 60 / bpm; e8 = beat / 2
    n = int((duration + 1) * SR); mix = np.zeros((n, 2))
    scale = [0, 2, 4, 5, 7, 9, 11]
    root = 261.63 * 2 ** (int(rnd.integers(-3, 5)) / 12)          # C4 +- a few semitones
    progs = [[0, 3, 4, 0], [0, 5, 3, 4], [0, 4, 5, 3], [0, 3, 0, 4]]
    prog = progs[int(rnd.integers(0, len(progs)))]
    def add(sig, start, pan=0.0, gain=1.0):
        i = int(start * SR); j = min(n, i + len(sig))
        if i >= n or j <= i: return
        s = sig[: j - i] * gain
        mix[i:j, 0] += s * (1 - max(0, pan)); mix[i:j, 1] += s * (1 + min(0, pan))
    def deg2f(deg, octv=0):
        return root * 2 ** (octv + (scale[deg % 7] + 12 * (deg // 7)) / 12)
    # --- compose a 2-bar motif (16 eighth-note slots): chord tones on beats, steps in between, rests for air
    def motif(chord, rng, density=0.62):
        out, cur = [], chord + 2 * int(rng.integers(0, 3))
        for s in range(16):
            strong = s % 4 == 0
            if not strong and rng.random() > density: out.append(None); continue
            if strong:
                cur = chord + 2 * int(rng.integers(0, 3)) + (7 if rng.random() < 0.25 else 0)
            else:
                cur += int(rng.choice([-1, 1, 1, 2, -2]))
            out.append(cur)
        out[-1] = None; out[-2] = None if rng.random() < 0.5 else out[-2]   # breathe at the end of the phrase
        return out
    mrng = np.random.default_rng(seed + 11)
    A = motif(0, mrng); B = motif(2, mrng, 0.5)        # played transposed along the progression
    A2 = list(A); A2[12] = 0; A2[13:] = [None] * 3                   # answer phrase resolves on the tonic
    phrases = [A, A2, B, A2]                                         # 8 bars = 4 two-bar phrases
    wb_len = int(0.05 * SR); tw = np.arange(wb_len) / SR
    woodblock = np.sin(2 * np.pi * 1750 * tw) * np.exp(-tw * 90) + 0.4 * np.sin(2 * np.pi * 2600 * tw) * np.exp(-tw * 140)
    sh_len = int(0.05 * SR); shaker = np.diff(np.concatenate([[0], rnd.standard_normal(sh_len)])) * _env(sh_len, 0.004, 0.012)
    t0, slot = 0.0, 0
    while t0 < duration + 0.5:
        bar = slot // 8; pos = slot % 8                              # 8 eighths per bar
        chord = prog[bar % 4]; section = (bar // 4) % 4              # new layer every 4 bars
        swing = e8 * 0.08 if pos % 2 else 0.0
        t = t0 + swing
        # oom-pah: low pizz root on 1, fifth on 3; light high chord stab on 2 and 4
        if pos in (0, 4):
            add(_pizz(deg2f(chord + (4 if pos == 4 else 0), -2), int(beat * 0.6 * SR)), t, pan=-0.1, gain=0.5)
        if pos in (2, 6):
            for k in (0, 2, 4):
                add(_pizz(deg2f(chord + k, -1), int(beat * 0.4 * SR)), t, pan=0.15, gain=0.11)
            add(woodblock, t, pan=0.35, gain=0.16 if section else 0.1)
        add(shaker, t, pan=-0.3, gain=(0.07 if pos % 2 else 0.1) * (1.0 if section else 0.6))
        if bar % 4 == 3 and pos == 7:                               # 'tin' pickup into the next phrase
            add(_bell(deg2f(4, 2), int(0.4 * SR), 0.2), t, pan=0.25, gain=0.12)
        # glockenspiel melody (2-bar phrases)
        ph = phrases[(bar // 2) % 4]; note = ph[(bar % 2) * 8 + pos]
        if note is not None:
            octv = 1 if section != 2 else 2
            add(_bell(deg2f(note + chord, octv), int(0.9 * SR)), t, pan=rnd.uniform(-0.2, 0.2), gain=0.26)
            if section == 3 and pos % 2 == 0:                       # octave sparkle on the last section
                add(_bell(deg2f(note, octv + 1), int(0.5 * SR), 0.25), t, pan=0.3, gain=0.07)
        # flute answers in the gaps of the melody from bar 4 on
        if bar >= 4 and section in (1, 3) and note is None and pos % 2 == 0 and rnd.random() < 0.55:
            add(_flute(deg2f(chord + 2 * int(rnd.integers(0, 3)), 1), int(e8 * 1.6 * SR), rnd), t, pan=-0.25, gain=0.12)
        slot += 1; t0 += e8
    return mix, n


ONSET_HOP = 256; ONSET_SR = 22050
_ONSETS = {}


def bed_onsets(path):
    """Onset-strength envelope of the music bed (spectral flux on a log spectrum, 11.6 ms per value, max = 1), cached."""
    if path in _ONSETS: return _ONSETS[path]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(ONSET_SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32); h = ONSET_HOP; n = len(x) // h
    win = np.lib.stride_tricks.sliding_window_view(np.pad(x, (512, 512)), 1024)[::h][:n] * np.hanning(1024)
    L = np.log1p(10 * np.abs(np.fft.rfft(win, axis=1)))
    E = np.r_[0.0, np.maximum(0, np.diff(L, axis=0)).sum(1)]
    E = np.maximum.reduce([E, np.r_[0, E[:-1]], np.r_[E[1:], 0]])      # +-1 hop of tolerance (~12 ms: inside one video frame)
    _ONSETS[path] = E / max(1e-9, E.max())
    return _ONSETS[path]


def beat_offset(path, hits, silences=(), search=1.5):
    """17-dic 22h: cut ON the beat. The bed is fixed (Bernat's 'Saltarín'), but where it starts is free: try every start
    offset in the first `search` s of the track (~1 bar) and keep the one whose strongest onsets fall on the edit's key
    instants (hits = [(t, weight)]: the hook thump (weight >= 3 = must stay on an onset), whip/zoom cuts, plain cuts). Skipping < 1 bar keeps the track's
    shape. Returns (offset_s, score, score_at_0, on_beat, n_hits)."""
    E = bed_onsets(path); fps = ONSET_SR / ONSET_HOP; N = len(E)
    hits = [(t, w) for t, w in hits if t >= 0 and not any(a - 0.05 <= t <= b + 0.05 for a, b in silences)]
    if not hits or N < 10: return 0.0, 0.0, 0.0, 0, len(hits)
    idx = np.array([t * fps for t, _ in hits]); w = np.array([w for _, w in hits])
    def score(k):
        return float((E[((idx + k).round().astype(int)) % N] * w).sum())
    ks = np.arange(0, int(search * fps)); sc = np.array([score(k) for k in ks])
    must = idx[w >= 3]       # weight >= 3 (the hook thump) must stay ON an onset: only offsets that keep it compete
    if len(must):
        ok = np.array([all(E[int(round(m + k)) % N] >= 0.35 for m in must) for k in ks])
        if ok.any(): sc = np.where(ok, sc, -1.0)
    best = int(ks[int(np.argmax(sc))])
    if sc[best] < sc[0] * 1.05 and sc[0] >= 0: best = 0       # not worth moving the start
    on = int((E[((idx + best).round().astype(int)) % N] >= 0.35).sum())
    return best / fps, float(sc[best]), float(score(0)), on, len(hits)


def music(duration, out_wav, seed=0, bpm=None, silences=(), mood=None, hits=()):
    bed = next((os.path.join(BED_DIR, f) for f in sorted(os.listdir(BED_DIR)) if f.startswith("bed.")), None) if os.path.isdir(BED_DIR) else None
    if bed:      # a fixed licensed/free track chosen by the owner: loop it to length, duck it to silence where the edit asks for it
        vol = "".join(f",volume=enable='between(t,{a:.2f},{b:.2f})':volume=0" for a, b in silences)
        off = 0.0
        if hits and os.environ.get("CV_BEATSYNC", "1") == "1":
            try:
                off, s1, s0, on, nh = beat_offset(bed, hits, silences)
                print(f"[audio] beat sync: bed starts at {off:.3f} s (score {s0:.2f} -> {s1:.2f}, {on}/{nh} key cuts on an onset)")
            except Exception as e:
                print("[audio] beat sync skipped:", e); off = 0.0
        # the offset is cut with atrim AFTER the loop, so a wrap still restarts at the track's real beginning
        _run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", bed, "-af",
              f"atrim=start={off:.4f}:duration={duration:.2f},asetpts=PTS-STARTPTS,aresample=44100,loudnorm=I=-20:TP=-2{vol},afade=t=in:d=0.15",
              "-t", f"{duration:.2f}", "-ac", "2", out_wav])
        return out_wav
    rnd = np.random.default_rng(seed)
    if mood not in STYLES and mood != "whimsy":     # no mood given: the 'tin-tin' carousel is the house sound (2 in 7)
        mood = (MOODS + ["whimsy", "whimsy"])[int(rnd.integers(0, len(MOODS) + 2))]
    if mood == "whimsy":
        mix, n = _music_whimsy(duration, seed, bpm, silences)
        for a, b in silences:
            i, j = int(max(0, a) * SR), int(b * SR)
            fade = int(0.08 * SR)
            mix[i:j] *= 0.0
            if j + fade < n: mix[j:j + fade] *= np.linspace(0, 1, fade)[:, None]
        mix /= max(1e-6, np.abs(mix).max()) / 0.8
        _write(out_wav, mix[: int(duration * SR)])
        return out_wav
    mood = mood if mood in STYLES else MOODS[int(rnd.integers(0, len(MOODS)))]
    st = STYLES[mood]
    bpm = bpm or int(rnd.integers(st["bpm"][0], st["bpm"][1] + 1))
    beat = 60 / bpm; n = int((duration + 1) * SR)
    mix = np.zeros((n, 2))
    scale = st["scale"]; keys = st["mel"]
    root = 220 * 2 ** (rnd.integers(-4, 4) / 12)
    prog = st["progs"][int(rnd.integers(0, len(st["progs"])))]
    def add(sig, start, pan=0.0, gain=1.0):
        i = int(start * SR); j = min(n, i + len(sig))
        if i >= n or j <= i: return
        s = sig[: j - i] * gain
        mix[i:j, 0] += s * (1 - max(0, pan)); mix[i:j, 1] += s * (1 + min(0, pan))
    def note(deg, octv=0):
        return root * 2 ** (octv + (scale[deg % 7] + 12 * (deg // 7)) / 12)
    kick_len = int(0.35 * SR); tt = np.arange(kick_len) / SR
    kick = np.sin(2 * np.pi * (50 + 90 * np.exp(-tt * 30)) * tt) * _env(kick_len, 0.001, 0.16 if mood == "epic" else 0.12)
    snare_len = int(0.25 * SR)
    snare = (rnd.standard_normal(snare_len) * 0.6 + np.sin(2 * np.pi * 190 * np.arange(snare_len) / SR) * 0.4) * _env(snare_len, 0.001, 0.07)
    if mood in ("chill", "tense"):   # rim/clap-like, softer
        snare = rnd.standard_normal(snare_len) * _env(snare_len, 0.001, 0.03) * 0.7
    hat_len = int(0.06 * SR); hat = rnd.standard_normal(hat_len) * _env(hat_len, 0.0005, 0.015)
    hat = np.diff(np.concatenate([[0], hat]))  # crude highpass
    # a short motif repeated with variation sounds composed, not random
    motif = [(p, int(rnd.integers(0, len(keys)))) for p in sorted(rnd.choice(16, size=int(rnd.integers(4, 7)), replace=False))]
    t0 = 0.0; step = 0
    while t0 < duration + 0.5:
        bar = step // 16; pos = step % 16
        t = t0 + (beat / 4 * st["swing"] if pos % 2 else 0.0)
        deg = prog[bar % 4]
        if pos in st["kick"]: add(kick, t, gain=0.95 if mood == "epic" else 0.9)
        if pos in st["snare"]: add(snare, t, gain=0.45)
        if pos % st["hat"] == 0: add(hat, t, pan=0.3, gain=0.25 if pos % 4 else 0.35)
        if pos in st["bass"]:
            f = note(deg, -1) * (1.5 if st.get("oompah") and pos == 8 else 1.0)
            L = int(beat * (0.3 if mood in ("silly", "tense") else 0.45) * SR); ts = np.arange(L) / SR
            bass = np.tanh(2.2 * np.sin(2 * np.pi * f * ts)) * _env(L, 0.004, 0.18)
            add(bass, t, gain=0.32)
        if st.get("pad") and pos == 0:   # soft chord bed, one per bar
            L = int(beat * 4 * SR); ts = np.arange(L) / SR
            ch = sum(np.sin(2 * np.pi * note(deg + k) * ts) for k in (0, 2, 4)) / 3
            add(ch * np.minimum(1, ts / 0.3) * np.exp(-ts * 0.6), t, gain=0.09)
        for mp, mk in motif:
            if mp == pos and (bar % 4 != 3 or rnd.random() < 0.5):
                k = keys[(mk + (bar % 2) * (1 if rnd.random() < 0.3 else 0)) % len(keys)]
                f = root * 2 * 2 ** ((k + scale[deg % 7]) / 12)
                add(_lead(st["lead"], f, int(0.35 * SR), rnd), t, pan=rnd.uniform(-0.4, 0.4), gain=0.24 if st["lead"] in ("marimba", "pizz") else 0.16)
        step += 1; t0 += beat / 4
    # drop-outs (silence moments)
    for a, b in silences:
        i, j = int(max(0, a) * SR), int(b * SR)
        fade = int(0.08 * SR)
        mix[i:j] *= 0.0
        if j + fade < n: mix[j:j + fade] *= np.linspace(0, 1, fade)[:, None]
    mix /= max(1e-6, np.abs(mix).max()) / 0.8
    mix = mix[: int(duration * SR)]
    _write(out_wav, mix)
    return out_wav


def sfx_punch(out_wav):
    """Low thump + click for the moment the opening punch-in lands (sound hook at ~0.4 s)."""
    L = int(0.32 * SR); t = np.arange(L) / SR
    body = np.sin(2 * np.pi * (48 + 110 * np.exp(-t * 35)) * t) * np.exp(-t * 11)
    click = np.random.default_rng(1).standard_normal(L) * np.exp(-t * 400) * 0.35
    sig = np.tanh(1.6 * (body + click)) * 0.8
    _write(out_wav, np.stack([sig, sig], 1)); return out_wav


def sfx_whoosh(out_wav, seed=0):
    rnd = np.random.default_rng(seed); L = int(0.45 * SR); t = np.arange(L) / SR
    noise = rnd.standard_normal(L)
    # moving bandpass approximation: modulate with sweeping sine
    sweep = np.sin(2 * np.pi * (300 + 2500 * t / t[-1]) * t)
    sig = noise * sweep * np.sin(np.pi * t / t[-1]) ** 2 * 0.25
    _write(out_wav, np.stack([sig, sig], 1)); return out_wav


def sfx_swell(out_wav, dur=1.1, seed=0):
    """18-dic: rising 'vertigo' swell under the dolly-zoom shot (plan._vertigo): airy noise + a tone gliding up a fifth,
    swelling in like a reversed cymbal and cut short with a 60 ms fade, so it peaks as the dolly zoom settles."""
    rnd = np.random.default_rng(seed + 7); L = int(dur * SR); t = np.arange(L) / SR; x = t / t[-1]
    env = x ** 2.2 * np.minimum(1.0, (t[-1] - t) / 0.06)
    noise = rnd.standard_normal(L); noise = noise - 0.85 * np.concatenate([[0], noise[:-1]])      # brighter as it rises
    f = 220 * 1.5 ** x; ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) * 0.5 + np.sin(2 * ph) * 0.2 + np.sin(3.01 * ph) * 0.1
    sig = (noise * 0.18 * (0.4 + 0.6 * x) + tone * 0.35) * env
    left = sig * (1 - 0.15 * x); right = sig * (1 - 0.15 * (1 - x))
    _write(out_wav, np.stack([left, right], 1)); return out_wav


def sfx_boom(out_wav):
    L = int(0.9 * SR); t = np.arange(L) / SR
    sig = np.sin(2 * np.pi * (40 + 60 * np.exp(-t * 8)) * t) * np.exp(-t * 4) * 0.9
    _write(out_wav, np.stack([sig, sig], 1)); return out_wav


def sfx_ding(out_wav):
    L = int(1.2 * SR); t = np.arange(L) / SR
    sig = sum(np.sin(2 * np.pi * f * t) * a for f, a in ((1318.5, 0.5), (1975.5, 0.3), (2637, 0.15))) * np.exp(-t * 3.5) * 0.6
    _write(out_wav, np.stack([sig, sig], 1)); return out_wav


def sfx_foley(kind, out_wav, seed=0):
    """Short synthetic foley for the hero's verb (see engine.actions.sfx_beats): one sound per kind, cartoony but soft,
    so it reads as the character making the noise, not as an edit effect. Royalty-free by construction."""
    rnd = np.random.default_rng(seed + sum(map(ord, kind)))
    def env(L, a, d): t = np.arange(L) / SR; return t, np.minimum(1, t / a) * np.exp(-t / d)
    if kind in ("step", "stomp", "land"):        # footfall: low knock + a bit of grit; stomp/land heavier
        L = int(0.22 * SR); t, e = env(L, 0.001, {"step": 0.03, "stomp": 0.06, "land": 0.05}[kind])
        f0 = {"step": 140, "stomp": 70, "land": 90}[kind]
        sig = np.sin(2 * np.pi * (f0 + 160 * np.exp(-t * 60)) * t) * e + rnd.standard_normal(L) * np.exp(-t * 180) * 0.25
        sig *= 0.5 if kind == "step" else 0.6
    elif kind == "thud":                         # whole body hits the floor: low body + a rattle tail
        L = int(0.5 * SR); t, e = env(L, 0.002, 0.11)
        sig = np.tanh(2.2 * (np.sin(2 * np.pi * (55 + 120 * np.exp(-t * 30)) * t) * e
                             + rnd.standard_normal(L) * np.exp(-t * 60) * 0.3)) * 0.9
    elif kind == "jump":                         # cartoon boing: rising pitch with a wobble
        L = int(0.3 * SR); t, e = env(L, 0.004, 0.12)
        f = 220 + 520 * (t / t[-1]) ** 0.7; ph = 2 * np.pi * np.cumsum(f * (1 + 0.06 * np.sin(2 * np.pi * 28 * t))) / SR
        sig = np.sin(ph) * e * 0.5
    elif kind == "crunch":                       # a bite: 3-4 quick bursts of band-limited noise
        L = int(0.25 * SR); t = np.arange(L) / SR; sig = np.zeros(L); n = rnd.standard_normal(L)
        n = n - np.concatenate([[0], n[:-1]])    # first difference = brighter, crispier noise
        for k in range(4):
            st = 0.012 + k * 0.045 + rnd.uniform(0, 0.01); sig += n * np.exp(-np.clip(t - st, 0, None) * 90) * (t >= st) * (0.6 - 0.1 * k)
        sig *= 0.45
    elif kind == "gulp":                         # a gulp: short falling 'bloop' with formant-ish second partial
        L = int(0.22 * SR); t, e = env(L, 0.006, 0.06)
        f = 420 * np.exp(-t * 6); ph = 2 * np.pi * np.cumsum(f) / SR
        sig = (np.sin(ph) + 0.35 * np.sin(2.7 * ph)) * e * 0.55
    elif kind == "slap":                         # high five: sharp crack + short skin body
        L = int(0.2 * SR); t = np.arange(L) / SR
        sig = rnd.standard_normal(L) * np.exp(-t * 140) * 0.55 + np.sin(2 * np.pi * 380 * t) * np.exp(-t * 60) * 0.3
    elif kind == "tap":                          # handshake / hand-over: soft pat
        L = int(0.14 * SR); t = np.arange(L) / SR
        sig = (rnd.standard_normal(L) * 0.3 + np.sin(2 * np.pi * 260 * t)) * np.exp(-t * 70) * 0.45
    else:                                        # swish (spin): short airy whoosh
        L = int(0.32 * SR); t = np.arange(L) / SR
        sig = rnd.standard_normal(L) * np.sin(2 * np.pi * (500 + 3000 * t / t[-1]) * t) * np.sin(np.pi * t / t[-1]) ** 2 * 0.3
    _write(out_wav, np.stack([sig, sig], 1)); return out_wav


def sfx_slide(out_wav, dur=2.2, seed=0):
    """18-dic (double_road.json: "We heard it land. Then slide. For a very long time."): something heavy scraping down a long
    stone chute: a gritty low rumble whose pitch and brightness fall as it goes away, with small random knocks, fading out."""
    rnd = np.random.default_rng(seed + 11); L = int(dur * SR); t = np.arange(L) / SR; x = t / t[-1]
    n = rnd.standard_normal(L)
    lp = np.zeros(L); a = 0.0; k = 0.02 + 0.10 * (1 - x)          # one-pole low-pass, darker as it goes away
    for i in range(L): a += k[i] * (n[i] - a); lp[i] = a
    f = 95 - 45 * x; ph = 2 * np.pi * np.cumsum(f) / SR
    rumble = np.sin(ph) * (0.6 + 0.4 * np.sin(2 * np.pi * 7 * t))
    knocks = np.zeros(L)
    for q in range(int(dur * 5)):
        st = int(rnd.uniform(0, 0.8) * L); m = min(L - st, int(0.05 * SR)); tt = np.arange(m) / SR
        knocks[st:st + m] += np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 80) * rnd.uniform(0.2, 0.5) * (1 - st / L)
    env = np.minimum(1.0, t / 0.03) * (1 - x) ** 1.6
    sig = np.tanh(1.4 * (lp * 3.0 + rumble * 0.35 + knocks)) * env * 0.7
    _write(out_wav, np.stack([sig * (1 - 0.3 * x), sig * (0.7 + 0.3 * x)], 1)); return out_wav


def sfx_coin(out_wav, seed=0):
    """18-dic (hemeroteca Shams: a sound makes a small event read as an event): two or three bright metal clinks."""
    rnd = np.random.default_rng(seed + 5); L = int(0.45 * SR); t = np.arange(L) / SR; sig = np.zeros(L)
    for k in range(3):
        st = k * 0.07 + rnd.uniform(0, 0.02); tt = np.clip(t - st, 0, None); on = t >= st
        sig += sum(np.sin(2 * np.pi * f * tt) * a for f, a in ((2093 * (1 + 0.03 * k), 0.4), (3520, 0.25), (5274, 0.12))) * np.exp(-tt * 28) * on * (0.6 - 0.15 * k)
    _write(out_wav, np.stack([sig, sig], 1) * 0.6); return out_wav


def _write(path, stereo):
    data = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
