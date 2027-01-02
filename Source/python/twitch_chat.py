"""Twitch chat as a guest: messages, subs, gift subs, raids and bits. No account, and nothing is ever written there.

read() keeps one connection for as long as the show runs. A quiet chat is normal: Twitch itself says PING about every five
minutes, so only seven silent minutes mean that the line is dead. One odd message never ends the connection.
"""
import asyncio
from collections import OrderedDict
import inspect
import random
import re
import ssl
import time
from dataclasses import dataclass,field
import viewers

HOST,PORT = 'irc.chat.twitch.tv',6697
SILENT = 420                     # seconds without a single line, also no PING
LONGEST = 60                     # seconds between two tries

FROM_CHAT = ('chat','bits','redeem','sub','gift','raid','gone','superchat','present')
_LOOKS = str.maketrans('01345@$!|7','oieasasiit')
# Letters of other alphabets that look like ours: Cyrillic, Greek, and a few that Unicode does not take apart
_ALIKE = str.maketrans(dict(zip('\u0430\u0435\u043e\u0440\u0441\u0443\u0445\u0456\u0457\u0458\u0455\u043c\u0442\u043d\u043a\u0432\u0475\u051b\u0501\u04bb\u04cf\u0433\u044f\u0438\u043f\u03b1\u03b5\u03bf\u03c1\u03b9\u03bd\u03c5\u03c4\u03ba\u03b2\u03bc\u03b7\u03b3\u03c7\u03c3\u0131\u0269\u0280\u0274\u1d0f\u1d00\u1d07\u026a\u1d0d\u028f\u0299\u0251\u00f8\u0142\u0111','aeopcyxiijsmthkbvqdhlrrnnaeopivytkbmnyxoiirnoaeimybaold')))
def poses(name):
    """A viewer who calls themselves Robin, R0bin, Maya or the streamer. Only the badge of Twitch says who the streamer is."""
    import unicodedata
    flat = ''.join(c for c in unicodedata.normalize('NFKD',str(name)) if unicodedata.category(c) not in ('Mn','Cf')).casefold().translate(_ALIKE)
    return any(re.sub(r'[^a-z]','',v) in ('robin','maya','thestreamer','streamer','owner','system') for v in (flat,flat.translate(_LOOKS)))

@dataclass
class Event:
    """Something that happened in the chat. kind: chat, bits, redeem, sub, gift, raid, or gone when a moderator removed it."""
    kind: str
    user: str
    text: str = ''
    amount: int = 0              # bits, months, gifts or raiders
    note: str = ''               # who got the gift
    first: bool = False          # the first message this person ever wrote in this channel
    owner: bool = False          # the streamer writes
    at: float = field(default_factory=time.monotonic)
    id: str = ''                 # the number that Twitch or YouTube gave this message
    uid: str = ''                # the number of the person on Twitch. The name can change, this never does
    login: str = ''              # the login name, in small letters. The shown name can look quite different
    reply: str = ''              # who this message answers, when the reply button was used
    replied: str = ''            # and what that person wrote
    emotes: bool = False         # nothing but emotes
    look: bool = False           # she said that she looks it up
    found: object = None         # what she looked up, see research.py: (question, dict(fact, source) or None)
    also: list = field(default_factory=list)     # who asked the same while this one waited, see director.Lineup
    def __post_init__(self):
        if not self.owner and self.kind in FROM_CHAT and poses(self.user):
            self.user = 'Not '+self.user             # everywhere, so nothing of theirs is ever taken for the words of the streamer

LINE = re.compile(r'^(?:@(\S+) )?(?::(\S+) )?([A-Z]+|\d{3})(?: (?!:)(\S+))?(?: (?!:)[^:]*?)?(?: :(.*))?$',re.S)
ESCAPES = {':':';','s':' ','\\':'\\','r':'','n':' '}
def tags(raw):
    out = {}
    for part in (raw or '').split(';'):
        key,_,value = part.partition('=')
        out[key] = re.sub(r'\\(.)',lambda m:ESCAPES.get(m[1],m[1]),value)
    return out

def number(text):
    return int(text) if str(text).isascii() and str(text).isdigit() else 0

def _only_emotes(raw,text):
    """Is there anything left without the emotes? raw: "25:0-4,12-16/1902:6-10", places in the text as it was sent."""
    left = list(text)
    for part in (raw or '').split('/'):
        for spot in part.partition(':')[2].split(','):
            a,_,b = spot.partition('-')
            if a.isdigit() and b.isdigit():
                for n in range(int(a),min(int(b)+1,len(left))):
                    left[n] = ' '
    return bool(raw) and not ''.join(left).strip()

