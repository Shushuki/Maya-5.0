"""Download assets once, then check all three voice engines locally."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import subprocess
import sys
from config import MODEL,VISION,VOICE,env,URL
import os

def prepare():
    from faster_whisper import WhisperModel
    from piper import PiperVoice
    import openwakeword.utils
    from openwakeword.model import Model
    import webrtcvad
    import sounddevice
    VOICE.parent.mkdir(exist_ok=True)
    subprocess.run([sys.executable,'-m','piper.download_voices','--download-dir',str(VOICE.parent),VOICE.stem],check=True)
    voice = PiperVoice.load(str(VOICE))
    next(iter(voice.synthesize('At your service, Sir.')))
    print('Piper synthesis passed')
    if env('WAKE','1')=='1':
        openwakeword.utils.download_models(['hey_jarvis'])
        Model(wakeword_models=['hey_jarvis'],inference_framework='onnx')
        print('Wake model loaded')
    WhisperModel(env('WHISPER','base.en'),device='cpu',compute_type='int8')
    print('Whisper loaded')
    local = dict(os.environ,OLLAMA_HOST=URL)
    for name in (MODEL,VISION):
        if subprocess.run(['ollama','show',name],env=local,stdout=subprocess.DEVNULL).returncode:
            subprocess.run(['ollama','pull',name],env=local,check=True)
        print(name,'ready')

if __name__=='__main__':
    prepare()
