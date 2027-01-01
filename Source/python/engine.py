"""Which Maya is on: Classic, as she was, or 3, the one that holds a conversation. One stored choice, and it counts from her next line on.

Both read the same chat and use the same brain, voice, checks and memories. Only how she decides and talks is different, and every
place where that differs asks three(). So there are never two of them at once.
"""
import re
import activity

TALKS = 'In a show I talk along by myself.'
DEFAULT = True                   # is 3 on when the user never chose? In the practice shows of 30 December it was clearly better with both brains
NAMES = {False:'Maya Classic',True:'Maya 3'}
changed = 0                      # goes up with every switch, so a line that was prepared before it is thrown away
_three = None

def three():
    global _three
    if _three is None:
        try:
            _three = activity.preferences().get('maya_3',DEFAULT)
        except Exception:
            _three = DEFAULT
    return _three

def use(new):
    """Switch, and remember it for the next start. Returns what she says."""
    global _three,changed
    same = three()==bool(new)
    _three = bool(new)
    activity.save('maya_3',_three)
    if same:
        return f'I am {NAMES[_three]} already.'
    changed += 1
    activity.event('engine',NAMES[_three])
    return 'Maya 3 is on. '+TALKS if _three else 'Maya Classic is on. From my next line I am as I was before.'

def tell():
    return f'I am {NAMES[three()]} right now. Say: switch to {NAMES[not three()]}, for the other one.'

_THREE = r"(?:3(?:[. ](?:0|o|oh|zero))?|three(?: point (?:oh|o|zero))?|free|tree)"
_CLASSIC = r"(?:classic(?:al)?|the old(?: one)?|old)"
_GO = r"(?:(?:please|now|and|ok(?:ay)?|hey|can you|could you|will you)[, ]+)*(?:switch|change|go|turn|set)(?: it| yourself| her)?(?: back| over)?(?: to| into)?|(?:(?:please|now)[, ]+)*(?:use|activate|start using|be|become|bring back|load)"
CLASSIC = re.compile(rf"(?:{_GO}) (?:the )?(?:(?:maya|my) {_CLASSIC}|classic(?: maya| mode)?|(?:the )?old maya)(?: please| now| again)*",re.I)
THREE = re.compile(rf"(?:{_GO}) (?:the )?(?:new )?(?:maya|my a|mya) (?:version |number )?{_THREE}(?: please| now| again)*",re.I)
ASK = re.compile(r"(?:which|what)(?: version(?: of)?| kind of)? maya (?:are you|is (?:on|this|running|active)|am i talking to)(?: right now| now)?|(?:what|which) version are you|are you (?:maya )?(?:classic|3|three|maya 3|maya three)(?: right now| now)?",re.I)
def parse(text):
    """'classic', 'three', 'ask' or ''. text without "Hey Maya"."""
    s = ' '.join(str(text or '').split()).strip(' .!?,')
    return 'classic' if CLASSIC.fullmatch(s) else 'three' if THREE.fullmatch(s) else 'ask' if ASK.fullmatch(s) else ''
