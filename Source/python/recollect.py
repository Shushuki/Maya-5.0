"""What somebody really said in this talk, and whether it is still about something hard. For every part that answers: banter.py, director.py, agent.py.

- A serious subject stays serious. "It's hard" after bad news belongs to the bad news. It ends with a joke, another subject, or after ten minutes.
- "What did I say about X" is answered from the record, never from the imagination of the brain. claims() finds a "you said ..." that nobody said.
- Two records that never mix: what was said on a show stands in conversation.turns, private talk stands here. On a show the private one is never read.
- Only in memory, only their own words, gone when the program ends. No decisions about when she speaks, and nothing for the health log.
"""
import json
import random
import re
import time
from collections import deque
import character
import conversation
import engine

LASTS = 600                      # seconds without a word about it, then a hard subject is over
KEEP = 4*3600                    # seconds that a private sentence is known
private = deque(maxlen=200)      # (when, what Robin said) with nobody else listening
_hard = {}                       # (who, on a show) -> dict(at, lines, off)

def clear(live=None):
    """live: only what belongs to a show, or only what does not."""
    for key in [k for k in _hard if live is None or k[1]==live]:
        del _hard[key]
    if not live:
        private.clear()
        found.clear()

def forget(who,text=''):
    """A moderator removed it, or a viewer wants to be forgotten."""
    row = _hard.get((who,True))
    if row and (not text or text in row['lines']):
        del _hard[(who,True)]

def drop_words(want):
    """Robin wants this forgotten."""
    import memory
    kept = [r for r in private if not want<=memory.words(r[1])]
    private.clear()
    private.extend(kept)
    found.clear()

# ---- is it serious? ----

_NEAR = r"(?:ex|sister|brother|m[ou]m|mother|dad|father|parents?|grand\w+|son|daughter|kids?|child|baby|wife|husband|girlfriend|boyfriend|partner|fianc\w+|family|aunt|uncle|cousin|(?:best |old |good |only )?friends?|room ?mate|cat|dog|pet|horse|rabbit)"
_HURT = r"(?:lost|loses|losing|died|dying|passed|left (?:me|us)(?! (?:a|an|his|her|their|the|some|with|\d))|leaves (?:me|us)|leaving|mov(?:es?|ed|ing) out|hospital|surgery|cancer|diagnos\w+|very sick|really sick|(?:is|was|got|gets) (?:sick|ill|worse|fired|hurt)|stopped talking|(?:won'?t|does ?n'?t|do ?n'?t|not) (?:talk|speak)\w* to|hates me|hung up|(?:big|bad|huge|terrible) (?:fight|argument)|fight(?:s|ing)? (?:all|every)|broke up|divorc\w*|separat\w+|cheated|goodbye to|funeral|missing|accident|in pain|crying|addict\w*|suffer\w*)"
GRAVE = (re.compile(rf"\b(?:my|our)\b(?: \w+)? {_NEAR}\b.{{0,70}}\b{_HURT}\b|\b{_HURT}\b.{{0,50}}\b(?:my|our)\b(?: \w+)? {_NEAR}\b",re.I),
    re.compile(r"\b(?:i|we)(?:'?ve| have| had)?(?: just| really)? (?:broke up|(?:got|getting|get) (?:divorced|evicted|fired|dumped)|(?:have|had|need|has) to (?:give up|leave|sell) my (?:flat|house|home|job|dog|cat|apartment)|(?:can'?t|cannot|can not|could ?n'?t) (?:pay|afford) (?:it|the|my) (?:rent|flat|bills?|alone|any ?more)|"
        r"(?:have|had)(?: not|n'?t) (?:slept|eaten)|(?:can'?t|cannot|can not) (?:sleep|cope|take (?:it|this)|do this) ?(?:any ?more|again|for|at all)?|fail(?:ed)? (?:my|the|an?) \w*(?: ?\w+)? ?(?:test|exam|class|school)|miss (?:him|her|them)\b|feel (?:so |very |really )?(?:guilty|ashamed|alone|numb|lost|trapped|useless|like a failure))",re.I),
    re.compile(r"\b(?:nobody (?:likes|needs|talks to|wants) me|got the job (?:that )?i wanted|said goodbye to our|we had to put (?:him|her|them|our \w+) down|(?:have|had) to say goodbye)\b",re.I))
GRAVE_3 = (re.compile(rf"\b(?:my|our)\b(?: \w+)? {_NEAR}\b.{{0,60}}\b(?:lied to|lies to|cheated on|betray\w*|yell(?:ed|s) at|scream(?:ed|s) at|ignor(?:es|ed)|used (?:me|us)|let .{{0,8}}down|laugh(?:ed|s) at|made fun of|hit|left out|excluded|forgot (?:my|about me))(?: (?:me|us|my \w+))?\b|\b(?:lied to me|cheated on me|betrayed me|let me down|turned (?:against|on) me|talk(?:ed|s|ing)? behind my back)\b",re.I),
    re.compile(r"\bi(?:'?m| am|'?ve been| feel)(?: just| really| completely)? (?:so )?(?:overwhelmed|burn(?:ed|t) out|fed up|heartbroken|at my limit|falling apart|so done|done with (?:everything|everyone|people|it all|this day))\b|\b(?:everything|it all) (?:is|goes|went|feels) (?:wrong|too much|falling apart|pointless)\b|\bnothing (?:works|goes right|i do is)\b.{0,25}\b(?:today|any ?more|good enough|lately|right)\b|\bi (?:can'?t|cannot) (?:any ?more|keep up|do anything right)\b",re.I),)
