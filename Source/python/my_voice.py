"""Which hearing understands Robin best? He reads ten sentences, and every model writes down the same recording. What counts is his voice, not a table.

Run it with "Understand My Voice.bat" in the folder of Maya. The recordings stay in memory and are gone when the window closes. Only the name of the best model is kept."""
import re
import sys
import time
import hearing

SAY = ('Maya, what should we play tonight?','I am going to get some food, take over for five minutes.','Tell me a joke about a cat and a computer.','Did anybody send us a gift while I was away?',
    'That is not what I meant, I said tomorrow.','Switch to the gameplay scene, please.','What did the viewers talk about earlier?','I think the music is a little bit too loud.','Who is the best character in Harry Potter?','Thank you everybody for watching, see you next time.')
MODELS = {'base.en':'the one of today, 145 MB','small.en':'about 480 MB','medium.en':'about 1.5 GB','large-v3-turbo':'about 1.6 GB'}
LIMIT = 3.                       # seconds for one sentence. Longer than that, and a talk feels slow

def words(text):
    return re.findall(r"[a-z0-9]+",text.lower().replace("'",''))
def wrong(said,heard):
    """How many words are wrong, missing or too many."""
    a,b = words(said),words(heard)
    row = list(range(len(b)+1))
    for i,x in enumerate(a,1):
        last,row[0] = row[0],i
        for j,y in enumerate(b,1):
            last,row[j] = row[j],min(row[j]+1,row[j-1]+1,last+(x!=y))
    return row[-1]
def best(rows):
    """rows: (name, wrong words, seconds of the slowest sentence), the smallest model first. A bigger one must be clearly better, or it only costs time."""
    fast = [r for r in rows if r[2]<=LIMIT] or [min(rows,key=lambda r:r[2])]
    pick = fast[0]
    for r in fast[1:]:
        if r[1]<=pick[1]-2:
            pick = r
    return pick

def record(seconds=20):
    """From Enter to Enter."""
    import numpy as np
    import sounddevice as sd
    from config import env
    device = env('MIC_DEVICE','') or None
    parts = []
    with sd.InputStream(samplerate=16000,channels=1,dtype='int16',device=int(device) if device and device.isdigit() else device,callback=lambda data,*a:parts.append(data.copy())):
        input('   Recording. Press Enter when you are done. ')
    sound = np.concatenate(parts)[:,0].astype('float32')/32768 if parts else np.zeros(0,'float32')
    return sound[-seconds*16000:]

def main():
    import numpy as np
    from faster_whisper import WhisperModel
    print('Find the hearing that understands YOU best\n\nClose Maya first. Read each sentence the way you always talk. Do not try to speak more clearly.\n')
    clips = []
    for n,text in enumerate(SAY,1):
        input(f'{n} of {len(SAY)}:  {text}\n   Press Enter, then read it. ')
        sound = record()
        while len(sound)<8000 or float(np.abs(sound).max())<.01:
            input('   I heard nothing. Is the microphone on? Press Enter to try again. ')
            sound = record()
        clips.append((text,sound))
    print('\nThank you. Now every hearing listens to the same recordings.')
    print('The two big ones download about 3 GB together, once. They may be too slow for this PC, and then they are not used.')
    names = list(MODELS) if input('Try the big ones too? Type y and Enter, or only Enter for no: ').strip().lower()[:1] in ('y','j') else list(MODELS)[:2]
    rows = []
    for name in names:
        print(f'\n{name}, {MODELS[name]}. The first time it is downloaded, so this can take a while...')
        try:
            model = hearing.ready(WhisperModel(name,device='cpu',compute_type='int8'))
        except Exception as exc:
            print('   That one did not work: '+str(exc)[:160])
            continue
        bad,slow = 0,0.
        for text,sound in clips:
            began = time.perf_counter()
            heard = hearing.transcribe(model,sound,plain=True)
            slow = max(slow,time.perf_counter()-began)
            n = wrong(text,heard)
            bad += n
            if n:
                print(f'   you: {text}\n   she: {heard or "(nothing)"}')
        total = sum(len(words(t)) for t,_ in clips)
        print(f'   {total-bad if bad<total else 0} of {total} words right, the slowest sentence took {slow:.1f} s')
        rows.append((name,bad,slow))
        del model
    if not rows:
        return print('\nNothing worked, so nothing was changed.')
    pick = best(rows)
    hearing.change(model=pick[0],slowest=round(pick[2],2))
    print(f'\nMaya uses {pick[0]} from her next start on.')
    if hearing.env('WHISPER',hearing.DEFAULT)!=hearing.DEFAULT:
        print('But WHISPER in the file .env is set by hand, and that decides. Remove that line there.')
    print('Words that she still gets wrong: correct them in Maya Studio, under "Help her understand you".')
if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nStopped. Nothing was changed.')
