import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from model import build_model

simulation = build_model()
simulation.technique.implicit_capture()

if __name__ == "__main__":
    simulation.run()
