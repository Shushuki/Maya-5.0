"""Second part of Resolve-Setup.cmd: fetches Google's face model once, about 4 MB, and tries it. With it Jarvis sees when a mouth opens."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import io
import urllib.request
import zipfile
from config import MODELS

MODEL = MODELS/'face_landmarker.task'
URL = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'

def main():
    if not MODEL.is_file():
        with urllib.request.urlopen(URL,timeout=60) as r:
            data = r.read(40_000_000)
        with zipfile.ZipFile(io.BytesIO(data)) as z:            # the model is a ZIP with smaller models in it
            if z.testzip() or not any(n.endswith('.tflite') for n in z.namelist()):
                raise ValueError('The model file is not complete.')
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_bytes(data)
    import mediapipe as mp
    import numpy as np
    from mediapipe.tasks.python import BaseOptions,vision
    finder = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=MODEL.read_bytes())))
    finder.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.zeros((360,640,3),np.uint8)))
    finder.close()
    print('Maya can follow a mouth now.')

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('That is not ready:',str(exc)[:300],'\nThe other Resolve commands work without it. Run this again later.')
        sys.exit(1)
