"""Whose words are these, and what was it about? Small checks for an answer to a viewer, by rules. No model, no storage, nothing waits.

Found with a brain that makes the mistakes on purpose (Tests/test_thread_care.py):
- corrects(): "that's not what I asked", also without the apostrophe, "no, I said garlic, not steak".
- asked(): the question that they want back. Never the complaint itself.
- swapped(): garlic became steak, or a cat became a dog. Another thing as an idea of hers ("toast is safer") is fine.
- borrowed(), misnamed(): a detail or a name that belongs to another viewer.
- same_miss(): after "that's not what I asked" she gives the same answer once more.
Each returns '' or what was wrong, in words for her brain.
"""
import re

def flat(text):
    return ' '.join(str(text or '').replace('\u2019',"'").split())

# ---- a correction ----

_LEAD = r"^\W*(?:(?:no+|nope|nah|maya|hey|but|and|again|sorry|nei|men)[,.! ]+)*"
_AUX = r"(?:i|you|we|he|she|they|it|this|that|is|was|are|were|am|do|does|did|can|could|will|would|should|has|have|had|maybe|probably|definitely|certainly|but|just|really|of|why|if|and|or|not|im|better|please)"
_CORRECTS = [
    r"\b(?:that|this|it)(?:'?s| is| was)? (?:still )?(?:not|never) what i (?:(?:am |was )?asking|asked|meant?|said)\b",
    r"\b(?:that|this|it) ?(?:wasn'?t|isn'?t|ain'?t) (?:what i (?:(?:am |was )?asking|asked|meant?|said)|my question)\b",
    r"\b(?:that|this|it)(?:'?s| is| was) not my question\b",
    r"\byou (?:misunderstood|misread|missed my (?:point|question))\b",
    r"\byou (?:didn'?t|did not|never) (?:answer\b|read my\b)",
    r"\byou (?:got|heard|understood) me wrong\b",
    r"\bi meant\b",
    r"\byou(?:'re| are)? (?:mix(?:ed|ing)|confus(?:ed|ing)) me (?:up )?with\b",
    r"\b(?:det )?var ikke det jeg (?:spurte|mente|sa)\b|\bdu misforsto\b|\bdu svarte ikke\b",
    _LEAD+r"(?:still )?not what i (?:asked|meant|said)\b",
    _LEAD+r"i (?:didn'?t|did not|never) (?:ask(?: you)?(?: about)?|say|said) (?:that|this)\W*$",
    _LEAD+r"(?:please )?(?:answer|read) my (?:question|message)\b",
    _LEAD+r"wrong question\W*$",
    _LEAD+r"i (?:was|am) asking (?:about|you|if|what|which|who|how|why)\b",
    _LEAD+r"i said (?!no\b|yes\b|hi\b|hello\b)[\w' ]{2,30},? not (?:a |an |the |my )?\w+\W*$",
    r"^\W*(?:no+|nope|nah|nei)[,.! ]+(?:i said\b|jeg (?:sa|mente)\b|(?:it was |it'?s )?(?:the |my |a )?(?:(?!AUX\b)[a-z]+ ?){1,2},? ?\bnot (?:a |an |the |my )?[a-z]+\W*$)".replace('AUX',_AUX),
]
CORRECTION = re.compile('|'.join(f'(?:{p})' for p in _CORRECTS),re.I)
def corrects(text):
    return bool(CORRECTION.search(flat(text)))
_ANSWERS = re.compile(_LEAD+r"i (?:meant|said|was asking)\b",re.I)
def complains(text):
    """Nothing but a complaint. "I meant the soup" may be the answer to "which part?"."""
    return corrects(text) and not _ANSWERS.search(flat(text))

_NOT = re.compile(r"[ ,]not (?:a |an |the |my |your )?([a-z]{3,})\W*$",re.I)
def denied(text):
    """The word that they took back: "garlic, not steak"."""
    m = _NOT.search(flat(text)) if corrects(text) else None
    return m[1].lower() if m and m[1].lower() not in ('that','this','you','true','really','what','me') else ''

