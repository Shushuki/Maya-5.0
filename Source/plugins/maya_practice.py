"""Practice with Maya: the co-host of Maya 3 without a stream. "Start practice", "start practice mode with viewers", "entertain me for ten minutes", "stop practice".

She thinks, talks, listens and remembers with exactly the code of a real show: the loop is _cohost in maya_vtuber.py. This file only starts and ends
it, brings the invented viewers, and looks whether she is really heard. Nothing is written down, and Twitch and OBS are never touched.
"""
import asyncio
import random
import re
import sys
import time
import armory
import chronicle
import clock
import conversation
import director
import engine
import hosting
import places
import practice
import pretend
import sound_check
import speech_gate
import stage
import story
import stream_memory
import team
import twitch_chat
from registry import STRING,choice,jarvis_tool,schema

LONGEST = 180                    # minutes
ALONE = 25*60                    # seconds without a word of Robin, then she stops by herself
_tasks = set()

def _find():
    return stage.find('maya_vtuber')

def _keep(what):
    job = asyncio.create_task(what)
    _tasks.add(job)
    job.add_done_callback(_tasks.discard)
    return job

async def _page(text):
    sess = stage.session()
    if sess and hasattr(sess,'emit'):
        try:
            await sess.emit('log',text)
        except Exception:
            pass

def _obs():
    status = getattr(stage.find('obs_tools'),'status',{})
    return 'live' if status.get('live') else 'recording' if status.get('recording') else ''

def _heard_at():
    """When Robin last said something."""
    small = stage.find('small_talk')
    return max(practice.now.began if practice.now else 0,getattr(small,'user_at',0.) or 0.)

# ---- starting and ending ----

@jarvis_tool('start_practice','Practice with Maya 3 at home: she talks by herself, listens and answers, without a stream.',schema(minutes=dict(type='integer',minimum=0,maximum=LONGEST),viewers=choice('yes','no'),way=choice('practice','company')),'low')
async def start_practice(minutes=0,viewers='no',way='practice'):
    minutes = max(0,min(LONGEST,int(minutes or 0)))
    for _ in range(80):                  # the last one is just saying goodbye
        if not practice.now or not (practice.now.why or practice.now.over()):
            break
        await asyncio.sleep(.1)
    if practice.now and stage.showing()=='practice':
        p = practice.now
        if viewers=='yes':
            p.viewers = True
        if minutes:
            p.until,p.minutes = time.monotonic()+minutes*60,minutes
            return f'Good, {_long(minutes)} from now.'
        return 'The practice viewers are here.' if viewers=='yes' else 'We are at it already.'
    tiktok_host = stage.find('maya_tiktok_host')
    if tiktok_host and getattr(tiktok_host, 'STATE', 'disconnected') not in ('disconnected', 'ended'):
        return 'TikTok hosting is connected. Say Disconnect TikTok first.'
    if not engine.three():
        return 'That needs Maya 3. Say: switch to Maya 3. Then ask me again.'
    if what := _obs():
        return f'OBS is {"streaming" if what=="live" else "recording"} right now, so I do not practise. Stop that first.'
    if why := stage.claim('practice'):
        return why
    try:
        practice.begin(minutes=minutes,viewers=viewers=='yes',asked=way=='company')
        _find()._begin_cohost('practice',read=_viewers,show='practice')
    except BaseException:
        practice.end()
        stage.release('practice')
        raise
    _keep(_guard(practice.now))
    _keep(_audible(practice.now))
    if way=='company':
        return random.choice((f'{_long(minutes).capitalize()} of me. You asked for it.',f'Alright, {_long(minutes)}. Get comfortable.') if minutes else ('Alright, I stay with you.','Good, I was getting bored too.','Sure. Get comfortable.'))
    return ('Practice is on, with a few invented viewers.' if viewers=='yes' else 'Practice is on, just the two of us.')+(f' For {_long(minutes)}.' if minutes else '')+' Nothing goes out.'

def _long(minutes):
    return 'one minute' if minutes==1 else 'an hour' if minutes==60 else f'{minutes} minutes'

