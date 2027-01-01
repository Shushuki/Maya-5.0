import asyncio
import re
import eyes
import journal
from registry import jarvis_tool, schema, choice, STRING
import aiohttp
from config import VISION,URL
from agent import chat

async def model():
    """The plain qwen3-vl tags think at length first. Use the instruct build when it is installed."""
    if not VISION.startswith('qwen3-vl') or 'instruct' in VISION:
        return VISION
    fast = VISION.replace('-thinking','')+'-instruct'
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as client:
            async with client.get(URL+'/api/tags',allow_redirects=False) as r:
                names = {m['name'] for m in (await r.json())['models']}
    except Exception:
        return VISION
    return fast if fast in names else VISION

async def on_gpu(name):
    """How much of the model runs on the graphics card, for the log."""
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as client:
            async with client.get(URL+'/api/ps',allow_redirects=False) as r:
                m = next(m for m in (await r.json())['models'] if m['name']==name)
        return f"{round(100*m['size_vram']/m['size'])}%"
    except Exception:
        return 'unknown'

SCREEN = re.compile(r'\b(?:screens?|monitor|desktop|windows?|page|website|tab|browser|program|app|error|button|menu|file|document|mail|game|video|text|picture|pc|computer)\b',re.I)

@jarvis_tool('inspect_view','Take one picture of the window in front, a whole monitor or the webcam, and answer a question about it. Optional one-based monitor number.',
             schema(['source','question'],source=choice('screen','webcam'),question=STRING,
                    monitor=dict(type='integer',minimum=1,maximum=16)))
async def inspect_view(source,question,monitor=None):
    import registry
    import webcam_vision
    if source=='screen' and not monitor and webcam_vision.on() and not registry.away():
        # The user looks into his open camera. The screen is only meant when he says so.
        row = journal.current.get()
        if row and not SCREEN.search(row.text):
            source = 'webcam'
    if source=='webcam' and webcam_vision.on():
        return await webcam_vision.look(question)
    if source=='webcam':
        shot = eyes.keep(await asyncio.to_thread(eyes.camera))
        return await eyes.ask(eyes.CAMERA+question,[eyes.jpeg(shot.image,(1600,1200))])
    return await eyes.look(question,monitor,whole=not monitor)

def from_file(path):
    """A photo that was sent from the phone, ready to ask about. The question then goes the same way as every question about a picture."""
    import phone
    return phone.opened(path.read_bytes())

def parse(text: str):
    return None

