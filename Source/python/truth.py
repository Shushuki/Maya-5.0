"""Does it fit what really happened? Checks for her own lines, used by banter.py, director.py (through conversation.Plan) and agent.py.

- invented(): a line in which she says that she did, saw, heard or read something, although no tool, picture or record shows it. It looks at how the
  sentence is built (I + something that was done), not at a list of known lies. A story or a wish is fine when one can hear that it is one.
- disputes(): Robin says that something she said is wrong. evidence() collects what the record has, so that she checks before she answers.
- wants(): Robin asks for something real, such as three benefits or an explanation. Then a joke alone is no answer.
It only reads and says what is wrong. It never speaks.
"""
import json
import re
import time
import character
import engine

# ---- did she do that? ----

_IRREGULAR = set('ate beat began bent bit blew broke brought built bought burnt caught came crept cut dealt dug drew drank drove fell fed fought found flew froze got gave went grew hung heard hid hit held kept laid led left lent let lit made met paid put read rode rang ran saw seen sold sent set shook shot showed shown shut sang sank sat slept slid spent spun stood stole stuck swept swam swung took taken taught tore threw woke wore won wrote written gone done eaten driven drawn drunk given hidden ridden stolen torn thrown woken worn broken spilt'.split())
# What happens in the head or in the talk itself needs no proof
_INNER = set('''agreed admitted answered apologised apologized asked assumed believed called chose cared changed considered decided deserved doubted enjoyed ended expected explained feared figured finished forgot got guessed happened hated hoped
    imagined insisted intended kept let liked lived lost loved made managed meant mentioned minded missed named needed offered picked planned preferred pretended promised ranked realised realized refused regretted remembered repeated said seemed started stayed stopped
    supposed suggested thought told tried trusted turned used voted wanted warned won wondered bored confused offended tired worried annoyed interested impressed excited amused surprised scared supposed built programmed designed trained called'''.split())
_LITTLE = r"(?:\w+ly|just|already|also|even|once|still|then|never|always|secretly|recently|almost|only|both|all)"
_DID = re.compile(rf"\bI(?P<have>'ve| have|'d| had)?(?P<how>(?: {_LITTLE})*) (?P<v>[a-z]+)\b(?P<rest>[^.!?]*)",re.I)
_BEEN = re.compile(rf"\bI(?:'ve| have)(?: {_LITTLE})* been (?:{_LITTLE} )*(?P<v>[a-z]+ing)\b(?P<rest>[^.!?]*)",re.I)
_STILL = set('thinking waiting wondering saying telling asking trying talking wanting hoping feeling meaning being getting listening'.split())
_SENSE = re.compile(rf"\bI(?:'m| am| can| could)?(?: {_LITTLE})* (?P<v>see|hear|smell|watch|watching|hearing|seeing|reading|looking at|tasting|taste)\b(?P<rest>[^.!?]*)",re.I)
_MEANT = re.compile(r"^\s*(?:$|[,;:]|(?:it|this|that)?\s*(?:what|why|how|where|when|if|whether|that)\b|(?:you|ya|it|the|your|a) (?:point|problem|issue|appeal|pattern|logic|difference|argument|side|reason)\b|you(?:\s*[,;.]|$|'re| are| want| think| have)|no\b|nothing\b|it (?:as|coming|differently|now)\b|from here$)",re.I)
_FRAME = re.compile(r"\b(?:if|imagine|pretend\w*|suppose|would|could|might|wish|dream\w*|as if|like i|let'?s say|once upon|in (?:my|our|this|the) (?:head|mind|story|dreams?|game|version)|made (?:it|that|this) up|not really|unless|until|before i|once i|when i(?:'ve| have))\b",re.I)
_NOT = re.compile(r"\b(?:never|didn'?t|haven'?t|hasn'?t|not|nobody)\b",re.I)
_TALKED = re.compile(r"^\s*(?:you|it|that|this|them|him|her|us)?\s*(?:\w+ )?(?:points?|a point|credit|a (?:seat|spot|place)|an? (?:answer|opinion|chance|reason|joke|name|warning|compliment|question|rating|score)|\d+ (?:out of|points?))\b",re.I)
_BEING = dict(reading='read',watching='watched',looking='looked',listening='heard',checking='checked',searching='searched',writing='wrote',recording='recorded',counting='counted',learning='learned',deleting='deleted',opening='opened',moving='moved')
def _past(verb):
    v = verb.lower()
    return v not in _INNER and (v in _IRREGULAR or len(v)>3 and v.endswith('ed') and v not in ('need','indeed','speed','feed','bleed','seed','exceed','succeed','proceed'))
