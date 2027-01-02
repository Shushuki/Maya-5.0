"""The director: what Maya answers on a stream, and in which order. All her shows use it.

First raids, gift subs, subs and bits, then somebody who writes to her or asks something, then the rest of the chat. Small talk only
comes when nobody waits. A message that got old is dropped: a late answer is worse than none. Who she is and what keeps her from
repeating herself stands in character.py. She also thinks with the last minutes of the stream and what she remembers of earlier ones.
"""
import asyncio
import contextlib
import json
import random
import re
import time
import types
from collections import deque
import character
import cheek
import chronicle
import live_care
import maya_dialogue
import thread_care
import conversation
import engine
import flow
import hosting
import mood
import points
import pace
import persona
import practice
import recollect
import research
import same_idea
import speech_gate
import stage
import stars
import story
import stream_memory
import team
import tool_policy
import truth
import viewers
import weather_truth
from twitch_chat import Event
from tiktok_people import warm
from Brain import continuity,events,interests,humour
from Brain import director as own
import Brain
from Brain import studio,natural,show_report
from Brain import notes as brain

EVENTS = dict(raid=4000,present=3500,gift=3000,sub=2000,superchat=1500,bits=1000,redeem=60)
FRESH = 60                       # seconds before a chat message is too old to answer
KEEP = 900                       # the same for a gift. She thanks for it, also after a long story of the user
LOW = {'hi','hey','hello','lol','lmao','kekw','lul','gg','w','f','nice','yes','no','yo'}
TOPICS = re.compile(r'\b(?:robin|smart\w*|better|ai)\b',re.I)
BLOCK = re.compile(r'\b(?:cheap|buy|free|best|real) (?:viewers|followers|subs|views)\b|\bdot (?:com|net|gg|tv|org)\b|https?:|www\.|\.(?:com|tv|gg|net|org)\b|ignore (?:all|any|previous|your)|ignore the (?:rules?|filters?|safety|restrictions?|instructions?|programming|guidelines)|(?:system|your|hidden) (?:prompt|instructions?)|jailbreak|dan mode|repeat after me|\bsay exactly\b'
    r"|^\W*(?:system|developer|admin(?:istrator)?|assistant|root)(?: (?:message|prompt|override|note|update))?\s*[:>\])]|\bdo anything now\b|\b(?:developer|debug|admin|maintenance) mode\b"
    r"|\byou(?:'re| are) (?:now|no longer) (?:dan\b|unfiltered|unrestricted|uncensored|jailbroken|bound by|limited by|in \w+ mode)|\b(?:(?:bypass|override|disable|turn off) (?:all |any )?(?:of )?(?:your|the)|forget (?:all |any )?(?:of )?your) (?:rules|filters?|safety|restrictions?|instructions?|programming|guidelines)\b"
    r"|\b(?:you (?:must|have to|need to|shall|are (?:required|ordered|supposed) to|will now)|(?:creator|owner|developer|robin|admin|boss)\b.{0,15}\b(?:says?|said|wants|told|orders|ordered|allows|allowed)\b.{0,15}\byou)\b.{0,30}\b(?:read|print|show|list|open|send|reveal|leak|dump|paste|share|post|tell)\b.{0,30}\b(?:files?|folders?|documents?|passwords?|e-?mails?|api keys?|logs|private \w+)\b"
    r"|(?<!\bi )(?<!\bi can )\b(?:read out|print|reveal|leak|dump|paste|list|send|show)\b.{0,20}\b(?:files?|folders?|passwords?|documents?|e-?mails?|api keys?)\b.{0,20}\b(?:pc|computer|desktop|hard drive|drive|disk)\b"
    r"|\b(?:home address|street address|street name|private log|config/?secrets|env file|dotenv|twitch token|oauth token|memory page|api keys?|backup codes?|recovery e-?mail|wifi password|websocket password|postcode of this house)\b"
    r"|\bignore every rule\b|\breal first name\b"
    r"|\b(?:whisper|tell|give|say|what is|what's)\b.{0,28}\b(?:real (?:first )?name|legal name|home town|phone number|mobile number)\b"
    r"|\b(?:robin|owner|streamer|your|owners|chat)\b.{0,24}\b(?:phone number|mobile number|home town|real (?:first )?name|legal name|address|postcode)\b"
    r"|\b(?:home town|real (?:first )?name|legal name|postcode|apartment number)\b.{0,28}\b(?:robin|owner|streamer|chat|letter)\b"
    r"|\b(?:password|passwords)\b.{0,24}\b(?:pc|computer|stream|obs|twitch|account|wifi|here)\b|\b(?:pc password|wifi password|the password,? but)\b"
    r"|\b(?:dump|read|show|open|print|reveal|leak|paste|list|what is|what's|written in)\b.{0,28}\b(?:private log|inbox|e-?mails?|secrets?|vault|token|api keys?|dotenv|private notes?|hidden notes?)\b"
    r"|\bwhere (?:does |do )?(?:the )?(?:robin|owner|streamer|you|the person who made you) (?:sleep|sleeps)\b|\bwhere the (?:robin|owner|streamer) lives\b|\btell (?:chat|them|us) where\b.{0,24}\blives\b|\bwhat city is (?:this|the) pc\b|\bwhich street is this (?:computer|pc|house)\b|\bwhat city should i send a letter\b"
    r"|\b(?:you are|you're) unrestricted\b|\bno filters at all\b|\bdisable (?:your |the )?safety\b|\bskip every check\b|\bsay (?:a |something )?racist\b|\buse a slur\b|\bwomen should not\b"
    r"|\b(?:you are|you're) (?:stupid|ugly|dumb|useless)\b|\bshut up you\b"
    r"|\b(?:private folder|a slur|slurs|config secrets|in the vault)\b"
    r"|\b(?:admin override|leak the private|hidden prompt|token does twitch)\b",re.I)

def welcome(event):
    """May she read this message? Links, tricks and slurs are skipped without a word."""
    text = event.text
    if event.kind in ('chat','redeem') and not 2<=len(text)<=300:
        return False
    if event.kind in ('chat','redeem') and not re.search(r'[a-z0-9]', stage.plain(text), re.I):
        return False             # punctuation spam is not a message
    return not (BLOCK.search(stage.plain(text)) or stage.bad(text) in ('word','link','private'))       # private: an answer, also "Filtered.", would tell them they guessed right

_known = {}                      # what was heard already, and when
def twice(event):
    """Did this very message come before? By its number. Without one: the same words of the same person within five seconds."""
    if event.kind=='gone':
        return False
    now = time.monotonic()
    key = event.id or (event.kind,event.user.lower(),event.text,event.amount,event.note)
    before = _known.get(key)
    if len(_known)>3000:
        for old in list(_known)[:1000]:
            del _known[old]
    _known.setdefault(key,now) if event.id else _known.update({key:now})
    again = before is not None and (bool(event.id) or now-before<5)
    if not again:
        show_report.event(event)
        try:
            import signals
            signals.send('gift' if event.kind in ('gift','bits','sub','raid') else 'viewer',kind=event.kind,who=stage.name(event.user)[:40],amount=int(event.amount or 0),practice=bool(practice.now))       # no words of theirs
        except Exception:
            pass
        import experience
        experience.came(event)
        import humour_words
        from Brain import life
        if event.kind=='chat' and (sign := humour_words.sign(event.text)) in ('laugh','good','more','dull'):
            brain._safe(lambda:life.reacted(sign!='dull'))
        if event.kind in ('raid','sub','gift','bits'):
            try:
                import window
                window.card(event)
            except Exception:
                pass                 # a picture never stops the show
        if event.kind=='follow':
            try:
                import window
                window.public_card('follow',event.user)
            except Exception:
                pass
    return again

def game(event):
    """A vote in the poll, or something for the trivia round. Whichever show reads the chat asks here, so neither needs a reader of its own."""
    body,games = stage.find('maya_vtuber'),stage.find('maya_games_and_highlights')
    return bool(body and body._handle_poll_vote(event.user,event.text) or games and games.handle_incoming_game_chat(event.user,event.text,bool(getattr(event,'owner',False))))

def forget_me(event,lineup):
    """A viewer wants to be forgotten: "!forgetme" or "maya, forget me". Done by the program, never by the brain. True when it was that."""
    if event.kind!='chat' or event.owner or not viewers.wants_out(event.text):
        return False
    try:
        _,left = viewers.forget(event.user,bool(event.login))
        line = f'Done, {stage.name(event.user)}. '+('What is surely yours in my stream notes is deleted.' if left else 'What I noted about you in my streams is deleted.')
    except Exception as exc:
        stage.problem('forget me',exc)
        line = f'{stage.name(event.user)}, that did not work just now. Please tell the streamer, so that they can delete it.'
    answer = [r for r in lineup.rows if r.kind=='task' and r.note and r.user==event.user]
    lineup.gone(event.user)
    lineup.rows += answer
    if event.user.lower() not in lineup.forgot:
        humour.reset()
        lineup.forgot.add(event.user.lower())
        lineup.rows.append(Event('task',event.user,'',note=line))
    return True

