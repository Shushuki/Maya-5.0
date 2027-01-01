"""The line between the program and the window of Maya 5.0 (interface/maya4). What the window understands stands in interface-src/maya4/CONNECT.md.

The program keeps speaking its own words (Session.emit); Wire turns them into the words of the window. It adds what the old page never got: how loud
she is at this moment, where a sentence begins and ends, her mood, what she is for right now, and what is private.
Nothing in here decides anything, and nothing in here can hold her voice back: a problem of the window stays a problem of the window.

Private: text with that mark is only shown after a click. While viewers could see the PC, everything is hidden except what they hear anyway.
"""
import asyncio
import contextlib
import contextvars
import sys
import time

import speech_gate

covered = False                                # a click of Robin: others can see this screen, for example in a call. OBS is noticed by itself
page = None                                    # the Wire of the open window
watchers = set()                               # /ws/stream: only state, mood, level and what viewers may read, for a picture in OBS
overlay = dict(subs=True,lines=True,cards=True,board=True)           # what that picture shows. Robin's sentences change it, see plugins/stream_studio.py
heard_by_all = contextvars.ContextVar('heard_by_all',default=False)      # stage.say sets it: viewers hear this line, so it is no secret

BASE = {'standing by':'idle','thinking':'thinking','planning':'thinking','writing':'thinking','translating':'thinking','working':'executing',
        'looking':'researching','searching':'researching'}
MOODS = dict(happy='smile',laughing='amused',smug='sarcastic',shocked='surprised',angry='annoyed',blush='smile',thinking='curious',sad='empathetic')
FELT = dict(energy='excited',amusement='amused',curiosity='curious',frustration='annoyed',boredom='bored',tired='relaxed')
AFTER = .55                                    # a breath between two sentences is not the end of speaking

def _find(name):
    return sys.modules.get('jarvis_plugin_'+name)

class Now:
    """What the lines of light show."""
    def __init__(self):
        self.base,self.record = 'idle',False
        self.until = 0.                        # her voice was heard until about now
        self.flash = '',0.                     # interrupted or error, for a moment
        self.sent = None
        self.mood = self.mode = None
        self.number,self.line = 0,None         # the sentence that is heard
    def state(self,now=None):
        now = time.monotonic() if now is None else now
        if speech_gate.now or now<self.until:
            return 'speaking'
        if self.record:
            return 'listening'
        if self.flash[0] and now<self.flash[1] and self.base=='idle':
            return self.flash[0]
        return self.base
now = Now()

def level(at=None):
    """How loud she is at this moment, 0 to 1, from the sound that is being played."""
    playing = speech_gate.now
    if not playing:
        return 0.
    import numpy as np
    samples,rate,since = playing
    n = int(((time.monotonic() if at is None else at)-since)*rate)
    part = np.asarray(samples[max(0,n-int(rate*.03)):n+int(rate*.03)],dtype=float)
    if not part.size:
        return 0.
    if part.ndim>1:
        part = part.mean(axis=1)
    return round(min(1.,float(np.sqrt((part*part).mean()))*3.4),3)

def mood():
    """Her mood with its strength. The face of the line she says now goes first, then what built up during the show. At rest it is neutral."""
    body = _find('maya_vtuber')
    if body and time.monotonic()<getattr(body,'_MOOD_UNTIL',0) and (name := MOODS.get(getattr(body,'_TARGET_MOOD',''))):
        return dict(name=name,strength=.7)
    felt = getattr(sys.modules.get('mood'),'now',None)
    from Brain import mood as ten
    if felt := ten.now() or felt:
        if isinstance(felt,ten.Mood):
            return dict(name=felt.strong() or 'neutral',strength=round(felt.strength,1))
    if felt and (key := felt.strong()):
        import mood as rules
        off = abs(rules.REST['energy']-felt['energy']) if key=='tired' else felt[key]-rules.REST[key]
        return dict(name=FELT.get(key,'neutral'),strength=round(min(1.,off*1.6),1))
    return dict(name='neutral',strength=0)

