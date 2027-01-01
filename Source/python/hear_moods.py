"""Robin listens and decides how much mood her voice shows. "Hear Her Moods.bat" runs this. Only the chosen number is kept, in Data/state/voice_feel.json."""
import importlib.util
import io
import json
import sys
import wave
import places
from config import PLUGINS

LINES = (('happy','There you are! I kept your seat warm.'),('laughing','He bought a boat. Now he has two places where he does not fix things.'),('smug','I told you it was the left door. Take your time.'),('shocked','Wait, what? You did it on the first try?'),
    ('angry','Excuse me. That was my slice.'),('blush','That was kind. Do not tell anybody that I said so.'),('sad','I really hoped that would work out.'))
LEVELS = {'1':('a little',.5),'2':('clearly',1.),'3':('a lot',1.5)}

def voice():
    spec = importlib.util.spec_from_file_location('her_voice',PLUGINS/'kokoro_voice.py')
    kv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kv)
    return kv
def sound(kv,feel,text,strength):
    """One line in one mood, as a wav file in memory."""
    import numpy as np
    kv.STRENGTH,kv._strength,kv._LAST_LAUGH_TS = strength,lambda:strength,0.
    samples,rate = kv._make(('<laugh> ' if feel=='laughing' else '')+text,'~'+feel)
    out = io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate))
        w.writeframes((np.clip(samples,-1,1)*32767).astype('<i2').tobytes())
    return out.getvalue()
def keep(level):
    places.STATE.mkdir(parents=True,exist_ok=True)
    (places.STATE/'voice_feel.json').write_text(json.dumps(dict(strength=LEVELS[level][1])),'utf-8')

def main():
    import winsound
    print('Hear her moods\n\nYou hear the same lines three times: 1 a little, 2 clearly, 3 a lot.\nThen you choose the one that sounds best. One moment, her voice is loading.\n')
    kv = voice()
    def play(level):
        print(f'\n--- {level}: {LEVELS[level][0]} ---')
        for feel,text in LINES:
            print(f'   {feel:9} {text}')
            winsound.PlaySound(sound(kv,feel,text,LEVELS[level][1]),winsound.SND_MEMORY)
    for level in LEVELS:
        play(level)
    while True:
        got = input('\nWhich one is best? Type 1, 2 or 3 and Enter. To hear one again, type for example: again 2\n> ').strip().lower()
        if got.startswith('again') and got[-1:] in LEVELS:
            play(got[-1])
        elif got in LEVELS:
            keep(got)
            return print(f'\nGood. Maya uses "{LEVELS[got][0]}" from now on. You can run this again at any time.')

if __name__=='__main__':
    try:
        main()
    except (KeyboardInterrupt,EOFError):
        print('\nNothing was changed.')
