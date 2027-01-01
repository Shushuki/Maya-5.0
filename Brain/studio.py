"""Local show controls. No raw chat, screenshots or model-generated profile text."""
import re, time
from collections import deque
from difflib import SequenceMatcher
import Brain
from Brain import memory

from Brain import personality
OLD = {'Calm':(15,20,35),'Balanced':(50,50,50),'Playful':(75,70,65)}
CONTROLS = ('sarcasm','initiative','delivery')
OPTIONS = ('natural','director','interests','humour','mood','character','recognition','review','markers','scoreboard')
recent = deque(maxlen=8)
marks = deque(maxlen=12)
skipped = 0

def begin():
    global skipped
    skipped = 0
    recent.clear()
    marks.clear()

def repeated(line):
    if not Brain.on('review'):
        return False
    words = re.findall(r"\w+",line.casefold())
    if len(words)<5:
        return False
    return any(SequenceMatcher(None,words,prior,autojunk=False).ratio()>=.84 for prior in recent)

def reject(line):
    global skipped
    if repeated(line):
        skipped += 1
        return True
    return False

def delivered(line):
    from Brain import show_report
    show_report.line(line)
    if Brain.on('review'):
        recent.append(re.findall(r"\w+",line.casefold())[:100])

def mark(kind):
    if kind in ('Audience laughter','Raid','Personal best','Victory','Defeat','Race finished','Lap time','Game over','Checkpoint') and Brain.on('markers'):
        marks.appendleft(time.strftime('%H:%M:%S')+'   '+kind)

def panel(change=None):
    if change is not None:
        if type(change)!=dict or len(change)!=1:
            raise ValueError('Invalid control')
        key,value = next(iter(change.items()))
        if key=='preset' and isinstance(value,str) and value in personality.PRESETS:
            personality.choose(value)
        elif key=='preset' and isinstance(value,str) and value in OLD:
            for k,v in zip(CONTROLS,OLD[value]):
                Brain.set_slider(k,v)
        elif key in OPTIONS and type(value)==bool:
            Brain.switch(key,value)
            if not value and key=='markers':
                marks.clear()
            if not value and key=='review':
                recent.clear()
        elif key in CONTROLS and type(value)==int and 0<=value<=100:
            Brain.set_slider(key,value)
        elif key=='clear' and value is True:
            marks.clear()
        else:
            raise ValueError('Unknown setting')
    return dict(options={k:Brain.on(k) for k in OPTIONS},levels={k:Brain.slider(k) for k in CONTROLS},
                marks=list(marks),skipped=skipped,presets=list(personality.PRESETS),preset=personality.preset(),traits=personality.traits())

def speed():
    return round(.95+(Brain.slider('delivery')-50)*.003,3)

def visitor(event,save=False):
    """Count answered days for a matching Twitch login and numeric account ID."""
    import practice, stage, chronicle
    if (event.kind!='chat' or event.owner or event.first and not save or practice.now or
        not Brain.on('recognition') or stage.showing()!='twitch' or not chronicle.on_air()
        or not re.fullmatch('[0-9]{1,25}',str(event.uid)) or not re.fullmatch(r'[A-Za-z0-9_]{1,25}',event.user)
        or memory.refuses('viewer','Returning viewer','heard',memory.PUBLIC)):
        return ''
    today = time.strftime('%Y-%m-%d')
    row = next((r for r in memory.find('viewer',who=event.user)
                if r.get('account')==str(event.uid) and r['space']==memory.PUBLIC),None)
    if row and row.get('day')==today:
        return ''
    if save:
        if row:
            memory.change(row,day=today,days=row.get('days',1)+1,at=time.time())
        else:
            memory.keep('viewer','Returning viewer',who=event.user,origin='heard',
                        account=str(event.uid),day=today,days=1,space=memory.PUBLIC)
    return ' (returning viewer, welcome them back briefly if appropriate)' if row else ''

RESULTS = [
    (r'personal best|new record','Personal best','That looks like a new personal best.'),
    (r'victory|you win|winner','Victory','That looks like a win!'),
    (r'defeat|you lose','Defeat','Looks like a defeat. Ready for another try?'),
    (r'race (?:finished|complete)','Race finished','Looks like the race is over.'),
    (r'game over','Game over','Game over. One more run?'),
    (r'checkpoint reached','Checkpoint','Looks like a checkpoint.'),
]
def result(label):
    """Map a single screen label to fixed words. Nothing else can be read aloud."""
    if not isinstance(label,str) or len(label)>60:
        return '',''
    value=' '.join(label.lower().split()).strip('!. ')
    for pattern,kind,phrase in RESULTS:
        if re.fullmatch(pattern,value):
            return kind,phrase
    m=re.fullmatch(r'(?:last |best )?lap(?: time)?[: ]+([0-9]{1,2}):([0-5][0-9])[.,]([0-9]{1,3})',value)
    if m:
        minutes,seconds,part=m.groups()
        return 'Lap time',f'The lap display looks like {int(minutes)}:{seconds}.{part}.'
    return '',''
