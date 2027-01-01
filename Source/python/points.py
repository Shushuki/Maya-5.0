"""What Maya wants to say about a subject, decided before she says it.

A small brain that writes the spoken line at once writes around the subject: maybe this, or maybe that, either way. So the same answer first holds the claim, the reason and one
everyday case, and then the line made from them. What the line leaves over is her next sentence, so she goes on with a thought and does not look for one.
Only for what she starts by herself. An answer to somebody follows what they wrote.
"""
import re
import json

BEATS = 2                        # pieces that may be left for later
_S = lambda n:dict(type='string',maxLength=n)
THOUGHT = dict(claim=_S(130),because=_S(150),case=_S(150))
RANKING = dict(third=_S(110),second=_S(110),first=_S(110))
ASK = ('Decide what you want to say before you write the line. "claim": what you say about it, one plain sentence that somebody could disagree with. "because": the real reason, about how the thing works or what people do with it. '
    '"case": one ordinary situation that shows it and that everybody knows. Not something that happened to Robin or to somebody here. Then "line": the claim and the reason, spoken in your own voice. Leave the case out, it comes later. Whoever hears only the line must understand it.')
RANK = ('Decide the whole ranking before you write the line. "third", "second" and "first": each names one real entry of that ranking and why it stands there. All three are the same sort of thing and clearly different. '
    'Then "line": say what you are ranking, and only the third place with its reason.')

def shape(form,sort):
    """The form of an answer with the pieces in front, so that the brain writes them first."""
    extra = RANKING if sort=='ranking' else THOUGHT
    return dict(form,properties=dict(extra,**form['properties']),required=[*extra,*form['required']])
def ask(sort):
    return RANK if sort=='ranking' else ASK

HEDGE = re.compile(r"\b(?:maybe|perhaps|either way|who knows|i(?:'m| am) not (?:sure|certain)|i (?:don't|do not) know (?:if|whether|why|what)|i wonder|or something|somehow|might (?:just )?be|could (?:just )?be|probably)\b",re.I)
LIKE = re.compile(r"\b(?:(?:is|are|was|were|it's|that's|they're|feels?|looks?|sounds?|acts?|sits?) (?:\w+ )?like|as if|as though|like (?:it|they|he|she)(?:'s|'re| is| are| was| were| had| has))\b",re.I)
LONELY = re.compile(r"\b(?:the only one (?:here|left|talking|awake)|i (?:just )?need something to happen|(?:if|when) nothing happens|robin (?:will|'ll|finally|to|is|might|may)? ?(?:finally )?(?:comes?|coming|be|returns?|returning) back\b|no (?:chat|robin|viewers?|audience)\b|(?:i'm|i am|all|here) alone|just me\b|nobody(?:'s| is)? (?:here|there|writes?|writing|(?:is )?saying|answers?|comes?|listens?|listening)|supposed to be here|the silence (?:is|here|feels|in here|starts)|(?:still |just )*waiting (?:for|until) (?:someone|somebody|anyone|anybody|chat|robin|you|an? (?:answer|reply)|the real one)\b|(?:no ?one|nobody|anyone|anybody)(?:'s| is|'re)? (?:else )?(?:listening|watching|around|awake|home)\b|(?:no ?one|nobody)(?:'s| is) here|(?:chat|it|everything)(?:'s| has| is| went)? (?:gone |so |too )?(?:quiet|silent|dead)\b|the silence (?:louder|is loud)|knows? (?:that )?i(?:'m| am) here|until (?:someone|somebody|anyone) (?:shows|comes|writes|answers)|(?:the )?(?:room|stream|chat) is empty|for (?:robin|chat) to (?:come|write|answer|return)|robin(?:'s| is) (?:gone|away|not here|still (?:gone|away)))",re.I)
def vague(line,alone=False):
    """(how bad, why) for a line of her own that goes around a thing instead of saying something about it, or (0, '')."""
    if alone and LONELY.search(line):
        return .7,'that was about being alone. Nobody wants to hear that. Speak about the subject itself'
    if len(HEDGE.findall(line))>=2:
        return .58,'you only guessed around: maybe, not sure, either way. Say one thing that you really claim, and why'
    if len(LIKE.findall(line))>=2:
        return .57,'you only compared it with other things. Say what it really is or does, and what you think of that'
    return 0.,''

