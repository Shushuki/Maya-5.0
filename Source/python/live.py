"""Live speech recognition: the words appear while the user speaks. Everything stays on this PC.

The engine runs in its own process. It brings its own copy of ONNX Runtime, which on Windows clashes with the one
that the wake word and the voice use. If anything goes wrong here, hearing.py takes over with the recording."""
import json
import os
import queue
import re
import struct
import subprocess
import sys
import threading
import time
from config import BASE,env,CODE,MODELS
import hearing

FOLDER = MODELS/'live-en'
NAME = 'sherpa-onnx-nemotron-speech-streaming-en-0.6b-560ms-int8-2026-04-25'
URL = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/'+NAME+'.tar.bz2'
SHA = '78e2b79fcf7271553a74402a76b771b09ea40117a39566a79f52235b23db6358'
FILES = {'encoder.int8.onnx':(652916849,'7d932213491ad355c6e5576705dc3494731a52af87d7a1b954559340147909d8'),
         'decoder.int8.onnx':(7257753,'0be9702c2f427a2b6bb241d298e0d3836a558de1f5b9fd3018f1cce6e2b3fa98'),
         'joiner.int8.onnx':(1735862,'a35eac38a22ebceb04d230ed7afe0d68f446ba6914a036b97f14fece95967e23'),
         'tokens.txt':(8952,'dc0b4584ab2e4ddbf888425c076c61b736e7356a015250db7d307e6f1a8188ff')}