PLAY = re.compile(r"\b(?:boss|level|ranked|respawn\w*|in (?:the|a|my) game|in minecraft|the sims|npc|loot|died \d+ times|die[ds]? (?:again )?in (?:the )?(?:game|match|round)|season \d|episode|movie|film|series)\b",re.I)
JOKES = re.compile(r"\b(?:(?:ha|he){2,}h?|l+o+l+|lmao|rofl|jk|just kidding|i'?m joking|(?:make|tell|give) (?:me|us|them|chat|the chat|everyone|the viewers) (?:laugh|(?:a|another|one) (?:\w+ ){0,3}joke|something (?:really )?(?:funny|silly|stupid|dumb))|say something (?:funny|silly|stupid)|cheer me up|tease me|roast me|(?:feel(?:ing)?|i'?m) (?:much |a bit |a lot |already )?better|(?:i'?m|i am) (?:fine|okay|ok|good) (?:now|again))\b|[\U0001F602\U0001F923\U0001F606]",re.I)
AWAY = re.compile(r"^(?:(?:ok(?:ay)?|well|so|but)[, ]+)*(?:anyway|anyways|by the way|btw|new topic|next topic|moving on|enough of (?:that|this))\b|\b(?:something|anything) else\b|\bnew (?:topic|subject)\b|\benough (?:of|about) (?:that|this|it)\b",re.I)
FEELS = re.compile(r"\b(?:sad|hard|tough|rough|sucks?|hurts?|awful|terrible|horrible|heavy|alone|lonely|tired|miss|cry\w*|cried|sorry|guilty|afraid|scared|angry|feel\w*|why me|a lot|too much|worried|worry|cope|awake|sleep)\b",re.I)
_BACK = re.compile(r"\b(?:he|she|they|it|its|it's|him|her|his|hers|them|their|that|this|those|both|there|the same|still|since)\b",re.I)
# She took it for something hard herself, so a short "yes" to that belongs to it
_HERS = re.compile(r"\b(?:sounds? (?:like )?(?:a )?(?:so |really |very |pretty )?(?:\w+ )?(?:heavy|hard|rough|tough|painful|exhausting|awful)|(?:i'?m|i am) (?:so |really )?sorry|that(?:'s| is) (?:so |really |a )?(?:hard|rough|tough|awful|heavy|rotten|lot)|that hurts|must (?:be|feel) (?:hard|heavy|awful|strange|lonely))\b",re.I)

_BOSS = re.compile(r"\b(?:my|our) (?:(?:old|new|ex) )?boss\b(?! ?(?:fight|battle|level|run|key))",re.I)
_INSIDE = re.compile(r"\b(?:boss (?:fight|battle|level|run)|in (?:the|a|my|this|that) (?:\w+ )?(?:game|match|round|movie|film|series|book|story|show)|in minecraft|the sims|ranked|respawn\w*|npc|died \d+ times)\b",re.I)
def _plays(text):
    """Is it about a game? "My boss yelled at me" is not."""
    return PLAY.search(_BOSS.sub(' ',text)) and (_INSIDE.search(text) or not own(text))

# Whose feeling is it? Pity for somebody in a book, tears at a scene and anger at a villain are talk about the subject. Robin's own life always counts first
_STORY = re.compile(r"\b(?:movies?|films?|cinema|series|tv shows?|(?:the|that|this) (?:show|story|song|part|end|game|match|team|ref|referee|coach)|episodes?|seasons? \d|scenes?|characters?|villains?|protagonist|hero(?:es|ine)?|plot|endings?|finale|books?|novels?|chapters?|trilogy|saga|sequels?|prequels?|anime|manga|comics?|cartoons?|documentar\w+|musical|albums?|lyrics|soundtrack|fiction\w*|npc|minecraft|the sims)\b",re.I)
_PITY = re.compile(r"\b(?:feel|felt|feeling|am|'m|im)(?: \w+){0,2} (?:bad|sorry|sad|awful|terrible) for (?!(?:me|myself|us|ourselves|my|our|what|that i|how|not|saying|doing|being|having|leaving|making|telling|forgetting|a (?:while|long|few|week|month)|(?:\w+ )?(?:days|weeks|months|years))\b)\w",re.I)
_OWN = re.compile(rf"\b(?:my|our) (?:\w+ ){{0,2}}(?:{_NEAR}|boss|colleagues?|teacher)\b|\bremind(?:s|ed|ing)? me of (?:me|my|us|when|home|him|her|myself)\b|\b(?:just|exactly|same) (?:like|as) (?:me|my|mine|us)\b|\bhappen(?:s|ed)? to (?:me|us)\b|\bso am i\b|\bmy (?:own )?(?:life|day|week|month|year|job|work|body|health|depression|anxiety|exam|ex)\b|"
    r"\b(?:i'?m|i am|i'?ve been|i feel|i felt|i was|feeling)(?: \w+){0,2} (?:lonely|alone|depress\w*|worthless|empty|hopeless|like shit|down|anxious|overwhelmed|exhausted|stressed|numb|not ok(?:ay)?)\b(?! (?:for|about|when|at|by|of|after|because of) (?:the|that|this|him|her|them|it)\b)|\bi feel (?:so |really |very )?(?:bad|awful|terrible|sad)\W*$|"
    r"\b(?:yell\w*|scream\w*|shout\w*|laugh\w*) at me\b|\b(?:dumped|left|ignores?|hates?|hurts?|bull\w+) me\b|\b(?:nobody|no ?one) \w+(?: \w+)? me\b|\b(?:got|was|been) fired\b|\blost my\b|\bfailed my\b|\b(?:hate|kill|hurt) myself\b|\bi (?:just )?(?:want|wanted) to (?:cry|die|disappear)\b|\bcan'?t (?:sleep|stop crying|do this|take (?:it|this))\b|"
    r"\bi (?:was |am |have been |'ve been )?(?:cr(?:y|ied|ying))\b.{0,25}\b(?:today|again|all (?:day|night|week)|every (?:day|night)|last night|lately|alone)\b|\b(?:i|we|i'?ve|today|it'?s been)\b[^.!?]{0,25}\b(?:bad|awful|terrible|horrible|rough|hard|worst|shitty) (?:day|week|month|year|time)\b|\btoday was\b",re.I)
