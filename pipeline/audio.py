"""Narration: TTS per line, sped-up + pitched-up narrator, word timings, music + sfx mix."""
import os, re, subprocess, json, math, wave
import numpy as np

SR = 44100
SPEEDUP = float(os.environ.get("CUBE_SPEEDUP", "1.22"))   # narrator sped up + pitched up together (asetrate)
GAP = 0.10              # seconds between lines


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
GEM_VOICE = os.environ.get("CUBE_VOICE", "Puck")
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
    for i, line in enumerate(story["lines"]):
        raw = os.path.join(workdir, f"line{i:02d}_raw.wav")
        fast = os.path.join(workdir, f"line{i:02d}.wav")
        tw = tts(speakable(line["text"]), raw, backend, line.get("delivery", ""))
        trim = "" if tw else ("silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:"
                              "stop_threshold=-45dB:stop_duration=0.25,")
        # speed+pitch up together, resample to 44.1k stereo
        _run(["ffmpeg", "-y", "-i", raw, "-af",
              f"{trim}aresample=44100,asetrate={int(44100 * SPEEDUP)},aresample=44100,"
              f"highpass=f=90,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,volume=1.6",
              "-ac", "2", fast])
        d = _dur(fast)
        pause = GAP + float(line.get("pause_after", 0))
        timeline.append({"i": i, "start": round(t, 3), "end": round(t + d, 3), "speech_end": round(t + d, 3),
                         "words": align(line["text"], [(w, s / SPEEDUP, e / SPEEDUP) for w, s, e in tw] if tw else None, t, d),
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


def music(duration, out_wav, seed=0, bpm=104, silences=()):
    rnd = np.random.default_rng(seed)
    beat = 60 / bpm; n = int((duration + 1) * SR)
    mix = np.zeros((n, 2))
    keys = [0, 2, 5, 7, 9]  # major pentatonic
    root = 220 * 2 ** (rnd.integers(-3, 3) / 12)
    prog = [0, 5, 3, 4][:]  # degrees for bass (I - vi-ish - IV - V feel)
    scale = [0, 2, 4, 5, 7, 9, 11]
    def add(sig, start, pan=0.0, gain=1.0):
        i = int(start * SR); j = min(n, i + len(sig))
        if i >= n: return
        s = sig[: j - i] * gain
        mix[i:j, 0] += s * (1 - max(0, pan)); mix[i:j, 1] += s * (1 + min(0, pan))
    t = 0.0; step = 0
    kick_len = int(0.35 * SR); tt = np.arange(kick_len) / SR
    kick = np.sin(2 * np.pi * (50 + 90 * np.exp(-tt * 30)) * tt) * _env(kick_len, 0.001, 0.12)
    snare_len = int(0.25 * SR)
    snare = (rnd.standard_normal(snare_len) * 0.6 + np.sin(2 * np.pi * 190 * np.arange(snare_len) / SR) * 0.4) * _env(snare_len, 0.001, 0.07)
    hat_len = int(0.06 * SR); hat = rnd.standard_normal(hat_len) * _env(hat_len, 0.0005, 0.015)
    hat = np.diff(np.concatenate([[0], hat]))  # crude highpass
    while t < duration + 0.5:
        bar = step // 16; pos = step % 16
        deg = prog[bar % 4]
        # drums
        if pos in (0, 6, 10): add(kick, t, gain=0.9)
        if pos in (4, 12): add(snare, t, gain=0.45)
        if pos % 2 == 0: add(hat, t, pan=0.3, gain=0.25 if pos % 4 else 0.35)
        # bass on 8ths
        if pos % 4 in (0, 3):
            f = root / 2 * 2 ** (scale[deg % 7] / 12)
            L = int(beat * 0.45 * SR); ts = np.arange(L) / SR
            bass = np.tanh(2.2 * np.sin(2 * np.pi * f * ts)) * _env(L, 0.004, 0.18)
            add(bass, t, gain=0.32)
        # pluck melody
        if pos in (0, 3, 6, 8, 11, 14) and rnd.random() < 0.85:
            f = root * 2 * 2 ** (keys[rnd.integers(0, 5)] / 12 + scale[deg % 7] / 12 * 0)
            L = int(0.35 * SR); ts = np.arange(L) / SR
            pl = (np.sin(2 * np.pi * f * ts) + 0.35 * np.sin(4 * np.pi * f * ts)) * _env(L, 0.002, 0.12)
            add(pl, t, pan=rnd.uniform(-0.4, 0.4), gain=0.16)
        step += 1; t += beat / 4
    # drop-outs (silence moments)
    for a, b in silences:
        i, j = int(a * SR), int(b * SR)
        fade = int(0.08 * SR)
        mix[i:j] *= 0.0
        if j + fade < n: mix[j:j + fade] *= np.linspace(0, 1, fade)[:, None]
    mix /= max(1e-6, np.abs(mix).max()) / 0.8
    mix = mix[: int(duration * SR)]
    _write(out_wav, mix)
    return out_wav


def sfx_whoosh(out_wav, seed=0):
    rnd = np.random.default_rng(seed); L = int(0.45 * SR); t = np.arange(L) / SR
    noise = rnd.standard_normal(L)
    # moving bandpass approximation: modulate with sweeping sine
    sweep = np.sin(2 * np.pi * (300 + 2500 * t / t[-1]) * t)
    sig = noise * sweep * np.sin(np.pi * t / t[-1]) ** 2 * 0.25
    _write(out_wav, np.stack([sig, sig], 1)); return out_wav


def sfx_boom(out_wav):
    L = int(0.9 * SR); t = np.arange(L) / SR
    sig = np.sin(2 * np.pi * (40 + 60 * np.exp(-t * 8)) * t) * np.exp(-t * 4) * 0.9
    _write(out_wav, np.stack([sig, sig], 1)); return out_wav


def sfx_ding(out_wav):
    L = int(1.2 * SR); t = np.arange(L) / SR
    sig = sum(np.sin(2 * np.pi * f * t) * a for f, a in ((1318.5, 0.5), (1975.5, 0.3), (2637, 0.15))) * np.exp(-t * 3.5) * 0.6
    _write(out_wav, np.stack([sig, sig], 1)); return out_wav


def _write(path, stereo):
    data = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
