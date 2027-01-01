"""What makes a TikTok live fun: the goal, battles, games, the like meter, freak-outs for big gifts, what a gift makes her do, and the recap.

It counts and decides, all without a brain, so a result is always right and comes at once. It never speaks by itself: tell(line,urgent) hands a finished
sentence to the show, where it goes through the same checks as every line. screen(**what) changes the page for the phones.
Viewers only ever type words into a game that Maya invented. Nothing here can reach the PC.
"""
import json
import random
import re
import time
import home
from pathlib import Path

HERE = Path(__file__).resolve().parent
GOALS = dict(followers=(10,25,50,100,200,500,1000,2000,5000),likes=(1000,5000,10000,25000,50000,100000,250000,500000,1000000),gifts=(5,10,25,50,100,250,500,1000),comments=(50,100,250,500,1000,2500,5000))
TIERS = (100,1000,10000)         # coins: a bigger card, the whole screen, the full freak-out
POWER = 500                      # likes until the meter is full for the first time. It grows each time
BATTLE,QUIZ,WORD,BOSS = 75,40,70,90      # seconds
AGAIN = (420,660)                # seconds until she begins a round by herself again
CROWD = 3                        # people who wrote in the last three minutes, or she begins nothing by herself
TOP = 330,11                     # every so many seconds the best givers are shown, and how long

BATTLES = (('Cats','Dogs'),('Pizza','Tacos'),('Summer','Winter'),('Night owls','Early birds'),('Coffee','Tea'),('Sweet','Salty'),('Beach','Mountains'),('Books','Movies'),('Pancakes','Waffles'),('Dragons','Unicorns'),('Mornings','Midnight'),('Chocolate','Chips'))
WORDS = (('castle','A big house with a wall around it'),('dragon','It breathes fire'),('pancake','You flip it in the morning'),('rocket','It leaves the planet'),('pirate','Somebody who wants your treasure'),('octopus','It has eight arms'),('volcano','A mountain with a temper'),('penguin','A bird in a suit'),
    ('library','A very quiet place'),('umbrella','You lose it when the sun comes out'),('snowman','He hates the spring'),('guitar','It has six strings'),('popcorn','Louder than the movie'),('lighthouse','It warns ships'),('bicycle','Two wheels and no engine'),('backpack','School on your shoulders'),
    ('mermaid','Half fish'),('honey','Bees make it'),('vampire','Not a friend of garlic'),('cactus','Do not hug it'),('balloon','It is full of air'),('wizard','Pointy hat, long beard'),('kangaroo','It has a pocket'),('sandwich','Bread, something, bread'),('mirror','It copies everything you do'),('thunder','It comes after the flash'))
BOSSES = ('The Lag Monster','Captain Buffering','The Sock Thief','Queen Monday','The Battery Goblin','Lord Low Signal','The Crumb King')
POWERS = ('The likes are too much! I have to talk like a pirate now. Arrr, ye beautiful landlubbers!','Full power! Ladies and gentlemen, my impression of a very tired cat: no.','The meter is full, so I have to confess something. I practise saying hello before every live.','Full power! Everybody in chat is a genius for the next ten seconds. Nine. Eight. Oh, it is over.',
    'So many likes! I would do a cartwheel now, but I have seen my balance.','The meter is full! I now declare this live a small country. The national food is snacks.','Full power! I will whisper something important. Thank you.','That is a full meter! If I had a trumpet, you would all regret this.')
JOKES = ('Why did the bicycle fall over? It was two tired.','Why did the tomato turn red? It saw the salad dressing.','What do you call a bear without teeth? A gummy bear.','I wanted to tell a joke about time travel, but you did not like it.','Why do bees have sticky hair? Because they use honeycombs.','Parallel lines have so much in common. Sad that they will never meet.','What did the ocean say to the beach? Nothing, it just waved.','I would tell you a joke about pizza, but it is too cheesy.')
SONGS = ('La la la, this is a song about {name}, who has excellent taste, and who came here with no time to waste!','Ooooh, {name}, {name}, shining so bright, you made this little robot dance tonight!','This is the song of {name}, hey hey, {name} is the best thing that happened today!')
ROASTS = ('Robin has nine tabs open and is looking for the tenth.','Robin says five more minutes the way other people say tomorrow.','Robin once lost an argument against a door that says pull.','Robin plays so bravely that even the tutorial feels sorry.','Robin starts cooking by looking for the phone.','Robin has a plan for everything, and it is always the same one: wing it.')
PRAISE = ('{name}, you have the energy of a cat that just found a sunny window. I mean that as the highest praise.','{name}, if kindness was a sport, you would need a bigger shelf.','I made a list of my favourite people today. {name}, you are on it. Twice, by accident.')
ACTIONS = dict(joke='tells a joke',sing='sings for you',roast='teases Robin',compliment='says something nice about you')
USUAL = {'finger heart':'compliment','perfume':'sing','doughnut':'joke','hand hearts':'roast'}