_ASKS = re.compile(r"\?\s*$|^\W*(?:(?:hey|hi|maya|ok|so|and|but|well)\W+)*(?:what|how|who|why|when|where|which|can|could|do|does|did|are|is|will|would|have|should|was|were)\b",re.I)
def asked(rows,skip):
    """The place in rows (all from one person) of the question that they want back, else of the last thing that they said, or None. skip(text): this says nothing by itself."""
    good = [i for i,r in enumerate(rows) if not corrects(r.text) and not skip(r.text)]
    found = [i for i in good[-4:] if _ASKS.search(flat(rows[i].text))]
    return found[-1] if found else good[-1] if good else None

# ---- one thing became another ----

GROUPS = [set(g.split()) for g in (
    'garlic steak bread chicken cheese onion onions pizza rice pasta cake bacon toast potato potatoes salmon soup egg eggs coffee tea beef pork fish burger burgers noodles lasagna pancake pancakes cookie cookies pie salad curry sausage sausages sandwich tomato tomatoes carrot carrots mushroom mushrooms turkey ham shrimp waffles',
    'cat cats kitten dog dogs puppy bird parrot horse hamster rabbit goldfish snake turtle',
    'brother sister mother mom mum father dad son daughter wife husband girlfriend boyfriend uncle aunt cousin grandma grandpa',
    'trumpet guitar piano violin drums flute saxophone bass',
    'car bike bicycle bus train boat motorcycle scooter truck')]
# The same animal or person in another word is no mistake
ALIKE = [set(g.split()) for g in ('cat cats kitten','dog dogs puppy','bird parrot','mother mom mum','father dad','bike bicycle','bread toast','beef steak','garlic','egg eggs','onion onions','potato potatoes','pancake pancakes','cookie cookies','burger burgers','sausage sausages','tomato tomatoes','carrot carrots','mushroom mushrooms','pasta noodles lasagna','pork bacon ham','fish salmon goldfish')]
def _words(text):
    return re.findall(r"[a-z]+",flat(text).lower().replace("'s",''))
def _wide(words):
    return set(words).union(*(a for a in ALIKE if a&set(words)))
def _definite(line,group):
    """The things of this group that she speaks of as if they were there. Food: the, that, your. Everything else only: your, because she has dogs and uncles in her own stories."""
    which = r'(?:the|that|this|those|these|your)' if group is GROUPS[0] else 'your'
    return {m[1].lower() for m in re.finditer(rf"\b{which} (?:(?!and\b|or\b|of\b)[a-z]+ )?({'|'.join(sorted(group,key=len,reverse=True))})\b(?!')",flat(line),re.I)}
_SAYINGS = re.compile(r"\b(?:tak\w+ the cake|spill\w* the tea|(?:home|save\w*) the bacon|the bread and butter|egg on \w+ face)\b",re.I)
def swapped(line,theirs,about=''):
    """theirs: what this viewer said about it. about: their message now."""
    line = _SAYINGS.sub(' ',flat(line))
    mine,own = set(_words(line)),_wide(_words(theirs+' '+about))
    no = denied(about)
    if no and no in mine and not (_wide(_words(about))-_wide([no]))&mine&set().union(*GROUPS):
        return f'they just said that it is not "{no}". Use the thing that they named'
    if no:
        own -= {no}
    for group in GROUPS:
        have = own&group
        if have and not have&mine and (wrong := _definite(line,group)-own):
            return f'they spoke of something else, not of "{sorted(wrong)[0]}". Keep their own detail exactly as they said it'
    return ''

# ---- somebody else's words ----

def _things(text):
    return {w for m in re.finditer(r"\b(?:my|our) ([a-z]+)(?: ([a-z]+))?",flat(text).lower().replace("'s",'')) for w in m.groups() if w and len(w)>2}
