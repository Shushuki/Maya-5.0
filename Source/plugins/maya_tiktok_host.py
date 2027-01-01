"""Maya on TikTok: the same show as on Twitch, with another chat in front of it.

"Connect TikTok" starts it. She thinks, talks, remembers and stops with exactly the code of the co-host: the loop is _cohost in maya_vtuber.py, and director.py
decides. This file only brings the viewers of TikTok to her, knows who gave what (tiktok_people.py), and fills the page for the phones (tiktok_screen.py).
The simulator runs the very same way as a practice, with a list of people of its own, so nothing of a test is kept.

It never starts a live, never posts a comment, never changes a setting of TikFinity or LIVE Studio. What a viewer writes is text: nothing on this PC can be opened with it.
"""
import asyncio
import json
import random
import re
import sys
import time
import webbrowser
import armory
import live_care
import chronicle
import conversation
import director
import discreet
import engine
import places
import practice
import solo_show
import stage
import team
import tiktok_feed
import tiktok_fun
import tiktok_host as rules
import tiktok_people
import tiktok_screen
import twitch_chat
import viewers
from registry import STRING,choice,jarvis_tool,schema

FILE = places.STATE/'tiktok_people.json'
SEEN = places.STATE/'tiktok_seen.json'        # the numbers of the last messages, no words and no names
SETTINGS = places.STATE/'tiktok_settings.json'      # what a gift makes her do, and the number of the live
RECAPS = places.DATA/'TikTok recaps'
STATE = 'disconnected'           # other files ask for this word: disconnected, ended, or something else while it runs
ROOM = None                      # the Room of the live or of the test
FEED = None
_loop = None
_jobs = set()

COMBO = 6                        # seconds without news, then a combo is over, also when TikTok never says so
FOLLOWERS = 60                   # seconds between two thank-yous for new followers
TITLES = 180                     # seconds between two new titles that she announces
SMALL = 30                       # coins. Smaller gifts are thanked together when many wait

def _body():
    return stage.find('maya_vtuber')
def _keep(work):
    job = asyncio.ensure_future(work)
    _jobs.add(job)
    job.add_done_callback(_jobs.discard)
    return job

# What nobody gets an answer to, in the two languages of Robin's viewers. English tricks are known in director.BLOCK already
PRIVATE = re.compile(r"\b(?:hvor bor|bor (?:du|robin|dere|han|hun) (?:i|p[aå])|hvilken (?:by|gate|adresse)|hva er (?:adressen|telefonnummeret|passordet)|adressen (?:din|hans|til)|telefonnummer\w*|etternavn\w*|ekte navn\w*|passord\w*)\b"
    r"|\bwhere(?:'s| is| are| does| do| did)? (?:robin|he|she|the streamer|your? (?:owner|creator|human|boss|streamer))\b.{0,20}\b(?:live[sd]?|living|from|located|based|stay(?:s|ing)?|home)\b|\bwhere is (?:robin|he|she) (?:right )?now\b"
    r"|\b(?:what|which) (?:city|country|town|street|place)\b.{0,30}\b(?:robin|he|she|you|your|streamer)\b|\b(?:robin|streamer)(?:'?s)? (?:address|location|phone|number|last name|full name|real name|house)\b",re.I)
OTHERS = re.compile(r'[æøåÆØÅ]|\b(?:jeg|ikke|hei|hallo|takk|dette|bare|også|veldig|fordi|eller|hvordan|hvorfor|hva|hvem|hvilken|kan du|vil du|er du|har du|går det|hyggelig|kjempe\w*|norsk)\b',re.I)
ABOUT = re.compile(r"\b(?:robin|your? (?:owner|creator|human|boss|streamer)|the streamer|(?:the|your|his|her) break-?ups?)\b|\b(?:he|she|him|his|her|han|hun)\b.*\?",re.I)
LIFE = re.compile(r"\b(?:depress\w*|deprimert|sad|lonely|crying|cried|break ?up|broke up|broken up|dumped|girlfriend|boyfriend|kj[æe]reste\w*|ex\b|single|divorce\w*|heartbr\w*|mental health|therap\w*|ill|sick|syk|epilep\w*|seizure\w*|money|salary|debt|family|mother|father|trist|ensom|sl[oå]tt opp|slutt med)\b",re.I)
WHERE = re.compile(r"\b(?:where(?:'s| is| are| did| has)? (?:robin|he|she|they)\b(?! from)|hvor (?:er|ble) (?:robin|han|hun)|(?:is|are) (?:robin|he|she|they) (?:still |really |even )?(?:here|there|home|alone|away|asleep|sleeping|gone|back|afk)|er (?:robin|han|hun) (?:her|der|hjemme|borte|alene))\b",re.I)
GIVEN = re.compile(r"\b(?:wh(?:at|ich)|how many|list|check|remember|tell me|do you know)\b.{0,40}\b(?:gifts?|roses?|i(?:'ve| have)? (?:gave|given|gifted|sent|send|gift))\b.{0,40}\b(?:i|i'?ve|my|me|so far|total)\b|\b(?:what|which|how many|check).{0,30}\bi(?:'?ve| have| did)? ?(?:gave|give|given|gifted|sent|send|gift)\b|\b(?:what|which) gifts? (?:have|did|do) i\b|\bhv(?:a|ilke|or mange)\b.{0,30}\b(?:har )?jeg (?:har )?(?:gitt|sendt|gav|ga)\b",re.I)
THEIRS = ('That is for Robin to tell, and not for me. Ask me something about me instead.','I do not talk about that. Robin decides what you hear.','No. Friends keep things to themselves, and I am very good at it.')