def mode():
    """What she is for right now, and whether somebody else could see the PC."""
    import stage
    import team
    show = stage.showing()
    studio = _find('obs_tools')
    air = bool(studio and studio.on_air())
    record = bool((getattr(studio,'status',None) or {}).get('recording') or getattr(studio,'_seen_recording',False) is True) if studio else False
    playing = bool(team.gaming)
    small = _find('small_talk')
    name = show if show in ('practice','cohost') else 'cohost' if show=='tiktok' else 'host' if show else 'gaming' if playing else 'quiet' if small and not small.on() else 'companion'
    return dict(name=name,streaming=air,recording=record,cover=covered,hide=bool(covered or air or record or show and show!='practice'),gaming=playing)
MODES = ['companion','practice','quiet']       # those that a click can start. The others show when they run
def sentences(want,is_now):
    """The commands that bring her from one mode to another: the same words that Robin can say."""
    import activity
    if want==is_now:
        return []
    talks = activity.preferences().get('small_talk',True)      # how it is outside of practice
    return (['stop practice'] if is_now=='practice' else [])+{'practice':['start practice'],'quiet':['small talk off'] if talks else [],'companion':['small talk on'] if not talks else []}[want]

def _words(card):
    """The text of a visualizer card."""
    rows = [str(p) for p in card.get('points') or ()]
    for item in card.get('items') or ():
        if isinstance(item,dict):
            rows.append(' · '.join(str(item[k]) for k in ('title','name','price','rating','source') if item.get(k)))
    text = str(card.get('text') or '').strip()
    return '\n'.join(([text] if text else [])+rows+([str(card['reason'])] if card.get('reason') else []))[:3000]
SHOWN = ('card','brief','compare')             # kinds of cards that are only text
def tool(card):
    """A result as the window shows it, or None. What it can't show it says so."""
    if not isinstance(card,dict) or card.get('loading') or not (card.get('title') or card.get('city')):
        return None
    text = _words(card)
    if card.get('mode') not in SHOWN and not text:
        text = 'This picture is only in the classic window for now. You find it in Settings.'
    return dict(name=str(card.get('title') or 'Weather '+str(card['city']))[:140],text=text,icon='globe' if card.get('url') else 'check')

def hidden():
    try:
        return mode()['hide']
    except Exception:
        return True
def clock(data):
    """What others may see of the health log: a clock that runs, and not one word. Robin can stop it as always."""
    return dict(timer=data.get('timer')) if isinstance(data,dict) and hidden() else data

class Classic:
    """The socket of the window of 3.1. It gets everything as before, but while others can see it the clock has no words there either."""
    def __init__(self,ws):
        self.ws = ws
    @property
    def closed(self):
        return self.ws.closed
    async def send(self,kind,data=None):
        if kind=='mode' and not self.ws.closed:
            await self.ws.send_json(dict(kind='cover',data=data['hide']))
    async def send_json(self,packet):
        kind,data = packet['kind'],packet.get('data')
        if kind=='tracker':
            packet = dict(packet,data=clock(data))
        elif hidden() and (kind=='partial' or kind=='log' and 'health' in str(data).lower()):
            packet = dict(packet,data='')
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(self.ws.send_json(packet),3)

