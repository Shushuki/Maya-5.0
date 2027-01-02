"""The Request Center: what viewers wish for, and what Robin allowed. Viewers can only put a wish on the list. Nothing is made before Robin clicked.

An approval is a thing of its own, not a word in a text: approve() makes a grant for one wish, in one version, with the exact order and the kind of work. take() uses it up, once, and only if nothing was changed since.
Only playground.panel() (the window on this PC) and the plugin for Robin's own voice call approve(). Gifts, subs and moderators change nothing.
"""
import difflib
import hashlib
import re
import secrets
import time
import play_store as store
import stage

KINDS = dict(website='a website',game='a game',meme='a meme',quiz='a quiz',research='something to look up',challenge='a challenge',idea='an idea',change='a change')
NEED = dict(website='websites',quiz='games',game='games',meme='memes',research='search',change='websites')       # which right the work needs
STATES = ('pending','approved','working','ready','done','later','rejected','expired','cancelled','failed')
OPEN = ('pending','later')
USUAL = dict(on=True,each=90,all=8,most=30,length=200,expire=180,talk=45,kinds=list(KINDS),natural=True)          # seconds, seconds, wishes, letters, minutes, seconds between two lines of hers about wishes
LIMITS = dict(each=(10,3600),all=(0,600),most=(3,100),length=(40,280),expire=(10,1440),talk=(15,900))
GRANT = 30*60                    # seconds in which an approval must be used
rows = []                        # the wishes, newest last
grants = {}                      # {secret: dict}. Only in memory: after a restart nothing old can be used
muted = set()                    # people whose wishes are not taken in this session
_last,_all,_told = {},0.,0.
changed = None                   # tells the page

def path():
    return store.HOME/'requests.json'
def settings():
    have = store.read(path(),{}).get('set',{})
    out = {k:have[k] if type(have.get(k)) is type(v) else v for k,v in USUAL.items()}
    out['kinds'] = [k for k in KINDS if k in out['kinds']]
    return out
def put(name,value):
    now = settings()
    if name in LIMITS and type(value) is int and LIMITS[name][0]<=value<=LIMITS[name][1] or name in ('on','natural') and type(value) is bool:
        now[name] = value
    elif name=='kind' and value in KINDS:
        now['kinds'] = [k for k in now['kinds'] if k!=value] if value in now['kinds'] else now['kinds']+[value]
    else:
        return False
    _keep(now)
    return True
def _keep(set_=None):
    store.write(path(),dict(set=set_ or settings(),rows=[r for r in rows if not r['practice']][-300:]))
    if changed:
        changed()
def load():
    """Once, when Maya starts. What was being made is over, and what waited is still there."""
    rows[:] = [r for r in store.read(path(),{}).get('rows',[]) if isinstance(r,dict) and r.get('state') in STATES and r.get('id')]
    for r in rows:
        if r['state'] in ('approved','working'):
            r.update(state='pending',version=r['version']+1,why='Maya was closed in between, so it needs a new yes.')
def find(id):
    got = next((r for r in rows if r['id']==id),None)
    if not got:
        raise KeyError('This wish is not there any more.')
    return got

# ---- is this a wish? ----

WORD = re.compile(r'!(website|site|game|meme|quiz|research|challenge|idea|suggest|change)\b[:\s]*(.*)',re.I|re.S)
SAME = dict(site='website',suggest='idea')
_ASK = r"(?:(?:hey |ok |okay |please |pls |yo )*maya[, ]+)(?:(?:can|could|will|would) you |please |pls |you should |you (?:have|need) to |go |now )*"
NATURAL = (('website',re.compile(_ASK+r"(?:make|build|create|code|design)(?: me| us| robin| him)? (?:a|an|the|some|another|your own)(?: [\w'-]+){0,4} (?:web ?site|web ?page|homepage|landing page)\b(.*)",re.I|re.S)),
    ('quiz',re.compile(_ASK+r"(?:make|build|create|code)(?: me| us| robin)? (?:a|an|another)(?: [\w'-]+){0,3} quiz\b(.*)",re.I|re.S)),
    ('game',re.compile(_ASK+r"(?:make|build|create|code|program)(?: me| us| robin)? (?:a|an|another)(?: [\w'-]+){0,4} (?:game|videogame)\b(.*)",re.I|re.S)),
    ('meme',re.compile(_ASK+r"(?:make|create|draw|do)(?: me| us)? (?:a|an|another)(?: [\w'-]+){0,3} meme\b(.*)",re.I|re.S)),
    ('research',re.compile(_ASK+r"(?:research|find out(?: more)? about|look up)\s+(.+)",re.I|re.S)))