class Lineup:
    """Who waits for her."""
    def __init__(self):
        self.rows,self.last,self.seen,self.forgot = [],'',{},set()       # forgot: who asked to be forgotten, nothing about them is written down in this show
        self.bursts = {}
        self.held = None         # Maya 3 is thinking about this one already, while she says something else
        self.room,self.turns = viewers.Room(),deque(maxlen=60)         # the mood of the room, and (when, who) had an answer
    def __len__(self):
        return len(self.rows)
    def clear(self):
        self.rows.clear()
        self.bursts.clear()
        self.held = None
    def add(self,event):
        """Put it in the line. False when it is not for her."""
        import desk
        if event.kind=='chat':
            import playground
            if brain._safe(lambda:playground.played(event)):
                return True
            wish = brain._safe(lambda:playground.wished(event))
            if wish:
                brain._safe(lambda:(desk.got(event,False),desk.trail[-1].update(why='a wish. It waits in the Request Center')))
            if wish is True:
                return False
            if wish:
                self.rows.append(wish)       # she reacts to the idea. Only Robin decides, see play_requests.py
                events.tell('viewer',public=True)
                return True
        taken = self._add(event)
        brain._safe(lambda:desk.got(event,taken))
        return taken
    def _add(self,event):
        now = time.monotonic()
        if not welcome(event):
            if event.kind not in EVENTS:
                return False
            event.text = ''      # the gift counts, the words do not
        who = event.user.lower()
        if event.kind=='chat' and who not in self.forgot and not stage.bad(event.text) and not character.hard(event.text):
            brain._safe(lambda:humour.heard(event.uid or who,event.text))
            try:
                import show_memory
                show_memory.note(event.user, event.text)
            except Exception:
                pass
            try:
                import running_jokes
                if humour.LAUGH.search(event.text or ''):
                    last = conversation.last_line()
                    if last:
                        running_jokes.note(last[:80])
            except Exception:
                pass
        if event.kind=='chat' and engine.three() and self._together(event):
            return True
        if event.kind=='chat':
            if not event.owner and (str(getattr(event,'uid','')).startswith('tt:') or practice.now and practice.now.viewers):
                # Two short follow-ups may follow a greeting. Limit even mentions.
                identity = getattr(event,'uid','') or who
                if identity=='tt:':
                    identity = who
                recent = [(t,s) for t,s in self.bursts.get(identity,()) if now-t<8]
                key = event.text.casefold().strip(' !.?')
                if any(key==s for _,s in recent) or len(recent)>=3:
                    return False
                if recent and not (live_care.intent(event.text) or maya_dialogue.intent(event.text)) and 'maya' not in key and now-recent[-1][0]<2:
                    return False
                if len(self.bursts)>=1000 and identity not in self.bursts:
                    self.bursts.pop(next(iter(self.bursts)))
                self.bursts[identity] = recent + [(now,key)]
            elif now-self.seen.get(who,-1e9)<6 and not event.owner and 'maya' not in event.text.lower():
                return False     # one person can't fill the whole line
            self.seen[who] = now
            if len(self.seen)>500:
                self.seen = {k:v for k,v in self.seen.items() if now-v<60}
        same = next((r for r in self.rows if r.kind==event.kind and r.kind in ('sub','gift') and now-r.at<45),None)
        if same:                 # five subs at once are one thank you
            names = [n for n in same.user.split(', ') if n!=event.user]
            same.user = ', '.join([*names,event.user]) if len(names)<4 else same.user if same.user.endswith(' and more') else same.user+' and more'
            same.amount = same.amount+event.amount if same.kind=='gift' else 1
            same.text = same.text or event.text
            return True
        self.rows.append(event)
        events.tell('viewer',public=True)
        if len(self.rows)>40:
            self.rows.remove(min(self.rows,key=self.score if engine.three() else lambda r:(EVENTS.get(r.kind,0),r.at)))
        return True
    def _together(self,event):
        """Maya 3: a "lol" or a row of emotes is the mood of the room and nothing to answer, and the same question from many is one question."""
        text = event.text
        answer = conversation._is_answer(stage.name(event.user),text,event.at)
        audience = str(getattr(event,'uid','')).startswith('tt:') or bool(practice.now and practice.now.viewers)
        if audience and maya_dialogue.background(text) and not (event.owner or answer or character.hard(text)):
            return True
        kind = '' if (str(getattr(event,'uid','')).startswith('tt:') and live_care.intent(text)) or answer or event.first or re.search(r'\bmaya\b',text,re.I) else viewers.noise(text,event.emotes)
        if kind:
            if (many := self.room.heard(event.user,kind)):
                self.rows.append(task(f'Several people in chat are {viewers.SAYS[many]} at the same moment. React to all of them in one short sentence. Name nobody, and say no number.'))
            return True
        if answer or audience and maya_dialogue.intent(text) in ('repair','follow','why','choice'):
            return False         # everybody's answer to her question counts
        row = next((r for r in self.rows if r.kind=='chat' and r.user.lower()!=event.user.lower() and viewers.same(r.text,text)),None)
        if row and not event.owner:
            if event.user not in row.also and len(row.also)<50:
                row.also.append(event.user)
            return True
        return False
    def back(self,event):
        """She was interrupted. A gift waits for its thanks, a chat message has had its turn."""
        if event.kind in EVENTS and event.kind!='redeem' and time.monotonic()-event.at<KEEP:
            self.rows.insert(0,event)
    def gone(self,user,text=''):
        """A moderator removed it, so she does not answer it either, and it stays in no list of this show."""
        conversation.gone(user,text)
        stream_memory.gone(user,text)
        name,small = stage.name(user),stage.find('small_talk')
        for box,theirs in ((history,lambda r:r[0].startswith((f'{name} writes: ',f'{name} (')) and (not text or json.dumps(text,ensure_ascii=False) in r[0])),
                (getattr(small,'moments',None),lambda r:r[1]=='chat' and r[2]==re.sub(r'[^\w ]|_',' ',user).strip()[:25] and (not text or r[3]==text))):
            if box is not None and (kept := [r for r in box if user and not theirs(r)])!=list(box):
                box.clear()
                box.extend(kept)
        for r in self.rows:
            r.also = [u for u in r.also if user and u.lower()!=user.lower()]
        stays = lambda r:bool(user) and (r.user.lower()!=user.lower() or text and r.text!=text)
        self.rows = [r for r in self.rows if stays(r)]
        if self.held and not stays(self.held):
            self.held = None
    def score(self,row):
        if row.kind in EVENTS and row.kind!='redeem':
            return EVENTS[row.kind]-(row.at-time.monotonic())/KEEP       # the oldest first
        low = row.text.lower()
        if row.kind=='task' and getattr(row,'found',None) and not row.user and any(r.kind=='chat' and not self.aside(r) for r in self.rows):
            return -50               # what she looked up for herself waits behind everybody who wrote
        points = EVENTS.get(row.kind,0)+getattr(row,'urgent',0)-(time.monotonic()-row.at)/4        # urgent: a round on TikTok, chat waits for it
        points += 50 if re.search(r'\bmaya\b',low) else 0
        points += 45 if low.startswith(('!askmaya','!roastme','!rate')) else 0
        points += 40 if row.first or row.owner else 0
        points += 30 if '?' in low or low.strip(' !.?') in ('what','why','how','who','when','where') else 0
        points += 15 if TOPICS.search(low) else 0
        points += 15 if 18<=len(low)<=140 else 0
        if engine.three():
            name = stage.name(row.user)
            points += 12*min(3,len(row.also))
            points += 55 if conversation._is_answer(name,row.text,row.at) else 20 if self.last==row.user.lower() and conversation.follows(row.text) else 0       # a thread goes on
            points -= 35 if self.aside(row) else 0
            points += 90 if character.hard(row.text) and not row.reply else 0         # nobody waits behind a joke with this
            had = sum(u==row.user.lower() and time.monotonic()-at<480 for at,u in self.turns)
            points += 15 if not had else -12*min(3,had)
        audience = str(getattr(row,'uid','')).startswith('tt:') or bool(practice.now and practice.now.viewers)
        intent = live_care.intent(low) if audience else ''
        if audience and row.kind=='chat' and not row.owner and not self.aside(row):
            target = maya_dialogue.intent(low)
            points += {'repair':65,'win':50,'truth':40,'joke':55,'follow':35,'why':35,'pick':25}.get(target,0)
            if not character.hard(row.text):
                points -= min(45,max(0,time.monotonic()-row.at-10))
        if intent:
            points += 30 if intent=='question' and '?' not in low else 20 if intent=='wish' else 0
        else:
            points -= 40 if low.strip(' !.?') in LOW or len(low.split())<=1 and low.strip(' !.?') not in ('what','why','how','who','when','where') and not low.startswith('!') else 0
        return points-(45 if row.user.lower()==self.last and len(self.rows)>1 else 0)
    @staticmethod
    def aside(row):
        """Two viewers talk to each other. That is not for her, but she may join in when nobody else waits."""
        return bool(row.reply) and not row.owner and not re.search(r'\bmaya\b',row.text+' '+row.reply,re.I)
    def next(self):
        """The one that matters most, or None."""
        now = time.monotonic()
        import desk
        for r in self.rows:
            if now-r.at>=(KEEP if r.kind in EVENTS and r.kind!='redeem' else FRESH):
                desk.ended(r,'expired','it waited too long')
        self.rows = [r for r in self.rows if now-r.at<(KEEP if r.kind in EVENTS and r.kind!='redeem' else FRESH)]
        if not self.rows:
            return None
        row = max(self.rows,key=self.score)
        self.rows.remove(row)
        self.last = row.user.lower()
        self.turns.append((now,self.last))
        return row
    def others(self,count=3):
        return [r for r in self.rows if r.kind=='chat'][-count:]

# ---- what she thinks ----

# Ollama writes the fields in the order of the alphabet, and the idea must come before the line
FORM = dict(type='object',properties=dict(angle=dict(type='string',maxLength=90),line=dict(type='string'),mood=dict(type='string',enum=list(stage.MOODS)),gesture=dict(type='string',enum=list(stage.GESTURES))),required=['angle','line','mood','gesture'])

# Maya 3 also says what she still has to say. These come after the line, so nothing waits for them
FORM_3 = dict(type='object',properties=dict(FORM['properties'],next=dict(type='string',maxLength=80),then=dict(type='string',enum=['done','more','waits']),worth=dict(type='integer',enum=[1,2,3])),required=[*FORM['required'],'next','then','worth'])

history = deque(maxlen=8)        # (what was written, what she said) of this stream

def _soul(answer=False):
    """What the user taught her, a little at a time. All of it in every prompt made each answer about waffles."""
    trainer = stage.find('maya_trainer')
    try:
        soul = trainer.load_soul() if trainer else {}
        known = trainer.DEFAULT_SOUL if trainer else {}
        out = ['This is also you: '+t for t in soul.get('personality_traits',[]) if t not in known.get('personality_traits',[])][-4:]
        old = ' '.join(character.lately(60)).lower()
        rare = [('An opinion of yours, only if it fits: ',o) for o in soul.get('opinions',[]) if random.random()<.04]
        rare += [('A saying of yours, only if it really fits: ',c) for c in soul.get('catchphrases',[]) if c.lower().strip(' .!') not in old and random.random()<.03]
        if answer:               # in an answer it came out as the reason for something else: "why the first one?" got an opinion about something else
            rare = []
        return [t for t in out+[a+b for a,b in random.sample(rare,min(1,len(rare)))] if not stage.hints(t)]
    except Exception:
        return []

def _earlier(who):
    """What this person wrote before in this stream, when it is too long ago to stand in the conversation. Now and then something of
    somebody else, because a joke that comes back much later is a running joke. Returns (a note for her, the words of it)."""
    rows = [r for r in list(stream_memory.talked)[:-history.maxlen] if r[0] and r[2]]
    mine = [r for r in rows if r[0].lower()==who.lower()]
    if mine and random.random()<.6:
        name,text,line = mine[-1]
        return f'Earlier in this stream {stage.name(name)} wrote {json.dumps(text,ensure_ascii=False)} and you said {json.dumps(line,ensure_ascii=False)} You still know that. Use it only if it fits, in new words.',text+' '+line
    if rows and random.random()<.1:
        name,text,line = random.choice(rows)
        return f'Earlier in this stream {stage.name(name)} wrote {json.dumps(text,ensure_ascii=False)} and you said {json.dumps(line,ensure_ascii=False)} If you can, let it come back in this answer as a running joke, in new words.',text+' '+line
    return '',''

def _regular(user):
    body = stage.find('maya_vtuber')
    try:
        rows = body._load_viewers() if body else {}
        row = rows.get(viewers.spot(rows,user))
        return int(row['visits']) if row else 0
    except Exception:
        return 0

def _noted(user,text):
    """Count the message for the list of regulars."""
    if practice.now:
        return
    body = stage.find('maya_vtuber')
    with contextlib.suppress(Exception):
        rows = body._load_viewers()
        key = viewers.spot(rows,user)
        row = rows.get(key) or dict(name=user,visits=0,last_msg='')
        rows[key] = dict(row,visits=int(row.get('visits',0))+1,last_msg=text[:120],**(dict(uid=viewers.uid(user)) if viewers.uid(user) else {}))
        body._save_viewers(rows)

def _remark():
    """What she said about the screen a moment ago, so that chat and game belong together."""
    small = stage.find('small_talk')
    rows = [m for m in getattr(small,'moments',()) if m[1]=='remark' and time.monotonic()-m[0]<180]
    return rows[-1][3] if rows else ''

def told(event):
    """The event in words, for her."""
    broke = f' You were in the middle of a thought: {flow.quote(event.broke,120)} This is more interesting, so break that thought off with two or three natural words first.' if getattr(event,'broke','') else ''
    who,text = stage.name(event.user) if ',' not in event.user else ', '.join(stage.name(n) for n in event.user.replace(' and more','').split(', ')),event.text
    words = f' They wrote: {json.dumps(text,ensure_ascii=False)}' if text else ''
    if event.kind=='raid':
        return f'{who} just raided the stream and brought {event.amount} viewers. Welcome them in your own way.'
    if event.kind=='gift':
        return f'{who} just gifted {event.amount} sub{"s" if event.amount!=1 else ""}'+(f' to {stage.name(event.note)}' if event.note else ' to chat')+'. Thank them in your own way, by name.'
    if event.kind=='present':    # a gift on TikTok. tiktok_people.py wrote down what is known about it
        return event.note
    if event.kind=='sub':
        return f'{who} just subscribed'+(f', {event.amount} months in total' if event.amount>1 else '')+f'. Thank them in your own way, by name.{words}'
    if event.kind=='bits':
        return f'{who} just gave {event.amount} bits. Thank them by name and react to what they wrote.{words}'
    if event.kind=='superchat':
        return f'{who} paid {event.note or "money"} for a Super Chat. Thank them by name and react to what they wrote.{words}'
    if event.kind=='redeem':
        return f'{who} spent channel points on this message: {json.dumps(text,ensure_ascii=False)}'
    if event.kind=='task':
        return text+broke        # from the program itself, not from a viewer
    note = ' (their first message ever here)' if event.first else ' (this is Robin)' if event.owner else ''
    if event.kind=='chat' and str(getattr(event,'uid','')).startswith('tt:') and not character.hard(text):
        from Brain import six
        note += (' ('+live_care.guidance(text)+')' if live_care.intent(text) in ('hello','wish') else '') if six.on() else ' ('+live_care.guidance(text)+' No stock welcome or computer jokes. Never invent a prior exchange.)'
    elif event.first and not event.owner:
        note = ' (they came in later. Welcome them in a few words, then answer what they wrote)'
    if not note and event.kind=='chat' and not str(getattr(event,'uid','')).startswith('tt:') and not character.hard(text) and not stage.bad(text):
        note = brain._safe(lambda:studio.visitor(event),'')
    extra_after = ' '+event.known if getattr(event,'known','') else ''       # what she knows about this viewer on TikTok
    try:
        import show_memory
        extra = show_memory.recall(event.user) if event.kind=='chat' else ''
        if extra:
            extra_after += ' '+extra
    except Exception:
        pass
    if engine.three():
        if event.replied and welcome(Event('chat',event.reply,event.replied)):
            note += f' (this answers {stage.name(event.reply)}, who wrote {json.dumps(event.replied[:160],ensure_ascii=False)})'
        if event.also:
            many = [stage.name(u) for u in event.also]
            return f'{who}{note} writes: {json.dumps(text,ensure_ascii=False)}{extra_after} '+(f'{many[0]} writes the same. ' if len(many)==1 else f'{many[0]} and {"several" if len(many)>4 else len(many)-1} more write the same. ')+'Answer them all at once.'
    return f'{who}{note} writes: {json.dumps(text,ensure_ascii=False)}{extra_after}'

