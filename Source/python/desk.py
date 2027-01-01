"""Maya Studio: the page on which Robin runs Maya while she is on, and the few rules behind it that did not exist before.

Nothing in here thinks or speaks. director.py decides, stage.py says, voice.py hears, guard.py stops. This file holds what Robin chose, tells them about it,
writes down what became of each message, and shows it. Only the window of Robin gets it: nothing in here goes to a picture for viewers.

- How Robin is heard: usual, open, only with the name, only with the key, off, talking to viewers (she does not answer), private.
- What happens when Robin talks into her line: LOW she goes on and remembers it, MEDIUM she ends the sentence, HIGH she stops at the next breath, CRITICAL at once.
- The health log and "stop" are never held back by any of this.
"""
import asyncio
import contextlib
import json
import os
import re
import threading
import time
from collections import Counter,deque
import activity
import hearing
import places
import speech_gate
import stage

FILE = places.STATE/'desk.json'
# What a key does, and the key that it has at first. F11 and Mouse 4 have another job already: OBS saves a replay with F11, and Mouse 4 is the talk key
KEYS = dict(private='Ctrl+F8',deafen='F6',robin='F7',mute='F8',skip='F9',auto='F10',afk='Ctrl+F11',emergency='Ctrl+F12')
BASE = dict(wait=800,calm=100,talkover='finish',manual=False,keyonly=False,recap=False,when='show',afkscene='',talk='',talkmouse='Mouse4',keys=KEYS)
# The keyboard keys that can be the talk key, as pynput calls them. No letters: they would be written wherever the cursor is
TALK = ('caps_lock','insert','home','end','page_up','page_down','pause','scroll_lock','ctrl_r',*(f'f{n}' for n in range(2,25) if n not in (5,12)))
MICS = ('usual','open','name','key','off','viewers','private')
FACES = ('happy','laughing','smug','shocked','angry','blush','thinking','sad')
DRAFT = 20                       # seconds for Robin to look at a line before it is too old
HOLD = 30                        # seconds that words of Robin wait for the end of her line at most

_kept = None
deaf = private = False           # never kept: after a restart she hears Robin again
_muted = []                      # the microphones in OBS that private talk switched off. Only those come on again

# ---- what Robin chose ----

def choices():
    global _kept
    if _kept is None:
        _kept = dict(BASE,keys=dict(KEYS))
        try:
            old = json.loads(FILE.read_text('utf-8'))
            for k,v in old.items():
                if _fits(k,v):
                    _kept[k] = dict(KEYS,**v) if k=='keys' else v
        except (OSError,ValueError,AttributeError,TypeError):
            pass
    return _kept
def get(name):
    return choices()[name]
def _fits(name,value):
    if name=='wait':
        return type(value) is int and 500<=value<=2500
    if name=='calm':
        return type(value) is int and 40<=value<=250
    if name in ('manual','keyonly','recap'):
        return type(value) is bool
    if name=='talk':
        return value in ('','none',*TALK) or isinstance(value,str) and bool(own_key(value))
    if name=='talkmouse':
        return value in ('Mouse4','Mouse5','none')
    if name=='keys':
        return isinstance(value,dict) and all(k in KEYS and isinstance(v,str) and (not v or combo(v)) for k,v in value.items())
    return name=='talkover' and value in ('finish','stop') or name=='when' and value in ('show','always','off') or name=='afkscene' and isinstance(value,str) and len(value)<200
def put(name,value):
    if not _fits(name,value):
        raise ValueError('Invalid choice')
    now = choices()
    now[name] = dict(now['keys'],**value) if name=='keys' else value
    new = FILE.with_suffix('.new')
    try:
        new.write_text(json.dumps(now),'utf-8')
        os.replace(new,FILE)
    except OSError as exc:
        activity.event('desk','not kept / '+type(exc).__name__)
    if name in ('keys','when'):
        board.again.set()

def patience():
    """How much longer than usual she waits before Robin is finished. voice.py multiplies its pauses with it."""
    return get('wait')/800
def calm():
    """How long the quiet moments are before she starts by herself. 1 is as before."""
    return get('calm')/100
def key_only():
    import conversation
    return get('keyonly') and conversation.mode()[0]=='off'
def finishes():
    """Does she end her line when Robin talks into it?"""
    return get('talkover')=='finish'

def _session():
    return stage.session()
def _body():
    return stage.find('maya_vtuber')
def _main():
    import sys
    return next((m for n in ('__main__','main') if hasattr(m := sys.modules.get(n),'drop_waiting')),None)

def mic():
    """Which of MICS is on, from what really counts at this moment."""
    import conversation
    sess = _session()
    if private:
        return 'private'
    if deaf:
        return 'viewers'
    if not sess or not sess.voice.enabled:
        return 'off'
    return dict(on='open',auto='usual').get(conversation.mode()[0],'key' if get('keyonly') else 'name')

# ---- how much an interruption weighs ----

LOW,MEDIUM,HIGH,CRITICAL = 1,2,3,4
_SOFT = r"(?:(?:please|just|oh|ok(?:ay)?|no|now|hey|maya|can you|will you)[, ]+)*"
STOP = re.compile(rf"{_SOFT}(?:stop(?: (?:it|talking|that|speaking))?|shut (?:up|it)|(?:be |keep )?quiet|silence|hush|wait(?: (?:wait|a (?:second|sec|minute|moment)))*|hold on|enough|that'?s enough|emergency stop)(?:[, ]+(?:please|now|maya|stop|wait))*",re.I)
NOISE = re.compile(r"(?:(?:yeah|yes|yep|yup|okay|ok|o k|m+h*m*|mhm+|uh|uh huh|um+|hm+|ah+|oh|ha+|(?:ha ?)+|(?:he ?)+|lol|right|exactly|true|sure|nice|cool|wow|damn|oh my god|no way|i know|i see|got it)[ ,.!]*)+",re.I)
ATTENTION = re.compile(r"\bmaya\b|^(?:listen|look|hey|excuse me|no[, ]+(?:no|that|it|you|i)\b|actually|that'?s (?:wrong|not (?:right|true|what))|you'?re wrong|you got (?:it|that) wrong|not that|i said|i meant)\b",re.I)
QUESTION = re.compile(r"\?\s*$|^(?:(?:so|and|but|wait|okay|ok)[, ]+)*(?:what|why|how|who|when|where|which|do|does|did|is|are|was|were|would|could|can|should|have|has|will)\b",re.I)
def weight(words):
    """0: a noise that needs no answer. 1 to 4: LOW to CRITICAL."""
    flat = ' '.join(str(words or '').split()).strip(' .!,')
    if not flat:
        return 0
    bare = flat.strip('?')
    if STOP.fullmatch(bare):
        return CRITICAL
    if NOISE.fullmatch(bare):
        return 0
    return HIGH if ATTENTION.search(flat) else MEDIUM if QUESTION.search(flat) else LOW