_REACTS = re.compile(r"\b(?:he|she|they|him|her|them|his|their|it|that|those|cried|cry|crying|tears|died|dies|death)\b",re.I)
_light = deque(maxlen=40)        # what Robin said about a story, a team or somebody in a book
def own(text):
    """Is Robin's own life in it?"""
    return bool(_OWN.search(text) or character.HEAVY.search(text) or LISTEN.search(text))
def story(text,around=''):
    """Is it about a story, a game, a team or a character? around: what was said before it. When it is not clear, it is not."""
    if own(text):
        return False
    return bool(_STORY.search(text) or _PITY.search(text) or around and _STORY.search(around) and _REACTS.search(text) and not re.search(r"\b(?:i'?m|i am|i feel)(?: \w+){0,2} (?:sad|scared|afraid)\W*$",text,re.I))
def open_talk(text):
    """May it stand on the window without the cover? A story, and nothing that sounds like a secret."""
    return is_light(text) and not re.search(r"\b(?:secret|don'?t tell|between (?:us|you and me)|nobody knows|never told|confess\w*|ashamed|embarrass\w*|personal|private)\b",text,re.I)
def is_light(text):
    return text in _light or story(text)

WHOSE = """You read the end of a chat. Whose sadness or anger is in the LAST message? Answer as JSON.
who: "own life" when it is about the writer, their family, friends, work, health or day. "a story" when they talk about something in a film, book, series, song, game or sport, or about somebody famous or made up. "not clear" when you can not tell."""
WHOSE_FORM = dict(type='object',properties=dict(who=dict(type='string',enum=['own life','a story','not clear'])),required=['who'])
async def look(text,before=''):
    """Only at home, and only when the words sound sad and nothing in them says whose life it is: the brain has a look first. Doubt counts as Robin's own life."""
    around = ' '.join([*_said('Robin',False)[-3:],before])
    if story(text,around):
        _light.append(text)
        return
    if own(text) or not (grave(text) or character.SAD.search(text)) or not around.strip():
        return
    try:
        import stage
        rows = ' / '.join(json.dumps(t[:200],ensure_ascii=False) for t in [*_said('Robin',False)[-3:],before] if t)
        if json.loads(await stage.ask([dict(role='system',content=WHOSE),dict(role='user',content=f'Before: {rows}\nLAST message: {json.dumps(text[:300],ensure_ascii=False)}')],WHOSE_FORM,0.,20,6)).get('who')=='a story':
            _light.append(text)
    except Exception:
        pass                         # then the words decide, and they are careful

def grave(text):
    """Do they tell about something hard in their life? The words of character.hard() and what belongs to family, home, health and work."""
    if JOKES.search(text) or is_light(text):
        return False
    if own(text) and engine.three() and re.search(r'\b(?:made|makes|making) me (?:cry|feel (?:so |really )?(?:bad|small|stupid|awful|terrible|worthless))\b|\b(?:hate|hurt|kill) myself\b',text,re.I):
        return True
    if character.hard(text) and not _plays(text):
        return True
    return not _plays(text) and (any(g.search(text) for g in GRAVE) or engine.three() and (any(g.search(text) for g in GRAVE_3) or bool(LISTEN.search(text))))

_SMALL = set('dont cant didnt wont couldnt doesnt isnt wasnt im ive ill id thats whats know guess think suppose mean thank thanks please hmm yeah'.split())
# A question about Maya herself is about something else
_TO_HER = re.compile(r"\b(?:how old are you|who(?:'s| is) (?:this|that)|who are you|what(?:'s| is) (?:this|your \w+)|are you (?:an? )?(?:ai|bot|robot|real|human|live|streaming|playing)|where are you|(?:do|did|can|have) you (?:like|play|played|sing|dance|see|have|own|speak))\b",re.I)
_FRESH = re.compile(r"\b(?:what do you think|what'?s your (?:opinion|take)|thoughts) (?:about|of|on) (?!(?:it|this|that|him|her|them|what|my|me|us|our)\b)\w|\byour favou?rite\b|\b(?:do|have|did) you (?:ever )?(?:like|know|seen?|read|watch(?:ed)?|heard? of|play(?:ed)?) (?!(?:it|this|that|him|her|them|what|how|when|i|my|me|the feeling)\b)\w|^\W*(?:yeah[, ]+|yes[, ]+)?i (?:really |just )?(?:love|like|enjoy|adore) (?!(?:it when|him|her|them|you|my|that you)\b)\w",re.I)
def _leaves(text,row):
    """(is it about something else, is that clear)"""
    if AWAY.search(text) or conversation.CHANGE.search(text):
        return True,True
    if is_light(text) or _FRESH.search(text) and not own(text):          # "what do you think about the Die Hard movies" kept her sad, because of the word hard
        return True,True
    if _TO_HER.search(text) and not FEELS.search(text):
        return True,True
    if RECALL.search(text) or FEELS.search(text) or _BACK.search(text):
        return False,False
    mine = {w for w in character.subjects(text) if w not in _SMALL}
    if not mine or mine&character.subjects(' '.join(row['lines'])):
        return False,False
    return True,text.rstrip().endswith('?') or bool(character.ASKS.match(text.strip()))

