"""Post pass for DON'T PRESS IT (captions, puffs, flashes, mux). See experiments/shortpost.py."""
import os, sys, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortpost as SP
_spec = importlib.util.spec_from_file_location("button_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
if __name__ == "__main__":
    SP.main(T)
