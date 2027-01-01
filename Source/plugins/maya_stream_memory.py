"""The memories that Maya wrote herself after her streams: hear them, or throw them away. How it works is in python/stream_memory.py."""
import asyncio
import re
import character
import stream_memory
from registry import STRING,jarvis_tool,schema

SHOW = re.compile(r"(?:what|who) (?:do you|can you) (?:still )?remember (?:from|about|of) (?:the|your|our|my)?\s*(?:last |earlier )?streams?|(?:show|list|tell me)(?: me)? your stream memories|(?:your )?stream memories",re.I)
DROP = re.compile(r"(?:forget|delete|clear|erase) (?:all )?(?:of )?(?:your |the )?stream memories(?: (?:about|of|with) (?P<about>.{2,60}))?",re.I)
def parse(text):
    s = re.sub(r'^(?:hey )?maya[, ]+','',text.strip()).strip(' .?!')
    if SHOW.fullmatch(s):
        return 'stream_memories',{}
    if m := DROP.fullmatch(s):
        return 'forget_stream_memories',dict(about=m['about']) if m['about'] else {}

@jarvis_tool('stream_memories','What Maya wrote down herself after her Twitch or YouTube streams.',schema(),'low')
async def stream_memories():
    rows = await asyncio.to_thread(stream_memory.everything)
    if not rows:
        return 'I have no stream memories yet. I write some down after a stream with a real chat.'
    return f'I kept {len(rows)} from my streams. The newest: '+' '.join(r['text'] for r in rows[-5:])

@jarvis_tool('forget_stream_memories','Delete what Maya wrote down after her streams: everything, or only what is about a person or subject. This cannot be undone.',schema(about=STRING))
async def forget_stream_memories(about=''):
    count = await asyncio.to_thread(stream_memory.forget,about.strip())
    await asyncio.to_thread(character.forget,about.strip())
    return f'Forgotten: {count} stream {"memory" if count==1 else "memories"}.' if count else 'There was nothing like that in my stream memories.'
