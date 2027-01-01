"""Who is on Maya's TikTok live: what they gave, when they were here, how active they are, and the title they earned.

Only what is public on the live itself: the name, gifts, and counters. No message is ever written down here.
It decides nothing and says nothing. plugins/maya_tiktok_host.py asks it, and director.py speaks.
The simulator has a People of its own without a file, so a test never reaches the real list.
"""
import json
import os
import re
import tempfile
import time
from pathlib import Path

DAY = 86400
MOST = 5000                      # people in the file. Who gave something is kept the longest
GIFTS = 30                       # the last gifts of one person
SPACING = 20                     # seconds between two messages that count, so nobody earns a title with spam
# (points, title). Points: 1 for a message, 2 for a follow, 3 for a share or another day, and a gift by its size
LADDER = ((15,'Friendly Face'),(40,'Regular'),(90,'Chat Captain'),(180,'Right Hand'),(350,'Living Legend'))
GIVERS = ((5,'Kind Soul'),(20,'Treasure Keeper'),(60,'Royal Guest'))            # by the number of times they gave something

def atomic(path,text):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(name,path)
    finally:
        Path(name).unlink(missing_ok=True)

def many(gift,n):
    """'a Rose', '5 Roses', 'a gift'."""
    gift = gift or 'gift'
    if n==1:
        return ('an ' if gift[0].lower() in 'aeiou' else 'a ')+gift
    if re.search(r'(?:s|x|z|ch|sh)$',gift,re.I):
        return f'{n} {gift}' if gift.lower().endswith('s') else f'{n} {gift}es'
    return f'{n} {gift[:-1]}ies' if re.search(r'[^aeiou]y$',gift,re.I) else f'{n} {gift}s'

