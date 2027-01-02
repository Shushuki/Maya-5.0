"""Who writes in chat, for Maya 3: the same person under two names, the same question from many people, and the mood of the room.

Twitch gives every person a number that never changes, a login name and the name that is shown. The old list of regulars knows names only.
Its rows stay as they are; the number is added to a row the next time that the same person is answered. Nothing in here speaks or decides.
"""
import json
import re
import time
from collections import deque

MOST = 2000                      # people that are kept in memory
_shown,_ids = {},{}              # login name: shown name, and shown name: number

def seen(user,login='',uid=''):
    """Somebody wrote, so both names and the number belong together."""
    for box,key,value in ((_shown,login.lower(),user),(_ids,user.lower(),uid)):
        if key and value:
            box.pop(key,None)    # the ones who write now are kept the longest
            box[key] = value
            while len(box)>MOST:
                del box[next(iter(box))]
def shown(login):
    """The name that is shown for a login name. A moderator's removal comes with the login name only."""
    return _shown.get(login.lower(),login)
def uid(user):
    return _ids.get(user.lower(),'')

def spot(rows,user):
    """The key of this person in the list of regulars, also a new one. rows: the list, by name."""
    name,number = user.strip().lower(),uid(user)
    if number:
        for key,row in rows.items():
            if str(row.get('uid',''))==number:
                return key       # the same person, perhaps under a new name
        if str(rows.get(name,{}).get('uid','') or number)!=number:
            return f'{name}#{number}'        # somebody else has this name now
    return name

# ---- "forget me" ----

FORGET = re.compile(r"\W*(?:!forget ?me|(?:hey |hi |ok(?:ay)? )?(?:@?maya\W+)?(?:please |pls |can you |could you |will you )*(?:forget|delete|erase|remove)(?: about)? (?:me|(?:everything|all|anything|whatever|what)(?: (?:that )?you (?:know|have|remember|noted|saved))?(?: about| of| on)? me|my (?:data|memories|info\w*))(?: (?:please|pls|now|from your memory|completely|maya))*)\W*",re.I)
def wants_out(text):
    """Only when it is clearly meant for her. "delete me" alone is a joke among viewers."""
    return bool(FORGET.fullmatch(text)) and bool(re.search(r'^\W*!|\bmaya\b|\babout me\b|\bmy (?:data|memories)\b',text,re.I))
def forget(user,sure=True):
    """Take this person out of everything that the shows wrote down. (how many, how many of the same name may be somebody else's).
    sure: the name belongs to one person only, as on Twitch. On YouTube many people can have the same name, so only rows with the number go."""
    import character
    import stage
    import stream_memory
    count,left = stream_memory.forget_person(user,uid(user),sure)
    import experience
    import play_requests
    number = uid(user)
    count += play_requests.forget(user,number)
    count += experience.forget(('tiktok',) if number.startswith('tt:') else ('twitch','cohost','youtube'),number,user)
    name,body = user.strip().lower(),stage.find('maya_vtuber')
    if body:
        rows = body._load_viewers()
        key = spot(rows,user)
        if key in rows and (sure or rows[key].get('uid')):
            del rows[key]
            body._save_viewers(rows)
            count += 1
        elif key in rows:
            left += 1
    if uid(user).startswith('tt:') and (tiktok := stage.find('maya_tiktok_host')):
        count += tiktok.forget(user,uid(user))
    if sure:
        suite,games,trainer = map(stage.find,('stream_suite','maya_games_and_highlights','maya_trainer'))
        for path,theirs in ((getattr(suite,'CHAT_MEMORIES_FILE',None),lambda r:str(r.get('user','')).lower()==name),(getattr(suite,'HIGHLIGHTS_FILE',None),lambda r:name+':' in str(r.get('note','')).lower()[:len(name)+30]),
                (getattr(trainer,'DATASET_FILE',None),lambda r:str(r.get('viewer','')).lower()==name)):
            count += _without(path,theirs)
        if games and hasattr(games,'_load_lore_arcs'):
            arcs = games._load_lore_arcs()
            kept = [a for a in arcs if str(a.get('viewer','')).lower()!=name]
            if len(kept)<len(arcs):
                games._save_lore_arcs(kept)
                count += len(arcs)-len(kept)
        if len(name)>3:
            character.forget(user)
    return count,left