AGAIN = re.compile(r"(?:(?:hey|ok(?:ay)?|maya)[, ]+)*(?:(?:you can )?(?:listen|hear me)(?: to me)?(?: again| now)+|start listening(?: again)?|undeafen(?: yourself)?|stop ignoring me)(?:[, ]+maya)?",re.I)

def hears(words):
    """May this sentence reach her while Robin talks to the viewers? The health log and every kind of stop always may."""
    import emergency
    return not deaf or hearing.urgent(words) or emergency.asked(words) or weight(words)==CRITICAL or bool(AGAIN.fullmatch(words.strip(' .!')))

# ---- words that she gets wrong ----

spoken = deque(maxlen=30)         # dict(id, text) of what she understood last, only here
_said = 0
def heard(words):
    global _said
    words = ' '.join(str(words).split())[:300]
    if words and not private and not hearing.urgent(words) and not (spoken and spoken[-1]['text']==words):
        _said += 1
        spoken.append(dict(id=_said,text=words))
_SMALL = frozenset('a an the i you he she it we they my your me is am are was were be to of in on at and or but so do did not no yes that this what who how for with up out'.split())
def pairs(was,right):
    """[(heard, meant)]: only the part that differs. A small word alone is never learned, or it would change in every sentence, so its neighbour comes along."""
    import difflib
    a,b = [re.findall(r"[\w'-]+",t) for t in (was,right)]
    if not a or not b:
        return []
    out = []
    for what,i,j,k,l in difflib.SequenceMatcher(None,[w.lower() for w in a],[w.lower() for w in b],autojunk=False).get_opcodes():
        if what=='equal':
            continue
        while j-i<1 or k==l or all(w.lower() in _SMALL or len(w)<3 for w in a[i:j]):
            if i and k:
                i,k = i-1,k-1
            elif j<len(a) and l<len(b):
                j,l = j+1,l+1
            else:
                break
        if j>i and l>k:
            out.append((' '.join(a[i:j]).lower(),' '.join(b[k:l])))
    return list(dict.fromkeys(p for p in out if p[0]!=p[1].lower()))
def teach(was,right):
    book = stage.find('speech_adapter')
    new = pairs(was,right)
    if not book or not new:
        return 'I see no difference between the two.'
    if any(hearing.urgent(h) or weight(h)==CRITICAL for h,_ in new):       # these must always work as they are
        return 'I keep "stop" and the words of the health log as they are, so I did not learn that one.'
    words = book._load_map()
    for h,m in new:
        words.pop(h,None)
        words[h] = m
    while len(words)>300:
        words.pop(next(iter(words)))
    book._save_map(words)
    return 'Learned: '+', '.join(f'"{h}" means "{m}"' for h,m in new)+'.'
def unteach(was):
    book = stage.find('speech_adapter')
    words = book._load_map() if book else {}
    if words.pop(was,None) is None:
        return ''
    book._save_map(words)
    return f'Forgotten: "{was}".'

_held,_waiter = [],None
def holding():
    """Robin said something into her line, and it is answered next. Until then she starts nothing new."""
    return bool(_held) or getattr(getattr(_session(),'voice',None),'taking',-1e9)>time.monotonic()
async def over(sess,version,words):
    """Robin talked while she did, and she did not stop for it. Now it is known what it was."""
    global _waiter
    import emergency
    if version!=sess.voice.input_version or not isinstance(words,str) or not words.strip():
        return
    if emergency.asked(words):
        return await sess.emergency()
    if hearing.urgent(words):
        return await sess.receive('speech',(version,words))
    if private:
        return await whisper(words)
    heard(words)
    if not hears(words):
        return note_robin(words,'you talk to the viewers')
    much = weight(words)
    if much==CRITICAL:
        note_robin(words,'she stops')
        return await hush(sess)
    if not much:
        return note_robin(words,'only a noise, she goes on')
    import conversation
    if conversation.mode()[0]=='off' and (key_only() or not re.search(r'\bmaya\b',words,re.I)):        # Robin wants the key, or the name, first. Only "stop" needs neither
        return note_robin(words,'you did not press the talk key' if key_only() else 'you did not say my name')
    note_robin(words,{LOW:'she ends her line first',MEDIUM:'after this sentence',HIGH:'at the next breath'}[much])
    if much>=MEDIUM:
        rest_of_line(sess)
    if much==HIGH:
        speech_gate.soften()
    _held.append((words,much))
    del _held[:-4]
    if not _waiter or _waiter.done():
        _waiter = asyncio.create_task(_later(sess))
def rest_of_line(sess):
    """The sentences behind the one that is heard now are not said."""
    main = _main()
    if main:
        main.drop_waiting()
    if sess.task and not sess.task.done():
        sess.voice.quiet = True              # and those that the brain is still writing. receive() switches it off again
