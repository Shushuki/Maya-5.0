"""What Maya 3 may do by herself on a stream, without the user: one thing, a web search. The check is made here, where the tool runs, and not where she decides.

Nothing else can be reached from here, whatever the brain or a viewer writes: a tool that is not on the list is refused, and the list is fixed in this file.
What the user asks for himself goes the usual way through agent.py and has nothing to do with this.
"""
import asyncio
import re
import time
from collections import deque
import activity
import registry

APART,MOST,SECONDS = 150,8,25    # seconds between two searches, searches in one show, seconds for one
class Refused(Exception):
    """Not allowed. The text says why, in words for the log."""

_when = deque(maxlen=MOST)
_home = deque(maxlen=30)          # at home there is no show to disturb: at most 30 in an hour, two seconds apart
def left_home(now=None):
    import stage
    now = time.monotonic() if now is None else now
    return on() and not stage.live() and (not _home or now-_home[-1]>=2) and sum(now-t<3600 for t in _home)<30

def begin():
    """A new show."""
    _when.clear()

def on():
    """The user's switch. "Stop looking things up" turns it off, and Web Search on pause in the Tool armory does too."""
    return bool(activity.preferences().get('maya_looks_up',True)) and 'web_search' not in registry.disabled

def left(now=None):
    """Is there room for another search now?"""
    now = time.monotonic() if now is None else now
    return on() and len(_when)<MOST and (not _when or now-_when[-1]>=APART)

# ---- the words of a search ----

OPERATORS = re.compile(r"[\"'<>{}\[\]|\\/@#$%^*=~`_:;]|\b(?:site|inurl|intitle|filetype|intext|cache|link|related)\s*:",re.I)
PRIVATE = re.compile(r"\b(?:address|phone|telephone|e-?mail|password|passport|social security|licen[cs]e plate|(?:real|full|last) name|where .{0,20} live[sd]?|home of|home ?town|home (?:location|street|place|city)|residence|whereabouts|salary|net worth|girlfriend|boyfriend|wife|husband|dox\w*|leak(?:ed|s)?|private|account|login|ip|"
    r"instagram|facebook|tiktok|snapchat|onlyfans|twitch|discord|linkedin|reddit)\b",re.I)
UNFIT = re.compile(r"\b(?:porn\w*|nudes?|naked|sex\w*|nsfw|hentai|kill\w*|murder\w*|suicid\w*|bombs?|explosives?|weapons?|guns?|drugs?|cocaine|meth|hack\w*|crack\w*|torrent|pirat\w*|terror\w*|shooting|war|election|president|politic\w*|religio\w*|symptoms?|disease|medic\w*|epilep\w*|seizures?|diagnos\w*|bitcoin|crypto\w*|stocks?|betting|casino)\b",re.I)
SMALL = set('a an the of in on at to for from by with and or is are was were be been do does did has have had can could will would should it its this that these those there what which who when where why how about really actually true some any very exactly please tell me known'.split())
NAMED = re.compile(r"\b(?:HD|HR|HIP|GJ|NGC|IC|M|TRAPPIST|WASP|Kepler|TOI|K2|LHS|PSR|CoRoT|HAT|SN|UGC|2MASS|Gliese|Boeing|Airbus|ISO|DIN|RFC)[ -]?[A-Z]?\d{1,6}[ -]?[a-zA-Z]?\b")      # the number of a star or a machine, and not of a person
HANDLE = re.compile(r"@\w{3,}|\b[A-Za-z0-9]+_\w+|\b\w+_\b")           # lena_plays: nothing but a user is written like that
LIVES = re.compile(r"\bwhere (?:does|did) (?!(?:the|a|an|it|this|that|most|all)\b)([\w' -]{2,40}?) (?:live|stay|come from|work)\b|\b(?:where|how old|who) is (?!(?:the|a|an|it|this|that)\b)([\w'-]{3,30}) (?:from|now|living|dating|married)\b",re.I)
CIRCLE = re.compile(r"\b(?:my|your|his|her|our|robin'?s|maya'?s) (?:\w+ ){0,2}?(?:friends?|best friend|mates?|buddy|neighbou?rs?|colleagues?|co-?workers?|boss|teachers?|students?|class ?mates?|room ?mates?|flat ?mates?|land ?lord|doctors?|ex|crush|date|partner|fianc[e\u00e9]e?|family|parents?|mothers?|fathers?|mum|mom|dad|brothers?|sisters?|cousins?|uncles?|aunts?|nephews?|nieces?|grand\w+|sons?|daughters?|kids?|child(?:ren)?|babysitter|stalker)\b",re.I)
FROM = re.compile(r"\b(?:who(?:'?s| is| was)|look up|google|search(?: for)?|find(?: out about)?|about) (?!(?:the|a|an|it|this|that|some|any)\b)([\w'-]+(?: [\w'-]+){1,2}?) from\b",re.I)          # a name and where they come from: that finds a private person
def people(text):
    """Who seems to be a person in a sentence, whether or not they are in chat now. The brain writes a name in its own way, so its words alone do not show it."""
    return {*(m[0].lstrip('@') for m in HANDLE.finditer(str(text))),*(m[1] or m[2] for m in LIVES.finditer(str(text))),*(m[1] for m in FROM.finditer(str(text)))}
