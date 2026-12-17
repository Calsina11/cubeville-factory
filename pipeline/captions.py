"""Word-by-word captions as an ASS subtitle file (rendered by ffmpeg/libass)."""
import re, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout import split as _split

W, H = 1080, 1920


def _ts(t):
    t = max(0.0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _clean(word):
    return re.sub(r"[\"“”]", "", word)


BADGE_Y = 1210 if _split() else 505          # full: between the headline and the character's head; split: over the gameplay
COUNT_T = 0.55         # seconds the number spends counting up before it lands


def _parse_num(v):
    """'200X' -> (200.0, 'X', 0 decimals, commas?)  '10,000,000' -> (10000000, '', 0, True)  '1.5M' -> (1.5, 'M', 1, False)."""
    m = re.fullmatch(r"(-?[\d,]*\.?\d+)\s*([A-Z+]*)", v)
    if not m: return None
    num = m.group(1)
    dec = len(num.split(".")[1]) if "." in num else 0
    return float(num.replace(",", "")), m.group(2), dec, "," in num


def _fmt(x, dec, commas):
    return f"{x:,.{dec}f}" if commas else f"{x:.{dec}f}"


def badge_x(b, signs):
    """Horizontal centre of the badge. Centred, unless a readable set sign (director's signs.json of the line's first
    shot: [x0, y0, x1, y1], 0..1, y up) lies behind it (16-dec, ci sun_hand: 'COINS A DAY' hid the JULY arch); then the
    clear side (left / right third) that covers the least sign. The box is estimated from the label/number length."""
    if not signs: return W // 2
    n = max(len(str(b.get("label", ""))) * 0.55, len(str(b.get("value", ""))))
    bw = min(W * 0.92, 60 + 58 * n); top, bot = BADGE_Y - 165, BADGE_Y + 75      # label above the number
    def cover(cx):     # worst share of a sign hidden by the badge (ci 49865587774: the old absolute-area test missed
        x0, x1 = (cx - bw / 2) / W, (cx + bw / 2) / W; y0, y1 = 1 - bot / H, 1 - top / H     # "JULY" under the label)
        return max([max(0.0, min(x1, r[2]) - max(x0, r[0])) * max(0.0, min(y1, r[3]) - max(y0, r[1]))
                    / max(1e-4, (r[2] - r[0]) * (r[3] - r[1])) for r in signs] or [0.0])
    c0 = cover(W // 2)
    if c0 <= 0.08: return W // 2
    opts = [int(max(bw / 2 + 24, min(W - bw / 2 - 24, W * f))) for f in (0.3, 0.7, 0.22, 0.78)]
    best = min(opts, key=cover)
    return best if cover(best) < c0 * 0.6 else W // 2


def badge_events(b, t0, t1, signs=None):
    """Game-style level badge: label tag + big gold number that counts up from 0, lands with a bounce and stays for the line."""
    ev = []; cx = badge_x(b, signs)
    end = max(t1, t0 + 1.0)
    ev.append(f"Dialogue: 3,{_ts(t0)},{_ts(end)},BadgeL,,0,0,0,,{{\\pos({cx},{BADGE_Y - 104})\\fad(80,120)\\fscx40\\fscy40\\t(0,140,\\fscx108\\fscy108)\\t(140,220,\\fscx100\\fscy100)}}{b['label']}")
    p = _parse_num(b["value"]); land = t0
    if p and abs(p[0]) >= 2:
        n, suf, dec, commas = p; steps = 9; land = t0 + COUNT_T
        for k in range(steps):
            a = t0 + COUNT_T * k / steps; z = t0 + COUNT_T * (k + 1) / steps
            u = (k + 1) / (steps + 1); val = n * (1 - (1 - u) ** 3)          # ease-out: fast start, slows before landing
            ev.append(f"Dialogue: 3,{_ts(a)},{_ts(z)},BadgeV,,0,0,0,,{{\\pos({cx},{BADGE_Y})\\fscx90\\fscy90}}{_fmt(val, dec, commas)}{suf}")
    ev.append(f"Dialogue: 4,{_ts(land)},{_ts(end)},BadgeV,,0,0,0,,{{\\pos({cx},{BADGE_Y})\\fad(0,120)\\fscx70\\fscy70\\t(0,110,\\fscx128\\fscy128)\\t(110,240,\\fscx100\\fscy100)}}{b['value']}")
    return ev


def badge_land_times(story, timeline):
    """When each badge number lands (for the level-up ding)."""
    out = []
    for seg in timeline:
        b = story["lines"][seg["i"]].get("badge") if seg["i"] < len(story["lines"]) else None
        if not b: continue
        p = _parse_num(b["value"])
        out.append(seg["start"] + (COUNT_T if p and abs(p[0]) >= 2 else 0.0))
    return out


def line_signs(shots, renders_dir):
    """{line index: sign rectangles of that line's first rendered shot} from the director's signs.json files."""
    out = {}
    if not shots or not renders_dir: return out
    import json
    for s in shots:
        i = s.get("_line")
        if i is None or i in out: continue
        try: out[i] = json.load(open(os.path.join(renders_dir, s["id"], "signs.json")))
        except Exception: pass
    return out


def headline_mode(story):
    """'full' = the hook headline stays the whole video; 'short' = it fades out after the first sentence (~3-4.5 s).
    CV_HEADLINE=full|short forces it (ci-test); else the story's A/B flag (story.py)."""
    f = os.environ.get("CV_HEADLINE", "")
    if f in ("full", "short"): return f
    return "short" if story.get("headline_mode") == "short" else "full"


def build_ass(timeline, story, out_path, font="Luckiest Guy", y=None, shots=None, renders_dir=None):
    sp = _split()
    signs = line_signs(shots, renders_dir) if not sp else {}      # split screen: the badge sits over the gameplay
    if y is None: y = 960 if sp else 1330          # split: captions sit on the seam between story and gameplay
    head_size, head_mv = (78, 50) if sp else (92, 170)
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
Style: Head,{font},{head_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,1,0,1,8,4,8,70,70,{head_mv},1
Style: BadgeL,{font},60,&H00FFFFFF,&H00FFFFFF,&H00B8338E,&H00B8338E,0,0,0,0,100,100,3,0,3,14,0,5,40,40,0,1
Style: BadgeV,{font},150,&H003BD4FF,&H003BD4FF,&H00000000,&H96000000,0,0,0,0,100,100,3,0,1,11,7,5,40,40,0,1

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
        end = (timeline[-1]["end"] if timeline else 60) + 1
        fade_out = 0
        if headline_mode(story) == "short":      # A/B (Emplifi 2026: extra on-screen text -6 % at 10 s in voiced videos):
            first = timeline[0]["end"] if timeline else 3.5      # the hook headline leaves once the opening sentence is said
            end, fade_out = min(4.5, max(2.8, first)), 250
        ev.append(f"Dialogue: 1,{_ts(0)},{_ts(end)},Head,,0,0,0,,{{\\fad(120,{fade_out})\\fscx60\\fscy60\\t(0,180,\\fscx105\\fscy105)\\t(180,260,\\fscx100\\fscy100)}}{txt}")
    for seg in timeline:
        b = story["lines"][seg["i"]].get("badge") if seg["i"] < len(story["lines"]) else None
        if b: ev += badge_events(b, seg["start"], seg["end"], signs.get(seg["i"]))
    for seg in timeline:
        ws = seg["words"]
        for k, w in enumerate(ws):
            txt = re.sub(r"[.,;:…]+$", "", _clean(w["w"]).upper()).strip("…") or _clean(w["w"]).upper()
            key = re.sub(r"[^A-Z0-9]", "", txt)
            is_emph = key and (key in emph.get(seg["i"], set()) or any(key.startswith(e) or e.startswith(key) for e in emph.get(seg["i"], set()) if len(e) > 2 and len(key) > 2))
            start = w["start"]
            if seg is timeline[0] and k == 0 and start < 0.6: start = 0.0      # the hook reads in mute from frame 0 (Reels decides in ~1.4 s, >50 % no sound)
            end = ws[k + 1]["start"] if k + 1 < len(ws) else min(seg["speech_end"] + 0.25, seg["end"])
            style = "Emph" if is_emph else "Word"
            pop = r"{\fscx70\fscy70\t(0,90,\fscx112\fscy112)\t(90,160,\fscx100\fscy100)}" if is_emph else r"{\fscx86\fscy86\t(0,70,\fscx100\fscy100)}"
            ev.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},{style},,0,0,0,,{{\\pos({W // 2},{y})}}{pop}{txt}")
    open(out_path, "w").write(hdr + "\n".join(ev) + "\n")
    return out_path
