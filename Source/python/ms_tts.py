"""Microsoft's neural voices: Ryan for English, Finn for Norwegian.

Normally through the edge-tts package, which needs no account or key. If that ever stops working, the official
Azure Speech service does the same with an own key (Ryan-Official-Setup.cmd).

Only text that is spoken goes out, and private answers only if the user chose that."""
import asyncio
import http.client
import importlib.util
import json
import os
import re
import time
from collections import deque
from html import escape
from config import env,DATA
from fish_key import protect
from fish_tts import FishError

KEY = DATA/'.azure.dpapi'
VOICES = dict(en=('en-GB',env('RYAN_VOICE_EN','en-GB-RyanNeural')),nb=('nb-NO',env('RYAN_VOICE_NB','nb-NO-FinnNeural')))
NAME = re.sub(r'^[a-z]+-[A-Z]+-|(?:Multilingual)?Neural$','',VOICES['en'][1]) or 'Microsoft'        # en-US-AvaNeural -> Ava
RATE = 24000
PER_MINUTE = 19        # the free tier allows 20
_line = None           # one connection stays open, so the next sentence starts sooner
_sent = deque()
first = None           # seconds until the last text could be heard

class Busy(FishError):
    """Too many requests in one minute. Only this sentence needs another voice."""

def load():
    """How to reach the voices: an official key if there is one, else edge-tts if it is installed, else nothing."""
    return official() or (dict(edge=True) if importlib.util.find_spec('edge_tts') else {})

def official():
    try:
        data = json.loads(protect(KEY.read_bytes(),False))
        return data if check(data['key'],data['region']) else {}
    except (OSError,ValueError,KeyError,TypeError):
        return {}

def check(key,region):
    return bool(re.fullmatch(r'[A-Za-z0-9]{32,120}',key) and re.fullmatch(r'[a-z0-9]{4,30}',region))

def save(key,region):
    raw = protect(json.dumps(dict(key=key,region=region)).encode(),True)
    if json.loads(protect(raw,False))['key']!=key:
        raise OSError('Could not verify the encrypted key.')
    temp = KEY.with_suffix('.tmp')
    temp.write_bytes(raw)
    os.replace(temp,KEY)

def connect(region):
    return http.client.HTTPSConnection(region+'.tts.speech.microsoft.com',timeout=6)

def plain(text):
    text = re.sub(r'https?://\S+|[*_`#]',' ',text)
    return ''.join(c for c in text if c>=' ' or c=='\n')[:3000]

def ssml(text,lang):
    locale,voice = VOICES[lang]
    text = plain(text)
    return (f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{locale}"><voice name="{escape(voice)}">'
            f'<prosody rate="{escape(env("RYAN_RATE","+4%"))}">{escape(text)}</prosody></voice></speak>').encode()

WHY = {400:'Check the voice name',401:'Check the key and region. Run Ryan-Official-Setup.cmd again',403:'The key has no access',404:'Check the region',
       429:'The free amount for this month may be used up'}

def drop():
    global _line
    if _line:
        _line.close()
    _line = None

class Decoder:
    """MP3 pieces in, 24 kHz sound out, without waiting for the end."""
    def __init__(self):
        import av
        self.codec = av.CodecContext.create('mp3','r')
        self.shape = av.AudioResampler(format='s16',layout='mono',rate=RATE)

    def feed(self,data):
        out = []
        for packet in self.codec.parse(data):
            for frame in self.codec.decode(packet):
                out += [f.to_ndarray().tobytes() for f in self.shape.resample(frame)]
        return b''.join(out)

    def end(self):
        out = []
        for packet in self.codec.parse(b''):          # what the parser still held back
            for frame in self.codec.decode(packet):
                out += [f.to_ndarray().tobytes() for f in self.shape.resample(frame)]
        for frame in self.codec.decode(None):
            out += [f.to_ndarray().tobytes() for f in self.shape.resample(frame)]
        return b''.join(out)

