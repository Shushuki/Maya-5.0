"""Maya 4.1. Short-lived conversation guidance, with no new personal storage."""
import re
from difflib import SequenceMatcher
import Brain

def enabled():
    return Brain.on('natural')

def floor_back(host):
    """Discard only the pending monologue. Host.drop returns held chat to the queue."""
    if host:
        host.drop()
        host.flow.more = False
        host.flow.gap = max(host.flow.gap,12.)
        host.flow.seed = ''
        host.flow.held = False
        host.text = host.who = host.wrote = ''
        host.left = []
        host.fresh = []

def words(line):
    return re.findall(r"[a-z0-9]+",line.lower())

def echo(line,previous):
    """A punchline can repeat even when the setup changes."""
    for sentence in re.split(r'(?<=[.!?])\s+',line):
        tokens = words(sentence)
        if len(tokens)<6:
            continue
        for old in previous:
            before = words(old)
            match = SequenceMatcher(None,tokens,before,autojunk=False).find_longest_match()
            if match.size>=max(6,len(tokens)*.82):
                return True
    return False

_FIX = re.compile(r"\b(?:i (?:was wrong|got that wrong|said the wrong thing|misunderstood|stand corrected)|my mistake|let me correct myself|i'?m bad at this|let me try again)\b",re.I)
_CUE = re.compile(r"\b(?:wrong|no|actually|correction|incorrect|misunderstood|mean|meant|not|mistake|correct|again|didn'?t|you said|that'?s false)\b",re.I)
_BOSS = re.compile(r"\b(?:the show is mine|i(?:'m| am) (?:in charge|the boss|running (?:this|the) (?:stream|show))|while (?:robin|they)(?:'s| are|'re| is) (?:away|gone)|robin (?:left|handed me|gave me) (?:me )?(?:the (?:show|wheel)|in charge))\b",re.I)

def retry(line,about,previous,solo=False,review=True):
    if solo and _BOSS.search(line):
        return 'The handoff was already acknowledged. Go straight to the actual subject.'
    if _FIX.search(line) and not _CUE.search(about):
        return 'No correction was requested. Give the useful point directly, without an apology.'
    if review and echo(line,previous):
        return 'You already used that line. Give a different concrete detail or consequence.'
    return ''

def guidance(viewer,free,returning,away,topic_change):
    if viewer:
        note = ('Respond to the latest speaker’s actual meaning first. Keep their details separate from Robin’s. '
                'For a choice, pick one and explain it in the context they meant. Use ordinary-world reasoning. '
                'Leave your hardware out unless asked. Skip stock openings and self-criticism.')
        if free:
            note += (' Ask one short, specific follow-up about a detail they left open if genuinely useful. '
                     'Let them answer. Do not ask for a fact they already gave.')
        return note
    if returning:
        return 'Robin is here again. If they ask about the break, answer only from the recorded lines. Otherwise follow their current topic.'
    note = 'Add one fresh detail rather than restating the previous point. Never assume an audience reaction.'
    if away:
        note += ' The handoff is over. Do not discuss being in charge, Robin’s absence or your status.'
    if topic_change:
        note += ' If the previous subject connects naturally, use a shared detail as a short bridge. Otherwise start cleanly.'
    return note

def recap(parts,rows,clean):
    """Compose with actual speakers and ordered, validated topic fragments only."""
    chosen=sorted(parts)
    if len(chosen)>4:
        chosen=chosen[:2]+chosen[-2:]
    lines=[]
    seen=set()
    for n,topic in chosen:
        topic=re.sub(r"\bmaya'?s\b",'my',topic.replace('\u2019',"'"),flags=re.I)
        if re.match(r"(?!(?:how|why|what|whether|who|where|when)\b)(?:(?:\w+ ){0,3}\w+n't|maya)\b",topic,re.I):
            continue
        key=tuple(words(topic))
        if not key or key in seen:
            continue
        seen.add(key)
        who=clean(rows[n-1].who) if rows[n-1].who else ''
        if who:
            start = (who+' brought up ' if not lines else 'Then '+who+' brought up ')
        elif not lines:
            start = 'I got talking about '
        elif len(lines)==1:
            start = 'I ended up talking about ' if n==chosen[-1][0] else 'I got onto '
        else:
            start = 'By the end I was talking about ' if n==chosen[-1][0] else 'I also got into '
        lines.append(start+topic.rstrip('.!?')+'.')
    return ' '.join(lines)

def detail(rows,usable,page):
    """Move backwards through distinct excerpts, retaining order inside each pair."""
    choices=[]
    for row in rows:
        if row.who:
            continue
        text=' '.join(row.text.split())
        if not text or not usable(text):
            continue
        parts=re.split(r'(?<=[.!?]) +',text)
        sentence=next((s for s in parts if 4<=len(s.split())<=32 and len(s)<=175),'')
        if sentence and not echo(sentence,choices) and sentence not in choices:
            choices.append(sentence)
    end=len(choices)-page*2
    if end<=0:
        return "That's all I can quote from that break."
    selected=choices[max(0,end-2):end]
    lead = 'Earlier I said ' if page else 'My last line was ' if len(selected)==1 else 'Near the end I said '
    return lead+'“'+selected[0]+'”'+(' Then I added “'+selected[1]+'”' if len(selected)>1 else '')
