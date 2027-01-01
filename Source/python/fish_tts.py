"""HTTPS streaming speech. No requests are made on import or startup."""
import asyncio
import aiohttp
from config import env
from fish_key import wrong_provider

ENDPOINT='https://api.fish.audio/v1/tts'
VOICE_ID=env('FISH_VOICE_ID','14129c3e320149449d6bada6862f7338')
ENGINE=env('FISH_MODEL','s3-pro')
RATE=24000

class FishError(Exception):
    pass

async def stream(client,key,text,write):
    if wrong_provider(key):
        raise FishError('Groq key blocked. Use a Fish Audio key')
    headers={'Authorization':'Bearer '+key,'model':ENGINE}
    payload=dict(text=text,reference_id=VOICE_ID,format='pcm',sample_rate=RATE,latency='balanced')
    async with client.post(ENDPOINT,headers=headers,json=payload,allow_redirects=False) as response:
        if response.status!=200:
            hint={400:'Check voice and model',401:'Check API key',402:'Check API credit',
                  403:'Check voice or API access',404:'Voice unavailable',422:'Check voice settings',
                  429:'Rate limit or quota reached'}.get(response.status,'Service unavailable')
            raise FishError(f'{hint} (HTTP {response.status})')
        if response.content_type not in ('application/octet-stream','audio/pcm','audio/x-pcm','audio/raw','audio/l16'):
            raise FishError('Unexpected audio format')
        spare=b''
        received=False
        async for block in response.content.iter_chunked(2048):
            block=spare+block
            limit=len(block)//2*2
            spare=block[limit:]
            if limit:
                if not write(block[:limit]):
                    return
                received=True
                await asyncio.sleep(0)
        if not received or spare:
            raise FishError('Incomplete audio')

async def play(key,text,write,stopped):
    if stopped():
        return
    timeout=aiohttp.ClientTimeout(total=90,sock_connect=5,sock_read=12)
    async with aiohttp.ClientSession(timeout=timeout,trust_env=False) as client:
        task=asyncio.create_task(stream(client,key,text,write))
        try:
            while not task.done():
                if stopped():
                    return
                await asyncio.wait([task],timeout=.05)
            await task
        except (aiohttp.ClientError,asyncio.TimeoutError) as exc:
            raise FishError('Service connection failed') from exc
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task,return_exceptions=True)
