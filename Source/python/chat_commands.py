"""The commands that viewers may type: !maya, !hello, !joke, !story, !question, !lore, !uptime, !commands. !vote and !forgetme are handled where they always were.

A command only turns into an ordinary wish for Maya, which waits in the same line and goes through the same checks as every message. It can start nothing on the PC,
and nothing is written into the chat. An unknown command belongs to somebody else's bot and is ignored.
"""
import re
import time

WISH = dict(hello='hi maya!',joke='maya, tell us a joke',story='maya, tell us a very short story',question='maya, ask us a question',lore='maya, tell us something about yourself that you made up')
WAIT = dict(maya=8,hello=30,joke=45,story=150,question=60,lore=90,uptime=120,commands=240)         # seconds for the whole chat
EACH = 40                        # and for one person, whatever they type
LIST = 'You can type !maya and your question, !hello, !joke, !story, !question, !lore, !uptime, !vote and !forgetme.'
began = None                     # when the show began: only then is there an uptime
_all,_who = {},{}

def begin():
    global began
    began = time.monotonic()
    _all.clear()
    _who.clear()
def end():
    global began
    began = None

def uptime():
    if began is None:
        return ''
    minutes = int((time.monotonic()-began)/60)
    hours,left = divmod(minutes,60)
    said = ' and '.join(p for p in (f'{hours} hour{"s"*(hours!=1)}' if hours else '',f'{left} minute{"s"*(left!=1)}' if left or not hours else '') if p)
    return f'My show has been running for {said}.' if minutes else 'My show has only just begun.'

def turn(event):
    """(the event for her, a fixed answer), or (None, '') when nothing is to be done. An ordinary message comes back as it is."""
    m = re.match(r'!([a-z]+)\b\s*(.*)',event.text,re.I|re.S)
    if event.kind!='chat' or not m:
        return event,''
    word,rest = m[1].lower(),m[2].strip()
    word = dict(ask='maya',hi='hello',help='commands').get(word,word)
    if word not in WAIT:
        return event,''
    now,who = time.monotonic(),event.uid or event.user.casefold()
    if not event.owner and (now-_all.get(word,-1e9)<WAIT[word] or now-_who.get(who,-1e9)<(EACH if word!='maya' else 15)):
        return None,''
    if word=='maya' and len(rest)<2:
        rest = 'hi!'
    _all[word] = _who[who] = now
    for old in [k for k,at in _who.items() if now-at>600]:
        del _who[old]
    if word=='uptime':
        return None,uptime()
    if word=='commands':
        return None,LIST
    event.text = ('maya, '+rest if not re.match(r'\W*maya\b',rest,re.I) else rest) if word=='maya' else WISH[word]
    return event,''