async def _later(sess):
    began,calm_ = time.monotonic(),0
    try:
        while time.monotonic()-began<HOLD:
            busy = sess.voice.speaking() or sess.voice.playing or sess.recording or (sess.task and not sess.task.done() and not sess.voice.quiet)
            calm_ = 0 if busy else calm_+1
            if calm_>=3:                     # a breath of .15 s, or the next sentence just begins
                break
            await asyncio.sleep(.05)
        if not _held:
            return
        words,much = ' '.join(w.rstrip() for w,_ in _held),max(m for _,m in _held)
        _held.clear()
        said = sess.voice.input_version,words
        if much<HIGH:
            sess.voice.unasked = said            # no name was said, so receive() asks itself whether it was for her
        before = sess.voice.input_version
        await sess.receive('speech',said)
        if sess.voice.input_version==before:     # it was not for her, so the silence of rest_of_line ends here
            sess.voice.quiet = False
    finally:
        _held.clear()

async def hush(sess):
    """"Stop": silence, and nothing of what she was about to say comes back later."""
    _held.clear()
    speech_gate.stop()
    await sess.interrupt('spoken stop')
    sess.voice.quiet = True
    drop_plans()
    small = stage.find('small_talk')
    if small:
        small.rest()
    await sess.emit('log','Quiet.')
def drop_plans():
    import director
    for row in list(drafts.values()):
        row['answer'] = 'skip'
    if director.host:
        director.host.flow.more = False
        director.host.drop()
async def skip(sess):
    """Only this line. The show goes on."""
    speech_gate.stop()
    main = _main()
    if main:
        main.drop_waiting()
    drop_plans()
    if sess and sess.task and not sess.task.done():
        sess.task.cancel('skipped')
        with contextlib.suppress(asyncio.CancelledError,Exception):
            await sess.task
    return 'Skipped.'
def clear(sess):
    """Everything that waits. A gift keeps its thanks."""
    main = _main()
    if main:
        main.drop_waiting()
    drop_plans()
    line = getattr(_body(),'_CHAT_BUFFER',None)
    if line is not None:
        for row in [r for r in line.rows if _ordinary(r)]:
            line.rows.remove(row)
            ended(row,'skipped','you emptied the line')
    return 'The line is empty. Gifts still get their thanks.'
def _ordinary(row):
    import director
    return row.kind not in director.EVENTS or row.kind=='redeem'

# ---- a private word in the middle of a stream ----

WHISPER = """You are Maya, and Robin is streaming right now. Robin switched the microphone off for the viewers and says something only to you. You answer in writing, on Robin's own screen.
Answer exactly what Robin says, in one to three short plain sentences, in English, in your own relaxed and slightly cheeky voice. Help when it is a question. When you do not know something, say so. No stage directions."""
talk = deque(maxlen=12)          # (who, text). Only here, only until the private talk ends. No memory, no log and no show ever gets it
async def whisper(words):
    """Answer a private sentence on the page and nowhere else. It never goes through the show, so nothing of it can come up there."""
    talk.append(('Robin',words[:1000]))
    await send()
    rows = [dict(role='assistant' if who=='Maya' else 'user',content=text) for who,text in list(talk)[-8:]]
    try:
        text = await stage.ask([dict(role='system',content=WHISPER),*rows],temperature=.7,tokens=160,go_on=lambda:private)
        text = ' '.join(re.sub(r'<[^<>]*>',' ',text or '').split())[:800]
    except stage.Interrupted:
        return
    except Exception as exc:
        text = ''
        activity.event('desk','private answer / '+type(exc).__name__)
    if private:
        talk.append(('Maya',text or 'I have no answer right now. Is my brain running?'))
        await send()

def _obs():
    return stage.find('obs_tools')
def _mics():
    """Every source in OBS that takes a microphone, not only the first one."""
    studio = _obs()
    found = {i.get('inputName') for i in studio.ask('GetInputList',inputKind='wasapi_input_capture').get('inputs') or []}
    found |= {v for k,v in studio.ask('GetSpecialInputs').items() if k.startswith('mic') and v}
    return sorted(n for n in found|{studio.microphone()} if n)
def _open_mics():
    """(why it can not be known, or '', the microphones that viewers still hear). Blocking."""
    studio,tik = _obs(),stage.find('maya_tiktok_host')
    if stage.showing()=='tiktok' or tik and tik._studio():
        return 'TikTok LIVE Studio is open, and I can not see or mute your microphone there.',[]
    if not studio or not studio.status.get('on'):
        return 'OBS is not connected, so I can not check whether viewers hear you.',[]
    try:
        names = _mics()
        if not names:
            return 'I do not know which source in OBS is your microphone.',[]
        return '',[n for n in names if not studio.ask('GetInputMute',inputName=n).get('inputMuted')]
    except Exception as exc:
        return str(exc)[:160] or 'OBS did not answer.',[]
def _switch(names,off):
    """Returns the names that did not change."""
    left,studio = [],_obs()
    for n in names:
        try:
            studio.ask('SetInputMute',inputName=n,inputMuted=off)
        except Exception:
            left.append(n)
    return left
async def set_private(on):
    """Private only when OBS confirms that the microphone is off for viewers. Otherwise nothing changes and she says why."""
    global private,_muted
    sess,studio = _session(),_obs()
    if not on:
        if not private:
            return 'The private talk was over already.'
        private = False
        talk.clear()
        mine,_muted = _muted,[]
        if mine:
            left = await asyncio.to_thread(_switch,mine,False)
            return 'The private talk is over. '+(f'OBS did not switch this on again: {", ".join(left)}.' if left else 'Viewers hear you again.')
        return 'The private talk is over. Your microphone in OBS is still off, as it was before.'
    if private:
        return 'We are private already.'
    if studio and studio.status.get('on') and studio.shows_screen():
        return 'OBS shows your screen right now, so viewers could read my answers. Switch to another scene first.'
    why,mine = await asyncio.to_thread(_open_mics)
    if why:
        return why+' So I did not start a private talk.'
    if mine:
        await asyncio.to_thread(_switch,mine,True)
        why,still = await asyncio.to_thread(_open_mics)          # not believed, looked at
        if why or still:
            await asyncio.to_thread(_switch,mine,False)
            return 'OBS did not switch your microphone off, so I did not start a private talk.'
    private,_muted = True,mine
    if sess and not sess.voice.enabled:
        await sess.receive('micSet',True)
    return 'Private. Viewers do not hear you, and I answer here in writing.'

