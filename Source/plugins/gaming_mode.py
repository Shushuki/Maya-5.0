import asyncio
import aiohttp
import brains
import team
from config import MODEL,VISION,URL
from registry import jarvis_tool,schema

async def unload():
    """Ask Ollama to release JARVIS's own models. Models used by other programs are left alone."""
    import stage
    if stage.live() or stage.asking or stage.busy():
        return 0
    mine = {MODEL,VISION,VISION.replace('-thinking','')+'-instruct',*filter(None,brains.profiles().values()),brains.model()}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as client:
        async with client.get(URL+'/api/ps',allow_redirects=False) as r:
            loaded = [m['name'] for m in (await r.json())['models'] if m['name'] in mine]
        for name in loaded:
            async with client.post(URL+'/api/generate',json=dict(model=name,keep_alive=0,options=dict(num_ctx=stage.CONTEXT)),allow_redirects=False) as r:
                await r.read()
    return len(loaded)

@jarvis_tool('gaming_mode','Turn gaming mode on or off. Profile changes are set privately in Gaming Mode.',
             schema(['on'],on=dict(type='boolean')),'low')
async def gaming_mode(on):
    team.gaming = bool(on)
    return 'Gaming mode is '+('on' if on else 'off')+'. Your performance settings control model changes.'

def parse(text: str):
    return None

