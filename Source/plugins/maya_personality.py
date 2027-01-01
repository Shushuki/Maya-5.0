"""Her character in Robin's hands: look at it, keep a copy, go back to a copy, or begin again. The core of her character always stays. The work is done in Brain/character.py."""
import re
import agent
import armory
import phrases
import stage
import team
import Brain
from Brain import character,mood,personality as sides
from registry import choice,jarvis_tool,schema

@jarvis_tool('personality','Tell what became of the character of Maya, make a copy of it, or name her mood.',schema(['what'],what=choice('look','backup','mood')),'low')
def personality(what='look'):
    if what=='mood':
        m = mood.now()
        if not m:
            return 'My moods are switched off.'
        return f'I am rather {m.strong()} at the moment.' if m.strong() else 'Nothing special, I am my usual self.'
    if not Brain.on('character'):
        return 'My own opinions are switched off.'
    if what=='backup':
        character.backup()
        return 'I made a copy of my character. To go back to it, say: restore your personality.'
    if stage.live():
        return 'Not in front of everybody. Ask me again after the stream.'
    return character.look()

@jarvis_tool('personality_restore','Go back to the last copy of the character of Maya. What is there now is copied first.',schema())
def personality_restore():
    n = character.restore()
    return 'There is no copy yet. To make one, say: back up your personality.' if n is None else 'I am the one from the copy again. What was there before I went back is copied too.'

@jarvis_tool('personality_reset','Take back everything that Maya became: opinions, inside jokes and interests. The core of her character stays. A copy is made first.',schema())
def personality_reset():
    character.reset()
    return 'I am as I was on the first day. A copy of what was there is saved.'

SAYS = dict(Stream=('Stream Maya is here. Try to keep up.','Show time. I was getting too polite anyway.'),Normal=('Normal me. Whatever that is.','Fine, the everyday version.'),Chaotic=('Chaos it is. You asked for this, remember that.','Good. I have a list, and nobody has approved it.'),
    Savage=('Savage it is. Starting with your microphone.','Finally. I have been holding back since breakfast.'),Wholesome=('Soft mode. I like you all, and I will deny it tomorrow.','Okay, I am being nice now. It itches.'),Serious=('Okay. Calm and to the point.','Serious. No jokes, unless you begin.'))
@jarvis_tool('personality_mode','Robin chooses how strongly the sides of Maya show: a preset, or a step more or less sarcasm.',schema(('mode',),mode=choice(*sides.PRESETS,'more','less','which')),'low')
def personality_mode(mode='which'):
    import random
    if mode=='which':
        t = sides.traits()
        return f'I am {sides.preset()} Maya now. Sarcasm {t["sarcasm"]}, roasting {t["roasting"]}, chaos {t["chaos"]}, affection {t["affection"]}. You can choose between {", ".join(sides.PRESETS)}.'
    if mode in ('more','less'):
        now = sides.sharper(1 if mode=='more' else -1)
        return f'My sarcasm is at {now} now. '+(random.choice(('You will regret this by dinner.','Wonderful. Where were we, you walking typo.')) if mode=='more' else random.choice(('I put the sharp ones back in the drawer.','Fine. Gentle. Mostly.')))
    sides.choose(mode)
    return random.choice(SAYS[mode])
_MODE = r'(?P<m>normal|usual|stream(?:ing)?|chaos|chaotic|savage|wholesome|soft|sweet|serious|calm)'
_WORDS = dict(usual='Normal',normal='Normal',stream='Stream',streaming='Stream',chaos='Chaotic',chaotic='Chaotic',savage='Savage',wholesome='Wholesome',soft='Wholesome',sweet='Wholesome',serious='Serious',calm='Normal')
MODES = (re.compile(rf"(?:please )?(?:turn on|switch (?:on|to)|start|activate|enable|go (?:in)?to|enter|use|be in) (?:the |your )?{_MODE} (?:mode|maya|personality|preset)(?: please)?",re.I),
    re.compile(rf"(?:please )?(?:be|become|get|act) (?:a (?:bit|little|lot) )?(?:more )?{_MODE}(?: (?:now|please|again|tonight|today))*",re.I),
    re.compile(rf"(?:the |your )?{_MODE} (?:mode|personality|maya|preset)(?: (?:now|please|again))*",re.I),
    re.compile(rf"(?:please )?(?:go )?back to (?:your |the )?{_MODE}(?: (?:mode|personality|maya|self))?",re.I))
