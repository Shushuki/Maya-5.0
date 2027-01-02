"""The ears of the private call with the iPhone: is that Robin, or the frying pan? Does Robin want to interrupt her?

Loudness alone never decides. What counts is, one after the other:
1. a small network (Silero) says for every 32 ms how much it sounds like speech, and a floor follows the noise of the room
2. enough speech while she talks: she gets quieter ('duck'), and nothing else yet
3. the words so far are read. Words of her own line are her echo. A stop word ends her at once, and so do enough real words
4. no words: she gets louder again ('back') and goes on

No sound is kept, no network connection, no graphics card. This file decides, and companion.py does.
"""
import difflib
import math
import re
from collections import deque
from dataclasses import dataclass, replace

RATE,STEP = 16000,512            # 32 ms
MS = 1000*STEP/RATE

@dataclass(frozen=True)
class Profile:
    name:str
    lead:int                     # ms of speech until she gets quieter
    words:int                    # real words until she stops. 0: only stop words
    sure:float                   # how sure the hearing has to be about these words, 0 to 1
    speech:float                 # from which value on a moment counts as speech
    above:float                  # dB over the noise of the room
    end:int                      # ms of silence that end Robin's sentence

PROFILES = dict(
    quiet=Profile('Quiet room',150,1,.35,.45,5,600),
    normal=Profile('Normal',250,2,.45,.5,7,700),
    kitchen=Profile('Kitchen',400,3,.5,.6,8,800),
    noisy=Profile('Noisy',600,4,.6,.7,9,900),
    finish=Profile('Let Maya finish',400,0,.5,.6,8,800))

def tuned(name,sensitive=0,end=0):
    """A profile with Robin's own setting: sensitive from -5 (hears less) to 5 (hears more), end in ms (0: that of the profile)."""
    p = PROFILES.get(name,PROFILES['normal'])
    s = max(-5,min(5,int(sensitive or 0)))
    return replace(p,speech=max(.3,min(.9,p.speech-s*.04)),above=max(2,p.above-s),lead=int(max(96,p.lead-s*30)),end=int(max(300,min(2000,end))) if end else p.end)

# ---- words ----

_NAME = r"(?:(?:hey|ok(?:ay)?|no|please|um+|uh+|maya|mya|maia|my a|my|maja|mia)[ ,.!]+)*"
STOP = re.compile(rf"^\W*{_NAME}(?:stop(?: (?:it|that|talking|speaking|now|please|maya))*|wait(?: (?:wait|a (?:second|sec|minute|moment)|up|please|maya))*|hold on(?: (?:a (?:second|sec|minute|moment)|maya))?|hang on|"
    r"listen(?: to me)?|(?:just )?(?:one|a) (?:second|sec|moment|minute)|shut up|be quiet|quiet|silence|enough|pause|let me (?:talk|speak|finish)|not now)\b",re.I)
_JUNK = re.compile(r"^\W*(?:(?:thank you|thanks)(?: (?:so much|very much|for watching))?|you|bye(?:[ -]bye)?|okay|subtitles? by .*|please subscribe.*|(?:h+m+|m+h*m*|u+h+|a+h+|o+h+|e+h+)|\[.*\]|\(.*\)|♪.*)\W*$",re.I)
# Short words that are an answer when she is silent, and no reason to stop her when she speaks
_NOD = re.compile(r"^\W*(?:(?:yeah|yes|yep|yup|ok(?:ay)?|right|sure|true|nice|cool|wow|haha+|ha|lol|mhm|uh-?huh|no way|really|oh|ah|i see)\W*)+$",re.I)

def words(text):
    return re.findall(r"[a-zæøå0-9']+",str(text).lower())
def stops(text):
    return bool(STOP.search(str(text)))
def own(text,line):
    """Is this only what she said herself, out of the loudspeaker? line: what she said in the last seconds."""
    said,hers = words(text),words(line)
    if not said or not hers:
        return False
    part = difflib.SequenceMatcher(None,said,hers,autojunk=False)
    same = sum(b.size for b in part.get_matching_blocks() if b.size>1)           # single words like "the" are in every line
    if len(said)<3:                                  # one or two words: only when they stand in her line exactly so
        return any(hers[i:i+len(said)]==said for i in range(len(hers)-len(said)+1))
    return same/len(said)>=.6