def ago(then,now):
    """In words, because a date sounds like a file."""
    days = int((now+DAY/2)//DAY)-int((then+DAY/2)//DAY) if now-then<DAY*2 else int((now-then)//DAY)
    if now-then<6*3600:
        return 'earlier today'
    if days<=1:
        return 'yesterday'
    return f'{days} days ago' if days<14 else f'{days//7} weeks ago' if days<60 else 'months ago'

class People:
    def __init__(self,path=None,clock=time.time):
        self.path,self.clock = Path(path) if path else None,clock
        self.rows,self.dirty,self.broken = {},False,''
        self.began = clock()             # of this show
        self.counted,self.keys,self.greeted = {},{},set()
        self.live = 0                    # the number of this live, for "three lives in a row"
        if self.path:
            self._read()
    # ---- the file ----
    def _read(self):
        try:
            data = json.loads(self.path.read_text('utf-8'))
            if data.get('version')!=2 or not isinstance(data.get('viewers'),dict):
                raise ValueError('version')
            self.rows = data['viewers']
        except FileNotFoundError:
            pass
        except (ValueError,OSError) as exc:
            # A damaged file is put aside and never overwritten
            self.broken = type(exc).__name__
            try:
                self.path.replace(self.path.with_name(f'{self.path.stem}.damaged-{int(self.clock())}{self.path.suffix}'))
            except OSError:
                self.path = None
    def adopt(self,old):
        """Take over the gifts that the first direct listener wrote down. Once, and only into an empty list."""
        if self.rows or not old or not Path(old).is_file():
            return 0
        try:
            viewers = json.loads(Path(old).read_text('utf-8'))['viewers']
            for key,row in viewers.items():
                for g in row.get('history',[]):
                    self._row(key,row.get('username',''),row.get('username',''),g['time'])
                    self._give(self.rows[key],str(g['gift']),int(g['count']),0,g['time'],g['key'])
        except (ValueError,KeyError,TypeError,OSError):
            self.rows = {}
            return 0
        self.dirty = bool(self.rows)
        return len(self.rows)
    def save(self):
        if not self.dirty or not self.path:
            return
        if len(self.rows)>MOST:
            keep = sorted(self.rows.items(),key=lambda r:(r[1]['given']>0 or bool(r[1].get('own')),r[1]['last']),reverse=True)[:MOST]
            self.rows = dict(keep)
        atomic(self.path,json.dumps(dict(version=2,viewers=self.rows),ensure_ascii=False))
        self.dirty = False
    # ---- one person ----
    @staticmethod
    def key(uid,handle):
        """The number of the account. It stays when somebody takes another name."""
        return 'id:'+str(uid) if uid else 'handle:'+str(handle).casefold()
    def _row(self,key,handle,name,now):
        row = self.rows.get(key)
        if not row:
            row = self.rows[key] = dict(name=name,handle=handle,first=now,last=now,day=self._day(now),days=1,messages=0,points=0,given=0,coins=0,gifts=[],title='',own='')
        row['name'],row['handle'] = name or row['name'],handle or row['handle']
        return row
    @staticmethod
    def _day(now):
        return time.strftime('%Y-%m-%d',time.localtime(now))
    def here(self,uid,handle,name):
        """This person did something now. The row, and when they were here before this show (0 when never)."""
        now,key = self.clock(),self.key(uid,handle)
        old = self.rows.get(key)
        before = old['last'] if old and old['last']<self.began else 0
        row = self._row(key,handle,name,now)
        if key not in self.counted:          # the first time in this show
            self.counted[key] = dict(before=before,at=-1e9)
            if row['day']!=self._day(now):
                row['day'],row['days'] = self._day(now),row['days']+1
                row['points'] += 3
            if self.live and row.get('live')!=self.live:
                row['streak'] = row.get('streak',0)+1 if row.get('live')==self.live-1 else 1
                row['live'] = self.live
        row['last'] = now
        self.dirty = True
        return row,self.counted[key]['before']
    def wrote(self,row):
        count,now = self.counted[self.key_of(row)],self.clock()
        row['messages'] += 1
        if now-count['at']>=SPACING:
            count['at'] = now
            row['points'] += 1
        self.dirty = True
    def did(self,row,what):
        """A follow or a share."""
        row['points'] += dict(follow=2,share=3,subscribe=10).get(what,0)
        self.dirty = True
    def key_of(self,row):
        return next(k for k,r in self.rows.items() if r is row)
    def _give(self,row,gift,n,coins,now,key):
        row['gifts'] = [*row['gifts'],dict(g=gift,n=n,c=coins,t=now,k=key)][-GIFTS:]
        row['given'] += 1
        row['coins'] += coins*n
        row['points'] += 5+min(60,coins*n//20)
    def gave(self,row,gift,n,coins,key):
        """A gift that is complete. None when it was counted before, after a reconnect. Else what is known: first, again, prev, when, times."""
        now = self.clock()
        if key and (key in self.keys or any(g['k']==key for g in row['gifts'])):
            return None
        if len(self.keys)>4000:
            self.keys = dict(list(self.keys.items())[2000:])
        self.keys[key] = now
        prev = row['gifts'][-1] if row['gifts'] else None
        times = row['given']
        self._give(row,gift,n,coins,now,key)
        self.dirty = True
        return dict(name=row['name'],gift=gift,n=n,coins=coins*n,first=not prev,again=bool(prev and prev['t']>=self.began),prev=many(prev['g'],prev['n']) if prev else '',same=bool(prev and prev['g']==gift),
            when=ago(prev['t'],now) if prev else '',times=times+1)
    def told(self,row):
        """Everything that this person gave, from the list and never from the brain."""
        sums = {}
        for g in row['gifts']:
            sums[g['g']] = sums.get(g['g'],0)+g['n']
        if not sums:
            return ''
        parts = [many(k,n) for k,n in sorted(sums.items(),key=lambda r:-r[1])]
        more = len(parts)-5
        parts = parts[:5]+([f'{more} other kinds' if more>1 else 'one other kind'] if more>0 else [])
        return ', '.join(parts[:-1])+(' and ' if len(parts)>1 else '')+parts[-1]
    # ---- titles ----
    def title(self,row):
        return row.get('own') or row.get('title') or ''
    def promote(self,row):
        """The new title when they just earned one, else ''. One that Robin gave stays."""
        if row.get('own'):
            return ''
        names = [t for n,t in LADDER if row['points']>=n]
        giver = [t for n,t in GIVERS if row['given']>=n]
        best = (names or [''])[-1]
        rank = {t:i for i,t in enumerate([t for pair in zip(LADDER,(*GIVERS,('',''),('',''))) for _,t in pair if t])}
        new = max([t for t in (best,(giver or [''])[-1]) if t],key=rank.get,default='')
        if not new or rank[new]<=rank.get(row['title'],-1):
            return ''
        row['title'] = new
        self.dirty = True
        return new
    def find(self,name):
        """Somebody by the name that Robin says. The one who was here last, when there are two."""
        want = re.sub(r'[\W_]+','',str(name)).casefold()
        found = [r for r in self.rows.values() if want and want in (re.sub(r'[\W_]+','',r['name']).casefold(),re.sub(r'[\W_]+','',r['handle']).casefold())]
        return max(found,key=lambda r:r['last'],default=None)
    def forget(self,user,uid=''):
        """"!forgetme". How many rows went."""
        uid = str(uid).removeprefix('tt:')
        low = str(user).casefold()
        gone = [k for k,r in self.rows.items() if (k=='id:'+uid if uid else low in (r['name'].casefold(),r['handle'].casefold()))]
        for k in gone:
            del self.rows[k]
            self.counted.pop(k,None)
        self.dirty = self.dirty or bool(gone)
        return len(gone)
    def top(self,count=5):
        """Who gave the most in this show, by name, for the screen."""
        rows = [(sum(max(1,g['c'])*g['n'] for g in r['gifts'] if g['t']>=self.began),r['name']) for r in self.rows.values() if r['last']>=self.began]
        return [name for total,name in sorted(rows,reverse=True)[:count] if total]
    def given(self):
        """(name, what they gave in this show), the biggest first, for the recap."""
        out = []
        for r in self.rows.values():
            mine = {}
            for g in r['gifts']:
                if g['t']>=self.began:
                    mine[g['g']] = mine.get(g['g'],0)+g['n']
            if mine:
                out.append((sum(max(1,g['c'])*g['n'] for g in r['gifts'] if g['t']>=self.began),r['name'],', '.join(many(g,n) for g,n in mine.items())))
        return [(name,what) for _,name,what in sorted(out,reverse=True)[:25]]
    def jump(self,seconds):
        """Only for the simulator: as if the show ended and this much time went by."""
        if self.path:
            raise RuntimeError('never with the real list')
        for r in self.rows.values():
            r['first'] -= seconds
            r['last'] -= seconds
            r['day'] = self._day(r['last'])
            for g in r['gifts']:
                g['t'] -= seconds
        self.began = self.clock()
        self.live += 1
        self.counted.clear()
        self.greeted.clear()

# ---- in words for her ----

RULES = ('One or two short sentences, warm and natural, as if it just happened in front of you. Say their name and say what they gave. '
    'Never ask for more gifts, never talk about coins, money or how much it cost, and invent nothing about them.')
def note(k):
    """What director.py gives to the brain for a gift."""
    what = many(k['gift'],k['n'])
    out = [f"{k['name']} just sent you {what} as a gift on your TikTok live."]
    if k['first']:
        out.append('It is the very first gift they ever gave you, so you are honestly surprised and touched.')
    elif k['again']:
        out.append(f"Earlier in this live they already gave you {k['prev']}, and now this. React like somebody who can't believe it: again?")
    else:
        out.append(f"You know them: {k['when']} they gave you {k['prev']}. Recognise them like somebody you are happy to see again, and be surprised that they "+('bring the same again.' if k['same'] else 'thought of you again.'))
    if k['coins']>=1000:
        out.append('This one is huge. You may lose your words for a moment.')
    elif k['coins']>=100:
        out.append('This one is big.')
    return ' '.join([*out,RULES])

FLAT = re.compile(r"\b(?:that'?s|that is|it'?s) (?:a (?:thing|real thing|big gift|gift)|something|nice|kind|sweet|good)\b[^.!?]*[.!?]?\s*$",re.I)
THANKS = re.compile(r"\b(?:thank|thanks|grateful|appreciate)\w*\b",re.I)
AGAIN = re.compile(r"\b(?:again|another|back|remember|last time|first|earlier|yesterday|ago|already|still|too)\b",re.I)
def warm(line,k):
    """Is this a real thank-you? A small brain often only says what it got ("Doughnuts. That's a thing."). Then the program says it better."""
    low = line.lower()
    return bool(THANKS.search(line) and k['name'].lower() in low and (not k['gift'] or k['gift'].lower().rstrip('s') in low) and ('!' in line or '?!' in line) and not FLAT.search(line) and (k['first'] or AGAIN.search(line)))

_OPEN = dict(first=('Oh! {name}!','Wait, {name}!','No way, {name}!','Hold on. {name}?!','Oh my, {name}!','{name}! You did not!'),
    again=('{name}, again?!','{name}! You are not done yet?','Wait, {name}, what is happening?','{name}, seriously?!','Hold on, {name} is back at it!'),
    back=('{name}! You are back!','Look who it is! {name}!','Oh, I know you! {name}!','{name}! I missed you!','Wait, is that {name}? It is!'))
_BODY = dict(first=('{What}, for me? That is your very first gift here!','You gave me {what}? I did not see that coming at all!','{What}! Nobody told me this would happen today!','{What}! My first gift from you, and I am keeping it forever!','Is that {what}? For little me?'),
    again=('First {prev}, and now {what}?','You already gave me {prev}, and now {what} too!','{What} on top of {prev}? You are spoiling me!','I was still happy about {prev}, and now {what}!'),
    back=('I still remember {prev} from {when}, and now {what}!','{When} it was {prev}, and today you bring me {what}!','You gave me {prev} {when}, and you thought of me again with {what}!','I did not forget {prev}, and now there is {what} too!'))
_END = ('Thank you so much!','Thank you, really!','Thank you, you just made my day!','Thank you! I am smiling so much right now!','Thank you, that is so sweet of you!','Thank you! You are wonderful!','I do not know what to say, except thank you!')
_BIG = ('Thank you! I need a moment. Or ten!','Thank you, thank you, thank you! I am completely overwhelmed!','I can not believe you did that. Thank you so, so much!','Thank you! I will tell my grandchildren about this. I do not have any, but still!')
def plain(k,turn=0):
    """A thank-you without a brain. Made of three parts, so it is new nearly every time. turn: counts up."""
    kind = 'first' if k['first'] else 'again' if k['again'] else 'back'
    what,when = many(k['gift'],k['n']),k['when']
    say = lambda rows,step:rows[(turn*step+turn//len(rows))%len(rows)]
    line = ' '.join((say(_OPEN[kind],1),say(_BODY[kind],1),say(_BIG if k['coins']>=1000 else _END,1)))
    for key,value in dict(name=k['name'],what=what,What=what[:1].upper()+what[1:],prev=k['prev'],when=when,When=when[:1].upper()+when[1:]).items():
        line = line.replace('{'+key+'}',value)
    return line

def bundle(names,more=0):
    """Many small gifts at once are one thank-you."""
    listed = ', '.join(names)
    return (f'Several people gave you small gifts at the same time: {listed}'+(f' and {more} more' if more else '')+'. Thank them all together in one or two warm sentences, and say the names. Never ask for more, and never talk about coins or money.')
