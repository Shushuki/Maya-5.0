"""What is different in practice. It holds the switches and the invented viewers: it decides nothing, says nothing and starts nothing.

Practice is the co-host of Maya 3 with another world around it: the same loop in maya_vtuber.py, the same Host in director.py, the same mouth
in stage.py. Only where the chat comes from is different, and nothing of it is written down. plugins/maya_practice.py has the commands.
"""
import json
import os
import random
import re
import time

now = None                       # the Practice that runs, also while it is tidied up. None on a real stream
MARK = '_practice'               # behind the name of an invented viewer, on the page and in every list. She says the name without it
SWITCHES = dict(viewers='practice viewers',game='what I know about your game',web='looking things up',memory='my memories of our streams',activities='stories and games')

class Practice:
    def __init__(self,minutes=0,viewers=False,asked=False):
        self.viewers,self.game,self.web,self.memory,self.activities = viewers,True,True,True,True
        self.began = time.monotonic()
        self.until = self.began+minutes*60 if minutes else 0.
        self.minutes,self.asked = minutes,asked          # asked: "entertain me", so nobody hears the word practice
        self.pace,self.events = 'normal',True            # of the pretend chat, see pretend.py
        self.keep = False            # Robin said: keep this from practice. See chronicle.py
        self.told = False            # she only came to tell a story, and it is told
        self.points,self.wrote,self.why = {},0,''        # trivia of this session only
        self.paper = None            # the file for what is said, only when Robin asks for it
    def over(self):
        return bool(self.until and time.monotonic()>=self.until)
    def note(self):
        """For her, so that she knows where she is."""
        if self.viewers:
            return 'This is practice at home and not a real stream. The people in chat are invented, but you treat them like real ones.'
        return 'You two are at home. There is no stream and no chat now, so never speak of viewers, chat or being live as if they were here.'

def write_down(row,lasts=0.):
    """One line of a practice, for Tools/show-check/check_show.py. Nothing without Robin's own request, and never on a real stream."""
    p = now
    if not p or not p.paper:
        return
    try:
        viewer = row.who.endswith(MARK) or row.who in PEOPLE
        who = 'maya' if row.who=='Maya' else 'viewer' if viewer else 'robin'
        start = max(0.,row.at-p.began)
        p.paper_at = start = max(start,getattr(p,'paper_at',0.))
        text = ' '.join(row.text.split())
        with open(p.paper,'a',encoding='utf-8') as f:
            f.write(json.dumps(dict(start=round(start,2),end=round(start+(lasts or max(.8,len(text.split())/2.7)),2),speaker=who,name=row.who.removesuffix(MARK),simulated=viewer,text=text),ensure_ascii=False)+'\n')
    except OSError:
        p.paper = None

HOSTING = 'This is practice at home, and you rehearse a show that you host alone. Talk as if the audience listened.'
WATCHED = bool(os.environ.get('MAYA_REHEARSAL'))        # a silent rehearsal in a test: her own lines may stand in the pace log
def begin(**how):
    global now
    now = Practice(**how)
    return now
def end():
    global now
    now = None

def allows(what):
    """Is this part switched on? Always, when it is no practice."""
    return now is None or bool(getattr(now,what))

# ---- the invented viewers ----