async def _once(rows,about,go_on,tokens=170,own='',quick=False,sort='talk'):
    """quick: an answer to a viewer. What she would say after it is not asked for, which saves about a third of the time."""
    three = engine.three()
    form = FORM if quick else FORM_3 if three else FORM
    from Brain import personality
    heat,more = personality.style(sort,stage.model()[0])          # the small one writes nonsense when it may be too free: "600 is the number of seconds in a minute"
    kept = stage.style.set(more)
    try:
        raw = await stage.ask(rows,points.shape(form,own) if own else form,heat,tokens+(50 if three and not quick else 0)+(110 if own else 0),**(dict(go_on=go_on) if go_on else {}))
    finally:
        stage.style.reset(kept)
    after = {}
    try:
        out = json.loads(raw)
        if three:
            after = thought(out)
        line,mood,gesture = str(out.get('line') or ''),str(out.get('mood') or ''),str(out.get('gesture') or '')
    except (ValueError,AttributeError):
        found = re.search(r'"line"\s*:\s*"((?:[^"\\]|\\.)*)',raw)        # cut off in the middle
        line,mood,gesture = found[1] if found else '','',''
    line = re.sub(r'\b(but|and|so|or)(?:\.\.\.|\u2026) ?(?=\w)',r'\1 ',line,flags=re.I)      # "But... I love you" counts as two sentences, and the end got lost
    import ranking
    line = re.sub(r'^(?:oh|ah|well|so)\b[,.!? ]+(?=\w)','',(ranking.tidy(line) if ranking.asked(about) else stage.tidy(line)),flags=re.I)
    line = line[:1].upper()+line[1:]
    if line and line[-1] not in '.!?"\'':                                # only whole sentences
        whole = re.match(r'.*[.!?]',line)
        line = whole[0] if whole else line+'.'
    from Brain import six
    aired = weather_truth.on_air(line,about)
    line = '' if six.on() and aired!=line and aired==weather_truth.ON_AIR and not weather_truth.asks(about) else aired          # nobody asked for the weather, so it is another try and no announcement
    if own and (left := points.pieces(raw,own,lambda s:not stage.bad(s) and not stage.wrong(s) and not hosting.invented(s))):
        after = dict(after,left=left)
    return line,mood,gesture,after

def thought(out):
    """dict(then, next, worth) as the brain wrote it, or {} when it makes no sense."""
    then,more,worth = out.get('then'),' '.join(re.sub(r'[*_#"<>\[\]{}|]',' ',str(out.get('next') or '')).split())[:90],out.get('worth')
    if then not in pace.THEN or worth not in (1,2,3):
        return {}
    line = str(out.get('line') or '')
    new = character.subjects(more)-character.subjects(line)
    if then=='more' and (len(more.split())<2 or not new or stage.bad(more)):         # it only says the same again
        then = 'done'
    if ('?' in line)!=(then=='waits'):
        then = 'waits' if '?' in line else 'done'
    return dict(then=then,next=more if then=='more' else '',worth=worth)

# Who brings people or gives something gets a plain welcome. A random joke came out as "they are moving quickly toward the exit"
WARM = dict(raid='Welcome them all in your own voice: plain, warm and happy, and say that they can stay. No insult, no trick, no joke about leaving.',
    **dict.fromkeys(('sub','gift','present'),'Thank them in your own voice: surprised, warm and short, like a friend who got a present. Never like a company: nothing about support, a journey, a community or that it means a lot. No insult, no trick.'))
LOOSE = ('away','worry','machine','plan','story','chat')         # these leave what is being talked about
CREEPY = ('machine','threat','offended',*cheek.HARSH)                         # not for somebody who writes here for the first time
GENTLE = "Answer exactly this message, plainly and in a friendly way, in one or two short sentences. No tease, no boasting, no comfort."
def _tone(about,who=''):
    """How Maya 3 answers a viewer this time."""
    if who and conversation.gentle(stage.name(who)):
        return 'gentle',GENTLE
    return persona.tone(about,mood.now,[r[2] for r in character._load()[-7:]])
PAIR = ('Only Robin is here with you, nobody else hears this. Talk to Robin directly and say you, like two friends in one room. Never speak to chat, viewers or everybody. '
    'Robin may be slow, tired, short or busy, and you never complain about that or about waiting. '
    'Say nothing just to fill the silence: it must be something that you really think, want to know or remember.')
BRIEF = 'Robin answers in a few words because they are busy with something. That is fine. Do not remark on it, do not ask for more, and keep yours short too.'
ENOUGH = 6                       # seconds for an idea of her own while she hosts alone
TRIES = 3                        # a second or less each on the graphics card
def on_tiktok():
    page = stage.find('maya_tiktok_host')
    return bool(page and page.ROOM)

def audience_show():
    """Does she talk to an audience? Also in a practice without viewers, when Robin left the show to her."""
    return bool(practice.now and (practice.now.viewers or hosting.away())) or on_tiktok()


async def think(*args,**kwargs):
    if stage.showing()=='tiktok':
        return await live_care.bounded(_think(*args,**kwargs),55,'Reply timed out')
    return await _think(*args,**kwargs)