_PLAIN = frozenset('and the was has had just got are not for with from that this own new old first last best very day life name turn god mind head face opinion question point way time favourite favorite hand hands hair eyes brain heart voice body back chat stream message question answer friend friends home house phone word words idea plan joke jokes whole entire little big only next same chair room'.split())
def borrowed(line,rows,who,about,memories=()):
    """"Your dog" to somebody who has none here: another viewer spoke of a dog. memories: [(who, text)] of earlier shows, in the third person: "Ben has a dog"."""
    low = flat(line).lower()
    theirs = _wide(w for r in rows if r.who==who for w in _words(r.text))|_wide(_words(about))
    for r in reversed(rows):
        if r.who in (who,'Maya','') or re.search(rf"\b{re.escape(r.who.lower())}\b",low):
            continue
        for w in _things(r.text)-theirs-_PLAIN:
            if len(w)>2 and re.search(rf"\byour (?:[a-z]+ )?{re.escape(w)}\b",low):
                return f'"{w}" belongs to what another viewer wrote, not to this one. Answer only this person'
    theirs |= _wide(w for name,text in memories if name.lower()==who.lower() for w in _words(text))
    for name,text in memories:
        if name and name.lower()!=who.lower() and not re.search(rf"\b{re.escape(name.lower())}\b",low):
            for w in (set(_words(text))&set().union(*GROUPS))-theirs:
                if re.search(rf"\byour (?:[a-z]+ )?{w}\b",low):
                    return f'"{w}" belongs to {name}, from an earlier show, and not to this one. Answer only this person'
    return ''

def misnamed(line,rows,who,about):
    """She speaks to somebody else by name: "Ben, hide the shoe", and it is an answer to Ann."""
    text = flat(line)
    for name in dict.fromkeys(r.who for r in rows if r.who not in (who,'Maya','Robin','','someone')):
        n = re.escape(name)
        if name.lower()==who.lower() or len(name)<2 or re.search(rf"\b{n}\b",about,re.I):
            continue
        if re.match(rf"\W*(?:(?:hey|hi|hello|ok|okay|sorry|yes|no|look|listen|thanks|thank you|congrats|congratulations|welcome)[, ]+)?{n}\s*[,!:]",text,re.I) and not re.match(rf"\W*{n}, {re.escape(who)}\b",text,re.I) or re.search(rf",\s*{n}\s*[.!?]*$",text,re.I):
            return f'this is an answer to {who}, not to {name}. Leave that name out'
    return ''

# ---- the same wrong answer again ----

_SORRY = re.compile(r"\b(?:sorry|my (?:bad|mistake)|i (?:misread|missed|misunderstood|mixed|dodged|was wrong)|you(?:'re| are) right|fair|oops|again|okay|ok|you asked|that|point|question)\b",re.I)
def same_miss(line,before,question,subjects):
    """before: her answers to this person since the question. subjects: character.subjects."""
    want,mine = subjects(question),subjects(_SORRY.sub(' ',flat(line)))
    if not mine or mine&want:
        return ''
    if any(mine&(subjects(_SORRY.sub(' ',b))-want) for b in before):
        return 'that is the answer that they complained about, once more. Answer the question itself, with its own words'
    return ''

LOST = ('I missed your point. Which part should I go back to?',"Sorry, I answered the wrong thing. Ask me once more, and I will listen this time.",
    "My mistake, and I do not enjoy saying that. What was the part I skipped?","Sorry, I lost it on the way. Say it in five words and I will catch it.")
WON = ('Yes! You did it! How did you pull that off?','No way, you did it! Who saw that?','Yes! That was yours! Tell me the best part.')
def fixed(lines,said):
    """A line of the program for when nothing good came. The one that she used longest ago, and never the one from just now."""
    last = {l:max((i for i,s in enumerate(said) if l in s),default=-1) for l in lines}
    return min(lines,key=lambda l:last[l])

# ---- what a short message is about ----

_LEANS = re.compile(r"^\W*(?:(?:and|but|so|then|now|also|well|ok|okay|yeah|no|yes)\b[, ]*)+|\b(?:it|it's|its|that one|this one)\b",re.I)
def leans(text):
    """It can not be understood without what the same person wrote before: "it is black now", "so what do I eat"."""
    t = flat(text)
    return bool(_LEANS.search(t)) and len(t.split())<=12
