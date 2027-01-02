"""ONE sentence that ends everything Maya does on a stream: "emergency stop".

She is silent at once, her show ends without a goodbye, and her own texts leave the screen. Nothing else is touched: no microphone, no game, no music,
no other sound, and the stream in OBS goes on until Robin ends it. The commands of the health log do not come through here at all.
"""
import asyncio
import contextlib
import re
import speech_gate
import stage

SAY = re.compile(r"(?:(?:hey |ok(?:ay)? )?maya[,.! ]+)?(?:(?:emergency|panic)[ ,.!-]*(?:stop|halt|shut ?down)(?: (?:the|your|maya'?s|this) (?:show|stream))?(?:[ ,.!]+(?:now|maya|please|emergency|stop))*)[ .!]*",re.I)
def asked(text):
    return isinstance(text,str) and len(text)<120 and bool(SAY.fullmatch(text.strip()))

def _off(plugin,name,value):
    mod = stage.find(plugin)
    if mod and hasattr(mod,name):
        setattr(mod,name,value)

async def stop():
    """Returns what happened, for the page. It is not spoken: viewers would hear it."""
    # 1. Silence. Nothing here waits for anything.
    stage.hush()
    speech_gate.stop()
    import experience
    experience.because('emergency')
    with contextlib.suppress(Exception):
        import signals
        signals.send('emergency',on=True)
    with contextlib.suppress(Exception):
        import playground
        playground.stop_all()                # what she builds, shows or writes on Discord
    sess,small = stage.session(),stage.find('small_talk')
    if sess:
        sess.voice.interrupt_speech()
        sess.voice.quiet = True              # until Robin's next command
    if small:
        with contextlib.suppress(Exception):
            small.rest()
    _off('maya_vtuber','_IS_SPEAKING',False)
    # 2. Votes, trivia and the topics that come by themselves
    for plugin,name,written in (('maya_vtuber','_ACTIVE_POLL','_write_poll_overlay'),('maya_games_and_highlights','_ACTIVE_GAME','_write_trivia_overlay')):
        if getattr(stage.find(plugin),name,None):
            _off(plugin,name,None)
            with contextlib.suppress(Exception):
                getattr(stage.find(plugin),written)()        # an empty file, so nothing old comes back with the next one
    suite = stage.find('stream_suite')
    for job in (getattr(suite,'_TOPIC_TASK',None),getattr(stage.find('maya_vtuber'),'_POLL_TASK',None),getattr(stage.find('maya_games_and_highlights'),'_GAME_TASK',None)):
        if job and not job.done():
            job.cancel()
    # 3. The show, and the texts on the screen, at the same time: OBS may need seconds to answer
    async def texts():
        if not suite:
            return True
        try:
            return await asyncio.wait_for(asyncio.to_thread(suite.clear_overlays),12)
        except Exception as exc:
            stage.problem('emergency stop',exc)
            return False
    show,clean = await asyncio.gather(stage.drop_show(),texts())
    import conversation
    import hosting
    conversation.clear()
    hosting.clear()
    did = [f'{stage.SHOWS[show][0].upper()+stage.SHOWS[show][1:]} is over.' if show else 'No show of mine was running.']
    did.append('My texts are off the screen.' if clean else 'I could not reach OBS, so look there whether a text of mine is still on the screen.')
    return 'I am silent. '+' '.join(did)+' I did not touch the stream itself. If it should end too, say: end the stream.'
