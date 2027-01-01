"""Weather is looked up, never made up. Two things: weather questions with a typing mistake are still weather questions,
and a sentence of the language model that states the weather is left out unless the weather was really looked up.

Used by agent.py for everything Shadow asks, and by the plugins that answer viewers. No model, no internet, nothing is stored."""
import re

NOT_LOOKED_UP = "I haven't looked up the weather, so I won't guess. Ask me \"what's the weather\", with a city if you like."
FAILED = "I couldn't get the weather just now, so I won't guess."
ON_AIR = "I haven't looked up the weather, so I won't guess."

# ---- typing mistakes ----

def distance(a,b):
    """How many letters are wrong, missing, extra or swapped."""
    before,row = None,list(range(len(b)+1))
    for i,x in enumerate(a,1):
        last,before,row = before,row,[i]
        for j,y in enumerate(b,1):
            n = min(before[j]+1,row[-1]+1,before[j-1]+(x!=y))
            if i>1 and j>1 and x==b[j-2] and a[i-2]==y:
                n = min(n,last[j-2]+1)
            row.append(n)
    return row[-1]

# Real words that look like it
OTHER = frozenset('whether leather feather heather weathered weathers wetter wither weaker wealthier wealth wealthy water waters weave weaver wearer whatever together whoever western feature father broadcast temperate temperament temperatures forecasts'.split())
def near(word,target):
    word = word.lower()
    if word==target:
        return True
    if word in OTHER or len(word)<len(target)-2 or word[:1]!=target[:1]:
        return False
    return distance(word,target)<=(2 if len(target)>=7 else 1)

NOUNS = ('weather','forecast','temperature')
# "Tell me whether you like it" is not about the weather, also not when it is typed "wether"
JOINS = r"(?= (?:i|you|he|she|it|we|they|or|to|this|that|these|those|the|my|your|there|a|an|if|not)\b)"
_WORD = re.compile(r"[^\W\d_]{5,14}")
def spelled(text):
    """The sentence with weather, forecast and temperature spelled right. Everything else stays as it was typed."""
    def right(m):
        w = m[0]
        if re.match(JOINS,text[m.end():],re.I) and w.lower() not in NOUNS and (w.lower().startswith('whe') or w.lower().startswith('wet')):
            return w
        return next((t if w.islower() else t.title() if w.istitle() else t for t in NOUNS if near(w,t)),w)
    # "What's the whether today": the right spelling of another word, in a place where only the weather fits
    text = re.sub(r"\b(the|today's|current) whether\b(?= *(?:$|[.?!,]|in |for |at |today|tomorrow|now|right now|like|outside|forecast|report))",r'\1 weather',text,flags=re.I)
    return _WORD.sub(right,text)

LEAD = frozenset("""em teh can could would will you please tell me give show get read say check what what's whats is the a an quick quickly short brief briefly little small summary overview rundown update report briefing
of on about for how how's hows today's todays current i i'd want need know to just hey maya so and ok okay now real fast look looking up do have let see our my local latest""".split())
def _lead(word):
    w = word.lower().strip(",.!?'’\"").replace('’',"'")
    return w in LEAD or len(w)>=3 and any(abs(len(w)-len(t))<=1 and (distance(w,t)<=1 if len(t)>3 else sorted(w)==sorted(t)) for t in LEAD if len(t)>=3)

def loose(text):
    """What comes after "weather" in a short sentence that only asks for it: "waht is teh wether in Oslo" gives " in Oslo". Else None."""
    s = ' '.join(spelled(text).split()).strip(' .?!')
    m = re.fullmatch(r"(?P<lead>(?:\S+ ){0,11})(?:weather|forecast)(?: (?:report|update|brief|briefing|summary|overview|like|outside|forecast|please))*(?P<rest>(?: .+)?)",s,re.I)
    if not m or not all(_lead(w) for w in m['lead'].split()) or re.search(r"\b(?:do|would|will|can|could) you (?:have|know|see|want|need)\b|\bwhat(?: is|'s)? (?:a|an) $",m['lead'],re.I):
        return None
    rest = ' '.join(next((t for t in ('today','tomorrow') if near(w,t)),w) for w in m['rest'].split())
    rest = re.sub(r',? (?:please|thanks|thank you|maya)$','',' '+rest if rest else '',flags=re.I)
    return rest

# ---- is it a question about the weather? ----

