"""Run a small JavaScript program in a sealed browser page: no internet, no files, no other programs, and a time limit."""
import asyncio
import json

PAGE = 'http://sealed.invalid/'
RULES = "default-src 'none'; script-src 'unsafe-eval'; connect-src 'none'; frame-src 'none'; worker-src 'none'; form-action 'none'"

async def run(code,data,seconds=10):
    """What the function run(input) returns, as text."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True,proxy=dict(server='http://127.0.0.1:9',bypass='<-loopback>'),
            args=['--webrtc-ip-handling-policy=disable_non_proxied_udp','--disable-background-networking'])
        try:
            context = await browser.new_context(offline=False,accept_downloads=False,service_workers='block',permissions=[])
            async def answer(route):
                if route.request.url==PAGE and route.request.is_navigation_request():
                    await route.fulfill(status=200,content_type='text/html',headers={'Content-Security-Policy':RULES},body='<!doctype html><title>sealed</title>')
                else:
                    await route.abort()
            await context.route('**/*',answer)
            await context.add_init_script('for(const n of ["RTCPeerConnection","webkitRTCPeerConnection","WebSocket","WebTransport","EventSource"])try{delete window[n]}catch{}')
            page = await context.new_page()
            await page.goto(PAGE)
            await context.set_offline(True)
            async def work():
                return await page.evaluate('''async([code,input])=>{
                    const run=new Function('"use strict";'+code+'\\n;return run')()
                    const out=await run(JSON.parse(input))
                    return typeof out==='string'?out:JSON.stringify(out,null,1)}''',[code,json.dumps(data,ensure_ascii=False)])
            try:
                result = await asyncio.wait_for(work(),seconds)
            except asyncio.TimeoutError:
                raise RuntimeError(f'The program was stopped after {seconds} seconds.') from None
            except Exception as exc:
                raise RuntimeError('The program failed: '+str(exc).split('\n')[0][:300]) from None
            if not isinstance(result,str) or not result.strip():
                raise RuntimeError('The program gave no result.')
            return result[:12000]
        finally:
            try:
                await asyncio.wait_for(browser.close(),5)
            except Exception:
                pass
