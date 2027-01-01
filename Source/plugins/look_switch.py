"""Swap between the looks of the page: the Star map and the older Noctilux. "Switch to the old look", "switch to the star map", or Display on the page.

Each look is a folder in interface/hud/looks with its own index.html, style.css and hud.js. The look in use is copied to interface/hud, and its
index.html says which one it is: <meta name="look" content="star">. What was changed in the look in use is kept in its folder before a swap."""
import os
import re
import agent
import armory
import phrases
import presence
import registry
import visual
from config import INTERFACE
from registry import choice,jarvis_tool,schema

HUD = INTERFACE/'hud'
FILES = ('style.css','hud.js','index.html')        # index.html last: it names the look, so a swap that stops halfway is still seen as the old one
NAMES = dict(star='the star map',noctilux='the old look')
MARK = re.compile(r'<meta name="look" content="(\w+)">')
GO = r'(?:(?:please )?(?:switch|change|go|swap|return)(?: me)?(?: back)? to|(?:please )?(?:use|show(?: me)?|activate|load|bring back|give me(?: back)?|i want)) '
OLD = re.compile(GO+r'(?:the |my |your )?(?:(?:old|older|previous|noctilux|violet|purple) (?:look|design|screen|interface|layout)|noctilux)',re.I)
NEW = re.compile(GO+r'(?:the |my |your )?(?:(?:new|newer|star ?map|planets?) (?:look|design|screen|interface|layout)|star ?map)',re.I)
SWAP = re.compile(r'(?:please )?(?:swap|switch|change) (?:the |your |my )?looks?',re.I)

def current():
    """star, noctilux, or None when these files are not one of ours, such as right after an update."""
    try:
        found = MARK.search((HUD/'index.html').read_text('utf-8')[:3000])
    except OSError:
        return None
    return found[1] if found and found[1] in NAMES else None

def put(source,target):
    for name in FILES:
        data = (source/name).read_bytes()
        if (target/name).is_file() and (target/name).read_bytes()==data:
            continue
        part = target/(name+'.part')
        part.write_bytes(data)
        os.replace(part,target/name)

def swap(look):
    """What went wrong, else None."""
    now,store = current(),HUD/'looks'
    if not now:
        return 'The page has files that I do not know, probably from an update. I changed nothing.'
    if not all((store/look/name).is_file() for name in FILES) or f'content="{look}"' not in (store/look/'index.html').read_text('utf-8')[:3000]:
        return 'The files of that look are not complete. I changed nothing.'
    (store/now).mkdir(exist_ok=True)
    put(HUD,store/now)
    try:
        put(store/look,HUD)
    except OSError:
        put(store/now,HUD)
        raise

def parse(text):
    s = phrases.tidy(text)
    if OLD.fullmatch(s):
        return 'hud_look',dict(look='noctilux')
    if NEW.fullmatch(s):
        return 'hud_look',dict(look='star')
    if SWAP.fullmatch(s):
        return 'hud_look',dict(look='other')
    return None

armory.INSIDE |= {'hud_look'}
registry.PC_ONLY.update(('hud_look',))
_direct = agent.direct
def direct(text):
    return (None if registry.away() else parse(text)) or _direct(text)
agent.direct = direct

@jarvis_tool('hud_look','Swap the whole look of the page: star is the star map with planets, noctilux is the older violet look, other is the one not in use.',schema(['look'],look=choice('star','noctilux','other')),'low')
async def hud_look(look):
    now = current()
    if look=='other':
        look = 'star' if now=='noctilux' else 'noctilux'
    if look==now:
        return f'You already have {NAMES[look]}.'
    if presence.timing():
        return 'The health timer is running, and the page has to load again for this. Ask me again when the timer has stopped.'
    try:
        wrong = swap(look)
    except OSError:
        return 'I could not write the files of the page. Your look stays as it was.'
    if wrong:
        return wrong
    if emit := visual.out.get():
        await emit('mode',dict(mode='look',on=True))          # the page loads itself again as soon as I have finished talking
    return f'Here comes {NAMES[look]}.'
