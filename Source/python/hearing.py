"""Choose the speech recognition model. Run this file to download the better one and time it on this PC."""
import json
import re
import time
import places
from config import MODELS,VOICE,env,DATA

DEFAULT = 'base.en'
BETTER = 'small.en'
MORE = ('medium.en','large-v3-turbo')        # only when Robin's own voice test chose one of them, see my_voice.py
LIMIT = 2.0        # seconds a short command may take
CHOICE = DATA/'hearing.json'
# Names in here are recognised far better. No commands: silence must never turn into one.
PROMPT = ('A voice assistant named Maya. Hey Maya! Games: Euro Truck Simulator 2, ETS 2, American Truck Simulator, ATS, '
          'World of Warcraft, Live for Speed. Trucks: Scania, Volvo, DAF, MAN, Iveco, Renault, Mercedes-Benz, Kenworth, Peterbilt. '
          'Places: Norway, Oslo, Brumunddal, Hamar. Websites: Google, Wikipedia, YouTube, Finn.no, Komplett.no, VG.no, NRK.no. My mail, my e-mail, Gmail, my calendar. Build me a PC.'+
          # Your own names and words, from WORDS in .env
          (' Also: '+env('WORDS','').strip()[:300]+'.' if env('WORDS','').strip() else ''))
PHRASES = ('Hey Maya, go back a page.','Search for red shoes on this website.','Open the second product and scroll down.',
           'Find the tallest waterfall in Norway and save it as a note.')

def settings():
    try:
        data = json.loads(CHOICE.read_text())
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}

def change(**new):
    CHOICE.write_text(json.dumps(dict(settings(),**new)))

# Everything up to and including the name. The recording starts a moment before it.
# Maya, and how the two speech models write her name down: Maia, Maja, Meyer, Haymaya, Hi Meyer.
CALL = (r"(?:hey|hi|hay|hei)[,.!]? ?(?:maya|maia|maja|maiya|mayah|mya|myah|meyer|meier|mayer|myer|amaya|emmaya|emaya|my ah|my uh)|(?:hey|hay)[,.!]? ma|(?:he|hello|ok|okay|yo)[,.!]? (?:maya|maia|maja)"
        r"|(?:hay|hey|he|hi|hai|hei|i|a|e)m?(?:maya|meyer)")
ALONE = r"(?:maya|maia|maja|maiya)\b(?!'s| (?:civili[sz]ation|calendar|empire|culture|people|temples?|pyramids?|ruins|language|software|angelou))"
NAME = re.compile(rf"^.{{0,40}}?\b(?:{CALL})\b[,.!? ]*|^{ALONE}[,.!? ]*",re.I)
def command(words):
    """What was said after the name."""
    return NAME.sub('',words.strip(),count=1).strip()

# Her old name. It does nothing any more, except for the seizure log: in an emergency an old habit must not cost time.
OLD = re.compile(r"^.{0,40}?\b(?:hey|hi|hay),? ?(?:jarvis|jarvus|jervis|jarves|javis|garvis|travis|charvis|jars|joris|harvis|darvis|jarvis's)\b[,.!? ]*|^(?:jarvis|jarvus|jervis)\b[,.!? ]*",re.I)
def old_command(words):
    return OLD.sub('',command(words),count=1).strip()

def urgent(words):
    """True when this sentence is for the seizure log."""
    import sys
    care = sys.modules.get('jarvis_plugin_seizure_tracker')
    try:
        return bool(care and words and care.parse(words))
    except Exception:
        return True                # better one sentence too many than one too few

WAKE = MODELS/'hey_maya.onnx'      # made on this PC, see setup/wake_word

def chosen():
    """A model set by hand in .env wins. Otherwise the one that passed the speed test."""
    setting = env('WHISPER',DEFAULT)
    if setting!=DEFAULT:
        return setting
    name = settings().get('model')
    return name if name in (DEFAULT,BETTER,*MORE) else DEFAULT

def mmss(seconds):
    """65 -> '01:05', and 1:01:05 from an hour on."""
    seconds = max(0,int(seconds))
    hours,rest = divmod(seconds,3600)
    return (f'{hours}:' if hours else '')+f'{rest//60:02d}:{rest%60:02d}'

