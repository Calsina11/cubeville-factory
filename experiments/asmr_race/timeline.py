"""Shared timing of the BALL RACE video: bake.py writes cache.json, scene.py / sound.py / post.py read it. Video frames are numbered from 1."""
import os, json

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json")))
_p = os.path.join(HERE, "cache.json")
C = json.load(open(_p)) if os.path.exists(_p) else dict(frames=0, fps=60)
FPS = C["fps"]
FRAMES = C["frames"]
DURATION = FRAMES / FPS