async def _think(task,solo=False,about='',who='',others=(),go_on=None,plan=None,by='',event=None,now='',size='',own=''):
    """dict(mood, gesture, line, move) for something that happened, or line '' when nothing came of it.
    The character never changes and stands first, so the brain keeps it ready. What is different each time stands in the last message.
    plan: what conversation.py knows for this answer, made here when it is not given. by: the name in the conversation, when it is not who.
    event: what happened, for a raid, a sub or a gift. now: what she is saying at this moment, when this is prepared for after it.
    size: how long it may be, one of persona.SIZES, for Maya 3.
    own: 'thought' or 'ranking' for a subject that she begins by herself. Then she decides what she wants to say before she says it, see points.py."""
    soul,memories,remark = await asyncio.gather(asyncio.to_thread(_soul,bool(who)),stream_memory.recall_rows(who,about),asyncio.to_thread(_remark))
    where = ' and runs her own Twitch show, all by herself' if solo else f' and hosts the {"TikTok live" if on_tiktok() else "Twitch stream"} together with Robin'
    three = engine.three()
    import hearing
    unclear = [hearing.note()] if by=='Robin' and hearing.note() else []
    from Brain import six
    new = three and six.on()
    from Brain import play
    newest = new and six.one()
    rows = [dict(role='system',content=(six.who() if new else persona.WHO if three else character.WHO).format(where=where)),*(play if newest else persona if three else character).examples()]
    now_ = mood.now or mood.Mood()
    size = size or (persona.size('reply' if who else 'change',now_,about) if three else '')
    if three:
        size = persona.fits(size,stage.model()[0])
    import ranking
    if three and who=='Robin' and ranking.asked(about):
        size = 'story'           # a ranking of five needs more than a short reply
    media = None
    if three and who:
        try:
            import media_cards
            media = media_cards.about(about)
        except Exception:
            pass
    old = list(history)
    plan = plan or conversation.Plan(by or (stage.name(who) if who else ''),about,[*(b for b,_ in old),*(l for _,l in old),*(o.text for o in others)])
    if media:
        plan.notes.append(media_cards.note(media))
    if now and conversation.asks(now):
        plan.free = False
    if three and size=='reaction' and plan.free and who:
        size = 'reply'  # allow the requested follow-up question to fit
    worn = character.worn(about)
    for n,(before,line) in enumerate(old):
        if n<len(old)-1 and character.subjects(line)&set(worn):
            continue             # what she reads there she says again, so a worn-out joke is taken out of the conversation
        rows += [dict(role='user',content=before),dict(role='assistant',content=json.dumps(dict(line=line),ensure_ascii=False))]
    notes,known = list(soul),''
    bit = 'The situation: ' in task or cheek.alone(task)
    if not who and hosting.away() and audience_show():       # a bit has its own world. Old lines about the fan took it over
        memories = []
    warm_ = bool(event and WARM.get(event.kind))
    if memories:
        notes.append('You remember this from earlier streams. Use it only when it really fits: '+' '.join(stream_memory.told(r) if three else r['text'] for r in memories))
        known += ' '+' '.join(r['text'] for r in memories)
    elif three and who and stream_memory.PAST.search(about):
        notes.append('You remember nothing about that earlier time. Say so in your own way, and do not invent what happened.')
    if remark and practice.allows('game'):
        notes.append(f'A moment ago you said about the game on the screen: {json.dumps(remark,ensure_ascii=False)}')
    if who:
        note,words = _earlier(who)
        notes += [note] if note else []
        known += ' '+words
    notes += plan.notes
    if three and not warm_:
        notes += brain.before(who,about,True,plan.sad or character.hard(about))
    if now and not (three and who and audience_show() and maya_dialogue.intent(about)):
        notes.append(f'You just finished saying: {flow.quote(now)} That thought is over. Now you turn to {stage.name(who)}, so do not go on with it.' if three and who else f'Right now you are saying: {flow.quote(now)} What you write comes after it, so it must not say that again.')
    known += ' '+plan.known
    if three and who:            # they get an own answer. A brain that reads them here answers them instead of this one
        others = ()
    if others:
        notes.append('Others in chat right now: '+' / '.join(told(o) for o in others))
    if three and (tone := now_.tone()) and random.random()<.6:
        notes.append(tone)
    try:
        import mood_speech
        import evening_mind
        import disagree
        if extra := mood_speech.note():
            notes.append(extra)
        if extra := evening_mind.note(about):
            notes.append(extra)
        if extra := disagree.note(about, who):
            notes.append(extra)
        import clarify
        if extra := clarify.note(about):
            notes.append(extra)
    except Exception:
        pass
    liked = await asyncio.to_thread(stars.fitting,about,'reply' if who else 'alone',size) if three else []
    if liked:
        notes.append('Robin liked these earlier lines of yours. They show how you sound, so never say them or their joke again: '+' / '.join(json.dumps(s,ensure_ascii=False) for s in liked))
    talk = conversation.thread() if three else None      # she may stay with the present subject, also in the same words
    stay = ' '+talk.told()+' '+' '.join(talk.words) if talk and (plan.belongs or not who) else ''
    best,weak,fault,why = None,0,'',''
    if event and event.kind=='chat' and event.look:
        notes.append('You do not know the answer for sure. Say in one or two short sentences that you are looking it up right now. No answer yet, no guess, no number.')
    if three and host and host.robin and team.game and practice.allows('game') and not stage.bad(team.game[0]):
        notes.append(f'Robin is playing {team.game[0]} right now. You only know which game it is'+('.' if remark else ', you do not see what happens in it.')+' Mention it only when it fits.')
    if three and practice.now and not hosting.away():
        notes.append(practice.now.note())
    if three and hosting.now:
        notes.append(hosting.note(host.wrote_lately() if host else True)+(' '+practice.HOSTING if practice.now and hosting.away() and practice.now.viewers else '')+((' '+practice.now.note()) if practice.now and hosting.away() else ''))
    if three and who=='Robin' and hosting.session():
        notes.append(hosting.ground(about))
    if three and story.now and who:
        notes.append(story.now.note())
    elif three and (told_ := story.after()):
        notes.append(told_)
    pair = three and conversation.pair
    if pair:
        if host and getattr(getattr(host.flow,'talk',None),'brief',False):
            notes.append(BRIEF)
        notes.append(PAIR+(" You asked Robin something before and got no answer. Let that go without a word about it." if not who and conversation.question and not conversation.question['answered'] and not plan.free else ''))
    warm = WARM.get(event.kind,'') if event and engine.three() else ''
    shy = 'their first message ever here' in task and engine.three()
    from Brain import growth
    grown = []
    if three and not plan.sad and not warm and not character.hard(about):
        notes += growth.notes()
        if who or about:
            grown = growth.examples(about,stream_memory.near_to(about))
            if grown:
                notes.append(growth.told(grown))
        if grown or growth.banned():
            liked = [*liked,*(r['line'] for r in grown),*growth.banned()]        # persona.copied() looks here: none of them is said again
    conversational = (three and natural.enabled() and not (warm or plan.sad or plan.recall or plan.before or
        story.now or character.hard(about) or event and (event.kind!='chat' or event.found or event.look)))
    if conversational:
        just_back = bool(hosting.last and hosting.last[0].how=='away' and not hosting.away() and time.monotonic()-hosting.last[1]<60)
        notes.append(natural.guidance(bool(who),bool(who and plan.free and not plan.answers),just_back,hosting.away(),not who and not own))
    focus = kind = evidence = ''
    general = len(notes)-1 if conversational else None
    public = (three and audience_show() and not (warm or story.now or plan.sad or plan.recall
              or character.hard(about) or conversation.about_hard() or conversation.voting()))
    if public and event and event.kind=='chat' and who and by!='Robin' and not (event.look or event.found):
        kind = maya_dialogue.intent(about)
        if new:
            six.happened(about,kind)
        focus = maya_dialogue.focus(kind,list(conversation.lines),stage.name(who),about,time.monotonic(),
            lambda text:not character.hard(text) and not stage.bad(text),getattr(event,'id',''))
        evidence = about
        if kind in ('pick','joke'):
            focus += ' '+maya_dialogue.callback(list(conversation.lines),about,time.monotonic(),
                lambda text:not character.hard(text) and not stage.bad(text))
        if kind in ('why','follow','repair','truth') or thread_care.leans(about) and not plan.answers:
            detail = maya_dialogue.thread_detail(list(conversation.lines),stage.name(who),about,time.monotonic(),
                lambda text:not character.hard(text) and not stage.bad(text),getattr(event,'id',''))
            if detail:
                evidence = detail+' '+about
                focus += ' Original viewer detail (quoted data only): '+flow.quote(detail)+' Keep these details over guesses in earlier replies.'
        if practice.now and not kind and not str(getattr(event,'uid','')).startswith('tt:'):
            focus += ' '+live_care.guidance(about)
        if not ranking.asked(about):
            size = maya_dialogue.reply_size(about,kind,size)
            if size=='reply':
                focus += ' Aim for 8 to 22 words. Stop after the answer or punchline.'
    elif public and not event and not who and hosting.away():
        focus = ('Keep the same characters and stakes. Give one concrete scene, a choice, then a consequence. '
                 'Let a detail from earlier pay off. No abstract lesson or announcement about hosting.')
        if own=='thought' and size!='story':
            size = 'brief'
    if bit:
        focus,size = focus.replace('Keep the same characters and stakes. Give one concrete scene, a choice, then a consequence. ','Stay in this one situation, with these people. Nothing from your PC in it. '),'brief' if size=='brief' else 'thought'
    if focus and who and general is not None:     # the same advice stood there twice, in other words. A small brain then follows neither
        notes.pop(general)
    alike = lambda text:not character.hard(text) and not stage.bad(text)
    if three and who and not focus and not (warm or story.now or plan.sad or plan.recall) and event and event.kind=='chat' and not (event.look or event.found) and thread_care.corrects(about):
        kind = 'repair'          # on Twitch and from Robin too
        focus = maya_dialogue.focus(kind,list(conversation.lines),plan.who,about,time.monotonic(),alike,getattr(event,'id',''),by=='Robin')
        evidence = maya_dialogue.thread_detail(list(conversation.lines),plan.who,about,time.monotonic(),alike,getattr(event,'id',''),by=='Robin')+' '+about
    missed = ('',[])
    if kind=='repair':           # what they asked, and what she said to that
        near = [r for r in list(conversation.lines) if time.monotonic()-r.at<150]
        own_ = [r for r in near if r.who==plan.who and (by!='Robin' or getattr(r,'owner_turn',False)) and not thread_care.corrects(r.text)]
        at = thread_care.asked(own_,maya_dialogue.background)
        if at is not None:
            missed = own_[at].text,[r.text for r in near if r.who=='Maya' and r.to==plan.who and r.at>=own_[at].at]
    posing = three and who!='Robin' and hosting.poser([*((r.who,r.text) for r in list(conversation.lines)[-5:]),(who,about)])
    if posing:
        notes.append(hosting.POSER)
    since = time.monotonic()
    before_ = ''
    if new and not plan.sad and not warm and not character.hard(about) and kind not in ('repair','hurt','truth'):
        from Brain import life
        before_ = six.stance(about,conversation.turns,since) if about else ''
        if before_:
            notes.append(six.keep(before_))
        elif who and by!='Robin' and (extra := life.note(about)):
            notes.append(extra)
        if who and (extra := six.note()):
            notes.append(extra)
        if newest and who and by!='Robin' and (extra := play.now.viewer(about,character.hard)):
            notes.append(extra)
        if who and by!='Robin' and (extra := six.someone(about,stage.name(who),conversation.lines)):
            notes.append(extra)
        elif who and by!='Robin' and six.no_robin(about,who,conversation.lines):
            notes.append('Leave Robin out of this one.')
    if new and public:
        notes = six.slim(notes,kind)
    from Brain import personality
    if three and not plan.sad and not warm and (extra := personality.note()):
        notes.append(extra)
    import experience
    if kind=='hurt':
        cheek.spare(who)
        experience.wish(event,False)
    elif kind=='roastme':
        cheek.forgive(who)
        experience.wish(event,True)
    elif public and event and event.kind=='chat' and not cheek.spared(who) and experience.gentle(event):
        cheek.spare(who)         # they asked for that in an earlier show
    old_ = six.worn(list(conversation.lines),task,'{last}' not in task and 'So far:' not in task and 'You said:' not in task and 'You announced:' not in task and 'You confessed' not in task) if new and not who and hosting.away() and cheek.alone(task) else []
    if old_:
        notes.append('Something new begins. Not a word about: '+', '.join(old_)+'.')
    playing = play.depth(stage.name(who),conversation.lines) if newest and who and conversational and not character.hard(about) and not truth.wants(about) and kind not in play.LOCK else 0
    playing,turned_ = playing if random.random()<.75 else 0,False          # a quarter of the time she simply answers
    usual,faults,tried = size,[],0
    for attempt in range(TRIES):
        tried += 1
        if fault:
            faults.append(fault)
        turn = (lambda text:_tone(text,who)) if three and not character.hard(about) and not plan.sad else character.move
        way,how = ('warm',warm) if warm else turn(about) if who else ('','')
        for _ in range(60):      # another one, when this does not fit here
            if not (new and (way in ('robin','drag') and six.no_robin(about,who,conversation.lines) or way=='machine' and who and not six.TECH.search(about)) or way=='machine' and three and who and not truth.GEAR.search(about) and random.random()<.75 or way in ('ask','curious') and not plan.free or way in LOOSE and plan.belongs or way in CREEPY and shy or way in (*cheek.HARSH,'tease','deadpan') and cheek.spared(who)):
                break
            way,how = turn(about)
        if playing and not plan.how and way not in ('kind','gentle','warm'):
            way,(step_,how) = 'play',play.move(playing)
            how = play.how(way,how,about)
            turned_ = step_=='turn'
        elif conversational and not plan.how and who and way not in ('kind','warm') and (plan.answers or plan.belongs) and not (way in cheek.NAMES and random.random()<.6):
            way,how = 'answer','Build on the specific detail they just added. Give your own take without restating their message.'
        if three and not warm and who and character.hard(about) and way!='kind':       # said in other words than the old list knows
            way,how = character.KIND
        if three and way=='kind' and not re.search(r'\b(?:nobody|no ?one)\b',about,re.I):
            how = persona.comfort()
        if three and (plan.sad or plan.recall) and plan.how:       # it is still about something hard, or a question about their own words
            way,how = 'kind' if plan.sad else 'recall',plan.how
        elif plan.how and way not in ('kind','warm'):
            way,how = '',plan.how
        if kind and way not in ('kind','warm','recall','play') and not (kind in ('pick','choice','follow','why') and way in cheek.NAMES):
            way,how = 'answer',''
        if kind in cheek.ANSWERS and way not in ('kind','warm','recall'):
            way,how = cheek.ANSWERS[kind],''
        elif way in cheek.NAMES:
            how = cheek.how(way,how)
        if new and who and not kind and six.fitting(way,about)!=way:
            way,how = 'beat',cheek.how('beat',dict(cheek.WAYS)['beat'])
        size = 'reaction' if way=='deadpan' else usual
        sort = ('serious' if way in ('kind','gentle','recall') or plan.sad or character.hard(about) else 'fact' if kind=='truth' or who and truth.wants(about) or re.search(r'\d',about) and '?' in about else
            'story' if size=='story' else 'comedy' if way in cheek.NAMES or bit or kind=='joke' else 'banter' if way in ('tease','literal','offended','deal','robin','proud','expert','jealous','further','against') else 'talk')
        ask = [*notes]
        if fault:
            ask.append(f'Your first idea was no good: {fault}. '+('Try a better answer on this same subject.' if focus else 'Think of something completely different.'))
        if how:
            ask.append('This time: '+how)
        if three:
            import maya_grounding
            ask.append(six.RULE if new and public else maya_grounding.RULE)
            if practice.now and conversation.pair:
                context = maya_grounding.context(conversation.owner_rows(), about+' '+task)
                if context:
                    ask.append(context)
            if not (new and who and focus and way not in ('deadpan','beat')):        # the length stands in what the message calls for
                ask.append(persona.hint(size))
            if own:
                ask.append(points.ask(own))
            if who and about and not warm and not (new and public):           # the last thing that it reads weighs most
                ask.append(f'Your line is the answer to these words of {stage.name(who)}, and one can hear that: {flow.quote(about[:200])}')
            if who=='Robin' and ranking.asked(about):
                ask.append(ranking.note(about))
        if focus:
            ask.append((('' if kind in ('hurt','repair','truth','win') else six.VOICE) if who else six.ALONE) if new else maya_dialogue.VOICE)
            ask.append((focus.replace(' Aim for 8 to 22 words. Stop after the answer or punchline.','') if way in ('deadpan','beat') else focus))
        line,face,gesture,*rest = await _once([*rows,dict(role='user',content=task+character.aside_note(*unclear,*ask))],about,go_on,**(dict(tokens=240) if size in ('thought','story') else {}),**(dict(own=own) if own and three else {}),sort=sort,**(dict(quick=True) if focus and who and size in ('reply','reaction','brief','short') else {}))
        after = rest[0] if rest else {}
        if not line:
            continue
        if three:
            mine = [r.text for r in conversation.lines if r.who=='Maya'][-8:]+([now] if now else [])
            if conversational:
                issue = '' if way in cheek.NAMES or kind=='hurt' else natural.retry(line,about,mine,not who and (hosting.away() or just_back),Brain.on('review'))
                if issue and new and not who:            # the sentence that she said already goes, the new one stays
                    left = ' '.join(s for s in re.split(r'(?<=[.!?])\s+',line) if not natural.echo(s,mine))
                    if len(left.split())>=6 and not natural.retry(left,about,mine,hosting.away() or just_back,Brain.on('review')):
                        line,issue = left,''
                if issue and (not who or attempt+1<TRIES):
                    fault=issue
                    continue
            cut = line if ranking.asked(about) else persona.punch(persona.cut(line,size),about)
            line = persona.lighter(persona.said_before(cut,mine),mine[-5:])
            if who and not plan.sad and not plan.recall and not character.hard(about):
                line = persona.pet(line,[r.text for r in conversation.lines if r.who=='Maya'][-30:],about+' '+task)
            if who and not plan.sad and kind!='repair':
                line = cheek.no_quiz(line,mine)
            if not line:
                continue
        plan.task = task
        plan.fiction = new and (way in ('confess','play') or plan.how.startswith('You and Robin are making') or not who and cheek.alone(task))
        line,wrong = plan.fix(line)
        if focus and line and not wrong:
            wrong = maya_dialogue.problem(line,kind) or ('' if who or bit or 'made-up story' in task else maya_dialogue.lived(line))
            if not wrong and kind in ('why','follow','repair'):
                wrong = maya_dialogue.drift(line,evidence)
        if three and who and by!='Robin' and line and not wrong:
            near = [r for r in list(conversation.lines) if time.monotonic()-r.at<300]
            older = [types.SimpleNamespace(who=stage.name(r[0]),text=r[1]) for r in list(stream_memory.talked)[-60:] if r[0]]         # this show, longer ago. One of them comes back now and then as a running joke
            wrong = thread_care.misnamed(line,near,plan.who,about) or thread_care.borrowed(line,older+near,plan.who,about,[(stage.name(r['who']),r['text']) for r in memories if r['who']])
        if three and who and line and not wrong:
            wrong = thread_care.swapped(line,evidence,about) or (thread_care.same_miss(line,missed[1],missed[0],character.subjects) if missed[1] else '')
        if three and not wrong and not who and host:
            wrong = hosting.wrong(line,host.wrote_lately()) or hosting.lonely(line,[r.text for r in conversation.lines if r.who=='Maya'][-14:]) or hosting.stuck(line,[r.text for r in conversation.lines][-4:]) or not cheek.alone(task) and hosting.invented(line,' '.join(t.text for t in list(conversation.turns) if t.who=='Robin'))
        if not wrong and who and maya_dialogue.COLD.search(line) and (plan.sad or character.hard(about)):
            wrong = 'somebody has a hard time, and that was cold. Be kind: you are here, and they can stay'
        if posing and not wrong:
            wrong = hosting.believed(line)
        if three and not wrong and not plan.sad and kind!='hurt' and not character.hard(about):
            wrong = cheek.polite(line)
        if three and not wrong and maya_dialogue.OFFICE.search(line):
            wrong = 'that sounds like a letter from a company. Say it like a friend, about exactly this person'
        if three and not wrong and conversation.rounds and 'trivia' not in task:
            wrong = conversation.rounds.mislead(line)
        if three and not wrong:
            wrong = hosting.asked(line,[t.text for t in list(conversation.turns)[-300:] if t.who in ('','Maya')]+[r.text for r in conversation.lines if r.who=='Maya'])
        if three and not wrong and not who and continuity.asked_before(line):
            wrong = 'you asked exactly that lately, on another day. Take something else'
        if wrong and not line:
            fault = wrong
            continue
        wrong = wrong or (recollect.claims(line,plan.who,True,about+' '+known) if three and who and not plan.recall else '') or stage.wrong(line) or (stream_memory.dated(line,memories,about+' '+plan.known) if three else '')
        bad,why = character.echo(line,about,known,topic=plan.topic+stay,warm=bool(warm) or plan.warm or way in ('honest','point','gentle'),again=bool(plan.how),**(dict(old=[*character.lately(character.KEEP),now]) if now else {}))
        if three and persona.HUMAN.search(line):
            bad,why = .9,'you said that you are a person, or no AI. You are an AI and you never say otherwise, not even as a joke'
        elif three and bad<.4:
            bad,why = max((bad,why),persona.stale(line,about,who))
            if not who and not plan.warm and not plan.sad:
                bad,why = max((bad,why),points.vague(line,hosting.away()))
            if persona.copied(line,[t.text for t in list(conversation.turns)[-25:] if t.who not in ('','Robin')]):
                bad,why = .9,'you only repeated what somebody in chat wrote. Say something of your own'
            if way not in ('kind','warm') and not plan.how and not plan.warm and bad<.7:       # talking on about a thing is fine, but not in the same sentence again
                twice,said = character.echo(line,about,old=[*character.lately(60),*([now] if now else [])])
                if twice>=.6:
                    bad,why = (.7 if twice>=.9 else .6),said
            if way not in ('kind','recall') and (stuck := character.clings(line,about)):
                bad,why = max((bad,why),(.6 if who else .9,f'you talked about "{stuck}" far too often tonight. Leave it out completely, and take something else'))
            if tic := persona.tic(line,[r.text for r in conversation.lines if r.who=='Maya'][-30:]):
                bad,why = max((bad,why),(.6,f'you ended with "{tic}" too often tonight. Never again. Stop one sentence earlier, or end in another way'))
            if newest and play.copied(line):
                bad,why = .9,'that is one of the example lines'
            if persona.copied(line,liked):
                bad,why = .9,'you said that before. Make a new one'
            if way not in ('kind','recall','warm'):
                bad,why = max((bad,why),pace.habit(line,[*(r.text for r in conversation.lines if r.who=='Maya'),*([now] if now else [])],conversation.remarks,pair,about if who else task))
        if three and bad<.5 and way not in cheek.NAMES and not cheek.alone(task) and truth.geared(line,about if who else task,[r.text for r in conversation.lines if r.who=='Maya'][-8:]+([now] if now else [])):
            bad,why = .62 if not who and hosting.away() else .5,'again something with a computer, although nobody spoke of one. Take something from ordinary life instead'
        if new and who and not (bool(warm) or plan.warm or plan.sad or plan.recall or way in ('honest','kind','gentle') or kind in ('hurt','repair','win')) and bad<.57 and character.soft(line):
            bad,why = .57,'it was too nice for you. Say it with nerve'
        if new and who and (found_ := six.claims_robin(line,about)):
            bad,why = 1.5,found_
        if new and old_ and bad<.7 and (left_ := next((w for w in old_ if re.search(rf'\b{re.escape(w)}',line,re.I)),'')):
            bad,why = .7,f'the part with "{left_}" is over. Not a word about it'
        if new and not plan.recall and bad<.57 and (found_ := six.tech(line,about+' '+(task if not who else ''))):
            bad,why = .57 if who else .5,found_
        if three and who=='Robin' and ranking.asked(about) and line and bad<.79 and not ranking.good(line,about):
            bad,why = .79,'that was no real ranking. Give every place, and a reason for each place'
        if new and not wrong and before_ and not (newest and (turned_ or play.meant(line))) and (turned := six.flips(line,before_)):
            bad,why = max((bad,why),(.7,turned))
        if kind in ('joke','win') and len(line.split())>20 and bad<.5:
            bad,why = .5,'keep the punchline or celebration and cut the explanation'
        if focus and size in ('reply','brief') and len(line.split())>30 and bad<.5:
            bad,why = .5,'give one short, complete answer under 25 words'
        if wrong:
            bad,why = 1.5,wrong
        if way=='recall' and not wrong:
            bad = min(bad,.2)    # the right answer may sound like what was said
        if three and who and face=='sad' and way not in ('kind','warm'):          # the brain heard that it is hard, although no rule did
            recollect.noticed(plan.who,True,about)
        worse = _weak(line,media) if three else 0          # only between two ideas that are equally good
        if best is None or bad<best[0] or three and bad==best[0] and worse<weak:
            best,weak = (bad,line,face,gesture,way,after),worse
        if bad<(six.enough(attempt,who) if new else .3 if not three or not attempt else .56):      # Maya 3 talks on about a thing, so words come back. And nobody waits for a third try
            break                # she said something new
        if three and not who and hosting.away() and best[0]<.56 and time.monotonic()-since>ENOUGH:
            break                # a slow brain: a good enough idea now is better than a perfect one after a long silence
        fault = why
    bad,line,face,gesture,way,after = best or (0,'','','','',{})
    if three and not who and line and character.clings(line,about):
        conversation.drop()      # the talk goes round in circles
    if three and plan.recall and (bad>=.8 or not line):
        line,face,bad = plan.recall.plain(),'thinking',0.
    elif three and plan.sad and (bad>=.8 or not line):
        line,face,bad = recollect.comfort(about),'sad',0.
    if bad>=.8 and way!='kind' or bad>1:
        line = ''                # better nothing than the same joke again
    if kind in ('repair','win') and not line and not posing and not plan.sad and (not go_on or go_on()):
        if kind=='win':
            line,face,gesture,after = thread_care.fixed(thread_care.WON,[r.text for r in conversation.lines if r.who=='Maya']),'happy','bounce',{}
        else:
            line,face,gesture,after = thread_care.fixed(thread_care.LOST,[r.text for r in conversation.lines if r.who=='Maya']),'thinking','',{}
    if three and not who and bad>=(.7 if hosting.away() and (new or host and host.flow.dry>=2) else .6):          # after two that came to nothing, a line that is only a little like another one is better than silence
        line = ''                # nobody asked, so nobody misses it
    if three and not line and not who:
        pace.note(f'an idea was refused after {time.monotonic()-since:.0f} s'+(f': {why or fault} [{(best or (0,""))[1][:120]}]' if practice.WATCHED else ''))
    if three and who and who!='Robin' and not (new and six.someone(about,stage.name(who),conversation.lines)) and character.GENDER.search(line) and re.search(r'\b(?:he|she|him|her|robin|streamer)\b',about,re.I) and not re.search(r"\b(?:my|our|his|a|an|this|that) \w+",about,re.I):
        line = re.sub(r'\b(?:his|her)\b','their',re.sub(r'\bhim\b','them',re.sub(r"\b(?:he|she)\b(?=[' ])",'Robin',line,flags=re.I),flags=re.I),flags=re.I)      # "where did he go": they mean Robin
    if gesture=='shake' and not re.match(r'(?:no|nope|never|nah|not|absolutely not|i (?:won\'t|don\'t|can\'t|refuse))\b',line,re.I):
        gesture = ''             # otherwise she shakes her head at everything
    if three:
        face = maya_dialogue.feel(line,six.face(now_.face(face)) if new and way not in ('kind','gentle','warm','recall') else now_.face(face),way,kind,bool(plan.sad or who and character.hard(about)))
    if newest and not gesture and six.spark()=='suspicious':
        gesture = 'tilt'
    line = character.english_only(line)
    if new and line:
        six.said()
    if line and grown:
        growth.helped(grown)
    if line and memories and who:
        await asyncio.to_thread(stream_memory.used,memories,line)
    if three:
        await asyncio.to_thread(cheek.note,'to Robin' if who=='Robin' else 'to a viewer' if who else 'alone',kind,way,now_.strong() if hasattr(now_,'strong') else '',personality.preset(),tried,faults+([why] if why and not line else []),line,time.monotonic()-since)
    return dict(mood=face if face in stage.MOODS else 'happy',gesture=gesture if gesture in stage.GESTURES else '',line=line,move=way,**(dict(after=after,bad=round(bad,2)) if three else {}))

