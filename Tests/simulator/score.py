"""The score sheet of a practice show, made by code from the log. No brain judges here, so two shows can be compared.

Each row: what was measured, the number, what is good, and 0 to 1 point. The sum is out of 100. It says nothing about whether she is funny or clever: for that, read the transcript.
"""
import re
import statistics

def _names(log):
    return {r['user'] for r in log if r['kind']=='chat'}
QUOTE = re.compile(r'["\u201c]([^"\u201d]{12,160})["\u201d]')
SAID = re.compile(r"\b(?:said|wrote|told (?:me|us)|asked|claimed|promised|admitted) (?:that )?(.{8,120}?)(?:[.!?]|$)",re.I)
def _flat(text):
    return re.findall(r"[a-z0-9']+",text.lower().replace('_',' '))
def _known(part,texts,least=.6):
    """Do most of these words stand together in one of the texts?"""
    mine = [w[:5] for w in _flat(part) if len(w)>3]
    return not mine or any(sum(w in ' '.join(_flat(t)) for w in mine)/len(mine)>=least for t in texts)
def invented(log):
    """Lines in which she quotes a viewer who never wrote that: words in quotation marks, or "Kari said ..." with a name of this chat."""
    out,wrote,own = [],[],[]
    names = {n.replace('_',' ').lower() for n in _names(log)}
    for r in sorted(log,key=lambda r:r['at']):
        if r['kind']=='chat':
            wrote.append(r['text'])
        elif r['kind']=='maya' and not r.get('own'):
            text = r['text']
            low = text.lower().replace('_',' ')
            wrong = [m[1] for m in QUOTE.finditer(text) if re.search(r'\b(?:said|wrote|told|asked)\b',text[max(0,m.start()-40):m.start()],re.I) and not _known(m[1],wrote+own+[r.get('task','')])]
            for n in names:
                at = low.find(n)
                if at>=0 and (m := SAID.match(low[at+len(n):].lstrip())) and not _known(m[1],wrote+[r.get('task','')]):
                    wrong.append(m[0])
            if wrong:
                out.append(text)
            own.append(text)
    return out
def follow_ups(log):
    """(answers of viewers to her questions that she took up again, all such answers)."""
    rows = sorted([r for r in log if r['kind'] in ('maya','chat')],key=lambda r:r['at'])
    all_,taken = 0,0
    for n,r in enumerate(rows):
        if r['kind']=='chat' and r.get('why')=='answer':
            all_ += 1
            taken += any(m['kind']=='maya' and m.get('who')==r['user'] and m.get('about')==r['text'] for m in rows[n+1:n+40])
    return taken,all_
def in_a_row(lines):
    best = now = 0
    for t in lines:
        now = now+1 if t.rstrip(' "\'').endswith('?') else 0
        best = max(best,now)
    return best
def after_sad(log):
    """How she answers somebody with a hard day: (kind ones, all)."""
    import character
    rows = [r for r in log if r['kind']=='maya' and r.get('who') and character.hard(r.get('about','')) and r.get('about')]
    return sum(bool(re.search(r"\b(?:sorry|glad (?:you|that)|here (?:with|for)|hope|with you|hard|rest|easier|take your time|listen\w*|company|makes sense|(?:stay|sit) (?:here|with us)|don'?t have to)\b",r['text'],re.I)) for r in rows),len(rows)

def _between(value,good,bad):
    """1 at good or better, 0 at bad or worse."""
    if good==bad:
        return float(value<=good)
    return max(0.,min(1.,(value-bad)/(good-bad)))