# ---- what became of each message ----

trail = deque(maxlen=60)         # dict(n, who, text, kind, where, state, why, at)
counts = Counter()
_n = 0
def _name(event):
    return stage.name(event.user.split(',')[0])[:40] if event.user else ''
def got(event,taken):
    """director.Lineup.add has decided."""
    global _n
    if event.kind=='task':
        return
    _n += 1
    counts['received'] += 1
    row = dict(n=_n,who=_name(event),text=str(event.text or '')[:200],kind=event.kind,where=stage.showing(),state='queued' if taken else 'ignored',why='' if taken else 'not for her, a link, a trick or too much at once',at=time.time())
    event.desk = row
    if not taken:
        counts['skipped'] += 1
    trail.append(row)
def ended(event,state,why=''):
    row = getattr(event,'desk',None)
    if not row or row['state'] in ('answered','ignored','expired','skipped','filtered'):
        return
    row.update(state=state,why=why)
    counts['answered' if state=='answered' else 'skipped'] += 1
def done(event,end):
    """stage.say told how it went."""
    if end in ('late','stopped') and not _ordinary(event):
        return                   # a gift goes back into the line
    ended(event,*dict(said=('answered',''),filtered=('filtered','my answer was not fit for a stream'),late=('skipped','there was no pause in time'),stopped=('skipped','I was interrupted'),nothing=('skipped','I had no good answer')).get(end,('skipped',str(end))))
def note_robin(words,why):
    import window
    last_words.append(dict(text='(personal)' if window._personal(words) else words[:160],why=why,at=time.time()))
last_words = deque(maxlen=8)

# ---- a line that Robin wants to see first ----

drafts = {}                      # number -> dict(text, to, until, answer)
_number = 0
async def look_first(text,to,must):
    """Manual mode. Returns (the text, or '' when it is not said, what Robin chose). Without an answer a line is dropped, and thanks for a gift are said."""
    global _number
    if not get('manual') or not watching or not stage.live():
        return text,''
    _number += 1
    row = drafts[_number] = dict(text=text,to=to,until=time.monotonic()+DRAFT,answer='')
    try:
        await send()
        while not row['answer'] and time.monotonic()<row['until'] and get('manual') and not stage.hushed():
            await asyncio.sleep(.1)
        if stage.hushed() or row['answer'] in ('skip','again'):
            return '',row['answer'] or 'skip'
        return (row['text'],row['answer']) if row['answer'] or must or not get('manual') else ('','late')
    finally:
        drafts.pop(_number if _number in drafts and drafts[_number] is row else next((k for k,v in drafts.items() if v is row),0),None)

# ---- how fast she is ----