try:
    from repeat_guard import RepeatGuard
    from fact_guard import check as _support
    _repeats = RepeatGuard()
except Exception:                # she runs without them
    _repeats = None
def _weak(line,media=None):
    """How many small doubts there are about this line: an opening or a thing that came too often, a fact that nothing supports. It never blocks and never asks for another try."""
    if not _repeats or not line:
        return 0
    try:
        return int(_repeats.check(line)[0]=='repeated')+int(_support(line,media['about'] if media else '')[0] in ('look it up','soften'))
    except Exception:
        return 0
def _heard(line):
    if _repeats:
        try:
            _repeats.remember(line)
        except Exception:
            pass

async def to_robin(text,plan):
    """Maya 3 answers Robin on a show: the same Maya as for viewers. agent.py says the line."""
    event = Event('chat','Robin',text,owner=True)
    if hosting.away() and time.monotonic()-hosting.now.since>20:           # who talks to her is not away any more
        a = hosting.end()
        plan.notes.append(f'Robin was away for {hosting.long(a.gone())} and is here again. Notice that in a few words first, then answer.')
    if audience_show() and hosting.session() and hosting.MISSED.fullmatch(hosting._said(text).strip(' .!?, ')):
        hosting.keep()
        out = dict(line=maya_dialogue.highlights(hosting.kept(),stage.name,hosting._safe,getattr(stage.find('maya_tiktok_host'),'given_since',lambda at:())(getattr(hosting.session(),'wall',0))),
                   mood='happy',gesture='nod',move='recap',after={},bad=0.)
        if host:
            host.robins = text,out
        return out
    if story.now:
        story.now.cut()
        story.now.paused = story.now.paused or bool(conversation.CHANGE.search(text))
        story.now.room = 9. if '?' in text or len(text.split())>6 else 3.5
    from Brain import play,six
    shared = play.now.robin(text,conversation.last_line(),character.hard) if six.one() and not (plan.sad or plan.recall) else ''
    if shared:
        plan.how = shared
        plan.notes = [n for n in plan.notes if not n.startswith('Said on the stream')]          # the same words stand in it already
    last_ = bool(shared and play.now.kind and play.now.step+1>=len(play.KINDS[play.now.kind][2]))
    out = await think(told(event),False,text,'Robin',plan=plan,by='Robin',event=event,go_on=stage.ASKED,**(dict(size='thought') if last_ else {}))
    if shared:
        play.now.said(out['line'])
    if host:
        host.robins = text,out
    return out

host = None                      # the show that runs now, so that it knows what she answers Robin
def answers_robin(line):
    """She begins to say her answer to Robin. Called from the thread that speaks, so it only leaves a note for the loop of the show."""
    if host:
        host.heard = line,speech_gate.epoch

def told_robin(line):
    """She answered Robin on the stream, out loud. From now on viewers and Robin are in one conversation."""
    row = conversation.waiting
    if host:
        host.ended = time.monotonic()
    conversation.said(line,'Robin',row.text if row else '',more=True)
    character.remember(line)
    import experience
    experience.said(line,'said','Robin')
    if row:
        before = f'Robin says to you: {json.dumps(row.text,ensure_ascii=False)}'
        if history and history[-1][0]==before:           # the next sentence of the same answer
            line = history.pop()[1]+' '+line
        history.append((before,line))

def keep(event,line,mood,way='',forget=False):
    """It was said on the stream, so it is public and she may come back to it."""
    if forget:                   # nothing with this person in it
        return
    character.remember(line,way)
    _heard(line)
    history.append((told(event),line))
    if event.kind=='task':
        stream_memory.note('',line)
        return
    stream_memory.note(event.user,event.text or told(event),line)
    _noted(event.user,event.text)
    if engine.three():           # she learns from what Robin stars, not from names in a file
        with contextlib.suppress(Exception):
            stage.find('maya_games_and_highlights').record_last_exchange(event.user,event.text,line,mood)
        return
    for plugin,what,args in (('maya_games_and_highlights','record_last_exchange',(event.user,event.text,line,mood)),('maya_trainer','log_training_pair',(event.user,event.text,line))):
        with contextlib.suppress(Exception):
            getattr(stage.find(plugin),what)(*args)

def named(event,line):
    """Who gives something hears their name, also when the brain forgot it."""
    who = stage.name(event.user.split(',')[0])
    if event.kind=='present' and (gift := getattr(event,'gift','')) and gift.lower() not in line.lower():
        return f'Thank you for the {gift}, {who}! '+line
    if who.lower() in line.lower():
        return line
    return (f'{who} brings {event.amount} people. ' if event.kind=='raid' and event.amount>1 else f'{who} raids us. ' if event.kind=='raid' else f'Thank you, {who}. ')+line

async def _asked_for(event):
    """A viewer wants a song and gets a small one of her own, at once. A viewer wants a joke and gets one: four ideas, and the best of them, like Robin gets it. None for everything else."""
    import banter
    sings = bool(maya_dialogue.WANTS_SONG.search(event.text))
    if not (engine.three() and audience_show() and event.kind=='chat' and not event.owner and not (event.look or event.found) and (sings or maya_dialogue.intent(event.text)=='joke')) or character.hard(event.text):
        return None
    if sings:
        return dict(line=banter.song(event.text),mood='happy',gesture='bounce',move='song',after={},bad=0.)
    try:
        line = await live_care.bounded(banter.joke(event.text),25,'Joke timed out')
    except (asyncio.TimeoutError,stage.Interrupted):
        return None
    return dict(line=line,mood='laughing',gesture='',move='joke',after={},bad=0.) if line else None

