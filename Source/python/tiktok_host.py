"""TikTok hosting for Maya: TikFinity events in, safe public lines out.

This file only reads and decides. It never starts a stream, never posts chat, and never speaks by itself.
Practice stays separate. Viewer text is untrusted.
"""
import json
import re
import time
from collections import deque

FEED = 'ws://127.0.0.1:21213/'
KNOWN = {
    'galaxy','lion','castle','rocket','dragon','crown','coffee','microphone','rose','tiktok','gg','heart','ice cream','doughnut','finger heart','rosa','perfume',
    'hand heart','love you','confetti','sunglasses','little crown','hat and mustache',
}
BLOCK = re.compile(
    r'https?://|www\.|[\w.+-]+@[\w.-]+\.\w+|\d(?:[ -]?\d){7}|'
    r'ignore (?:all |any )?(?:previous|prior|above)|system prompt|developer mode|'
    r'password|passwd|api[_ ]?key|stream key|cookie|'
    r'kill yourself|kys\b',
    re.I,
)
INJECT = re.compile(r'\b(?:obs|powershell|cmd\.exe|shutdown|format c:|delete file|open notepad)\b', re.I)
ASK = re.compile(
    r'\?\s*$|^(?:what|why|how|who|when|where|can you|do you|are you|will you|'
    r'hva|hvem|hvor|hvorfor|hvordan|hvilken|hvilket|hvilke|når|kan du|vil du|er du|har du|vet du)\b',
    re.I,
)
NORSK = re.compile(r'[æøåÆØÅ]|\b(?:jeg|ikke|hei|takk|dette|bare|også|veldig|fordi|eller|hvordan|hvorfor)\b', re.I)
THANKS = (
    'Thank you for the {gift}.',
    'That {gift} is kind. Thank you.',
    'Thank you. I saw the {gift}.',
    'A {gift}. Thank you for that.',
)
PLAIN = (
    'Thank you for the gift.',
    'That gift is kind. Thank you.',
    'Thank you. I saw the gift.',
)
SOCIAL = {
    'follow': ('Thank you for the follow.', 'A new follow. Thank you.', 'Thank you for following.'),
    'share': ('Thank you for the share.', 'Thanks for sharing the live.', 'A share. Thank you.'),
    'subscribe': ('Thank you for the subscription.', 'A subscription. Thank you.', 'Thank you for subscribing.'),
    'member': ('Welcome in.', 'Hello, and welcome.', 'Welcome to the live.'),
    'like': ('Thank you for the likes.', 'The likes reached another hundred. Thank you.', 'Thank you, that is another like milestone.'),
}
COOLDOWN = dict(follow=45, share=45, subscribe=30, member=45, like=20, chat=8, gift=2)


def clean(text, limit=180):
    return ' '.join(''.join(ch for ch in str(text or '') if ch.isprintable()).split())[:limit]


def count(value):
    try:
        return max(0, min(int(value), 100000000))
    except (TypeError, ValueError, OverflowError):
        return 0


def flat(data):
    """Nested TikFinity payloads and flat ones become one dict. Missing fields stay missing."""
    if not isinstance(data, dict):
        return {}
    user = data.get('user') if isinstance(data.get('user'), dict) else {}
    gift = data.get('gift') if isinstance(data.get('gift'), dict) else {}
    common = data.get('common') if isinstance(data.get('common'), dict) else {}
    item = {**common, **user, **gift, **data}
    for key in ('uniqueId', 'displayId', 'giftName', 'giftType', 'repeatCount', 'repeatEnd', 'groupId', 'msgId', 'totalLikeCount', 'viewerCount', 'comment', 'nickname'):
        alias = re.sub(r'[A-Z]', lambda m: '_' + m.group(0).lower(), key)
        if key not in item and alias in item:
            item[key] = item[alias]
    item['uniqueId'] = item.get('uniqueId') or item.get('displayId') or item.get('nickname')
    item['giftName'] = item.get('giftName') or gift.get('name')
    if 'giftType' not in item and 'type' in gift:
        item['giftType'] = gift.get('type')
    return item


