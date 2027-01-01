"""The creators the user saved: a name that is easy to say, and the exact user name on TikTok."""
import asyncio
import json
import re
import time
from difflib import SequenceMatcher
import tiktok
from config import DATA

FILE = DATA/'tiktok_bookmarks.json'
LIMIT = 40
seen = {}            # user name -> (is live, when that was checked)

def plain(text):
    return re.sub(r'[^\w]','',str(text).lower().replace('_',''))

def sound(text):
    """How a name sounds, roughly: "Alfa" and "Alpha", "Pit Puddle" and "pitpuddel" are the same."""
    s = plain(text)
    for a,b in (('ph','f'),('ck','k'),('qu','kw'),('c','k'),('z','s'),('y','i'),('w','v')):
        s = s.replace(a,b)
    return re.sub(r'(?:le|el)$','l',re.sub(r'(.)\1+',r'\1',s))

def load():
    try:
        data = json.loads(FILE.read_text(encoding='utf-8-sig'))
        # An older version once saved the words "his name" as an account.
        return {str(k).strip().lower()[:40]:'@'+str(v).strip().lstrip('@').lower() for k,v in data.items() if str(k).strip() and re.fullmatch(r'@?[\w.]{2,24}',str(v).strip()) and str(v).strip().lower().lstrip('@') not in ('hisname','hername','thisguy','theirname')}
    except (OSError,ValueError,AttributeError):
        return {}

def store(rows):
    new = FILE.with_suffix('.new')
    new.write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf-8')
    new.replace(FILE)

def find(text,close=True):
    """The nickname that was meant, also when it was heard a little wrong."""
    rows,want = load(),plain(re.sub(r"['’]s?$",'',text.strip()))
    if not want:
        return None
    for name,user in rows.items():
        if want in (plain(name),plain(user)) or want==plain(name)+'s':
            return name
    said = sound(want)
    same = [n for n,u in rows.items() if said in (sound(n),sound(u))]
    if len(same)==1:
        return same[0]
    # The beginning is enough when only one of them begins like that: "Alfa" for alfapitpuddel
    begin = [n for n,u in rows.items() if len(said)>3 and (sound(n).startswith(said) or sound(u).startswith(said))]
    if len(begin)==1:
        return begin[0]
    if not close or len(want)<4:
        return None
    best = max(rows,key=lambda n:SequenceMatcher(None,said,sound(n)).ratio(),default=None)
    return best if best and SequenceMatcher(None,said,sound(best)).ratio()>=.8 else None

def exact(text):
    """The nickname when this is really one of the saved names, else None."""
    want = plain(text)
    return next((n for n,u in load().items() if want and want in (plain(n),plain(u))),None) or next((n for n in load() if len(want)>3 and sound(want)==sound(n)),None)

def add(user,name=''):
    rows = load()
    user = '@'+user.lstrip('@').lower()
    name = ' '.join(re.sub(r'[^\w .-]','',name or user).split()).lower()[:40]
    old = next((k for k,v in rows.items() if v==user),None)
    if old and old!=name:
        del rows[old]
    if rows.get(name,user)!=user:
        return f'You already call {rows[name]} {name}. Choose another name.'
    if len(rows)>=LIMIT and name not in rows:
        return f'You have {LIMIT} saved creators. Remove one first.'
    rows[name] = user
    store(rows)
    return f'Saved {user}'+(f' as {name}.' if plain(name)!=plain(user) else '.')

def remove(text):
    rows,name = load(),find(text)
    if not name:
        return 'I have no saved creator like that.'
    user = rows.pop(name)
    store(rows)
    return f'Removed {name}'+(f', {user}.' if plain(name)!=plain(user) else '.')

def listing(playing=''):
    now = time.time()
    return [dict(name=k,user=v[1:],live=v[1:]==playing or bool(seen.get(v[1:],(0,0))[0] and now-seen[v[1:]][1]<600)) for k,v in load().items()]

async def who_is_live():
    """(live, not reached) as nicknames. A few at a time, so TikTok does not see a flood."""
    gate = asyncio.Semaphore(4)
    rows = load()
    async def check(user):
        async with gate:
            try:
                await tiktok.check(user,limit=15)
                seen[user] = True,time.time()
            except tiktok.Limited:
                seen[user] = True,time.time()
            except (tiktok.Offline,tiktok.Missing):
                seen[user] = False,time.time()
            except tiktok.Problem:
                seen.pop(user,None)
                return None
            return seen[user][0]
    found = await asyncio.gather(*(check(u[1:]) for u in rows.values()))
    return [n for n,x in zip(rows,found) if x],[n for n,x in zip(rows,found) if x is None]

# ---- how it is asked for ----