def _sentences(line):
    return [s for s in re.split(r'(?<=[.!?])\s+',line.replace('\u2019',"'")) if s.strip()]
def _known(claim,evidence):
    """Do the words of the claim stand in what really happened?"""
    want = {character._stem(w) for w in character.plain(claim) if w not in character.COMMON and len(w)>2}
    have = {character._stem(w) for w in character.plain(evidence)}
    return bool(want) and len(want&have)>=max(1,.5*len(want))
# A confession that an AI plainly can not have done is a joke and no lie: "I ate a battery once". What could be believed, and would matter, is still checked:
# that she opened, read, heard, sent or changed something, and everything about Robin, viewers, files and the stream
_MATTERS = set('saw seen heard read watched checked looked searched found opened closed deleted removed sent wrote written called phoned ordered installed downloaded uploaded updated restarted saved recorded moved renamed blocked banned paid reported noticed counted learned learnt met visited googled copied shared posted scheduled booked'.split())
_REAL = re.compile(r"\b(?:you|your|yours|robin\w*|them|him|her|chat|viewers?|files?|folders?|pc|desktop|e-?mails?|messages?|discord|twitch|tiktok|stream|clips?|calendar|articles?|news|websites?|google|internet|online|youtube|videos?|films?|movies?|series|episodes?|books?|songs?|passwords?|accounts?|settings?|logs?|notes?|reminders?)\b",re.I)
_BODY = re.compile(r"\b(?:shower\w*|bath\w*|sweat\w*|smell\w*|stink\w*|stank|lick\w*|drool\w*|burp\w*|sneez\w*|snor\w*|ate|eaten|eat|drank|chew\w*|armpits?|toes?|socks?|nose|teeth|soap|laundry|wash\w*|danc\w*|cried|naps?|slept|soup|cake|glitter|goose|geese|pigeons?)\b",re.I)
def silly(line):
    """Is it a confession that nobody can take for a fact?"""
    return bool(_BODY.search(line)) and not _REAL.search(line) and not any(m['v'].lower() in _MATTERS for m in _DID.finditer(line))
def _joke(verb,rest):
    return verb.lower() not in _MATTERS and not _REAL.search(rest)
def _bad(s,evidence,seeing,fiction=False):
    s = re.sub(r'["\u201c][^"\u201d]*["\u201d]?',' ',s)          # somebody's words are no claim of hers
    if _FRAME.search(s):
        return ''
    if fiction and not _REAL.search(s):
        return ''                # an open joke about herself: nobody takes a promoted traffic cone for a fact
    for m in _DID.finditer(s):
        verb = m['v']
        if _past(verb) and not _joke(verb,m['rest']) and not _NOT.search((m['how'] or '')+' ') and not _TALKED.match(m['rest']) and not _known(verb+m['rest'],evidence):
            return m[0]
    for m in _BEEN.finditer(s):
        if m['v'].lower() not in _STILL and not _joke(_BEING.get(m['v'].lower(),m['v']),m['rest']) and not _known(m['v']+m['rest'],evidence):
            return m[0]
    if not seeing:
        for m in _SENSE.finditer(s):
            if not _MEANT.match(m['rest']) and not _NOT.search(s[:m.start('v')]):
                return m[0]
    return ''
def happened():
    """What tools and orders really did in the last quarter of an hour, in words."""
    import mind
    return ' '.join(f'{m.kind} {m.said} {m.answer}'[:600] for m in list(mind.past) if time.time()-m.when<900 and m.kind not in ('talk','courtesy','mind'))
def story_on():
    """Do the two of them play a story now?"""
    import chronicle
    import recollect
    if chronicle._show:
        return bool(chronicle._show['story'])
    for at,text in reversed(list(recollect.private)[-6:]):       # in a talk at home
        if chronicle._BACK.search(text) or time.monotonic()-at>900:
            return False
        if chronicle._FICTION.search(text):
            return True
    return False
def our_story():
    """The same, also on a show: what Robin sets in it is so, and the newest words count."""
    import conversation
    import maya_grounding
    return story_on() or any(maya_grounding.OPEN.search(r) for r in conversation.owner_rows()[-12:])
def looking():
    """Does she really get pictures of the screen or the camera now?"""
    import stage
    eyes = stage.find('live_screen_cohost')
    try:
        return bool(eyes and eyes.watching())
    except Exception:
        return False