@jarvis_tool('stop_practice','End the practice with Maya at once.',schema(),'low')
def stop_practice():
    p = practice.now
    if not p:
        return 'We are not practising right now.'
    if stage.showing()!='practice':
        practice.end()
        return 'Practice is over. '+('I keep what we said, as you wanted.' if chronicle.kept() else 'What we said is not kept. If you want it, say: keep this from practice.')
    p.why = 'asked'
    _find()._hush_cohost()
    stage.leaving('practice')
    return random.choice(('Okay, I leave you in peace.','Alright. That was nice.')) if p.asked else 'Practice is over. '+('I keep what we said, as you wanted.' if chronicle.kept() else 'What we said is not kept. If you want it, say: keep this from practice.')

@jarvis_tool('practice_switch','Switch a part of the practice on or off.',schema(what=choice(*practice.SWITCHES,'screen'),on=choice('yes','no')),'low')
async def practice_switch(what='viewers',on='yes'):
    p = practice.now
    if not p:
        return 'That works during practice. Say: start practice.'
    if what=='screen':
        cohost = stage.find('live_screen_cohost')
        if on=='yes' and not cohost.watching():
            await cohost.live_screen_commentary('start')
            p.screen = True
        elif on!='yes':
            await cohost.live_screen_commentary('stop')
            p.screen = False
        return 'I look at your screen now and say something when I see something.' if on=='yes' else 'I stopped looking at your screen.'
    setattr(p,what,on=='yes')
    if what=='activities' and on!='yes' and conversation.rounds and conversation.rounds.running():
        conversation.rounds.stop()
    if what=='viewers' and on!='yes':
        waiting = _find()._CHAT_BUFFER
        waiting.rows = [r for r in waiting.rows if not r.user.endswith(practice.MARK)]
    name = practice.SWITCHES[what]
    return f'{name[0].upper()+name[1:]}: {"on" if on=="yes" else "off"}.'

@jarvis_tool('practice_transcript','Write down what is said in this practice from now on, in a file on this PC.',schema(),'low')
def practice_transcript():
    p = practice.now
    if not p:
        return 'That works during practice. Say: start practice.'
    if not p.paper:
        folder = places.DATA/'Practice transcripts'
        folder.mkdir(parents=True,exist_ok=True)
        p.paper = folder/time.strftime('practice-%Y-%m-%d-%H%M%S.jsonl')
    return 'From now on I write down this practice, in a file on this PC. It ends with the practice.'

@jarvis_tool('practice_pace','How busy the pretend chat of a practice is: slow, normal or busy, and whether pretend raids and subs come.',schema(pace=STRING,events=STRING),'low')
def practice_pace(pace='',events=''):
    p = practice.now
    if not p:
        return 'That works during practice with viewers. Say: start practice with viewers.'
    if pace in pretend.PACES:
        p.pace = pace
    if events:
        p.events = events=='yes'
    return (f'The pretend chat is {dict(slow="slow",normal="normal",busy="busy")[p.pace]} now' if pace else 'Pretend raids and subs are '+('on' if p.events else 'off'))+('' if p.viewers else ', as soon as you say: bring in viewers')+'.'

@jarvis_tool('practice_round','A game during practice.',schema(),'low')
def practice_round():
    p,body = practice.now,_find()
    if p.viewers and conversation.rounds:
        if not conversation.rounds.running() and conversation.rounds.want(random.choice(('story','trivia','vote'))):
            return 'Good. I start one.'
    body._CHAT_BUFFER.add(director.task('Robin wants to play something with you by voice, only you two. Take one quick thing that needs no screen and no chat, for example two truths and a lie, '
        'would you rather, twenty questions, or guess what I am thinking of. Say in one sentence how it goes and make the first move right away.'))
    return ''

# ---- while it runs ----