_GLAD = re.compile(r"\bi (?:really |kinda |also )*(?:like|liked|love|loved|enjoy(?:ed)?)\b|\b(?:fun|funny|cool|nice|welcome|thanks|thank you)\b|\bsay (?:hi|hello)\b|^\W*(?:hi|hello|hey)(?: maya)?\W*$",re.I)
def heard(who,text,live,before='',at=0):
    """Somebody said this. before: her last line to them. True while it is about something hard."""
    now = at or time.monotonic()
    key = who,bool(live)
    if who=='Robin' and not live:
        while private and now-private[0][0]>KEEP:
            private.popleft()
        if not private or private[-1][1]!=text[:300]:
            private.append((now,text[:300]))
    row = _hard.get(key)
    if row and now-row['at']>LASTS:
        row = _hard.pop(key) and None
    if grave(text):
        row = row or dict(lines=[],off=0)
        row.update(at=now,off=0,lines=[*row['lines'],text[:300]][-6:])
        _hard[key] = row
        for old in list(_hard)[:-40]:
            del _hard[old]
        return True
    if LIMIT.search(text) and engine.three() and not JOKES.search(re.sub(LIMIT,'',text)):
        row = row or dict(lines=[],off=0)
        said = [t for t in _said(who,live) if t!=text[:300]][-1:]
        row.update(at=now,off=0,lines=[*(row['lines'] or said),text[:300]][-6:])
        _hard[key] = row
        return True
    if JOKES.search(text):
        _hard.pop(key,None)
        return False
    if not row:
        if before and not is_light(text) and _HERS.search(before) and len(text.split())<=12 and '?' not in text and not PLAY.search(text) and not (AWAY.search(text) or conversation.CHANGE.search(text)) and (FEELS.search(text) or re.match(r"(?:yes|yeah|yep|it (?:is|was|does|did)|it'?s|i know|i guess|exactly|true)\b",text.strip(),re.I)):
            said = [t for t in _said(who,live) if t!=text[:300]][-1:]
            _hard[key] = dict(at=now,off=0,lines=[*said,text[:300]])
            return True
        return False
    if live and who!='Robin' and now-row['at']>120 and _GLAD.search(text) and not MAYBE.search(text):         # minutes later a viewer writes "i liked the radio"
        del _hard[key]
        return False
    other,clear_ = _leaves(text,row)
    if other:
        row['off'] += 1
        if clear_ or row['off']>1:
            del _hard[key]
            return False
        return True
    row['at'],row['off'] = now,0
    if len(text.split())>3 and not RECALL.search(text):
        row['lines'] = [*row['lines'],text[:300]][-6:]
    return True

def serious(who,live,within=LASTS):
    """Is it still about something hard, as far as she knows?"""
    row = _hard.get((who,bool(live)))
    return bool(row and time.monotonic()-row['at']<within)

# A small brain also finds a talking lamp sad, and then every answer became slow and careful for minutes. So there must be at least one word that can be about a hard time
MAYBE = re.compile(FEELS.pattern+r"|\b(?:died|dead|dying|gone|lost|los(?:e|ing)|left me|leaving|hospital|doctor|sick|ill|surgery|fight|fought|argu\w+|yell\w*|scream\w*|shout\w*|fired|broke|ignor\w+|nobody|no ?one|never|laughed at me|bull\w+|fail\w*|hopeless|worthless|useless|empty|stress\w*|anxi\w+|panic\w*|hate|funeral|grave|divorce\w*|without (?:him|her|them)|give up|gave up|can'?t (?:any ?more|do this|take)|my fault|disappoint\w*|upset|down|low|numb|exhaust\w*|over it|worse|worst|bad (?:news|day|week|night))\b",re.I)
def noticed(who,live,text):
    """The brain took this message for something sad, although no rule knew the words. From now on it counts."""
    if not MAYBE.search(text) or is_light(text):
        return
    if not JOKES.search(text) and not _plays(text) and '?' not in text and len(text.split())>3 and not (who,bool(live)) in _hard:
        _hard[(who,bool(live))] = dict(at=time.monotonic(),off=0,lines=[text[:300]])

def _quotes(rows,most=220):
    return ' / '.join(json.dumps(r[:most],ensure_ascii=False) for r in rows)

def way(who,live,ask=False):
    """How to answer while it is serious, in words for her."""
    row = _hard.get((who,bool(live))) or dict(lines=[])
    told = f' Their own words, the oldest first: {_quotes(row["lines"][-4:])}' if row['lines'] else ''
    return (f'{who} is telling you about something that is hard for them.{told} This message still belongs to that. Answer it like a friend who listens: one or two short, warm, plain sentences about exactly what they said. Do not say their words back to them: say what is wrong or hard about it, plainly and on their side. '
        'No joke, no tease, no comparison, nothing clever, no advice, no speech. Do not judge anybody they talk about. Do not add anything that they did not say: no reasons, no feelings of others, nobody died or left unless they said so. Do not say sorry again if you said it before. '+('You may end with one simple question about what happened, never about how it feels.' if ask else 'Do not ask anything.')+(_more(row['lines'][-1]) if row['lines'] and engine.three() else ''))

