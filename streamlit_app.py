"""Einstiegspunkt für Streamlit Community Cloud: startet MEME (MEME/app.py)."""
import runpy
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent / "MEME" / "app.py"
sys.path.insert(0, str(APP.parent))
runpy.run_path(str(APP), run_name="__main__")
