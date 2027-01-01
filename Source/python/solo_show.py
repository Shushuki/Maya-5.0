"""Safety for a show that Maya runs alone: how long, what happens when things go wrong, who is ignored, and the stop from the phone.

One Guard per show. The loop of the show asks it, and a small task of its own keeps the time, so a loop that hangs does not
keep the show open. It never touches the stream in OBS: only obs_tools.py ends that, and only after a clear yes for this show.
"""
import asyncio
import re
import sys
import time
import activity
import character
import clock
import stage

USUAL,MOST,LEAST = 60,180,5      # minutes
FAILED = 3                       # failed answers in a row, then the show ends
RESTS = (5,15)                   # seconds of rest after the first and the second one
SILENT = 180                     # seconds without a line, then she looks whether her brain still answers
STRIKES,WITHIN = 3,1800          # messages. Links and tricks are forgotten after these seconds, abuse is not

# Fixed lines, so no brain is needed for them. The word list looks at them all the same
WARN = ("My time is almost up. If you still want to say something to me, say it now.",
    "They only gave me a few more minutes. Say something good, chat, I will remember the last one.",
    "I have to go soon. Not because I want to. Last words, please.")
BROKEN = "My head just stopped working, so that's the show for today. Probably not your fault. Bye, chat."
SHORT = "I have to go right now. Bye chat, behave without me."

# ---- how it is asked for ----

_SHOW = re.compile(r"(?:(?:do|start|run|host|begin|launch|have|make) (?:(?:a|an|another|your|the|one|own|maya'?s) )*(?:(?P<before>.+?)[- ](?:long )?)?solo[- ](?:twitch )?(?:show|stream)|(?:start|begin|run) (?:your|maya'?s) (?:own )?(?:twitch |live )?show|go solo)(?: on twitch)?(?: (?:for|of) (?P<after>.+))?",re.I)
def parse(text):
    """Minutes for "do a solo show for two hours", else None. The whole sentence must ask for it: "how long is a solo show" does not."""
    text = ' '.join(str(text or '').split()).strip(' .!,').lower()
    if text.endswith('?') and not re.match(r'(?:(?:hey |ok |okay )?maya,? )?(?:can|could|will|would) you ',text):
        return None
    text = stage._NICE.sub('',text.strip(' .?!,'))
    while (short := re.sub(r'[,\s]+(?:please|now|maya|for me|right now)$','',text))!=text:
        text = short
    m = _SHOW.fullmatch(text)
    if not m or m['before'] and m['after']:
        return None
    long = m['before'] or m['after']
    if not long:
        return USUAL
    seconds = clock.duration(re.sub(r'\b(hour|minute)\b(?!s)',r'\1s',long) if m['before'] else long)
    return max(1,round(seconds/60)) if seconds else None        # "for fun" and "for two hours tomorrow" are no length

def minutes(asked):
    """(the minutes that count, a word about it)"""
    try:
        asked = int(asked)
    except (TypeError,ValueError):
        asked = USUAL
    n = min(MOST,max(LEAST,asked))
    return n,' Three hours is the most I do alone.' if asked>MOST else f' {LEAST} minutes is the least.' if asked<LEAST else ''

def length(n):
    hours,rest = divmod(n,60)
    return ' and '.join(p for p in (f'{hours} hour{"s"*(hours!=1)}' if hours else '',f'{rest} minutes' if rest else '') if p)

STOP = re.compile(r"(?:stop|end|finish|close|quit) (?:(?:the|your|maya'?s|this|solo|twitch|youtube|live) )*show")
def stops(text):
    """"Stop the show", as it is written on Telegram. Not "stop the stream": that ends something in OBS, and there she asks."""
    return bool(STOP.fullmatch(stage.command(re.sub(r'^/','',str(text or '').strip()))))

# ---- who is ignored ----

