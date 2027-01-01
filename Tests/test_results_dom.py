"""Run the Firefox helper scripts with a local test page and simulated Firefox messaging."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

async def test():
    async with async_playwright() as pw:
        b=await pw.chromium.launch()
        page=await b.new_page()
        await page.route('**/*',lambda r:r.fulfill(content_type='text/html',body='''
          <main id="rso">
           <div id="tads"><a href="https://ad.example"><h3>Ad</h3></a></div>
           <a href="https://hidden.example" hidden><h3>Invisible</h3></a>
           <a href="https://tools.example">Navigation</a>
           <a href="https://first.example/path"><h3>First</h3></a>
           <a href="https://first.example/path"><h3>Duplicate</h3></a>
           <a href="/url?q=https%3A%2F%2Fsecond.example%2F"><h3>Second</h3></a>
          </main>'''))
        await page.goto('https://www.google.no/search?q=test')
        await page.evaluate("""()=>{
          window.changes=[]
          window.tab={id:9,url:location.href,windowId:1}
          window.sender={url:'http://127.0.0.1:8766/',tab:{id:4,windowId:1},frameId:0}
          window.handlers=[]
          window.browser={runtime:{onMessage:{addListener:cb=>handlers.push(cb)}},tabs:{
           query:async()=>[tab],get:async()=>tab,sendMessage:async(id,m)=>handlers[0](m),
           update:async(id,opts)=>changes.push({id,...opts})
          }}
        }""")
        for fn in ['results.js','google-background.js','background.js']:
            await page.add_script_tag(path=str(Path(__file__).resolve().parents[1]/'Source'/'interface/firefox-helper'/fn))
        for pos,expected in [(1,'opened'),(2,'opened'),(3,'absent')]:
            assert await page.evaluate('p=>handlers[1]({position:p},sender)',pos)==expected
        assert await page.evaluate('changes')==[dict(id=9,active=True,url=u) for u in ['https://first.example/path','https://second.example/']]
        assert await page.evaluate("()=>handlers[1]({position:1},{...sender,url:'https://bad.example/'})")=='unavailable'
        assert await page.evaluate("()=>{browser.tabs.get=async()=>({...tab,url:'https://other.example'});return handlers[1]({position:1},sender)}")=='changed'
        assert await page.evaluate('changes.length')==2
        await b.close()
        print('Google fixture and tab identity checks passed')

if __name__=='__main__':
    asyncio.run(test())
