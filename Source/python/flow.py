"""What Maya 3 does next: advice for director.py, which alone decides and speaks. No clock of its own, no brain, no voice.

After each line and in every quiet moment she has ten ways to go on: wait, listen, react, reply, go_on, ask, back, change, start, look_up.
choose() picks one from what is going on (Look). It costs nothing, so it can be asked twice a second.
- She goes on with a thought in small connected pieces, 1 to 4 seconds apart, three at most. Then chat has room.
- After a question she listens. When nobody writes there is a new chance after 8 to 20 seconds, longer when she has nothing new.
- There is no fixed rhythm: all times are dealt out anew, and to say nothing is one of the ways.
"""
import json
import random
import re
import hosting
from Brain import natural
from collections import deque
from dataclasses import dataclass

ACTIONS = ('wait','listen','react','reply','go_on','ask','back','change','start','look_up')
BEATS = 3                        # lines about one thought before chat gets room
NEAR = (1.,3.6)                  # seconds between two of them
QUIET = (8,20)                   # seconds of silence before she has a new idea by herself
WITH_ROBIN = (16,32)             # the same when Robin is on the stream too
ROOM = (7,13)                    # after three lines, or after a line that nobody answered
ANSWER = (10,18)                 # she waits for an answer to her question
LONGEST = 75

@dataclass
class Look:
    """What is going on at this moment."""
    event: bool = False          # a raid, a sub, a gift
    waiting: int = 0             # messages that wait for her
    direct: bool = False         # one of them is for her: her name, a question, or the answer to hers
    silent: float = 99.          # seconds since her last line ended
    quiet: float = 99.           # seconds since somebody wrote or Robin spoke
    crowd: int = 0               # messages in the last minute
    asked: bool = False          # her last question is open
    topic: bool = False          # there is something she can go on about
    parked: bool = False         # a subject that nobody finished
    item: bool = False           # the plan of the show or a running joke may have something
    running: bool = False        # a segment of the plan is in the middle
    look: bool = False           # she may look something up
    nobody: bool = False         # she has the show alone, and no viewer wrote for a long time
    due: bool = False            # a round with chat has reached its next step
    story: bool = False          # she is in the middle of a story, see story.py
    pair: bool = False           # only Robin is here, see pace.py
    typing: bool = False         # Robin is talking or typing at this moment