async def check(host):
    """The loop of the show asks this before every step. True: it is over."""
    p = practice.now
    if not engine.three():
        return True
    if time.monotonic()-_heard_at()>(3600 if hosting.away() else ALONE) and not story.now:
        p.why = 'alone'
        await _page('Practice ended, because you were quiet for a long time.')
        return True
    if story.now and not story.now.paused:
        return False                         # a story is told to its end
    if not p.over() or host and host.robin_now() or stage.busy() not in ('','talk'):
        return False
    waiting = _find()._CHAT_BUFFER
    if waiting and any(r.owner for r in waiting.rows):
        return False
    if host:
        host.drop()
        host.flow.more = False
    p.why = 'time'
    if p.told:
        return True
    said = f'The {_long(p.minutes)} that Robin asked for are over. Round it off in one or two sentences: go back to one thing you two talked about, and say that you leave them in peace now. No question.'
    end = 'late'
    try:
        end,line = await director.perform(director.task(said),titles=False)
        _find()._log(f'MAYA [{end}]: {line}')
    except Exception as exc:
        stage.problem('practice',exc)
    if end not in ('said','stopped'):
        await stage.say(random.choice(('That was our time. I leave you in peace now.','Time is up. That was nice, I mean it.')),'happy','nod',own=True,asked=True,patience=8)
    return True

async def _guard(p):
    """A real stream begins: practice is over at that moment, also in the middle of a line."""
    while practice.now is p and stage.showing()=='practice':
        if _obs()=='live':
            p.why = 'stream'
            speech_gate.stop()
            await stage.drop_show()
            await _page('Practice stopped, because OBS is live now.')
            return
        await asyncio.sleep(.25)

def tidy_up():
    """After the last step. What was only practice is forgotten, so that it reaches no real stream."""
    import character
    p,body,small = practice.now,_find(),stage.find('small_talk')
    chronicle.end()
    body._CHAT_BUFFER.clear()
    body._ACTIVE_CHATTERS.clear()
    stream_memory.begin()
    if small:
        small.moments.clear()
    character.again()
    if getattr(p,'screen',False):
        _keep(stage.find('live_screen_cohost').live_screen_commentary('stop'))
    practice.end()

async def _audible(p):
    """Her first lines: does the sound really arrive at the loudspeaker or headset?"""
    silent = 0
    while practice.now is p and silent<2:
        if speech_gate.now is None:
            await asyncio.sleep(.1)
            continue
        await asyncio.sleep(.25)
        row = await asyncio.to_thread(sound_check.measure,lambda:speech_gate.now is not None)
        if not row:                      # too short to tell
            await asyncio.sleep(.5)
            continue
        p.sound = row
        if row['heard']:
            await _page(f'You can hear me: the sound arrives at {row["device"]}.')
            return
        silent += 1
        if silent==2:
            await _page(sound_check.tell(row))
        while speech_gate.now is not None:
            await asyncio.sleep(.1)

# ---- the invented viewers ----

async def _viewers(channel,heard,ended,log):
    """In place of twitch_chat.read: the same events, only that nobody is behind them."""
    crowd,number = None,0
    while not ended():
        await asyncio.sleep(.5)
        p,host = practice.now,director.host
        if not p or not p.viewers or not host:
            crowd = None
            continue
        if not crowd:
            crowd,seen = pretend.Crowd(),time.monotonic()
        crowd.pace,crowd.events = p.pace,p.events
        q = conversation.question or {}
        hers = [r for r in list(conversation.lines) if r.who=='Maya']
        for r in hers:                   # whom did she answer since the last look?
            if r.at>seen and r.to in practice.PEOPLE:
                theirs = next((o.text for o in reversed(conversation.lines) if o.who==r.to and o.at<=r.at),'')
                crowd.answered_by_her(r.to,theirs,r.text)
        seen = max([seen,*(r.at for r in hers)])
        said,said_at = (hers[-1].text,hers[-1].at) if len(hers)>1 else ('',0.)          # nobody can go on about it before she has said something
        # Her brain writes for them only while she speaks and has nothing to prepare, so nobody ever waits for a viewer
        free = speech_gate.now is not None and not stage.called() and (host.ahead is None or host.ahead[1].done())
        row = crowd.step(q.get('text','') if q.get('to')=='chat' and not q.get('answered') else '',q.get('at',0.),said,said_at,free)
        if not row:
            continue
        who,text = row.who,row.text
        if row.ask and free:
            try:
                own = practice.tidy(await stage.ask(row.ask,temperature=1.,tokens=40,seconds=8,go_on=lambda:not stage.called() and speech_gate.now is not None))
                text = text if pretend.odd(own,[r.text for r in hers[-6:]],row.ask[:1]) else own
            except Exception:            # she needs the brain herself, so the ready line is good enough
                pass
        if ended() or practice.now is not p or not p.viewers:
            continue
        number += 1
        named,key = who+practice.MARK,f'practice-{id(crowd)}-{number}'
        if row.kind!='chat':
            await _page('Practice, nothing of it is real: '+dict(raid=f'{who} comes over with {row.amount} people',sub=f'{who} subscribes for {row.amount} months',gift=f'{who} gives {row.amount} subs away').get(row.kind,row.kind))
            heard(twitch_chat.Event(row.kind,named,'',row.amount,id=key))
            continue
        await _page(f'Practice viewer {who}: {text}')
        heard(twitch_chat.Event('chat',named,text,id=key))
        if row.removed:                  # a moderator takes the rubbish away, as on a real show
            await asyncio.sleep(1.5)
            await _page(f'Practice: a pretend moderator removed the message of {who}')
            heard(twitch_chat.Event('gone',named,text,id=key,login=named.lower()))