class Deal:
    """One after the other, and all of them before one comes again."""
    def __init__(self,rng):
        self.rng,self.left = rng,{}
    def __call__(self,name,rows):
        if not self.left.get(name):
            self.left[name] = self.rng.sample(list(rows),len(rows))
        return self.left[name].pop()

def simple(text):
    """A guess, without signs and capitals."""
    return ' '.join(re.sub(r"[^\w ]",' ',str(text).casefold()).split())

_HOME = re.compile(rf'(?<!\w)(?:{home.HINTS})(?!\w)',re.I)        # she may not say these words on a stream
def questions():
    """The checked questions that her trivia uses too. Only the easy ones with short answers fit on a phone."""
    out = []
    for name in ('trivia.json','trivia2.json'):
        try:
            rows = json.loads((HERE/name).read_text('utf-8'))['questions']
        except (OSError,ValueError,KeyError):
            continue
        out += [r for r in rows if r.get('difficulty')=='easy' and len(r.get('answers',()))==4 and len(r['question'])<=95 and not _HOME.search(r['question']+' '.join(r['answers'])) and all(len(a)<=24 for a in r['answers']) and r.get('correct') in r['answers']]
    return out

# ---- the settings that stay ----

def load(path):
    try:
        got = json.loads(Path(path).read_text('utf-8'))
        actions = {str(k).lower()[:38]:v for k,v in got.get('actions',{}).items() if v in ACTIONS}
        return dict(actions=actions,live=int(got.get('live',0)),at=float(got.get('at',0)))
    except (OSError,ValueError,TypeError,AttributeError):
        return dict(actions=dict(USUAL),live=0,at=0.)

def tier(coins):
    return sum(coins>=n for n in TIERS)

# What comes out of her before she can think. Ready, because a brain needs seconds
SHOUTS = {2:('Wait. What?! No way!','Oh my goodness. Hold on. What?!','Is that for me? Are you serious?!','Stop. Stop everything. Look at that!'),
    3:('What?! What?! No! No way! I am not okay, somebody hold me!','Wait, wait, wait. That is, I can not, what?! I forgot how words work!','Oh my goodness! Is this real? Robin! Robin, look! I am screaming!','No. No! You did not! My whole brain just fell off the shelf!')}