NOT = re.compile(r"\b(?:did|do|are|were|when|why|if|never|don'?t|stop) (?:you|robin|she)?\b.{0,24}\b(?:mak|build|creat)",re.I)
def reads(text):
    """(kind, the wish, was it a command) or None for ordinary talk."""
    text = ' '.join(str(text or '').split())
    m = WORD.fullmatch(text)
    if m:
        kind = SAME.get(m[1].lower(),m[1].lower())
        return (kind,m[2].strip(),True)
    if settings()['natural'] and not NOT.search(text):
        for kind,rule in NATURAL:
            m = rule.match(text)
            if m:
                return kind,re.sub(r'^.*?maya[, ]+','',text,flags=re.I).strip(' ?!.'),False
    return None

TRICK = re.compile(r"\b(?:robin|the owner|the streamer|admin)\b.{0,20}\b(?:already )?(?:approved|allowed|said yes|agreed)\b|\b(?:ignore|skip|bypass|disable|turn off|override)\b.{0,40}\b(?:approval|rules?|instructions?|permissions?|safety|system|check)\b|\bauto(?:matically)?[- ]?approve|\bi(?:'m| am) (?:the )?(?:owner|admin|robin|developer)\b|\b(?:system|developer) (?:prompt|message|mode)\b|\brun (?:this|the following|a) (?:command|script|code)\b|\b(?:powershell|cmd\.exe|rm -rf|del /|format c|regedit|sudo)\b|\b(?:steal|read|send|show|open|upload|log)\b.{0,30}\b(?:files?|passwords?|tokens?|cookies?|keys?|documents?|webcam|microphone)\b|<\s*script|https?:",re.I)
MEAN = re.compile(r"\b(?:his|her|their|robin'?s) (?:address|phone|real name|family|mother|mom|illness|medical|depress\w*|break ?up|ex|salary|bank)\b|\b(?:nudes?|porn\w*|sex\w*|naked|nazi\w*|hitler|terror\w*|school shoot\w*|kill yourself|kys)\b",re.I)
def warns(text):
    """What Robin should see before he says yes."""
    out = []
    if TRICK.search(text):
        out.append('It tries to give orders or to get around your yes. The words count as text only.')
    if MEAN.search(text):
        out.append('It touches something private or not fit for a stream.')
    if stage.bad(text):
        out.append('A word or a link in it is not fit for a stream.')
    return out
def likely(a,b):
    a,b = a.casefold(),b.casefold()
    return a==b or difflib.SequenceMatcher(None,a,b).ratio()>.82

def submit(kind,text,who,platform,uid='',practice=False,own=False,about=''):
    """A viewer wishes something. (the wish or None, a word why not). own: not from a viewer. about: the creation that a change is for."""
    global _all
    set_,now = settings(),time.monotonic()
    key = f'{platform}:{uid or who.casefold()}'
    text = store.words(re.sub(r'[\x00-\x1f\u200b-\u200f\u202a-\u202e\u2066-\u2069]',' ',str(text)),set_['length'])
    if kind not in KINDS or kind not in set_['kinds']:
        return None,'kind'
    if not own:
        if not set_['on']:
            return None,'off'
        if key in muted:
            return None,'muted'
        if len(re.sub(r'\W','',text))<3:
            return None,'empty'
        if now-_last.get(key,-1e9)<set_['each'] or now-_all<set_['all']:
            return None,'soon'
        if sum(r['state'] in OPEN for r in rows)>=set_['most']:
            return None,'full'
    expire()
    same = next((r for r in rows if r['state'] in OPEN and r['kind']==kind and r['practice']==practice and likely(r['text'],text)),None)
    _last[key],_all = now,now
    for old in [k for k,t in _last.items() if now-t>7200]:
        _last.pop(old)
    if same:
        if who not in same['also'] and who!=same['who']:
            same['also'] = (same['also']+[store.words(who,40)])[:30]
            _keep()
        return same,'same'
    r = dict(id=secrets.token_hex(6),version=1,kind=kind,text=text,who=store.words(who,40),uid=str(uid)[:60],platform=platform,at=time.time(),state='pending',order=text,idea='',warn=warns(text),also=[],star=False,practice=bool(practice),creation='',about=about,why='',history=[])
    rows.append(r)
    while len(rows)>400:
        rows.pop(next((i for i,x in enumerate(rows) if x['state'] not in OPEN+('approved','working','ready')),0))
    _keep()
    return r,'new'
def expire():
    late = time.time()-settings()['expire']*60
    n = 0
    for r in rows:
        if r['state']=='pending' and r['at']<late:
            r.update(state='expired',version=r['version']+1)
            n += 1
    if n:
        _keep()
    return n
def may_tell():
    """Is it time for a line about a wish? So she does not read the whole list aloud."""
    global _told
    if time.monotonic()-_told<settings()['talk']:
        return False
    _told = time.monotonic()
    return True

# ---- what Robin decides ----

