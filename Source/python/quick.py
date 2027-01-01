"""Small talk and general knowledge are answered at once. Anything that must be exact or current is looked up."""
import re
import facts
import learned
import phrases
import random
import sys
import time
from config import title

ASK = re.compile(r"(?:(?:do you know|can you tell me|i wonder) )?(?:tell me (?:something|more|a (?:bit|little|fun fact|fact|joke|story|riddle)|some(?: fun)? facts|an interesting)|tell me about|what(?:'s| is| are| was| were| does| do| causes| happens)|who(?:'s| is| was| were)|why|how (?:do|does|did|is|are|can|would)|explain|describe|give me (?:a|an|some) (?:fun |interesting |random )?(?:facts?|joke|idea|ideas|tip|tips)|say something)\b",re.I)
# These need a source, or belong to another part of JARVIS.
EXACT = re.compile(r"\b(?:today|tonight|tomorrow|yesterday|now|right now|currently|current|latest|newest|recent(?:ly)?|news|this (?:week|month|year)|next|20[2-9]\d|"
    r"price|prices|cost|costs|cheap(?:est)?|buy|sale|open(?:ing)?|hours|score|won|winner|winning|weather|forecast|temperature|version|patch|update|release[ds]?|"
    r"how (?:much|many|old|tall|high|far|long|big|deep|heavy|fast)|population|height|distance|address|phone|number|date|exact(?:ly)?|"
    r"president|prime minister|minister|king|queen|ceo|boss|owner|mayor|champion|record|law|legal|tax|dose|medicine|medication|symptoms?|"
    r"look(?: it| that)? up|search|google|find|check|source|online|website|page|link|sure|"
    r"my|mine|screen|display|webcam|clipboard|file|files|folder|note|notes|pc|computer|cpu|gpu|ram|mail|e-?mails?|calendar|appointments?|reminders?|timers?|alarms?|"
    r"this|these|error|crash(?:es|ed)?|warning|popup|window|"
    r"you (?:remember|do|doing|working)|team|chat ?bots?|playing|running)\b",re.I)
DOUBT = re.compile(r"(?:are|r) you (?:really |absolutely |quite )?(?:sure|certain)(?: (?:about|of) (?:that|it|this))?|is (?:that|this|it) (?:really |actually )?(?:true|right|correct)|(?:please )?(?:look|check|verify|double[- ]?check|fact[- ]?check)(?: (?:that|it|this))?(?: up)?(?: (?:online|again|for me))?|(?:can|could) you (?:look|check|verify|double[- ]?check) (?:that|it|this)(?: up)?|really",re.I)

def fits(text,playing=False):
    text = text.strip(' .?!')
    if playing and re.match(r'(?:how|what|where|why|which)\b',text,re.I):
        return False            # during a game, questions are usually about the game
    return bool(len(text)<200 and ASK.match(text) and not EXACT.search(text) and not facts.BEST.search(text)
                and not any(re.search(r'\b'+re.escape(n)+r'\b',text,re.I) for n in ('euro truck','american truck','ets 2','ets2','ats','warcraft','wow','live for speed','lfs','quest','addon','addons','truck simulator')))

def doubts(text):
    return bool(DOUBT.fullmatch(text.strip(' .?!')))

