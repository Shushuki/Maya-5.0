"""Lines of Maya that Robin liked: "star that line". Maya 3 reads some that fit, as an example of how she sounds, and never says them again.

Only her own words are kept, without the names of viewers and without what they wrote. It starts empty, and only Robin fills it.
"""
import json
import random
import re
import time
import character
from config import DATA

FILE,MOST = DATA/'starred_lines.json',150
def rows():
    try:
        return [r for r in json.loads(FILE.read_text('utf-8')) if isinstance(r,dict) and isinstance(r.get('text'),str)]
    except (OSError,ValueError,TypeError):
        return []
def _save(all_):
    new = FILE.with_suffix('.tmp')
    new.write_text(json.dumps(all_[-MOST:],ensure_ascii=False,indent=1),'utf-8')
    new.replace(FILE)
def bare(text,names):
    """The line without the people in it."""
    for n in sorted({x for name in names if name for x in (name,name.replace('_',' '))},key=len,reverse=True):
        if n.lower() in ('maya','robin','chat'):
            continue
        n = re.escape(n)
        text = re.sub(rf'^{n}[,!.] *|,? *(?<!\w){n}(?=[.!?,]|$)','',text,flags=re.I)
        text = re.sub(rf'(?<!\w){n}(?!\w)','somebody',text,flags=re.I)
    text = ' '.join(text.split())
    return text[:1].upper()+text[1:]
def add(text,names=(),kind=''):
    """Keep it. The line as it is kept, or '' when it is no example."""
    import stage
    text = bare(text,names)
    if not 2<=len(text.split())<=70 or stage.bad(text) or stage.wrong(text):
        return ''
    all_ = [r for r in rows() if r['text']!=text]
    _save([*all_,dict(text=text,kind=kind,at=time.time())])
    return text
def drop_last():
    all_ = rows()
    if not all_:
        return ''
    _save(all_[:-1])
    return all_[-1]['text']
def fitting(about='',kind='',size='',most=5,rng=random):
    """3 to 5 of them: the ones on a similar subject and of a similar length first, the rest by chance. Nothing with fewer than 3 stars."""
    all_ = rows()
    if len(all_)<3:
        return []
    import persona
    low,high = persona.SIZES.get(size,(0,99))[:2]
    want = character.subjects(about)
    def near(r):
        n = len(r['text'].split())
        return 2*len(want&character.subjects(r['text']))+(low<=n<=high)+(bool(kind) and r.get('kind')==kind)+rng.random()*1.5
    return [r['text'] for r in sorted(all_,key=near,reverse=True)[:min(most,max(3,len(all_)//4))]]
