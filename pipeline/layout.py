"""Video layout: "full" (9:16 story) or "split" (story on the top half, endless-runner gameplay on the bottom half)."""
import os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def layout():
    v = os.environ.get("CV_LAYOUT")
    if v: return v
    try: return json.load(open(os.path.join(ROOT, "config.json"))).get("layout", "full")
    except Exception: return "full"


def split():
    return layout() == "split"