# ---- the words ----

WORD = r"(?:practi[cs]e|practi[cs]ing)(?: (?:mode|session|show|time))?"
_WITH = r"(?P<viewers> (?:with|and) (?:(?:some|the|a few|my|practi[cs]e|invented|simulated|fake|pretend) )*(?:viewers|chat|audience|people))?"
_ONLY = r"(?: (?:with )?(?:just|only) (?:the two of us|us(?: two)?|you and me|you|me)| without (?:any |the )?(?:viewers|chat)| alone)?"
_TIME = r"(?:,? (?:for|the next) (?P<time>.{3,40}?))?"
_WHILE = r"(?: while (?:i|i'm|i am|we)\b.{2,60}| until (?:i|the|my|we)\b.{2,40})?"
START = re.compile(rf"(?:(?:start|begin|open|enter|activate|do|go into|turn on|switch on|launch|run|have) (?:a |the |our |your |maya'?s? |another )?)?(?:{WORD}(?: on)?|practi[cs]e with me){_WITH}{_ONLY}{_TIME}")
ENTERTAIN = re.compile(rf"(?:(?:entertain|amuse) (?:me|us)|keep (?:me|us) (?:company|entertained)|"
    rf"(?:just )?(?:talk|chat|hang out|hang) (?:to|with) (?:me|us)|stay (?:here )?with me|be my company)(?: a (?:bit|little|while)| for a (?:bit|while|little)| a little bit)?{_TIME}{_WHILE}(?: a (?:bit|little|while))?")
STOP = re.compile(rf"(?:stop|end|finish|quit|leave|exit|close|cancel|turn off|switch off) (?:the |our |this |your |with (?:the )?)?{WORD}|{WORD} (?:off|over|is over)|(?:stop|quit) (?:entertaining|amusing|keeping) (?:me|us)(?: company)?|(?:that'?s|that is) enough (?:practi[cs]e|entertainment)")
PARTS = dict(viewers='viewers?|chat|audience|people',screen='screen(?: remarks| comments| watching)?|watching(?: my screen)?',game='game|gaming(?: awareness)?|game awareness',web='web|internet|research|web search|looking things up',memory='memory|memories',activities='activities|stories|games|rounds')
_PART = '|'.join(f'(?P<{k}>{v})' for k,v in PARTS.items())
SWITCH = re.compile(rf"(?:(?:turn|switch) )?(?P<named>(?:the )?practi[cs]e )?(?:the )?(?:{_PART}) (?P<state>on|off)")
SWITCH_2 = re.compile(rf"(?:turn|switch) (?P<state>on|off) (?:the )?(?P<named>practi[cs]e )?(?:{_PART})")
BRING = re.compile(rf"(?:(?P<in>bring|let|add|get|send)(?: in| me)?|(?P<out>remove|send away|kick out)) (?:(?:the|some|a few|practi[cs]e|invented) )*(?:viewers|chat|audience)(?: in| to (?:the )?practi[cs]e| away| out)?")
PLAY = re.compile(r"(?:(?:play|start|do) (?:something|a (?:quick |little |small )?game|games?)(?: (?:with me|together|fun|else))*|play with me|(?:i want to|wanna) play (?:something|a game))(?: a (?:bit|little))?")