def _name(entry_):
    """The thing that stands on a place: the words before its reason."""
    head = re.split(r"[:,;(]| because | since | which | that |(?<=\w)(?:'s| is| are| looks?) ",re.sub(r'^\W*(?:in |at )?(?:the )?(?:first|second|third|1st|2nd|3rd)(?: place)?(?: (?:is|goes to|are))?\W*','',entry_.strip(),flags=re.I)+' ',maxsplit=1,flags=re.I)[0]
    return {w.rstrip('s') for w in re.findall(r"[a-z']+",head.lower())}-{'the','a','an','of','your','my','that','thi','and','in','on','to'}
def _same(entries):
    names = [n for n in map(_name,entries) if n]
    return any(a<=b or b<=a for i,a in enumerate(names) for b in names[:i])
def pieces(raw,sort,fits=lambda s:True):
    """What stands in the answer besides the line: [what she can say next]. Only what is fit to be said, and no empty words."""
    try:
        out = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(out,dict):
        return []
    rows = [' '.join(re.sub(r'[*_#"<>\[\]{}|]',' ',str(out.get(k) or '')).split()) for k in (('second','first') if sort=='ranking' else ('case',))]
    rows = [r for r in rows if len(r.split())>3 and not vague(r)[0] and fits(r)]
    if sort=='ranking' and _same([str(out.get('third') or ''),*rows]):
        return []                # the same thing twice in one ranking. Then she thinks of the other places when it is their turn
    return rows if sort!='ranking' or len(rows)==2 else []

_PLACE = (('second place',re.compile(r'\b(?:Now|Name) the second place\b')),('first place',re.compile(r'^(?:Reveal the|The) first place\b')))
def _which(task):
    """(name, number) of the place that this step of a ranking asks for. What she said before stands in the task too, and it names other places."""
    return next(((word,n) for n,(word,asks) in reversed(list(enumerate(_PLACE))) if asks.search(task)),('',0))          # the first place is asked at the very beginning
def entry(task,left):
    """The line for a place of a ranking when the brain found no good one: the entry that she decided at the beginning."""
    word,n = _which(task)
    if not word or len(left)!=2:
        return ''
    text = re.sub(r'^\W*(?:in )?(?:the )?(?:first|second|1st|2nd)(?: place)?(?: (?:is|goes to|are))?\W*','',left[n],flags=re.I).strip()
    text = re.sub(r'\s*\(([^()]*)\)',r', \1',text)          # nobody can hear brackets
    return f'{word.capitalize()}: {text}' if len(text.split())>1 else ''
_ORDER = ((3,r'third|number three|no\.? ?3|3rd|worst'),(2,r'second|number two|no\.? ?2|2nd'),(1,r'first|number one|no\.? ?1|1st|winner'))
def one_place(line,task):
    """Only the place that this step is about. She told the first place at once, and then asked chat to guess it."""
    if re.match(r'Begin an? (?:official )?ranking',task):
        now = 3
    else:
        word,_ = _which(task)
        now = dict(zip(('second place','first place'),(2,1))).get(word,0)
    if not now:
        return line
    keep,held = [],0                     # held: the place that the sentences are about
    for part in re.split(r'(?<=[.!?]) +',line):
        named = next((n for n,words in _ORDER if re.search(rf'(?:\b(?:in|at|on|the|my|take) |^|\b)(?:{words})\b(?: (?:place|spot|one))?',part,re.I) and re.search(rf'(?:{words})(?: (?:place|spot))?(?: (?:is|goes|are|belongs)\b|[:,])|^\W*(?:in |the |my )?(?:{words})\b',part,re.I)),0)
        if named and not part.rstrip().endswith('?'):
            held = named
        if held in (0,now) or part.rstrip().endswith('?'):
            keep.append(part)
    return ' '.join(keep) if any(not p.rstrip().endswith('?') for p in keep) else line

def place(task,left):
    """The task for the next step of a ranking, with the entry that she decided at the beginning."""
    word,n = _which(task)
    return task+f' You decided it at the beginning: {json.dumps(left[n],ensure_ascii=False)} Say exactly that one, with its reason.' if word and len(left)==2 else task
