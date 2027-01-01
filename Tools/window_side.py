"""Part of start_check.py --window: a loudspeaker that is silent but as long as the sentence, a microphone that hears prepared sentences, and a file do.py for the test.
Everything else is real: brain, voice, ears, wake word, sentences, stop, window."""
import queue,threading,types
import numpy as np
import speech_gate,sfx
speech_gate._sound = lambda data,flags:1
sfx.play = lambda *a,**k:True
class Mic:
    waiting = queue.Queue(); level = 12
    def __init__(self,*a,blocksize=320,**k): self.n,self.rest = blocksize,np.zeros(0,np.int16)
    def __enter__(self): return self
    def __exit__(self,*a): pass
    def start(self): pass
    def stop(self): pass
    close = stop
    def read(self,n):
        time.sleep(n/16000)
        while len(self.rest)<n:
            try: self.rest = np.concatenate([self.rest,Mic.waiting.get_nowait()])
            except queue.Empty: self.rest = np.concatenate([self.rest,np.random.randint(-Mic.level,Mic.level,n,dtype=np.int16)])
        out,self.rest = self.rest[:n],self.rest[n:]; return out.tobytes(),False
sys.modules['sounddevice'].RawInputStream = Mic
def hear(text):
    """Somebody says this into the microphone. The voice of the test is hers at normal height, so no recording of a person is needed."""
    k = sys.modules['jarvis_plugin_kokoro_voice']; x,rate = k._get_kokoro().create(text,voice='am_michael',speed=.95,lang='en-us')
    y = np.interp(np.arange(0,len(x),rate/16000),np.arange(len(x)),x); Mic.waiting.put((np.clip(y*1.4,-1,1)*20000).astype(np.int16)); Mic.waiting.put(np.zeros(16000,np.int16))
async def obey():
    f = BOX/'do.py'
    while True:
        await asyncio.sleep(.1)
        if f.exists():
            code = f.read_text('utf-8'); f.unlink()
            try: exec(code,globals()); (BOX/'did.txt').write_text('ok','utf-8')
            except Exception as e: (BOX/'did.txt').write_text(repr(e),'utf-8'); print('do.py:',repr(e),flush=True)
