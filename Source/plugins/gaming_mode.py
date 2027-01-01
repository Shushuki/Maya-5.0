import asyncio
import aiohttp
import brains
import team
from config import MODEL,VISION,URL
from registry import jarvis_tool,schema

async def unload():
    """Ask Ollama to release JARVIS's own models. Models used by other programs are left alone."""
    mine = {MODEL,VISION,VISION.replace('-thinking','')+'-instruct',*filter(None,brains.profiles().values()),brains.model()}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as client:
        async with client.get(URL+'/api/ps',allow_redirects=False) as r:
            loaded = [m['name'] for m in (await r.json())['models'] if m['name'] in mine]
        for name in loaded:
            async with client.post(URL+'/api/generate',json=dict(model=name,keep_alive=0),allow_redirects=False) as r:
                await r.read()
    return len(loaded)

@jarvis_tool('gaming_mode','Turn gaming mode on to free graphics memory by unloading the local AI models, or off again.',
             schema(['on'],on=dict(type='boolean')),'low')
async def gaming_mode(on):
    team.gaming = on
    brain = await brains.for_game(on)
    small = f' My {brain} brain takes over.' if on and brain else ''
    if not on:
        return 'Gaming mode is off. I will keep my models ready again.'+(f' I am back on my {brain} brain.' if brain else '')
    try:
        await unload()
    except (aiohttp.ClientError,asyncio.TimeoutError,KeyError,ValueError):
        return 'Gaming mode is on, but I could not reach Ollama to free the memory now.'+small
    return 'Gaming mode is on and my models are unloaded. My first answer after this will take a little longer.'+small

def parse(text: str):
    return None

