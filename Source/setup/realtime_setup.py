"""Realtime-Voice-Setup.cmd: puts RealtimeTTS, and if wanted RealtimeSTT, into a Python of their own, tries them, and only then switches them on.

Nothing in the Python of JARVIS changes. PyTorch comes in the version for the processor, because the one for graphics cards needs NVIDIA."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import re
import subprocess
import sys
import time
import places
from config import BASE

def put(path,**new):
    """Changes these lines in .env and leaves everything else as it is."""
    text = path.read_text(encoding='utf-8-sig') if path.is_file() else ''
    for name,value in new.items():
        line = f'{name}={value}'
        if re.search(rf'(?m)^{name}=',text):
            text = re.sub(rf'(?m)^{name}=.*$',lambda m:line,text)
        else:
            text = text.rstrip('\r\n')+'\n'+line+'\n' if text.strip() else line+'\n'
    path.write_text(text,encoding='utf-8')

def yes(question):
    return input(question+' (y/n) ').strip().lower() in ('y','yes','j','ja')

def pip(*args):
    import realtime
    if subprocess.run([str(realtime.python()),'-m','pip','install','--disable-pip-version-check',*args]).returncode:
        raise OSError('The download failed. Check the internet and run this again.')

def try_voice():
    """Speaks into nothing and times it. Returns (seconds until the first sound, seconds of sound per second)."""
    import realtime
    print('\nStarting the voice. The first time it fetches its model, about 330 MB...')
    v = realtime.Voice()
    v.line = realtime.Line('tts',v.told,lambda *packet:v.inbox.put(packet),online=True)
    if not wait(v.line,900):
        raise OSError('The voice did not start. '+v.line.trouble)
    best = None
    for text in ('At your service. The fast voice is ready.','It is a quarter past nine, and you have two new messages.','Euro Truck Simulator is running, so I keep this short.'):
        size,begun = 0,time.perf_counter()
        def write(raw):
            nonlocal size
            size += len(raw)
            return True
        v.play(text,'en',write,lambda:False)
        spent = time.perf_counter()-begun
        now = v.first,size/2/v.rate/spent
        print(f'   first sound after {now[0]:.2f} s, {now[1]:.1f} times as fast as speech')
        best = now if best is None or now[0]>best[0] else best       # the slowest counts
    v.line.close()
    return best

def wait(line,seconds):
    end = time.monotonic()+seconds
    while time.monotonic()<end and not line.gone.is_set():
        if line.ready.wait(.5):
            return True
    return False

def try_ears():
    """Plays test sentences to it and compares the words. Returns (likeness, slowest answer in seconds)."""
    import numpy as np
    import hearing
    import live
    import realtime
    print('\nStarting the hearing. The first time it fetches two models, about 560 MB...')
    ears = realtime.Ears(online=True)
    if not wait(ears.line,900):
        raise OSError('The hearing did not start. '+ears.line.trouble)
    good,slow = [],0
    for phrase,samples in hearing.recordings(live.TESTS):
        ears.events()
        ears.wake()
        raw = (np.concatenate([np.zeros(3200),samples,np.zeros(24000)])*32767).clip(-32768,32767).astype(np.int16).tobytes()
        spoken = time.monotonic()+(len(samples)+3200)/16000
        for i in range(0,len(raw),640):
            ears.feed(raw[i:i+640])
            time.sleep(.0195)
        text,end = '',time.monotonic()+15
        while not text and time.monotonic()<end:
            text = next((e['text'] for e in ears.events() if e.get('text')),'')
            time.sleep(.02)
        slow = max(slow,time.monotonic()-spoken) if text else 15
        good.append(live.likeness(phrase,text))
        print(f'   {text or "nothing"}')
    ears.close()
    return sum(good)/len(good),slow

def main():
    import live
    import realtime
    print('Fast local voice for Jarvis\n')
    print('This makes a separate Python folder, .venv-realtime, about 2 GB. The voice is called George, a British man, and speaks on this PC.')
    print('Ryan stays installed. The button on the page changes between the two, and he takes over when George fails.\n')
    if not realtime.python().is_file():
        subprocess.run([sys.executable,'-m','venv',str(realtime.PLACE)],check=True)
    pip('--upgrade','pip')
    pip('torch','torchaudio','--index-url','https://download.pytorch.org/whl/cpu')
    pip('realtimetts[kokoro]>=0.8,<0.9')
    first,speed = try_voice()
    if speed<1.2:
        print(f'\nThis PC makes the voice only {speed:.1f} times as fast as speech, so it would stutter. Maya keeps the current voice.')
    else:
        put(places.CONFIG/'.env',TTS_ENGINE='realtime')
        print(f'\nJarvis will use the fast voice. The slowest first sound came after {first:.2f} s.')
    print('\nBreaking in: may anything you say stop Maya while she talks? With loudspeakers she learns to tell your voice from her own, but loud')
    print('sound from a game or a video can also stop her. Without this, "Hey Maya" and Caps Lock stop her, as before.')
    if yes('Stop at any voice?'):
        put(places.CONFIG/'.env',INTERRUPT='voice')
    # RealtimeSTT is not offered any more: its wake words are a fixed list, and Maya is not on it. try_ears stays for a word of your own in REALTIME_WAKE_WORD.
    print('\nDone. Restart Maya. To go back, remove TTS_ENGINE or STT_ENGINE from .env.')

if __name__=='__main__':
    try:
        main()
    except (OSError,EOFError,KeyboardInterrupt,subprocess.SubprocessError,Exception) as exc:
        print('\nStopped:',str(exc)[:400],'\nJarvis goes on with the voice and hearing she has.')
        raise SystemExit(1)
