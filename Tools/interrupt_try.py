"""Breaking into a long answer, with the real program and the real brain that is set, and without a sound: python interrupt_try.py Dev-3.1 [gemma|qwen]
The loudspeaker is replaced by a list with times. Everything before it is real: the answer, the line of sentences, the voice, the stop."""
import sys,os,time,asyncio,types,json
from pathlib import Path
os.environ['DEFAULT_BRAIN'] = 'gemma' if 'gemma' in sys.argv else 'standard'
V = Path(__file__).resolve().parents[1]/(sys.argv[1] if len(sys.argv)>1 else 'Maya-3.1'); sys.path[:0] = [str(V/'Tests'),str(V/'Source/python')]
import conftest,registry; registry.discover()
import main,speech_gate,stage,sfx,brains
brains.active = ('gemma',brains.GEMMA) if 'gemma' in sys.argv else ('standard',brains.MODEL)      # the test settings choose the standard one by themselves
print('brain:',brains.model(),flush=True)
sfx.play = lambda *a,**k:None
speech_gate._sound = lambda data,flags:1             # silent, but play() waits as long as the sentence lasts
kv_said = []; t0 = time.monotonic(); at = lambda:f'{time.monotonic()-t0:6.1f}'
real = speech_gate.play
def play(samples,rate,born=None,voice=None):
    row = [at(),len(samples)/rate,None]; kv_said.append(row); row[2] = real(samples,rate,born,voice); print(f'{at()}   sound of {row[1]:.1f} s {"heard to its end" if row[2] else "STOPPED or dropped"}',flush=True); return row[2]
speech_gate.play = play
class Page:
    closed = False
    async def send_json(self,d,*a,**k):
        if d.get('kind') in ('user','log') and str(d.get('data'))[:4]: print(f"{at()} {d['kind']}: {str(d.get('data'))[:200]}",flush=True)
        if d.get('kind')=='token': self.text = getattr(self,'text','')+str(d.get('data'))
async def go():
    page = Page(); main.present = s = main.Session(page); s.voice.output,s.voice.enabled = True,False; s.save_turns = False
    async def hear(text):
        print(f'{at()} ROBIN {text}',flush=True); page.text = ''; begun = time.monotonic(); n = len(kv_said)
        await s.receive('speech',(s.voice.input_version,text)); return begun,n
    async def first(begun,n):
        while len(kv_said)<=n and time.monotonic()-begun<60: await asyncio.sleep(.05)
        print(f'{at()}   first sound {time.monotonic()-begun:.1f} s after the words',flush=True)
    async def done():
        while s.task and not s.task.done() or main._MAYA_SPEAK_Q.unfinished_tasks: await asyncio.sleep(.1)
        print(f'{at()}   page: {len(page.text.split())} words, {page.text!r}',flush=True)
    await first(*await hear('Explain in ten sentences how a lighthouse works.')); await asyncio.sleep(6)
    old = page.text; b,n = await hear("Maya, stop. What's seventeen plus twenty-five?"); await first(b,n); await done()
    await asyncio.sleep(8); print(f'{at()}   sounds after the answer was over: {len(kv_said)-n} in all since the stop',flush=True)
    await first(*await hear('Tell me in eight sentences what a baker does at night.')); await asyncio.sleep(4)
    b,n = await hear('stop'); await asyncio.sleep(8); print(f'{at()}   after a plain stop: {len(kv_said)-n} new sounds',flush=True)
    await first(*await hear('Explain in twelve sentences how bread is made.')); await done()
    s.voice.close()
asyncio.run(go()); os._exit(0)