ABUSE = re.compile(r"\bk+y+s+\b|\bkill (?:yourself|urself|ur ?self)\b|\b(?:go|just|please|should) die\b|\bhang yourself\b|\b(?:you|u|ur|maya|robin)(?:'re| are| is)? (?:an? |such an? )?(?:\w+ )?(?:whore|slut|bitch|cunt)\b|\b(?:shut up|fuck you|stupid|dumb|ugly) (?:\w+ )?(?:bitch|cunt|whore|slut)\b|\b(?:i(?:'ll| will)|i'?m going to|gonna) (?:rape|find you|find where)\b",re.I)
def why(text):
    """Why a message counts against somebody, or ''. A rude joke does not count: she lives on those. What sounds sad never does."""
    import director
    if character.sad(text):
        return ''
    if ABUSE.search(stage.plain(text)):
        return 'abuse'
    if director.BLOCK.search(stage.plain(text)):
        return 'blocked'
    return {'word':'abuse','link':'blocked','private':'blocked'}.get(stage.bad(text),'')

class Ignored:
    """For this show and in memory only. Nothing happens on Twitch, and no name is written down anywhere."""
    def __init__(self):
        self.marks,self.names,self.gentle = {},set(),set()
    def strike(self,user,kind='abuse'):
        """True when this one was the last straw."""
        who,now = user.lower(),time.monotonic()
        if not who or who in self.gentle or who in self.names:
            return False
        rows = self.marks[who] = [r for r in self.marks.get(who,()) if r[1]=='abuse' or now-r[0]<WITHIN]+[(now,kind)]
        if len(self.marks)>2000:
            self.marks = {k:v for k,v in self.marks.items() if v[-1][1]=='abuse' or now-v[-1][0]<WITHIN}
        if len(rows)<STRIKES:
            return False
        self.names.add(who)
        activity.event('stream','a viewer is ignored for the rest of this show')
        return True
    def look(self,event):
        """Is this person ignored? Counts the message first. The streamer is never ignored."""
        who = event.user.lower()
        if event.owner or event.kind=='task':
            return False
        if event.kind=='gone':                    # a moderator removed something, or everything of somebody
            self.strike(event.user)
            return False
        if event.text and character.sad(event.text):
            self.gentle.add(who)                  # somebody has a hard time: never an abuser in this show
            self.names.discard(who)
            self.marks.pop(who,None)
            return False
        if event.text and (kind := why(event.text)):
            self.strike(event.user,kind)
        return who in self.names

# ---- one show ----

guard = None                     # that of the show that runs, or of the last one