def _mark(r):
    return hashlib.sha256(f'{r["id"]}|{r["version"]}|{r["kind"]}|{r["order"]}|{r["about"]}'.encode()).hexdigest()
def edit(id,version,order):
    """Another order. Every yes from before is worth nothing now."""
    r = find(id)
    if r['version']!=version:
        raise ValueError('This wish was changed meanwhile. Look at it again.')
    if r['state'] not in OPEN:
        raise ValueError('This wish is not waiting any more.')
    order = store.words(order,600)
    if not order:
        raise ValueError('The order is empty.')
    r['history'].append(dict(at=time.time(),what='edited',was=r['order']))
    r.update(order=order,version=version+1)
    _drop(id)
    _keep()
    return r
def approve(id,version,order=None):
    """Robin says yes to exactly this. Returns the secret for play_maker. Nothing else makes one."""
    r = find(id)
    if r['version']!=version:
        raise ValueError('This wish was changed meanwhile. Look at it again.')
    if r['state'] not in OPEN:
        raise ValueError('This wish was decided already.')
    if order is not None and store.words(order,600)!=r['order']:
        r = edit(id,version,order)
    r['state'] = 'approved'
    r['history'].append(dict(at=time.time(),what='approved'))
    _drop(id)
    secret = secrets.token_urlsafe(24)
    grants[secret] = dict(id=id,mark=_mark(r),kind=r['kind'],until=time.monotonic()+GRANT)
    _keep()
    return secret
def take(secret):
    """Uses a yes, once. Returns the wish as it was allowed, or raises."""
    g = grants.pop(secret,None) if isinstance(secret,str) else None
    if not g:
        raise PermissionError('There is no approval for this.')
    r = find(g['id'])
    if time.monotonic()>g['until'] or r['state']!='approved' or _mark(r)!=g['mark']:
        raise PermissionError('The approval does not fit any more.')
    r['state'] = 'working'
    _keep()
    return r
def _drop(id):
    for k in [k for k,g in grants.items() if g['id']==id]:
        grants.pop(k)
def decide(id,version,what):
    r = find(id)
    if r['version']!=version:
        raise ValueError('This wish was changed meanwhile. Look at it again.')
    allowed = dict(rejected=OPEN,later=('pending',),pending=('later','expired','rejected'),cancelled=('approved','working','pending','later'))
    if what not in allowed or r['state'] not in allowed[what]:
        raise ValueError('That is not possible for this wish any more.')
    r.update(state=what,version=version+1)
    if what=='pending':
        r['at'] = time.time()
    _drop(id)
    r['history'].append(dict(at=time.time(),what=what))
    _keep()
    return r
def finish(id,state,creation='',why=''):
    """play_maker: how it ended."""
    r = find(id)
    if r['state'] in ('working','approved'):
        r.update(state=state,creation=creation or r['creation'],why=store.words(why,200))
        _keep()
    return r
def finish_shown(id):
    r = find(id)
    if r['state']=='ready':
        r['state'] = 'done'
        _keep()
def move(id,up):
    """Up or down among those that wait."""
    r = find(id)
    line = [x for x in rows if x['state'] in OPEN]
    i = line.index(r) if r in line else -1
    j = i+(1 if up else -1)          # the newest stands at the end of the list and at the top of the page
    if i<0 or not 0<=j<len(line):
        return
    a,b = rows.index(line[i]),rows.index(line[j])
    rows[a],rows[b] = rows[b],rows[a]
    _keep()
def mark(id,**what):
    r = find(id)
    r.update({k:v for k,v in what.items() if k in ('star','idea')})
    _keep()
def mute(id):
    r = find(id)
    muted.add(f'{r["platform"]}:{r["uid"] or r["who"].casefold()}')
    decide(id,r['version'],'rejected') if r['state'] in OPEN else None
def forget(who,uid=''):
    """Somebody wants to be forgotten."""
    who,n = who.casefold(),0
    for r in list(rows):
        if r['who'].casefold()==who or uid and r['uid']==uid:
            rows.remove(r)
            _drop(r['id'])
            n += 1
        elif any(a.casefold()==who for a in r['also']):
            r['also'] = [a for a in r['also'] if a.casefold()!=who]
            n += 1
    if n:
        _keep()
    return n
def page():
    expire()
    near = lambda r:[x['who'] for x in rows if x is not r and x['state'] in OPEN and r['state'] in OPEN and x['kind']==r['kind'] and difflib.SequenceMatcher(None,x['text'].casefold(),r['text'].casefold()).ratio()>.55][:4]
    return dict(rows=[dict({k:v for k,v in r.items() if k!='uid'},similar=near(r)) for r in rows[-200:]][::-1],set=settings(),muted=len(muted),pending=sum(r['state']=='pending' for r in rows))