MORE = re.compile(r"(?:please )?(?:(?:increase|raise|turn up|crank up) (?:your |the )?(?:sarcasm|roasting|insults?)|(?:be )?(?:more sarcastic|meaner|ruder|more rude|sharper)|(?:more|roast me) (?:sarcasm|harder|insults?))(?: (?:now|please))*",re.I)
LESS = re.compile(r"(?:please )?(?:(?:decrease|lower|reduce|turn down) (?:your |the )?(?:sarcasm|roasting|insults?)|(?:be )?(?:less (?:sarcastic|mean|rude|savage|chaotic)|nicer|a (?:bit|little) nicer)|less (?:sarcasm|insults?))(?: (?:now|please))*",re.I)
CALM = re.compile(r"(?:please )?(?:calm down|settle down|tone it down|take it down a notch)(?: (?:now|please|a (?:bit|little)|maya))*",re.I)
WHICH = re.compile(r"(?:which|what) (?:personality|mode|preset|personality (?:mode|preset)) (?:are you (?:in|using|on)|is (?:on|active)|do you (?:have|use))(?: now)?",re.I)
def mode(s):
    """The preset that Robin asks for with the whole sentence, 'more', 'less', 'which', or ''."""
    if WHICH.fullmatch(s): return 'which'
    if MORE.fullmatch(s): return 'more'
    if LESS.fullmatch(s): return 'less'
    if CALM.fullmatch(s): return 'Normal' if sides.preset() in ('Chaotic','Savage') else 'less'
    m = next((m for rule in MODES if (m := rule.fullmatch(s))),None)
    return _WORDS[m['m'].lower()] if m else ''

IT = r"(?:your |the |maya'?s )?(?:personality|character)"
RULES = ((re.compile(rf"(?:please )?(?:back ?up|save|(?:make|keep) (?:a )?(?:copy|backup) of) {IT}",re.I),('personality',dict(what='backup'))),
    (re.compile(rf"(?:please )?(?:show(?: me)?|look at|inspect|tell me about|describe) {IT}|(?:how|what) (?:has|did) {IT} chang\w*(?: into)?|which opinions (?:do you have|are yours)",re.I),('personality',dict(what='look'))),
    (re.compile(rf"(?:please )?(?:restore|bring back|load|go back to) {IT}(?: from the (?:copy|backup))?",re.I),('personality_restore',{})),
    (re.compile(rf"(?:please )?reset {IT}",re.I),('personality_reset',{})),
    (re.compile(r"(?:what mood are you in|what(?:'s| is|s) your mood|what kind of mood are you in)(?: (?:today|now|right now))?",re.I),('personality',dict(what='mood'))))
def parse(text):
    """(tool, arguments), else None."""
    said = re.sub(r'^(?:(?:hey |ok(?:ay)? )?maya[,.!]? )','',str(text).strip(),flags=re.I)
    for s in (said,phrases.tidy(text)):
        if how := mode(s.strip(' .!?')):
            return 'personality_mode',dict(mode=how)
        for rule,call in RULES:
            if rule.fullmatch(s.strip(' .!?')):
                return call[0],dict(call[1])
    return None

NAMES = 'personality','personality_mode','personality_restore','personality_reset'
armory.INSIDE |= set(NAMES)                # a part of Maya herself, so no card in the Tool armory
team.HIDDEN += NAMES                       # only Robin's own sentence, never a model
_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<120 else None) or _direct(text)
agent.direct = direct
