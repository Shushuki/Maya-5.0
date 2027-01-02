"""Ten moods with a strength from 0 to 1. They colour her words, her jokes, how long she waits and how much she begins by herself.

They are numbers for the choice of words and nothing more. She has no feelings, and nothing in here may be told as if she had.
A mood never comes by chance: every push has a cause that is named here, and time pulls everything back to her usual self.
- One mood leads. Another one takes over only when it is clearly stronger and the last change is a while ago, so she does not jump about. Only something serious comes at once.
- What Robin says in private about health, love, home or money never moves anything, in no direction. discreet.py decides, and "not sure" counts as private.
- The last cause is kept as a word ("raid"), never as a sentence. The strength is saved, so a restart in the middle of an evening changes nothing.
It answers to the names of python/mood.py too, so all of 3.1 goes on working with it.
"""
import math
import time
import Brain

NAMES = ('playful','curious','competitive','mischievous','thoughtful','relaxed','excited','serious','bored','confident')
REST = dict(playful=.35,curious=.35,competitive=.1,mischievous=.25,thoughtful=.2,relaxed=.35,excited=.1,serious=.05,bored=.05,confident=.35)
HALF = dict(playful=600,curious=600,competitive=600,mischievous=600,thoughtful=700,relaxed=1200,excited=240,serious=400,bored=420,confident=1200)       # seconds until half of it is gone
MOVES = dict(
    chat=dict(bored=-.12,excited=.02,relaxed=-.02),laugh=dict(playful=.13,confident=.04,serious=-.1,bored=-.1),question=dict(curious=.05,thoughtful=.02,bored=-.12),
    story=dict(curious=.13,bored=-.15),mean=dict(mischievous=.11,competitive=.1,relaxed=-.08),praise=dict(confident=.12,playful=.05),
    argue=dict(competitive=.12,confident=.05,mischievous=.06),deep=dict(thoughtful=.16,curious=.06,playful=-.05),loved=dict(curious=.1,playful=.08,bored=-.2),
    gift=dict(excited=.3,playful=.1,bored=-.4),raid=dict(excited=.45,confident=.1,bored=-.5,relaxed=-.2),
    unanswered=dict(bored=.07,mischievous=.05),quiet=dict(bored=.07,relaxed=.05,thoughtful=.03,excited=-.05),sad=dict(serious=.6,playful=-.25,mischievous=-.25,competitive=-.2,excited=-.3,bored=-.3),
    failed=dict(mischievous=.05,confident=-.05),won=dict(excited=.25,confident=.12,competitive=.08),lost=dict(competitive=.16,mischievous=.06),game=dict(competitive=.08,excited=.05,bored=-.15))
CLEAR = .14                      # so far above its rest a mood must be before it leads
AHEAD = .07                      # and so far before the one that leads now
STAYS = 90                       # seconds that a mood leads at least
SAVE = 60
# How she sounds. Small, and never named: a mood that is announced is acted
TONE = dict(playful='You are in a playful mood: light, quick, ready to spin a silly thought a little further.',curious='You are curious right now: you want to know exactly how things are.',
    competitive='You feel like winning right now: you do not let a point go easily.',mischievous='You are up to something right now: friendly, but not to be trusted completely.',
    thoughtful='You are thoughtful right now: a bit slower, one thought to its end, fewer jokes.',relaxed='You are relaxed right now: easy, short, nothing to prove.',
    excited='You are wide awake and excited right now: short sentences, quick.',serious='This is no moment for jokes. Speak plainly and warmly.',
    bored='You are a little bored right now, so you would like something to happen. Do not complain about it.',confident='You are very sure of yourself right now, and it amuses you.')
# Which ways of answering (persona.TONES) come more or less often
WAYS = dict(playful=dict(tease=1.4,literal=1.5,deal=1.2),curious=dict(curious=1.9,detail=1.3),competitive=dict(against=1.8,deal=1.5,proud=1.4,point=.5),mischievous=dict(tease=1.5,deal=1.5,robin=1.4,offended=1.2),
    thoughtful=dict(think=2.2,honest=1.6,opinion=1.4,tease=.5,literal=.5,expert=.5),relaxed=dict(answer=1.4,own=1.3,offended=.4),excited=dict(tease=1.1,think=.4),
    serious=dict(answer=2.,honest=2.,tease=.1,literal=.1,offended=.05,deal=.1,robin=.2,proud=.1,expert=.1,chat=.2,jealous=.05,machine=.1,further=.2,detail=.3),bored=dict(detail=1.5,further=1.4,chat=1.3),confident=dict(proud=1.6,expert=1.5,against=1.2))
WAIT = dict(playful=.92,curious=.95,mischievous=.92,excited=.85,bored=.85,thoughtful=1.1,relaxed=1.2,serious=1.5)       # how long she waits before she says something by herself
FACES = dict(playful='happy',curious='thinking',competitive='smug',mischievous='smug',thoughtful='thinking',relaxed='happy',excited='happy',serious='thinking',bored='thinking',confident='smug')
OLD = dict(energy='excited',amusement='playful',curiosity='curious',frustration='competitive',boredom='bored')       # the five values of 3.1

FADES = dict(thoughtful=.25,bored=.35,competitive=.4,serious=.5,mischievous=.5,playful=.6,curious=.5)          # Maya 6: a mood colours a few minutes and not the evening. On 1 January she was thoughtful for eleven minutes
def _half(k):
    from Brain import six
    return HALF[k]*(FADES.get(k,1.) if six.on() else 1.)
def _limit(x):
    return min(1.,max(0.,x))