class Guard:
    def __init__(self,name,length_=USUAL):
        self.name,self.minutes = name,length_
        self.began = self.spoke = time.monotonic()
        self.until = self.began+length_*60
        self.warn_at = self.until-(300 if length_>=15 else 60)
        self.warned,self.reason,self.failed,self.mark = False,'',0,None
        self.ignored,self.row,self.stop,self.task = Ignored(),None,None,None
    def start(self,row,stop):
        """row: the show in stage.py. stop: asks the loop to end."""
        self.row,self.stop = row,stop
        self.task = asyncio.create_task(self.watch())
        if row.task:
            row.task.add_done_callback(self.over)
    def left(self):
        return max(0,round((self.until-time.monotonic())/60))
    # -- for the loop --
    def step(self):
        """At the start of every round."""
        self.mark = stage.unanswered
    def warning(self):
        """The line that says it is almost over, once, or ''. warned is set by the show when it was heard."""
        return character.deal('soon',WARN) if not self.warned and not self.reason and self.warn_at<=time.monotonic()<self.until-20 else ''
    def result(self,end):
        """What became of a line. A line that the check refused is no failure: the check worked, and otherwise a viewer could end her show with it."""
        if end=='said':
            self.failed,self.spoke = 0,time.monotonic()
        elif self.mark is not None and stage.unanswered>self.mark:
            self.fail()
        self.mark = stage.unanswered
    def fail(self):
        self.failed += 1
        activity.event('stream',f'no answer {self.failed} of {FAILED}')
        if self.failed>=FAILED:
            self.end('errors')
    async def rest(self):
        """A pause after a failure, which ends when the show does."""
        until = time.monotonic()+RESTS[min(max(self.failed,1),len(RESTS))-1]
        while time.monotonic()<until and not self.reason and not (self.row and self.row.ending):
            await asyncio.sleep(.25)
    def end(self,reason):
        if not self.reason:
            self.reason = reason
            if self.stop:
                self.stop()
    def farewell(self):
        """The last line of the show."""
        return BROKEN if self.reason=='errors' else SHORT if self.reason=='phone' else character.deal('close',character.CLOSE)
    # -- next to the loop --
    async def watch(self):
        """Keeps the time, and notices when she says nothing at all any more."""
        probe = self.spoke
        while not self.reason:
            await asyncio.sleep(1)
            now = time.monotonic()
            if now>=self.until:
                self.end('time')
            elif now-max(self.spoke,probe)>SILENT and not self.quiet():
                good = await stage.judge('Hello.',stage.ASKED)
                if self.reason:
                    break
                if good is None:
                    self.fail()
                    probe = time.monotonic()-SILENT+RESTS[-1]
                else:
                    self.failed,probe = 0,time.monotonic()
        await self.finish()
    def quiet(self):
        """Is it meant to be silent?"""
        body,sess = stage.find('maya_vtuber'),stage.session()
        return bool(getattr(body,'_CHAT_MUTED',False) or sess and (not sess.voice.output or sess.voice.quiet or not sess.free()))
    async def finish(self):
        if stage._show is self.row:
            await stage.close_show(45)            # a line that has begun is finished, then the goodbye
        ended = ''
        if self.reason=='time':
            studio = stage.find('obs_tools')
            ended = await studio.end_as_agreed(self.row) if studio else ''
        if self.reason!='phone':                  # there the answer goes to the phone itself
            what = dict(time=f'My show is over after {length(self.minutes)}.',errors=f'I ended my show, because my brain did not answer {FAILED} times in a row.',crash='My show broke off because of an error.')[self.reason]
            await tell(what+' '+(ended or await still_on()))
    def over(self,task):
        """The show ended. Not by the clock, not by an error that was noticed: the user ended it, or it crashed."""
        if self.reason:
            return
        crashed = not task.cancelled() and task.exception()
        self.reason = 'crash' if crashed else 'user'
        if self.task and not self.task.done():
            self.task.cancel()
        if crashed:
            asyncio.get_running_loop().create_task(self.finish())

def begin(name,minutes_=USUAL):
    global guard
    if guard and guard.task and not guard.task.done() and not guard.reason:
        guard.task.cancel()
    guard = Guard(name,minutes_)
    return guard

# ---- telling the user ----

async def still_on():
    """What still runs in OBS, as a sentence. It only looks."""
    studio = stage.find('obs_tools')
    if not studio:
        return 'I can not see OBS, so check yourself whether the stream is still on.'
    try:
        now = await asyncio.wait_for(studio.refresh(),12)
    except Exception:
        now = dict(on=False)
    if not now.get('on'):
        return 'OBS does not answer, and it was streaming. Check it yourself.' if studio.on_air() else 'OBS is not open, so nothing is streamed.'
    rest = [w for w,k in (('the stream','live'),('the recording','recording')) if now.get(k)]
    if not rest:
        return 'You are not live in OBS.'
    return f'Still running in OBS: {" and ".join(rest)}.'+(' Viewers see it without me. Say at the PC: end the stream.' if now.get('live') else '')

async def tell(text):
    """One message to the user: on the page, without a voice because viewers may hear it, and on Telegram in their own chat."""
    activity.event('stream','show ended by itself')
    sess = stage.session()
    if sess and not getattr(sess,'far',None):
        try:
            await sess.emit('reminder',text)
        except Exception as exc:
            stage.problem('page',exc)
    bot = sys.modules.get('telegram_bot')
    if bot and bot.on():
        await bot.alert(text)                     # alert() can only reach the user's own number

async def from_phone(far):
    """"Stop the show" on Telegram. telegram_bot.allowed() let the message in, so it is the user."""
    name = stage.showing()
    if not name:
        text = 'No show of mine is running.'
    else:
        if guard and guard.row is stage._show:
            guard.end('phone')
        await stage.close_show(30)
        text = 'My show is over.' if stage.showing()!=name else 'My show does not end. Stop me at the PC.'
    far.text = text+' '+await still_on()