class Whole:
    """The slower way, used when the pieces could not be decoded: wait for everything first."""
    def __init__(self):
        self.data = b''

    def feed(self,data):
        self.data += data
        return b''

    def end(self):
        import av
        import io
        if not self.data:
            return b''
        shape = av.AudioResampler(format='s16',layout='mono',rate=RATE)
        with av.open(io.BytesIO(self.data),format='mp3') as sound:
            return b''.join(f.to_ndarray().tobytes() for frame in sound.decode(audio=0) for f in shape.resample(frame))

def warm():
    """Get ready before the first sentence. Only called when this voice is switched on."""
    try:
        import av
        import edge_tts
    except ImportError:
        return
    # One fixed word, never played, so the first real answer does not have to wait for the connection.
    async def hello():
        async for _ in edge_tts.Communicate('Ready.',VOICES['en'][1],connect_timeout=6,receive_timeout=6).stream():
            pass
    try:
        asyncio.run(hello())
    except Exception:
        pass

_failed = 0            # in a row

async def _edge(text,lang,write,stopped,decoder):
    global first
    import edge_tts
    begun,heard,sound = time.perf_counter(),False,decoder()
    pieces = edge_tts.Communicate(plain(text),VOICES[lang][1],rate=env('RYAN_RATE','+4%'),connect_timeout=6,receive_timeout=10).stream().__aiter__()
    waiting = None
    try:
        while True:
            waiting = asyncio.ensure_future(pieces.__anext__())
            while not waiting.done():
                if stopped():
                    return True
                await asyncio.wait([waiting],timeout=.05)
            try:
                piece = waiting.result()
                raw = sound.feed(piece['data']) if piece['type']=='audio' else b''
                last = False
            except StopAsyncIteration:
                raw,last = sound.end(),True
            if raw:
                if not heard:
                    heard,first = True,time.perf_counter()-begun
                if stopped() or not write(raw):
                    return True
                await asyncio.sleep(0)
            if last:
                return heard
    finally:
        if waiting and not waiting.done():
            waiting.cancel()
            await asyncio.gather(waiting,return_exceptions=True)
        await pieces.aclose()

def edge(text,lang,write,stopped):
    global _failed
    if not plain(text).strip():
        return
    said = False
    def out(raw):
        nonlocal said
        said = True
        return write(raw)
    problem = 'no sound came'
    for attempt in range(2):
        try:
            if asyncio.run(_edge(text,lang,out,stopped,Whole if attempt else Decoder)):
                _failed = 0
                return
        except Exception as exc:
            problem = type(exc).__name__
        if said or stopped():
            break                   # never start the same sentence again
    _failed += 1
    if _failed<3:
        raise Busy(NAME+' did not answer: '+problem)          # only this sentence uses the local voice
    _failed = 0
    raise FishError(NAME+' does not answer ('+problem+'). Run Ryan-Setup.cmd again, it fetches the newest version')

def play(key,text,lang,write,stopped):
    """Send the text and hand over sound as it arrives. Raises before any sound if nothing came."""
    global _line,first
    if key.get('edge'):
        return edge(text,lang,write,stopped)
    now = time.monotonic()
    while _sent and now-_sent[0]>60:
        _sent.popleft()
    if len(_sent)>=PER_MINUTE:
        raise Busy('Too many sentences in one minute')
    headers = {'Ocp-Apim-Subscription-Key':key['key'],'Content-Type':'application/ssml+xml','X-Microsoft-OutputFormat':'raw-24khz-16bit-mono-pcm','User-Agent':'Jarvis'}
    begun = time.perf_counter()
    for attempt in range(2):
        reused = _line is not None
        try:
            _line = _line or connect(key['region'])
            _sent.append(now)
            _line.request('POST','/cognitiveservices/v1',ssml(text,lang),headers)
            answer = _line.getresponse()
            break
        except (OSError,http.client.HTTPException) as exc:
            drop()
            # A connection that was open for a while may have been closed at the other end.
            if not reused or attempt or stopped():
                raise FishError('No connection to Microsoft') from exc
    if answer.status!=200:
        drop()
        raise FishError(f"{WHY.get(answer.status,'Service unavailable')} (HTTP {answer.status})")
    spare,heard = b'',False
    try:
        while True:
            block = answer.read1(4096)
            if stopped():
                drop()
                return
            if not block:
                break
            block = spare+block
            size = len(block)//2*2
            spare = block[size:]
            if size:
                if not heard:
                    heard,first = True,time.perf_counter()-begun
                if not write(block[:size]):
                    drop()
                    return
    except (OSError,http.client.HTTPException) as exc:
        drop()
        raise FishError('The connection to Microsoft broke') from exc
    if not heard:
        drop()
        raise FishError('Microsoft sent no sound')