LIMIT = re.compile(r"\b(?:that|this|it)(?:'?s| is| was) (?:really |so )?not (?:funny|a joke|something to joke)|\b(?:that|this) (?:really |actually |kind of |kinda )?hurts?(?: me| my feelings)?\W*$|\b(?:you )?went too far\b|\btoo far\b|\bdon'?t (?:joke|laugh|make (?:fun|jokes)) (?:about|of|at)\b|\bstop joking\b|"
    r"\bi'?m (?:being |dead )?serious\b(?! about (?:the|this) (?:game|joke))|\bbe serious\b|\bnot in the mood\b|\bno jokes\b|\bno joke (?:now|please|today)\b",re.I)
LISTEN = re.compile(r"\b(?:just|only) (?:want|need|wanted|needed) (?:to (?:vent|say it|talk|get (?:it|that) (?:out|off))|(?:you|someone|somebody) to (?:listen|hear))|\b(?:don'?t|do not) (?:need|want) (?:any |your )?(?:advice|tips|solutions?|a solution)\b|\bjust listen\b",re.I)
ADVICE = re.compile(r"\b(?:should i|what (?:should|can|would) (?:i|you) do|what do you think (?:i should|about it)|(?:any|your) advice|do you think i|how (?:do|can|should) i (?:tell|deal|handle|talk|stop|forgive|trust))\b",re.I)
OTHERS = re.compile(r"\b(?:lied|lies|lying|cheat\w*|betray\w*|hit me|yell\w*|scream\w*|again and again|every time|always does|keeps? (?:doing|lying|saying|ignoring)|forgiv\w*|trust|apologi[sz]ed|promised)\b",re.I)
def _more(text):
    """What this sentence asks of a friend, beyond being kind."""
    out = ''
    if LIMIT.search(text):
        out += ' They draw a line: something you said was no fun for them, or they want no jokes now. Say sorry for exactly that in a few plain words, no excuse, no defence, and then take the matter seriously.'
    if LISTEN.search(text):
        out += ' They want to be heard, not helped: no advice, no question, no solution. One short sentence is enough.'
    elif ADVICE.search(text):
        out += ' This time they ask what you think. So give one honest, concrete thought about exactly this, with the reason, and leave the decision to them.'
    if OTHERS.search(text):
        out += (' Somebody treated them badly or let them down. Look at what they told you: one mistake is not the same as something that happens again and again, to forgive somebody is not the same as to trust them again, '
            'and to understand somebody does not make it all right. Say what fits here, plainly, and do not turn anybody into a monster.')
    return out

FLIP = re.compile(r"\b(?:is|are) just (?:a|an|the|your|another)\b|\bat least\b|\b(?:your|own) fault\b|\bdramatic\b|\bskill issue\b|\b(?:get over|grow up|cheer up|try harder|bold of you|noted|judging you|boring|pathetic|weak|clingy|congrat\w*|your loss|hilarious|funny)\b|\bstop (?:crying|whining|complaining|moping)\b",re.I)
THINGS = re.compile(r"\b(?:printers?|toasters?|routers?|socks?|spoons?|fridges?|faucets?|flashlights?|laundry|wallpapers?|recycle bin|desktop|folders?|microwaves?|sandwich\w*|pancakes?|curtains?|furniture|living room|wi-?fi|battery|sockets?|potato\w*|soup|vacuum|dishwasher|lampshade|carpets?|doorbells?|pixels?)\b",re.I)
CLINGS = re.compile(r"\b(?:only i (?:understand|know|care|get you)|i(?:'m| am) the only (?:one|person)|you (?:only|just) need me|you don'?t need (?:them|anyone|anybody|him|her)|don'?t (?:tell|trust|talk to) (?:them|anyone|anybody|him|her)|i know exactly how (?:you|that|it) feels?|i(?:'ve| have) felt (?:that|the same)|i feel your pain|i(?:'m| am) crying)\b",re.I)
def flippant(line,heard_=''):
    """What is wrong with this line for somebody who tells about something hard, or ''."""
    if CLINGS.search(line):
        return 'you are an AI and a friend, not the only one they have. Do not claim to feel it as they do, and never push others away'
    if FLIP.search(line) or character.COLD.search(line) and not re.search(r"\bbut\b|\bthough\b|\bempty\b",line,re.I):
        return 'that was not kind. They tell you about something hard'
    if {w.lower().rstrip('s') for w in THINGS.findall(line)}-{w.lower().rstrip('s') for w in THINGS.findall(heard_)}:
        return 'that was a joke about some thing. They tell you about something hard, so stay with exactly that'
    if NASTY.search(line) and _new_nasty(line,heard_):
        return 'that was an insult. They tell you about something hard'
    return ''

# The words that a small brain takes every time
WORN = re.compile(r"\b(?:heavy|carry|weight|makes sense|a lot to)\b",re.I)
def worn(line,before):
    return bool({w.lower() for w in WORN.findall(line)}&{w.lower() for b in before for w in WORN.findall(b)})

