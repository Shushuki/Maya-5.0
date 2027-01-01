"""When the brain does not answer at all.

Measured on 30 December: a question waited for minutes, because Ollama kept two other models in the card and never began to load the one that was needed. So when
nothing comes for a while and the wanted model is not in the card, the other ones that lie idle there are asked to go. They come back by themselves when somebody needs them.
A model that is loaded and only slow is left alone.
"""
import asyncio
import time
import activity

WAIT = 25                        # seconds without a first word. Loading takes 8 to 12 on this PC
AGAIN = 90                       # not more often than this
last = -1e9
stuck = 0                        # answers in a row that never came
def came():
    global stuck
    stuck = 0
def missing():
    global stuck
    stuck += 1

async def watch(url,model):
    """Runs beside a question until its first word comes. The question itself goes on waiting and is answered when there is room."""
    await asyncio.sleep(WAIT)
    await free(url,model)

def _name(n):
    return n.removesuffix(':latest')

async def free(url,model):
    """True when something was done, so that trying again makes sense."""
    global last
    if time.monotonic()-last<AGAIN:
        return False
    import aiohttp
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as client:
            async with client.get(url.rstrip('/')+'/api/ps') as r:
                there = [m['name'] for m in (await r.json(content_type=None)).get('models') or []]
            if not there or any(_name(n)==_name(model) for n in there):
                return False
            last = time.monotonic()
            for n in there:
                async with client.post(url.rstrip('/')+'/api/generate',json=dict(model=n,keep_alive=0)) as r:
                    await r.read()
    except (aiohttp.ClientError,asyncio.TimeoutError,ValueError,KeyError,OSError) as exc:
        activity.event('ollama','not freed / '+type(exc).__name__)
        return False
    activity.event('ollama',f'{len(there)} idle models left the card, because the brain could not be loaded')
    return True