class Mood:
    def __init__(self,values=None,at=None,keep=False):
        """keep: this is the real one, which is saved. A practice gets a copy."""
        self.values,self.at,self.keep = {**REST,**{k:_limit(float(v)) for k,v in (values or {}).items() if k in REST}},time.time() if at is None else at,keep
        self.name,self.since,self.cause,self.saved = '',0.,'',0.
        self.fade()
        self._lead()
    def copy(self):
        return Mood(self.values,self.at)
    def fade(self,now=None):
        now = time.time() if now is None else now
        past,self.at = max(0.,now-self.at),max(now,self.at)
        if past:
            for k,v in self.values.items():
                self.values[k] = REST[k]+(v-REST[k])*math.pow(.5,past/_half(k))
        return self.values
    def over(self,name):
        return self.values[name]-REST[name]
    def _lead(self):
        best = max(NAMES,key=self.over)
        mine = self.over(self.name) if self.name else 0.
        if self.name and mine<CLEAR*.6:
            self.name,mine = '',0.
        if best!=self.name and self.over(best)>=CLEAR and (best=='serious' or not self.name or self.over(best)-mine>=(AHEAD if self.at-self.since>=STAYS else AHEAD*3)):
            self.name,self.since = best,self.at
    def felt(self,what,now=None):
        """Something happened. An unknown word changes nothing."""
        self.fade(now)
        from Brain import six
        for k,by in MOVES.get(what,{}).items():
            if what=='quiet' and k=='thoughtful' and six.on():
                continue             # silence made her a philosopher
            room = 1-self.values[k] if by>0 else self.values[k]          # the further out it is already, the less it moves
            self.values[k] = _limit(self.values[k]+by*min(1.,room*2))
        if what in MOVES:
            self.cause = what
        self._lead()
        if self.keep and self.at-self.saved>SAVE:
            self.save()
    def save(self):
        from Brain import memory
        self.saved = self.at
        try:
            memory.state('mood',dict(values={k:round(v,3) for k,v in self.values.items()},at=self.at))
        except Exception:           # a full or locked file never costs her an answer
            pass
    def heard(self,text,now=None):
        """Somebody wrote or said this, and everybody may know it."""
        self.felt(kind(text),now)
    def event(self,what,now=None):
        self.felt('raid' if what=='raid' else 'gift',now)
    @property
    def strength(self):
        self.fade()
        self._lead()
        return round(_limit(self.over(self.name)/(1-REST[self.name])*1.3),2) if self.name else 0.
    # ---- what python/mood.py knows ----
    def __getitem__(self,key):
        self.fade()
        if key in self.values:
            return self.values[key]
        o = self.over
        return _limit(dict(energy=.5+.8*o('excited')+.3*o('competitive')-.5*max(0,o('relaxed'))-.3*o('serious')-.3*o('bored'),amusement=.4+o('playful')+.3*o('mischievous')-o('serious'),curiosity=.45+o('curious'),
            frustration=.15+.4*max(0,o('competitive')),boredom=.2+o('bored'))[key])
    def strong(self):
        return self.name if self.strength else ''
    def tone(self):
        from Brain import six
        return 'You are a little thoughtful: take one odd thought seriously, but keep it about a thing that one can touch.' if self.strong()=='thoughtful' and six.on() else TONE.get(self.strong(),'')
    def face(self,face):
        return FACES.get(self.strong(),face or 'happy') if face in ('happy','smug','') else face
    def ways(self):
        """How much more often each way of answering comes. It grows with the strength."""
        s = min(1.,self.strength*1.6)
        return {n:1+(w-1)*s for n,w in WAYS.get(self.name,{}).items()} if self.name else {}

DEEP = r"\b(?:why do (?:people|we|humans)|what if|meaning of|do you (?:ever )?(?:think|wonder)|i(?:'ve been| was| am|'m) (?:thinking|wondering)|philosoph\w+|the universe|conscious\w*|what is it like)\b"
ARGUE = r"\b(?:you(?:'re| are) wrong|that(?:'s| is) wrong|i disagree|no way|not true|prove it|i(?:'d| would) beat you|bet (?:you|i)|i win|i won|you lost|loser|challenge)\b"
def kind(text):
    """What sort of message this is, for MOVES."""
    import re
    import character
    import mood as old
    text = str(text)
    return ('sad' if character.sad(text) else 'laugh' if old.LAUGH.search(text) else 'mean' if old.MEAN.search(text) else 'argue' if re.search(ARGUE,text,re.I) else 'praise' if old.NICE.search(text)
        else 'deep' if re.search(DEEP,text,re.I) else 'question' if text.strip().endswith('?') else 'story' if old.STORY.search(text) else 'chat')

_me = None
def me():
    """Her mood, the one that goes on from show to show and at home."""
    global _me
    if _me is None:
        from Brain import memory
        old = memory.state('mood') or {}
        try:
            _me = Mood(old.get('values'),old.get('at'),True)
        except (TypeError,ValueError,AttributeError):
            _me = Mood(keep=True)
    return _me
def begin():
    """For python/mood.py at the start of a show: her mood, or for a practice a copy that is thrown away. None: switched off, so 3.1 takes its own."""
    if not Brain.on('mood'):
        return None
    import practice
    return me().copy() if practice.now else me()
def now():
    """The mood that counts at this moment, or None."""
    if not Brain.on('mood'):
        return None
    import mood as old
    import stage
    return old.now if stage.showing() and isinstance(old.now,Mood) else me()
def home(text):
    """Robin said this to her at home. Whatever is private, or might be, moves nothing."""
    import discreet
    m = now()
    if m and discreet.personal(text) is False:
        m.heard(text)
def pace():
    """How much longer or shorter she waits before she says something by herself."""
    m = now()
    return 1+(WAIT.get(m.name,1.)-1)*min(1.,m.strength*1.6) if m and m.strength else 1.
def reset():
    global _me
    _me = Mood(keep=True)
    _me.save()
    return _me