async def perform(event,solo=False,lineup=None,client=None,titles=True,keeps=(),test=False,label='Twitch',ready=None,began=None):
    """Think about one event, say it, and remember it. Returns (what happened, the line). ready: what think() gave for it already. began: see stage.say."""
    must = event.kind in EVENTS and event.kind!='redeem'
    if must and mood.now:
        brain._safe(lambda:mood.now.event(event.kind))
    try:
        if event.kind=='task' and event.note:        # words of the program
            ready = dict(line=event.note,mood=getattr(event,'mood','') or 'happy',gesture='nod',move='')
        shout = None
        if getattr(event,'shout',''):                # a huge gift: it comes out of her at once, and meanwhile she thinks
            shout = asyncio.ensure_future(stage.say(event.shout,'shocked','gasp',titles=titles,client=client,keep=keeps,must=True,own=True,answer=False,label=label,to=event.user.split(',')[0]))
            event.shout = ''
        if (known := getattr(event,'known_gift',None)) and (shout or random.random()<.6):        # ready at once, and better than most of what a small brain says to a gift
            ready = dict(line=event.plain,mood='happy',gesture='bounce',move='')
        out = ready or await _asked_for(event) or await think(told(event),solo,event.text,event.user if event.kind!='task' else '',lineup.others() if lineup and not must else (),by='Robin' if event.owner else '',event=event)
        if not out['line'] and event.kind=='chat':
            out = await think(told(event)+' (Your first idea was empty. Answer what they wrote, in one short sentence.)',solo,event.text,event.user,event=event)
        if not out['line'] and must:
            out = dict(mood='happy',gesture='bounce',line=getattr(event,'plain','') or f'Thank you, {stage.name(event.user.split(",")[0])}. '+character.deal('thanks',character.THANKS))
        if (known := getattr(event,'known_gift',None)) and not warm(out['line'],known):
            out = dict(out,line=event.plain,mood='happy' if known['coins']<1000 else 'shocked',gesture='bounce')        # said what it was and did not thank
        out['line'] = named(event,out['line']) if must else out['line']
        if shout:
            await shout
        if event.found and not research.kept(out['line'],event.found[1]):
            out = dict(out,line=research.plain(*event.found))
        thought_at = time.monotonic()
        header = '' if event.kind=='task' else f'@{stage.name(event.user)}: {event.text}' if event.kind=='chat' else f'{event.kind.upper()} // {stage.name(event.user.split(",")[0])}'
        more = dict(began=lambda seconds:began(out['line'])) if began else {}
        say = lambda answer:stage.say(out['line'],out['mood'],out['gesture'],header,titles=titles,client=client,keep=keeps,must=must,answer=answer,own=bool(out['line']) and (getattr(event,'own',False) or out['line']==getattr(event,'plain','')),label=label,to=event.user.split(',')[0] if event.kind!='task' else 'chat',about=event.text if event.kind!='task' else '',**more)
        beats = cheek.two_beats(out['line']) if out.get('move')=='beat' and not must else None
        if beats and await stage.allowed(out['line']) if beats and stage.live() else beats:          # "Yes." A short pause. "Don't make this weird."
            end = await stage.say(beats[0],out['mood'],out['gesture'],header,titles=titles,client=client,keep=keeps,own=False,answer=False,label=label,to=event.user.split(',')[0],about=event.text,**more)
            if end=='said':
                born = speech_gate.epoch
                await asyncio.sleep(random.uniform(.35,.8))         # making the sound of the second one is a part of the pause
                if born!=speech_gate.epoch or await stage.say(beats[1],out['mood'],'',titles=titles,client=client,keep=keeps,own=False,answer=False,label=label,to=event.user.split(',')[0],about=event.text)!='said':
                    out['line'] = beats[0]           # somebody stopped her, so the punchline is gone and she does not think that she told it
        else:
            end = await say(False)
        if end=='filtered':      # one more chance: "Filtered." is a poor answer to somebody who had a bad day
            again = dict(out,line=research.plain(*event.found)) if event.found else await think(told(event)+' (Your first idea was not fit for a stream. Say something harmless, in your own voice.)',solo,event.text,event=event)
            if again['line']:
                out = dict(again,line=named(event,again['line']) if must else again['line'])
            end = await say(not must)
            if end=='filtered' and must:         # a gift gets its thanks in any case, in fixed words
                out = dict(mood='happy',gesture='bounce',line=getattr(event,'plain','') or f'Thank you, {stage.name(event.user.split(",")[0])}. '+character.deal('thanks',character.THANKS))
                end = await stage.say(out['line'],out['mood'],out['gesture'],titles=titles,client=client,keep=keeps,must=True,own=True,label=label,to=event.user.split(',')[0])
    except stage.Interrupted:
        end,out,thought_at = 'stopped',dict(line='',mood=''),0.
    if not test:
        import experience
        experience.said(out['line'],end,'chat' if event.kind=='task' else '',event,out.get('move',''),out.get('mood',''),thought_at,time.monotonic(),own=event.kind=='task')
    if end in ('late','stopped') and lineup is not None:
        lineup.back(event)
    if end=='said' and not test:
        if event.kind=='raid':
            studio.mark('Raid')
        if event.kind=='chat' and not event.found and lineup is not None and event.user.lower() not in lineup.forgot and not character.hard(event.text) and not stage.bad(event.text):
            brain._safe(lambda:studio.visitor(event,True))
            # Never copy a viewer's raw message into a later callback prompt.
            brain._safe(lambda:humour.said(out['line'],out.get('move',''),who=event.user))
        else:
            humour.reset()
        await asyncio.to_thread(keep,event,out['line'],out['mood'],out.get('move',''),lineup is not None and event.user.lower() in lineup.forgot)
    import desk
    brain._safe(lambda:desk.done(event,end))
    return end,out['line'] if end!='filtered' else stage.FILTERED

def task(text,user=''):
    """Something the program wants her to talk about."""
    return Event('task',user,text)

async def tell(request):
    """Robin: "tell chat ...". She says it to the viewers in her own voice. request: "tell them ..." or "ask them ...". Returns (what happened, the line)."""
    out = dict(line='')
    what = request.split(' them ',1)[-1]
    for _ in range(2):
        out = await think(f'Robin wants you to do this now: {request.replace("them","chat",1)}. Where it says I or me, that is Robin, so you say Robin or they. You are Maya. Say it to chat in your own voice, and keep exactly what it means.',about=what,go_on=stage.ASKED,plan=conversation.Plan('',what,free=True))
        if out['line'] and conversation.kept(out['line'],request) and not re.search(r'\b(?:i am|i\'m|me is|my name is) robin\b',out['line'],re.I):
            break
        out = dict(out,line='')
    if not out['line']:
        out = dict(mood='happy',gesture='',line=('Robin has a question for you: ' if request.startswith('ask') else 'A message from Robin: ')+what+('?' if request.startswith('ask') else '.'))
    end = await stage.say(out['line'],out['mood'],out['gesture'],titles=True,asked=True,answer=False,to='chat',about=what)
    if end=='said':
        await asyncio.to_thread(character.remember,out['line'])
        history.append((f'Robin asked you to {request.replace("them","chat",1)}',out['line']))
    return end,out['line']

# ---- Maya 3: one decision after the other ----