# ---- Ryan-Setup.cmd and Ryan-Official-Setup.cmd ----

SAMPLES = (('en','At your service, Sir. This is how I will sound from now on.'),('nb','God dag. Jeg kan også snakke norsk når du ber om det.'))
def yes(question,default):
    said = input(question).strip().lower()
    return default if not said else said in ('y','yes','j','ja')

def listen(key):
    import sounddevice as sd
    for lang,text in SAMPLES:
        with sd.RawOutputStream(samplerate=RATE,channels=1,dtype='int16') as out:
            play(key,text,lang,lambda raw:out.write(raw) or True,lambda:False)
        print(f'   {VOICES[lang][1]}: first sound after {first:.2f} s')

def setup():
    print('Ryan and Finn | Microsoft voices for Maya, with edge-tts\n')
    print('No account or key is needed. Text that Maya speaks with these voices is sent to Microsoft.')
    print('The microphone stays on this PC.\n')
    print('Listen:')
    listen(dict(edge=True))
    print('\nIt works.\n')
    choose()

def official_setup():
    from getpass import getpass
    import activity
    print('Ryan and Finn | the official Microsoft service, with your own key\n')
    print('The steps at Microsoft are in Ryan-Official-Setup.txt. Choose the price tier Free F0 there.')
    print('Text that Maya speaks with these voices is sent to Microsoft. The microphone stays on this PC.\n')
    old = official()
    text = getpass('Paste KEY 1 (hidden), Enter to keep the saved one, or type REMOVE: ').strip()
    if text=='REMOVE':
        KEY.unlink(missing_ok=True)
        print('Key removed.')
        return
    if text:
        region = input('Region, as shown next to the key [norwayeast]: ').strip().lower().replace(' ','') or 'norwayeast'
        key = dict(key=text,region=region)
        if not check(text,region):
            raise FishError('This does not look like a key and region from Azure. Nothing was sent.')
    elif old:
        key = old
    else:
        print('No changes made.')
        return
    print('\nListen:')
    listen(key)
    save(key['key'],key['region'])
    print('\nIt works. The key is saved, encrypted for this Windows user.\n')
    choose()

def choose():
    import subprocess
    import sys
    import activity
    from config import VOICE
    activity.save('fish',True)          # the cloud voice is on
    activity.save('output',True)
    print('Answers about your mail, calendar, files, screen, memory and reminders are private.')
    print('No:  they stay on this PC and use the old local voice.')
    print('Yes: Ryan reads those too, and that text is also sent to Microsoft.')
    private = yes('Let Ryan read private answers? [y/N] ',False)
    activity.save('voice_private',private)
    path = VOICE.parent/(NORWEGIAN+'.onnx')
    if not path.is_file() and yes('\nDownload a simple Norwegian voice for private answers and when the internet is down, about 63 MB? [Y/n] ',True):
        if subprocess.run([sys.executable,'-m','piper.download_voices','--download-dir',str(VOICE.parent),NORWEGIAN]).returncode:
            print('That download failed. Everything else works.')
    print('\nDone. Start Maya and say: Hey Maya, say good morning in Norwegian.')

NORWEGIAN = 'nb_NO-talesyntese-medium'

if __name__=='__main__':
    import sys
    try:
        official_setup() if 'official' in sys.argv else setup()
    except (FishError,OSError,ImportError,EOFError,KeyboardInterrupt) as exc:
        print('\nNot changed.',exc)
        raise SystemExit(1)