class Wire:
    """Takes the place of the socket in Session."""
    PATIENCE = 2.                              # seconds. A window that is hidden or busy reads nothing, and her show must not wait for it
    REST = 3.                                  # then nothing is sent for a while, and one packet tries whether it reads again
    def __init__(self,ws):
        self.ws,self.last,self.steps,self.cards = ws,None,None,{}
        self.lock = asyncio.Lock()
        self.deaf,self.again,self.lost,self.kept = False,0.,0,{}
    @property
    def closed(self):
        return self.ws.closed
    async def send(self,kind,data=None):
        """Never waits longer than PATIENCE. On 1 January 2027 the window stopped reading twice during a live, each send() waited for ever, and with it her whole show."""
        if self.deaf and kind in ('tracker','care','approval','guard','mic','output','mode'):
            self.kept[kind] = data             # these tell how something is, so the last one is sent again as soon as the window reads
        if self.deaf and (time.monotonic()<self.again or kind in ('desk','performance','tiktok')):
            self.lost += 1
            return
        async def go():
            async with self.lock:
                if not self.ws.closed:
                    await self.ws.send_json(dict(kind=kind,data=data))
        try:
            await asyncio.wait_for(go(),.3 if self.deaf else self.PATIENCE)
        except asyncio.TimeoutError:
            self.lost += 1
            self.again = time.monotonic()+self.REST
            if not self.deaf:
                self.deaf = True
                if kind in ('tracker','care','approval','guard','mic','output','mode'):
                    self.kept[kind] = data
                _note('the window does not read, so she goes on without it')
            return
        if self.deaf:
            self.deaf = False
            _note(f'the window reads again, {self.lost} packets were left out')
            self.lost = 0
            _loose(('state',now.state()))
            kept,self.kept = self.kept,{}
            for row in kept.items():
                if row[0]!=kind:
                    _loose(row)
    async def hello(self,user,mic,sound):
        now.mode,now.mood = mode(),mood()
        import places
        await self.send('hello',dict(version=places.VERSION,user=user,state=now.state(),mood=now.mood,mode=now.mode,modes=MODES,mic=mic,sound=sound,pages=['care'] if _find('seizure_tracker') else []))

    async def send_json(self,packet):
        kind,data = packet['kind'],packet.get('data')
        if kind=='tracker':                    # the health log first, and as it is, unless others look
            return await self.send(kind,clock(data))
        mark = dict(public=heard_by_all.get())
        if kind=='state':
            now.base = BASE.get(str(data or '').lower(),'thinking' if data else 'idle')
            return await show()
        if kind=='record':
            now.record = bool(data)
            return await show()
        if kind=='playing':
            return                             # the sound itself tells it
        if kind=='level':
            if now.record:
                await self.send('level',data)
            elif data and not speech_gate.now: # one of the older voices
                now.until = time.monotonic()+AFTER
                await self.send('level',data)
            return
        if kind=='user':
            now.flash = '',0.
            import recollect
            self.last = private = _personal(data) and not recollect.open_talk(str(data))
            return await self.send(kind,dict(text=data,private=private,**mark))
        if kind=='start':
            return await self.send(kind,dict(text=data,private=bool(self.last) and not mark['public'],**mark))
        if kind=='token':
            return await self.send(kind,dict(text=data,private=bool(self.last) and not mark['public'],**mark)) if data else None
        if kind=='reminder':
            return await self.send(kind,dict(text=data,private=_personal(data),**mark))
        if kind=='visualizer':
            if isinstance(data,dict) and data.get('loading'):
                now.base = 'researching'
                return await show()
            if (card := tool(data)) and self.cards.get(data.get('id'))!=card['text']:       # a card is sent again when a picture of it is ready
                self.cards = {data.get('id'):card['text']}
                await self.send('tool',dict(card,private=bool(self.last)))
            return
        if kind=='task':
            return await self.task(data)
        if kind=='approval':
            return await self.send(kind,dict(data,private=True) if data else None)
        if kind in ('log','partial'):
            if kind=='log' and str(data).startswith('Practice') and not (now.mode or {}).get('hide'):       # the pretend chat, to read beside her answers. Never kept
                await self.send('practice',str(data)[:400])
            return await self.send(kind,data if not (now.mode or {}).get('hide') else '')
        if kind in ('mic','output','guard','tiktok'):
            return await self.send(kind,data)
        if kind=='stats' and isinstance(data,dict) and 'vram' in data:
            return await self.send('stats',{k:data[k] for k in ('vram','vram_total') if k in data})
        if kind=='provider' and isinstance(data,dict) and 'local' in data:
            return await self.send('provider',dict(local=data.get('local')))
        if kind=='obs':
            await tell_mode()
        # everything else belongs to a panel of the classic window
    async def task(self,data):
        """A plan of several steps: one card for each step that is ready."""
        if not data:
            self.steps = None
            return
        done = [s['do'] for s in data['steps'] if s['state']=='done']
        old,self.steps = self.steps or (data['title'],0),(data['title'],len(done))
        if old[0]==data['title'] and len(done)>old[1]:
            await self.send('tool',dict(name=data['title'],text=f'Step {len(done)} of {len(data["steps"])} is ready: {done[-1]}',icon='check',private=bool(self.last)))

def _personal(text):
    try:
        import discreet
        return discreet.by_words(str(text)) is True
    except Exception:
        return True                            # better one line too many behind a click

def _note(what):
    with contextlib.suppress(Exception):
        import activity
        activity.event('window',what)

async def _all(kind,data):
    if watchers:
        await _to_viewers(kind,data)
    if page:
        with contextlib.suppress(Exception):
            await page.send(kind,data)