class Stop(Exception):
    pass

def long_model():
    """(model, knows other languages) for recordings. Its own copy with half of the processor, so commands are still heard in between."""
    from faster_whisper import WhisperModel
    import os
    mine = env('MEDIA_WHISPER','').strip()
    names = [mine] if mine else ['small',chosen(),DEFAULT]        # 'small' knows many languages; Video-Coach-Setup.cmd fetches it
    for name in names:
        try:
            model = WhisperModel(name,device='cpu',compute_type='int8',local_files_only=True,cpu_threads=max(2,min(8,(os.cpu_count() or 4)//2)))
            return model,not name.endswith('.en')
        except Exception:
            continue
    return load()[1],False

PIECE = 600           # seconds that are written down at a time
def timed(samples,heard=None,stopped=lambda:False,model=None):
    """([(start, end, text)], other languages too) of a long recording. samples: whole numbers, 16000 a second. heard(second) tells how far it is."""
    import numpy as np
    model,many = model or long_model()
    rows,at,language = [],0,None if many else 'en'
    while at<len(samples):
        end = min(len(samples),at+PIECE*16000)
        if end<len(samples):
            # Cut where it is quiet, so no word is split
            tail = np.abs(np.asarray(samples[end-20*16000:end],np.float32))
            blocks = tail[:len(tail)//4800*4800].reshape(-1,4800).mean(1)
            end = end-20*16000+int(blocks.argmin())*4800+2400
        part = np.asarray(samples[at:end],np.float32)/32768
        found,info = model.transcribe(part,language=language,beam_size=1,vad_filter=True,condition_on_previous_text=False)
        begin = at/16000
        for s in found:
            if stopped():
                raise Stop
            text = ' '.join(s.text.split())
            if text and s.no_speech_prob<.6 and s.avg_logprob>-1.2:
                rows.append((begin+s.start,begin+s.end,text))
            if heard:
                heard(begin+s.end)
        if stopped():
            raise Stop
        if many and rows and not language:
            language = getattr(info,'language',None)
        at = end
    return rows,many

current = None         # the careful model that is loaded, shared with the phone
_CACHED_LOAD = None
def load():
    global _CACHED_LOAD
    if _CACHED_LOAD is not None:
        return _CACHED_LOAD
    """(name, model), falling back to the default if the better one is missing."""
    from faster_whisper import WhisperModel
    name = chosen()
    try:
        _CACHED_LOAD = (name,ready(WhisperModel(name,device='cpu',compute_type='int8',local_files_only=True)))
        return _CACHED_LOAD
    except Exception:
        if name==DEFAULT:
            raise
        _CACHED_LOAD = (DEFAULT,ready(WhisperModel(DEFAULT,device='cpu',compute_type='int8',local_files_only=True)))
        return _CACHED_LOAD

def ready(model):
    """The first run is slow, so do it before the user speaks."""
    import numpy as np
    segments,_ = model.transcribe(np.zeros(16000,dtype='float32'),language='en',beam_size=3,initial_prompt=PROMPT)
    list(segments)
    return model

def taught():
    """{heard: meant} that Robin corrected. plugins/speech_adapter.py keeps it."""
    try:
        data = json.loads((places.STATE/'my_speech_map.json').read_text('utf-8'))
        return {str(k):str(v) for k,v in data.items()} if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}
def hints():
    """Names that are recognised better when they stand here, and the newest words that Robin had to correct."""
    mine = ', '.join(dict.fromkeys(reversed([v for v in taught().values() if len(v)<40])))[:220]
    return PROMPT+(' Robin says: '+mine+'.' if mine else '')
NOTE = ("Robin said this with the microphone, and the speech recognition gets words wrong: a word can stand for another one that sounds like it. Take the meaning that fits this talk, and answer that. "
    "Only when no meaning fits, ask one short friendly question about the part that is unclear. Never say anything about how Robin speaks, never joke about it, and never mention this note.")
def note():
    """For the brain: this sentence was heard and not typed."""
    import journal
    row = journal.current.get()
    return NOTE if row and getattr(row,'source','')=='voice' else ''

def transcribe(model,samples,plain=False):
    """plain: only what the model heard, for a comparison."""
    segments,_ = model.transcribe(samples,language='en',beam_size=3,vad_filter=True,initial_prompt=PROMPT if plain else hints(),
                                  condition_on_previous_text=False,temperature=(0.,.4),max_new_tokens=200)        # without an end it tried unclear speech again and again, up to 20 seconds
    text = ' '.join(s.text for s in segments).strip()
    return text if plain else meant(text)

def meant(text):
    """With the words that Robin corrected."""
    try:
        import sys
        p_dir = str(places.BASE/'plugins')
        if p_dir not in sys.path:
            sys.path.insert(0, p_dir)
        from speech_adapter import normalize_speech
        return normalize_speech(text)
    except Exception:
        return text

SHORT = re.compile(r"(?:yes|yeah|yep|yup|no|nope|sure|okay|ok|go|go ahead|start|stop|cancel|do it|yes please|no thanks|no thank you|yes,? (?:press|click|do|start|type) it)[.!,]*",re.I)
def missed(model,samples,spoken):
    """A second try when the live model heard nothing at all. spoken: seconds of real sound.
    On noise this model likes to make up polite phrases, or to repeat its own hints. Those do not count."""
    segments,_ = model.transcribe(samples,language='en',beam_size=3,vad_filter=False,condition_on_previous_text=False,temperature=0.,max_new_tokens=60,initial_prompt='Maya, coding brain, creative brain, fast brain, Devstral, Dolphin, Postiz, ComfyUI, DaVinci Resolve, GitHub, YouTube Shorts, seizure, Brumunddal. Yes. No. Yes, start. Go ahead. Hey Maya.')
    text = command(' '.join(s.text for s in segments).strip())
    plain = re.sub(r"[^\w' ]",'',text.lower()).strip()
    if not plain or SHORT.fullmatch(text.strip()):
        return text.strip()
    made_up = plain in ('thank you','thanks','thanks for watching','thank you for watching','you','bye','bye bye','so','the','i','oh','uh','um','hmm') or plain in re.sub(r"[^\w' ]",'',PROMPT.lower())
    return '' if made_up or len(plain.split())>spoken*5+1 else text

def recordings(phrases=PHRASES):
    """Say the test phrases with the local Piper voice, at the 16 kHz Whisper expects."""
    import numpy as np
    from piper import PiperVoice
    voice = PiperVoice.load(str(VOICE))
    for phrase in phrases:
        chunks = list(voice.synthesize(phrase))
        raw = np.frombuffer(b''.join(c.audio_int16_bytes for c in chunks),np.int16).astype('float32')/32768
        rate = voice.config.sample_rate
        at = np.arange(0,len(raw),rate/16000)
        yield phrase,np.interp(at,np.arange(len(raw)),raw).astype('float32')

def measure(model,clips):
    transcribe(model,clips[0][1])     # the first run also prepares the model
    times = []
    for phrase,samples in clips:
        start = time.perf_counter()
        text = transcribe(model,samples)
        times.append(time.perf_counter()-start)
        print(f'   {times[-1]:.1f} s  {text}')
    return max(times)

def main():
    from faster_whisper import WhisperModel
    clips = list(recordings())
    print('Current model,',DEFAULT)
    measure(WhisperModel(DEFAULT,device='cpu',compute_type='int8'),clips)
    print('Better model,',BETTER,'(downloads about 480 MB the first time)')
    slowest = measure(WhisperModel(BETTER,device='cpu',compute_type='int8'),clips)
    model = BETTER if slowest<=LIMIT else DEFAULT
    change(model=model,slowest=round(slowest,2))
    if model==BETTER:
        print(f'Maya will use {BETTER}. The slowest command took {slowest:.1f} s.')
    else:
        print(f'{BETTER} took {slowest:.1f} s, which is too slow here. Maya keeps {DEFAULT}.')
        print(f'To use it anyway, set WHISPER={BETTER} in .env.')
    if env('WHISPER',DEFAULT)!=DEFAULT:
        print('Note: WHISPER in .env is set by hand and decides instead.')

if __name__=='__main__':
    main()