class Flow:
    """The state of one show: how many pieces of a thought there were, how long to wait now, and what she did last."""
    def __init__(self,robin=False,rng=random):
        self.robin,self.rng = robin,rng
        self.alone = False           # Robin left the show to her, see hosting.py
        self.beats,self.more,self.dry,self.said = 0,False,0,0
        self.did = deque(maxlen=6)
        self.gap = self._between(ROOM)          # after the first hello
    def _between(self,pair):
        return self.rng.uniform(*pair)
    def quiet_gap(self):
        """The next chance in a quiet moment. Mostly soon, now and then clearly later."""
        if self.alone:           # nobody else carries this show, so a line that came to nothing is followed by the next try soon
            return self._between(hosting.PACE['near'] if 0<self.dry<4 else hosting.PACE['fresh'])
        low,high = WITH_ROBIN if self.robin else QUIET
        gap = low+(high-low)*self.rng.betavariate(1.6,2.2)
        from Brain import mood
        cap = 40 if self.robin else LONGEST
        import desk
        return min(cap*max(1.,desk.calm()),gap*desk.calm()*mood.pace()*(1+.7*self.dry)*(1.6 if self.rng.random()<.1 else 1))
    # ---- after a line ----
    def after(self,kind,line,look,kind_=False):
        """She is saying this line. Decides now whether she goes on with the thought, so that the next piece can be prepared. True when she does.
        kind_: she is kind to somebody who has a hard time. Then she leaves them room."""
        self.beats = self.beats+1 if kind=='go_on' else 1
        self.did.append(kind)
        self.said += 1
        self.dry = 0
        asks = '?' in line or 'type 1' in line.lower()
        most = BEATS+1 if self.alone else BEATS
        chance = 0. if asks or self.beats>=most or look.event or kind_ else dict(reply=.34,react=.12,go_on=.42,back=.6,change=.75,start=.3,ask=0.,look_up=.5).get(kind,.3)
        if look.waiting:
            chance *= .25 if look.waiting==1 and not look.direct else 0
        if look.crowd>12:
            chance *= .4
        if self.alone:
            chance = min(.9,chance*1.35)
            if chance and getattr(self,'held',False):          # she decided at the beginning what else she wants to say
                chance = .92
        elif self.robin:
            chance *= .6         # Robin wants to say something too
        self.more = self.rng.random()<chance
        if self.alone:           # a show that she keeps going by herself, slower after something hard and in a busy chat
            p = hosting.PACE
            self.gap = self._between(p['near'] if self.more else (p['develop'] if look.nobody else p['answer'] if look.quiet<300 else p['fresh']) if asks else p['develop'] if self.beats<most else p['fresh'])*(1.6 if kind_ else 1.2 if look.crowd>12 else 1)
        else:
            self.gap = self._between(NEAR) if self.more else self._between(ANSWER) if asks else max(self.quiet_gap(),self._between(ROOM) if self.beats>=BEATS else 0)
        return self.more
    def failed(self,kind=''):
        """Nothing came of it: no idea, or it was refused. The next chance is later, which is better than the same again."""
        self.more = False
        self.dry = min(4,self.dry+1)
        if kind:
            self.did.append(kind)
        self.gap = min(8, self.quiet_gap())   # a failed answer must not leave a silence over 40 seconds
    def again(self):
        """She lets this chance go by."""
        self.did.append('wait')
        self.gap = min(8, self.quiet_gap())
    # ---- what now ----
    def choose(self,look):
        if look.event:
            return 'react'
        if look.due and look.silent>=.6:
            return 'start'           # the next step of a round with chat. They wait for it
        if look.waiting:
            if self.more and look.silent<8 and look.waiting==1 and not look.direct:
                return 'go_on' if look.silent>=self.gap else 'wait'
            return 'reply' if look.silent>=(.4 if look.direct else .9) else 'wait'
        if look.running and look.item and not look.asked and natural.enabled():
            return 'start' if min(look.silent,look.quiet)>=self.gap else 'wait'
        if self.more:
            return 'go_on' if look.silent>=self.gap else 'wait'
        if min(look.silent,look.quiet)<self.gap:
            return 'listen' if look.asked else 'wait'
        way = self.pick(look)
        if way=='wait':
            self.again()
        return way
    def pick(self,look):
        """What she does by herself next."""
        if look.running and look.item and not look.asked and natural.enabled():
            return 'start'
        ways = dict(go_on=3. if look.topic and self.beats<BEATS+1 and not (look.nobody and look.running) else 0,back=2.2 if look.parked else 0,start=(40. if look.running and look.nobody else 9. if look.running else 5.) if look.item else 0,
            change=1.2 if look.topic else 1.6 if look.item else 2.4,ask=0. if look.asked or look.quiet>240 or look.nobody else 1.,look_up=1.1 if look.look else 0,wait=.3 if self.alone else 1.3)
        if ways['ask'] and look.topic and not look.running and look.quiet<90 and natural.enabled():
            ways['ask'] *= 1.8
        for way in list(ways):
            if way in list(self.did)[-2:] and way!='start':
                ways[way] *= .25
            if way in ('ask','look_up','back') and way in self.did:
                ways[way] *= .3
        return self.rng.choices(list(ways),list(ways.values()))[0]

# ---- how a thought goes on ----

# (name, what she does). They say how, never what: what comes next must come from what she said
ON = (
    ('reason',"Say why, with one exact reason that nobody asked for."),
    ('example',"Use a clearly imagined example. Never invent a past experience for the listener."),
    ('result',"Say what follows from that when one takes it seriously. It goes a little too far."),
    ('doubt',"Halfway through you notice that something about it does not add up. Admit it, or talk your way out."),
    ('detail',"Stay with the smallest part of it and look at it far too closely."),
    ('chat',"Say what chat should do about it, starting today."),
    ('robin',"Say what you would want from Robin about this."),
    ('other',"Say what somebody who disagrees would do, and what you think of that."),
    ('turn',"Something about it surprises even you while you say it."),
    ('plain',"Say plainly and without a joke what you really like or dislike about it."),
    ('before',"Explore how this idea could have started. Make it clearly hypothetical. Never invent a memory about a person."))