_TURN = {'you':'i','your':'my','yours':'mine',"you're":"i'm","you've":"i've",'yourself':'myself',"you'll":"i'll","can't":'cant',"don't":'dont',"it's":'its'}
def fresh(line,heard_):
    """The line without the sentences that only say their own words back: "Your friend stopped talking to you in March." That is an echo, not comfort."""
    known = set(character.plain(heard_))|{_TURN.get(w,w) for w in character.plain(heard_)}|{'said','told','and','that','again'}
    def echo(s):
        ws = [_TURN.get(w,w) for w in character.plain(s)]
        return len(ws)>2 and sum(w in known for w in ws)>=.8*len(ws)
    return ' '.join(s for s in re.split(r'(?<=[.!?])\s+',line) if not echo(s))

COMFORT = ("That sounds really hard. I'm here, take your time.","I'm on your side with this.","That's a lot at once. Tell me more, if you want to.",
    "I'm listening. No jokes right now.","I'm glad you told me. That isn't easy to live with.","Yeah. That hurts, and it's allowed to.")
_comforts = deque(maxlen=4)
def comfort(text=''):
    """A fixed kind line, when the brain found none. text: what they wrote, a question gets no \"take your time\"."""
    if text.rstrip().endswith('?') or character.ASKS.match(text.strip()):
        return random.choice(("Honestly, I don't know. But I'm here, and I'd rather say that than something clever.","I don't have a good answer to that. I'm still here, though."))
    _comforts.append(random.choice([c for c in COMFORT if c not in _comforts]))
    return _comforts[-1]

# ---- what did they really say? ----

_SAY = r"(?:sa(?:y|id)|t(?:ell|old)|mention(?:ed)?|call(?:ed)?|writ(?:e|ten)|wrote|talk(?:ed|ing)? about|complain(?:ed)?)"
RECALL = re.compile(rf"\b(?:what|which|who|whom|where|when|why|how(?: \w+)?)\b[^.?!]{{0,30}}\b(?:did|have|was|were) (?:it (?:that )?)?(?:again )?(?:i|we)\b(?: \w+)?(?: \w+)? {_SAY}\b|\bwhat (?:was|were) (?:it |that |the thing )?(?:that )?i (?:just )?{_SAY}\b|\b(?:remember|recall|know|forg[eo]t(?:ten)?|remind me|repeat)\b[^.?!]{{0,12}}\b(?:what|who|that|how|where|when|why|which)\b[^.?!]{{0,20}}\bi (?:just )?{_SAY}\b|"
    rf"\b(?:did|have) i (?:already |ever |even |just )?{_SAY}\b|\bwhat did you hear\b|\bwhat i (?:just )?{_SAY}\b.*\?",re.I)
# "What did I buy": only when the record knows something about it
ABOUT_ME = re.compile(r"\b(?:what|which|who|where|when|how(?: (?:many|much|often|long|old|far))?)\b[^.?!]{0,30}\b(?:did|have|had|was|were|do|am|does|is|are|has)\b[^.?!]{0,12}\b(?:i|my|our|we)\b|\bdo you (?:still )?(?:remember|recall) (?:what|who|when|where|how|my|the)\b",re.I)
_PAIRS = ('buy bought','eat ate eaten','lose lost loose','go went gone','see saw seen','make made','say said','tell told','get got','leave left','sleep slept sleeping','drink drank','break broke broken','find found','write wrote','think thought','drive drove','sell sold','do did done','die died','feel felt','fall fell','win won','pay paid','build built','fight fought','hang hung','teach taught','steal stole','run ran','wear wore','give gave','take took','meet met','forget forgot','cook cooked cooking','fail failed failing','move moved moves','name named called call','want wanted','three third','two second twice')
_SAME = {character._stem(w):p.split()[0] for p in _PAIRS for w in p.split()}|{w:p.split()[0] for p in _PAIRS for w in p.split()}
_EMPTY = character.COMMON|set('say said tell told mention mentioned remember recall know call called write wrote talk talked talking about what who whom whose where when why how which did does was were is are am i you me my mine we our us it that this these those the a an just again already ever even still really exactly earlier before and or of to in on at for with thing things do have had has please maya robin well so if often many much long old'.split())
def words(text):
    """What a sentence is about, for looking it up: also short words, and bought is buy."""
    return {_SAME.get(w,_SAME.get(character._stem(w),character._stem(w))) for w in character.plain(text.replace("'s",'')) if w not in _EMPTY and (len(w)>1 or w.isdigit())}

def _said(who,live):
    """Everything that this person said here, the oldest first."""
    if live:
        return [t.text for t in list(conversation.turns) if t.who==who]
    import discreet
    kept = [(at,'Robin',t) for at,t in list(private) if time.monotonic()-at<KEEP]
    return [t for _,_,t in kept] if discreet.alone() else [t for (_,_,t),ok in zip(kept,discreet.harmless(kept)) if ok]

def _question(text):
    return text.rstrip().endswith('?') or bool(RECALL.search(text)) or bool(character.ASKS.match(text.strip()))

