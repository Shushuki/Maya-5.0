import asyncio
import re
import time
import tiktok
import tiktok_bookmarks as bookmarks
import tiktok_chat as chat
import visual
from config import title
from registry import jarvis_tool,schema

def clipboard():
    try:
        import pyperclip
        return pyperclip.paste()[:4000]
    except Exception:
        return ''

def profile(text):
    """The user name in a TikTok address, else None. Anything else in the clipboard is not looked at any further."""
    m = re.search(r'https?://(?:www\.|m\.)?tiktok\.com/@([\w.]{2,24})',text or '',re.I)
    return m[1].lower() if m else None

def in_front():
    """The user name in the title of a browser window that shows TikTok, such as "Alex (@alex) | TikTok". '' when there is none, or more than one."""
    try:
        import eyes
        titles = [w.title for w in eyes.windows() if w.exe in ('firefox.exe','chrome.exe','msedge.exe','brave.exe','opera.exe','vivaldi.exe')]
    except Exception:
        return ''
    found = {m[1].lower() for t in titles if re.search(r'tik ?tok',t,re.I) for m in [re.search(r'\(@([\w.]{2,24})\)',t)] if m}
    return found.pop() if len(found)==1 else ''

async def dock():
    """The saved creators on the page."""
    emit = visual.out.get()
    if emit:
        now = tiktok.current
        await emit('tiktok_creators',dict(creators=bookmarks.listing(now['user'] if now else ''),playing=now['user'] if now else ''))

@jarvis_tool('tiktok_stream','Open the TikTok live of a user on the page, by user name or saved nickname. Without user it uses the TikTok link that the user copied.',schema(user=dict(type='string',minLength=2,maxLength=300)))
async def tiktok_stream(user=''):
    if user and not bookmarks.find(user,close=False) and tiktok.POINT.fullmatch(user.strip()):
        user = ''                            # "this in" is not a name
    url = tiktok.link(user)
    if not user:
        text = await asyncio.to_thread(clipboard)
        name = profile(text) or (re.fullmatch(r'\s*@([\w.]{2,24})\s*',text) or ['',''])[1].lower()
        url = tiktok.link(text) or (f'https://www.tiktok.com/@{name}/live' if name else '')
        if not url:
            name = await asyncio.to_thread(in_front)
            url = f'https://www.tiktok.com/@{name}/live' if name else ''
    if not url and not user:
        return 'I do not see which one you mean. Copy the link of the live, and say: open this TikTok live. Or say the name.'
    known = None if url else bookmarks.find(user)
    names = [url] if url else [bookmarks.load()[known][1:]] if known else tiktok.users(user)
    live,offline = None,[]
    for who in names:
        try:
            live = await tiktok.resolve(who)
            break
        except tiktok.Missing:
            continue
        except tiktok.Offline:
            offline.append(who)              # perhaps another spelling is the right one
        except tiktok.Problem as exc:
            tiktok.doubt = url or user,time.time()
            return str(exc)
    tiktok.doubt = None if live else (url or user,time.time())
    if not live:
        if known:
            bookmarks.seen.pop(names[0],None)
            await dock()
            return f'{known.title()} is not live at the moment, {title()}.'
        help = ' If that is the wrong account, copy the link and say: open this TikTok live. Then say: bookmark this creator.'
        if url:
            return f'That one is not live at the moment, {title()}.' if offline else 'I could not find that live on TikTok.'
        if offline:
            return f"I looked at @{' and @'.join(offline)}. {'That account is' if len(offline)==1 else 'Those accounts are'} not live at the moment, {title()}."+help
        return 'I could not find that name on TikTok. User names are hard to hear.'+help.replace('If that is the wrong account, copy','Copy') if names else 'That is not a name on TikTok.'
    tiktok.start(live)
    if not await visual.play(live):
        tiktok.stop()
        return 'The live can only play on the page at the PC.'
    chat.start(live,visual.out.get(),lambda:tiktok.current is live)
    await dock()
    return f"{known.title() if known else live['creator']} is live."

@jarvis_tool('tiktok_bookmark','Save a TikTok creator with an easy name. Without user: the creator whose live is open, or whose TikTok link was copied.',schema(user=dict(type='string',minLength=2,maxLength=120),name=dict(type='string',minLength=1,maxLength=40)),'low')
async def tiktok_bookmark(user='',name=''):
    exact = profile(user) or (user[1:].lower() if re.fullmatch(r'@[\w.]{2,24}',user) else '')
    now = tiktok.current
    if user and not exact and now:
        # A live is open, so a spoken name is what the user wants to call this creator. It is never guessed to be an account.
        name,user = name or user,''
    if exact:
        who = exact
    elif user:
        # Heard, not read: only an account that really exists is saved.
        who = None
        for guess in tiktok.users(user):
            try:
                await tiktok.check(guess,limit=12)
            except (tiktok.Offline,tiktok.Limited):
                pass
            except tiktok.Problem:
                continue
            who = guess
            break
        name = name or user
    else:
        who = now['user'] if now else profile(await asyncio.to_thread(clipboard))
    if not who:
        return f'I found no TikTok account that sounds like {user}. Open the live from its link first, then say: bookmark this creator.' if user else 'Open a live first, or copy the TikTok link of the creator.'
    said = bookmarks.add(who,name)
    await dock()
    if user and not exact and said.startswith('Saved'):
        said += ' I only heard that name, so check that it is the right account.'
    elif said.startswith('Saved') and name:
        said += f' Now you can say: open {name}.'
    return said

@jarvis_tool('tiktok_remove_bookmark','Remove a saved TikTok creator by nickname or user name.',schema(name=dict(type='string',minLength=1,maxLength=60)),'low')
async def tiktok_remove_bookmark(name=''):
    if not name and not tiktok.current:
        return 'Which creator?'
    said = bookmarks.remove(name or tiktok.current['user'])
    await dock()
    return said

@jarvis_tool('tiktok_who_is_live','Which of the saved TikTok creators are live now.',schema())
async def tiktok_who_is_live():
    if not bookmarks.load():
        return 'You have no saved creators yet. Open a live and say: bookmark this creator.'
    try:
        live,unknown = await bookmarks.who_is_live()
    except tiktok.Problem as exc:
        return str(exc)
    await dock()
    names = [n.title() for n in live]
    said = ' and '.join([', '.join(names[:-1]),names[-1]] if len(names)>1 else names)+(' are live.' if len(names)>1 else ' is live.') if names else 'Nobody you saved is live now.'
    return said+(f' I could not check {len(unknown)} of them.' if unknown else '')

@jarvis_tool('tiktok_read_chat','What the chat of the open TikTok live is about.',schema(),'low')
async def tiktok_read_chat():
    return await chat.summary()

def parse(text: str):
    return None