STATE = r"(?:sunny|sunshine|cloudy|clouds|overcast|rainy|raining|rain|showers|drizzl\w+|snowy|snowing|snow|sleet|hail|windy|breezy|breeze|foggy|misty|stormy|thunderstorms?|thundering|freezing|chilly|cold|warm|mild|hot|humid|muggy|clear skies|clear sky|blue skies|icy|slippery|frosty|below zero|above zero)"
ABOUT = re.compile(rf"\b(?:weather|forecast|temperature|umbrella|raincoat|outside|{STATE[3:-1]})\b",re.I)
ASKS = re.compile(rf"\b(?:weather|forecast)\b|\btemperature\b(?!.*\b(?:gpu|cpu|card|pc|computer|graphics|processor|oven|water|engine)\b)|\b(?:is|will|does|has|did) (?:it|there)\b.{{0,25}}\b(?:rain|snow|storm|{STATE[3:-1]})\b|\bhow (?:cold|warm|hot|windy|humid|wet) (?:is|will)\b|\b(?:need|bring|take|wear)\b.{{0,20}}\b(?:umbrella|jacket|coat|raincoat|sunscreen)\b|\bhow (?:is|does) it (?:look )?outside\b",re.I)
TALK = re.compile(r"\b(?:joke|story|song|poem|sing|lyrics|movie|film|book|game|explain|why|what causes|how (?:does|do|is|are) .*\b(?:made|form|formed|work|works|measured)|favou?rite|do you (?:like|love|hate|prefer)|(?:i|you) (?:like|love|hate|prefer)|remember|coffee|tea|food|pizza|soup|beer|shower|room|gpu|cpu|pc|laptop|computer|processor|graphics|oven|engine|mars|moon|venus|planet)\b",re.I)
# What the word means, or how it works: general knowledge, and nothing to look up outside
MEANS = re.compile(r"\b(?:difference between|climate|meteorolog\w*|what does (?:the )?(?:word )?\W?(?:weather|forecast)\W? mean|what (?:is|are) (?:a |an )?(?:weather(?: front| balloon| station)?|forecasts?)\W*$|how (?:do|does|did|are|is) (?:the |a )?(?:weather|people|they|meteorologists|forecasts?|satellites?)\b.{0,30}\b(?:works?|made|form|predict\w*|forecasts?|change so)|why (?:does|do|is|are) (?:the )?(?:weather|forecasts?)\b(?! (?:so |this )?\w+ (?:today|now|outside)))",re.I)
def asks(text):
    """A question whose answer would be the weather outside, now or soon."""
    s = spelled(text)
    if '?' not in text and TELLS.match(s.lower()):
        return False
    return bool(ASKS.search(s) and not TALK.search(s) and not SAYS.search(s) and not MEANS.search(s))

# "i guess you're right, but then i saw the forecast for friday and it looks like rain": a long sentence that tells something and asks nothing
TELLS = re.compile(r"(?:(?:oh|well|yeah|no|so|and|but|then|actually|honestly|maybe|ok(?:ay)?|true|right|also|because)[, ]+)*(?:i(?:'m|'ve| am| have)?|we|my|you're|you are|they|it(?:'s)?|that(?:'s)?)\b(?!.*\b(?:know|wonder(?:ing)?|tell me|want|need|ask(?:ing)?|like to|check|curious|look up|should i|do i|will it|is it)\b)(?=(?:\s+\S+){9})")
# The user tells something himself: "the weather is nice today"
SAYS = re.compile(r"^(?:(?:oh|wow|man|haha|lol|well|yeah|ugh),? )*(?:(?:the|this|our|today's) (?:weather|forecast|temperature)\b[^?]*?(?: is| was| looks| sucks| has| seems|'s)\b|what a |(?:this|such|nice|bad|lovely|terrible) )",re.I)
OTHER_TIME = re.compile(r"\b(?:(?:mon|tues|wednes|thurs|fri|satur|sun)days?|week(?:end|s)?|next|last|month|year|yesterday|days|later|january|february|march|april|may|june|july|august|september|october|november|december|christmas|new year|easter|\d+)\b",re.I)
def simple(text):
    """'Should I take an umbrella to the shop': the weather at home today or tomorrow answers it, so no model has to choose. Else None.
    A sentence with a place, another day or a second wish goes to the model, which may look further."""
    s = spelled(text)
    if len(s.split())>14 or not asks(s) or OTHER_TIME.search(s) or re.search(r"\b(?:and|then|in|at|near|around|than|or|vs|versus|between|send|save|write|remind)\b",re.sub(r"\b(?:in|at) (?:the (?:morning|afternoon|evening)|home|here)\b|\bat all\b",'',s,flags=re.I),re.I) or not re.search(r"\b(?:is|will|does|did|has|do|should|can|could|would|need|how|what|what's|hows|how's|tell|give|show|check)\b",s,re.I):
        return None
    return 'home_weather',dict(day='tomorrow' if any(near(w,'tomorrow') for w in re.findall(r'\w+',s)) else 'today')

# ---- does she state the weather? ----