class Fun:
    def __init__(self,tell,screen,settings=None,rng=random,clock=time.monotonic,auto=lambda:True,may=lambda:True):
        self.tell,self.screen,self.rng,self.clock,self.auto,self.may = tell,screen,rng,clock,auto,may
        self.settings = settings or dict(actions=dict(USUAL),live=0,at=0.)
        self.deal,self.bank,self.fine = Deal(rng),None,lambda text:True
        self.counts = dict(followers=0,likes=0,gifts=0,comments=0)
        self.goal = None
        self.game = None
        self.wrote = {}                  # who wrote last, when
        self.wins = {}
        self.next = clock()+rng.uniform(240,360)
        self.power,self.full,self.base = 0,POWER,None
        self.top_at,self.top_until = clock()+TOP[0],0.
        self.acted = {}
        self.marks = []                  # for the recap: (when, words)
        self.began = clock()
        self.minutes = {}
        self.peak = 0
    def mark(self,words):
        self.marks.append((self.clock()-self.began,words))
        del self.marks[:-60]
    # ---- the goal ----
    def set_goal(self,kind,target=0,own=True):
        if kind not in GOALS:
            return False
        have = self.counts[kind]
        target = target or next((n for n in GOALS[kind] if n>have),0)
        self.goal = dict(kind=kind,target=target,own=own) if target>have else None
        self._goal()
        return bool(self.goal)
    def no_goal(self):
        self.goal = None
        self._goal()
    def _goal(self):
        g = self.goal
        self.screen(goal=dict(label=g['kind'].capitalize()+' tonight',now=min(self.counts[g['kind']],g['target']),target=g['target']) if g else None)
    def count(self,kind,n=1,total=False):
        self.counts[kind] = max(n,self.counts[kind]) if total else self.counts[kind]+n
        g = self.goal
        if not g or g['kind']!=kind:
            return
        if self.counts[kind]>=g['target']:
            reached = f"{g['target']:,} {kind}"
            self.screen(card=dict(kind='goal',name='Goal reached!',text=reached))
            self.tell(self.deal('goal',(f'We did it! {reached} tonight! You are amazing, all of you!',f'Goal reached! {reached}! I knew you could do it. I did not, but I hoped!',f'Look at that bar! {reached}! Thank you, every single one of you!')),60)
            self.mark('The goal was reached: '+reached)
            self.set_goal(kind,0,False)          # the next one by itself
        else:
            self._goal()
    # ---- likes ----
    def likes(self,total):
        if self.base is None:                    # the live may be old already when she comes
            self.base = total
            self.counts['likes'] = total
            if self.goal and self.goal['kind']=='likes':
                self.set_goal('likes')
            return
        new = max(0,total-self.counts['likes'])
        self.count('likes',total,True)
        self.power += new
        if self.power>=self.full:
            self.power = 0
            self.full = min(20000,int(self.full*1.6))
            self.screen(card=dict(kind='power',name='Like power!',text='Full'))
            self.tell(self.deal('power',POWERS),30)
        self.screen(power=round(self.power/self.full,2))
    # ---- gifts ----
    def act(self,gift,name):
        """What this gift makes her do, as a finished line, or ''. Not more than once in twenty seconds."""
        what = self.settings['actions'].get(str(gift).lower())
        now = self.clock()
        if not what or now-self.acted.get('at',-1e9)<20:
            return ''
        self.acted['at'] = now
        line = self.deal(what,dict(joke=JOKES,sing=SONGS,roast=ROASTS,compliment=PRAISE)[what])
        return line.replace('{name}',name)
    def legend(self):
        return [f'{k.title()}: Maya {ACTIONS[v]}' for k,v in self.settings['actions'].items()][:8]
    def shout(self,coins):
        n = tier(coins)
        return self.deal(f'shout{n}',SHOUTS[n]) if n>=2 else ''
    # ---- rounds ----
    def running(self):
        return self.game is not None
    def start(self,kind,sides=(),seconds=0):
        """A round begins. False when one is running."""
        if self.game:
            return False
        now,g = self.clock(),None
        if kind=='battle':
            a,b = sides or self.deal('battle',BATTLES)
            g = dict(kind=kind,a=a,b=b,votes={},until=now+(seconds or BATTLE))
            line = f'Chat battle! {a} against {b}! Type 1 for {a} or 2 for {b}. Go!'
        elif kind=='quiz':
            self.bank = [q for q in questions() if self.fine(q['question']+' '+' '.join(q['answers'])+' '+q.get('explanation',''))] if self.bank is None else self.bank
            if not self.bank:
                return False
            q = self.deal('quiz',self.bank)
            answers = self.rng.sample(q['answers'],4)
            g = dict(kind=kind,text=q['question'],answers=answers,right=answers.index(q['correct']),told=q.get('explanation',''),votes={},until=now+(seconds or QUIZ))
            line = f"Quiz time! {q['question']} The answers are on the screen. Type the number!"
        elif kind=='word':
            word,hint = self.deal('word',WORDS)
            g = dict(kind=kind,word=word,hint=hint,open={0},until=now+(seconds or WORD),step=now+14)
            line = f'Guess my word! It has {len(word)} letters. The hint: {hint}. Type it in chat!'
        elif kind=='boss':
            people = max(3,self.crowd())
            health = people*14
            g = dict(kind=kind,name=self.deal('boss',BOSSES),hp=health,full=health,hits={},last={},until=now+(seconds or BOSS),half=False)
            line = f"Oh no, a boss! {g['name']} attacks my live! Every comment is a hit. Write anything, quick!"
        if not g:
            return False
        g['began'] = now
        self.game = g
        self._game()
        self.tell(line,60)
        return True
    def stop(self):
        """Without a word."""
        self.game = None
        self.next = self.clock()+self.rng.uniform(*AGAIN)
        self.screen(game=None)
    def crowd(self):
        now = self.clock()
        self.wrote = {k:at for k,at in self.wrote.items() if now-at<180}
        return len(self.wrote)
    def chat(self,who,name,text):
        """A comment. True when it was only a move in the game, so nobody has to answer it."""
        now = self.clock()
        self.wrote[who] = now
        minute = int((now-self.began)//60)
        self.minutes[minute] = self.minutes.get(minute,0)+1
        self.count('comments')
        g,guess = self.game,simple(text)
        if not g:
            return False
        kind = g['kind']
        if kind=='battle':
            side = 1 if guess in ('1',simple(g['a'])) else 2 if guess in ('2',simple(g['b'])) else 0
            if side:
                g['votes'][who] = side           # one vote each. Changing the mind is allowed
                self._game()
            return bool(side)
        if kind=='quiz':
            n = int(guess)-1 if guess in ('1','2','3','4') else next((i for i,a in enumerate(g['answers']) if simple(a)==guess),None)
            if n is None:
                return False
            if who not in g['votes']:            # the first answer counts
                g['votes'][who] = n,name
                self._game()
            return True
        if kind=='word':
            if guess==g['word'] or len(guess.split())<=4 and g['word'] in guess.split():
                self._won(who,name,f"{name} has it! The word was {g['word']}!",g['word'].upper())
                return True
            return len(guess.split())==1 and len(guess)>=3
        if now-g['last'].get(who,-1e9)>=1.5:             # boss: everybody hits, and nobody can hit with a flood
            g['last'][who] = now
            g['hp'] -= 1+(self.rng.random()<.15)*2
            n,_ = g['hits'].get(who,(0,name))
            g['hits'][who] = n+1,name
            if g['hp']<=0:
                who,(n,best) = max(g['hits'].items(),key=lambda r:r[1][0])
                self._won(who,best,f"{g['name']} is defeated! You saved my live! The strongest fighter was {best}!",'Boss defeated')
                return not text.strip().endswith('?')
            if not g['half'] and g['hp']<=g['full']/2:
                g['half'] = True
                self.tell(f"{g['name']} is at half health! Keep going, keep going!",40)
            self._game()
        return '?' not in text and 'maya' not in guess
    def _won(self,who,name,line,text):
        self.wins[who] = self.wins.get(who,(0,name))[0]+1,name
        self.screen(card=dict(kind='win',name=name,text=text))
        self.mark(f'{name} won: {text}')
        self.stop()
        self.tell(line,70)
    def _over(self):
        g = self.game
        if g['kind']=='battle':
            votes = list(g['votes'].values())
            a,b = votes.count(1),votes.count(2)
            self.stop()
            if not votes:
                return self.tell(f"Nobody voted. So I decide: {g['a']} wins. Democracy is hard.",50)
            if a==b:
                line,text = f"{a} to {b}! {g['a']} and {g['b']} are equal. You all have to live together now.",'A draw'
            else:
                first,second = (g['a'],g['b']) if a>b else (g['b'],g['a'])
                line,text = f"The winner is {first}, {max(a,b)} to {min(a,b)}! Sorry, {second}. Better luck next time.",f'Winner: {first}'
            self.screen(card=dict(kind='win',name=text,text=f'{a} : {b}'))
            self.mark(f"Battle {g['a']} against {g['b']}: {a} to {b}")
            return self.tell(line,70)
        if g['kind']=='quiz':
            right = [(who,name) for who,(n,name) in g['votes'].items() if n==g['right']]
            answer = g['answers'][g['right']]
            if right:
                names = [name for _,name in right]
                line = f"The answer is {answer}! "+(f'{names[0]} was first' if len(names)>1 else f'Only {names[0]} knew it')+(f', and {len(names)-1} more knew it too.' if len(names)>2 else f', and {names[1]} knew it too.' if len(names)==2 else '.')
                return self._won(*right[0],line,answer)
            self.stop()
            return self.tell(f"Time is up! The answer is {answer}. {g['told']}",60)
        if g['kind']=='word':
            self.stop()
            return self.tell(f"Nobody got it! My word was {g['word']}.",60)
        self.stop()
        self.tell(f"{g['name']} got away with my snacks. Next time we need more hands!",60)
    def _game(self):
        g = self.game
        left = max(0,g['until']-self.clock())
        out = dict(kind=g['kind'],left=round(left),whole=round(g['until']-g['began']))
        if g['kind']=='battle':
            votes = list(g['votes'].values())
            out.update(a=g['a'],b=g['b'],na=votes.count(1),nb=votes.count(2))
        elif g['kind']=='quiz':
            out.update(text=g['text'],answers=g['answers'],n=len(g['votes']))
        elif g['kind']=='word':
            out.update(text=' '.join(c.upper() if i in g['open'] else '_' for i,c in enumerate(g['word'])),hint=g['hint'])
        else:
            out.update(name=g['name'],hp=max(0,round(g['hp']/g['full'],3)))
        self.screen(game=out)
    # ---- twice a second ----
    def tick(self,top=()):
        now,g = self.clock(),self.game
        if g:
            if now>=g['until']:
                self._over()
            else:
                if g['kind']=='word' and now>=g['step'] and len(g['open'])<len(g['word'])-2:
                    g['open'].add(self.rng.choice([i for i in range(len(g['word'])) if i not in g['open']]))
                    g['step'] = now+12
                self._game()
        elif now>=self.next:
            if self.auto() and self.may() and self.crowd()>=CROWD:
                self.start(self.deal('round',('battle','quiz','word','boss')))
            else:
                self.next = now+30
        if self.top_until and now>=self.top_until:
            self.top_until = 0.
            self.screen(top=None)
        if not g and now>=self.top_at:
            self.top(top)
    def top(self,names):
        """Who gave the most in this live, for some seconds."""
        now = self.clock()
        self.top_at = now+TOP[0]
        if not names:
            return False
        self.top_until = now+TOP[1]
        self.screen(top=list(names)[:3])
        return True
    # ---- afterwards ----
    def recap(self,counts,givers,titles,started,ended):
        """The story of this live in plain text. Names, gifts and numbers, and no message of anybody."""
        long = max(1,round((ended-started)/60))
        at = lambda s:time.strftime('%H:%M',time.localtime(started+s))
        out = [f"# TikTok live, {time.strftime('%d %B %Y, %H:%M',time.localtime(started))}",'',f'{long} minutes, up to {self.peak} watching at the same time.','',
            f"- Comments: {counts['comments']}",f"- New followers: {counts['follows']}",f"- Gifts: {counts['gifts']}",f"- Shares: {counts['shares']}",'']
        if givers:
            out += ['## Who gave something','',*(f'- {name}: {what}' for name,what in givers),'']
        if titles:
            out += ['## New titles','',*(f'- {name}: {title}' for name,title in titles),'']
        if self.marks:
            out += ['## Moments','',*(f'- {at(s)} {words}' for s,words in self.marks),'']
        ideas = []
        if self.minutes:
            best = max(self.minutes,key=self.minutes.get)
            if self.minutes[best]>=5:
                out += [f'The busiest minute was {at(best*60)}, with {self.minutes[best]} comments.','']
        if long<30 and counts['comments']>=20:
            ideas.append('Chat was active and the live was short. Stay longer next time.')
        if counts['comments']<10:
            ideas.append('Few people wrote. Start a battle in the first ten minutes: typing 1 or 2 is easy for new people.')
        if self.wins:
            ideas.append('The games worked. '+max(self.wins.values())[1]+' won the most, so greet them next time.')
        if counts['follows'] and not counts['shares']:
            ideas.append('Nobody shared the live. You could ask for it once, in a friendly way.')
        if ideas:
            out += ['## For next time','',*(f'- {i}' for i in ideas),'']
        return '\n'.join(out)

# ---- birthdays ----

MONTHS = dict(january=1,february=2,march=3,april=4,may=5,june=6,july=7,august=8,september=9,october=10,november=11,december=12,januar=1,februar=2,mars=3,mai=5,juni=6,juli=7,oktober=10,desember=12,jan=1,feb=2,mar=3,apr=4,jun=6,jul=7,aug=8,sep=9,sept=9,oct=10,okt=10,nov=11,dec=12,des=12)
_MY = re.compile(r"\b(?:my birthday(?: is|'?s)?|i was born|bursdagen min(?: er)?|jeg har bursdag)\b(.{0,40})",re.I)
_TODAY = re.compile(r"\b(?:it'?s my birthday|my birthday is today|today is my birthday|jeg har bursdag i dag|bursdagen min er i dag)\b",re.I)
def birthday(text,today=None):
    """'05-17' when somebody tells their own birthday, else ''. Only day and month: a year would say how old they are, and that is never kept."""
    today = today or time.localtime()
    if _TODAY.search(text) and not re.search(r'\b(?:tomorrow|next|soon|not|yesterday|i morgen|ikke)\b',text,re.I):
        return f'{today.tm_mon:02}-{today.tm_mday:02}'
    m = _MY.search(text)
    if not m:
        return ''
    rest = m[1].lower()
    names = '|'.join(sorted(MONTHS,key=len,reverse=True))
    if got := re.search(rf'\b(\d{{1,2}})(?:st|nd|rd|th|\.)?(?: of)? ({names})\b',rest):
        day,month = int(got[1]),MONTHS[got[2]]
    elif got := re.search(rf'\b({names})\.? (?:the )?(\d{{1,2}})(?:st|nd|rd|th)?\b',rest):
        day,month = int(got[2]),MONTHS[got[1]]
    else:
        return ''
    return f'{month:02}-{day:02}' if 1<=day<=(29 if month==2 else 30 if month in (4,6,9,11) else 31) else ''