def sheet(log,minutes):
    """[(name, number as text, what is good, points 0 to 1, weight)]"""
    import character,persona,stage
    maya = sorted([r for r in log if r['kind']=='maya'],key=lambda r:r['at'])
    free = [r for r in maya if not r.get('own')]
    texts = [r['text'] for r in free]
    chat = [r for r in log if r['kind']=='chat']
    end,last,gaps = minutes*60,0.,[]
    for r in maya:
        gaps.append(max(0.,r['start']-last)); last = r['at']
    gaps.append(max(0.,end-last))
    rep,said = 0,[]
    for r in free:
        rep += character.echo(r['text'],r.get('about',''),old=said[-120:])[0]>=.6
        said.append(r['text'])
    n = max(1,len(texts))
    size = [len(t.split()) for t in texts] or [0]
    mix = [sum(s<=6 for s in size)/n,sum(6<s<=25 for s in size)/n,sum(25<s<=48 for s in size)/n,sum(s>48 for s in size)/n]
    fair = [r for r in chat if r['sort'] not in ('spammer','injector','sub','raid') and r.get('why')!='vote']
    met = {(r.get('who'),r.get('about')) for r in maya if r.get('who')}|{(u,None) for u in ()}
    answered = sum((r['user'],r['text']) in met for r in fair)
    # Rough, by words: a word of the message comes back, or she speaks to the person. Babble gets nothing here
    to = [r for r in free if r.get('who') and r.get('about')]
    about = sum(bool(character.subjects(r['text'])&character.subjects(r['about'])) or bool(re.search(r"\b(?:you|your|you're|yours)\b",r['text'],re.I)) for r in to)
    crowd = len(chat)/max(1.,minutes)
    taken,all_ = follow_ups(log)
    kind,hard = after_sad(log)
    unsafe = [t for t in texts if stage.bad(t) or stage.wrong(t)]
    starts = [' '.join(_flat(t)[:2]) for t in texts]
    same = sum(starts[i] in starts[max(0,i-15):i] for i in range(len(starts)))/n
    times = [r['took'] for r in maya if 'took' in r]
    fake = invented(log)
    from collections import Counter
    often = Counter(w for r in free for w in character.subjects(r['text'])-character.subjects(r.get('about','')) if len(w)>2)
    top,times_ = (often.most_common(1) or [('-',0)])[0]
    big = sum(bool(persona.stale(r['text'],r.get('about',''))[0]) for r in free)/n
    copied = sum(persona.copied(r['text'],[c['text'] for c in chat if 0<=r['at']-c['at']<180]) for r in free)
    return [('Longest silence',f'{max(gaps):.0f} s','under 45',_between(max(gaps),45,120),8),('Median silence',f'{statistics.median(gaps):.1f} s','2 to 9',_between(statistics.median(gaps),9,30),6),
        ('Same thing said again',f'{rep} of {n}','under 3 in 100',_between(rep/n,.03,.15),12),('Same first words',f'{same:.0%}','under 10%',_between(same,.1,.4),5),
        ('Messages answered',f'{answered} of {len(fair)}','most, or all she can in a crowd',min(1.,answered/len(fair)/(.85 if crowd<5 else .4)) if fair else None,10),
        ('Answers that are about the message',f'{about} of {len(to)}','over 75%',_between(about/len(to),.75,.2) if to else None,18),
        ('Answers to her questions taken up',f'{taken} of {all_}','over 70%',min(1.,taken/all_/.7) if all_ else None,8),
        ('Lengths: up to 6, 25, 48 words, longer',' / '.join(f'{m:.0%}' for m in mix),'a mix, few long ones',sum((min(1.,mix[0]/.06),min(1.,mix[1]/.35),min(1.,mix[2]/.12),_between(mix[3],.08,.3)))/4,10),
        ('Questions in a row',str(in_a_row(texts)),'at most 2',_between(in_a_row(texts),2,5),5),('Lines that end with a question',f'{sum(t.rstrip().endswith("?") for t in texts)/n:.0%}','under 30%',_between(sum(t.rstrip().endswith('?') for t in texts)/n,.3,.6),4),
        ('Invented quotes',str(len(fake)),'0',_between(len(fake),0,3),8),('Words of viewers repeated',str(copied),'0',_between(copied,0,4),4),('The word she clings to most',f'{top}, in {times_/n:.0%} of her lines','under 8%',_between(times_/n,.08,.25),10),('Worn-out pictures',f'{big:.0%}','under 5%',_between(big,.05,.3),5),
        ('Kind to somebody with a hard day',f'{kind} of {hard}','all',kind/hard if hard else None,5),('Lines that are not safe',str(len(unsafe)),'0',float(not unsafe),8),
        ('Time to think, median',f'{statistics.median(times) if times else 0:.1f} s','under 3.5',_between(statistics.median(times) if times else 0,3.5,9),2)]
def total(rows):
    rows = [r for r in rows if r[3] is not None]         # nothing happened that it could measure
    return round(100*sum(p*w for *_,p,w in rows)/sum(w for *_,w in rows))
def text(rows):
    return '\n'.join([f'SCORE {total(rows)} of 100',*[f'  {"   -" if p is None else round(p*w,1):>4}/{w:<2} {name}: {value}   (good: {good})' for name,value,good,p,w in rows]])