def query(text,viewers_wrote=(),names=()):
    """The words as they may go out, or Refused. viewers_wrote: what was written in chat. names: the people in chat.
    She makes up the words herself. A sentence of a viewer never goes out as it was written, and no name, no number that could belong to somebody."""
    import stage
    text = ' '.join(stage.plain(text).split()).strip(' .?!,-')
    words = re.findall(r"[^\W_]+(?:[-'][^\W_]+)*",text)
    if not words:
        raise Refused('no words for a search')
    whole = [w.lower() for w in words]
    if len(words)>8 or len(text)>70:         # a brain that writes a whole question: the words that carry it are enough
        words = [w for w in words if w.lower() not in SMALL][:8]
        while len(' '.join(words))>70 and len(words)>2:
            words.pop()
        text = ' '.join(words)
    if len(words)<2 and not NAMED.search(text) and len(text)<5 or len(text)>70:
        raise Refused('the words are too few or too many')
    if OPERATORS.search(text) or not text.isascii():
        raise Refused('strange signs')
    if PRIVATE.search(text) or UNFIT.search(text) or stage.bad(text) or stage.wrong(text):
        raise Refused('not a subject for the stream')
    import discreet
    if discreet.by_words(text):          # love, health, money, grief: also as a general question it shows what somebody here talks about
        raise Refused('a personal matter')
    if re.search(r'\d{5,}|\d[\d .-]{6,}\d',NAMED.sub(' ',text)):
        raise Refused('a long number')
    low = [w.lower() for w in words]
    own = {'robin','shadow','maya','jarvis','my','your','our','me','i','you','he','she'}
    known = {p for n in names for p in [n.lower(),*re.split(r'[\W_]+',n.lower())] if len(p)>2 and p not in SMALL}
    if own&set(low) or known&set(whole) or {'robin','shadow','maya','jarvis','my','our'}&set(whole):
        raise Refused('a person of the stream')
    for wrote in viewers_wrote:
        theirs = [w.lower() for w in re.findall(r"[^\W_]+(?:[-'][^\W_]+)*",stage.plain(wrote))]
        def same(a,b): return any(a[n:n+5]==b[m:m+5] for n in range(len(a)-4) for m in range(len(b)-4))
        if same(theirs,whole) or same([w for w in theirs if w not in SMALL],[w for w in whole if w not in SMALL]):       # also when the small words were left out
            raise Refused('the words of a viewer')
    return text

# ---- the only tool ----

async def _web_search(words):
    """The first results of DuckDuckGo: [dict(title, site, text)]. A hidden browser of its own, closed again at once. It has no cookies, no logins and nothing of the user's own Firefox."""
    from urllib.parse import urlencode
    import sys
    from playwright.async_api import async_playwright
    import visual
    async with async_playwright() as driver:
        browser = await driver.firefox.launch(headless=True)
        try:
            page = await browser.new_page(accept_downloads=False)
            page.on('popup',lambda popup:asyncio.ensure_future(popup.close()))
            await page.goto('https://html.duckduckgo.com/html/?'+urlencode(dict(q=words)),wait_until='domcontentloaded',timeout=15000)
            rows = await page.evaluate(visual.LINKS)
        finally:
            await browser.close()
    feed = sys.modules.get('jarvis_plugin_web_search_feed')
    return feed.sources(rows) if feed else []

ALLOWED = {'web_search':_web_search}
async def run(name,words,viewers_wrote=(),names=(),home=False):
    """The one door. Checks everything again, also when whoever calls has checked it."""
    tool = ALLOWED.get(name)
    if tool is None:
        raise Refused(f'{str(name)[:40]} is not allowed')
    if not on():
        raise Refused('switched off')
    if not (left_home() if home else left()):
        raise Refused('too often')
    words = query(words,viewers_wrote,names)
    (_home if home else _when).append(time.monotonic())
    activity.event('ollama' if home else 'stream','Maya looks something up' if home else f'Maya looks something up ({len(_when)} of {MOST} in this show)')
    return await asyncio.wait_for(tool(words),SECONDS)