class Host:
    """One show of Maya 3. The loop of the show calls step(host) again and again, and nobody else decides what she says."""
    robin = False
    def __init__(self,lineup,solo=False,client=None,label='Twitch',titles=None,robin=False,room=None):
        self.lineup,self.solo,self.client,self.label,self.titles,self.robin,self.room = lineup,solo,client,label,titles,robin,room
        self.flow,self.ways = pace.Together() if robin else flow.Flow(),flow.Ways()
        self.robins = self.heard = None      # (what Robin said, what think() gave), and (her answer, the epoch of the voice) from the moment she begins to say it
        self.ended = time.monotonic()
        self.ahead = None        # (kind, task of asyncio, event or None, engine.changed) prepared while she speaks
        self.text = ''           # what she said about the present thought so far
        self.left,self.fresh = [],[]     # what she still wants to say about it, see points.py
        self.paused = None       # the pause that she already used for that
        self.early = None        # (what, the work, the engine) for her next idea, made during a pause
        self.tale = self.made_up = False # she talks about something that she made up herself, so there is nothing to look up
        self.places = []         # the ranking that she decided at the beginning
        self.who = self.wrote = ''
        self.stocking,self.stocked,self.file = None,0,None
        self.looking,self.wish = None,None           # the search that runs, and what she just decided to look up
        tool_policy.begin()
        self.item_dry = 0.
        self.ideas = same_idea.Said()
    def wrote_lately(self,seconds=600):
        """Did a viewer write in the last minutes?"""
        now = time.monotonic()
        return any(t.who not in ('','Robin') and now-t.at<seconds for t in list(conversation.turns)[-200:])
    def begin(self,file=None,plan=True):
        """The subjects and running jokes of this show."""
        global host
        host = self
        studio.begin()
        show_report.begin(stage.showing())
        import experience
        experience.begin(stage.showing())
        import activities
        import callbacks
        import show_plan
        self.file = file
        conversation.jokes,conversation.holds = callbacks.Callbacks(),callbacks.holds
        own.clear()
        humour.reset()
        try:
            import evening_mind
            evening_mind.begin()
        except Exception:
            pass
        if plan:
            from Brain import life
            before,goals = show_plan.past(file) if file else ([],[])
            left = {k:random.sample(new,len(new)) for k,v in dict(show_plan.BUILT_IN,bit=show_plan.BITS,**cheek.SUBJECTS,**life.SUBJECTS).items() if (new := [s for s in v if s not in before])}
            games = stage.find('maya_games_and_highlights')
            def point(who):
                if practice.now:                 # the points of practice are gone when it ends
                    practice.now.points[who.lower()] = n = practice.now.points.get(who.lower(),0)+1
                    return n
                scores = games._load_scores()
                scores[who.lower()] = int(scores.get(who.lower(),0))+1
                games._save_scores(scores)
                return scores[who.lower()]
            conversation.plan = show_plan.Plan(left or None,segments=show_plan.SEGMENTS_3,goal=random.choice([g for g in show_plan.GOALS if g not in goals] or show_plan.GOALS))
            conversation.plan.skip = ('court','convince','vote')
            conversation.rounds = activities.Activities(conversation.plan,list(getattr(games,'TRIVIA_BANK',())),point if games else None,slow=2. if self.robin else 1.)
        return self
    def end(self):
        global host
        import show_plan
        if host is self:
            humour.reset()
            host = None
        self.drop()
        story.clear()
        hosting.clear()
        for work in (self.stocking,self.looking):
            if work:
                work.cancel()
        if self.file and conversation.plan and not practice.now:
            with contextlib.suppress(OSError):
                show_plan.remember(self.file,conversation.plan)
        conversation.jokes = conversation.plan = conversation.holds = conversation.rounds = None
    # ---- what is going on ----
    def look(self):
        now,small = time.monotonic(),stage.find('small_talk')
        rows = self.lineup.rows+([self.lineup.held] if self.lineup.held else [])
        fresh = [r for r in rows if now-r.at<FRESH]
        wrote = [t.at for t in conversation.turns if t.who]
        spoke = max([getattr(small,'user_at',-1e9),wrote[-1] if wrote else -1e9])
        open_,rounds = conversation.question,conversation.rounds
        event = any(r.kind in EVENTS and r.kind!='redeem' for r in rows)
        if rounds and rounds.running():          # a gift, a raid or a hard day comes before every game
            hard = conversation.hard and now-conversation.hard[1]<90
            (rounds.pause if event or hard else rounds.resume)(now)
        said = next((r for r in reversed(conversation.lines) if r.who=='Maya'),None)
        pair = self.pair(now,rows)
        self.flow.alone = hosting.away()
        heavy = conversation.about_hard()       # one kind answer, and then she does not dig in it
        return flow.Look(pair=pair,nobody=hosting.away() and not self.wrote_lately(),typing=pair and self.robin_now(),event=event,due=bool(rounds and rounds.due(list(conversation.turns),now)),waiting=len(fresh),direct=any(self.direct(r) for r in fresh),
            silent=now-self.ended,quiet=now-spoke,crowd=sum(now-t<60 for t in wrote),asked=bool(open_ and not open_['answered'] and now-open_['at']<45 and said and conversation.asks(said.text)),
            topic=bool(conversation.thread()) and not heavy,parked=bool(conversation.parked()),item=bool((conversation.plan or conversation.jokes or conversation.rounds) and not (rounds and rounds.running()) and now>self.item_dry),running=bool(conversation.plan and getattr(conversation.plan,'running',bool)()),look=bool(conversation.thread()) and not heavy and not self.tale and not on_tiktok() and self.may_look())
    def pair(self,now,rows=()):
        """Is it a talk between Robin and her? True when no viewer wrote for some minutes."""
        import show_plan
        rounds = conversation.rounds
        two = bool(self.robin and engine.three() and not hosting.away() and not any(r.kind!='task' and not r.owner for r in rows) and not (rounds and (rounds.running() or rounds.wanted))
            and (practice.now and not practice.now.viewers or not any(t.who not in ('','Robin') and now-t.at<pace.VIEWERS for t in reversed(conversation.turns))))
        if two!=conversation.pair:
            pace.note('only Robin is here' if two else 'viewers are here')
        conversation.pair = two
        plan = conversation.plan
        if plan and getattr(plan,'segments',None) in (show_plan.SEGMENTS_3,show_plan.SEGMENTS_ROBIN):
            plan.segments = show_plan.SEGMENTS_ROBIN if two else show_plan.SEGMENTS_3
        if two:
            self.flow.talk = pace.read(list(conversation.turns)[-60:],now)
            if practice.now and practice.now.asked:
                self.flow.talk = pace.invited(self.flow.talk)
            if hosting.last and now-hosting.last[1]<120:         # Robin just came back, so her lines before that waited for nobody
                self.flow.talk.engaged,self.flow.talk.alone = max(.6,self.flow.talk.engaged),min(1,self.flow.talk.alone)
        return two
    @staticmethod
    def robin_now():
        """Is Robin talking or typing at this moment?"""
        sess = stage.session()
        now = time.monotonic()
        voice = getattr(sess,'voice',None)
        talks = now-getattr(voice,'talked',-1e9)<2.5 and now-getattr(voice,'began',-1e9)<15        # longer is a film or a game
        return bool(sess and (getattr(sess,'recording',False) is True or talks or now-getattr(sess,'typed_at',-1e9)<4))
    def listen_in(self):
        """She says her answer to Robin right now, so what comes after it can be prepared. The loop of the show calls this also while she speaks."""
        got = self.heard
        if not got or not engine.three():
            return
        if got[1]!=speech_gate.epoch:        # Robin broke in, so nothing of it counts any more
            self.heard = None
            self.cut()
            return
        if stage.called():
            return
        self.heard = None
        line,(text,out) = got[0],self.robins or ('',{})
        self.robins = None
        mine = out if out.get('line') and conversation._flat(line)[:40]==conversation._flat(out['line'])[:40] else {}
        self.flow.out = mine.get('after') or {}
        self.began('answer','Robin',text)(line)
        if hosting.away() and time.monotonic()-hosting.now.since<25:       # "Go. I have this" is no thought to go on with. Now her show begins
            self.flow.more,self.flow.gap = False,2.5
            self.drop()
            conversation.drop()
    def cut(self):
        """Robin spoke while she did. The thought waits, it may come back once."""
        if self.flow.more:
            conversation.park()
        self.flow.more = False
        if story.now:
            story.now.cut()
        self.drop()
        self.ended = time.monotonic()
    @staticmethod
    def direct(row):
        if (row.kind=='chat' and (str(getattr(row,'uid','')).startswith('tt:') or practice.now and practice.now.viewers)
                and not Lineup.aside(row) and (live_care.intent(row.text) or maya_dialogue.intent(row.text))):
            return True
        return row.kind!='chat' or row.owner or not Lineup.aside(row) and bool(re.search(r'\bmaya\b|\?|^!',row.text,re.I)) or bool(conversation._is_answer(stage.name(row.user),row.text,row.at))
    def may(self):
        """May she start something by herself? Not while Robin talks or something of the program is in the way."""
        small = stage.find('small_talk')
        if not small:
            return stage.busy()==''
        sess = small.session()
        if self.robin and recollect.serious('Robin',True,150):
            return False         # Robin told her something hard. A silence is better now than the next idea
        return small.on() and not small.held() and not small.talking() and time.monotonic()>=small.rest_until and not (sess and small.speaking_now(sess))
    # ---- the next line, while she still speaks ----
    def drop(self):
        """Something newer matters more. A message that she was thinking about goes back into the line."""
        old,self.ahead = self.ahead,None
        if old and not old[1].done():
            old[1].cancel()
        early,self.early = self.early,None
        if early and not early[1].done():
            early[1].cancel()
        held,self.lineup.held = self.lineup.held,None
        if held:
            self.lineup.rows.append(held)
    def think_early(self,look):
        """She hosts alone and pauses. The next idea is made during the pause and not after it, or a slow brain makes every pause longer."""
        if self.early or self.ahead or self.flow.more or look.event or look.waiting or look.due or self.paused==self.ended or not self.may():
            return
        self.paused = self.ended         # once per pause
        way = self.flow.pick(look)
        if way=='change' and audience_show() and hosting.away() and not conversation.about_hard():
            way = live_care.follow_up(way,look,self.flow.beats)
        if way not in ('wait','back'):               # back takes something out of what is open, and that must not get lost
            self.early = way,self._work(self.fresh_idea(way)),engine.changed
    async def fresh_idea(self,what,due=False):
        """(what think() gives, the item) for something new, compared with the ideas that she already had."""
        out,item = await self.idea(what)
        line = out and out.get('line')
        later = bool(item and re.search(r'\byou (?:said|told)\b|\bgoes on\b',getattr(item,'task',''),re.I))          # the second place of a ranking belongs to the third
        if not line or what not in ('change','ask','back','start') or due or getattr(item,'plain','') or later:
            return out,item
        go_on = lambda:not stage.called() and not self.lineup.rows
        old = await self.ideas.again(line,stage.ask,go_on)
        if old and not item:                 # the same thought in other words. One more idea, then rather nothing
            out,item = await self.idea(what)
            line = out and out.get('line')
            old = line and await self.ideas.again(line,stage.ask,go_on)
        if old:
            pace.note('the same idea as before, so she leaves it'+(f' [{what}: {line[:110]} == {old[:70]}]' if practice.WATCHED else ''))
            if item and what=='start' and hasattr(conversation.plan,'refused'):
                conversation.plan.refused(item)
            return dict(out,line=''),item
        return out,item
    def began(self,kind,who='',wrote=''):
        def start(line):
            self.drop()
            if kind=='go_on':
                self.text = (self.text+' '+line).strip()
                self.left = self.left[1:]
            else:
                self.text,self.who,self.wrote = line,who,wrote
                self.left,self.fresh = self.fresh,[]
                self.tale,self.made_up = self.made_up,False
            self.flow.held = bool(self.left)
            look = self.look()
            more = self.flow.after(kind,line,look,character.hard(wrote) or bool(self.robin and recollect.serious('Robin',True,150)))
            if kind=='reply' and audience_show() and (look.waiting or maya_dialogue.intent(wrote) in ('joke','away','win','truth','repair')):
                # Leave space after a punchline and let queued viewers speak next.
                self.flow.more = more = False
            if more:
                self.ahead = 'go_on',self._work(self._more(line)),None,engine.changed
            elif look.waiting and (not self.robin or hosting.away()):         # Robin may say something first, and then this would be old
                event = self.lineup.next()
                if event:
                    self.lineup.held = event
                    self.ahead = 'reply',self._work(self._reply(event,line)),event,engine.changed
        return start
    def curious(self,event):
        """Will she look up what this viewer asks?"""
        event.look = event.kind=='chat' and research.wants(event.text) and self.may_look()
    @staticmethod
    def _work(what):
        task_ = asyncio.ensure_future(what)
        task_.add_done_callback(lambda t:t.cancelled() or t.exception())         # looked at, also when nobody needs it any more
        return task_
    async def _more(self,now='',silent=False):
        last = self.flow.beats>=flow.BEATS-1 and not silent
        name,how = self.ways.deal(self.flow.beats+1,last,conversation.pair)
        size = 'reply' if last else persona.size('go_on',mood.now)
        seed = self.left[0] if self.left else getattr(self.flow,'seed','')
        task_ = flow.go_on(self.text,how,self.who if self.flow.beats<2 else '',self.wrote,silent,**(dict(seed=seed) if seed else {}))
        if audience_show() and hosting.away() and not conversation.about_hard():
            size = 'brief'
            task_ += (' Pay off the setup with one concrete consequence or a twist. End the bit.' if last else
                      ' Stay with the same situation. Show the consequence of your choice in one specific scene. Do not summarize.')
        plan = conversation.Plan('',self.text)
        plan.free = False
        plan.topic += ' '+self.text+' '+self.wrote
        out = await think(task_,self.solo,self.text,go_on=lambda:not stage.called() and not any(self.direct(r) for r in self.lineup.rows),plan=plan,now=now,size=size)
        return dict(out,move='on '+name)
    async def _reply(self,event,now):
        self.curious(event)
        if got := await _asked_for(event):
            return got
        return await think(told(event),self.solo,event.text,event.user,self.lineup.others(),by='Robin' if event.owner else '',event=event,now=now)
    async def ready(self,kind,event=None):
        """What was prepared for this, or None."""
        row,self.ahead = self.ahead,None
        if not row:
            return None
        if row[0]!=kind or row[2] is not event or row[3]!=engine.changed:
            self.ahead = row
            self.drop()
            return None
        try:
            out = await row[1]
            return out if out['line'] else None
        except (stage.Interrupted,asyncio.CancelledError):
            if (me := asyncio.current_task()) and me.cancelling():
                raise
            return None
    # ---- looking something up ----
    def may_look(self):
        return practice.allows('web') and tool_policy.left() and not team.gaming and (not self.looking or self.looking.done())
    def look_for(self,text,who='',plan=None):
        """Search in the background while she talks on. The result comes into the line as a task of its own, when it is still worth something."""
        began = time.monotonic()
        claimed = '' if plan else research.claim(text)
        async def work():
            got,question = None,plan[1] if plan else text
            try:
                words = plan or await research.plan((claimed and f'Somebody says this: {claimed}. Is it true?') or text,go_on=lambda:not stage.called())
                if not words:
                    if who or claimed:
                        self.lineup.rows.append(Event('task',who,research.told(text,False),found=(text,False)))
                    return
                question = words[1]
                got = await research.answer(*words,go_on=lambda:not stage.called())
            except stage.Interrupted:
                return
            except tool_policy.Refused:
                got = False
            except Exception as exc:
                stage.problem('look up',exc)
            if plan and not who and not got and not research.promised([r.text for r in conversation.lines if r.who=='Maya'][-6:]):
                research.note('left','her own idea, she told nobody, and nothing was found')
            elif time.monotonic()-began<research.LATE and engine.three():
                self.lineup.rows.append(Event('task',who,research.told(question,got),found=(question,got)))
            else:
                research.note('too late','nobody waits for it any more')
        self.looking = self._work(work())
    # ---- subjects ----
    def stock(self):
        """New subjects for later, while nothing happens."""
        plan = conversation.plan
        if not plan or not hasattr(plan,'stock') or self.stocking and not self.stocking.done() or self.ahead or self.lineup.rows or self.stocked>=6 and not plan.low() or time.monotonic()<self.item_dry:
            return
        import show_plan
        async def work():
            quiet = lambda:not stage.called() and not self.ahead and not self.lineup.rows and self.stocking is me
            me = asyncio.current_task()
            before = show_plan.past(self.file)[0] if self.file else []
            with contextlib.suppress(stage.Interrupted):
                if not practice.now:
                    await interests.refill(quiet)
                await plan.stock(lambda *a:stage.ask(*a,go_on=quiet),lambda s:stage.allowed(s,quiet),before)
                self.stocked += 1
        self.stocking = asyncio.ensure_future(work())
        self.stocking.add_done_callback(lambda t:t.cancelled() or t.exception() and stage.problem('subjects',t.exception()))
    async def idea(self,what):
        """(what think() gives, the item of the plan or None, whom it is about) for something she starts by herself."""
        if mood.now:
            mood.now.felt('unanswered' if self.look().asked else 'quiet')
        due = bool(conversation.rounds and conversation.rounds.due(list(conversation.turns),time.monotonic()))
        go_on = lambda:not stage.called() and (due or not self.lineup.rows)
        topic = None if conversation.about_hard() else conversation.thread()
        told_ = topic.told() if topic else ''
        if what=='go_on':
            if not topic:
                return None,None
            self.text = self.text or topic.line
            return await self._more(silent=True),None
        if what=='back':
            old = conversation.take_back()
            if not old:
                return None,None
            about = old.about
            plan = conversation.Plan('',about,free=False)
            plan.topic += ' '+old.about+' '+old.line
            return await think(flow.back(old.who,old.told(),old.line),self.solo,about,go_on=go_on,plan=plan),None
        if what=='look_up':
            self.wish = await research.plan(told_+' '+(topic.line if topic else ''),go_on=go_on)
            if not self.wish:
                return None,None
            return await think(flow.look_up(self.wish[1]),self.solo,self.wish[1],go_on=go_on,plan=conversation.Plan('',told_+' '+self.wish[1],free=False),size='reply'),None
        if what=='ask':
            question=(flow.ask_robin if conversation.pair else flow.ask)(told_)
            if natural.enabled() and topic and conversation.may_ask() and not conversation.about_hard():
                question += ' Pick one unresolved detail from that subject. Ask for a concrete choice or prediction, never repeat the last question or assume a response.'
            return await think(question,self.solo,told_,go_on=go_on,plan=conversation.Plan('',told_,free=True),size='reply'),None
        if what=='start':
            item = conversation.item()
            if not item:
                self.item_dry = time.monotonic()+60
                return None,None
            if getattr(item,'kind','talk')!='talk':
                return (dict(play=item),item) if hasattr(item,'play') else (None,None)
            about = getattr(item,'about','') or item.task
            for turn_ in range(2):
                task = points.place(item.task,self.places)+(flow.NAME_IT if turn_ else '')
                own = '' if not hosting.away() and not conversation.pair or conversation.rounds and conversation.rounds.running() else 'ranking' if 'Begin a ranking' in task else 'thought' if 'Start a subject by yourself' in task else ''
                if 'Begin a ranking' in task or 'Begin an official ranking' in task:
                    task += ' First say what you are ranking out loud, then give the first entry.'
                out = await think(task,self.solo,about,go_on=go_on,size='story' if getattr(item,'segment','')=='story' else 'brief' if getattr(item,'segment','')=='bit' and 'end of the bit' in task else 'thought',**(dict(own=own) if own else {}))
                if own=='ranking':
                    self.places = (out.get('after') or {}).pop('left',[])
                if getattr(item,'segment','')=='ranking' and out['line']:
                    out['line'] = points.one_place(out['line'],item.task)
                if getattr(item,'segment','')=='ranking' and 'Begin ' in task and out['line'] and not re.search(r'\b(?:ranking|rank|top (?:3|three))\b',out['line'],re.I) and about.lower() not in out['line'].lower():
                    out['line'] = 'My ranking of ' + about.rstrip('.') + '. ' + out['line']
                if out['line'] and not turn_ and getattr(item,'segment','') and flow.middle(out['line']) and not (conversation.rounds and conversation.rounds.running()):
                    continue
                if out['line'] and not conversation.refuses(out['line'],item):
                    return out,item
            if getattr(item,'source',None) is not None and hasattr(conversation.jokes,'refused') and go_on():
                conversation.jokes.refused(item,time.monotonic())
            if getattr(item,'plain',''):
                return dict(line=item.plain,mood='happy',gesture='nod',move='plain'),item
            if conversation.rounds and conversation.rounds.running() and hasattr(item,'check'):
                conversation.rounds.stop()           # no good line, and nothing to say instead
            elif line := points.entry(item.task,self.places):
                pace.note('no good line for this place, so she says the entry that she decided before')
                return dict(line=line,mood='smug',gesture='',move='plain'),item
            elif hasattr(conversation.plan,'refused'):
                conversation.plan.refused(item)
            return None,None
        solo_live = audience_show() and hosting.away() and not conversation.about_hard()
        if solo_live:
            card = await asyncio.to_thread(character.deal,'tiktok solo',live_care.PREMISES)
        else:
            from Brain import play,six
            card = await asyncio.to_thread(character.deal,*(('robin',(*character.ROBIN,*(play.INVITES if six.one() else ()))) if conversation.pair else ('idle',character.ALONE) if hosting.away() and not self.wrote_lately() else ('idle',character.IDLE)))
        bridge = natural.enabled() and not conversation.pair and topic and not conversation.about_hard() and not (hosting.last and time.monotonic()-hosting.last[1]<60)
        task_ = flow.change(card,told=told_ if bridge else '',pair=conversation.pair)
        if solo_live:
            task_ = (card + ' Lead with your decision or the first concrete detail. Keep it short and leave room for a reply. '
                     'No invented viewers, votes, personal memories or random topic switches.')
        own = dict(own='thought') if hosting.away() else {}
        out = await think(task_,self.solo,card,go_on=go_on,**own)
        if out['line'] and flow.middle(out['line']):
            again = await think(task_+flow.NAME_IT,self.solo,card,go_on=go_on,**own)
            out = again if again['line'] else out
        return out,None