def invented(line,evidence='',about='',fiction=False):
    """fiction: her own shows and confessions. There only what sounds like something real is checked: Robin, viewers, files, the stream. What is wrong, in words for her, or ''. evidence: what she was told for this answer. about: the message."""
    if not engine.three() or story_on() or _FRAME.search(about) and re.search(r'\b(?:pretend|imagine|story|dream)\b',about,re.I) or re.search(r'\bin (?:your|ur|my) (?:head|mind|imagination)\b',about,re.I):
        return ''
    proof,seeing = evidence+' '+happened(),looking()
    for s in _sentences(line):
        if found := _bad(s,proof,seeing,fiction):
            return f'you say {json.dumps(found[:70],ensure_ascii=False)}, but that never happened. You only did what the notes say. Say what you think or want instead, or say openly that you imagine it'
    return ''
def honest(line,evidence='',about='',fiction=False):
    """The line without the sentences that claim such a thing."""
    if not invented(line,evidence,about,fiction):
        return line
    proof,seeing = evidence+' '+happened(),looking()
    return ' '.join(s for s in _sentences(line) if not _bad(s,proof,seeing,fiction)).strip()

# ---- is it a correction? ----

DISPUTE = re.compile(r"\b(?:that|this|it)(?:'?s| is| was|s)? (?:just |simply |completely |totally |actually )?(?:wrong|incorrect|false|not (?:right|true|correct|what (?:i|we|he|she|they) (?:said|meant|told))|a (?:mistake|lie))\b|"
    r"\byou(?:'re| are|r| got| have|'ve got| had)? (?:\w+ )?(?:wrong|mistaken|mixed|confused|incorrect)\b|\byou (?:mixed|misunderstood|misheard|confused|made (?:that|this|it) up|(?:just )?(?:invented|lied))\b|\bdid you (?:just )?(?:make|invent) (?:that|this|it)\b|"
    r"\bi (?:never (?:said|told|mentioned)|did(?:n'?t| not) (?:say|tell|mean)|said \w+.{0,40}\bnot\b|(?:said|meant) )|\bthat (?:never happened|did(?:n'?t| not) happen)\b|\bare you sure\b|\bis that (?:really |even )?true\b|\bnot [\w' ]{2,25}, (?:it'?s |but )?[\w' ]{2,40}$|\bdid you really\b|\byou did(?:n'?t| not) (?:really )?\w+",re.I)
_NO = re.compile(r"^\W*(?:no+|nope|nah|wrong|actually|incorrect|sorry)\b[,.! ]+(?P<rest>(?:it|that|this|he|she|they|i|we|my|the|there|you)\b.{3,}|\w+.{0,30}\b(?:is|was|are|were|not)\b.*|(?!(?:way|thanks|problem|idea|please|clue|shit)\b)\w+$)",re.I)
MANNER = re.compile(r"\b(?:jokes?|humou?r|voice|laugh|songs?|sing\w*|lyrics?|tone|attitude|boring|annoying|funny|mean|rude|taste|personality)\b",re.I)
# Robin says what she said. She checks that too, or she takes over whatever somebody puts into her mouth
_QUOTED = re.compile(r"^\W*(?:(?:but|wait|no|hey|maya|and|so|well|hm+|ok(?:ay)?|earlier|before|just now|a (?:minute|moment|while) ago)\b[,.! ]*)*you (?:just |also |even |once |already |really |clearly )?(?:said|told me|told us|claimed|mentioned|promised|wrote)(?: (?:earlier|before|yesterday|once|just now))?(?: that| to me)?[,: ]+(?P<what>.{4,180})",re.I)
_COUNT = set('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million'.split())
def _amounts(text):
    return {w for w in re.findall(r"\d+(?:[.,]\d+)?|[a-z]+",text.lower()) if w[0].isdigit() or w in _COUNT-{'one'}}
def hers():
    """What she said lately. On a show only what the show heard: a line from home must not come up in front of viewers."""
    import banter
    import conversation
    import stage
    home = [] if stage.live() else [str(s) for s in list(banter.SAID)]
    return list(dict.fromkeys([r.text for r in list(conversation.lines) if r.who=='Maya']+home))[-60:]
def misquoted(text,before=''):
    """What Robin says that she said, when nothing of that kind stands in her own words, else ''."""
    import recollect
    m = _QUOTED.match(' '.join(text.split()))
    if not m or not (want := recollect.words(m['what'])) or MANNER.search(m['what']):
        return ''
    count = _amounts(m['what'])
    for line in [before,*hers()]:
        if count<=_amounts(line) and len(want&recollect.words(line))>=(.5 if count else .6)*len(want):
            return ''
    return m['what'].strip(' .!?')
