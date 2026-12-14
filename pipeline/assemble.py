"""Join rendered shots, captions, narration, music and sfx into the final 1080x1920 MP4."""
import os, glob, subprocess, json, random
from audio import music, sfx_whoosh, sfx_boom, sfx_ding, sfx_punch, _dur

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "assets", "fonts")


def _smear(src, dst, amt):
    """Horizontal motion smear (box blur along x, up to ~9 % of the width) for whip-pan frames."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32)
    r = max(1, int(a.shape[1] * 0.09 * amt))
    p = np.pad(a, ((0, 0), (r + 1, r), (0, 0)), mode="edge")
    c = np.cumsum(p, axis=1)
    out = (c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)
    Image.fromarray(np.clip(out[:, :a.shape[1]], 0, 255).astype(np.uint8)).save(dst, quality=94)


def assemble(story, shots, timeline, narration, renders_dir, ass_path, out_mp4, workdir, seed=0):
    rnd = random.Random(seed)
    seq = os.path.join(workdir, "seq"); os.makedirs(seq, exist_ok=True)
    for f in glob.glob(os.path.join(seq, "*.jpg")): os.remove(f)
    k = 0; last = None
    fps_i = int((shots[0].get("fps") if shots else 0) or 24); WF = max(3, round(fps_i * 0.14))   # = engine camera.whip_frames
    missing = [s["id"] for s in shots if not glob.glob(os.path.join(renders_dir, s["id"], "f_*.jpg"))]
    if len(missing) > max(2, len(shots) // 5):
        raise RuntimeError(f"too many missing shots: {missing}")
    for s in shots:
        frames = sorted(glob.glob(os.path.join(renders_dir, s["id"], "f_*.jpg")))
        if not frames:  # a shot failed to render: hold a neighbouring frame instead of losing the video
            nxt = next((sorted(glob.glob(os.path.join(renders_dir, o["id"], "f_*.jpg"))) for o in shots
                        if glob.glob(os.path.join(renders_dir, o["id"], "f_*.jpg"))), None)
            frames = [last] if last else nxt[:1]
            print(f"[assemble] WARNING shot {s['id']} missing, holding a frame")
        frames = (frames + [frames[-1]] * s["frames"])[: s["frames"]]
        F = len(frames)
        for i, fr in enumerate(frames):
            k += 1; dst = os.path.join(seq, f"{k:06d}.jpg")
            amt = 0.0     # whip-pan smear strength: ramps up into the cut and back down after it
            if s.get("whip_out") and i >= F - WF: amt = ((i - (F - WF) + 1) / WF) ** 2
            if s.get("whip_in") and i < WF: amt = max(amt, (1 - i / WF) ** 2)
            if amt > 0.05: _smear(fr, dst, amt)
            else: os.symlink(os.path.abspath(fr), dst)
        last = frames[-1]
    total = _dur(narration)
    # music with drop-outs on 'silence' lines
    sil = [(seg["speech_end"], seg["speech_end"] + seg["pause"]) for seg in timeline if seg.get("silence")]
    # comedic drop: the music cuts ~0.5 s before the final punchline and only comes back after it lands
    if len(timeline) > 2 and not timeline[-1].get("silence"):
        last = timeline[-1]
        sil.append((max(timeline[-2]["start"] + 0.3, last["start"] - 0.5), last["speech_end"] + 0.35))
    mus = music(total + 0.6, os.path.join(workdir, "music.wav"), seed=seed, silences=sil, mood=story.get("mood"))
    wh = sfx_whoosh(os.path.join(workdir, "whoosh.wav"), seed); bo = sfx_boom(os.path.join(workdir, "boom.wav"))
    di = sfx_ding(os.path.join(workdir, "ding.wav"))
    cuts = [s["start"] for s in shots[1:]]
    whip_t = [s["start"] for s in shots[1:] if s.get("whip_in")]
    events = [(t, wh, 0.35) for t in cuts if t not in whip_t and rnd.random() < 0.35]
    events += [(max(0.0, t - WF / fps_i), wh, 0.55) for t in whip_t]     # every whip-pan gets its swish
    events.append((0.0, wh, 0.5))      # sound hook: whoosh under the camera punch-in of the very first shot...
    events.append((0.36, sfx_punch(os.path.join(workdir, "punch.wav")), 0.7))   # ...and a low thump when it lands
    for seg in timeline:
        if seg.get("silence"):
            events.append((seg["start"], bo, 0.9)); events.append((seg["speech_end"] + 0.05, di, 0.5))
    fps = str(int((shots[0].get("fps") if shots else 0) or 24))
    inputs = ["-framerate", fps, "-i", os.path.join(seq, "%06d.jpg"), "-i", narration, "-i", mus]
    for t, p, g in events: inputs += ["-i", p]
    af = ["[1:a]volume=1.0,asplit=2[nar][key]", "[2:a]volume=0.32[mus0]",
          "[mus0][key]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=250[mus]"]
    mixl = "[nar][mus]"
    for i, (t, p, g) in enumerate(events):
        ms = int(t * 1000); af.append(f"[{3 + i}:a]adelay={ms}|{ms},volume={g}[e{i}]"); mixl += f"[e{i}]"
    af.append(f"{mixl}amix=inputs={2 + len(events)}:normalize=0:dropout_transition=0,alimiter=limit=0.95,"
              f"loudnorm=I=-14:TP=-1.0:LRA=11[aout]")
    ass = ass_path.replace(":", r"\:")
    # 720p render -> 1080p, light sharpening, soft bloom on the highlights (blurred quarter-size copy screened back in RGB),
    # then grade + vignette and captions. The bloom costs ~nothing and makes lamps, skies and screens glow.
    vf = (f"scale=1080:1920:flags=lanczos,unsharp=5:5:0.45:3:3:0.0,format=gbrp,split[base][hl];"
          f"[hl]scale=270:480,curves=all='0/0 0.6/0 1/1',gblur=sigma=8,scale=1080:1920:flags=bilinear[glow];"
          f"[base][glow]blend=all_mode=screen:all_opacity=0.35,"
          f"eq=saturation=1.14:contrast=1.05:gamma=1.0,vignette=angle=0.38,"
          f"ass='{ass}':fontsdir='{FONTS}',format=yuv420p")
    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(af) + f";[0:v]{vf}[vout]",
           "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart",
           "-t", f"{total + 0.4:.2f}", out_mp4]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_mp4