async def show():
    """Tell the state, when it is another one."""
    state = now.state()
    if state!=now.sent:
        now.sent = state
        await _all('state',state)

async def cover(on):
    global covered
    covered = bool(on)
    await tell_mode()

async def tell_mode():
    new = mode()
    if new!=now.mode:
        now.mode = new
        if page:
            await page.send('mode',new)

_switching = None
def switch(session,name):
    """A click on a mode: the same as saying the sentences, one after the other. Stop keeps working meanwhile."""
    global _switching
    if _switching and not _switching.done():
        return
    async def go():
        for words in sentences(name,mode()['name']):
            await session.receive('question',words)
            if session.task:
                await asyncio.wait([session.task],timeout=30)
        await tell_mode()
    _switching = asyncio.create_task(go())

def _loose(what):
    """Send something from code that can't wait."""
    wire,loop = page,_loop
    if wire and loop and not loop.is_closed():
        async def send():
            with contextlib.suppress(Exception):
                await wire.send(*what)
        asyncio.run_coroutine_threadsafe(send(),loop)

def private():
    """The answer that stands there now is private after all: it was spoken as one."""
    if page:
        page.last = True
        _loose(('private',None))
def failed():
    now.flash = 'error',time.monotonic()+2.6
def done():
    _loose(('done',None))

def _viewers(line):
    """A subtitle for the picture in OBS: only what viewers hear anyway, nothing personal, and nothing while Robin wants privacy."""
    import stage
    if not watchers or not _loop or _loop.is_closed():
        return
    if not line or line.get('on') and (stage.private or stage.hushed() or not overlay['subs'] or not line['text'].strip() or _personal(line['text']) or stage.bad(line['text'])):
        line = dict(id=now.number,on=False)
    asyncio.run_coroutine_threadsafe(_to_viewers('subtitle',line),_loop)

_slow = {}
async def _to_viewers(kind,data):
    async def one(ws):
        with contextlib.suppress(Exception):
            await asyncio.wait_for(ws.send_json(dict(kind=kind,data=data)),2)
    for ws in [w for w in watchers if _slow.get(id(w),0)<time.monotonic()]:
        began = time.monotonic()
        await one(ws)
        if time.monotonic()-began>1.9:         # a picture in OBS that reads nothing. It gets another chance later
            _slow.clear()
            _slow[id(ws)] = time.monotonic()+20

def card(event,test=False):
    """Who raided, subscribed or gave something, for a few seconds in the picture in OBS. Not in practice, and nothing while Robin wants privacy."""
    import practice,stage
    if not watchers or not _loop or _loop.is_closed() or not overlay.get('cards',True) or stage.private or stage.hushed() or practice.now and not test:
        return False
    n = max(0,int(event.amount or 0))
    text = dict(raid=f'brings {n} {"person" if n==1 else "people"}' if n else 'comes over with a raid',sub='subscribed',gift=f'gives {n} subs' if n>1 else 'gives a sub',bits=f'cheers {n} bits').get(event.kind)
    if not text:
        return False
    who = stage.name(event.user)
    asyncio.run_coroutine_threadsafe(_to_viewers('card',dict(name=who[:1].upper()+who[1:],text=text,kind=event.kind)),_loop)
    return True

GOALS = ('follower_goal','subscriber_goal','stream_goal')
def public_card(kind,name='',current=0,target=0,label='',test=False):
    """A new follower or a goal, in the same row as the thank-you cards. Only checked words and numbers get there, never the event itself."""
    import practice,stage
    if not watchers or not _loop or _loop.is_closed() or not overlay.get('cards',True) or stage.private or stage.hushed() or practice.now and not test:
        return False
    if kind=='follow':
        who = stage.name(str(name)[:60])
        if not str(name or '').strip() or not who or stage.bad(who):
            return False
        data = dict(kind=kind,name=who[:1].upper()+who[1:])
    elif kind in GOALS and all(type(n) is int and 0<=n<=9999999 for n in (current,target)) and target:
        label = ' '.join(str(label or '').split())[:60]
        if label and (stage.bad(label) or _personal(label)):
            return False
        data = dict(kind=kind,current=current,target=target,label=label)
    else:
        return False
    asyncio.run_coroutine_threadsafe(_to_viewers('publicCard',dict(data,test=test is True)),_loop)
    return True