HERE = r"(?:it(?:['’]s| is| looks| feels| seems|['’]ll be| will be| was|['’]s going to be| is going to be)|(?:the )?(?:weather|sky|skies|forecast|temperature)(?: (?:outside|today|tonight|tomorrow|there|here|right now|now|in [\w -]{2,30}?|for [\w -]{2,30}?))*(?:['’]s| is| are| looks| look| says| calls| shows| will| of)|(?:we|you)(?:['’]ve got| have|['’]re getting| are getting|['’]ll get| will get| can expect)|expect|there(?:['’]s| is| are| will be|['’]ll be)|currently|right now|outside|today|tonight|tomorrow)"
FIRM = rf"{HERE}\b(?:(?!\b(?:not|if|like|as|in my|inside)\b)[^.!?;]){{0,45}}?\b"
WEATHER_ONLY = STATE.replace('cold|warm|mild|hot|','').replace('freezing|','').replace('|slippery','')
STATES = re.compile(FIRM+WEATHER_ONLY+r"\b",re.I)
FEELS = re.compile(rf"\b(?:it(?:['’]s| is) (?:\w+ ){{0,2}}(?:cold|warm|mild|hot|freezing) (?:outside|out there|out|today|tonight|tomorrow|in [A-Z]\w+)|(?:outside|out there)[^.!?]{{0,20}}\b(?:cold|warm|mild|hot|freezing))\b",re.I)
DEGREES = re.compile(r"(?:\b(?:minus )?\d+|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty)) ?(?:°|º|degrees?\b(?! (?:angle|turn|spin|rotation|view|camera|video|kelvin))|celsius|fahrenheit)",re.I)
PICTURE = re.compile(r"\b(?:if|whenever|imagine|suppose|pretend|would|could be|might be|metaphor|like a|as if|usually|often|typically|generally|on average|tends?|most of the year|in (?:winter|summer|spring|autumn|january|february|march|april|may|june|july|august|september|october|november|december)|season|climate|planet|mars|venus|moon|jupiter|saturn|game|gta|minecraft|level|map|screen|video|movie|song|men|my (?:circuits|brain|heart|world|servers?|code|head|virtual|digital)|gpu|cpu|pc|card|coffee|tea|room|joke|streets of)\b",re.I)
UNSURE = re.compile(r"\b(?:can(?:no|')?t|could(?:n't| not)|do(?:n't| not)|have(?:n't| not)|not|no|without|unable|never)\b.{0,40}\b(?:know|tell|check|see|look|looked|access|have|find|get|guess|sure|idea|feel|windows?)\b",re.I)
ANY = re.compile(rf"\b{STATE}\b",re.I)
def _words(text):
    return {w.lower()[:4] for w in ANY.findall(text or '')}

def _split(text):
    return [p for p in re.split(r'(?<=[.!?…])(?=\s|<|$)|\n+',text) if p.strip()]

def claims(sentence,asked=False,known=''):
    """True when this sentence says what the weather is. asked: the user wanted to know it, so the smallest hint counts.
    known: what the user said himself, or what was looked up before. Repeating that is fine."""
    s = re.sub(r'<[^>]+>',' ',sentence)
    said = _words(s)
    degrees = DEGREES.search(s)
    if degrees and degrees[0].lower() not in (known or '').lower() and (asked or ABOUT.search(s) or re.search(r'\boutside\b|\btoday\b',s,re.I)) and not (PICTURE.search(s) and not asked):
        return True
    if not said or UNSURE.search(s) and not STATES.search(re.split(r'\bbut\b|,',s,flags=re.I)[-1]):
        return False
    if said<=_words(known):
        return False
    if asked:
        return not s.strip().endswith('?') or bool(STATES.search(s) or FEELS.search(s))
    return not PICTURE.search(s) and bool(STATES.search(s) or FEELS.search(s))

def _why(result):
    """What the lookup itself said, such as "I only have the weather for today and tomorrow". """
    return ' '.join(result.strip(' "').split()) if isinstance(result,str) and re.match(r'\s*"?I (?:only|do not)',result) else FAILED

def honest(reply,question='',known='',looked=False,failed=False,line=NOT_LOOKED_UP):
    """The reply without weather that nobody looked up. The same text when there is nothing wrong with it."""
    if looked or not reply:
        return reply
    asked = asks(question)
    if not asked and TALK.search(question) and ABOUT.search(question):
        return reply                                # a joke or an explanation about rain may have rain in it
    known = known if asked else (known or '')+' '+question
    parts = _split(reply)
    bad = [p for p in parts if claims(p,asked,known)]
    if not bad:
        return _why(failed) if failed and asked and not UNSURE.search(reply) else reply
    if asked:
        return _why(failed) if failed else line           # the rest was built on the made-up part
    return ''.join(p for p in parts if p not in bad).strip() or line

FAILURE = re.compile(r"\s*\"?(?:I could not get the weather|I do not know a place called|I only have the weather for|City not found|Tool failed)",re.I)
def failed(result):
    return bool(FAILURE.match(str(result)))

def on_air(reply,message=''):
    """For viewers. The home town is never named here: that would tell strangers where Shadow lives."""
    return honest(str(reply or ''),message,line=ON_AIR)
