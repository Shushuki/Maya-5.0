"""Opens every page of the window in a hidden browser, in three widths, and complains about faults: python Tests/window_pages.py http://127.0.0.1:8799/
Needs a running test copy of Maya. It only opens pages: no switch is pressed, and nothing is said. The health log is private and is never opened here."""
import asyncio
import sys
from playwright.async_api import async_playwright

async def main(address):
    bad,seen = [],[]
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True,args=['--mute-audio'])
        for width,height in ((1440,900),(1000,700),(700,800)):
            g = await b.new_page(viewport=dict(width=width,height=height))
            g.on('pageerror',lambda e,w=width:bad.append(f'{w}: {str(e)[:200]}'))
            await g.goto(address); await g.wait_for_selector('.nav[data-k]',state='attached')
            await g.wait_for_timeout(1500)
            for k in await g.evaluate("[...new Set([...document.querySelectorAll('.nav[data-k]')].map(e=>e.dataset.k))].filter(k=>k!=='care')"):
                await g.evaluate("k=>[...document.querySelectorAll(`.nav[data-k=\"${k}\"]`)][0].click()",k); await g.wait_for_timeout(450)
                words = (await g.evaluate("document.body.innerText")).strip()
                wide = await g.evaluate("document.documentElement.scrollWidth-innerWidth")
                nameless = await g.evaluate("[...document.querySelectorAll('button')].filter(e=>e.offsetParent&&!(e.innerText.trim()||e.getAttribute('aria-label')||e.title)).map(e=>e.className+' '+(e.dataset.k||'')+' '+e.innerHTML.slice(0,60)).join(' ; ')")
                for wrong,text in ((len(words)<20,'nothing on it'),(wide>1,f'{wide} pixels too wide'),('undefined' in words or '[object' in words or 'NaN' in words,'a hole in the text'),(nameless,f'buttons without a name: {nameless}')):
                    if wrong: bad.append(f'{width}, page {k}: {text}')
                seen.append(k)
            await g.close()
        await b.close()
    print('pages:',', '.join(dict.fromkeys(seen))); print('\n'.join(bad) or 'every page opened, no faults')
    return bool(bad)
if __name__=='__main__': sys.exit(asyncio.run(main(sys.argv[1])))