def swallows(line,what):
    """Does she take it over although she never said it? Its numbers come back without a no."""
    count = _amounts(what)
    return bool(count) and count<=_amounts(line) and not re.search(r"\b(?:no|nope|not|never|wrong|nobody|instead)\b|n't\b",line,re.I)
def disputes(text,before):
    """Robin says that her last line is not right. before: that line."""
    if not before or MANNER.search(text) and not re.search(r'\bi (?:never|did)',text,re.I):
        return False
    return bool(DISPUTE.search(text) or _NO.match(text) and '?' not in text or misquoted(text,before))
def evidence(text,before,live):
    """What the record has about it: Robin's own words, the oldest first, with those that belong to her line or to this message."""
    import recollect
    said = [r for r in recollect._said('Robin',live) if r!=text[:300]]
    want = recollect.words(before)|recollect.words(text)
    rows = [r for r in said if len(want&recollect.words(r))>=1]
    if not live:
        import chronicle
        import retell
        if chronicle.on and chronicle.at_home():
            rows = [r.text for r in retell.search(before) if len(want&recollect.words(r.text))>1 and r.text not in said][:3]+rows
    rows = list(dict.fromkeys(rows+said[-3:]))
    return [r for r in rows if not DISPUTE.search(r)][-8:]
def backed(before,live):
    """Did Robin really say what her last line says they said?"""
    import recollect
    want = recollect.words(re.sub(r"\byou (?:said|told me|mentioned|wrote)\b",'',before,flags=re.I))
    return any(want and len(want&recollect.words(r))>=max(2,.5*len(want)) for r in recollect._said('Robin',live))
def same(text,before):
    """Robin only says what her line already said."""
    import recollect
    want = {w for w in recollect.words(re.sub(r"^\W*(?:no+|nope|nah|wrong|actually|sorry|well|but)\b[,.! ]*",'',text,flags=re.I))}
    return bool(want) and want<=recollect.words(before) and not re.search(r"\b(?:not|never|wrong|n't)\b|n't\b",text,re.I)
def news(text,before):
    """The words of a correction that her line did not have: "no, it's yellow"."""
    import recollect
    if '?' in text or re.search(r"\b(?:never|didn'?t|did not|made (?:that|it) up)\b",text,re.I):
        return set()
    bare = re.sub(r"\b(?:that'?s|that is|wrong|right|true|false|mistake|mixed|actually|sorry|not \w+|you|said|meant|up|it was|it'?s)\b",' ',text,flags=re.I)
    return recollect.words(bare)-recollect.words(before)
HERSELF = re.compile(r"\bwhat (?:did|have|were|are) (?:you|u) (?:do(?:ing|ne)?|been|up to|see|hear|eat|watch|dream)\b|\bhow (?:was|is) (?:your|ur) (?:day|night|evening|morning|weekend|week)\b|\bdid (?:you|u) (?:sleep|eat|dream|watch|go|have|miss|do)\b|\bhave (?:you|u) (?:ever|been|seen|read|heard|watched|eaten)\b",re.I)
def herself(text):
    """A note for a question about what she did, or ''."""
    if not HERSELF.search(text) or story_on():
        return ''
    done = happened()
    return ('Robin or a viewer asks what you did or saw. The truth: you are a program, and nothing happened to you except what stands in these notes'+(': '+json.dumps(done[:300],ensure_ascii=False) if done else '')+
        '. So say in your own cheeky way that you did nothing, or what you would have liked to do. Do not tell it as if it had happened.')
YIELDS = re.compile(r"\b(?:you(?:'re| are) (?:\w+ )?right|my (?:mistake|bad|error)|i (?:was|am|got (?:it|that|this)|had (?:it|that)) (?:\w+ )?(?:wrong|mixed|mistaken|backwards)|i (?:stand corrected|take (?:it|that) back|made (?:it|that|this) up|invented|mixed|messed|misheard|misread|slipped|admit)|fair(?: enough)?|correct(?:ion)?|point taken|you got me|caught|wrong|oops|true|yes)\b",re.I)
GIVES_IN = re.compile(r"\b(?:i admit|fine, you win|you(?:'re| are) (?:\w+ )?right|my (?:mistake|bad|error)|i (?:was|got (?:it|that|this)) (?:\w+ )?wrong|i stand corrected|i take (?:it|that) back)\b",re.I)

# ---- does Robin want something real? ----