found = deque(maxlen=12)         # (time, words) of theirs from earlier talks that she just looked up
class Recall:
    """A question about what they said before. rows: their own words that belong to it. sure: they stand there because of the words of the question."""
    own = False                  # about their own life, and nothing is known: she says so and does not guess
    def __init__(self,who,rows,sure,text,hard):
        self.who,self.rows,self.sure,self.text,self.hard = who,rows,sure,text,hard
    def note(self):
        kind_ = ' It was about something hard, so say it warmly and without a joke.' if self.hard else ''
        if self.sure:
            return f'{self.who} asks what they told you before. These are their real words, the oldest first: {_quotes(self.rows)} In them I and my are {self.who}, so you say you and your instead. Tell them what they said: only what stands there, in one or two short sentences, with the exact thing in it. Add nothing that is not in there, and no opinion about a person in it.{kind_}'
        have = f' All that they told you is this: {_quotes(self.rows)} In them I is {self.who}. When one of these answers the question, use it, and only what stands there.' if self.rows else ''
        return f'{self.who} asks what they told you before.{have} If the answer is not there, say plainly that they did not tell you that. Never guess and never make something up.'
    def wrong(self,line):
        """What is wrong with her answer, or ''."""
        if bad := _new_nasty(line,' '.join(self.rows)+' '+self.text):
            return f'they never said {bad}. Say only what they really said'
        said = words(' '.join(self.rows))
        mine = words(line)
        if self.sure:
            left = said-words(self.text)
            if left and not mine&left and not {w for w in mine if w.isdigit()}&said:
                return 'you did not say what they told you. Use their real words'
            if any(set(run)&_MINE for r in self.rows for run in character._runs(character.plain(r),4)&character._runs(character.plain(line),4)):
                return 'you read it out as if you were them. Say you and your where they wrote I, my, we or our'
        elif not _NO.search(line) and len(mine&(said-words(self.text)))<(3 if words(self.text) else 1):
            return 'they did not tell you that. Say so'
        return claims(line,self.who,None,' '.join(self.rows)+' '+self.text)
    def plain(self):
        """Without the brain: what stands in the record."""
        if self.sure:
            return 'You said: '+' And then: '.join(json.dumps(_whole(r),ensure_ascii=False) for r in self.rows[:2])
        return random.choice(("You didn't tell me that. Say it, and I'll remember.","I don't have that. You never told me.","Not that I know of. Tell me."))
_MINE = {'i','my','mine','our','ours','we','me',"i'm",'im'}
_NO = re.compile(r"\b(?:not|never|nothing|no|don'?t|didn'?t|haven'?t|hasn'?t|nope|isn'?t|wasn'?t)\b",re.I)
def _whole(text):
    text = text if len(text)<=150 else text[:150].rsplit(' ',1)[0]+'...'
    return text if text[-1:] in '.!?' else text+'.'

_HERE = r"(?:here|today|tonight|in (?:the )?chat|on (?:the )?stream|this (?:evening|morning|time)|to (?:write|arrive|show up|say something|join))"
FIRST = re.compile(rf"\bwho (?:was|is|were|came|got|wrote|arrived|joined|showed up|said something)(?: here| the| in (?:the )?chat)? first(?: (?:one|viewer|person))?(?: {_HERE}){{0,2}}\W*$",re.I)
class First(Recall):
    """Who wrote first in this show. The list knows it, so nobody has to guess."""
    def __init__(self,who,text,names):
        super().__init__(who,[f'{n} wrote' for n in names[:4]],True,text,False)
        self.names = names
    def note(self):
        if not self.names:
            return f'{self.who} asks who was first in chat today. Nobody has written yet. Say that in one short sentence, in your own voice.'
        return f'{self.who} asks who was first in chat today. This is counted: {self.names[0]} wrote first'+(f', and after that came {" and ".join(self.names[1:3])}' if self.names[1:] else '')+f'. Say that {self.names[0]} was first, in one or two short sentences, in your own voice. Change nothing about the order.'
    def wrong(self,line):
        if not self.names:
            return '' if re.search(r"\b(?:nobody|no one|not a single|empty|none)\b",line,re.I) else 'nobody has written yet. Say so'
        at = sorted((m.start(),n) for n in self.names if (m := re.search(rf'(?<!\w){re.escape(n)}(?!\w)',line,re.I)))
        return '' if at and at[0][1]==self.names[0] else f'it was {self.names[0]}. Say that name first'
    def plain(self):
        return f'{self.names[0]} was first today.'+(f' Then came {" and ".join(self.names[1:3])}.' if self.names[1:] else '') if self.names else 'Nobody was first. Nobody has written yet.'
_THING = re.compile(r"\b(?:my|our) (\w+)",re.I)
OWN = re.compile(r"^\W*(?:(?:so|and|ok(?:ay)?|hey|maya|well|but)[, ]+)*(?:what|which|who|where|when|how (?:many|old|big|long|often))\b[^?!.]{0,25}?\b(?:is|are|was|were|did|do|does|have|has|'s) (?:my|our|i)\b(?! (?:do|say|tell|get|go|make|think|look|sound|even|want)\b)",re.I)
_KNOWN_ELSEWHERE = re.compile(r"\b(?:name|ip|pc|computer|laptop|screen|monitors?|cpu|gpu|ram|disk|drive|files?|folders?|downloads?|desktop|calendar|appointments?|mails?|inbox|timers?|reminders?|brain|voice|mic\w*|speakers?|headset|volume|stream|chat|viewers?|channel|followers|clips?|score|points|chances?|problem|fault|turn|here|now|today|tomorrow|next)\b",re.I)
_WHAT_WAS = re.compile(r"^\W*(?:(?:so|and|ok(?:ay)?|hey|maya|wait|again)[, ]+)*(?:what|which|who|where|when|how (?:many|much|long|old|often))\b[^?!.]*\b(?:was|were|did|had|found|bought|got|lost|broke|ate|saw|went|happened)\b",re.I)
_GENERIC = {'thing','stuff','one','again','earlier','before','called','name','happen','happened'}
def _event(who,text,live):
    """"What was the thing the dog found?": no word of "I said", but somebody told exactly that a while ago. Their sentences, the newest last."""
    if not _WHAT_WAS.search(text) or not _question(text) or re.search(r'\b(?:you|your)\b',text,re.I):
        return []
    want = words(text)-_GENERIC
    if len(want)<2:
        return []
    return [r for r in _said(who,live) if not _question(r) and len(want&words(r))>=max(2,len(want)-1) and words(r)-want][-2:]