PERSON = r"(?:creator|profile|user|channel|account|person|streamer|one|live|stream|guy|girl|dude|man|boy|woman|lady|bloke|name|username)"
THIS = rf"(?:this|that|the|him|her|them|it|his|their)(?: (?:tik ?-?tok|tick ?-?tock))?(?: {PERSON})?"
TT = r'(?:tik ?-?tok|tick ?-?tock|tic ?-?toc)'
MARKS = r"(?:(?:my |the )?(?:tik ?-?tok |tick ?-?tock )?(?:book ?-?marks?|saved creators|creators))"
CALL = r"(?:[, ]+(?:and )?(?:(?:then )?(?:name|call|save|nickname) (?:him|her|them|it|this|that|this guy|this one)(?: (?:as|to))?|as|with the (?:nick)?name|called|named|under(?: the name)?) (?P<name>.+))?"
SAVE = re.compile(rf"(?!.*\b(?:page|site|website|tab|article|song|video)\b)(?:book ?-?mark (?P<a>.+?)|(?:save|add|remember) (?P<b>this|that|the) (?:{TT} )?(?:creator|profile|streamer|channel|account)|(?:save|add|put) (?P<c>.+?) (?:to|in|into|on|as) (?:a )?{MARKS}|save (?P<e>@[\w.]+))(?: on {TT}(?: live)?)?{CALL}",re.I)
# While a live is open: "save this guy as Alpha", "name him Alpha"
NAME = re.compile(rf"(?:(?:save|add|remember) (?P<who>{THIS}) (?:as|with the name|and (?:name|call) (?:him|her|them|it)) (?P<x>.+)|(?:name|call|nickname) (?P<who2>him|her|them|this (?:guy|girl|creator|one|streamer|user|person)) (?P<y>.+))",re.I)
RENAME = re.compile(rf"(?:rename|change the name of) (?P<old>.+?) (?:to|as|into) (?P<new>.+)",re.I)
def nick(text):
    """The nickname alone: "Alpha on TikTok live" is "Alpha"."""
    s = re.sub(rf"[, ]+(?:on|in|from|to) (?:{TT}(?: live)?|{MARKS})$|[, ]+please$",'',text.strip(' .,!?"“”\''),flags=re.I)
    return s.strip(' .,!?"“”\'')[:40]
SHORT = re.compile(rf"(?:(?:can|could|will) you |please )?(?:remove|delete|forget|unsave|unbookmark|drop|get rid of|take(?=.* off))(?: (?:the|my))?(?: {TT})?(?: (?:book ?-?marks?|creator|user|name|saved creator))?(?: (?:for|of|called|named))? (?P<a>.+?)(?: (?:from|off|out of|in|on)(?: (?:the |my )?(?:{TT}(?: live)?|dock|page|list|{MARKS})| there| here)?)?(?: please)?",re.I)
DROP = re.compile(rf"(?:(?:remove|delete|forget|take) (?P<a>.+?) (?:from|out of|off) (?:my )?(?:{TT} )?(?:bookmarks|saved creators|creators)|(?:remove|delete|forget) (?:the |my )?(?:{TT} )?bookmark (?:for|of|to|called) (?P<b>.+)|unbookmark (?P<c>.+))",re.I)
LIVE = re.compile(rf"(?:who(?:'s| is| are)|is (?:anyone|anybody|someone)|which (?:of my )?(?:{TT} )?(?:creators|bookmarks|people)(?: (?:is|are))?)(?: (?:of my (?:creators|bookmarks)|i follow))? live(?: on {TT})?(?: (?:right )?now)?|(?:check|show)(?: me)? (?:my )?(?:{TT} )?(?:bookmarks|saved creators|creators)",re.I)
CHAT = re.compile(r"(?:what(?:'s| is| are| does)|tell me what|read(?: me)?|summari[sz]e|sum up|check|how(?:'s| is)) (?:the |this )?(?:people (?:saying )?in (?:the )?|they saying in (?:the )?)?(?:live |tik ?tok |live ?stream )*chat(?: (?:saying|say|talking about|about|doing|like))?(?: (?:right )?now)?",re.I)
OPEN = re.compile(r"(?:open|watch|play|show(?: me)?|put on|go to|start) (?P<a>.+?)(?:['’]s?)? (?:live ?stream|live|stream)",re.I)

BARE = re.compile(r"(?:open|watch|show(?: me)?|put on)(?: the)?(?: (?:creator|user|streamer|live from|live of|live with|bookmark|channel))? (?P<a>.+)",re.I)
ISLIVE = re.compile(r"is (?P<a>.+?) (?:live|online|streaming)(?: (?:right )?now)?",re.I)

def parse(s):
    """(tool, arguments), else None."""
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    if CHAT.fullmatch(s):
        return 'tiktok_read_chat',{}
    if LIVE.fullmatch(s):
        return 'tiktok_who_is_live',{}
    # "Remove Alex": enough when that is exactly a saved name. Anything else, such as a file, goes its usual way.
    m = SHORT.fullmatch(s)
    if m and exact(m['a']):
        return 'tiktok_remove_bookmark',dict(name=exact(m['a']))
    m = DROP.fullmatch(s)
    if m:
        what = next(v for v in m.groupdict().values() if v)
        return 'tiktok_remove_bookmark',{} if re.fullmatch(THIS,what,re.I) else dict(name=what[:60])
    if tiktok.current:
        m = NAME.fullmatch(s)
        if m and nick(m['x'] or m['y']):
            return 'tiktok_bookmark',dict(name=nick(m['x'] or m['y']))
    m = RENAME.fullmatch(s)
    if m and find(m['old'],close=False) and nick(m['new']):
        return 'tiktok_bookmark',dict(user='@'+load()[find(m['old'],close=False)][1:],name=nick(m['new']))
    m = SAVE.fullmatch(s)
    if m:
        what,name = next(v for k,v in m.groupdict().items() if k!='name' and v),nick(m['name'] or '')
        if re.fullmatch(r'(?:this|that|the) (?:page|website|site|tab|link|song)|(?:page|website)',what,re.I):
            return None
        return 'tiktok_bookmark',dict(**({} if re.fullmatch(THIS,what,re.I) else dict(user=nick(what)[:120])),**(dict(name=name[:40]) if name else {}))
    m = OPEN.fullmatch(s) or BARE.fullmatch(s) or ISLIVE.fullmatch(s)
    if m and find(m['a'],close=False):          # a saved name is enough, without the word TikTok
        return 'tiktok_stream',dict(user=m['a'])
    return None