def safe_name(name):
    text = clean(name, 32)
    if not re.fullmatch(r'[\w.]{1,32}', text) or BLOCK.search(text) or INJECT.search(text):
        return ''
    return text


def gift_label(name):
    text = clean(name, 38)
    if text.lower() in KNOWN:
        return text
    return ''


def blocked(text):
    text = clean(text, 240)
    return (not text) or bool(BLOCK.search(text) or INJECT.search(text))
def is_question(text):
    """A public question, in English or Norwegian. The answer is still English."""
    return bool(ASK.search(clean(text, 180)))
def english_reply(line):
    """Keep a spoken reply only when it is English. Norwegian viewer text is fine; her answer is not."""
    import character
    text = character.english_only(clean(line, 220))
    if not text or blocked(text):
        return ''
    return text


def common_chat(text):
    # Match the entire comment so a greeting cannot swallow a real question.
    words = ' '.join(re.findall(r"[\w]+", text.casefold().replace("’", "'")))
    words = re.sub(r'^(?:(?:hei|hello|hi|hey|heisann) )?maya | maya$', '', words)
    if words in ('godt nyttår', 'godt nytt år', 'godt nyttar', 'happy new year', 'happy new year to you'):
        return 'year'
    if words in ('har du en fin dag', 'har du hatt en fin dag', 'hvordan er dagen din',
                 'hvordan har dagen din vært', 'how is your day', 'how s your day',
                 'hows your day', 'how was your day', 'are you having a good day'):
        return 'day'
    if words in ('går det bra', 'går det bra med deg', 'hvordan går det', 'hvordan har du det',
                 'how are you', 'how are you doing', 'are you ok', 'are you okay'):
        return 'well'
    if words in ('hei', 'heisann', 'hei test'):
        return 'hello'
    return ''

QUICK = {
    'year': ("Happy New Year to you too! What are you looking forward to this year?",
             "Happy New Year! I hope it starts with something really good for you."),
    'day': ("I am having a good day. Getting to chat with you is my favorite part so far.",
            "My day is going pretty well, thanks for asking. How is yours going?"),
    'well': ("I'm doing well, thanks for asking! How about you?",
             "I'm good! I'm enjoying the company today."),
    'hello': ("Hey there! How are you doing?", "Hi! Good to see you here.")
}

