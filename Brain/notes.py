"""The one place where the talk of 3.1 meets the new modules: what she should know before she answers, and what is learned after she was heard.

A fault in here is written down and otherwise nothing: then she answers as 3.1 does.
"""
import asyncio
import random
import Brain
from Brain import character,continuity,interests,mood

def _safe(what,fallback=None):
    try:
        return what()
    except Exception as exc:
        import activity
        activity.event('brain 4','notes / '+type(exc).__name__)
        return fallback
def before(who,text,live=False,hard=False):
    """Short notes for the answer to this message. hard: a serious moment, so nothing of this belongs there."""
    if hard:
        return []
    out = []
    if who=='Robin':
        out += _safe(lambda:continuity.notes(text,live),[])
    out += _safe(lambda:character.notes(text),[])
    if not live:                 # on a show director.py asks the mood itself
        m = _safe(mood.now)
        if m and (tone := _safe(m.tone)) and random.random()<.6:
            out.append(tone)
    return out
_jobs = set()
def after(who,text,line,live=False,hard=False):
    """She answered this and was heard."""
    _safe(lambda:continuity.asked(line))
    if hard or not text:
        return
    _safe(lambda:character.said(text,line,who))
    _safe(lambda:interests.noticed(who,text) or interests.noticed('',line))
    opinion = _safe(lambda:character.argued(text))
    if opinion:
        async def weigh():
            from Brain import events
            await asyncio.sleep(1.5)             # her voice and the next words of Robin go first
            with events.doing('talk'):
                await character.weigh(text,opinion,who,lambda:not events.above("talk"))
        try:
            job = asyncio.get_running_loop().create_task(weigh())
        except RuntimeError:
            return
        _jobs.add(job)
        def done(t):
            _jobs.discard(t)
            if t.cancelled():
                return
            if exc := t.exception():
                import activity
                activity.event('brain 4','weigh / '+type(exc).__name__)
        job.add_done_callback(done)
def heard(text):
    """A sentence of Robin's at home that is just talk."""
    _safe(lambda:mood.home(text))
    return _safe(lambda:character.told(text))
