"""Run the helper background scripts against a small Google-like page and simulated Firefox tabs."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]/'Source'/'interface/firefox-helper'
PAGE='<form onsubmit="window.sent=true;return false"><input type="hidden" name="q" value="x"><textarea name="q"></textarea><button>Google Search</button></form>'

async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        page=await b.new_page()
        await page.route('**/*',lambda r:r.fulfill(content_type='text/html',body=PAGE))
        await page.goto('https://www.google.no/')
        await page.evaluate("""()=>{
          window.reset=(tabs,front,focused=true)=>{Object.assign(window,{tabs,front,focused,log:[]})
            document.querySelector('textarea').value=''}
          window.sender={url:'http://127.0.0.1:8766/',tab:{id:1,windowId:1},frameId:0}
          window.tab=(id,url,windowId=1,active=false,lastAccessed=id)=>({id,url,windowId,active,lastAccessed,status:'complete'})
          window.listeners=[]
          const event={addListener:()=>{}}
          window.browser={browserAction:{onClicked:event,setBadgeText:async()=>{}},permissions:{contains:async o=>/google/.test(o.origins[0])},
            runtime:{onMessage:{addListener:cb=>listeners.push(cb)}},
            windows:{get:async()=>({focused})},
            tabs:{onRemoved:event,onUpdated:event,
              query:async q=>tabs.filter(t=>(!q.active||t.active)&&(q.windowId===undefined||t.windowId===q.windowId)&&(!q.lastFocusedWindow||t.id===front)),
              get:async id=>tabs.find(t=>t.id===id),
              executeScript:async(id,o)=>[eval(o.code)],
              sendMessage:async()=>({state:'ok',url:'https://hit.example/'}),
              create:async o=>log.push({create:true,...o}),
              update:async(id,o)=>log.push({id,...o})}}
        }""")
        for f in ['site-background.js','google-background.js','background.js']:
            await page.add_script_tag(path=str(ROOT/f))
        async def act(setup,action,status='ok',**kw):
            await page.evaluate('()=>{connected.clear();reset('+setup+')}')
            r=await page.evaluate('c=>listeners[0]({page:c},sender)',dict(action=action,position=0,**kw))
            assert r['status']==status,(setup,action,r)
            return await page.evaluate('log')
        hud="tab(1,'http://127.0.0.1:8766/',1,true)"
        hudback="tab(1,'http://127.0.0.1:8766/',1)"
        home="tab(5,'https://www.google.no/',1,true)"
        url='https://www.google.no/search?q=red+shoes'
        # Google in front: same tab, no new tab
        assert await act(f"[{hudback},{home}],5",'google',text='red shoes',where='any')==[dict(id=5,active=True,url=url)]
        assert await act(f"[{hudback},{home}],5",'google',text='red shoes',where='maybe')==[dict(id=5,active=True,url=url)]
        # Typed in the HUD: latest used Google tab wins, Maps and look-alikes are ignored
        many=hud+",tab(5,'https://www.google.no/'),tab(6,'https://www.google.no/search?q=old'),tab(8,'https://www.google.com/maps'),tab(9,'https://www.google.no.evil.example/')"
        assert await act(f"[{many}],1",'google',text='red shoes',where='any')==[dict(id=6,active=True,url=url)]
        # Second monitor: a visible Google tab beats a newer hidden one
        two=hud+",tab(5,'https://www.google.no/',2,true),tab(7,'https://www.google.no/')"
        assert (await act(f"[{two}],1",'google',text='red shoes',where='any'))[0]['id']==5
        # Images stay on Images, characters are encoded
        got=await act(f"[tab(5,'https://www.google.no/search?q=a&udm=2',1,true)],5",'google',text='C++ & blåbær?',where='any')
        assert got[0]['url']=='https://www.google.no/search?q=C%2B%2B+%26+bl%C3%A5b%C3%A6r%3F&udm=2',got
        # Nothing to reuse
        got=await act(f"[{hud}],1",'google',text='x',where='any')
        assert got==[dict(create=True,url='https://www.google.com/search?q=x',windowId=1)],got
        assert await act(f"[{hud}],1",'google','not_google',text='x',where='maybe')==[]
        shop="tab(4,'https://shop.example/',1,true)"
        assert await act(f"[{hudback},{shop},tab(5,'https://www.google.no/')],4",'google_type','attach',text='x',where='maybe')==[]
        # Another program has focus, so a bare "type" is not for Google
        assert await act(f"[{home}],5,false",'google_type','not_google',text='x',where='maybe')==[]
        # Typing fills the box and submits nothing, then a search uses that text
        quote='a "quoted" </script> \\ text'
        for action in ('google_type','search'):
            assert await act(f"[{hudback},{home}],5",action,text=quote)==[]
            assert await page.locator('textarea').input_value()==quote
        assert not await page.evaluate('window.sent')
        await page.evaluate("()=>{document.querySelector('textarea').value='red shoes'}")
        r=await page.evaluate("()=>listeners[0]({page:{action:'google_submit',text:'',where:'front'}},sender)")
        assert r['status']=='ok' and await page.evaluate('log')==[dict(id=5,active=True,url=url)]
        await act(f"[{home}],5",'google_submit','no_text',text='',where='front')
        # The page in front wins over Google for a plain search bar command
        await act(f"[{shop},tab(5,'https://www.google.no/')],4",'search','attach',text='x')
        # A numbered result works after a search on another monitor
        await page.evaluate(f"()=>reset([{hud},tab(5,'{url}',2,true),tab(6,'{url}')],1)")
        assert await page.evaluate('()=>listeners[0]({position:1},sender)')=='opened'
        assert await page.evaluate('log')==[dict(id=5,active=True,url='https://hit.example/')]
        assert await page.evaluate("()=>listeners[0]({page:{action:'google',text:'x'}},{...sender,url:'https://bad.example/'})")=='unavailable'
        # Click a result, or a Google tab, by name
        await page.evaluate("""()=>{history.replaceState(null,'','/search?q=wiki');document.body.innerHTML+=`
          <div role="navigation"><a href="/search?q=wiki&udm=2">Bilder</a></div>
          <div id="tads"><a href="https://ad.example/"><h3>Wikipedia ad</h3></a></div>
          <div id="rso"><a href="https://blog.example/"><h3>My notes</h3></a>
          <a href="https://www.redjuice.example/"><h3>RedJuice: E-Liquids</h3></a>
          <a href="https://www.wikipedia.org/"><h3>Wikipedia, the free encyclopedia</h3></a>
          <a href="https://en.wikipedia.org/wiki/X"><h3>Wikipedia: X</h3></a></div>`}""")
        front=f"[{hudback},tab(5,'{url}',1,true)],5"
        for text,dest in (('wikipedia','https://www.wikipedia.org/'),('my notes','https://blog.example/'),('red juice','https://www.redjuice.example/'),('images','https://www.google.no/search?q=wiki&udm=2')):
            assert await act(front,'click',text=text)==[dict(id=5,active=True,url=dest)],text
        assert await act(front,'click','missing',text='unicorns')==[]
        await page.evaluate("()=>{connected.clear();reset(tabs,5);document.querySelector('textarea').value='red shoes'}")
        r=await page.evaluate("()=>listeners[0]({page:{action:'click',text:'search'}},sender)")
        assert r['status']=='ok' and (await page.evaluate('log'))[0]['url']==url,r
        assert await act(front,'google',text='red shoes',where='here')==[dict(id=5,active=True,url=url)]
        await act(f"[{shop}],4",'google','attach',text='x',where='here')
        assert (await act(front,'google_open',text='wikipedia',where='maybe'))[0]['url']=='https://www.wikipedia.org/'
        await act(f"[{shop}],4",'google_open','not_google',text='wikipedia',where='maybe')
        await b.close()
        print('Google tab reuse, typing, images, second window and fallback checks passed')

if __name__=='__main__':
    asyncio.run(run())