_big = {}                        # who just gave many subs: the single ones that follow are part of it
def parse(line):
    """One line of Twitch as an Event, or None when it is nothing for the show."""
    m = LINE.match(line.strip('\r\n'))
    if not m:
        return None
    whole = m[5] or ''
    t,who,word,_,text = tags(m[1]),(m[2] or '').split('!')[0],m[3],m[4],' '.join((m[5] or '').split())
    user = t.get('display-name') or t.get('login') or who
    if word=='PRIVMSG':
        text = re.sub(r'^\x01ACTION |\x01$','',text).strip()
        login,uid = (t.get('login') or who).lower(),t.get('user-id','')
        viewers.seen(user,login,uid)
        bits = number(t.get('bits'))
        kind = 'bits' if bits else 'redeem' if t.get('custom-reward-id') else 'chat'
        return Event(kind,user,text,bits,first=t.get('first-msg')=='1',owner='broadcaster/' in t.get('badges',''),id=t.get('id',''),uid=uid,login=login,
            reply=t.get('reply-parent-display-name') or t.get('reply-parent-user-login',''),replied=' '.join(t.get('reply-parent-msg-body','').split())[:300],
            emotes=_only_emotes(t.get('emotes'),re.sub(r'^\x01ACTION |\x01$','',whole)))
    if word=='CLEARCHAT':        # without a name, the whole chat was cleared
        return Event('gone',viewers.shown(text) if text else '',uid=t.get('target-user-id',''),login=text.lower())
    if word=='CLEARMSG':
        return Event('gone',viewers.shown(t.get('login','')),text,id=t.get('target-msg-id',''),login=t.get('login','').lower())
    if word!='USERNOTICE':
        return None
    # who it is, as with a message: without it a name could not be blocked, forgotten or known as the streamer
    about = dict(owner='broadcaster/' in t.get('badges',''),uid=t.get('user-id',''),login=(t.get('login') or '').lower())
    what,given = t.get('msg-id',''),t.get('msg-param-recipient-display-name') or t.get('msg-param-recipient-user-name','')
    if what in ('sub','resub','giftpaidupgrade','anongiftpaidupgrade','primepaidupgrade'):
        return Event('sub',user,text,number(t.get('msg-param-cumulative-months')) or 1,id=t.get('id',''),**about)
    if what=='submysterygift':
        now = time.monotonic()
        for old in [k for k,at in _big.items() if now-at>60]:
            del _big[old]
        _big[user.lower()] = now
        return Event('gift',user,amount=number(t.get('msg-param-mass-gift-count')) or 1,id=t.get('id',''),**about)
    if what in ('subgift','anonsubgift'):
        if time.monotonic()-_big.get(user.lower(),-1e9)<30:
            return None
        return Event('gift',user,amount=1,note=given,id=t.get('id',''),**about)
    if what=='raid':
        return Event('raid',t.get('msg-param-displayName') or user,amount=number(t.get('msg-param-viewerCount')),id=t.get('id',''),**about)
    return None

wire = None                      # the connection that is open now
joined = 0.                      # when Twitch let her in, 0 while there is no line
def again():
    """Only the line is made anew. What was read already stays known, so no message is answered twice."""
    if wire is None:
        return False
    wire.close()
    return True

async def read(channel,heard,stopped=lambda:False,log=lambda text:None):
    """Give every Event to heard(event), a function or a coroutine, until stopped() or until the task is cancelled."""
    global wire,joined
    channel,wait = channel.strip().lstrip('#').lower(),2
    seen = OrderedDict()             # the same Twitch id must not be taken twice, also after a new connection
    down = False                     # Robin already heard that the chat stopped
    while not stopped():
        out = None
        try:
            log(f'Connecting to {HOST}:{PORT} for #{channel}')
            inn,out = await asyncio.wait_for(asyncio.open_connection(HOST,PORT,ssl=ssl.create_default_context()),20)
            out.write(f'CAP REQ :twitch.tv/tags twitch.tv/commands\r\nPASS SCHMOOPIIE\r\nNICK justinfan{random.randint(10000,99999)}\r\nJOIN #{channel}\r\n'.encode())
            await out.drain()
            wire = out
            while not stopped():
                raw = await asyncio.wait_for(inn.readline(),SILENT)
                if not raw:
                    log('Twitch closed the connection')
                    break
                line = raw.decode('utf-8','replace').strip('\r\n')
                if line.startswith('PING'):
                    out.write(('PONG'+line[4:]+'\r\n').encode())
                    await out.drain()
                    continue
                if ' RECONNECT' in line[:40] and not line.startswith('@'):
                    log('Twitch asks for a new connection')
                    break
                if ' 366 ' in line[:80]:
                    wait = 2
                    joined = time.time()
                    log(f'Joined #{channel}')
                    if down:
                        import show_link
                        show_link.tell('The Twitch chat is back. I only read new messages. Old answers do not all come at once.')
                        down = False
                try:
                    event = parse(line)
                    if event and event.id:
                        if event.id in seen:
                            continue
                        seen[event.id] = True
                        if len(seen)>8192:
                            seen.popitem(last=False)
                    if event:
                        done = heard(event)
                        if inspect.isawaitable(done):
                            await done
                except Exception as exc:
                    log(f'One message was skipped: {exc!r}')
        except (OSError,asyncio.TimeoutError,ValueError) as exc:
            log(f'No connection: {exc!r}')
            if not down:
                import show_link
                show_link.tell('The Twitch chat stopped. I keep trying. Viewers do not hear this.')
                down = True
        finally:
            joined = 0.
            wire = None
            if out:
                out.close()
        if not stopped():
            from Brain import show_report
            show_report.lost()
            import experience
            experience.happened('chat lost')
            await asyncio.sleep(wait)
            wait = min(LONGEST,wait*2)