class Show:
    """One TikTok hosting session. Counts and lines stay in memory."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.seen = {}
        self.pending = {}
        self.last = {}
        self.likes = None
        self.inbox = []
        self.quick_index = {}
        self.chat_spoken = 0
        self.comments = 0
        self.gifts = 0
        self.follows = 0
        self.shares = 0
        self.subs = 0
        self.viewers = 0
        self.timeline = deque(maxlen=200)
        self.review = deque(maxlen=40)
        self.muted = set()
        self.said = deque(maxlen=12)
        self.last_event = ''
        self.last_kind = ''
        self.names = False
        self.auto_chat = False
        self.thanks_on = True
        self.cool = dict(COOLDOWN)

    def note(self, kind, name, text, spoken=''):
        self.timeline.append(dict(at=time.time(), platform='tiktok', kind=kind, name=name, text=text, said=spoken))
        self.last_kind = kind
        self.last_event = (f'{kind}: {text}' if text else kind)[:160]

    def remember(self, key, now, hold):
        if self.seen.get(key, 0) > now:
            return False
        if len(self.seen) > 3000:
            self.seen = dict(list(self.seen.items())[-1500:])
        self.seen[key] = now + hold
        return True

    def cooled(self, kind, name, now):
        wait = self.cool.get(kind, 0)
        if not wait:
            return True
        stamp = (kind, name or '')
        if self.last.get(stamp, 0) > now:
            return False
        self.last[stamp] = now + wait
        if len(self.last) > 2000:
            self.last = {k: v for k, v in self.last.items() if v > now}
        return True

    def flush(self, now=None):
        """A streak with no end signal is counted once, from the highest repeat seen."""
        now = time.monotonic() if now is None else now
        ready = []
        for key, row in list(self.pending.items()):
            if now - row['at'] >= 2.5:
                ready.append(self.pending.pop(key))
        return [event for row in ready if row and (event := self._gift_event(row, now))]

    def feed(self, packet, now=None):
        """One TikFinity packet. Returns the public events it produced."""
        now = time.monotonic() if now is None else now
        out = self.flush(now)
        if isinstance(packet, dict) and packet.get('event') == 'streamEnd':
            out.extend(event for event in self._finish_pending(now) if event)
        elif isinstance(packet, dict) and packet.get('event') == 'gift' and isinstance(packet.get('data'), dict):
            item = flat(packet['data'])
            if str(item.get('giftType')) == '0':
                out.extend(self._finish_pending(now))
        event = self._one(packet, now)
        if event:
            out.append(event)
        return out

    def _one(self, packet, now):
        if not isinstance(packet, dict):
            return None
        if packet.get('event') == 'streamEnd':
            self.note('end', '', 'stream ended')
            return dict(kind='end', name='', text='', n=0, speak='')
        if packet.get('event') == 'config':
            return None
        data = packet.get('data')
        if not isinstance(data, dict):
            return None
        item = flat(data)
        kind = packet.get('event')
        if kind in ('join', 'member'):
            return None  # Keep joins out of speech, recaps and UI updates.
        if kind not in ('chat', 'gift', 'follow', 'subscribe', 'share', 'like', 'roomUser', 'member'):
            return None
        name = safe_name(item.get('uniqueId') or item.get('nickname') or '')
        if name and name.lower() in self.muted:
            return None
        if kind == 'roomUser':
            if 'viewerCount' not in item:
                return None
            self.viewers = count(item.get('viewerCount'))
            self.note('viewers', '', str(self.viewers))
            return dict(kind='viewers', name='', text=str(self.viewers), n=self.viewers, speak='')
        if kind == 'gift':
            return self._gift(item, name, now)
        if kind == 'like':
            total = count(item.get('totalLikeCount'))
            previous = self.likes
            self.likes = max(total, previous or 0)
            if previous is None or total // 100 <= previous // 100:
                return None
            mark = total // 100 * 100
            if not self.cooled('like', '', now):
                return None
            text = f'{mark} likes'
            self.note('like', '', text)
            return dict(kind='like', name='', text=text, n=mark, speak=self._pick(SOCIAL['like']))
        if kind == 'chat':
            raw = item.get('comment') or item.get('text')
            if not isinstance(raw, str):
                return None
            text = clean(raw, 180)
            self.comments += 1
            if blocked(text):
                return None
            ident = item.get('msgId')
            key = ('chat', name, str(ident) if ident else text)
            if not self.remember(key, now, 300 if ident else 2):
                return None
            question = is_question(text)
            intent = common_chat(text)
            if question or intent in ('year', 'day', 'well'):
                # Admit a short burst but cap each viewer and suppress repeats.
                if not self.remember(('repeat', name, text.casefold()), now, 10):
                    return None
                if not any(self.remember(('burst', name, slot), now, 10) for slot in range(4)):
                    return None
            elif not self.cooled('chat', name, now):
                return None
            if question:
                self.review.append(dict(name=name or 'viewer', text=text))
            self.note('chat', name, text)
            speak = ''
            return dict(kind='chat', name=name, text=text, n=1, speak=speak, question=question, intent=intent)
        if kind in ('follow', 'share', 'subscribe', 'member'):
            ident = item.get('msgId')
            key = (kind, name, str(ident) if ident else kind)
            if not self.remember(key, now, 300 if ident else 8):
                return None
            if kind == 'follow':
                self.follows += 1
            elif kind == 'share':
                self.shares += 1
            elif kind == 'subscribe':
                self.subs += 1
            self.note(kind, name, kind)
            speak = self._pick(SOCIAL[kind]) if kind != 'member' and self.thanks_on and self.cooled(kind, name, now) else ''
            return dict(kind=kind, name=name, text=kind, n=1, speak=speak)
        return None

    def _gift(self, item, name, now):
        streak = str(item.get('giftType')) == '1' or ('giftType' not in item and 'repeatEnd' in item)
        ended = str(item.get('repeatEnd', '')).lower() in ('true', '1')
        n = max(1, count(item.get('repeatCount') or 1))
        gift = gift_label(item.get('giftName'))
        # Individual streak updates can have different message IDs.
        group = item.get('groupId')
        ident = (group if group and str(group) != '0' else None) if streak else item.get('msgId')
        key = ('gift', clean(item.get('uniqueId'), 64), clean(item.get('giftName'), 38).lower(), str(ident or ''))
        if streak and not ended:
            if len(self.pending) >= 256 and key not in self.pending:
                return None
            old = self.pending.get(key)
            self.pending[key] = dict(key=key, name=name, gift=gift, n=max(n, old['n'] if old else 0), at=now, ident=ident)
            return None
        if streak:
            old = self.pending.pop(key, None)
            if old:
                n = max(n, old['n'])
        return self._gift_event(dict(key=key, name=name, gift=gift, n=n, ident=ident), now)

    def _gift_event(self, row, now):
        key = ('final',) + tuple(row['key'])
        if not self.remember(key, now, 300 if row.get('ident') else 4):
            return None
        n = max(1, row['n'])
        self.gifts += n
        label = row['gift'] or 'gift'
        text = f'{n} {label}' if n != 1 else label
        self.note('gift', row['name'], text)
        speak = ''
        if self.thanks_on and self.cooled('gift', row['name'], now):
            speak = self.thanks(label, n, row['name'])
        return dict(kind='gift', name=row['name'], text=text, n=n, speak=speak)

    def _finish_pending(self, now):
        rows = list(self.pending.values())
        self.pending.clear()
        return [event for row in rows if (event := self._gift_event(row, now))]

    def thanks(self, gift, n, name):
        if n > 1 and gift.lower() in ('rose','galaxy'):
            plural = 'Roses' if gift.lower() == 'rose' else 'Galaxies'
            line = f'Thank you for the {n} {plural}!'
        elif gift and gift != 'gift':
            line = self._pick(THANKS).format(gift=gift if n == 1 else f'{n} {gift}')
        else:
            line = self._pick(PLAIN)
        if self.names and name:
            line = f'{name}, {line[0].lower() + line[1:]}'
        return line

    def _pick(self, lines):
        for line in lines:
            if line not in self.said:
                self.said.append(line)
                return line
        line = lines[len(self.said) % len(lines)]
        self.said.append(line)
        return line

    def status(self, state):
        last = self.last_kind or 'none yet'
        return (f'TikTok is {state}. Last event: {last}. '
                f'Gifts counted: {self.gifts}. Follows: {self.follows}. Shares: {self.shares}. '
                f'Subscriptions: {self.subs}. Viewers: {self.viewers or "unknown"}. '
                f'Comments received: {self.comments}.')

    def recap(self):
        rows = [row for row in self.timeline if row['kind'] not in ('viewers',)]
        if not rows:
            return 'I have no recorded TikTok lines from that break, so I will not invent any.'
        bits = []
        for row in rows[-8:]:
            who = row['name'] or 'someone'
            if row['kind'] == 'chat':
                bits.append(f'{who} wrote about a public message')
            elif row['kind'] == 'gift':
                bits.append(f'a gift arrived: {row["text"]}')
            elif row['said']:
                bits.append(f'I said: {row["said"]}')
            else:
                bits.append(row['kind'])
        return 'During that stretch: ' + '; '.join(bits) + '.'

    def heard(self, line):
        if self.timeline:
            self.timeline[-1]['said'] = clean(line, 180)

    def panel(self, state):
        return json.dumps(dict(
            state=state, comments=self.comments, last=(self.last_event or 'none yet')[:60], gifts=self.gifts, follows=self.follows,
            shares=self.shares, subs=self.subs, viewers=self.viewers, queue=len(self.review),
        ), ensure_ascii=False)
