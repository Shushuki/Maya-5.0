"""Starts sing.py in the Python of ComfyUI, which can use the graphics card. Its own packages stay as they are: what the singer needs lies in
the folder extra beside the singer and comes first. (That Python ignores PYTHONPATH.)   python -B gpu.py sing.py ARGUMENTS OF sing.py"""
import runpy
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent/'python'))
import places
sys.path[:0] = [str(places.MEDIA/'Singer'/'extra'),str(Path(__file__).resolve().parent)]
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
