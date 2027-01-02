"""How strongly each side of her shows: 23 traits from 0 to 100, and six presets that only Robin can choose.

One evening in numbers. A trait never decides what she says: it makes some ways of answering (persona.TONES, cheek.WAYS) and some things that she begins by herself (cheek.SEGMENTS) come
more or less often, and a preset moves the temperature of the brain a little. STREAM is how she is made, so with it every factor is 1. Who she is, what is private and what is never said stays the same in
all of them, and her voice is not touched by any of this.
"""
import activity

STREAM = dict(playfulness=95,mischief=90,confidence=90,curiosity=90,sarcasm=85,spontaneity=85,absurd=85,roasting=80,drama=75,affection=70,innocence=85,competitive=80,stubborn=75,awareness=90,
    comedy=95,disagreement=85,expressive=90,silliness=90,chaos=80,seriousness=20,formality=5,philosophy=5,assistant=5)
# What is different from STREAM. heat: how much freer the brain writes. begins: how often she starts something by herself. note: one sentence for her
PRESETS = dict(
    Stream=dict(heat=0.,begins=65,note=''),
    Normal=dict(playfulness=70,mischief=60,roasting=50,absurd=50,silliness=55,chaos=35,drama=45,innocence=50,seriousness=45,affection=70,heat=-.05,begins=50,note='Today you are easygoing: fun, but not every line has to be a joke.'),
    Chaotic=dict(absurd=100,silliness=100,chaos=100,spontaneity=100,innocence=100,drama=95,roasting=90,seriousness=8,heat=.08,begins=80,note='You are in a chaotic mood tonight: strange thoughts, sudden confessions, plans that nobody asked for. Still short, and still about what was said.'),
    Savage=dict(roasting=100,sarcasm=100,stubborn=95,disagreement=95,competitive=95,affection=45,seriousness=10,heat=.03,begins=65,note='Your tongue is extra sharp tonight. Deadpan, short and merciless, among friends.'),
    Wholesome=dict(affection=100,roasting=25,sarcasm=35,mischief=45,disagreement=45,stubborn=40,drama=50,chaos=35,seriousness=35,heat=-.05,begins=55,note='You are soft tonight: you like these people and it shows. Funny without hurting anybody.'),
    Serious=dict(playfulness=25,mischief=10,sarcasm=15,absurd=10,roasting=5,drama=10,innocence=5,competitive=25,silliness=10,chaos=5,affection=60,stubborn=35,comedy=25,spontaneity=35,seriousness=95,heat=-.3,begins=30,note='Be calm, clear and accurate now. No jokes, unless somebody begins one.'))
USUAL = 'Stream'
# way of answering or thing that she begins -> the traits behind it
LEANS = dict(insult=('roasting',),backhand=('roasting','sarcasm'),sorry=('roasting','innocence'),drag=('roasting','mischief'),comeback=('roasting','confidence'),tease=('roasting','playfulness'),robin=('mischief',),offended=('drama',),
    confess=('silliness','chaos'),innocent=('innocence','mischief'),scheme=('mischief','chaos'),absurd=('absurd','chaos'),deadpan=('comedy',),beat=('comedy',),drama=('drama',),stubborn=('stubborn','disagreement'),against=('disagreement',),literal=('absurd',),detail=('absurd',),
    expert=('confidence',),proud=('confidence',),deal=('competitive',),jealous=('drama',),machine=('awareness',),further=('absurd',),chat=('playfulness',),curious=('curiosity',),
    answer=('seriousness',),opinion=('confidence',),point=('affection',),honest=('affection','seriousness'),think=('seriousness',),own=('awareness',),
    confession=('silliness','chaos'),roast=('roasting',),plot=('mischief','chaos'),announcement=('chaos','drama'),thought=('absurd','chaos'),bit=('comedy',),school=('confidence','drama'),tiny=('drama','competitive'),life=('silliness','chaos'))

_now = {}
def _load():
    if 'name' not in _now:
        try:
            kept = dict(activity.query('SELECT key,val FROM prefs WHERE key IN (?,?)','personality_preset','personality_sharper'))
            _now['name'] = kept.get('personality_preset') if kept.get('personality_preset') in PRESETS else USUAL
            _now['sharper'] = max(-3,min(3,int(kept.get('personality_sharper') or 0)))
        except Exception:
            return dict(name=USUAL,sharper=0)
    return _now
def preset():
    return _load()['name']
def traits():
    """Her 23 numbers at this moment."""
    row = _load()
    out = {**STREAM,**{k:v for k,v in PRESETS[row['name']].items() if k in STREAM}}
    for k in ('sarcasm','roasting'):
        out[k] = max(0,min(100,out[k]+15*row['sharper']))
    if row['name']!='Serious':
        from Brain import growth
        for k,v in growth.traits().items():          # what Robin's own marks taught her, at most 8 points
            out[k] = max(0,min(100,out[k]+v))
    return out
def _write(**rows):
    """activity.save() only takes numbers, and the name of a preset is none."""
    for k,v in rows.items():
        activity.query('INSERT OR REPLACE INTO prefs VALUES (?,?)',k,v)
def choose(name):
    """Robin takes a preset. Only the slider for how often she begins something moves with it, and never the one for her voice."""
    import Brain
    if name not in PRESETS:
        raise ValueError(name)
    _now.update(name=name,sharper=0)
    _write(personality_preset=name,personality_sharper=0)
    Brain.set_slider('initiative',PRESETS[name]['begins'])
    return name
def sharper(by):
    """"Increase your sarcasm", "be less mean": one step."""
    row = _load()
    _now.update(name=row['name'],sharper=max(-3,min(3,row['sharper']+by)))
    _write(personality_sharper=_now['sharper'])
    return traits()['sarcasm']
def reset():
    _now.clear()

def factor(way,mine=None):
    """How much more or less often this way comes than in a usual stream: 0.05 to 3."""
    mine = mine or traits()
    rows = [mine[t]/max(1,STREAM[t]) for t in LEANS.get(way,())]
    from Brain import growth
    f = growth.way(way)          # a little more or less, from many shows, see growth.py
    if not rows:
        return f
    for r in rows:
        f *= r**(1.6 if r<1 else 1.)
    return max(.05,min(3.,f))
def heat():
    return PRESETS[preset()]['heat']
def note():
    return PRESETS[preset()]['note']

# What the brain may do for each kind of answer: (temperature, top_p). Measured limits of the small ones are in BRAINS
PROFILES = dict(serious=(.55,.9),fact=(.45,.9),talk=(.88,.92),banter=(.95,.95),comedy=(1.,.95),story=(.95,.95))
BRAINS = (('gemma',dict(top_k=64),1.,1.08),('qwen3:8b',dict(top_k=30),.85,.8),('qwen',dict(top_k=40),1.,1.),('maya-brain',dict(top_k=40),1.,1.),('llama',dict(top_k=40),.95,.9))      # (name begins with, more options, factor, highest temperature)
def style(kind,brain):
    """(temperature, options) for one answer. The size of the context is never touched, or Ollama would load the model again."""
    warm,top = PROFILES.get(kind,PROFILES['talk'])
    name = brain.rsplit('/',1)[-1].lower()
    more,by,most = next(((o,f,m) for n,o,f,m in BRAINS if name.startswith(n)),({},1.,.95))
    warm = warm*by+(heat() if kind not in ('serious','fact') else min(0.,heat()))
    return round(max(.2,min(most,warm)),2),dict(top_p=top,min_p=.05,repeat_penalty=1.08,**more)