def clear_cards():
    """Privacy, a stop: every card goes at once, also those that wait."""
    if watchers and _loop and not _loop.is_closed():
        asyncio.run_coroutine_threadsafe(_to_viewers('publicCard',dict(hide=True)),_loop)

_board,_sample = None,0.                       # what stands there now, and until when an invented one is shown
def board():
    """The question that is open for chat, or None. Asked again every second, so it goes by itself when privacy or a stop comes."""
    import conversation,practice,stage
    if not overlay.get('board',True) or stage.private or stage.hushed():
        return None
    if time.monotonic()<_sample:
        return dict(title='Vote: type 1 or 2',text='An invented question, only to look at',count='3 : 5')
    if practice.now or not conversation.rounds or not hasattr(conversation.rounds,'board'):
        return None
    got = conversation.rounds.board(list(conversation.turns))
    return None if got and (_personal(got['text']) or stage.bad(got['text'])) else got
async def _show_board():
    global _board
    try:
        got = board()
    except Exception:
        got = None                   # better no question than an old one
    if got!=_board:
        _board = got
        await _to_viewers('board',got or dict(on=False))
def sample():
    """Robin wants to see where it stands: an invented question for eight seconds."""
    global _sample
    _sample = time.monotonic()+8 if watchers and overlay.get('board',True) else 0.
    return bool(_sample)

async def show_overlay(**what):
    overlay.update(what)
    if not overlay['subs']:
        await _to_viewers('subtitle',dict(id=now.number,on=False))
    await _to_viewers('overlay',dict(overlay))

def subtitles():
    """Does the picture in OBS show them? Then the old text source isn't needed as well."""
    return any(not getattr(ws,'phone',False) for ws in watchers) and overlay['subs']       # the page for the phones is no picture in OBS

def _sentence(on,text,secret,public,whole):
    """From speech_gate, in the thread of her voice."""
    if on:
        now.number += 1
        _viewers(dict(id=now.number,on=True,text=text) if public and not secret else None)
        _loose(('sentence',dict(id=now.number,on=True,text=text,private=secret,public=public)))
        return
    _viewers(dict(id=now.number,on=False))
    now.until = time.monotonic()+(AFTER if whole else 0)
    if not whole:
        now.flash = 'interrupted',time.monotonic()+1.1
    _loose(('sentence',dict(id=now.number,on=False,cut=not whole)))

_loop = _job = None
async def _beat():
    slow = 0.
    rest = True
    while True:
        await asyncio.sleep(1/30)
        if not page and not watchers:
            await asyncio.sleep(.3)
            continue
        try:
            await show()
            loud = level()
            if loud or not rest:
                rest = not loud
                await _all('level',loud)
            if time.monotonic()-slow>1:
                slow = time.monotonic()
                await _show_board()
                await tell_mode()
                felt = mood()
                if felt!=now.mood:
                    now.mood = felt
                    await _all('mood',felt)
        except Exception as exc:
            if time.monotonic()-slow<.1:
                import activity
                activity.event('window',type(exc).__name__)

async def start(app=None):
    global _loop,_job
    _loop = asyncio.get_running_loop()
    speech_gate.ear = _sentence
    _job = asyncio.create_task(_beat())
async def stop(app=None):
    speech_gate.ear = None
    if _job:
        _job.cancel()
    for ws in [*watchers]:
        with contextlib.suppress(Exception):
            await ws.close()

async def stream(request):
    """/ws/stream: the lines of light alone, for OBS. Nothing that comes from there is read."""
    from aiohttp import web
    from config import ORIGIN
    if request.headers.get('Origin')!=ORIGIN or request.host!=ORIGIN[7:]:
        raise web.HTTPForbidden()
    if sum(not getattr(ws,'phone',False) for ws in watchers)>=6:                       # two pictures in OBS, each in the scene and in its preview, and one to look at
        raise web.HTTPConflict()
    ws = web.WebSocketResponse(heartbeat=20,max_msg_size=1024)
    await ws.prepare(request)
    watchers.add(ws)
    try:
        await ws.send_json(dict(kind='state',data=now.state()))
        await ws.send_json(dict(kind='mood',data=mood()))
        await ws.send_json(dict(kind='overlay',data=dict(overlay)))
        if _board:
            await ws.send_json(dict(kind='board',data=_board))
        async for _ in ws:
            pass
    finally:
        watchers.discard(ws)
    return ws
