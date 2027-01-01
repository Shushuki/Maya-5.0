"""Second part of Video-Coach-Setup.cmd: the speech model that knows many languages, about 480 MB, and a look for ffmpeg."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import shutil
import sys
import time
import numpy as np

def main():
    from faster_whisper import WhisperModel
    print('Fetching the speech model. It stays on this PC.')
    model = WhisperModel('small',device='cpu',compute_type='int8')
    begun = time.perf_counter()
    list(model.transcribe(np.zeros(30*16000,np.float32),language='en',beam_size=1)[0])
    print(f'Ready. It works, and the first 30 seconds took {time.perf_counter()-begun:.0f} s.')
    if not shutil.which('ffmpeg'):
        print('\nffmpeg is not there. Most files work without it. For very long calls, and for the cloud, it is better to have it:\n   winget install Gyan.FFmpeg')

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('The speech model is not ready:',str(exc)[:300],'\nEnglish recordings work without it.')
        sys.exit(1)
