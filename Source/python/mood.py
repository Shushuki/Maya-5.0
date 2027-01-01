"""A few slow values that colour how Maya 3 sounds: energy, amusement, curiosity, frustration and boredom, each from 0 to 1.

They are numbers for the choice of words, tone and face and nothing more. She has no feelings, and nothing in here may be told as if she had.
What happens on the stream moves them a little, and they fade back by themselves within some minutes. Only in memory, new for every show.
"""
import math
import re
import time

REST = dict(energy=.5,amusement=.4,curiosity=.45,frustration=.15,boredom=.2)
HALF = dict(energy=300,amusement=240,curiosity=300,frustration=200,boredom=150)      # seconds until half of the difference is gone
# what happened: how far it moves each value
MOVES = dict(
    chat=dict(energy=.03,boredom=-.08),laugh=dict(amusement=.14,energy=.04,frustration=-.08),question=dict(curiosity=.1,boredom=-.08),story=dict(curiosity=.14,boredom=-.1),
    mean=dict(frustration=.16,energy=.05),praise=dict(amusement=.1,frustration=-.1),gift=dict(energy=.25,amusement=.15,boredom=-.3,frustration=-.15),raid=dict(energy=.4,amusement=.1,boredom=-.4),
    unanswered=dict(frustration=.1,boredom=.08),quiet=dict(boredom=.1,energy=-.06),sad=dict(energy=-.15,amusement=-.25,frustration=-.2),failed=dict(frustration=.05),won=dict(amusement=.15,energy=.08))
LAUGH = re.compile(r"\b(?:lo+l|lmao+|rofl|(?:ha){2,}h?|(?:he){2,}|kekw|lul|omegalul|pog\w*)\b|[\U0001F602\U0001F923]",re.I)
MEAN = re.compile(r"\b(?:boring|trash|stupid|dumb|cringe|lame|bad bot|shut up|robot trash|unfollow\w*|worst|not funny|sucks?)\b",re.I)
NICE = re.compile(r"\b(?:love (?:you|this|it)|cute|awesome|amazing|best|funny|great|well done|good one|nice)\b",re.I)
STORY = re.compile(r"\b(?:i (?:just|once|got|bought|made|found|saw|had)|my \w+ (?:is|was|just|got|has))\b",re.I)

now = None                       # the one of this show
def new():
    global now
    from Brain import mood as ten
    now = ten.begin() or Mood()          # the ten moods of 4.0, or the five values of 3.1
    return now

class Mood:
    def __init__(self,now=None):
        self.values,self.at = dict(REST),time.monotonic() if now is None else now
    def fade(self,now=None):
        now = time.monotonic() if now is None else now
        past,self.at = max(0.,now-self.at),max(now,self.at)
        for k,v in self.values.items():
            self.values[k] = REST[k]+(v-REST[k])*math.pow(.5,past/HALF[k])
        return self.values
    def felt(self,what,now=None):
        """Something happened. An unknown word changes nothing."""
        self.fade(now)
        for k,by in MOVES.get(what,{}).items():
            # The further out it is already, the less it moves
            room = 1-self.values[k] if by>0 else self.values[k]
            self.values[k] = min(1.,max(0.,self.values[k]+by*min(1.,room*2)))
    def heard(self,text,now=None):
        """Somebody wrote this."""
        import character
        self.felt('sad' if character.sad(text) else 'laugh' if LAUGH.search(text) else 'mean' if MEAN.search(text) else 'praise' if NICE.search(text) else 'question' if text.strip().endswith('?') else 'story' if STORY.search(text) else 'chat',now)
    def event(self,kind,now=None):
        self.felt('raid' if kind=='raid' else 'gift',now)
    def __getitem__(self,key):
        return self.fade()[key]
    def strong(self):
        """The value that stands out most, or ''."""
        v = self.fade()
        key = max(v,key=lambda k:v[k]-REST[k])
        return key if v[key]-REST[key]>.18 else 'tired' if REST['energy']-v['energy']>.15 else ''
    def tone(self):
        """How she sounds now, in words for the brain. Mostly nothing, so that it stays a colour."""
        return dict(energy='You sound quick and awake right now.',amusement='You sound amused right now, close to laughing.',curiosity='You sound curious right now, and you want to know things exactly.',
            frustration='You sound a little annoyed right now, in a dry way.',boredom='You sound restless right now, and you want something to happen.',tired='You sound calm and slow right now.').get(self.strong(),'')
    def face(self,face):
        """The face of the avatar. What the brain chose counts; only the usual ones take the colour of the moment."""
        if face not in ('happy','smug',''):
            return face
        return dict(amusement='laughing' if self.values['amusement']>.75 else 'happy',curiosity='thinking',frustration='angry' if self.values['frustration']>.6 else 'smug',energy='happy').get(self.strong(),face or 'happy')