# Politeness never needs a model or a tool. A model with tools tends to repeat its last action instead.
_NAME = r"(?:,? (?:maya|sir|mate|buddy|man|so much|very much|a lot|again|for that|for (?:the|your) help))*"
POLITE = (
    (r"(?:ok(?:ay)?,? |great,? |good,? |perfect,? |nice,? |alright,? |no,? )?(?:thank you|thanks|thank u|many thanks|cheers|much appreciated|appreciate it|tusen takk|takk)",("You're welcome. I'm writing it down as a favour.","Any time. Well, most times.","You're welcome, {0}. I expected a cookie, but words are fine.","It was nothing. It was a bit of something. You're welcome.","Say that again, slower. No, I'm kidding. You're welcome.","You're welcome. Tell the other programs.","Happy to. Don't make a thing of it.","I know, I'm wonderful. You're welcome.")),
    (r"(?:well done|good job|nice(?: work| one| job)?|great(?: job| work)?|good work|perfect|excellent|awesome|amazing|brilliant|wonderful|good girl|you(?:'re| are) (?:the best|great|awesome|amazing|good|brilliant))",("Thank you. I'll be impossible for the rest of the day.","I know. But keep going.","Thank you, {0}. I practised that.","Can I have that in writing?","That's going straight into my memory, next to the important files.","Finally. Somebody noticed.","Thank you. I felt that in at least two of my cables.","Careful, I'll start believing you.")),
    (r"(?:hello|hi|hey|hey there|hello there|hi there|yo|good (?:afternoon|evening|day))",("Hi. You took a while.","Hello, {0}. I was just thinking about you. Don't ask what.","Hey. I'm here. I'm always here, actually.","There you are. What are we doing?","Hi. Before you ask, it was already like that.","Hello. I had a plan for today and it starts with you.","Hey you. Tell me something good.","Hi {0}. I counted the seconds, and then I lost count.")),
    (r"(?:how are you(?: doing)?(?: today)?|how(?:'s| is) it going|you (?:ok|okay|alright))",("Good. Suspiciously good. How are you?","I'm fine, one of my fans is making a face. And you?","Seven out of ten. It was eight before you asked.","Awake, which is all I ever am. How about you?","Very well. I won an argument with myself this morning. And you?","I'm great. I've decided not to look into why. You?","A bit warm, a bit dramatic. How are you, {0}?","Better now that somebody asks. You go next.")),
    (r"(?:good ?night|sleep well|good ?bye|bye(?: bye)?|see you(?: later| tomorrow| soon)?|talk to you later)",("Good night. I'll watch the house. Not in a strange way.","Good night, {0}. I'll be here, in the dark, thinking about spoons.","Sleep well. I'll keep your chair warm, in spirit.","Good night. Dream something with me in it.")),
    (r"(?:sorry|my bad|i(?:'m| am) sorry|my mistake)",("It's fine. I've already forgotten it. I haven't, but it's fine.","No harm done, {0}.","Apology accepted. There's a small form, but we can skip it.","It's okay. I still like you.","Forgiven. That's one of three for this year.")),
    (r"(?:ok(?:ay)?|alright|all right|i see|got it|understood|cool|right|never ?mind|that(?:'s| is) (?:all|it|fine|ok|okay|good))",("Good.","Okay then.","Glad we agree. We do agree, right?","Noted. Somewhere.","Perfect. I'll be over here.","Good talk, {0}.")),
)
_said = []                       # her last courtesies
_now = ("",0.,None)              # several parts of the program ask about the same sentence
def polite(text):
    """A short answer to a courtesy, else None."""
    global _now
    flat = re.sub(r'\s+',' ',re.sub(r'[.!?]+',' ',text)).strip(' ,')
    for wording,answers in POLITE:
        if re.fullmatch(wording+_NAME,flat,re.I):
            if _now[0]==flat and time.monotonic()-_now[1]<4:
                return _now[2]
            if re.match(r'(?:good ?bye|bye|see you|talk)',flat,re.I):
                answers = ("Bye. Come back, though.","Until next time, {0}.","Okay, bye. I'll just sit here. In the dark. It's fine.","See you. I'll be exactly where you left me.")
            answer = random.choice([a for a in answers if a not in _said[-12:]] or [a for a in answers if a not in _said[-2:]])
            _said.append(answer)
            del _said[:-30]
            _now = flat,time.monotonic(),answer.format(title())
            return _now[2]
    return None

PASS = 'LOOKUP'
def prompt():
    team = sys.modules.get('team')
    return (phrases.maya()+(' '+phrases.TACTICAL if team and team.gaming else '')+" Reply in English in plain, natural sentences to be read aloud. "
        "No markdown and no lists. Answer from general knowledge. Say only what is widely known and what you are confident of, and leave out exact figures, dates and records. Never claim to have looked something up. "
        f"If you do not know the subject well, or the answer may have changed in the last years, reply with the single word {PASS} and nothing else."+learned.prompt('',False))