PAD = bytes(32000*8//10)       # 0.8 s of silence pushes the last words through the model

def there():
    return all((FOLDER/n).is_file() and (FOLDER/n).stat().st_size==size for n,(size,_) in FILES.items())

def wanted():
    return hearing.settings().get('live') is True and env('LIVE','1')=='1' and there()

# ---- the other process ----

def worker(source,sink):
    """Commands on source: a letter, a length and data. Answers on sink: one line of JSON each."""
    import numpy as np
    import sherpa_onnx
    paths = {n.split('.')[0]:str(FOLDER/n) for n in FILES}
    ears = sherpa_onnx.OnlineRecognizer.from_transducer(**paths,num_threads=int(env('LIVE_THREADS','') or max(1,min(4,(os.cpu_count() or 4)//2))),
        sample_rate=16000,feature_dim=128,decoding_method='greedy_search',blank_penalty=1.0,provider='cpu')
    def say(**data):
        sink.write(json.dumps(data).encode()+b'\n')
        sink.flush()
    def hear(stream,raw):
        stream.accept_waveform(16000,np.frombuffer(raw,np.int16).astype('float32')/32768)
        while ears.is_ready(stream):
            ears.decode_stream(stream)
        return ears.get_result(stream)
    hear(ears.create_stream(),PAD*2)       # the first run is slow
    stream,shown = ears.create_stream(),''
    say(ready=True)
    while True:
        head = source.read(9)
        if len(head)<9:
            return
        kind,ticket,size = struct.unpack('<cII',head)
        data = source.read(size)
        if kind==b'S':
            stream,shown = ears.create_stream(),''
        elif kind==b'A':
            text = hear(stream,data)
            if text!=shown:
                shown = text
                say(id=ticket,text=text)
        elif kind==b'F':
            shown = hear(stream,PAD)
            say(id=ticket,text=shown,flush=True)

class Engine:
    def __init__(self):
        self.lock = threading.Lock()
        self.ready = threading.Event()
        self.answers = queue.Queue()
        self.shown = None          # told about every new word
        self.ticket = 0
        self.waiting = bytearray()
        self.started = time.monotonic()
        self.process = subprocess.Popen([sys.executable,'-B',str(CODE/'live.py'),'worker'],cwd=BASE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        threading.Thread(target=self._read,daemon=True).start()

    def _read(self):
        for line in self.process.stdout:
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if data.get('ready'):
                self.ready.set()
            elif data.get('id')==self.ticket:
                if data.get('flush'):
                    self.answers.put(data['text'])
                elif self.shown:
                    self.shown(data['text'])
        self.ready.clear()
        self.answers.put(None)

    def alive(self):
        return self.ready.is_set() and self.process.poll() is None

    def _send(self,kind,data=b''):
        try:
            with self.lock:
                self.process.stdin.write(struct.pack('<cII',kind,self.ticket,len(data))+data)
                self.process.stdin.flush()
            return True
        except (OSError,ValueError):
            self.ready.clear()
            return False

    def start(self,raw=b''):
        self.ticket += 1
        self.waiting = bytearray(raw)
        while not self.answers.empty():
            self.answers.get_nowait()
        return self._send(b'S')

    def feed(self,raw):
        self.waiting += raw
        if len(self.waiting)>=3200:            # 0.1 s at a time
            self._send(b'A',bytes(self.waiting))
            self.waiting.clear()

    def flush(self,wait=1.5):
        """All words so far, also the last one. None when the engine does not answer."""
        if self.waiting:
            self._send(b'A',bytes(self.waiting))
            self.waiting.clear()
        if not self._send(b'F'):
            return None
        try:
            return self.answers.get(timeout=wait)
        except queue.Empty:
            self.ticket += 1                   # a late answer must not count for the next sentence
            return None

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass

_engine = None
_tries = 0
def engine():
    """The running engine, also kept when the page is reloaded. None if it is not installed or keeps failing."""
    global _engine,_tries
    if _engine and _engine.process.poll() is None:
        return _engine
    if _tries>=3 or not wanted():
        return None
    _tries += 1
    try:
        _engine = Engine()
    except OSError:
        _engine = None
    return _engine

# ---- how long to wait, and how sure to be ----

OPEN = re.compile(r"(?:.*\b(?:and|or|to|for|the|a|an|at|in|on|of|with|from|about|my|your|that|is|are|by|as|than|then|but|because|if|when|every|called|named|like|say|into|until|till|between)"
    r"|(?:set|start|create|make)(?: me)?(?: an?| the)?(?: \w+)? (?:timer|alarm|reminder)|remind me|wake me(?: up)?|search|type|write|open|play|tell me|say|translate|remember|put|add|move|read|find|call it|look up|i want|can you|could you|please|um+|uh+|hmm+)",re.I)

# In a talk people stop to think in the middle of a sentence. After these words it goes on
TRAIL = re.compile(r".*\b(?:i (?:think|guess|mean|suppose|would say|was thinking|wanted|like the (?:idea|part|way))|you know|let me think|the (?:thing|problem|point|best part|worst part|first one|funny thing)(?: \w+){0,3} (?:is|was)|what i (?:\w+ ){0,3}\w+|maybe|perhaps|so|well|which|who|whose|where|just|really|very|kind of|sort of|also|i|we|he|she|they|it's|i'm|we're|they're|that's|his|their|our|"
    r"was|were|be|been|am|will|would|could|should|might|must|going|gonna|wanna|(?:told|asked|called|keep asking|showed|gave) (?:me|him|her|us|them))|(?:\w+ ){0,2}(?:yesterday|today|tomorrow|tonight)",re.I)
WHOLE = re.compile(r"(?:(?:and|so|but|hey|maya|ok|okay|well)[, ]+)*(?:what|why|how|when|where|who|which|are|is|do|does|did|can|could|will|would|have|has|should)\b.*",re.I)
# What may belong to the health log ends exactly as fast as before, also when it was heard badly
CARE = re.compile(r"\b(?:she|her|hers|s?he's|over|alarm|last(?:ed|s|ing)|minutes?|seconds?|how long|shak\w*|sei\w*|sea\w*|cea?s\w*|fits?|episodes?|convuls\w*|jerk\w*|twitch(?:ing|es)|blue|breath\w*|ambulance|doctor|hospital|emergency|sleep\w*|asleep|awake|wak\w+|conscious\w*|respon\w+|stopp?\w*|start\w*|beg[au]n\w*|end(?:ed|s)?|happen\w*|having|again|another|medic\w*|pills?|dose|timer|help|undo|wrong|girlfriend|normal|recover\w*|note|log)\b",re.I)
TALKING,THINKING,ASKING = 38,75,28
def pause(text,talk=False):
    """Frames of silence (20 ms each) after which the sentence is over. talk: no command that everybody knows, but a sentence in a conversation."""
    text = text.strip()
    if talk and text and not CARE.search(text) and not hearing.urgent(text) and not sure(text):
        flat = text.strip(' .,!?')
        if WHOLE.fullmatch(flat) and len(flat.split())>3 and re.search(r'\b(?:that|about|for|with|to|of|on|in|at|like|from)$',flat,re.I):
            return TALKING
        if OPEN.fullmatch(flat) or TRAIL.fullmatch(flat) or text.endswith((',','-')):
            return THINKING
        return ASKING if text.endswith('?') or WHOLE.fullmatch(flat) and len(flat.split())>3 else TALKING
    if not text:
        return 250             # only the name so far, so give him 5 seconds
    if OPEN.fullmatch(text.strip(' .,!?')) or text.endswith((',','-')):
        return 60              # it sounds unfinished
    return 16 if len(text.split())<=14 else 32

NAMES = ('remember','calendar_add')
def sure(text):
    """True when the words clearly are a known command, or small talk. Otherwise the careful model listens once more."""
    import phrases
    import quick
    import reminders
    import routing
    words = text.split()
    if hearing.SHORT.fullmatch(text.strip()):
        return True
    if len(words)>16:
        return False
    keep = reminders.waiting
    try:
        found = routing.route(text)
    except Exception:
        found = None
    finally:
        reminders.waiting = keep
    if found:
        return found[0] not in (*NAMES,'web_agent','inspect_website_stack','check_domain_dns_security')       # own names in here are heard better by the careful model
    return len(words)<=12 and quick.fits(phrases.tidy(text)) or quick.doubts(phrases.tidy(text)) or quick.polite(phrases.tidy(text)) is not None

# ---- Live-Hearing.cmd ----

def download():
    import hashlib
    import shutil
    import tarfile
    import urllib.request
    if there():
        print('The model is already here.')
        return
    if shutil.disk_usage(BASE).free<2_000_000_000:
        raise OSError('Not enough space. About 2 GB must be free for a moment.')
    FOLDER.mkdir(parents=True,exist_ok=True)
    archive = FOLDER/'download.tmp'
    try:
        digest,done,shown = hashlib.sha256(),0,-1
        with urllib.request.urlopen(URL,timeout=30) as r,archive.open('wb') as out:
            total = int(r.headers.get('Content-Length') or 463945051)
            while block := r.read(1<<20):
                out.write(block)
                digest.update(block)
                done += len(block)
                if done*20//total!=shown:
                    shown = done*20//total
                    print(f'   {min(100,shown*5)} %',end='\r',flush=True)
        if digest.hexdigest()!=SHA:
            raise OSError('The download is damaged or was changed. Nothing was installed.')
        print('   Unpacking, this takes a minute...')
        with tarfile.open(archive,'r:bz2') as tar:
            for member in tar:
                name = member.name.rsplit('/',1)[-1]
                if member.isfile() and name in FILES:
                    check = hashlib.sha256()
                    temp = FOLDER/(name+'.tmp')
                    with tar.extractfile(member) as src,temp.open('wb') as out:
                        while block := src.read(1<<20):
                            out.write(block)
                            check.update(block)
                    if check.hexdigest()!=FILES[name][1]:
                        raise OSError('A file of the model is wrong: '+name)
                    os.replace(temp,FOLDER/name)
        if not there():
            raise OSError('The model is incomplete.')
    finally:
        for left in FOLDER.glob('*.tmp'):
            left.unlink(missing_ok=True)

TESTS = ('Hey Maya, what time is it?','Hey Maya, check my mail.','Hey Maya, set a timer for ten minutes.','Hey Maya, search for Steam in Gmail.',
         'Hey Maya, what is on my calendar this week?','Hey Maya, tell me something about Norway.')

def likeness(a,b):
    from difflib import SequenceMatcher
    flat = lambda t:re.sub(r'[^a-z0-9 ]','',t.lower().replace('10','ten')).split()
    return SequenceMatcher(None,flat(a),flat(b)).ratio()

def setup():
    import numpy as np
    print('Live hearing for Jarvis\n')
    print('Downloads a speech model, about 460 MB. Nothing you say leaves this PC.\n')
    download()
    print('Starting the model...')
    ears = Engine()
    if not ears.ready.wait(90):
        raise OSError('The model did not start on this PC.')
    print('Testing it with a computer voice:')
    good,slowest = [],0
    for phrase,samples in hearing.recordings(TESTS):
        raw = (np.concatenate([np.zeros(4800),samples])*32767).clip(-32768,32767).astype(np.int16).tobytes()
        ears.start()
        for i in range(0,len(raw),640):
            ears.feed(raw[i:i+640])
            time.sleep(.004)                   # faster than real speech, which makes this a hard test
        begun = time.perf_counter()
        text = ears.flush(20) or ''
        spent = time.perf_counter()-begun
        good.append(likeness(phrase,text))
        slowest = max(slowest,spent)
        print(f'   {spent:.2f} s  {text}')
    ears.close()
    score = sum(good)/len(good)
    if score<.8:
        raise OSError(f'It understood only {score:.0%} of the test. Maya keeps the current hearing.')
    hearing.change(live=True)
    print(f'\nJarvis will use live hearing. It understood {score:.0%} of the test, and the slowest answer took {slowest:.2f} s.')
    print('The current model stays as a second pair of ears for longer sentences and names.')
    print('Restart Maya to use it. To switch it off, set LIVE=0 in .env.')

if __name__=='__main__':
    if 'worker' in sys.argv:
        # Other libraries may print. Only our own lines may reach the pipe.
        pipe = os.fdopen(os.dup(1),'wb')
        os.dup2(2,1)
        worker(sys.stdin.buffer,pipe)
    else:
        try:
            setup()
        except (OSError,ImportError,EOFError,KeyboardInterrupt) as exc:
            print('\nNothing changed.',exc)
            raise SystemExit(1)
