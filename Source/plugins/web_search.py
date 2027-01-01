import asyncio
from urllib.parse import urlsplit, urlencode
import team
from config import env
from registry import jarvis_tool, schema, choice, STRING

driver = browser = page = None
using = asyncio.Lock()      # a task in the background shares this window

def web_url(url):
    u = urlsplit(url)
    if u.scheme not in ('http','https') or not u.hostname or u.username or '\\' in url:
        raise ValueError('HTTP(S) URL required')
    return url

async def shutdown():
    global driver,browser,page
    if driver:
        try:
            if browser and browser.is_connected():
                await browser.close()
        finally:
            await driver.stop()
            driver = browser = page = None

async def current(headless=False):
    global driver,browser,page
    from playwright.async_api import async_playwright
    if browser and browser.is_connected() and page and not page.is_closed():
        return page
    await shutdown()
    # Pages are read without a window, so nothing opens over your work or a game. WEB_WINDOW=1 in .env shows the window again.
    headless = headless or env('WEB_WINDOW','0').strip()!='1' or team.gaming or bool(team.game)
    driver = await async_playwright().start()
    try:
        browser = await driver.firefox.launch(headless=headless)
        page = await browser.new_page(accept_downloads=False)
        page.set_default_timeout(10000)
        page.on('popup',lambda popup: popup.close())
        return page
    except Exception as exc:
        await shutdown()
        raise RuntimeError('Automated Firefox failed to start. No alternate browser was launched.') from exc

@jarvis_tool('web_search','Search DuckDuckGo in a separate, invisible Firefox and return visible text.',
             schema(['query'],query=STRING))
async def search(query):
    return await browse('inspect','https://html.duckduckgo.com/html/?'+urlencode({'q':query}))

@jarvis_tool('browser','Use inspect to load a page in isolated Firefox ONLY for reading or interaction. For normal navigation use open_site or firefox_url. Use exact current URL and unique CSS selector.',
             schema(['action'],action=choice('inspect','extract','click','fill','submit'),url=STRING,selector=STRING,value=STRING))
async def browse(action,url='',selector='',value=''):
    async with using:
        return await visit(action,url,selector,value)

async def visit(action,url,selector,value):
    p = await current()
    if action == 'inspect':
        await p.goto(web_url(url),wait_until='domcontentloaded',timeout=30000)
    elif action != 'extract':
        if web_url(url)!=p.url or not selector:
            raise ValueError('Page changed or selector missing. Extract again.')
        loc = p.locator(selector)
        if action == 'fill':
            await loc.fill(value)
        else:
            await loc.click()
        await p.wait_for_timeout(450)
    web_url(p.url)
    fields = await p.locator('input,button,textarea').evaluate_all(
        """els => els.slice(0,20).map(e=>[e.tagName,e.id,e.name,e.type,e.placeholder])""")
    return f'{p.url}\nControls: {fields}\n'+(await p.locator('body').inner_text())[:5400]

def parse(text: str):
    return None