END = (
    ('last',"Say the last word about it, short, as if the matter is closed."),
    ('hand',"End it by handing it to chat: say what they should decide about it, without a question mark."),
    ('leave',"Let it go in a few words, a little annoyed that it took so long."))
class Ways:
    """Deals out how to go on. Nothing comes twice within six."""
    def __init__(self,rng=random):
        self.rng,self.used = rng,deque(maxlen=6)
    def deal(self,beat=2,last=False,pair=False):
        deck = [w for w in (END if last else ON) if not (pair and w[0] in ('chat','hand'))]
        left = [w for w in deck if w[0] not in self.used] or list(deck)
        name,how = self.rng.choice(left)
        self.used.append(name)
        return name,how

def quote(text,most=260):
    text = ' '.join(str(text).split())
    return json.dumps(text if len(text)<=most else '... '+text[-most:],ensure_ascii=False)
def go_on(said,how,who='',text='',silent=False,seed=''):
    """The task for the next piece of a thought. said: what she said about it so far."""
    first = f'{who} wrote {quote(text)} and you answered: {quote(said)}' if who and text else f'You just said: {quote(said)}'
    if seed:
        how = f'This is what you still wanted to say about it: {quote(seed)} Say that now, in your own words.'
    return (f'{first} '+('Nobody wrote since then, and the thought does not let you go. ' if silent else 'You are still talking, and this is your very next sentence. ')
        +f'Go on with exactly that thought, so that both parts belong together. {how} Do not repeat what you said, do not start a new subject, do not ask anything.')
def back(who,told,said):
    who = who if who not in ('','chat') else 'somebody'
    return f'A few minutes ago you and {who} were talking about {told}, and then something else came up. Your last words about it were {quote(said)} Come back to it now by yourself: make clear in a few words what it was about, and then add one new thought about it.'
def ask(told=''):
    return (f'You were talking about {told}. ' if told else '')+'Ask chat one short and exact question'+(' about that' if told else ' about something from their ordinary day')+', which everybody can answer in three words. Say why you want to know it, if it is a silly reason.'
def ask_robin(told=''):
    return (f'You were talking with Robin about {told}. ' if told else '')+'There is one thing that you really want to know from Robin'+(' about that' if told else ': something exact about what they like, do, think or remember')+'. Say in a few words why it is on your mind, then ask it. One short, exact question.'
def look_up(question):
    return f'You just got curious about something real: {quote(question)} You do not know the answer. Say in one or two short sentences that you want to know it and are looking it up now, and why it bothers you. Do not guess the answer, no number.'
BEGIN = ('Introduce the new subject in a complete sentence.','Begin with what bothers you about it.','Begin with what happened, then what you make of it.','Begin with your opinion, in one short sentence.','Begin with a short question to yourself, and answer it.',
    'Introduce the subject without attributing it to anyone.','Begin with the smallest detail of it.')
MIDDLE = re.compile(r"^\W*(?:(?:and|but|so|because|well|honestly|or|then|now|when|if|after|once|finally)\b\W*)*(?:(?:it|they|these|those|he|she)(?:'s|'re|'ll|'d)?\b(?! (?:is |was )?(?:\w+ )?(?:bothers?|bugs?|annoys?|amazes?|worries|surprises?|that|how|when|me|why|to)\b)|that(?:'s|'ll| is| was| would| can| will| never| makes?)\b|the (?:other|second|next|last) one\b|this (?:is|was)\b)",re.I)
def middle(line):
    """Does a new subject begin as if everybody knew already what it is about, like: It feels as if the box holds its breath?"""
    first = re.split(r'(?<=[.!?])\s',line.strip())[0]
    return bool(MIDDLE.match(first))
NAME_IT = ' Nobody knows yet what you are talking about, so your first sentence names the thing itself. Do not begin with it, that, they or and.'
def change(card,told='',rng=random,pair=False):
    return ('The last subject was '+told+' and it is finished. ' if told else '')+('Something new is on your mind, and you tell Robin. ' if pair else 'Nobody is writing, so you start something new by yourself. ')+card+' '+rng.choice(BEGIN)