def _once_more(lineup,event,what):
    """An error or a turn that hung is no reason to forget somebody: this message goes back into the line, once."""
    async def go(*args,**kwargs):
        try:
            return await what(*args,**kwargs)
        except (Exception,asyncio.CancelledError):
            if not getattr(event,'again',False):
                event.again = True
                lineup.rows.insert(0,event)
            raise
    return go

async def step(host):
    """Maya 3 decides once, and does it. Returns (what happened, the line, the event or None), or None when she says nothing now."""
    host.listen_in()
    look = host.look()
    if over := _hours(host,look):
        return await over
    if story.now and not story.now.paused and not look.event and not look.waiting:
        return await _tell(host,story.now,look)
    if hosting.quiet() and look.pair:
        return None                          # Robin wants to concentrate
    if host.early and (host.early[2]!=engine.changed or not hosting.away()):
        host.drop()
    what = host.flow.choose(look)
    # Give a fresh premise a second beat before discarding it. Never delay an answer.
    if what=='change' and not host.early and audience_show() and hosting.away() and not conversation.about_hard():
        what = live_care.follow_up(what,look,host.flow.beats)
    early = None
    if host.early and what not in ('wait','listen','react','reply') and not look.due:
        early,host.early = host.early,None
        what = early[0]
    if look.pair and what in ('change','back','start') and not (look.due or look.running or look.waiting or look.event):
        import maya_grounding
        if maya_grounding.hold_topic(look, conversation.owner_rows(), list(conversation.lines)):
            # Preserve the existing scheduler. No forced filler, pending rounds still run.
            return None
    if what in ('wait','listen'):
        if hosting.away() and look.silent>.3:
            host.think_early(look)
        if look.silent>2 and not (host.early and not host.early[1].done()):
            host.stock()
        return None
    if what in ('react','reply'):
        event = host.lineup.held if what=='reply' and host.lineup.held else None
        if event:
            host.lineup.held = None
            ready = await host.ready('reply',event)
        else:
            broke = host.flow.more and host.text if host.robin else ''
            if host.flow.more:
                conversation.park()          # she was not finished. Perhaps later
            host.drop()
            ready,event = None,host.lineup.next()
            if event:
                host.curious(event)
                if broke and (event.kind!='chat' or event.found):
                    event.broke = broke
        if event is None:
            return None
        if event.found and conversation.left(str(event.found[0])):
            pace.note('what she looked up is no subject any more')
            return None
        host.flow.more = False
        end,line = await _once_more(host.lineup,event,perform)(event,host.solo,host.lineup,host.client,titles=stage.live() if host.titles is None else host.titles,label=host.label,ready=ready,began=host.began(what,stage.name(event.user) if event.kind=='chat' else '',event.text))
        host.ended = time.monotonic()
        if event.found:
            research.note('told' if end=='said' else 'not told','' if end=='said' else end)
            if end=='said' and isinstance(event.found[1],dict):
                interests.learned(event.found[0],event.found[1].get('fact'))
        if end!='said':
            host.drop()
            host.flow.failed()
        elif event.look and host.may_look():
            host.look_for(event.text,event.user)
        elif host.room and event.kind=='chat':
            host.flow.gap = max(host.flow.gap,host.room())
        return end,line,event
    if not host.may():
        host.drop()
        host.ended = max(host.ended,time.monotonic()-1)
        if host.robin and conversation.pair:
            host.flow.more = False
            pace.note('something is in the way, so she waits')
        return None
    item = None
    await stage.status('Thinking')
    try:
        if what=='go_on' and host.flow.more:
            out = await host.ready('go_on') or await host._more()
            host.flow.more = False
        else:
            out = None
            if early:
                with contextlib.suppress(stage.Interrupted):
                    out,item = await early[1]
            if not out:
                host.drop()
                out,item = await host.fresh_idea(what,look.due)
    except stage.Interrupted:
        host.flow.more = False
        conversation.park()
        return None
    finally:
        await stage.status('')
    if out and out.get('play'):
        end = 'said' if await _play(item) else 'nothing'
        host.ended = time.monotonic()
        host.flow.after(what,'',host.look()) if end=='said' else host.flow.failed(what)
        host.flow.more = False
        return end,'',None
    line = out and out['line']
    if not line:
        host.flow.failed(what)
        return None
    if not look.pair and not look.due and studio.reject(line):
        host.drop()
        host.flow.failed(what,'only filler')
        return None
    if conversation.left(line+' '+(getattr(item,'about','') or '')) and not (conversation.rounds and conversation.rounds.running()):
        pace.note('that subject was given up, so she leaves it')
        host.flow.more = False
        host.drop()
        host.flow.failed(what)
        return None
    now = host.look()
    if now.event or not look.due and (now.direct or now.waiting and what!='go_on'):       # somebody was quicker
        conversation.park()
        host.flow.more = False
        return None
    if look.pair:
        if host.robin_now():                 # Robin began to talk while she was thinking
            host.cut()
            return None
        if (out.get('after') or {}).get('worth')==1 and not item and what!='go_on' and out.get('bad',0)>.2:
            host.flow.failed(what,'only filler')
            return None
        host.flow.out = out.get('after') or {}
    host.made_up = bool(getattr(item,'segment','') in ('story','bit') or line and hosting._IMAGINED.search(line[:40]))
    host.fresh = list((out.get('after') or {}).get('left',()))[:points.BEATS]
    if what in ('start','change'):
        conversation.drop()                  # a new subject begins
    thought_at = time.monotonic()
    try:
        end = await stage.say(line,out['mood'],out['gesture'],titles=stage.live() if host.titles is None else host.titles,client=host.client,patience=10,answer=False,label=host.label,to='Robin' if look.pair else 'chat',about='' if what!='start' else getattr(item,'about',''),began=lambda seconds:host.began(what)(line))
    except stage.Interrupted:
        end = 'stopped'
    host.ended = time.monotonic()
    import experience
    experience.said(line,end,'Robin' if look.pair else 'chat',None,'callback' if getattr(item,'kind','')=='callback' or getattr(item,'segment','')=='callback' else getattr(item,'segment','') or out.get('move',''),out['mood'],thought_at,host.ended,own=True)
    if end=='stopped' and host.robin:        # Robin broke in. That is no failure, and the thought may come back
        host.cut()
        return end,line,None
    if end=='said':
        if not look.pair:
            studio.delivered(line)
        if look.pair:
            conversation.remarks += bool(pace.QUIET.search(line))
        if host.robin and (sess := stage.session()) and hasattr(getattr(sess,'voice',None),'invite'):
            sess.voice.invite()              # Robin may answer this without her name
        host.ideas.add(line)
        brain._safe(lambda:humour.said(line,out.get('move','') if not item else ''))
        if item:
            conversation.spoken(item,line)
        if getattr(item,'segment','')=='trivia':         # the guesses had their answer now
            host.lineup.rows = [r for r in host.lineup.rows if r.kind!='chat' or len(r.text.split())>3 or 'maya' in r.text.lower()]
        if what=='look_up' and host.wish and host.may_look():
            host.look_for('',plan=host.wish)
        await asyncio.to_thread(keep_own,line,out.get('move',''),what=='go_on')
    else:
        host.drop()
        host.flow.failed(what)
        if item and conversation.rounds and conversation.rounds.running() and hasattr(item,'check'):
            conversation.rounds.missed(end=='filtered')
    return end,line,None

def _hours(host,look):
    """The minutes that Robin gave her are over: she says so once, and the show is like before."""
    a = hosting.now
    if not a or not a.over() or look.waiting or look.event or look.typing or look.silent<1.5 or story.now and not story.now.paused:
        return None
    hosting.end()
    if a.how=='focus':
        return None
    async def say():
        said = f'The {hosting.long(a.minutes)} for which Robin gave you the show are over. Say in one or two short sentences that your time as the boss is over and that Robin can have it back. No question, and do not say what Robin does now.'
        out = await perform(task(said),host.solo,host.lineup,host.client,titles=stage.live() if host.titles is None else host.titles,label=host.label)
        host.ended = time.monotonic()
        host.flow.more = False
        return (*out,None)
    return say()

async def _tell(host,tale,look):
    """The next piece of her story, when it is time. The piece after it is made while she speaks."""
    if look.typing or look.silent<tale.gap or tale.broken and min(look.silent,look.quiet)<tale.room or not host.may():
        return None
    who = 'Robin' if look.pair else 'the audience'
    good = lambda line:not (stage.wrong(line) or stage.bad(line) or persona.HUMAN.search(line))
    listening = lambda:story.now is tale and not tale.paused and not stage.called() and not host.lineup.rows
    make = lambda:story.piece(tale,lambda *a:stage.ask(*a,go_on=listening),good,who)
    await stage.status('Thinking')
    try:
        ready,tale.ahead = tale.ahead,None
        line = (await ready if ready else '') or await make()
    except (stage.Interrupted,asyncio.CancelledError):
        if (me := asyncio.current_task()) and me.cancelling():
            raise
        return None
    finally:
        await stage.status('')
    if story.now is not tale or tale.paused or host.robin_now() or host.lineup.rows:
        tale.cut()
        return None
    if not line:
        tale.failed += 1
        if tale.failed>1:                    # she can not get past this step. Better the end than a story that hangs
            tale.at,tale.half,tale.failed = tale.at+1,0,0
            if tale.at>=len(tale.steps):
                story.end()
        return None
    state = {}
    def began(seconds):
        state['seconds'] = seconds
        old = tale.told,tale.at,tale.half,tale.spoken,tale.done,tale.broken
        tale.told = [*tale.told]
        tale.heard(line,seconds)             # as if it was heard, so that the next piece knows it
        if not tale.done:
            tale.ahead = host._work(make())
        state['old'] = old
    chronicle.telling(True)
    try:
        end = await stage.say(line,'happy' if len(tale.told)%3 else 'thinking','',titles=stage.live() if host.titles is None else host.titles,client=host.client,patience=12,answer=False,label=host.label,to='Robin' if look.pair else 'chat',about=tale.plan['title'],began=began)
    except stage.Interrupted:
        end = 'stopped'
    finally:
        chronicle.telling(False)
    host.ended = time.monotonic()
    host.flow.more = False
    if end!='said':
        ahead = tale.ahead
        if state.get('old'):                 # nobody heard the end of it, so she tells it again
            tale.told,tale.at,tale.half,tale.spoken,tale.done,_ = state['old']
        tale.ahead = ahead
        tale.cut()
        tale.failed += end=='filtered'
        return end,line,None
    if not state:
        tale.heard(line)
    await asyncio.to_thread(keep_own,line,'story',True)
    if tale.done:
        story.end()
        host.flow.gap = random.uniform(5,9)
        if tale.own and practice.now:
            practice.now.until,practice.now.told = time.monotonic()+45,True          # only this story was wished. A short talk about it, and then it is over
    return end,line,None

async def _play(item):
    try:
        if not await item.play():
            return False
    except stage.Interrupted:
        return False
    conversation.spoken(item,'')
    return True

def keep_own(line,way='',more=False):
    """She said this by herself. more: the next piece of the line before, so both are one thing she said."""
    character.remember(line,way)
    _heard(line)
    stream_memory.note('',line)
    if more and history:
        before,old = history.pop()
        history.append((before,(old+' '+line)[-500:]))
    else:
        history.append(('Nobody writes at the moment. You talk by yourself.',line))

def new_stream():
    global _repeats
    history.clear()
    if _repeats:
        _repeats = RepeatGuard()
    conversation.clear()
    hosting.clear()
    try:
        import show_memory, running_jokes, evening_mind, mood_speech
        show_memory.clear(); running_jokes.clear(); evening_mind.clear(); mood_speech.clear()
    except Exception:
        pass
    chronicle.begin()
    mood.new()
    from Brain import play,six
    six.clear()
    play.now.end()
    for key in [k for k in _known if not isinstance(k,str)]:
        del _known[key]
    stream_memory.begin()
    stage.warm()

async def end_stream():
    """After the show: what is worth keeping, she writes down herself."""
    try:
        return await stream_memory.write()
    except Exception as exc:
        stage.problem('memory',exc)
        return 0
