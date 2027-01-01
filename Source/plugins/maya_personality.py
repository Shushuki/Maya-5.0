"""Her character in Robin's hands: look at it, keep a copy, go back to a copy, or begin again. The core of her character always stays. The work is done in Brain/character.py."""
import re
import agent
import armory
import phrases
import stage
import team
import Brain
from Brain import character,mood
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
        for rule,call in RULES:
            if rule.fullmatch(s.strip(' .!?')):
                return call[0],dict(call[1])
    return None

NAMES = 'personality','personality_restore','personality_reset'
armory.INSIDE |= set(NAMES)                # a part of Maya herself, so no card in the Tool armory
team.HIDDEN += NAMES                       # only Robin's own sentence, never a model
_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<120 else None) or _direct(text)
agent.direct = direct