def asked(who,text,live):
    """Recall when this is a question about what they said before, else None."""
    if live and engine.three() and FIRST.search(text):
        import stage
        return First(who,text,list(dict.fromkeys(stage.name(t.who) for t in list(conversation.turns) if t.who and t.who!='Robin')))
    strong = bool(RECALL.search(text))
    if not strong and not (ABOUT_ME.search(text) and _question(text)):
        rows = _event(who,text,live)
        return Recall(who,rows,True,text,any(grave(r) for r in rows)) if rows else None
    mine = [r for r in _said(who,live) if r!=text[:300]]
    told = [r for r in mine if not _question(r)]
    want = words(text)
    sizes = [len(want&words(r)) for r in told]
    best = max(sizes,default=0)
    rows = []
    if best and (strong or best>=min(2,len(want)) or len(want)<=2):
        for n,(r,size) in enumerate(zip(told,sizes)):
            if size and size>=best-1:
                rows.append(r)
                for more in told[n+1:n+4]:           # "she just sits there" goes on about the sister
                    if words(more)&want or not _BACK.search(more):
                        break
                    rows.append(more)
    if not rows and who=='Robin' and engine.three():         # not in this talk. Then perhaps in an earlier one, or she was asked to remember it
        import chronicle
        import memory
        import retell
        if chronicle.on and memory.on and chronicle.at_home():
            may = memory.open_now()
            facts = [r['text'] for r in memory.relevant(text) if want&words(r['text']) and r in may][:3]
            thing = _THING.search(text)
            older = [] if facts else retell.search(text) or (retell.search('my '+thing[1]) if thing else [])
            rows = facts or [('In a made-up story: ' if r.kind=='fiction' else '')+r.text for r in older if strong or r.kind in ('told','correction')]
            memory.shown(rows,[r for r in memory.everything() if r['text'] in facts])
            found.extend((time.monotonic(),r) for r in rows)
    hard_ = serious(who,live) or any(grave(r) for r in rows)
    if rows:
        return Recall(who,list(dict.fromkeys(rows))[-6:],True,text,hard_)
    own = who=='Robin' and engine.three() and OWN.match(text) and not _KNOWN_ELSEWHERE.search(text)       # about their own life, and she knows nothing: no guess
    if not strong and not own:
        return None
    out = Recall(who,told[-10:],False,text,hard_)
    out.own = bool(own)
    return out

NASTY = re.compile(r"\b(?:dumpster|trash|garbage|idiot|moron|stupid|dumb|crazy|psycho|insane|toxic|monster|liar|lying|disaster|nightmare|loser|clown|witch|evil|worst|pathetic|useless|lazy|coward|selfish|ugly|disgusting|horrible|terrible|awful|annoying|boring|cheat\w*|cruel|mean|weird|a mess|bitch|asshole|jerk|creep\w*|parasite|failure)\b",re.I)
def _new_nasty(line,support):
    """An insult in her line that they never used, or ''."""
    known = {character._stem(w.lower()) for w in NASTY.findall(support)}
    return next((w.lower() for w in NASTY.findall(line) if character._stem(w.lower()) not in known),'')

_CLAIM = re.compile(rf"(?P<before>\b\w+(?:'\w+)? )?\b(?P<who>you)(?:'ve| have| just| already| also| even| once| really| literally| always)* (?:said|told (?:me|us|chat|everyone|everybody)|mentioned|claimed|admitted|promised|wrote|called|swore|complained|were (?:saying|telling me))\b(?P<what>[^.!?]*)",re.I)
_IF = {'if','when','whatever','what','would','could','should','had','wish','never','until','unless','whenever','everything','anything','nothing','did','have','why','how','where','who','than','before','after'}
def claims(line,who,live,support=''):
    """A "you said ..." that this person did not say, in words for her, or ''. live: None when support is all there is."""
    texts = ' '.join([*(_said(who,live) if live is not None else ()),support,*(r for at,r in list(found) if who=='Robin' and time.monotonic()-at<120)])
    for m in _CLAIM.finditer(line.replace('\u2019',"'")):
        if (m['before'] or '').strip().lower() in _IF:
            continue
        what = words(re.sub(r"^\s*(?:yourself|that yourself|it yourself|so)\b",'',m['what']))-_TIMES
        if bad := _new_nasty(m['what'],texts):
            return f'they never said {bad}. Do not put words into their mouth'
        if what and len(what&words(texts))*2<len(what):
            return 'they never said that. Say only what they really said, or nothing about it'
    return ''
_TIMES = {'yesterday','today','earlier','minute','minutes','ago','moment','second','time','times','last','week','stream','night','morning','twice','once','purpose','loud','aloud','face','seriously'}

def honest(line,who,live,support=''):
    """A long answer without the sentences that put words into their mouth."""
    parts = re.split(r'(?<=[.!?])(\s+)',line)
    kept = [p for n,p in enumerate(parts) if n%2 or not claims(p,who,live,support)]
    out = re.sub(r'  +',' ',''.join(kept)).strip()
    return line if len(kept)==len(parts) else out or "I'm not sure what you said about that. Tell me again."
