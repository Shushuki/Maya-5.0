"""A self-contained web form exercise using the installed Playwright Firefox."""
import asyncio
import sys
from aiohttp import web
from registry import discover

async def form(request):
    return web.Response(content_type='text/html',text="""<form action="/done">
        <input name="test" id="name"><button id="submit">Send</button></form>
        <button onclick="this.textContent='Clicked'" id="try">Test</button>""")

async def done(request):
    return web.Response(text='Received '+request.query['test'])

async def test():
    discover()
    plugin = sys.modules['jarvis_plugin_web_search']
    app = web.Application()
    app.router.add_get('/',form)
    app.router.add_get('/done',done)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',0).start()
    url = 'http://127.0.0.1:'+str(runner.addresses[0][1])+'/'
    try:
        await plugin.current(headless=True)
        assert 'Send' in await plugin.browse('inspect',url)
        assert 'Clicked' in await plugin.browse('click',url,'#try')
        await plugin.browse('fill',url,'#name','Hello')
        assert 'Received Hello' in await plugin.browse('submit',url,'#submit')
        assert 'Received Hello' in await plugin.browse('extract')
        print(plugin.browser.browser_type.name,'form passed')
    finally:
        await plugin.shutdown()
        await runner.cleanup()

if __name__=='__main__':
    asyncio.run(test())
