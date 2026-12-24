"""Shared timing of the BOUNCY BALL MACHINE video: bake.py writes cache.json, everything else reads it. Video frames are numbered from 1."""
import os, json

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
CFG = json.load(open(os.path.join(HERE, "config.json")))          # theme, label position, chosen throws, slow motion
_p = os.path.join(HERE, "cache.json")
ROUNDS = json.load(open(_p))["rounds"] if os.path.exists(_p) else []
FRAMES = sum(r["frames"] for r in ROUNDS)
DURATION = FRAMES / FPS


def round_at(f):
    k = f - 1
    for i, r in enumerate(ROUNDS):
        if k < r["start"] + r["frames"]: return i, k - r["start"]
    return len(ROUNDS) - 1, ROUNDS[-1]["frames"] - 1


def pose_at(f):
    """Everything scene.py needs for a video frame: ball position (x, z), spin angle, squash axis (nx, nz), squash factor along
    that axis, machine time in seconds (the rollers slow down with the slow motion) and camera zoom 0..1."""
    i, k = round_at(f); s = ROUNDS[i]["stats"]
    return dict(x=s["x"][k], z=s["z"][k], th=s["th"][k], nx=s["nx"][k], nz=s["nz"][k], sn=s["sn"][k], t=s["t"][k], zoom=s["zoom"][k])
