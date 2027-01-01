"""Does she say a long answer to its end? The whole way from the text to the sound, without a sound: python long_voice.py Dev-3.1

The real program takes the sentences (Session.speak, the line of sentences, the voice), only the last step, the loudspeaker, is replaced by a list. Her own ears read back what would have been heard."""
import sys,time,re,difflib,types
from pathlib import Path
V = Path(__file__).resolve().parents[1]/(sys.argv[1] if len(sys.argv)>1 else 'Maya-3.1'); sys.path[:0] = [str(V/'Tests'),str(V/'Source/python')]
import conftest,registry; registry.discover()
import numpy as np,hearing,main,speech_gate,stage,voice
heard = []
def play(samples,rate,born=None,voice=None):
    if born is not None and born!=speech_gate.epoch: return False
    heard.append((np.asarray(samples,dtype=np.float32),rate)); time.sleep(.05); return True
speech_gate.play = play; stage.live = lambda:False
me = types.SimpleNamespace(quiet=False,speak=lambda *a:heard.append('OLD VOICE'),speak_local=lambda *a:heard.append('OLD VOICE'))
sess = types.SimpleNamespace(voice=me,far=None,where='pc',scroll=[])
TEXTS = {
 'twelve sentences':['A lighthouse is a tower with a strong lamp on top.','It warns ships about rocks and shallow water.','The oldest ones were simple fires on a hill.','Later people built towers of stone and burned oil in them.','A keeper lived inside and cleaned the glass every morning.','The lamp sits in a big lens made of many rings.','That lens bends the light into one narrow beam.','Each tower blinks in its own rhythm, so sailors know which one it is.','Some also have a horn for thick fog.','Today most of them run without anybody inside.','A small computer turns the lamp on when it gets dark.','I still think that a keeper with a cat was the better system.'],
 'one very long sentence':['The old baker walked through the empty street with a basket of warm bread and he thought about the flour and the oven and the long night behind him and about the river that was still covered with fog and about the boats that would come back with silver fish and about the children who would run past his window on their way to school and about the clock above the door that had been four minutes slow since the winter and about the letter from his brother that lay on the table and that he wanted to answer before the evening came and the first lamps were lit along the harbour where the tired sailors would sing the same three songs again until the moon stood high above the water'],
 'a list with numbers':['Here are three facts.','1. The tower is 41.5 meters high.','2. It was built in 1887, i.e. long before radio.','3. The lamp has 1,000 watts.','\n','That is all, e.g. for today.'],
}
model,label = (lambda a:(a[1],a[0]) if isinstance(a[0],str) else a)(hearing.load())
words = lambda s:re.findall(r"[a-z']+",s.lower())
for name,rows in TEXTS.items():
    heard.clear(); t = time.time(); first = None
    for s in rows: main.Session.speak(sess,s)
    while main._MAYA_SPEAK_Q.unfinished_tasks:
        if heard and first is None: first = time.time()-t
        time.sleep(.05)
    took = time.time()-t; x = [h for h in heard if not isinstance(h,str)]; got = ''
    for s,rate in x:
        low = np.interp(np.arange(0,len(s),rate/16000),np.arange(len(s)),s).astype(np.float32); r = hearing.transcribe(model,low); got += ' '+(r if isinstance(r,str) else str(r[0] if isinstance(r,tuple) else r))
    want,have = words(' '.join(rows)),words(got); same = sum(b.size for b in difflib.SequenceMatcher(None,want,have,autojunk=False).get_matching_blocks())
    print(f'{name}: {len(rows)} pieces in, {len(x)} sounds, {sum(len(s)/r for s,r in x):.1f} s of speech, first after {first or took:.1f} s, all made in {took:.1f} s | words heard {same} of {len(want)} | old voice used: {heard.count("OLD VOICE")}\n   the end: ...{got[-110:]}')
