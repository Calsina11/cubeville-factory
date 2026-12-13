"""Word-by-word captions as an ASS subtitle file (rendered by ffmpeg/libass)."""
import re

W, H = 1080, 1920


def _ts(t):
    t = max(0.0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _clean(word):
    return re.sub(r"[\"“”]", "", word)


def build_ass(timeline, story, out_path, font="Luckiest Guy", y=1330):
    emph = {}
    for i, line in enumerate(story["lines"]):
        emph[i] = {re.sub(r"[^A-Z0-9]", "", e.upper()) for e in line.get("emph", [])}
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Word,{font},118,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,2,0,1,9,4,5,40,40,0,1
Style: Emph,{font},140,&H003BD4FF,&H003BD4FF,&H00000000,&H64000000,0,0,0,0,100,100,2,0,1,10,5,5,40,40,0,1
Style: Head,{font},92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,1,0,1,8,4,8,70,70,170,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    # persistent headline at the top (hook), word-wrapped in 2 lines, last word(s) in yellow
    hl = (story.get("headline") or "").strip().upper()
    if not hl and story.get("rule"):
        hl = " ".join(re.sub(r"[^A-Za-z0-9 ']", "", story["rule"]).upper().split()[:6])
    if hl:
        words = hl.split(); half = (len(words) + 1) // 2
        l1, l2 = " ".join(words[:half]), " ".join(words[half:])
        txt = l1 + (r"\N{\c&H3BD4FF&}" + l2 if l2 else "")
        end = timeline[-1]["end"] if timeline else 60
        ev.append(f"Dialogue: 1,{_ts(0)},{_ts(end + 1)},Head,,0,0,0,,{{\\fad(120,0)\\fscx60\\fscy60\\t(0,180,\\fscx105\\fscy105)\\t(180,260,\\fscx100\\fscy100)}}{txt}")
    for seg in timeline:
        ws = seg["words"]
        for k, w in enumerate(ws):
            txt = re.sub(r"[.,;:…]+$", "", _clean(w["w"]).upper()).strip("…") or _clean(w["w"]).upper()
            key = re.sub(r"[^A-Z0-9]", "", txt)
            is_emph = key and (key in emph.get(seg["i"], set()) or any(key.startswith(e) or e.startswith(key) for e in emph.get(seg["i"], set()) if len(e) > 2 and len(key) > 2))
            start = w["start"]
            end = ws[k + 1]["start"] if k + 1 < len(ws) else min(seg["speech_end"] + 0.25, seg["end"])
            style = "Emph" if is_emph else "Word"
            pop = r"{\fscx70\fscy70\t(0,90,\fscx112\fscy112)\t(90,160,\fscx100\fscy100)}" if is_emph else r"{\fscx86\fscy86\t(0,70,\fscx100\fscy100)}"
            ev.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},{style},,0,0,0,,{{\\pos({W // 2},{y})}}{pop}{txt}")
    open(out_path, "w").write(hdr + "\n".join(ev) + "\n")
    return out_path