_HOW = r"slow(?:er)?|quiet(?:er)?|calm(?:er)?|normal|usual|fast(?:er)?|quick(?:er)?|busy|busier|lively|livelier|wild(?:er)?"
PACE = re.compile(rf"(?:(?:make|set|turn|keep) )?(?:the )?(?P<named>(?:practi[cs]e|pretend) )?(?:chat|viewers) (?:to |more |a bit |a little )*(?P<how>{_HOW})|(?P<how2>{_HOW}) (?:practi[cs]e|pretend) (?:chat|viewers)",re.I)
EVENTS = re.compile(r"(?:turn |switch )?(?:the )?(?:practi[cs]e|pretend) (?:events|raids?|subs?) (?P<state>on|off)",re.I)
PAPER = re.compile(r"(?:write|note) (?:down )?(?:the |this |our )?(?:practi[cs]e|session)(?: down)?|(?:make|keep|save|write|start) (?:a |the )?(?:practi[cs]e )?transcript(?: of (?:the |this |our )?(?:practi[cs]e|session))?",re.I)
def _minutes(text):
    """0 without a length, None when it is no length."""
    if not text:
        return 0
    text = re.sub(r'^(?:about|around|maybe|like|the next) ','',text.strip())
    if re.fullmatch(r"(?:a )?(?:bit|while|little(?: while)?|moment)",text):
        return 0
    seconds = clock.duration(text)
    return max(1,round(seconds/60)) if seconds else None

def parse(text):
    """(tool, arguments), else None. The whole sentence has to ask for it: "talk to me about the pyramids" does not."""
    want = stage.command(re.sub(r"^\W*(?:(?:hey )?maya\W+)?(?:i'?m|i am) (?:(?:so|really|kind of|a bit|very) )*(?:bored|lonely|alone)\b[,.! ]*(?:so |and )?(?=\w)",'',' '.join(str(text or '').replace('\u2019',"'").split()),flags=re.I))
    if not want or len(want)>140:
        return None
    on = bool(practice.now) and stage.showing()=='practice'
    if STOP.fullmatch(want) or on and re.fullmatch(r"(?:stop|end|finish) (?:(?:the|your|our|this) )*(?:show|session)|stop (?:co-?hosting|the co-?host)",want):
        return 'stop_practice',{}
    for rule in (SWITCH,SWITCH_2):
        if (m := rule.fullmatch(want)) and (on or m['named']):
            return 'practice_switch',dict(what=next(k for k in PARTS if m[k]),on='yes' if m['state']=='on' else 'no')
    if (m := PACE.fullmatch(want)) and (on or m['named'] or m['how2']):
        return 'practice_pace',dict(pace=dict(slow='slow',slower='slow',quiet='slow',calm='slow',calmer='slow',quieter='slow',normal='normal',usual='normal').get(m['how'] or m['how2'],'busy'))
    if on and PAPER.fullmatch(want):
        return 'practice_transcript',{}
    if m := EVENTS.fullmatch(want):
        return 'practice_pace',dict(events='yes' if m['state']=='on' else 'no')
    if on and (m := BRING.fullmatch(want)):
        return 'practice_switch',dict(what='viewers',on='yes' if m['in'] and not re.search(r' (?:away|out)$',want) else 'no')
    if on and PLAY.fullmatch(want):
        return 'practice_round',{}
    for rule,way in ((START,'practice'),(ENTERTAIN,'company')):
        if m := rule.fullmatch(want):
            if way=='company' and stage.showing() not in ('','practice'):
                return None              # she is on a show already, and answers that as a part of the talk
            minutes = _minutes(m['time'])
            if minutes is None:
                return None
            if on and way=='company' and not minutes:
                return None
            return 'start_practice',dict(minutes=minutes,viewers='yes' if way=='practice' and m['viewers'] else 'no',way=way)
    return None

NAMES = ('practice_transcript','start_practice','stop_practice','practice_switch','practice_round','practice_pace')
armory.INSIDE |= set(NAMES)              # a part of Maya herself, so no card in the Tool armory
team.HIDDEN += NAMES                     # only the user's own sentence, never a model
