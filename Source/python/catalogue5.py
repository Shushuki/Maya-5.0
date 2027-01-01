"""Local candidate reader. The caller still applies all show checks."""
import json
from pathlib import Path
def candidates(name,rng):
    try:
        rows=json.loads(Path(__file__).with_name('subjects.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):
        return
    if not isinstance(rows,list):
        return
    rng.shuffle(rows)
    for r in rows:
        if not isinstance(r,dict) or not all(isinstance(r.get(field),str) for field in ('title','angle','question','kind')):
            continue
        k=r['kind']
        segment={'ranking':'ranking','story_idea':'story','would_you_rather':'vote','unpopular_opinion':'convince'}.get(k,'chatting')
        if segment!=name:continue
        text=r['question'].rstrip('?')
        if k in ('story_idea','odd_fact'):text=r['angle']
        if k in ('ranking','unpopular_opinion'):text=r['title']
        if k=='would_you_rather':text=text.removeprefix('Would you rather ')
        yield text.translate(str.maketrans({'’':"'",'“':'','”':'','—':'-'})).lower(),r
