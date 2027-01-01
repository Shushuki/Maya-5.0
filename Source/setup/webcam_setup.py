"""Second part of Webcam-Setup.cmd: fetches Google's hand model once, about 8 MB, and tries it."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import io
import sys
import urllib.request
import zipfile
from webcam_vision import MODEL

URL = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'

def main():
    if not MODEL.is_file():
        with urllib.request.urlopen(URL,timeout=60) as r:
            data = r.read(40_000_000)
        with zipfile.ZipFile(io.BytesIO(data)) as z:            # the model is a ZIP with two smaller models in it
            if z.testzip() or not any(n.endswith('.tflite') for n in z.namelist()):
                raise ValueError('The model file is not complete.')
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_bytes(data)
    import numpy as np
    from webcam_vision import tracker
    find = tracker()
    find(np.zeros((360,640,3),np.uint8),1)
    find.close()
    print('Hand signs are ready.')

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('Hand signs are not ready:',str(exc)[:300],'\nThe camera itself works without them. Run this again later.')
        sys.exit(1)