# name -> (how they write, their own lines). All of it is made up.
PEOPLE = {
    'Mossy':('calm, kind, talks about plants and tea',("my fern has a new leaf, today is a good day","what do you do when Robin sleeps","I just made tea and forgot it again","do you prefer rain or snow","this is so cozy, I am drawing while you talk","I think my plant is judging me","would you rather have hands or a nose","I read that octopuses dream. do you dream?")),
    'Turnip77':('dry, teasing, likes to argue about small things',("a hot dog is a sandwich and I will not discuss it","maya you said that with way too much confidence","I bet you can't keep a secret for five minutes","mornings are a scam","name one good thing about mondays","Robin is only here because you allow it, right?","socks with sandals are fine actually","that is the worst opinion I heard this week")),
    'Pixelina':('excited, likes games, writes short',("omg I finally beat that boss","what game should I start this weekend","I have 200 games and play the same one","do you get bored in loading screens","which game world would you live in","I always name my horse Kevin","I pressed the wrong button for 40 hours","side quests are better than the main story")),
    'Oldlamp':('curious, asks odd questions about the world',("why do we say heads up when we should duck","how do birds know when to turn together","what is something people believe that is wrong","is there a color you find annoying","if you could remove one sound from the world, which one","why does time go faster when you clean","do you think fish know they are wet","what would you put in a museum about today")),
    'Kettlebee':('shy, new, friendly, a bit tired after work',("hi, first time here","long day at work, I just listen","I am cooking pasta, wish me luck","my cat fell off the couch and pretended it was on purpose","I never know what to say in chat","that made me smile, thank you","I burned the garlic. again","I am on the bus and trying not to laugh")),
}
PASSING = ('lol','haha','true','same','no way','LUL','hmm','ok that is fair')
AGAIN = ("wait, tell us more about that","is that true or did you just make it up","I disagree but I like how you said it","ok but what happened then","haha what","I was thinking the same thing yesterday")
ASIDE = dict(yes_no=("yes","no","maybe a little","definitely not"),other=("good question, I have to think","for me it is the weekend","anything with cheese","I would say the second one","honestly no idea"))
YES_NO = re.compile(r"\b(?:do|does|did|are|is|was|were|can|could|will|would|have|has|should) (?:you|we|it|he|she|they|that|this|any|anyone|chat)\b",re.I)

FIRST,GAP,QUIET = (8,20),(10,40),(75,150)       # seconds: until the first one, between two, and a pause in which nobody writes
WRITTEN = 50                                     # seconds between two lines that her own brain writes for them, and only while she speaks

class Crowd:
    """Who writes when, and what. next() is asked every moment and gives (name, text, does the brain write it) or None."""
    def __init__(self,rng=random,clock=time.monotonic):
        self.rng,self.clock = rng,clock
        self.lines = {k:rng.sample(v[1],len(v[1])) for k,v in PEOPLE.items()}
        self.more = rng.sample(AGAIN,len(AGAIN))
        self.at,self.last,self.brain,self.here = clock()+rng.uniform(*FIRST),'',clock(),rng.sample(list(PEOPLE),len(PEOPLE))
        self.answered = 0.
    def next(self,question='',asked=0.,said='',free=False):
        """question: what she asked chat, asked: when. said: her last words. free: the brain has nothing else to do."""
        t = self.clock()
        if question and asked>self.answered and t-asked>5:         # one or two people answer her
            self.answered = asked
            self.at = max(self.at,t+self.rng.uniform(7,25))
            if self.rng.random()<.75:
                return self._who(),self.rng.choice(ASIDE['yes_no' if YES_NO.search(question) else 'other']),free and self._brain(t)
            return None
        if t<self.at:
            return None
        self.at = t+self.rng.uniform(*(QUIET if self.rng.random()<.16 else GAP))
        who,dice = self._who(),self.rng.random()
        if dice<.14:
            return who,self.rng.choice(PASSING),False
        if said and dice<.55 and (self.more or free):
            brain = free and self._brain(t)
            if brain or self.more:
                return who,self.more.pop() if self.more else self._own(who),brain
        return who,self._own(who),False
    def _brain(self,t):
        if t-self.brain<WRITTEN:
            return False
        self.brain = t
        return True
    def _who(self):
        self.last = self.rng.choice([n for n in self.here if n!=self.last])
        return self.last
    def _own(self,who):
        if not self.lines[who]:
            self.lines[who] = self.rng.sample(PEOPLE[who][1],len(PEOPLE[who][1]))
        return self.lines[who].pop()

def ask(who,said):
    """The messages for the brain, when it writes for an invented viewer."""
    return [dict(role='system',content=f'You write one chat message of an invented viewer of a small, friendly stream. The viewer is {PEOPLE[who][0]}. '
        'At most 14 words, simple, like someone types it. No name, no emoji, no quotes, no hashtags. Answer with the message only.'),
        dict(role='user',content='The streamer Maya just said: '+said[:300])]
def tidy(text):
    text = ' '.join(re.sub(r'<think>.*?</think>','',str(text or ''),flags=re.S).split()).strip(' "\'*')
    text = re.sub(r'^[\w ]{1,20}:\s*','',text)
    return text if 1<=len(text.split())<=20 and '#' not in text else ''