def junk(text,sure=1.):
    """What the hearing invents out of noise. A real "thank you" is clear, an invented one is not."""
    t = str(text).strip()
    return not words(t) or sure<.3 or bool(_JUNK.match(t)) and sure<.72
def verdict(text,sure,line,p):
    """What the words mean while she speaks: 'stop' (a stop word), 'talk' (Robin talks to her), 'echo', 'nod' or '' (nothing sure)."""
    if not words(text):
        return ''
    if stops(text) and sure>=.3 and not own(text,line):
        return 'stop'
    if own(text,line):
        return 'echo'
    if junk(text,sure):
        return ''
    if _NOD.match(text):
        return 'nod'
    if p.words and len(words(text))>=p.words and sure>=p.sure:
        return 'talk'
    return ''

# ---- sound ----

def level(frame):
    import numpy as np
    x = np.asarray(frame,dtype='float32')
    return 20*math.log10(max(1e-5,float(np.sqrt(np.mean(x*x))))) if len(x) else -100.

class Silero:
    """The network that faster-whisper brings along, one step after the other. About 0.1 ms for each step on the processor."""
    def __init__(self,path=None):
        import numpy as np
        import onnxruntime
        if path is None:
            import faster_whisper
            from pathlib import Path
            found = sorted((Path(faster_whisper.__file__).parent/'assets').glob('silero_vad*.onnx'))
            path = next(p for p in reversed(found) if 'encoder' not in p.name and 'decoder' not in p.name)
        opts = onnxruntime.SessionOptions()
        opts.inter_op_num_threads = opts.intra_op_num_threads = 1
        opts.log_severity_level = 4
        self.net = onnxruntime.InferenceSession(str(path),opts,providers=['CPUExecutionProvider'])
        if {i.name for i in self.net.get_inputs()}!={'input','h','c'}:
            raise RuntimeError('another version of the speech network')
        self.np = np
        self.reset()
    def reset(self):
        np = self.np
        self.h = self.c = np.zeros((1,1,128),'float32')
        self.tail = np.zeros(64,'float32')
    def __call__(self,frame):
        np = self.np
        x = np.concatenate([self.tail,frame]).astype('float32')[None]
        out,self.h,self.c = self.net.run(None,dict(input=x,h=self.h,c=self.c))
        self.tail = frame[-64:]
        return float(np.ravel(out)[0])

