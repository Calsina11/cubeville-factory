"""Measure the real floor footprint of every action (dev tool):  python engine/measure_footprints.py
Bakes each action with several variants / mirrored / seated and reports the extents of all body parts in the character's
own frame as (half width, front reach, back reach). Paste the result into actions.FOOT after changing animations."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from build import setup_scene, character
import actions as AC


def measure(action, seated=False, frames=60, tight=False):
    hx = yf = yb = 0.0
    for var in range(8):
        for mirror in (False, True):
            sc = setup_scene()
            rig = character("m", hat_style="cap" if var == 7 else "hair", variant=var)
            kw = dict(var=var, tight=tight)
            if action in AC.TRAVEL: kw.update(start=(0, 9), end=(0, 0), water_z=0.0)
            if seated: kw.update(seated=1.35)
            tr = AC.animate(rig, action, 1, frames, 24, seed=var * 7 + mirror, vary=1.0, mirror=mirror, delay=0.2 if not seated else 0.0, **kw)
            parts = [o for o in rig["root"].children_recursive if o.type == 'MESH' and "_face_" not in o.name]
            for f in range(1, frames + 1, 3):
                sc.frame_set(f); bpy.context.view_layer.update()
                ox, oy = (tr[f][0], tr[f][1]) if action in AC.TRAVEL else (0.0, 0.0)
                for o in parts:
                    for c in o.bound_box:
                        w = o.matrix_world @ Vector(c)
                        hx = max(hx, abs(w.x - ox)); yf = max(yf, -(w.y - oy)); yb = max(yb, w.y - oy)
    return (round(hx + 0.06, 2), round(yf + 0.06, 2), round(yb + 0.06, 2))


if __name__ == "__main__":
    import json
    out = {"wide": {}, "tight": {}}
    for mode in ("wide", "tight"):
        for a in AC.POSES:
            if a in ("sleep", "swim"): continue
            if mode == "tight" and a in AC.TRAVEL + ("fall", "pushup", "study", "spin"): continue
            out[mode][a] = measure(a, tight=(mode == "tight"))
        s = (0, 0, 0)
        for a in AC.SEATED_OK: s = tuple(max(x, y) for x, y in zip(s, measure(a, seated=True, frames=36, tight=(mode == "tight"))))
        out[mode]["seated"] = s
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "footprints.json"), "w"), indent=0)
    for m in out:
        print(m, out[m])
