"""Her voice and her ears from the new folders, without a sound: she makes a sentence, and her speech recognition reads it back."""
import sys,time
from pathlib import Path
V = Path(__file__).resolve().parents[1]/(sys.argv[1] if len(sys.argv)>1 else 'Maya-3.1'); sys.path[:0] = [str(V/'Tests'),str(V/'Source/python')]
import conftest,registry; registry.discover()
import numpy as np,hearing,live,places
k = sys.modules['jarvis_plugin_kokoro_voice']; say = 'Hello Robin. The kettle is louder than you today.'
t = time.time(); audio = k._make(say,''); audio = audio if isinstance(audio,tuple) else (audio,24000)
x,rate = (np.asarray(audio[0],dtype=np.float32),audio[1]) if not np.isscalar(audio[0]) else (np.asarray(audio[1],dtype=np.float32),audio[0])
print(f'voice: {len(x)/rate:.1f} s of sound in {time.time()-t:.1f} s, loudest {abs(x).max():.2f}, from {places.VOICES}')
low = np.interp(np.arange(0,len(x),rate/16000),np.arange(len(x)),x).astype(np.float32)
t = time.time(); model,label = (lambda a:(a[1],a[0]) if isinstance(a[0],str) else a)(hearing.load()); print(f'ears: {label} in {time.time()-t:.1f} s')
t = time.time(); print('she heard:',hearing.transcribe(model,low),f'({time.time()-t:.1f} s)')
hearing.settings = lambda:dict(live=True)      # as it is saved in the real settings
e = live.engine(); e.ready.wait(40); raw = (np.clip(np.concatenate([low,np.zeros(16000,np.float32)]),-1,1)*32767).astype(np.int16).tobytes(); e.start()
for n in range(0,len(raw),3200): e.feed(raw[n:n+3200])
print('live hearing heard:',e.flush(10),'| file with the saved settings is there:',(V/'Data/hearing.json').is_file()); e.close()
import startup; startup.ears()
from openwakeword.model import Model
w = Model(wakeword_models=[str(hearing.WAKE),'hey_jarvis'],inference_framework='onnx'); print('wake words:',list(w.models),Path(hearing.WAKE).is_file())
import lumi_voice; print('Lumi Spark, second voice:',{n:str(getattr(lumi_voice,n)) for n in dir(lumi_voice) if isinstance(getattr(lumi_voice,n),Path)})