class Ears:
    """feed(one step of sound) -> what happened, a list of (name, data):
      'begin' None        Robin began to say something (she is silent)
      'duck' None         maybe Robin interrupts her: make her quieter
      'back' why          it was nothing: as loud as before
      'read' sound        read these words now, and give them to words()
      'nothing' None      what began was only a noise
      'heard' sound       a whole sentence of Robin, to be read and answered
    words(text, sure, last) -> 'stop', 'talk' or '' while she speaks.
    speaking: she is heard on the phone now. line: what she said in the last seconds."""
    def __init__(self,net,profile='normal',sensitive=0,end=0):
        self.net = net
        self.p = tuned(profile,sensitive,end)
        self.speaking,self.line = False,''
        self.floor = -55.
        self.before = deque(maxlen=12)               # 0.4 s: the begin of a word is softer than its middle
        self.count = dict(ducks=0,false=0,stops=0,echo=0)
        self.clear()
    def setting(self,profile,sensitive=0,end=0):
        self.p = tuned(profile,sensitive,end)
    def clear(self):
        self.part,self.voiced,self.still,self.on = [],0,0,False
        self.low = False                             # she is quieter now
        self.asked = 0                               # ms of speech at the last reading
        self.sure = False                            # it is clear that Robin talks to her
        self.over = False                            # this began while she spoke
        self.tired = False                           # this noise made her quieter for long enough
        self.hits = deque(maxlen=6)
    def _quiet(self,why,out):
        if self.low:
            self.low = False
            self.count['false'] += why!='stop'
            out.append(('back',why))
    def feed(self,frame):
        out = []
        loud,prob = level(frame),self.net(frame)
        p = self.p
        # Next to a running tap a voice is hardly louder than the room. Then the network has to be very sure
        talk = prob>=p.speech and loud>=self.floor+p.above or prob>=max(.72,p.speech+.1) and loud>=self.floor+.8
        if prob<.25:                                 # the noise of the room. Quickly down, slowly up, and never from speech
            self.floor += (loud-self.floor)*(.15 if loud<self.floor else .03)
            self.floor = max(-75.,min(-18.,self.floor))
        self.hits.append(talk)
        if not self.on:
            self.before.append(frame)
            if sum(self.hits)>=3:
                self.on,self.part = True,list(self.before)
                self.before.clear()
                self.voiced,self.still,self.over = sum(self.hits)*MS,0,self.speaking
                if not self.over:
                    out.append(('begin',None))
            return out
        self.part.append(frame)
        if talk or prob>=p.speech*.75 and loud>=self.floor+2:          # inside a sentence a soft sound counts too
            self.voiced += MS
            self.still = 0
        else:
            self.still += MS
        if self.over and not self.sure:
            if not self.low and not self.tired and p.words and self.voiced>=p.lead:
                self.low = True
                self.count['ducks'] += 1
                out.append(('duck',None))
            if self.low and self.voiced>=p.lead+2200:             # so long, and still no words: a pan, a fan, water
                self.tired = True
                self._quiet('noise',out)
            if self.voiced>=p.lead and self.voiced-self.asked>=(900 if self.tired else 350) and self.still<200:
                self.asked = self.voiced
                out.append(('read',self._sound()))
            if self.still>=450:                      # a short word, or a noise
                if self.voiced>=120:
                    out.append(('last',self._sound()))         # also "wait!" is shorter than the time until she gets quieter
                else:
                    self._quiet('noise',out)
                self._off()
                return out
        elif self.still>=p.end or len(self.part)*MS>=30000:
            if self.voiced>=160:
                out.append(('heard',self._sound()))
            elif not self.over:
                out.append(('nothing',None))
            self._quiet('over',out)
            self._off()
        return out
    def _off(self):
        low = self.low
        self.part,self.voiced,self.still,self.on,self.asked,self.sure,self.over,self.tired = [],0,0,False,0,False,False,False
        self.hits.clear()
        self.low = low
    def _sound(self):
        import numpy as np
        return np.concatenate(self.part) if self.part else np.zeros(0,'float32')
    def words(self,text,sure,last=False):
        """The answer to 'read' (last False) and 'last' (True). Returns (what, events)."""
        out = []
        what = verdict(text,sure,self.line,self.p)
        if what in ('stop','talk'):
            self.count['stops'] += 1
            self.low = False
            if what=='talk' and not last:
                self.sure = True                     # the rest of the sentence still comes, as 'heard'
            else:
                self._off()
            return what,out
        self.count['echo'] += what=='echo'
        if last:
            self._quiet(what or 'noise',out)
        return '',out

# ---- reading words ----

LEAST = 800                       # 8 s. Whisper looks at 30 s even for one word. With 8 s it took 0.25 s instead of 1.2 s on Robin's PC, and the words were as good. With 5 s it began to stutter
def read(model,samples,quick=False,hints=''):
    """(text, how sure from 0 to 1) with the hearing that Maya has already. quick: for the question if she should stop."""
    from faster_whisper.audio import pad_or_trim
    from faster_whisper.tokenizer import Tokenizer
    picture = model.feature_extractor(samples)
    picture = pad_or_trim(picture,min(3000,max(LEAST,len(samples)//160+100)))
    words_ = Tokenizer(model.hf_tokenizer,False)
    before = [words_.sot_prev,*words_.encode(' '+hints.strip())[-200:]] if hints and not quick else []
    got = model.model.generate(model.encode(picture),[[*before,words_.sot,words_.no_timestamps]],beam_size=1 if quick else 3,max_length=len(before)+(40 if quick else 220),
        return_scores=True,return_no_speech_prob=True)[0]
    text = words_.decode(got.sequences_ids[0]).strip()
    return ('',0.) if stuck(text) else (text,math.exp(min(0.,got.scores[0]))*(1-min(1.,max(0.,got.no_speech_prob))*.6))
def stuck(text):
    """Out of noise it sometimes writes the same word again and again."""
    w = words(text)
    return len(w)>7 and len(set(w))<=len(w)/3
