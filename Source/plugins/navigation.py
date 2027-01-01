from registry import jarvis_tool,schema,choice,STRING
from firefox import open_tab
import asyncio
from urllib.parse import urlsplit,parse_qs
import result_link

SITES = {'gmail':'https://mail.google.com/','youtube':'https://www.youtube.com/',
         'google':'https://www.google.com/','maps':'https://maps.google.com/',
         'reddit':'https://www.reddit.com/','twitch':'https://www.twitch.tv/',
         'chatgpt':'https://chatgpt.com/','github':'https://github.com/',
         'wikipedia':'https://www.wikipedia.org/',
         'calendar':'https://calendar.google.com/'}

@jarvis_tool('open_site','Open a saved destination directly in the regular Firefox profile. No additional app launch needed.',
             schema(['site'],site=choice(*SITES)),'low')
def open_site(site):
    return open_tab(SITES[site])

@jarvis_tool('firefox_url','Open a normal HTTP(S) URL in the regular Firefox profile.',schema(['url'],url=STRING))
async def firefox_url(url):
    u=urlsplit(url)
    bridge=result_link.session.get()
    if bridge and bridge.google_ready and u.scheme=='https' and u.hostname in ('google.com','www.google.com','google.no','www.google.no') and u.path=='/search':
        query=parse_qs(u.query).get('q',[''])[0].strip()
        if 0<len(query)<=200:
            reply=await bridge.page(dict(action='google',text=query,position=0,where='any'))
            if isinstance(reply,dict) and reply.get('status')=='ok':
                return str(reply.get('detail') or 'Searching Google.')
            raise RuntimeError('The Google tab did not confirm the search.')
    return await asyncio.to_thread(open_tab,url)

def parse(text: str):
    return None