class Clock:
    """Measured, never guessed. Each row keeps the last 40 values."""
    def __init__(self):
        self.rows = {k:deque(maxlen=40) for k in ('hear','token','sound','whole')}
        self.began = None
        self.spoke = None        # when her last sound ended, and the longest silence of this show
        self.silence,self.show = 0.,''
    def add(self,name,seconds):
        if 0<=seconds<300:
            self.rows[name].append(seconds)
    def turn(self):
        self.began,self.first,self.heard = time.monotonic(),True,True
    def token(self):
        if self.began and self.first:
            self.first = False
            self.add('token',time.monotonic()-self.began)
    def over(self):
        if self.began:
            self.add('whole',time.monotonic()-self.began)
    def sound(self,on):
        now = time.monotonic()
        if on and self.began and self.heard:
            self.heard = False
            if now-self.began<60:
                self.add('sound',now-self.began)
        if stage.showing()!=self.show:
            self.show,self.silence,self.spoke = stage.showing(),0.,None
        if on and self.spoke and self.show:
            self.silence = max(self.silence,now-self.spoke)
        if not on:
            self.spoke = now
    def told(self):
        out = {}
        for k,row in self.rows.items():
            if row:
                rows = sorted(row)
                out[k] = dict(last=round(row[-1],2),middle=round(rows[len(rows)//2],2),of=len(rows))
        return out
clock = Clock()
faults = Counter()
stats = {}                       # the last reading of the PC, from main.telemetry

# ---- OBS ----

sounds = []                      # dict(name, muted) of every source with a sound
frames = {}
def _look_obs():
    studio = _obs()
    rows = []
    for name in list(studio.inputs):
        try:
            rows.append(dict(name=name,muted=bool(studio.ask('GetInputMute',inputName=name).get('inputMuted'))))
        except studio.Refused:
            pass                 # a picture has no sound
    sounds[:] = rows
    now,run = studio.ask('GetStats'),studio.ask('GetStreamStatus')
    frames.clear()
    frames.update(fps=round(now.get('activeFps') or 0),cpu=round(now.get('cpuUsage') or 0,1),late=now.get('renderSkippedFrames') or 0,dropped=run.get('outputSkippedFrames') or 0,total=run.get('outputTotalFrames') or 0)

_scene_before = None             # the scene that Robin left when AFK switched it
async def _afk_scene():
    """Robin chose a scene for AFK: it comes with AFK and goes with it, unless Robin switched in between."""
    global _scene_before
    import hosting
    studio,want = _obs(),get('afkscene')
    away = hosting.away()
    if away and _scene_before is None:
        _scene_before = ''
        if want and studio and studio.status.get('on') and want in studio.scenes and studio.status.get('scene')!=want:
            _scene_before = studio.status.get('scene') or ''
            await asyncio.to_thread(lambda:studio.ask('SetCurrentProgramScene',sceneName=want))
    elif not away and _scene_before is not None:
        old,_scene_before = _scene_before,None
        if old and studio and studio.status.get('scene')==want and old in studio.scenes:
            await asyncio.to_thread(lambda:studio.ask('SetCurrentProgramScene',sceneName=old))

# ---- the page ----

watching = False
job = None
def _coming():
    """The line that is made already and not said yet."""
    import director
    host = director.host
    for row in (host and host.ahead,host and host.early):
        if row and row[1].done() and not row[1].cancelled() and not row[1].exception():
            out = row[1].result()
            out = out[0] if isinstance(out,tuple) else out
            if isinstance(out,dict) and out.get('line'):
                return str(out['line'])[:300]
    return ''
def _line():
    import director
    line = getattr(_body(),'_CHAT_BUFFER',None)
    now,out = time.monotonic(),[]
    for row in sorted(line.rows,key=line.score,reverse=True)[:20] if line is not None else ():
        direct = not _ordinary(row)
        out.append(dict(id=id(row),who=_name(row) or 'Maya',text=str(row.text or row.note or '')[:200],kind=row.kind,waits=round(now-row.at),
            rank='thanks' if direct else 'first' if getattr(row,'urgent',0)>=200 else 'for her' if director.Host.direct(row) else 'chat'))
    return out
def _quiet():
    """Why she says nothing, and what was repaired by itself."""
    import live_care,window
    told = live_care.health.told() if stage.showing() else {}
    return dict(told,window=bool(getattr(window.page,'deaf',False)),model=stage.model()[0])
def page():
    import conversation,hosting,window
    sess,studio,body = _session(),_obs(),_body()
    status = dict(getattr(studio,'status',None) or {})
    tik = stage.find('maya_tiktok_host')
    now = window.now.state()
    show = stage.showing()
    with contextlib.suppress(Exception):
        import director
        plan = director.host and director.host.wrote
    return dict(state=now,mic=mic(),deaf=deaf,private=private,mute=bool(sess and not sess.voice.output),paused=bool(getattr(body,'_CHAT_MUTED',False)),away=hosting.away(),show=show,showname=stage.SHOWS.get(show,''),hushed=stage.hushed(),
        robin=dict(known=bool(status.get('on') and studio.microphone()),muted=bool(status.get('muted'))),
        twitch=show in ('cohost','twitch'),tiktok=getattr(tik,'STATE','') ,obs=dict(on=bool(status.get('on')),scene=status.get('scene',''),live=bool(status.get('live')),recording=bool(status.get('recording')),scenes=list(getattr(studio,'scenes',()))[:40],sounds=sounds[:20] if status.get('on') else [],frames=dict(frames) if status.get('on') else {}),
        spoken=list(spoken),taught=[dict(was=k,right=v) for k,v in list(hearing.taught().items())[-40:]][::-1],ears=hearing.chosen(),
        says=window.now.number and speech_gate.now and speech_gate_text() or '',next=_coming(),drafts=[dict(id=k,text=v['text'],to=v['to'],left=max(0,round(v['until']-time.monotonic()))) for k,v in drafts.items()],
        line=_line(),trail=[dict(r,ago=round(time.time()-r['at'])) for r in list(trail)[-25:]][::-1],robinsaid=[dict(r,ago=round(time.time()-r['at'])) for r in last_words][::-1],talk=[dict(who=w,text=t) for w,t in talk],
        clock=clock.told(),counts=dict(counts),silence=round(clock.silence),pc={k:stats[k] for k in ('cpu','ram','ram_total','gpu','vram','vram_total','temp') if stats.get(k) is not None},
        quiet=_quiet(),set={k:v for k,v in choices().items()},keys=dict(on=board.on,taken=sorted({*board.taken,*board.clash}),clash=dict(board.clash),talk=talk_keys()),faces=FACES,can=dict(finish=not (sess and sess.voice.better())))
_text = ''
def speech_gate_text():
    return _text
def performance():
    told = clock.told()
    out = {}
    if 'sound' in told:
        middle = told['sound']['middle']
        out['answerTime'] = dict(value=middle,unit='s',level='green' if middle<4 else 'yellow' if middle<8 else 'red',sentence=f'From your words to her first sound, the middle of the last {told["sound"]["of"]} answers.')
    if clock.silence:
        out['longestSilence'] = dict(value=round(clock.silence),unit='s',level='green' if clock.silence<45 else 'yellow' if clock.silence<90 else 'red',sentence='The longest quiet stretch of this show.')
    if frames.get('total'):
        share = 100*frames['dropped']/frames['total']
        out['droppedFrames'] = dict(value=frames['dropped'],level='green' if share<1 else 'yellow' if share<5 else 'red',sentence=f'{share:.1f} % of this stream, counted by OBS.')
    out['errors'] = dict(value=sum(faults.values()),level='green' if not faults else 'yellow',sentence='Since she started. Only the kind of error is kept.')
    return out

async def send():
    import window
    wire = window.page
    if not watching or not isinstance(wire,window.Wire):
        return
    try:
        await wire.send('desk',page())
    except Exception as exc:
        faults['page'] += 1
        activity.event('desk','page / '+type(exc).__name__)

async def _run():
    turn = 0
    while True:
        await asyncio.sleep(.5)
        turn += 1
        try:
            await _afk_scene()
            studio = _obs()
            if turn%8==0 and watching and studio and studio.status.get('on'):
                await asyncio.to_thread(_look_obs)
            if private and turn%4==0:
                why,still = await asyncio.to_thread(_open_mics)
                if why or still:             # somebody switched the microphone on again, or nobody can tell any more
                    await _toast(await _leak())
            if turn%4==0 and watching:
                import window
                if isinstance(window.page,window.Wire):
                    await window.page.send('performance',performance())
            await send()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            faults[type(exc).__name__] += 1
async def _leak():
    global private,_muted
    private,_muted = False,[]
    talk.clear()
    return 'The private talk ended by itself: your microphone in OBS is on again, or OBS does not answer.'

def _ear(on,text,*rest):
    """Next to the one of the window: when her sound begins and ends."""
    global _text
    _text = text if on else ''
    clock.sound(on)
def start(keys=True):
    """With every page that connects."""
    global job,watching
    watching = False
    if speech_gate.ear and not getattr(speech_gate.ear,'desk',False):
        first = speech_gate.ear
        def both(*a):
            try:
                _ear(*a)
            finally:
                first(*a)
        both.desk = True
        speech_gate.ear = both
    if not job or job.done():
        job = asyncio.create_task(_run())
    board.start(asyncio.get_running_loop(),keys)

async def _toast(text):
    import window
    if text and isinstance(window.page,window.Wire):
        with contextlib.suppress(Exception):
            await window.page.send('deskSaid',str(text)[:400])

# ---- what a click or a key does ----

async def set_mic(name):
    global deaf
    import conversation
    sess = _session()
    if name not in MICS or not sess:
        raise ValueError('Unknown microphone')
    if name=='private':
        return await set_private(True)
    told = await set_private(False)+' ' if private else ''
    deaf = name=='viewers'
    if name=='viewers':
        return told+'Talk to your viewers. I do not answer you until you switch back. "Stop" still works.'
    if name=='off':
        await sess.receive('micSet',False)
        return told+'My ears are off.'
    conversation.mode(dict(open='on',usual='auto').get(name,'off'))
    put('keyonly',name=='key')
    await sess.receive('micSet',True)
    return told+dict(open='I listen all the time. You do not have to say my name.',usual='Say my name, and then you can go on without it for a moment.',name='I answer when you say: Hey Maya.',key='I answer only when you press the talk key.')[name]

async def _robin(want=None):
    """Robin's microphone for the viewers."""
    studio = _obs()
    if not studio or not studio.status.get('on'):
        return 'OBS is not connected. '+('On TikTok, mute yourself in LIVE Studio.' if stage.showing()=='tiktok' else 'I can not mute you there.')
    want = not studio.status.get('muted') if want is None else want
    if private and not want:
        return await set_private(False)
    return await studio.obs_set_mute('mic',bool(want))

async def act(what,value=None):
    """One click or one key. Returns a sentence for Robin, or ''."""
    global deaf,watching
    import hosting
    sess,body = _session(),_body()
    if what=='watch':
        watching = value is True
        return ''
    if what=='choose':
        (name,new), = value.items()
        if name=='keys':
            return _new_key(new)
        if name in ('talk','talkmouse'):
            return await _talk_key(name,new)
        put(name,new)
        return ''
    if not sess:
        return 'The window is not connected.'
    if private and what in ('start','end','afk','auto'):
        return 'End the private talk first.'
    if what=='emergency':
        import guard
        guard.stop_all()
        return 'Emergency stop.'
    if what=='skip':
        return await skip(sess)
    if what=='clear':
        return clear(sess)
    if what=='mic':
        return await set_mic(value)
    if what=='private':
        return await set_private(not private)
    if what=='deafen':
        return await set_mic('viewers') if not deaf else await undeafen()
    if what=='mute':
        on = not sess.voice.output
        await sess.receive('outputSet',on)
        return 'I can talk again.' if on else 'I am muted. I still listen and read.'
    if what=='robin':
        return await _robin()
    if what in ('pause','resume'):
        body.pause_maya_chat('true' if what=='pause' else 'false')
        if what=='pause':
            drop_plans()
        return 'I pause. The chat waits, and you can still talk to me.' if what=='pause' else 'I go on.'
    if what=='start' and value in STARTS:
        await sess.receive('question',STARTS[value])
        return ''
    if what=='end':
        await sess.receive('question','End your show')
        return ''
    if what=='auto':
        if hosting.away():
            return await back()
        import practice
        more = ''
        if practice.now and not practice.now.viewers and not practice.now.asked:
            practice.now.viewers = True      # a show without anybody is no practice for a show
            more = ' The practice viewers come too. To send them away, say: practice viewers off.'
        return (await _tool('host_alone',how='away') or '')+more
    if what=='afk':
        if hosting.away():
            await sess.receive('question',"I'm back")
            return ''
        if not stage.showing():
            return 'No show is running. Start the co-host, TikTok or practice first.'
        await sess.receive('question',"I'm going AFK")
        return ''
    if what=='topic' and isinstance(value,str) and value.strip():
        import director
        line = getattr(body,'_CHAT_BUFFER',None)
        if line is None or not stage.showing():
            return 'No show is running.'
        if stage.bad(value):
            return 'That is not fit for a stream.'
        row = director.task(f'Robin wants you to talk about this now: {json.dumps(value.strip()[:200],ensure_ascii=False)}. Start with it in your own words.')
        row.urgent = 250
        line.rows.append(row)
        return 'I take that up next.'
    if what=='teach' and isinstance(value,dict):
        row = next((r for r in spoken if r['id']==value.get('id')),None)
        right = ' '.join(str(value.get('text') or '').split())[:300]
        if not row or not right:
            return ''
        told = teach(row['text'],right)
        if told.startswith('Learned'):
            row.update(text=right,fixed=True)
        return told
    if what=='unteach' and isinstance(value,str):
        return unteach(value)
    if what in ('first','drop'):
        line = getattr(body,'_CHAT_BUFFER',None)
        row = next((r for r in line.rows if id(r)==value),None) if line is not None else None
        if not row:
            return 'That one is gone already.'
        if what=='first':
            row.urgent = 200
        else:
            line.rows.remove(row)
            ended(row,'skipped','you skipped it')
        return ''
    if what=='draft' and isinstance(value,dict) and value.get('id') in drafts:
        row = drafts[value['id']]
        new = ' '.join(str(value.get('text') or '').split())[:400]
        if new and new!=row['text']:
            row['text'] = new                    # stage.say checks it like every other line
        if value.get('do') in ('ok','skip','again'):
            row['answer'] = value['do']
        return ''
    if what=='sound' and isinstance(value,dict):
        studio = _obs()
        name = value.get('name')
        if not any(r['name']==name for r in sounds):
            return ''
        if private and name==studio.microphone():
            return 'End the private talk first.'
        told = await studio.obs_set_mute(name,value.get('muted') is True)
        await asyncio.to_thread(_look_obs)
        return told
    if what=='scene':
        studio = _obs()
        return await studio.obs_switch_scene(value) if studio and value in studio.scenes else 'That scene is gone.'
    if what=='face' and value in FACES:
        body.set_avatar_reaction(mood=value,gesture=dict(shocked='gasp',laughing='bounce',happy='nod',thinking='tilt',angry='shake').get(value,''),duration=4)
        return ''
    if what=='hear' and value in FACES:
        if stage.live() and not __import__('practice').now:
            return 'Not while viewers could hear it. Try it before the stream.'
        said = ''
        with contextlib.suppress(Exception):     # every mood with its sound, also when the last one was a moment ago
            import lumi_voice
            kv = stage.find('small_talk').her_voice()
            kv._LAST_LAUGH_TS = 0.
            lumi_voice._sounds.clear()
            always = type('Always',(),dict(random=staticmethod(lambda:0.)))
            said = lumi_voice.dress(LINES[value],value,always) if lumi_voice.on() else ''
        end = await stage.say(LINES[value],value,own=True,asked=True,answer=False,patience=3,**(dict(said=said) if said else {}))
        return '' if end=='said' else 'I could not say it: '+dict(late='something else is going on',stopped='it was stopped',nothing='my voice made no sound').get(end,end)+'.'
    raise ValueError('Unknown click')
STARTS = dict(twitch='Start co-hosting',tiktok='Connect TikTok',practice='Start practice mode with viewers')
LINES = dict(happy='Oh, that is lovely. This is me when I am happy.',laughing='No, stop, that is too good!',smug='I told you so. I am not even sorry.',shocked='Wait, what? You did what?',angry='That is the third time today, and I counted.',blush='You are making this very hard for me.',thinking='Hm. Let me think about that for a second.',sad='I really hoped that would work out.')

async def undeafen():
    global deaf
    deaf = False
    return 'I hear you again.'
async def _tool(name,**args):
    import inspect
    got = getattr(stage.find('maya_host'),name)(**args)
    return str(await got if inspect.isawaitable(got) else got)
async def back():
    """Robin takes over without a word of hers. "What did I miss" tells it."""
    import conversation,director,hosting
    from Brain import natural
    hosting.end()
    hosting.keep()
    if director.host:
        if natural.enabled():
            natural.floor_back(director.host)
        director.host.drop()
    conversation.drop()
    return 'The show is yours again. Ask me: what did I miss?'

# ---- keys that work in every program ----

MODS = dict(alt=1,ctrl=2,shift=4,win=8)
def combo(text):
    """(modifiers, key) as Windows wants them, or None. A letter needs two of Ctrl, Alt and Shift, so no usual shortcut is lost."""
    parts = [p.strip().lower() for p in str(text).split('+')]
    if not parts or not parts[-1] or len(set(parts))!=len(parts) or any(p not in ('ctrl','alt','shift') for p in parts[:-1]):
        return None
    mods,key = sum(MODS[p] for p in parts[:-1]),parts[-1]
    if m := re.fullmatch(r'f([1-9]|1\d|2[0-4])',key):
        n = int(m[1])
        return None if (mods,n) in ((0,12),(1,4),(0,1),(0,5)) else (mods,0x6F+n)          # F12 alone belongs to Windows, Alt+F4 closes a game, F1 and F5 are needed everywhere
    if re.fullmatch(r'[a-z0-9]',key) and len(parts)>=3:
        return mods,ord(key.upper())
    if m := re.fullmatch(r'num([0-9])',key):
        return (mods,0x60+int(m[1])) if mods else None
    return None
def _new_key(new):
    import guard
    (name,text), = new.items()
    if name not in KEYS or not isinstance(text,str):
        raise ValueError('Unknown key')
    if text:
        code = combo(text)
        if not code:
            return 'That key does not work here. Take F2 to F11, or a letter with Ctrl and Alt.'
        import voice
        if text.lower()==voice.talk_key() or code and code==own_key(voice.talk_key()):
            return text+' is your talk key.'
        if code in [combo(k) for k,_ in guard.KEYS.values()]:
            return text+' is one of my safety keys already.'
        other = next((k for k,v in get('keys').items() if k!=name and v and combo(v)==code),None)
        if other:
            return f'{text} is taken by "{NAMES[other]}".'
    put('keys',{name:text})
    return f'{NAMES[name]}: {text}.' if text else f'{NAMES[name]} has no key now.'
OWN = re.compile(r'key:([0-7]):(\d{1,3}):([^:<>]{1,24})')
def own_key(text):
    """(modifiers, key) of a talk key that Robin pressed on the page, or None. What is typed all day needs Ctrl, Alt or Shift with it."""
    m = OWN.fullmatch(text)
    if not m:
        return None
    mods,vk = int(m[1]),int(m[2])
    if vk in (0xA1,0xA3):
        return (0,vk) if not mods else None
    typed = 0x30<=vk<=0x39 or 0x41<=vk<=0x5A or vk in (0x08,0x09,0x0D,0x1B,0x20,0x2E) or 0x25<=vk<=0x28 or 0xBA<=vk<=0xE2 and vk!=0xDC
    usual = mods==2 and (0x41<=vk<=0x5A and chr(vk) in 'ACFNPRSTVWXYZ' or vk in (0x08,0x09,0x0D,0x20,0x2E)) or vk==0x1B or mods==1 and vk in (0x09,0x73,0x20)
    if not 0x08<=vk<=0xFE or vk in (0x10,0x11,0x12,0x14,0x5B,0x5C) or typed and mods in (0,4) or usual or (mods,vk) in ((0,0x7B),(0,0x74)):
        return None
    return mods,vk
async def _talk_key(name,new):
    import guard,voice
    if name=='talk' and isinstance(new,str) and OWN.fullmatch(new) and not own_key(new):
        label = new.split(':',3)[3]
        return f'{label} is needed for typing or by Windows. Hold Ctrl+Alt and press it, or take another key.'
    if not _fits(name,new):
        return 'That key does not work as a talk key. Take another one.'
    if code := own_key(new) if name=='talk' else None:
        label = new.split(':',3)[3]
        if other := next((k for k,v in get('keys').items() if v and combo(v)==code),None):
            return f'{label} is taken by "{NAMES[other]}". Remove it there first.'
        if code in [combo(k) for k,_ in guard.KEYS.values()]:
            return label+' is one of my safety keys.'
        if does := (await asyncio.to_thread(obs_uses)).get(code):
            return f'OBS uses {label} for "{does}", so one press would do both. Take another one.'
    if name=='talk' and new not in ('','none'):
        if other := next((k for k,v in get('keys').items() if v.lower()==new),None):
            return f'{new.upper()} is taken by "{NAMES[other]}". Remove it there first.'
        code = combo(new) if new.startswith('f') else None
        if code and (does := (await asyncio.to_thread(obs_uses)).get(code)):
            return f'OBS uses {new.upper()} for "{does}", so one press would do both. Take another one.'
    if new=='none' and (get('talkmouse') if name=='talk' else get('talk'))=='none':
        return 'Keep one of the two, or you could not call me with a key any more.'
    put(name,new)
    sess = _session()
    if sess and hasattr(sess.voice,'rebind'):
        await asyncio.to_thread(sess.voice.rebind)
        await sess.emit('talkKey',voice.spoken_key())
    return 'Your talk key: '+' or '.join(talk_keys())+'.'
def talk_keys():
    import voice
    return [*([voice.spoken_key()] if voice.talk_key() else []),*([get('talkmouse').replace('e','e ')] if get('talkmouse')!='none' else [])]
NAMES = dict(private='Private talk',deafen='Talk to viewers',robin='Your microphone for viewers',mute='Mute Maya',skip='Skip this line',auto='Maya hosts',afk='AFK',emergency='Emergency stop')

def obs_uses(folder=None):
    """{(modifiers, key): what OBS does with it}. OBS hears a key also when Windows gives it to somebody else, so one press would do both: that once put Robin live."""
    from pathlib import Path
    root,found = Path(folder) if folder else Path(os.environ.get('APPDATA') or '.')/'obs-studio'/'basic',{}
    for file in [*root.glob('profiles/*/basic.ini'),*root.glob('scenes/*.json')]:
        try:
            text = file.read_text(encoding='utf-8-sig',errors='replace')
        except OSError:
            continue
        for m in re.finditer(r'(?:OBSBasic\.(\w+)=)?(?:\{\s*"bindings":\s*\[)?\s*\{([^{}]*"key":\s*"OBS_KEY_(\w+)"[^{}]*)\}',text):
            mods = [n for n,k in (('Ctrl','control'),('Alt','alt'),('Shift','shift')) if re.search(rf'"{k}":\s*true',m[2])]
            if code := combo('+'.join([*mods,m[3]])):
                found[code] = re.sub(r'(?<=[a-z])(?=[A-Z])',' ',m[1] or 'something').lower()
    return found

class Board:
    """A thread that asks Windows for these keys, and gives them back when no show runs, so that they work as usual in other programs."""
    def __init__(self):
        self.again,self.on,self.taken,self.loop,self.thread = threading.Event(),False,set(),None,None
        self.clash = {}              # name -> what OBS does with that key. Such a key is not used
    def start(self,loop,keys=True):
        self.loop = loop
        if keys and os.name=='nt' and not self.thread:
            self.thread = threading.Thread(target=self._run,daemon=True,name='desk keys')
            self.thread.start()
    def wanted(self):
        when = get('when')
        return when=='always' or when=='show' and bool(stage.showing() or getattr(_obs(),'on_air',bool)())
    def press(self,name):
        """In the thread of the keys. The silence comes first and waits for nothing."""
        import guard
        activity.event('desk','key / '+name)
        if name=='emergency':
            return threading.Thread(target=guard.stop_all,daemon=True).start()
        if name=='skip':
            speech_gate.stop()
        if self.loop and not self.loop.is_closed():
            asyncio.run_coroutine_threadsafe(pressed(name),self.loop)
    def hold(self,user,have):
        """Register what is wanted now. have: number -> name, of those that Windows gave. Returns the new one."""
        for number in have:
            user.UnregisterHotKey(None,number)
        have,self.taken,self.clash = {},set(),{}
        if self.wanted():
            theirs = obs_uses()
            for number,(name,text) in enumerate(get('keys').items(),0x4E01):
                code = text and combo(text)
                if not code:
                    continue
                if code in theirs:
                    self.clash[name] = theirs[code]
                    continue
                if user.RegisterHotKey(None,number,code[0]|0x4000,code[1]):
                    have[number] = name
                else:
                    self.taken.add(name)
        self.on = bool(have)
        return have
    def _run(self):
        import ctypes
        from ctypes import wintypes
        user,msg = ctypes.windll.user32,wintypes.MSG()
        have,was = {},None
        while True:
            try:
                want = self.wanted()
                if want!=was or self.again.is_set():
                    self.again.clear()
                    was = want
                    have = self.hold(user,have)
                while user.PeekMessageW(ctypes.byref(msg),None,0,0,1):
                    if msg.message==0x0312 and msg.wParam in have:
                        self.press(have[msg.wParam])
            except Exception as exc:
                faults['keys'] += 1
                activity.event('desk','keys / '+type(exc).__name__)
                time.sleep(2)
            time.sleep(.03)
board = Board()

async def pressed(name):
    try:
        told = await act(name)
    except Exception as exc:
        faults['key'] += 1
        told = 'That key did not work: '+type(exc).__name__
    await _toast(told or NAMES[name])
    await send()

async def receive(data):
    """From the page: {what: value}, one at a time."""
    if not isinstance(data,dict) or len(data)!=1:
        return
    (what,value), = data.items()
    try:
        told = await act(what,value)
    except (ValueError,TypeError,AttributeError) as exc:
        faults['click'] += 1
        activity.event('desk',f'click {str(what)[:20]} / {type(exc).__name__}')
        told = 'That did not work.'
    await _toast(told)
    await send()