def _without(path,theirs):
    """The file of rows without theirs. A row that nobody can read stays. How many went."""
    if not path or not path.exists():
        return 0
    kept,gone = [],0
    for line in path.read_text('utf-8',errors='surrogateescape').splitlines(True):
        try:
            hit = theirs(json.loads(line))
        except (ValueError,AttributeError):
            hit = False
        gone += hit
        if not hit:
            kept.append(line)
    if gone:
        new = path.with_name(path.name+'.tmp')
        new.write_text(''.join(kept),'utf-8',errors='surrogateescape')
        new.replace(path)
    return gone

def room_for(path,most=2_000_000):
    """Call it before something is added to a file that only grows. A full one is put aside as "name.old.ending", so there are never more than two."""
    try:
        if path.stat().st_size>most:
            path.replace(path.with_name(f'{path.stem}.old{path.suffix}'))
    except OSError:
        pass

# ---- the same question ----

LITTLE = frozenset("a an the is are was were be do does did can could will would you your u ur me my i we it its this that to of in on for and or so maya please pls plz hey hi hello ok lol just really what whats what's how who why when where which".split())
ASKS = re.compile(r"\?|^\W*(?:(?:hey|hi|maya|ok|so)\W+)*(?:what|how|who|why|when|where|which|can|could|do|does|did|are|is|will|would|have)\b",re.I)
WHICH = re.compile(r"\b(?:what|how|who|why|when|where|which)\b",re.I)
def words(text):
    return [w for w in re.sub(r"[^\w' ]",' ',text.lower()).split() if w not in LITTLE]
def same(one,two):
    """Do both ask the same, or write the very same text?"""
    a,b = re.sub(r'\W+',' ',one.lower()).split(),re.sub(r'\W+',' ',two.lower()).split()
    if a==b:
        return bool(a)
    if not (ASKS.search(one) and ASKS.search(two)) or {w.lower() for w in WHICH.findall(one)}!={w.lower() for w in WHICH.findall(two)} or ('not' in a)!=('not' in b):
        return False
    a,b = set(words(one)),set(words(two))
    return bool(a and b) and len(a&b)/len(a|b)>=.7

# ---- the mood of the room ----

KINDS = dict(laugh=re.compile(r"^(?:lo+l+|lmf?ao+|rofl|(?:ha){2,}h?|(?:he){2,}|x+d+|\w*(?:kekw?|lul\w*|laugh|joy)|omegalul|icant)$",re.I),
    cheer=re.compile(r"^(?:w+|gg+|ez|hype\w*|\w*(?:pog\w*|hype|clap)|letsgo+|lets|go+|yay|nice|first)$",re.I),
    sad=re.compile(r"^(?:f|sadge|\w*(?:thump|sad|cry\w*|pepehands)|rip|l)$",re.I))
MARKS = dict(laugh='\U0001F602\U0001F923\U0001F606\U0001F639\U0001F480',cheer='\U0001F525\U0001F389\U0001F44F\U0001F64C\U0001F973❤',sad='\U0001F622\U0001F62D\U0001F494')
def noise(text,emotes=False):
    """'laugh', 'cheer', 'sad' or 'some' for a message that has no words to answer, or ''. emotes: Twitch says that it is nothing but emotes."""
    parts = re.findall(r"[\w']+",text)
    found = [k for p in parts for k,want in KINDS.items() if want.match(p)]
    if parts and len(found)==len(parts):
        return max(set(found),key=found.count)
    if emotes or not parts:
        marks = [k for k,chars in MARKS.items() if any(c in text for c in chars)]
        return found[0] if found else marks[0] if marks else 'some'
    return ''

SAYS = dict(laugh='laughing',cheer='cheering',sad='sending sad signs, mostly as a joke')
class Room:
    """What many people do at once, without a word to answer."""
    WITHIN,PEOPLE,AGAIN = 15,4,150            # seconds, different people, seconds until she may mention it again
    def __init__(self):
        self.rows,self.last,self.counted = deque(maxlen=200),-1e9,0
    def heard(self,user,kind,now=None):
        """Count it. The kind, when it is worth one remark of hers, or ''."""
        now = time.monotonic() if now is None else now
        self.rows.append((now,user.lower(),kind))
        self.counted += 1
        if kind not in SAYS or now-self.last<self.AGAIN or len({u for at,u,k in self.rows if k==kind and now-at<self.WITHIN})<self.PEOPLE:
            return ''
        self.last = now
        return kind