_NUMBER = dict(two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,nine=9,ten=10)
_N = r"(?P<n>\d{1,2}|"+'|'.join(_NUMBER)+r"|a few|some|several|a couple(?: of)?)"
_N2 = _N.replace('<n>','<n2>')
_HEAD = r"^\W*(?:(?:hey|hi|ok|okay|so|and|but|now|well|maya|please|alright|then|also)[, ]+)*(?:(?:can|could|will|would) you (?:please )?|i (?:want|need|would like|'d like) (?:you to )?)?(?:please |briefly |quickly |shortly |just )?"
_KINDS = r"(?:benefits?|advantages?|disadvantages?|reasons?|ways?|ideas?|tips?|examples?|facts?|things?|steps?|pros|cons|arguments?|differences?|names?|questions?|games?|films?|movies?|books?|dishes|recipes?|songs?|words?|titles?|topics?|suggestions?|options?|rules?|mistakes?|exercises?|animals?|countries|cities|planets?|jokes?|riddles?|(?!(?:this|plus|less|minus|was|has|does|goes|times|always|minutes|hours|days|weeks|months|years|points|times)\b)\w{3,}s)"
LISTS = re.compile(rf"{_HEAD}(?:(?:give|tell|name|list|show|say|think of|come up with|suggest|write|find|share|do|make)(?: me| us)?(?: up)? |what are |which are |i want |i need )(?:the |my |your )?(?:top |best )?{_N} (?:\w+[, ]+){{0,3}}?{_KINDS}\b.*|^\W*{_N2} (?:\w+[, ]+){{0,3}}?{_KINDS} (?:of|to|for|why|that|about|against|on|in)\b.*",re.I)
EXPLAINS = re.compile(rf"{_HEAD}(?:explain|describe|compare|summari[sz]e|teach me|walk me through|tell me (?:all |more |everything )?about|tell me (?:how|why|what)|what(?:'s| is| are) the (?:difference|benefits?|advantages?|pros|point|reasons?|best way)|how (?:do|does|did|can|could|would) (?!(?:you|u)\b)\w+|why (?:do|does|did|is|are|was|were) (?!(?:you|u|that|this|it|i|he|she|they)\b)\w+|what (?:happens|causes)|list |give me (?:a list|an overview|the (?:pros|steps|reasons))|help me (?:understand|decide|with))\b.*",re.I)
_SHORT = re.compile(r"\b(?:brief(?:ly)?|short(?:ly)?|quick(?:ly)?|in (?:one|a) (?:sentence|word|few words)|tl;?dr|one word)\b",re.I)
_LONG = re.compile(r"\b(?:in detail|detailed|thorough(?:ly)?|properly|step by step|everything|long|deep|full(?:y)?|exactly how)\b",re.I)
NAMES = re.compile(r"^\W*(?:(?:ok(?:ay)?|and|so|maya|please|now|can you|could you)[, ]+)*(?:name|list|tell me the names of)\b(?!.*\b(?:reasons?|benefits?|arguments?|advantages?|ways|tips|differences|explain|why)\b)",re.I)     # only the names are wanted
def wants(text):
    """(at least so many points, at most), when Robin asks for something real and not just for talk. None otherwise."""
    if len(text)>400 or re.search(r"\b(?:remind|timer|alarm|minutes?|seconds?|hours?|points)\b",text,re.I) and not EXPLAINS.match(text):
        return None
    if re.search(r"\b(?:about (?:you|yourself|me|us)|do you (?:think|feel|like))\b",text,re.I):
        return None
    if re.search(r"\bhow (?:do|can) (?:i|we) (?:start|stop|begin|end|use|open|close|turn|switch|enable|disable|connect|set|change|install|activate)\b",text,re.I):
        return None              # about this program or the PC. That needs the tools and what she knows about herself
    m = LISTS.match(text)
    if m:
        n = (m['n'] or m['n2']).lower()
        n = _NUMBER.get(n) or (int(n) if n.isdigit() else 3)
        return (n,n) if 2<=n<=10 else (3,3) if n==0 else None
    if EXPLAINS.match(text):
        return (1,2) if _SHORT.search(text) else (4,7) if _LONG.search(text) else (2,4)
    return None

# ---- too much computer in it? ----

GEAR = re.compile(r"\b(?:printers?|routers?|cables?|sockets?|batter(?:y|ies)|recycle bins?|desktops?|folders?|fans?|cpus?|gpus?|ram|servers?|loading (?:bars?|screens?)|buffer\w*|reboot\w*|software|hardware|firmware|algorithms?|pixels?|wi-?fi|keyboards?|monitors?|hard drives?|processors?|glitch\w*|debug\w*|update[ds]?|cache|windows|toasters?)\b",re.I)
def geared(line,about,old):
    """Another comparison with a computer, although nobody spoke of one."""
    if not GEAR.search(line) or GEAR.search(about):
        return False
    return any(GEAR.search(o) for o in old[-8:])