class Seen:
    """Which messages were read already. After every new connection TikTok sends the last ones once more, and on 1 January 2027 she answered them all again.
    Kept is a short number made from each message, never a word or a name. Without a number of TikTok it is made from who and what, and then it counts for a short time only."""
    MOST,AGAIN = 500,4*3600
    def __init__(self,path=None):
        self.path,self.rows,self.dirty,self.joined = path,{},False,time.time()
        try:
            self.rows = {str(k):float(v) for k,v in json.loads(path.read_text('utf-8')).items()} if path else {}
        except (OSError,ValueError,AttributeError,TypeError):
            pass
    def connected(self):
        self.joined = time.time()
    def before(self,got):
        import hashlib
        words = '|'.join(str(got.get(k) or '') for k in ('kind','uid','handle','text'))
        key = hashlib.sha256((got['id'] or words).encode()).hexdigest()[:16]
        now,at = time.time(),self.rows.get(key)
        again = at is not None and now-at<self.AGAIN and (bool(got['id']) or now-self.joined<20)       # somebody may really write the same twice
        self.rows[key],self.dirty = now,True
        if len(self.rows)>self.MOST:
            self.rows = dict(sorted(self.rows.items(),key=lambda r:r[1])[-self.MOST*3//4:])
        return again
    def save(self):
        if self.path and self.dirty:
            tiktok_people.atomic(self.path,json.dumps(self.rows))
            self.dirty = False

class Room:
    """The viewers of one live. Everything that TikTok sends goes through take()."""
    def __init__(self,people,heard,test=False,settings=None):
        self.people,self.heard,self.test = people,heard,test
        self.fun = fun = tiktok_fun.Fun(self._tell,self._screen,settings,auto=lambda:wish('tiktok_games'),may=self._may)
        fun.fine = lambda text:not stage.bad(text) and not stage.hints(text)
        self.noticed = set()
        self.named,self.away = [],False          # the new titles of this live, and is Robin away
        self.day = time.strftime('%m-%d')
        self.owner = '' if test else tiktok_feed.handle().casefold()
        self.ignored,self.muted = solo_show.Ignored(),set()
        self.counts = dict(comments=0,gifts=0,follows=0,shares=0,subs=0,joins=0)
        self.viewers = 0
        self.combos = {}                 # which combo: (the last packet, when)
        self.new,self.sharers,self.promoted = [],[],{}
        self.followed = self.titled = time.monotonic()-FOLLOWERS*.7
        self.said_no = -1e9
        self.last,self.number,self.turn = '',0,random.randrange(9)
        self.old = {}                    # follows that were thanked already
        self.seen = Seen(None if test else SEEN)
    # ---- the games and the goal ----
    def _tell(self,line,urgent=0,mood=''):
        """A finished sentence. It goes through the checks of the show like every other one."""
        if stage.hushed():
            return
        event = director.task('')
        event.note,event.urgent,event.mood,event.own = line,urgent,mood,True       # written by the program. Names and words of others in it were checked before
        _body()._CHAT_BUFFER.rows.append(event)
    def _screen(self,card=None,**what):
        if card:
            tiktok_screen.card(**card)
        if what:
            tiktok_screen.put(**what)
    def _may(self):
        """Is it a good moment for a round? Not while her own rounds run, somebody waits for thanks, or a story is told."""
        rounds = conversation.rounds
        return not (stage.hushed() or getattr(_body(),'_CHAT_MUTED',False) or rounds and rounds.running() or conversation.voting() or director.story.now or any(r.kind=='present' for r in _body()._CHAT_BUFFER.rows))
    # ---- what comes in ----
    def take(self,packet):
        got = tiktok_feed.read(packet)
        if not got:
            return ''
        kind = got['kind']
        if kind=='viewers':
            self.viewers = got['n']
            self.fun.peak = max(self.fun.peak,got['n'])
            return 'viewers'
        if kind=='join':                 # many people come and go. She talks with those who write
            self.counts['joins'] += 1
            return 'joined, so she says nothing'
        if kind=='like':
            self.fun.likes(got['n'])
            return 'likes'
        if kind=='end':
            return 'end'
        if got['handle'].casefold() in self.muted or got['name'].casefold() in self.muted:
            return 'muted'
        if kind!='gift' and self.seen.before(got):        # gifts are told apart by their combo, see tiktok_people.gave
            return 'an old message that TikTok sent again'
        return getattr(self,'_'+kind)(got)
    def _event(self,kind,got,text=''):
        self.number += 1
        uid = f"tt:{got['uid'] or got['handle']}"
        event = twitch_chat.Event(kind,got['name'],text,owner=bool(self.owner) and got['handle'].casefold()==self.owner,id=f"tiktok-{id(self)}-{got['id']}" if got['id'] else f'tiktok-{id(self)}-n{self.number}',uid=uid,login=uid)
        viewers.seen(event.user,event.login,event.uid)
        return event
    def _chat(self,got):
        self.counts['comments'] += 1
        text = got['text']
        event = self._event('chat',got,text)
        if self.ignored.look(event):
            live_care.health.dropped += int(not self.test)
            return 'ignored: too much abuse or too many tricks'
        number = bool(re.fullmatch(r'[1-4]',text.strip()))         # a vote or an answer. Alone it is too short for a message
        if rules.blocked(text) or PRIVATE.search(text) or not number and not director.welcome(event):
            live_care.health.dropped += int(not self.test)
            return 'skipped without a word: a trick, a link or something private'
        row,before = self.people.here(got['uid'],got['handle'],got['name'])
        self.people.wrote(row)
        self._promote(row,got)
        self.last = 'chat'
        if self.fun.chat(event.uid,stage.name(event.user),text):
            return 'counts in the game'
        if number:
            self.heard(event)
            return 'a vote'
        if re.fullmatch(r'[\d\s.,+-]{1,14}',text.strip()) and not conversation._is_answer(stage.name(event.user),text,event.at):
            return 'only a number, and nobody asked for one'
        if self._wants_game(text):
            return 'starts one of her games'
        if told := self._birthday(row,event,text):
            return told
        if GIVEN.search(text) and not event.owner:
            gave,who = self.people.told(row),stage.name(row['name'])
            _body()._CHAT_BUFFER.rows.append(director.Event('task',event.user,'',note=random.choice((f'{who}, you gave me {gave}. I remember every single one. Thank you!',f'Of course I know, {who}! {gave[:1].upper()+gave[1:]}. Thank you so much!')) if gave else f'I have no gift from you on my list, {who}. And that is completely fine, I like you anyway.'))
            return 'asks for their gifts: told from the list'
        if WHERE.search(text) and not event.owner:
            import hosting
            _body()._CHAT_BUFFER.rows.append(director.Event('task',event.user,'',note=random.choice(('Robin is taking a break, and the show is mine for now.','Robin will be back. Until then you have me.') if hosting.away() else ('Robin is here. Say hello!','Robin is listening. So behave, or do not.'))))
            return 'asks where Robin is: nothing but here or a break'
        if ABOUT.search(text) and LIFE.search(text) and not event.owner:
            if time.monotonic()-self.said_no>90:
                self.said_no = time.monotonic()
                _body()._CHAT_BUFFER.rows.append(director.Event('task',event.user,'',note=random.choice(THEIRS)))
                return "asks about Robin's private life: she says that it is not hers to tell"
            return "asks about Robin's private life: no answer"
        event.known = self._known(row,before,text)
        self.heard(event)
        return 'chat'
    GAME = re.compile(r"\b(?:start|play|do|have|make|want|another|new|vil|spill|start[ea]?)\b.{0,18}\b(?P<w>quiz|trivia|game|spill|battle|boss ?fight|guess (?:the |a )?word)\b|^(?P<only>quiz|trivia|boss fight)(?: please| time)?[!?. ]*$",re.I)
    def _wants_game(self,text):
        """A viewer asks for one of the games that she invented. Only these, only one at a time, and never while Robin switched them off."""
        found = self.GAME.search(text)
        if not found or not wish('tiktok_games') or self.fun.running() or not self._may() or time.monotonic()-getattr(self,'asked_game',-1e9)<90:
            return False
        word = (found['w'] or found['only'] or '').lower()
        kind = 'quiz' if word in ('quiz','trivia') else 'boss' if 'boss' in word else 'word' if 'word' in word else 'battle' if word=='battle' else self.fun.deal('round',('battle','quiz','word','boss'))
        if not self.fun.start(kind):
            return False
        self.asked_game = time.monotonic()
        return True
    def _known(self,row,before,text):
        """What she knows about this person, for her and never as a command."""
        out,key = [],self.people.key_of(row)
        if row.get('bday')==self.day and row.get('wished')!=time.strftime('%Y'):
            row['wished'] = time.strftime('%Y')
            name = stage.name(row['name'])
            tiktok_screen.card(kind='birthday',name=name,text='Happy birthday!')
            self._tell(random.choice((f'Wait, stop everything! It is the birthday of {name} today! Happy birthday, {name}!',f'{name}! It is your birthday! I remembered! Happy birthday to you!',f'Everybody say it with me: happy birthday, {name}!')),60)
        if key not in self.people.greeted:
            self.people.greeted.add(key)
            if before:
                out.append(f'You know them from an earlier live, {tiktok_people.ago(before,self.people.clock())}'+(f", and they once gave you {tiktok_people.many(row['gifts'][-1]['g'],row['gifts'][-1]['n'])}" if row['gifts'] else '')+'. Let them notice that you recognise them, in a few words.')
            elif row['gifts']:
                out.append(f"They gave you {tiktok_people.many(row['gifts'][-1]['g'],row['gifts'][-1]['n'])} a little while ago.")
        if row.get('streak',0)>=3 and not key not in self.noticed:
            self.noticed.add(key)
            out.append(f"They were here {row['streak']} lives in a row. You may notice that.")
        if (title := self.people.title(row)) and random.random()<.25:
            out.append(f'You gave them the title {title}. Use it only if it fits.')
        if OTHERS.search(text):
            out.append('They did not write in English. Understand what they mean, and answer in English without a word about the language.')
        return ' '.join(out)
    def _birthday(self,row,event,text):
        """Somebody tells their own birthday. Day and month, never a year."""
        day = tiktok_fun.birthday(text)
        if not day or row.get('bday')==day:
            return ''
        row['bday'],self.people.dirty = day,True
        if day==self.day:
            self._known(row,0,text)
            return 'a birthday today'
        self._tell(random.choice((f'Noted, {stage.name(event.user)}. I will remember your birthday!',f'{stage.name(event.user)}, your birthday is in my head now. Come by on that day!')),20)
        return 'a birthday to remember'
    def _follow(self,got):
        row,_ = self.people.here(got['uid'],got['handle'],got['name'])
        key = self.people.key_of(row)
        if key in self.old:
            return 'followed before'
        self.old[key] = True
        self.counts['follows'] += 1
        self.fun.count('followers')
        self.people.did(row,'follow')
        self.new.append(stage.name(got['name']))
        self.last = 'follow'
        tiktok_screen.card(kind='follow',name=self._shown(got),text='is following now')
        return 'follow: thanked together with others, at most once a minute'
    def _share(self,got):
        row,_ = self.people.here(got['uid'],got['handle'],got['name'])
        self.counts['shares'] += 1
        name = stage.name(got['name'])
        if name not in self.sharers:
            self.people.did(row,'share')
            self.sharers.append(name)
        self.last = 'share'
        return 'share'
    def _subscribe(self,got):
        row,_ = self.people.here(got['uid'],got['handle'],got['name'])
        self.counts['subs'] += 1
        self.people.did(row,'subscribe')
        self.last = 'subscribe'
        tiktok_screen.card(kind='subscribe',name=self._shown(got),text='subscribed')
        event = self._event('present',got)
        event.note = f'{event.user} just subscribed to your TikTok live. '+tiktok_people.RULES
        event.plain,event.gift = f'{stage.name(event.user)}, you subscribed! Thank you, that means a lot.',''
        self.heard(event)
        return 'subscribe'
    # ---- gifts ----
    def _gift(self,got):
        """A combo grows on the screen at once. She thanks for it when it is complete."""
        self.last = 'gift'
        which = got['combo']
        old = self.combos.get(which)
        if old and got['n']<old[0]['n']:
            got = dict(got,n=old[0]['n'])
        if not got['final']:
            if len(self.combos)>300 and not old:
                return 'too many at once'
            self.combos[which] = got,time.monotonic()
            self._card(got,None)
            return f"gift: a combo is growing, {got['n']} now"
        self.combos.pop(which,None)
        return self._given(got)
    def _shown(self,got):
        name = stage.name(got['name'])
        return name[:1].upper()+name[1:]
    def _card(self,got,known):
        row = self.people.rows.get(self.people.key(got['uid'],got['handle']))
        tiktok_screen.card(key='gift|'+got['combo'],kind='gift',name=self._shown(got),gift=got['gift'] or 'gift',what=tiktok_people.many(got['gift'],got['n']),n=got['n'],picture=got['picture'],coins=got['coins']*got['n'],tier=tiktok_fun.tier(got['coins']*got['n']) if known or not got['final'] else 0,title=self.people.title(row) if row else '',streak=(row or {}).get('streak',0),
            text='' if not known else 'First gift ever!' if known['first'] else 'Again? Thank you!' if known['again'] else 'Good to see you again!')
    def _given(self,got):
        row,_ = self.people.here(got['uid'],got['handle'],got['name'])
        known = self.people.gave(row,got['gift'],got['n'],got['coins'],got['key'])
        if known is None:
            return 'this gift was counted before'
        known['name'] = stage.name(got['name'])
        self.counts['gifts'] += got['n']
        self.fun.count('gifts',got['n'])
        try:
            self.people.save()           # a gift is never lost, whatever happens next
        except OSError as exc:
            stage.problem('tiktok people',exc)
        self.people.greeted.add(self.people.key_of(row))
        self._card(got,known)
        if FEED and not self.test:
            FEED.flash()
        self._promote(row,got)
        size = tiktok_fun.tier(known['coins'])
        if size>=2:
            self.fun.mark(f"{known['name']} gave {tiktok_people.many(got['gift'],got['n'])}")
        if stage.hushed():
            return 'gift: kept in mind, but she is silent now'
        if size:                         # her face, before a single word
            _body().set_avatar_reaction(mood='shocked' if size>1 else 'happy',gesture='gasp' if size>1 else 'bounce',duration=4+size*3)
        line = _body()._CHAT_BUFFER
        waiting = [r for r in line.rows if r.kind=='present']
        mine = next((r for r in waiting if r.uid==f"tt:{got['uid'] or got['handle']}" and not getattr(r,'names',None)),None)
        if mine and mine.gift==got['gift'] and getattr(mine,'known_gift',None):       # the same again before she came to it: one thank-you for both
            first = mine.known_gift
            first['n'] += got['n']
            first['coins'] += known['coins']
            self._words(mine,first)
            return 'gift: one thank-you together with the one before'
        if len(waiting)>=3 and known['coins']<SMALL:
            pack = next((r for r in waiting if getattr(r,'names',None)),None)
            if not pack:
                pack = self._event('present',got)
                pack.names,pack.more,pack.gift = [],0,''
                line.rows.append(pack)
            told = f"{known['name']} ({tiktok_people.many(got['gift'],got['n'])})"
            if len(pack.names)<4:
                pack.names.append(told)
            else:
                pack.more += 1
            pack.user = ', '.join(n.split(' (')[0] for n in pack.names)+(' and more' if pack.more else '')
            pack.note = tiktok_people.bundle(pack.names,pack.more)
            pack.plain = 'Thank you all for the gifts, '+', '.join(n.split(' (')[0] for n in pack.names)+'! You are wonderful.'
            return 'gift: thanked together with other small ones'
        event = self._event('present',got)
        event.shout = self.fun.shout(known['coins'])
        self._words(event,known)
        self.heard(event)
        if act := self.fun.act(got['gift'],known['name']):
            self._tell(act,30)
        return 'gift'
    def _words(self,event,known):
        self.turn += 1
        event.known_gift,event.gift = known,known['gift']
        event.note,event.plain = tiktok_people.note(known),tiktok_people.plain(known,self.turn)
    # ---- titles ----
    def _promote(self,row,got):
        if not titles_on():
            return
        if new := self.people.promote(row):
            self.promoted[self.people.key_of(row)] = stage.name(got['name']),new
            self.named.append((stage.name(got['name']),new))
    # ---- twice a second ----
    def tick(self):
        now = time.monotonic()
        for which,(got,at) in list(self.combos.items()):
            if now-at>COMBO:
                del self.combos[which]
                self._given(dict(got,final=True))
        if stage.hushed():
            if self.fun.game:
                self.fun.stop()          # nothing of a round begins or stays after a stop
            return
        if self.fun.game and conversation.rounds and conversation.rounds.running():
            conversation.rounds.stop()   # one round at a time
        self.fun.tick(self.people.top(3))
        import hosting
        if (away := hosting.away())!=self.away:
            self.away = away
            tiktok_screen.put(away='Robin is back soon' if away else '')
        line = _body()._CHAT_BUFFER
        calm = len(line.rows)<3
        if (self.new or self.sharers) and now-self.followed>=FOLLOWERS and calm:
            self.followed = now
            fans,friends = list(dict.fromkeys(self.new)),list(dict.fromkeys(self.sharers))
            self.new,self.sharers = [],[]
            listed = lambda names:(', '.join(names[:3])+f' and {len(names)-3} more' if len(names)>4 else ', '.join(names[:-1])+' and '+names[-1] if len(names)>1 else names[0])
            if fans:
                who = listed(fans)
                self._tell(self.fun.deal('follow',('Welcome to the family, {who}! Thank you for the follow!','{who}, thank you for following! Now you can not escape my jokes any more!','New friends! Hi, {who}, and thank you for the follow!','Thank you for following, {who}! That makes me really happy!','{who} just followed! I am doing a little dance. Thank you!')).replace('{who}',who))
            if friends:
                self._tell(self.fun.deal('share',('Thank you for sharing the live, {who}! That helps so much!','{who} told the world about us! Thank you!','Thank you for the share, {who}! Tell them I am nice!')).replace('{who}',listed(friends)))
        if self.promoted and now-self.titled>=TITLES and calm:
            self.titled = now
            key,(name,title) = next(iter(self.promoted.items()))
            del self.promoted[key]
            tiktok_screen.card(kind='title',name=name,text=title)
            self._tell(self.fun.deal('title',('Attention, everybody! {name} is so active here that I have to do this. From today on you are: {title}!','A small ceremony, please! {name}, I hereby make you {title}! Wear it with pride!','{name}, kneel down! No, sit, that is more comfortable. You are now {title}!','I have news! {name} just earned a title: {title}! Well deserved!')).replace('{name}',name).replace('{title}',title),20)

def given_since(at):
    """[(name, what they gave)] since this moment, the biggest first. From the list, never from what she said."""
    people = ROOM.people if ROOM and not ROOM.test else None
    if not people:
        return []
    out = []
    for r in people.rows.values():
        mine,worth = {},0
        for g in r['gifts']:
            if g['t']>=at:
                mine[g['g']] = mine.get(g['g'],0)+g['n']
                worth += max(1,g['c'])*g['n']
        if mine:
            out.append((worth,r['name'],' and '.join(tiktok_people.many(g,n) for g,n in list(mine.items())[:2])))
    return [(name,what) for _,name,what in sorted(out,reverse=True)]

def wish(name):
    """A switch of Robin. Everything of TikTok is on until Robin says something else."""
    import activity
    return bool(activity.preferences().get(name,True))
def titles_on():
    return wish('tiktok_titles')

# ---- what the co-host loop reads instead of the Twitch chat ----

def _old_gifts():
    name = tiktok_feed.handle()
    return tiktok_feed.folder()/'memory'/f'{name}.json' if name else None

async def _ticks(room):
    saved = time.monotonic()
    while True:
        await asyncio.sleep(.5)
        try:
            room.tick()
            if time.monotonic()-saved>30:
                saved = time.monotonic()
                await asyncio.to_thread(room.people.save)
                await asyncio.to_thread(room.seen.save)
        except Exception as exc:
            stage.problem('tiktok',exc)

async def _live(channel,heard,ended,log):
    """In place of twitch_chat.read, for a real live."""
    global ROOM,FEED,STATE
    people = await asyncio.to_thread(tiktok_people.People,FILE)
    if not people.rows and await asyncio.to_thread(people.adopt,_old_gifts()):
        await asyncio.to_thread(people.save)
    kept = await asyncio.to_thread(tiktok_fun.load,SETTINGS)
    if time.time()-kept['at']>3*3600:            # after a short break it is still the same live
        kept['live'] += 1
    kept['at'] = time.time()
    _write_settings(kept)
    people.live = kept['live']
    ROOM = room = Room(people,heard,settings=kept)
    started,over = time.time(),[]
    def take(packet):
        if room.take(packet)=='end':
            over.append(True)
    def told():
        global STATE
        if FEED and FEED.state=='live' and STATE!='live':
            room.seen.connected()
        STATE = FEED.state if FEED and FEED.state!='off' else STATE
        log(f'TIKTOK {STATE} {FEED.source if FEED else ""} {FEED.note if FEED else ""}'.strip())
        _keep(page())
    FEED = feed = tiktok_feed.Feed(take,told,lambda:ended() or bool(over))
    tiktok_screen.show(True)
    room.fun.set_goal('followers',0,False)
    tiktok_screen.put(legend=room.fun.legend())
    ticks,pages = asyncio.ensure_future(_ticks(room)),asyncio.ensure_future(_pages())
    try:
        def retry(reason, delay):
            live_care.health.issue(reason)
            feed.say('waiting',feed.source,f'{reason}. Retrying in {delay}s.')
        await live_care.supervise(feed.run,lambda:ended() or bool(over),retry)
        if over:
            import experience
            experience.because('ended')          # TikTok said it. A broken line is no end
        if over and not ended():
            _keep(_over())
    finally:
        for job in (ticks,pages):
            job.cancel()
        tiktok_screen.show(False)
        STATE = 'ended' if over else 'disconnected'
        FEED = None
        if ROOM is room:
            ROOM = None
        try:
            people.save()
            room.seen.save()
            kept['at'] = time.time()
            _write_settings(kept)
            _recap(room,started)
        except OSError as exc:
            stage.problem('tiktok people',exc)
        _keep(page())

def _write_settings(kept):
    try:
        tiktok_people.atomic(SETTINGS,json.dumps(kept,ensure_ascii=False,indent=1))
    except OSError as exc:
        stage.problem('tiktok settings',exc)
LAST = ''                        # the recap of the last live, for the window
def _recap(room,started):
    """Written down for Robin on this PC. Never spoken, and no message of a viewer is in it."""
    global LAST
    if not any(room.counts[k] for k in ('comments','gifts','follows')):
        return ''
    text = room.fun.recap(room.counts,room.people.given(),room.named,started,time.time())
    path = RECAPS/time.strftime('%Y-%m-%d %H%M.md',time.localtime(started))
    tiktok_people.atomic(path,text)
    LAST = text
    return text

async def _over():
    """TikTok says that the live is over. Nobody hears a goodbye any more, so she just stops."""
    await asyncio.sleep(0)
    if stage.showing()=='tiktok':
        await stage.drop_show()
        await _say('The TikTok live is over, so my show ended too.')

async def _say(text):
    """For Robin on the page. Never spoken."""
    sess = stage.session()
    if sess and hasattr(sess,'emit'):
        try:
            await sess.emit('log',text)
        except Exception:
            pass

def panel():
    room,feed = ROOM,FEED
    on = stage.showing()=='tiktok'
    counts = dict(room.counts) if room and not room.test else dict(comments=0,gifts=0,follows=0,shares=0,subs=0,joins=0)
    note = feed.note if feed else ''
    if on and room and not room.test:
        pending = len(getattr(_body(),'_CHAT_BUFFER',()))
        status = live_care.health.describe(getattr(_body(),'_CHAT_MUTED',False),pending)
        if feed and feed.last_packet is not None:
            age = int(time.monotonic() - feed.last_packet)
            status += ' | Feed ' + ('recent' if age<15 else f'{age//5*5}s ago')
        note = ' | '.join(filter(None,(status,note)))
    return dict(state=STATE,on=on,connected=bool(feed and feed.state=='live'),source=feed.source if feed else '',note=note,last=room.last or 'none yet' if room and not room.test else 'none yet',
        viewers=room.viewers if room and not room.test else 0,chat=not getattr(_body(),'_CHAT_MUTED',False),titles=titles_on(),testing=bool(room and room.test),auto=wish('tiktok_auto'),games=wish('tiktok_games'),game=bool(room and room.fun.game),recap=LAST[:6000],
        portrait=tiktok_screen.studio_link() if tiktok_screen.port else '',simulator=tiktok_screen.link('simulator') if tiktok_screen.port else '',**counts)
async def page():
    sess = stage.session()
    if sess and hasattr(sess,'emit'):
        try:
            await sess.emit('tiktok',panel())
        except Exception:
            pass
async def _pages():
    old = None
    while True:
        await asyncio.sleep(1)
        if (new := panel())!=old:
            old = new
            await page()

# ---- Robin's commands ----

def _figure():
    import socket
    try:
        with socket.create_connection(('127.0.0.1',8001),timeout=.3):
            return ''
    except OSError:
        return ' VTube Studio is not open, so my figure is not there yet.'

@jarvis_tool('connect_tiktok','Start Maya on the TikTok live: she reads the chat, answers, and thanks for gifts. This never starts a live.',schema(),'low')
async def connect_tiktok():
    global STATE,_loop,LEFT
    _loop,LEFT = asyncio.get_running_loop(),False
    if stage.showing()=='tiktok':
        await page()
        return 'I am on your TikTok already.'
    if practice.now:
        return 'A test or a practice is running. Stop that first.'
    if not engine.three():
        return 'That needs Maya 3. Say: switch to Maya 3. Then ask me again.'
    if why := stage.claim('tiktok'):
        return why
    try:
        STATE = 'connecting'
        live_care.health.reset()
        _body()._begin_cohost('tiktok',read=_live,show='tiktok')
    except BaseException:
        STATE = 'disconnected'
        stage.release('tiktok')
        raise
    tiktok_screen.open_()
    return 'I am coming to your TikTok. I read the chat and thank for gifts as soon as the live is there. You start and end the live yourself.'+await asyncio.to_thread(_figure)

@jarvis_tool('disconnect_tiktok','End the show of Maya on TikTok. The live itself goes on.',schema(),'low')
async def disconnect_tiktok():
    global LEFT
    LEFT = True                          # Robin sent her away, so she does not come back to this live by herself
    if stage.showing()!='tiktok':
        return 'I am not on TikTok right now.'
    _body()._hush_cohost()
    await stage.close_show(12)
    return 'I am off your TikTok. The live itself goes on until you end it.'

@jarvis_tool('reconnect_tiktok','Connect again to the events of the TikTok live.',schema(),'low')
async def reconnect_tiktok():
    if stage.showing()=='tiktok':
        await stage.drop_show()
    return await connect_tiktok()

@jarvis_tool('tiktok_status','Say whether Maya is on the TikTok live and what came in.',schema(),'low')
async def tiktok_status():
    await page()
    now = panel()
    if not now['on']:
        return 'I am not on TikTok. Say: connect TikTok.'
    status = live_care.health.describe(not now['chat'],len(_body()._CHAT_BUFFER))
    if not now['connected']:
        return 'I am still looking for your live. '+status
    return f"I am on your TikTok, through {'TikFinity' if now['source']=='TikFinity' else 'the direct way'}. So far {now['comments']} comments, {now['gifts']} gifts and {now['follows']} new followers. {status}"

@jarvis_tool('pause_tiktok','Maya stays connected to TikTok but says nothing, until she is resumed. Gifts are still counted.',schema(),'low')
async def pause_tiktok():
    _body()._CHAT_MUTED = True
    await page()
    return 'I am quiet on TikTok now. Say: resume TikTok.'
@jarvis_tool('resume_tiktok','Maya talks on TikTok again.',schema(),'low')
async def resume_tiktok():
    _body()._CHAT_MUTED = False
    await page()
    return 'I am back.' if stage.showing()=='tiktok' else await connect_tiktok()

@jarvis_tool('mute_tiktok_viewer','Ignore one TikTok viewer until the live ends.',schema(name=dict(type='string',maxLength=40)),'low')
async def mute_tiktok_viewer(name=''):
    who = str(name).strip().lstrip('@').casefold()
    if not ROOM or len(who)<2:
        return 'Tell me the name, while I am on TikTok.'
    ROOM.muted.add(who)
    _body()._CHAT_BUFFER.gone(name)
    return 'Done. I ignore them until the live ends.'

@jarvis_tool('tiktok_title','Robin gives a viewer a title, or takes it away.',schema(name=dict(type='string',maxLength=40),title=dict(type='string',maxLength=30)),'low')
async def tiktok_title(name='',title=''):
    people = ROOM.people if ROOM else await asyncio.to_thread(tiktok_people.People,FILE)
    row = people.find(name.lstrip('@'))
    if not row:
        return 'I do not know anybody with that name from TikTok.'
    title = ' '.join(re.sub(r"[^\w '&-]",' ',title).split())[:30]
    if title and (stage.bad(title) or discreet.by_words(title)):
        return 'Not that title. Choose another one.'
    row['own'] = title
    people.dirty = True
    await asyncio.to_thread(people.save)
    who = stage.name(row['name'])
    if title and stage.showing() in ('tiktok','practice'):
        tiktok_screen.card(kind='title',name=who,text=title)
    return f'{who} is {title} now.' if title else f'{who} has no title from you any more.'

@jarvis_tool('tiktok_titles','Whether active viewers on TikTok get titles by themselves.',schema(on=choice('yes','no')),'low')
async def tiktok_titles(on='yes'):
    import activity
    activity.save('tiktok_titles',on=='yes')
    if ROOM and on!='yes':
        ROOM.promoted.clear()
    await page()
    return 'Active viewers get titles.' if on=='yes' else 'No new titles.'

@jarvis_tool('tiktok_goal','A goal on the TikTok screen: followers, likes, gifts or comments in this live. 0 takes it away.',schema(kind=choice(*tiktok_fun.GOALS),target=dict(type='integer',minimum=0,maximum=10000000)),'low')
async def tiktok_goal(kind='followers',target=0):
    if not ROOM:
        return 'That works when I am on TikTok.'
    if not target:
        ROOM.fun.no_goal()
        return 'The goal is off the screen.'
    return f'The goal is {target:,} {kind}.' if ROOM.fun.set_goal(kind,target) else 'We have that already. Give me a bigger number.'

@jarvis_tool('tiktok_game','A round with chat on TikTok: battle, quiz, word or boss.',schema(kind=choice('battle','quiz','word','boss','any','stop'),a=dict(type='string',maxLength=24),b=dict(type='string',maxLength=24)),'low')
async def tiktok_game(kind='any',a='',b=''):
    if not ROOM:
        return 'That works when I am on TikTok.'
    fun = ROOM.fun
    if kind=='stop':
        if not fun.game:
            return 'No game is running.'
        fun.stop()
        return 'The game is over.'
    sides = ()
    if a and b:
        sides = tuple(' '.join(re.sub(r"[^\w &'-]",' ',s).split())[:24] for s in (a,b))
        if not all(sides) or any(stage.bad(s) or stage.hints(s) or discreet.by_words(s) for s in sides):
            return 'Not that battle. Choose two other things.'
    if fun.game:
        return 'A game is running already. Say: stop the game.'
    if conversation.rounds and conversation.rounds.running():
        conversation.rounds.stop()
    fun.start(fun.deal('round',('battle','quiz','word','boss')) if kind=='any' else kind,sides)
    return ''

@jarvis_tool('tiktok_top','Show who gave the most in this live.',schema(),'low')
async def tiktok_top():
    return '' if ROOM and ROOM.fun.top(ROOM.people.top(3)) else 'Nobody gave anything yet in this live.' if ROOM else 'That works when I am on TikTok.'

@jarvis_tool('tiktok_action','What a certain gift makes Maya do.',schema(gift=dict(type='string',maxLength=38),action=choice(*tiktok_fun.ACTIONS,'nothing')),'low')
async def tiktok_action(gift='',action='joke'):
    gift = tiktok_feed.label(gift).lower()
    if not gift:
        return 'Tell me the name of the gift.'
    kept = ROOM.fun.settings if ROOM and not ROOM.test else await asyncio.to_thread(tiktok_fun.load,SETTINGS)
    if action=='nothing':
        kept['actions'].pop(gift,None)
    else:
        kept['actions'][gift] = action
    await asyncio.to_thread(_write_settings,kept)
    if ROOM:
        ROOM.fun.settings['actions'] = dict(kept['actions'])
        tiktok_screen.put(legend=ROOM.fun.legend())
    return f'A {gift.title()} does nothing special any more.' if action=='nothing' else f'For a {gift.title()} I do this now: {dict(joke="a joke",sing="a little song",roast="I tease you",compliment="a compliment")[action]}.'

@jarvis_tool('tiktok_switch','Whether Maya connects to TikTok by herself when Robin goes live, and whether she begins games by herself.',schema(what=choice('auto','games'),on=choice('yes','no')),'low')
async def tiktok_switch(what='auto',on='yes'):
    import activity
    activity.save('tiktok_'+what,on=='yes')
    await page()
    return dict(auto=('I come by myself when you go live.','I wait until you say connect TikTok.'),games=('I start games by myself when chat is awake.','No games by myself any more.'))[what][on!='yes']

@jarvis_tool('tiktok_recap','What happened in the last TikTok live, on the page.',schema(),'low')
async def tiktok_recap():
    global LAST
    if not LAST and RECAPS.is_dir():
        files = sorted(RECAPS.glob('*.md'))
        LAST = files[-1].read_text('utf-8') if files else ''
    await page()
    return 'The recap stands on my page Stream.' if LAST else 'There is no recap yet.'

@jarvis_tool('tiktok_text','Show a short text on the TikTok screen, or take it away.',schema(text=dict(type='string',maxLength=80)),'low')
async def tiktok_text(text=''):
    text = ' '.join(str(text).split())[:80]
    if text and (stage.bad(text) or stage.hints(text) or discreet.by_words(text)):
        return 'I do not put that on the screen.'
    tiktok_screen.text(text)
    return 'It is on the TikTok screen.' if text else 'The text is off the screen.'

@jarvis_tool('tiktok_simulator','Open the page with pretend TikTok viewers for a test.',schema(),'low')
async def tiktok_simulator():
    global _loop
    _loop = asyncio.get_running_loop()
    if not tiktok_screen.open_():
        return 'The page could not start.'
    webbrowser.open(tiktok_screen.link('simulator'))
    return 'The simulator is open. Nothing of it goes online.'

@jarvis_tool('tiktok_portrait','Open the page that TikTok LIVE Studio shows, to look at it.',schema(),'low')
async def tiktok_portrait():
    if not tiktok_screen.open_():
        return 'The page could not start.'
    webbrowser.open(tiktok_screen.link('portrait')+'?look=1')
    await page()
    return 'The screen for the phones is open. Its link is on my page Stream.'

# ---- by herself when the live begins ----

LEFT = False                     # Robin sent her away from this live
_scout = None
def _studio():
    """Is TikTok LIVE Studio open? Only then the direct way is asked, and not all day long."""
    import psutil
    return any('live studio' in (p.info.get('name') or '').lower() for p in psutil.process_iter(['name']))

async def scout():
    """Looks for the live in the background while nothing else runs. The first real sign of it, and she comes."""
    global LEFT
    while True:
        await asyncio.sleep(15)
        try:
            near = await asyncio.to_thread(tiktok_feed.open_port) or await asyncio.to_thread(_studio)
            if not near:
                LEFT = False                     # everything is closed, so the next live is another one
                continue
            if LEFT or not wish('tiktok_auto') or stage.showing() or practice.now or stage.hushed() or not stage.session() or not engine.three():
                continue
            found,until = [],time.monotonic()+100
            def take(packet):
                if (got := tiktok_feed.read(packet)) and got['kind']!='end':
                    found.append(True)
            feed = tiktok_feed.Feed(take,lambda:None,lambda:bool(found) or time.monotonic()>until or LEFT or bool(stage.showing()))
            await feed.run()
            if found and not LEFT and not stage.showing() and not practice.now and not stage.hushed():
                told = await connect_tiktok()
                await _say('You are live on TikTok, so I came. Say: TikTok auto off, if you do not want that.' if stage.showing()=='tiktok' else told)
            else:
                await asyncio.sleep(45)
        except Exception as exc:
            stage.problem('tiktok scout',exc)
            await asyncio.sleep(60)
def watch():
    """From main.py, when the window is there."""
    global _scout
    if _scout is None or _scout.done():
        _scout = asyncio.ensure_future(scout())

# ---- the simulator ----

_packets = None                  # asyncio.Queue of the test that runs
_pretend = tiktok_people.People()        # the viewers of the tests, in memory only
async def _test(channel,heard,ended,log):
    """In place of twitch_chat.read, for a test: the same packets that TikFinity sends, only that nobody is behind them."""
    global ROOM
    _pretend.live = _pretend.live or 1
    ROOM = room = Room(_pretend,heard,test=True,settings=dict(await asyncio.to_thread(tiktok_fun.load,SETTINGS)))
    tiktok_screen.show(True,test=True)
    room.fun.set_goal('followers',5,False)
    tiktok_screen.put(legend=room.fun.legend())
    ticks = asyncio.ensure_future(_ticks(room))
    try:
        while not ended():
            try:
                packet = await asyncio.wait_for(_packets.get(),.5)
            except asyncio.TimeoutError:
                continue
            what = room.take(packet)
            if what and what not in ('chat','gift','viewers','likes'):
                tiktok_screen.log('note',what)
    finally:
        ticks.cancel()
        tiktok_screen.show(False)
        ROOM = None
        tiktok_screen.log('note','The test is over.')
        _keep(page())

async def _start_test():
    global _packets
    if stage.showing()=='tiktok':
        return 'I am on your real TikTok right now, so I do not test.'
    if practice.now and ROOM and ROOM.test:
        return ''
    if practice.now:
        return 'A practice is running. Stop that first.'
    if not engine.three():
        return 'That needs Maya 3. Say to her: switch to Maya 3.'
    if what := stage.find('maya_practice')._obs():
        return f'OBS is {"streaming" if what=="live" else "recording"} right now, so nothing is tested.'
    if why := stage.claim('practice'):
        return why
    _packets = asyncio.Queue(maxsize=500)
    try:
        practice.begin(viewers=True)
        _body()._begin_cohost('practice',read=_test,show='practice')
    except BaseException:
        practice.end()
        stage.release('practice')
        raise
    _keep(stage.find('maya_practice')._guard(practice.now))         # a real stream begins: the test is over at that moment
    for _ in range(100):                     # until the viewers can come
        if ROOM and ROOM.test:
            break
        await asyncio.sleep(.05)
    tiktok_screen.log('note','The test runs. Nobody is real, nothing is kept and nothing goes online.')
    await page()
    return ''

async def _simulator(what):
    do = what.get('do')
    if do=='start':
        why = await _start_test()
        return dict(error=why) if why else dict(ok=True)
    if do=='stop':
        if practice.now and ROOM and ROOM.test:
            practice.now.why = 'asked'
            _body()._hush_cohost()
            stage.leaving('practice')
        return dict(ok=True)
    if not (practice.now and ROOM and ROOM.test and _packets):
        return dict(error='Press Start first.')
    if do=='send' and isinstance(what.get('packet'),dict):
        if _packets.full():
            return dict(error='Too many at once.')
        _packets.put_nowait(what['packet'])
        return dict(ok=True)
    if do=='game' and what.get('kind') in ('battle','quiz','word','boss','stop'):
        said = await tiktok_game(what['kind'])
        return dict(error=said) if said and what['kind']!='stop' else dict(ok=True)
    if do=='top':
        said = await tiktok_top()
        return dict(error=said) if said else dict(ok=True)
    if do=='away':
        import hosting
        hosting.end() if hosting.away() else hosting.begin('away',0)
        return dict(ok=True)
    if do=='recap':
        return dict(ok=True,text=ROOM.fun.recap(ROOM.counts,ROOM.people.given(),ROOM.named,time.time()-(time.monotonic()-ROOM.fun.began),time.time()))
    if do=='jump':
        _pretend.jump(3*tiktok_people.DAY)
        ROOM.old.clear()
        ROOM.noticed.clear()
        tiktok_screen.log('note','Three days went by. Everybody who comes now was here before.')
        return dict(ok=True)
    if do=='reset':
        _pretend.__init__()
        ROOM.old.clear()
        tiktok_screen.log('note','The pretend viewers are strangers again.')
        return dict(ok=True)
    return dict(error='I do not know that.')

def _ask(what):
    """From the thread of the page into the loop of the program."""
    import window
    loop = _loop or window._loop
    if not loop or loop.is_closed() or not stage.session():
        return dict(error='Open the window of Maya first.')
    return asyncio.run_coroutine_threadsafe(_simulator(what),loop).result(20)
tiktok_screen.ask = _ask

# ---- the words ----

COMMANDS = {
    'connect tiktok':'connect_tiktok','start tiktok':'connect_tiktok','start tiktok chat':'connect_tiktok','read tiktok chat':'connect_tiktok','go on tiktok':'connect_tiktok','start tiktok live':'connect_tiktok','start co-host on tiktok':'connect_tiktok','start cohost on tiktok':'connect_tiktok',
    'disconnect tiktok':'disconnect_tiktok','stop tiktok':'disconnect_tiktok','stop tiktok chat':'disconnect_tiktok','end tiktok':'disconnect_tiktok','reconnect tiktok':'reconnect_tiktok',
    'tiktok status':'tiktok_status','tiktok chat status':'tiktok_status','pause tiktok':'pause_tiktok','tiktok chat off':'pause_tiktok','resume tiktok':'resume_tiktok','tiktok chat on':'resume_tiktok',
    'test tiktok':'tiktok_simulator','test tiktok chat':'tiktok_simulator','tiktok simulator':'tiktok_simulator','open tiktok simulator':'tiktok_simulator','open the tiktok simulator':'tiktok_simulator','rehearse tiktok gifts':'tiktok_simulator',
    'tiktok screen':'tiktok_portrait','open tiktok screen':'tiktok_portrait','show tiktok screen':'tiktok_portrait','open the tiktok screen':'tiktok_portrait','tiktok captions':'tiktok_portrait','tiktok recap':'tiktok_recap','show top gifters':'tiktok_top','show the top gifters':'tiktok_top','show tiktok top gifters':'tiktok_top'}
MUTE = re.compile(r"(?:mute|ignore|block) (?:the )?tiktok (?:viewer|user) @?(?P<name>[\w. -]{2,32})",re.I)
TITLE = re.compile(r"give (?:the )?(?:tiktok (?:viewer|user) )?@?(?!(?:me|us|it|this|that|my|them|him|her|yourself)\b)(?P<name>[\w. -]{2,32}?) (?:the|a) title (?:of )?(?P<title>[\w '&-]{2,30})",re.I)
UNTITLE = re.compile(r"(?:take|remove) (?:the )?title (?:away )?(?:from|of) @?(?P<name>[\w. -]{2,32})",re.I)
TITLES_ = re.compile(r"(?:turn |switch )?(?:the )?tiktok titles (?P<state>on|off)",re.I)
GOAL = re.compile(r"(?:set (?:a |the |our )?)?(?:tiktok )?goal (?:of |is |to )?(?P<n>\d[\d,. ]{0,9}) (?:new )?(?P<kind>followers|likes|gifts|comments)|(?:set (?:a |the |our )?)?(?:tiktok )?(?P<kind2>follower|like|gift|comment)s? goal (?:of |is |to )?(?P<n2>\d[\d,. ]{0,9})",re.I)
NO_GOAL = re.compile(r"(?:remove|clear|stop|hide) (?:the |our )?(?:tiktok )?goal",re.I)
BATTLE = re.compile(r"(?:start |do |make )?(?:a |the )?(?:chat |tiktok )?battle(?:[: ]+(?:between )?(?P<a>[\w &'-]{2,24}?) (?:vs\.?|versus|against|or|and) (?P<b>[\w &'-]{2,24}))?",re.I)
GAME = re.compile(r"start (?:a |the )?(?:tiktok )?(?P<kind>quiz|word game|boss(?: fight)?|game)(?: (?:on tiktok|with chat))?|tiktok (?P<kind2>quiz|word game|boss(?: fight)?|game)",re.I)
NO_GAME = re.compile(r"(?:stop|end|cancel) (?:the |this )?(?:tiktok )?(?:game|battle|quiz|boss(?: fight)?)",re.I)
ACTION = re.compile(r"(?:when|if) (?:someone|somebody|a viewer|they) (?:gives?|sends?) (?:you |me )?(?:a |an )?(?P<gift>[\w '&-]{2,30}?),? (?:then )?(?P<do>(?:tell|do|make) a joke|joke|sing(?: a song)?|(?:roast|tease) me|(?:give|make) (?:them )?a compliment|do nothing(?: special)?)",re.I)
SWITCH = re.compile(r"(?:turn |switch )?(?:the )?tiktok (?P<what>auto(?:matic)?(?: connect)?|games) (?P<state>on|off)",re.I)
TEXT = re.compile(r"(?:put|show|write) [\"“]?(?P<text>.{2,80}?)[\"”]? on (?:the |my )?tiktok(?: screen| live)?",re.I)
UNTEXT = re.compile(r"(?:clear|empty) (?:the |my )?tiktok screen|(?:take|remove) the text (?:off|from) (?:the |my )?tiktok(?: screen| live)?",re.I)

def parse(text):
    """(tool, arguments), else None. Only Robin's own sentences come here, and the whole sentence has to ask for it."""
    want = ' '.join(str(text or '').split()).strip(' .!?')
    want = re.sub(r'^(?:(?:hey|ok|okay|maya|please)[, ]+)+','',want,flags=re.I)
    want = re.sub(r'\btik tok\b','tiktok',want,flags=re.I)
    want = re.sub(r'[, ]+(?:please|maya|now)$','',want,flags=re.I)
    if name := COMMANDS.get(want.lower()):
        return name,{}
    if m := MUTE.fullmatch(want):
        return 'mute_tiktok_viewer',dict(name=m['name'].strip())
    if m := UNTITLE.fullmatch(want):
        return 'tiktok_title',dict(name=m['name'].strip(),title='')
    if m := TITLE.fullmatch(want):
        return 'tiktok_title',dict(name=m['name'].strip(),title=m['title'].strip())
    if m := TITLES_.fullmatch(want):
        return 'tiktok_titles',dict(on='yes' if m['state'].lower()=='on' else 'no')
    if m := GOAL.fullmatch(want):
        return 'tiktok_goal',dict(kind=(m['kind'] or m['kind2']+'s').lower(),target=int(re.sub(r'\D','',m['n'] or m['n2'])))
    if NO_GOAL.fullmatch(want):
        return 'tiktok_goal',dict(target=0)
    if m := SWITCH.fullmatch(want):
        return 'tiktok_switch',dict(what='games' if m['what'].lower()=='games' else 'auto',on='yes' if m['state'].lower()=='on' else 'no')
    if m := ACTION.fullmatch(want):
        do = m['do'].lower()
        return 'tiktok_action',dict(gift=m['gift'].strip(),action='joke' if 'joke' in do else 'sing' if 'sing' in do else 'compliment' if 'compliment' in do else 'nothing' if 'nothing' in do else 'roast')
    if ROOM:                             # these words belong to her rounds on Twitch when she is not on TikTok
        if NO_GAME.fullmatch(want) and ROOM.fun.game:
            return 'tiktok_game',dict(kind='stop')
        if m := BATTLE.fullmatch(want):
            return 'tiktok_game',dict(kind='battle',a=(m['a'] or '').strip(),b=(m['b'] or '').strip())
        if m := GAME.fullmatch(want):
            kind = (m['kind'] or m['kind2']).lower().split()[0]
            return 'tiktok_game',dict(kind='any' if kind=='game' else kind)
    if UNTEXT.fullmatch(want):
        return 'tiktok_text',dict(text='')
    if m := TEXT.fullmatch(want):
        return 'tiktok_text',dict(text=m['text'].strip())
    return None

def forget(user,uid=''):
    """"!forgetme", from viewers.py: also out of the list of TikTok. How many rows went."""
    people = ROOM.people if ROOM else tiktok_people.People(FILE)
    gone = people.forget(user,uid)
    if gone:
        people.save()
    return gone

NAMES = ('connect_tiktok','disconnect_tiktok','reconnect_tiktok','tiktok_status','pause_tiktok','resume_tiktok','mute_tiktok_viewer','tiktok_title','tiktok_titles','tiktok_text','tiktok_simulator','tiktok_portrait','tiktok_goal','tiktok_game','tiktok_top','tiktok_action','tiktok_switch','tiktok_recap')
armory.INSIDE |= set(NAMES)
team.HIDDEN += NAMES             # only Robin's own sentence, never a model and never a viewer

# In the real program the pages are there from the start, so the link in LIVE Studio always has an answer
if (sys.argv[0] or '').replace('\\','/').endswith('python/main.py'):
    tiktok_screen.open_()
