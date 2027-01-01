"""A picture of the real page while start_check runs: python page_picture.py OUT.png [seconds]"""
import asyncio,sys
from playwright.async_api import async_playwright
async def go():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome',args=['--use-angle=d3d11','--enable-gpu']); page = await b.new_page(viewport=dict(width=1600,height=900)); errors = []
        page.on('pageerror',lambda e:errors.append(str(e)[:200])); page.on('console',lambda m:errors.append(m.text[:200]) if m.type=='error' else None)
        await page.goto('http://127.0.0.1:8799/'); await page.wait_for_timeout(1000*int((sys.argv+['6'])[2])); await page.screenshot(path=sys.argv[1])
        print('title',await page.title(),'| label',await page.inner_text('#mayaVersion'),'| link',await page.inner_text('#link'),'| errors',errors); await b.close()
asyncio.run(go())
