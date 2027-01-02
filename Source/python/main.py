import subprocess
import sfx
import emergency
import guard
import solo_show
import speech_gate
import stage
import banter
import conversation
import director
import hearing
import intent
import engine
import asyncio
import secrets
import firefox
import places
import activity
import armory
import journal
import re
import sqlite3
import result_link
import registry
import team
import games
import memory
import discreet
import status
import ms_tts
import learned
import organizer
import reminders
import briefing
import chronicle
import mind
import gcal
import tasks
import eyes
import visual
import teach_mode
import brains
import realtime
import tiktok
import webcam_vision
import godseye
import tiktok_bookmarks
import phone
import telegram_bot
import qwen_tts
import time
import sys
import json
import collections
import contextlib
import aiohttp
from aiohttp import web
from config import ORIGIN,PORT,MODEL,URL,title,INTERFACE
from registry import discover,tools
from agent import answer
from voice import Voice,spoken_key
import window
import desk
from Brain import events,resources

class Gate:
    def __init__(self,emit):
        self.emit = emit
        self.pending = None

    async def ask(self,name,args):
        ticket = secrets.token_hex(16)
        future = asyncio.get_running_loop().create_future()
        self.pending = ticket,future
        self.what = name+' '+json.dumps(args,ensure_ascii=False)[:4000]
        self.since = time.monotonic()
        activity.event(name,'awaiting approval')
        try:
            await self.emit('approval',dict(id=ticket,name=name,args=args,who=team.BOTS[team.speaking.get()].name))
            yes = await asyncio.wait_for(future,60)
            if yes:
                activity.event(name,'approved')
            return yes
        except asyncio.TimeoutError:
            activity.event(name,'timeout')
            return False
        finally:
            self.pending = None
            await self.emit('approval',None)

    def resolve(self,ticket,allowed):
        if self.pending and self.pending[0]==ticket and not self.pending[1].done():
            self.pending[1].set_result(allowed is True)

import queue as _q_mod, threading as _th_mod, ctypes as _ct_mod, sys as _sys_mod
_MAYA_SPEAK_Q = _q_mod.Queue()
_MAYA_WORKER_STARTED = False

def _page_speaks(sess,on):
    """The page shows that she speaks. Whatever goes wrong here, her voice goes on."""
    try:
        sess.voice.post('playing',on)
    except Exception:
        pass

def _maya_speech_worker():
    try:
        pass
    except Exception:
        pass
    while True:
        text, fallback_fn, born, how = _MAYA_SPEAK_Q.get()
        try:
            if born!=speech_gate.epoch:
                continue          # stopped while it was waiting
            if not how['own'] and stage.live():
                # The stream may have begun after this sentence was put in the line.
                if how['private']:
                    continue
                if not (how['good'] or stage.ahead(text,lambda:born==speech_gate.epoch))():
                    activity.event('stage','an answer was only shown')
                    continue
                if born!=speech_gate.epoch:
                    continue
            if how['only']:
                fallback_fn()
                continue
            import importlib.util as _ilu_mod
            from pathlib import Path as _Path_mod
            _kv_path = _Path_mod(__file__).resolve().parent.parent / "plugins" / "kokoro_voice.py"
            _kv_mtime = _kv_path.stat().st_mtime
            kv = _sys_mod.modules.get("_maya_kv_direct")
            if kv is None or getattr(kv, "_KV_MTIME", 0) != _kv_mtime:
                _spec = _ilu_mod.spec_from_file_location("_maya_kv_direct", str(_kv_path))
                kv = _ilu_mod.module_from_spec(_spec)
                kv._KV_MTIME = _kv_mtime
                _sys_mod.modules["_maya_kv_direct"] = kv
                _spec.loader.exec_module(kv)
            vt = _sys_mod.modules.get("jarvis_plugin_maya_vtuber") or _sys_mod.modules.get("maya_vtuber")
            if kv and hasattr(kv, "_synth_and_play"):
                if vt:
                    vt._IS_SPEAKING = True
                her = stage.session()
                live = stage.live() and not how['private'] and not how['own']
                try:
                    _page_speaks(her,True)
                    if live:
                        director.answers_robin(text)
                    try:
                        import phone as _ph_mod
                        if getattr(_ph_mod, 'lines', None):
                            _ph_mod.mouth.say(None, text, False, 'en')
                    except Exception:
                        pass
                    speech_gate.about(secret=how['private'],public=not how['private'])      # what is not private went through the check for viewers
                    kv._synth_and_play(how['said'], 'maya_anime', 1.0, False, born=born)
                    if born==speech_gate.epoch and stage.live() and not how['private'] and not how['own']:
                        director.told_robin(text)      # viewers heard it too, so it belongs to the conversation
                    continue
                finally:
                    if vt:
                        vt._IS_SPEAKING = False
                    if _MAYA_SPEAK_Q.unfinished_tasks<2:
                        _page_speaks(her,False)
            fallback_fn()
        except Exception as _mw_err:
            import traceback as _tb_mod
            (places.LOGS/'kv_err.log').write_text(_tb_mod.format_exc(), encoding="utf-8")
            try:
                fallback_fn()
            except Exception:
                pass
        finally:
            _MAYA_SPEAK_Q.task_done()

def _speak_maya_anime_async(text: str, fallback_fn, private=False, own=False, only=False):
    """Put a sentence in her line. While she is live it is only said after a clear yes of the check in stage.py, and a private one never.
    own: a fixed line of the program. only: just fallback_fn, for the phone."""
    global _MAYA_WORKER_STARTED
    if not text or not text.strip():
        return
    if not _MAYA_WORKER_STARTED:
        _MAYA_WORKER_STARTED = True
        _th_mod.Thread(target=_maya_speech_worker, daemon=True).start()
    born = speech_gate.epoch
    mood = '' if own or only else banter.mood_of(text)
    said = stage._dressed(text,mood,banter.asked_of(text)) if mood else text                # the laugh is only for her voice: nobody sees the sign
    if mood:
        import pace
        pace.note('to Robin, '+mood+''.join(' '+s for s in re.findall(r'<\w+>',said)))         # which sounds came, never the words
    good = stage.ahead(text,lambda:born==speech_gate.epoch) if not own and not private and stage.live() else None      # it begins now, so it costs little time
    _MAYA_SPEAK_Q.put((text, fallback_fn, born, dict(private=private,own=own,only=only,good=good,said=said)))
    if only:
        return
    try:
        # Make this sentence while the one before it is still being spoken, so she does not fall silent in between.
        _sys_mod.modules["_maya_kv_direct"].prepare(said, born)
    except (KeyError, AttributeError):
        pass              # her voice is not loaded yet: the worker makes the sentence itself

def drop_waiting():
    """The sentences that wait behind the one that is heard now. That one is not touched."""
    while True:
        try:
            _MAYA_SPEAK_Q.get_nowait()
        except _q_mod.Empty:
            return
        _MAYA_SPEAK_Q.task_done()

def her_voice_runs():
    """Is the anime voice speaking, or is something waiting to be said?"""
    return bool(speech_gate.now or _MAYA_SPEAK_Q.unfinished_tasks or getattr(stage.find('maya_vtuber'),'_IS_SPEAKING',False))

class Session:
    def __init__(self,ws):
        self.ws = ws
        self.history = []
        self.auto_gaming = True
        self.own_gaming = False
        self.qwen = False
        self.memory = {}    # short memory of each specialist, this session only
        self.save_turns = True
        self.generation = 0
        self.far = None            # the answer that goes to Telegram, when the last sentence came from there
        self.where = 'pc'          # where the last sentence came from: that is where he answers
        self.scroll = collections.deque(maxlen=10)      # the last lines, for a phone that joins
        self.busy = False
        self.asked = 0,''          # the last question to the user: when, and the words
        self.command_lock = asyncio.Lock()
        self.last_spoken = ''
        self.last_voice_time = 0
        self.task = None
        self.gate = Gate(self.emit)
        self.results = result_link.ResultBridge(self.emit)
        loop = asyncio.get_running_loop()
        def post(kind,data):
            if not ws.closed and not loop.is_closed():
                loop.call_soon_threadsafe(lambda: asyncio.create_task(self.receive(kind,data)))
        self.recording = False
        self.heard = None          # Robin is speaking, as an event
        self.voice = Voice(post)
        self.voice.speaking = her_voice_runs
        self.voice.open_talk = lambda:engine.three() and stage.showing() in ('cohost','practice','tiktok')
        self.part = None           # (what Robin said last with the voice, when), see goes_on

    async def emit(self,kind,data):
        row=journal.current.get()
        if row and kind=='token':
            desk.clock.token()
            row.reply=(row.reply+data)[:8000]
        if kind=='playing':
            self.last_voice_time=asyncio.get_running_loop().time()
            try:
                import sys as _sys
                _vt = _sys.modules.get('jarvis_plugin_maya_vtuber') or _sys.modules.get('maya_vtuber')
                if _vt is not None:
                    _vt._IS_SPEAKING = bool(data)
            except Exception:
                pass
        if kind=='user':
            self.scroll.append(['user',data])
        elif kind=='start':
            self._raw_jarvis_buf = ''
            self.scroll.append(['jarvis',''])
        elif kind=='token' and self.scroll:
            import re as _re_tk
            if self.scroll[-1][0]=='jarvis':
                raw_full = getattr(self, '_raw_jarvis_buf', '') + str(data or '')
                self._raw_jarvis_buf = raw_full
                clean_full = _re_tk.sub(r"([a-zA-Z0-9])<[^>]+>([A-Z])", r"\1. \2", raw_full)
                clean_full = clean_full.replace("\u2014", " - ").replace("\u2013", " - ")
                clean_full = _re_tk.sub(r"\s*<[^>]+>\s*", " ", clean_full)
                clean_full = _re_tk.sub(r"<[^>]*$", "", clean_full)
                clean_full = _re_tk.sub(r"[^A-Za-z0-9\s.,!?'\":;\-()/@&%+$\u2019]", "", clean_full)
                clean_full = _re_tk.sub(r"\s{2,}", " ", clean_full).lstrip()
                prev_clean = self.scroll[-1][1]
                self.scroll[-1][1] = clean_full[:4000]
                data = clean_full[len(prev_clean):] if clean_full.startswith(prev_clean) else ""
        elif kind=='reminder':
            self.scroll.append(['jarvis',data])
        phone.mirror(kind,data,self.where)
        if self.far:
            await self.far.event(kind,data)
        if not self.ws.closed:
            await self.ws.send_json(dict(kind=kind,data=data))

    def recap(self):
        rows = [('hush',None)]
        for who,text in self.scroll:
            rows += [('user',text)] if who=='user' else [('start',''),('token',text)] if text else []
        return rows+[('state','Standing by' if not self.task or self.task.done() else 'Thinking')]

    # ---- where he speaks ----

    def speak(self,text,lang='en'):
        import re as _re_sp, sys as _sys
        text = _re_sp.sub(r"\*+([^*]+)\*+", r"\1", str(text or ""))
        text = _re_sp.sub(r"[_~`#]+", "", text)
        text = _re_sp.sub(r"[^\w\s.,!?'\":;\-()/@&%+$<>]", "", text)
        text = _re_sp.sub(r"\s{2,}", " ", text).strip()
        _hud_text = _re_sp.sub(r"<(?:laugh|chuckle|giggle|sigh|gasp|cough|groan|yawn)>\s*", "", text, flags=_re_sp.I).strip()
        if not _hud_text:
            return                  # an empty line never goes to the voice
        live = stage.live()
        suite = stage.find('stream_suite')
        if live and suite:
            # The bingo card of the stream. In a thread, because a new card is thought up by the brain and OBS may take seconds.
            asked = next((r[1] for r in reversed(self.scroll) if r[0]=='user'),'')
            _th_mod.Thread(target=self._bingo,args=(suite,asked,text),daemon=True).start()
        try:
            _vt = _sys.modules.get('jarvis_plugin_maya_vtuber') or _sys.modules.get('maya_vtuber')
            if _vt and hasattr(_vt, 'set_avatar_reaction'):
                _vt.set_avatar_reaction(text=_hud_text)
        except Exception:
            pass
        if self.far:
            self.far.say(_hud_text,False,lang)
        elif self.where=='phone' or registry.device.get()=='phone':
            if live:             # the phone lies next to the microphone
                _speak_maya_anime_async(text, lambda: phone.mouth.say(self.voice,text,False,lang), only=True)
            else:
                phone.mouth.say(self.voice,text,False,lang)
        elif not self.voice.quiet:          # after Stop or "Hey Maya" the rest of the answer is not spoken
            _speak_maya_anime_async(text, lambda: self.voice.speak(text,lang))

    @staticmethod
    def _bingo(suite,asked,text):
        try:
            suite.auto_check_bingo_event(asked,text)
        except Exception as exc:
            activity.event('stage','bingo / '+type(exc).__name__)

    def speak_local(self,text,lang='en'):
        """Something private. While she is live it stands on the page, and she only says that it is there."""
        own = text in stage.PLAIN
        if not own and str(text).strip() and not self.far:
            window.private()
        if not self.far and not own and stage.live() and not (mind.route in ('recall','our_talks','correct_memory','remember','forget','forget_that','forget_talks') and chronicle.at_home()):
            if not str(text).strip() or time.monotonic()-getattr(self,'hinted',-1e9)<60:
                return
            self.hinted,text,lang,own = time.monotonic(),stage.ON_SCREEN,'en',True
        if self.far:
            self.far.say(text,True,lang)
        elif self.where=='phone':
            _speak_maya_anime_async(text, lambda: phone.mouth.say(self.voice,text,True,lang), private=True, own=own)
        elif not self.voice.quiet:
            _speak_maya_anime_async(text, lambda: self.voice.speak_local(text,lang), private=True, own=own)

    async def from_phone(self,text,picture=None,far=None):
        """A sentence from the phone page, or with far from Telegram. Returns the work, or None when he must finish something first."""
        if far and not picture and solo_show.stops(text):        # at once, whatever else is going on. The health log looks at every sentence before this
            return asyncio.create_task(solo_show.from_phone(far))
        async with self.command_lock:
            if self.gate.pending or self.busy:
                phone.mirror('log','Finish the current action or use Stop first.','phone')
                return None
            await self.interrupt('new command')
            phone.mouth.hush()
            phone.mirror('hush',None,'phone')
            self.voice.quiet = False
            self.where,self.far = 'phone',far
            if picture:
                self.memory['#photo'] = picture
            self.task = asyncio.create_task(self.turn(text[:4000],'phone'))
            return self.task

    def protect_action(self,value):
        self.busy=value
        if value:
            self.voice.protected.set()
            self.voice.input_version+=1
            self.voice.trigger.clear()
        else:
            self.voice.protected.clear()

    async def turn(self,text,source='typed'):
        context = result_link.session.set(self.results)
        guard = registry.busy_callback.set(self.protect_action)
        seat = registry.device.set('phone' if source=='phone' else 'pc')
        cards = visual.out.set(self.emit)
        row=journal.Record(text,source)
        token=journal.current.set(row)
        save=self.save_turns
        generation=self.generation
        started = asyncio.get_running_loop().time()
        outcome = 'finished'
        self.hinted = -1e9         # "It's on your screen" once for each question
        try:
            await self.emit('user',text)
            desk.clock.turn()
            await answer(text,self.history,self.emit,self.speak,self.gate.ask,self.speak_local,self.memory)
            if gcal.asked_now() or tasks.asked_now() or eyes.asked_now() or reminders.asked_now():
                self.asked = time.monotonic(),row.reply
                if source=='phone':
                    phone.mirror('ask',True,'phone')
                else:
                    self.voice.expect()
        except asyncio.CancelledError as exc:
            outcome = 'cancelled · '+(str(exc) if exc.args else 'interrupted')
            raise
        except Exception as exc:
            outcome = 'failed / '+type(exc).__name__
            desk.faults[type(exc).__name__] += 1
            sfx.play('error')
            window.failed()
            if isinstance(exc,brains.Offline):
                await self.emit('start','')
                await self.emit('token',str(exc))
                self.speak(str(exc))
            await self.emit('log','Request failed · '+str(exc)[:400])
        finally:
            result_link.session.reset(context)
            registry.busy_callback.reset(guard)
            registry.device.reset(seat)
            visual.out.reset(cards)
            self.memory.pop('#photo',None)
            journal.current.reset(token)
            self.protect_action(False)
            elapsed=round((asyncio.get_running_loop().time()-started)*1000)
            if outcome!='finished':
                row.status=outcome
            if row.reply and self.voice.output:
                self.last_spoken=row.reply.lower()
            if save and self.save_turns and generation==self.generation:
                try:
                    row.save(elapsed)
                except (OSError,sqlite3.Error,ValueError):
                    await self.emit('log','Could not save this encrypted transcript.')
            activity.event('turn',row.status,elapsed)
            if outcome=='finished':
                desk.clock.over()
            if outcome=='finished' and any(' completed' in t for t in row.trace):
                window.done()
            await self.emit('state','Standing by')
            if source=='voice' and outcome=='finished':
                self.voice.invite()        # he may go on without her name

    async def restore(self,prefs_only=False):
        prefs = activity.preferences()
        self.save_turns=prefs.get('transcripts',True)
        await self.emit('journalSetting',self.save_turns)
        registry.disabled.clear()
        registry.disabled.update(k for k in tools if not prefs.get('plugin:'+k,True))
        self.voice.fish = bool(self.voice.key) and prefs.get('fish',False)
        self.voice.private = prefs.get('voice_private',False)
        await self.show_provider()
        self.voice.output = prefs.get('output',True)
        await self.emit('output',self.voice.output)
        self.voice.realtime = prefs.get('realtime',True)
        self.voice.warm()
        registry.auto.clear()
        registry.auto.update(k for k,on in registry.CAN_RUN.items() if prefs.get('auto:'+k,on))
        memory.on = prefs.get('memory',True)
        self.auto_gaming = prefs.get('auto_gaming',True)
        await self.emit('autoGaming',self.auto_gaming)
        team.disabled.clear()
        team.disabled.update(b for b in team.BOTS if b!='jarvis' and not prefs.get('bot:'+b,True))
        await self.emit('team',team.catalog())
        await self.emit('catalog',registry.catalog())
        if prefs.get('mic',False) and not prefs_only:
            self.voice.mic(True)       # never without a page that shows it

    async def show_provider(self):
        ms = self.voice.service=='microsoft'
        await self.emit('provider',dict(enabled=self.voice.fish and not self.voice.fast(),ready=bool(self.voice.key),name=ms_tts.NAME if ms else 'Fish',local=realtime.tts.name if self.voice.fast() else 'Qwen3' if qwen_tts._up else 'Piper',company='Microsoft' if ms else 'Fish Audio'))

    async def watch_game(self,now):
        """Called every few seconds with the running game, or None."""
        old = team.game
        if old and (not now or now[0]!=old[0] or abs(now[1]-old[1])>5):
            games.save(old[0],old[1],time.time())
        if (now and now[0])==(old and old[0]):
            team.game = now
            return
        team.game = now
        if now:
            await self.emit('log','Game started · '+now[0])
            activity.event('gaming','game started')
            if self.auto_gaming and not team.gaming:
                self.own_gaming = team.gaming = True
                await self.emit('log','Gaming mode on. The performance settings control the brain.')
        else:
            await self.emit('log','Game closed · '+old[0])
            activity.event('gaming','game closed')
            # Leave gaming mode alone if the user switched it on.
            if self.own_gaming:
                team.gaming = False
                await self.emit('log','Gaming mode off.')
            self.own_gaming = False

    async def show_reminders(self):
        await self.emit('reminders',reminders.items())

    async def remind(self,row):
        # A briefing that comes late would only repeat old news, so it is just announced.
        fresh = row['kind']=='briefing' and time.time()-row['due']<1800
        text = await briefing.text() if fresh else reminders.message(row)
        await self.emit('reminder',text)
        self.voice.quiet = False
        self.speak_local(text)
        return text

    async def announce(self,text,private=True):
        await self.emit('log',text[:300])
        await self.emit('reminder',text)
        self.voice.quiet = False
        (self.speak_local if private else self.speak)(text)
        if gcal.asked_now() or eyes.asked_now() and eyes.pending['question']==text:
            self.asked = time.monotonic(),text
            if self.far:
                pass                       # he answers there by writing
            elif self.where=='phone':
                phone.mirror('ask',True,'phone')
            else:
                self.voice.expect()

    async def show_task(self,data):
        await self.emit('task',data)

    async def interrupt(self,reason='Stop'):
        if reason!='new command':
            gcal.drop()
        self.voice.input_version+=1
        self.voice.stop()
        if 'stop' in reason.lower() and phone.lines:
            phone.mouth.hush()              # the phone says the same sentences
            phone.mirror('hush',None,'phone')
        if self.task and not self.task.done():
            self.task.cancel(reason)
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            await self.emit('log','Stopped. Actions already started may finish.')

    # ---- the open webcam ----

    def free(self):
        """Nobody is talking or working, so a remark about the camera disturbs nothing."""
        return not (self.busy or self.gate.pending or self.task and not self.task.done() or self.voice.playing or self.recording)

    async def say(self,text):
        """Something that the camera showed: spoken like other private things."""
        await self.emit('reminder',text)
        self.voice.quiet = False
        self.speak_local(text)

    # Money and deletion need a click or a spoken yes. A hand can be seen wrongly.
    CLICK = re.compile(r'(?<![a-z])(?:pay|payment|buy|purchase|order|check ?out|delete|remove|erase|forget_everything|transfer|donate|bid|subscribe|go live|stream|kj\u00f8p|betal|slett)',re.I)
    async def arm(self,card,on):
        """Pause a card, or go on with it: all its tools together, and what runs for it at this moment."""
        for name in card.tools:
            if name in tools:
                activity.save('plugin:'+name,on)
                (registry.disabled.discard if on else registry.disabled.add)(name)
        activity.event('armory',card.id+(' / on' if on else ' / paused'))
        if card.id=='telegram':
            await telegram_bot.stop()
            if on:
                telegram_bot.start()
                for _ in range(20):                  # so the card can say at once that it is there again
                    if telegram_bot.on():
                        break
                    await asyncio.sleep(.1)
        elif card.id=='phone':
            activity.save('phone',on)
            trouble = await phone.open_door() if on else await phone.close_door()
            if trouble:
                await self.emit('log','Phone · '+trouble)
        elif not on:
            if card.id=='webcam':
                await webcam_vision.close_camera()
            elif card.id=='web_agent':
                if hasattr(sys.modules.get('jarvis_plugin_browser_agent'), 'halt'): await sys.modules['jarvis_plugin_browser_agent'].halt()
            elif card.id=='studio':
                await sys.modules['jarvis_plugin_simulation_studio'].halt()
            elif card.id=='coach':
                await sys.modules['jarvis_plugin_video_coach'].halt()
        await self.emit('catalog',registry.catalog())
        await self.emit('armory',await asyncio.to_thread(armory.show))

    async def connect_card(self,card):
        """What + and re-connect do. Returns a sentence for the card."""
        if card.id in ('calendar','mail'):
            try:
                await gcal.connect(card.id)
                return "Google's page opens in Firefox. Approve it there."
            except gcal.Problem as exc:
                return str(exc)
        if card.id=='telegram' and armory.state(card)=='again':
            await telegram_bot.stop()
            telegram_bot.start()
            return 'Trying again. If it stays like this, run Telegram-Setup.cmd once more.'
        if card.id=='obs' and armory.state(card)=='again':
            return 'Open OBS Studio on this PC. Maya finds it by herself.'
        if card.id=='obsidian' and armory.state(card)=='again':
            return 'The folder of your vault is not there. Is its drive connected?'
        return card.how

    clipped = -99            # when a thumb saved the last replay
    async def sign(self,action,held):
        """A hand sign that was held long enough. held: seconds that the hand was up."""
        up,studio = time.monotonic()-held,sys.modules['jarvis_plugin_obs_tools']
        await self.emit('log','Hand sign · '+action.removeprefix('say:'))
        if action=='interrupt':
            await self.interrupt()
            if '--no-hotkeys' not in sys.argv:
                self.voice.push()
        elif action=='mic':
            now = not self.voice.enabled
            await self.receive('micSet',now)
            await self.emit('log','Microphone '+('on' if now else 'off')+' by hand sign.')
        elif action=='describe':
            if not self.gate.pending and not self.busy:
                await self.receive('question','What am I holding?')
        elif action=='approve':
            # Only a hand that went up after the question counts, so an old thumb never answers a new question.
            if self.gate.pending:
                if up<self.gate.since:
                    return
                if self.CLICK.search(self.gate.what):
                    return await self.emit('log','For this one, click Allow once yourself.')
                self.gate.resolve(self.gate.pending[0],True)
            elif (gcal.waiting() or eyes.waiting() or tasks.waiting()) and up>=self.asked[0]:
                if self.CLICK.search(self.asked[1]):
                    return await self.say('For this one I need to hear a yes.')
                await self.receive('question','Yes')
            elif not (gcal.waiting() or eyes.waiting() or tasks.waiting()) and (team.game or team.gaming or studio.status.get('live')) and studio.status.get('on'):
                # Nothing to say yes to, while he plays or streams with OBS: keep this moment.
                await self.clip()
        elif action=='clip':
            await self.clip()
        elif action=='talk':
            if '--no-hotkeys' not in sys.argv:
                self.voice.push()
        elif action.startswith('say:'):
            # The user's own sentence, as if he typed it. Never while something waits for a yes: the sentence is no answer.
            words = action[4:].strip()
            if self.gate.pending or self.busy or gcal.waiting() or eyes.waiting() or tasks.waiting() or webcam_vision.RISKY.search(words):
                return await self.emit('log','Not now. Answer the question first.')
            await self.receive('question',words)

    async def clip(self):
        studio = sys.modules['jarvis_plugin_obs_tools']
        if time.monotonic()-self.clipped<8:
            return
        self.clipped = time.monotonic()
        await self.emit('log',await studio.obs_save_replay())
        sfx.play('done')

    def goes_on(self,text):
        """Robin only took a breath: she still thinks about the first half, and here comes the second. Then both are one sentence."""
        part,self.part = self.part,None
        if not part or not self.voice.open_talk() or time.monotonic()-part[1]>7 or self.gate.pending or self.busy or not (self.task and not self.task.done()):
            return ''
        if self.voice.speaking() or intent.task(part[0]) or hearing.urgent(part[0]) or hearing.urgent(text):
            return ''
        conversation.unsay('Robin',part[0])
        return part[0].rstrip(' .,?!')+' '+text

    async def meant(self,text):
        """Heard without "Hey Maya", shortly after she answered. Is it for her? The health log was asked before this."""
        if self.gate.pending or self.busy or self.task and not self.task.done():
            return False
        if (gcal.waiting() or eyes.waiting() or tasks.waiting()) and hearing.SHORT.fullmatch(text.strip()):
            await self.emit('log','Say "Hey Maya" before your answer to this question.')       # a game can say yes too
            return False
        last = next((r[1] for r in reversed(self.scroll) if r[0]=='jarvis' and r[1]),'')
        sure = conversation.for_her(text,last)
        noisy = stage.live() or team.game or team.gaming
        if sure is False or sure and (not noisy or conversation.REPLY.fullmatch(text.strip(' .!?,')) or re.search(r'\bmaya\b',text,re.I)):
            return bool(sure)
        return await conversation.judge(text,last)

    async def emergency(self):
        """Before everything else, also in the middle of an action or a question. The health log is not touched by it."""
        stage.hush()
        self.voice.stop()
        events.tell('stop')
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self.interrupt('spoken stop'),3)
        told = await emergency.stop()
        await self.emit('start','')
        await self.emit('token',told)

    async def privacy(self,on):
        """Not spoken: viewers would hear it. OBS is asked in a thread, and she is silent before that."""
        if on:
            self.voice.stop()
        told = await asyncio.to_thread(guard.privacy,on)
        await self.emit('start','')
        await self.emit('token',told)

    async def receive(self,kind,data):
        if kind in ('speech','question') and emergency.asked(data[1] if kind=='speech' else data):
            return await self.emergency()
        if kind in ('speech','question') and (hidden := guard.asked(data[1] if kind=='speech' else data)) is not None:
            await self.emit('start','')
            await self.emit('token','Privacy mode was removed. Use Quiet or Emergency stop. OBS stays unchanged.')
            return
        if kind=='over':                       # Robin talked into her line, and she did not stop for it
            return await desk.over(self,*data)
        if kind=='heardin':
            return desk.clock.add('hear',data)
        if kind in ('speech','question') and (desk.private or desk.deaf and kind=='speech'):
            words = data[1] if kind=='speech' else data
            if isinstance(words,str) and words.strip() and not hearing.urgent(words) and desk.weight(words)!=desk.CRITICAL:
                if kind=='speech' and data[0]!=self.voice.input_version:
                    return
                if desk.private:               # not a word of it goes through the show, the log or the memory
                    self.voice.unasked = None
                    return await desk.whisper(words)
                if desk.AGAIN.fullmatch(words.strip(' .!')):
                    self.voice.unasked = None
                    await desk.undeafen()
                    return await self.emit('log','I hear you again.')
                self.voice.unasked = None
                activity.event('hearing','not answered / talk to viewers is on')
                return desk.note_robin(words,'you talk to the viewers')
        if kind=='speech' and data[0]==self.voice.input_version:
            desk.heard(data[1])
        if kind=='speech' and desk.weight(data[1])==desk.CRITICAL and data[0]==self.voice.input_version and (self.voice.playing or self.voice.speaking()) and not teach_mode.recorder:
            self.voice.unasked = None
            return await desk.hush(self)
        if kind=='speech' and self.voice.unasked and data==self.voice.unasked:
            self.voice.unasked = None
            if whole := self.goes_on(data[1]):
                data = data[0],whole
            elif not await self.meant(data[1]):
                return
        if kind in ('speech','question') and stage.live():
            words = data[1] if kind=='speech' else data
            if isinstance(words,str) and banter.QUIET.fullmatch(words.strip(' .!?')) and (kind=='question' or data[0]==self.voice.input_version):
                # At once, without an answer
                await self.interrupt('spoken stop')
                self.voice.quiet = True
                small = stage.find('small_talk')
                if small:
                    small.rest()
                return await self.emit('log','Quiet.')
        if kind=='barge':
            if data==self.voice.input_version and not self.busy and not self.gate.pending:
                self.voice.quiet=True
                self.voice.stop()
        elif kind in ('speech','question'):
            async with self.command_lock:
                if kind=='speech':
                    version,data=data
                    if version!=self.voice.input_version:
                        return
                if not isinstance(data,str) or not data.strip():
                    return
                if self.gate.pending or self.busy:
                    return await self.emit('log','Finish the current action or use Stop first.')
                if kind=='speech':
                    phrase=re.sub(r'[^\w ]','',data.lower()).strip()
                    if phrase in ('stop','cancel','stop talking','be quiet','never mind') and not (teach_mode.recorder and phrase in ('stop','cancel','never mind')):
                        talking = self.voice.playing or self.voice.speaking()
                        await self.interrupt('spoken stop')
                        if stage.live() and stage.find('small_talk'):
                            self.voice.quiet = True
                            stage.find('small_talk').rest()
                        if not talking:
                            if hasattr(sys.modules.get('jarvis_plugin_browser_agent'), 'halt'): await sys.modules['jarvis_plugin_browser_agent'].halt()
                            await sys.modules['jarvis_plugin_simulation_studio'].halt()
                        return
                    if (len(phrase.split())>=4 and asyncio.get_running_loop().time()-self.last_voice_time<3
                            and phrase in re.sub(r'[^\w ]','',self.last_spoken)):
                        return await self.emit('log','Ignored likely speaker echo.')
                await self.interrupt('new command')
                self.voice.quiet=False
                stage.hush(0)
                self.part = (data.strip(),time.monotonic()) if kind=='speech' else None
                self.where,self.far='pc',None
                phone.mouth.hush()
                self.task=asyncio.create_task(self.turn(data.strip()[:4000],'voice' if kind=='speech' else 'typed'))
                asked = events.begin('question')
                self.task.add_done_callback(lambda task:events.end(asked,'stopped' if task.cancelled() else 'done'))
        elif kind=='interrupt':
            talking = self.voice.playing
            await self.interrupt()
            if not talking:                        # the first Stop is for his voice, the next one for the window
                if hasattr(sys.modules.get('jarvis_plugin_browser_agent'), 'halt'): await sys.modules['jarvis_plugin_browser_agent'].halt()
                await sys.modules['jarvis_plugin_simulation_studio'].halt()
        elif kind=='mediaStop':
            await sys.modules['jarvis_plugin_video_coach'].halt()
        elif kind=='studio' and isinstance(self.ws,window.Wire):
            from Brain import studio
            try:
                result = studio.panel(data)
            except Exception:
                result = dict(error=True)
            await self.ws.send('studio',result)
        elif kind=='learning' and isinstance(self.ws,window.Wire):
            try:
                result = await asyncio.to_thread(sys.modules['jarvis_plugin_maya_self_learning'].panel,data)
            except Exception as exc:
                activity.event('learning page',type(exc).__name__)
                result = dict(error=True)
            await self.ws.send('learning',result)
        elif kind=='control' and isinstance(self.ws,window.Wire):
            work = asyncio.create_task(control_page(self,data))      # a check takes seconds, and Stop does not wait for it
            _page_jobs.add(work)
            work.add_done_callback(_page_jobs.discard)
        elif kind=='playground' and isinstance(self.ws,window.Wire):
            work = asyncio.create_task(play_page(self,data))
            _page_jobs.add(work)
            work.add_done_callback(_page_jobs.discard)
        elif kind=='memoryPage' and isinstance(self.ws,window.Wire):
            import memory_page
            try:
                result = await asyncio.to_thread(memory_page.panel,data)
            except Exception as exc:
                activity.event('memory page',type(exc).__name__)
                result = dict(closed='My memory could not be read.')
            await self.ws.send('memoryPage',result)
        elif kind=='deskSet' and isinstance(self.ws,window.Wire):
            work = asyncio.create_task(desk.receive(data))          # OBS may take its time. Stop and the health log do not wait for it
            _page_jobs.add(work)
            work.add_done_callback(_page_jobs.discard)
        elif kind=='streamSet' and isinstance(data,dict) and len(data)==1 and isinstance(self.ws,window.Wire):
            await stream_page(self,data)
        elif kind=='modeSet' and data in window.MODES:
            window.switch(self,data)
        elif kind=='careSeen':
            import quiet_answer
            quiet_answer.seen(data)
        elif kind=='coverSet':
            await window.cover(data)
        elif kind=='push':
            self.voice.push()
        elif kind=='guardSet' and data in ('quiet','emergency'):
            if data=='emergency':
                await self.emergency()
            elif data=='quiet':
                guard.quiet()
                self.voice.stop()
        elif kind=='micSet':
            activity.save('mic',bool(data))
            self.voice.mic(bool(data))
        elif kind=='outputSet':
            activity.save('output',bool(data))
            self.voice.output = bool(data)
            if not data:
                self.voice.stop()
            await self.emit('output',bool(data))
        elif kind=='catalogSet' and isinstance(data,dict) and data.get('name') in tools and type(data.get('enabled')) is bool:
            name,on = data['name'],data['enabled']
            activity.save('plugin:'+name,on)
            (registry.disabled.discard if on else registry.disabled.add)(name)
            activity.event(name,'enabled' if on else 'disabled')
            await self.emit('catalog',registry.catalog())
        elif kind=='armoryGet':
            await self.emit('armory',await asyncio.to_thread(armory.show))
        elif kind=='armorySet' and isinstance(data,dict) and data.get('id') in armory.BY and type(data.get('on')) is bool:
            await self.arm(armory.BY[data['id']],data['on'])
        elif kind=='armoryConnect' and isinstance(data,str) and data in armory.BY:
            await self.emit('armory',await asyncio.to_thread(armory.show,(data,await self.connect_card(armory.BY[data]))))
        elif kind=='autoSet' and isinstance(data,dict) and data.get('name') in registry.CAN_RUN and type(data.get('auto')) is bool:
            name,on = data['name'],data['auto']
            activity.save('auto:'+name,on)
            (registry.auto.add if on else registry.auto.discard)(name)
            activity.event(name,'runs without asking' if on else 'asks first')
            await self.emit('catalog',registry.catalog())
        elif kind=='autoGaming' and type(data) is bool:
            self.auto_gaming = data
            activity.save('auto_gaming',data)
            await self.emit('autoGaming',data)
        elif kind in ('reminderGet','reminderDelete'):
            if kind=='reminderDelete' and type(data) is int:
                reminders.remove(data)
            await self.show_reminders()
        elif kind in ('memoryGet','memoryDelete','memoryClear','memorySet','learnedDelete'):
            if kind=='memoryDelete' and type(data) is int:
                memory.delete(data)
            elif kind=='memoryClear' and data is True:
                memory.clear()
                learned.clear()
            elif kind=='learnedDelete' and isinstance(data,dict):
                learned.drop(str(data.get('category')),str(data.get('key')))
            elif kind=='memorySet' and type(data) is bool:
                memory.on = data
                activity.save('memory',data)
            await self.emit('memories',dict(on=memory.on,items=memory.open_now(),learned=[r for r in learned.rows() if r['category']!='preferences' or discreet.may(r['value'])]))
        elif kind in ('signsGet','signsSet','signsReset'):
            wrong = ''
            try:
                if kind=='signsReset' and data is True:
                    webcam_vision.reset()
                elif kind=='signsSet' and isinstance(data,dict):
                    if 'rest' in data:
                        if type(data['rest']) in (int,float):
                            webcam_vision.keep(dict(webcam_vision.chosen(),rest=min(10.,max(.5,float(data['rest'])))))
                    else:
                        action = data.get('action')
                        webcam_vision.change(data.get('sign'),'say:'+str(data.get('text') or '') if action=='say' else action,data.get('hold'))
            except (webcam_vision.Problem,OSError) as exc:
                wrong = str(exc) if isinstance(exc,webcam_vision.Problem) else 'I could not save that.'
            await self.emit('signs',dict(webcam_vision.signs(),wrong=wrong,sign=data.get('sign','') if isinstance(data,dict) else ''))
        elif kind=='webcamClose':
            await webcam_vision.close_camera()
        elif kind=='visualizerClose' and type(data) in (int,str):
            visual.out.set(self.emit)
            await visual.close(data)
        elif kind=='streamFailed' and isinstance(data,dict):
            now = tiktok.current
            if now and data.get('id')==now['id']:
                more = await tiktok.another(now,re.sub(r'[^\w ./:-]','',str(data.get('why','')))[:70])
                await self.emit('stream_source',dict(id=now['id'],kind=now['source']['kind'] if more else ''))
        elif kind=='visualizerSave' and type(data) is int:
            try:
                text = await asyncio.to_thread(visual.save,data)
            except Exception as exc:
                text = 'I could not save it: '+str(exc)[:120]
            await self.emit('visualizerSaved',dict(id=data,text=text))
        elif kind=='taskStop':
            if tasks.current and tasks.current.state=='running':
                await tasks.stop('Stopped on the page')
            elif tasks.current:
                tasks.current = None
                await tasks.refresh()
        elif kind in ('phoneGet','phonePair','phoneRemove','phoneSet'):
            if kind=='phoneRemove' and isinstance(data,str):
                phone.remove(data)
            elif kind=='phoneSet' and type(data) is bool:
                activity.save('phone',data)
                trouble = await phone.open_door() if data else await phone.close_door()
                if trouble:
                    await self.emit('log','Phone · '+trouble)
            await self.emit('phone',await asyncio.to_thread(phone.status,kind=='phonePair'))
        elif kind=='heard':
            activity.event('hearing',data)
        elif kind=='teamSet' and isinstance(data,dict) and data.get('id') in team.BOTS and data['id']!='jarvis' and type(data.get('enabled')) is bool:
            bot,on = data['id'],data['enabled']
            activity.save('bot:'+bot,on)
            (team.disabled.discard if on else team.disabled.add)(bot)
            activity.event(bot,'enabled' if on else 'disabled')
            await self.emit('team',team.catalog())
        elif kind=='resultReply':
            self.results.receive(data)
        elif kind=='events':
            await self.emit('events',activity.recent())
        elif kind in ('journalGet','journalSet','journalClear'):
            if kind=='journalSet' and type(data) is bool:
                self.save_turns=data
                self.generation+=1
                activity.save('transcripts',data)
                await self.emit('journalSetting',data)
            elif kind=='journalClear' and data is True:
                self.generation+=1
                journal.clear()
                chronicle.clear()
            await self.emit('journalRows',journal.open_now())
        elif kind=='fishSet' and type(data) is bool:
            if realtime.tts.ready():
                # Between the fast voice of this PC and the cloud voice. The cloud voice stays the second choice when the fast one fails.
                self.voice.realtime = not data
                activity.save('realtime',not data)
            if not data and realtime.tts.ready():
                self.voice.stop()
                await self.emit('log',realtime.tts.name+' speaks, on this PC.')
            elif data and not self.voice.key:
                await self.emit('log','Run Ryan-Setup.cmd in the setup folder, then restart.')
            else:
                self.voice.stop()
                self.voice.fish=data
                activity.save('fish',data)
                await self.emit('log',(ms_tts.NAME+' enabled. Spoken replies go to Microsoft'+('.' if self.voice.private else ', except private ones.') if self.voice.service=='microsoft' else 'Fish Audio enabled. Spoken replies go to Fish Audio.') if data else 'Piper enabled. Speech stays local.')
            await self.show_provider()
        elif kind=='spoken':
            activity.event('voice',data)
            now = bool(qwen_tts._up),self.voice.fast()
            if now!=self.qwen:
                self.qwen = now             # the button says which local voice there is
                await self.show_provider()
        elif kind=='fishFallback':
            await self.show_provider()
            ms = self.voice.service=='microsoft'
            await self.emit('log',('Microsoft voice: ' if ms else 'Fish Audio: ')+data+'. Using Piper for this session.')
            activity.event('microsoft_voice' if ms else 'fish_audio','fallback to Piper'+(' / '+data[:60] if ms else ''))
        elif kind=='testVoice':
            self.voice.quiet=False
            if self.voice.output:
                self.voice.speak(f'At your service, {title()}. Voice output is ready.')
            else:
                await self.emit('log','Turn Voice on first.')
        elif kind=='decision' and isinstance(data,dict):
            self.gate.resolve(data.get('id'),data.get('allow'))
        elif kind in ('playing','log','level','mic','record','output','partial'):
            if kind=='record':
                self.recording = bool(data)
                events.end(self.heard)
                self.heard = events.begin('robin') if data else None
            await self.emit(kind,data)

    async def telemetry(self):
        stats = sys.modules['jarvis_plugin_system_stats']
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=2)) as client:
            beat = 0
            watch = stats.Watch()
            while True:
                if beat%4==0:
                    with contextlib.suppress(Exception):
                        await self.watch_game(await asyncio.to_thread(games.running))
                beat += 1
                info = await asyncio.to_thread(stats.snapshot)
                info.update(model=brains.model(),brain=brains.active[0],online=False,loaded=False,gaming=team.gaming,game=team.game[0] if team.game else '')
                try:
                    async with client.get(URL+'/api/ps',allow_redirects=False) as r:
                        models = (await r.json())['models']
                        stats.mine[:] = [(m['name'],(m.get('size_vram') or 0)/2**30) for m in models if m.get('size_vram')]
                        info.update(online=True,loaded=any(m['name']==brains.tagged(brains.model()) for m in models))
                except Exception:
                    stats.mine.clear()
                with contextlib.suppress(Exception):
                    info.update(await asyncio.to_thread(stats.gpu.reading))
                with contextlib.suppress(Exception):
                    import perf_center
                    perf_center.tick(info)
                resources.feel(info,team.game)
                desk.stats = info
                await self.emit('stats',info)
                for kind,text in watch.check(info):
                    activity.event('graphics card','too warm' if kind=='temp' else 'memory nearly full')
                    # Full memory is normal during a game, so then it is only written down. Heat is always said.
                    # His own models filling it is normal too: they stay loaded on purpose.
                    if stage.live():
                        await self.emit('log',text)                 # nothing for viewers
                    elif kind=='temp' or not team.game and not self.busy and sum(size for _,size in stats.mine)<6:
                        await self.announce(text,private=False)
                    else:
                        await self.emit('log',text)
                await asyncio.sleep(2)

_page_jobs = set()
async def stream_page(session,data):
    """The page "Stream" of the window: only looking, switching between scenes that are there, and her own picture."""
    import prepare_stream
    obs,send = sys.modules['jarvis_plugin_obs_tools'],session.ws.send
    (what,value), = data.items()
    async def look():
        now = await obs.refresh()
        from Brain import show_report
        await send('streamLook',dict(shows=show_report.page(),list=list(obs.scenes) if now.get('on') else [],now=now.get('scene',''),**window.overlay))
    async def work():
        if what=='check':
            await send('streamCheck',dict(running=True))
            await send('streamCheck',await prepare_stream.run())
            await look()
        elif what=='look':
            await look()
        elif what=='scene' and value in obs.scenes:
            await asyncio.to_thread(lambda:obs.ask('SetCurrentProgramScene',sceneName=value))
            await look()
        elif what=='test':
            from twitch_chat import Event
            await send('streamLook',dict(tested=window.card(Event('raid','Test viewer',amount=12),True)))
            window.public_card('follow','Test viewer',test=True)
            window.public_card('follower_goal',current=820,target=1000,test=True)
        elif what=='board_test':
            window.sample()
        elif what in ('subs','lines','cards','board') and type(value) is bool:
            await window.show_overlay(**{what:value})
            await look()
        elif what=='fix' and value in ('mic','voice','room','brain','privacyOff'):
            await prepare_stream.repair(value,session)
            await send('streamCheck',dict(running=True))
            await send('streamCheck',await prepare_stream.run())
    async def safe():
        try:
            await work()
        except obs.Problem as exc:
            await session.emit('log',str(exc))
        except Exception as exc:
            activity.event('stream page',type(exc).__name__)
            await send('streamCheck',dict(running=False))
    job = asyncio.create_task(safe())             # Stop and the health log don't wait for OBS
    _page_jobs.add(job)
    job.add_done_callback(_page_jobs.discard)

active = None
present = None       # the session of the open page
missed = []          # went off while no page was open

class Nobody:
    """Stands in for the page while only the phone is connected."""
    closed = False
    scroll = ()
    async def send_json(self,data):
        pass

quiet = None         # the session without a page, for the phone
kept = None          # (time, memory, history, scroll) to go on with when the page opens or closes
async def for_phone():
    """The one conversation: that of the open page, or one without a page."""
    global quiet
    if present:
        return present
    if quiet is None:
        quiet = Session(Nobody())
        quiet.where = 'phone'
        carry(quiet)
        await quiet.restore(prefs_only=True)
        gcal.tell = tasks.tell = quiet.announce
        tasks.show = quiet.show_task
        while tasks.later:
            await quiet.announce(*tasks.later.pop(0))
    return quiet

async def control_page(session,data):
    """The Live Control Center. Only the window on this PC comes here."""
    import live_parts
    try:
        result = await live_parts.panel(data)
    except Exception as exc:
        activity.event('live control',type(exc).__name__)
        result = dict(error=True)
    await session.ws.send('control',result)
async def play_page(session,data):
    """The playground, the Request Center and Discord. Only the window on this PC comes here, and only here Robin says yes to a wish."""
    import playground
    try:
        result = await playground.panel(data)
    except Exception as exc:
        activity.event('playground',type(exc).__name__)
        result = dict(said='That did not work.')
    await session.ws.send('played',result)
def leave(session):
    global kept
    kept = time.time(),session.memory,session.history,session.scroll

def carry(session):
    """Go on with the same conversation on the other device, or in the window that loaded itself again."""
    import live_update
    if kept and (time.time()-kept[0]<900 and (phone.runner or telegram_bot.on()) or time.time()-live_update.page_at<30):
        session.memory,session.history,session.scroll = kept[1:]

async def ring(app):
    """Runs as long as JARVIS does, also when the page is closed."""
    shown = None
    while True:
        try:
            for row in reminders.take_due():
                activity.event(row['kind'],'went off')
                await asyncio.to_thread(reminders.notify,reminders.message(row),row['kind'] in ('timer','alarm'))
                there = present or (quiet if phone.lines or quiet and quiet.far else None)
                text = await there.remind(row) if there else None
                if not there:
                    missed.append(row)
                if not (there and there.far):          # otherwise it was sent there already
                    task = asyncio.create_task(telegram_bot.safely(reminders.to_telegram(row,text)))
                    telegram_bot.jobs.add(task)
                    task.add_done_callback(telegram_bot.jobs.discard)
            now = [(r['id'],r['due']) for r in reminders.items()]
            if present and (present,now)!=shown:
                await present.show_reminders()
                shown = present,now
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print('Reminder problem:',type(exc).__name__)
        await asyncio.sleep(.5)

async def connect(request):
    global active,present,quiet
    if request.headers.get('Origin')!=ORIGIN or request.host!=ORIGIN[7:]:
        raise web.HTTPForbidden()
    for _ in range(20):              # from one window to the other: the first one is just closing
        if active is None:
            break
        await asyncio.sleep(.1)
    if active is not None:
        raise web.HTTPConflict()
    ws = web.WebSocketResponse(heartbeat=20,max_msg_size=16384)
    active = ws
    session = poll = studio = None
    try:
        await ws.prepare(request)
        if quiet:
            leave(quiet)
            await quiet.interrupt('new command')
            quiet.voice.close()
            quiet = None
        classic = 'classic' in request.query       # the page of 3.1, for the panels that have no place in the new window yet
        wire = window.Wire(ws)
        session = Session(window.Classic(ws) if classic else wire)
        carry(session)
        if classic:
            window.now.mode = None              # tell it at once whether others look
            window.page = session.ws
            await window.tell_mode()
        else:
            prefs = activity.preferences()
            await wire.hello('' if title()=='Sir' else title(),bool(prefs.get('mic',False)),bool(prefs.get('output',True)))
            window.page = wire
        await session.restore()
        brains.tell = session.emit
        if brains.active[0]=='standard':
            await brains.begin()
        else:
            await brains.show()
        activity.event('session','connected')
        present = session
        with contextlib.suppress(Exception):       # the voice that Robin chose comes back after a start
            sys.modules['jarvis_plugin_lumi_switch'].opened()
        gcal.tell = tasks.tell = session.announce
        tasks.show = session.show_task
        with contextlib.suppress(Exception):       # what she says by herself in quiet moments
            sys.modules['jarvis_plugin_small_talk'].begin()
        webcam_vision.host = sys.modules['jarvis_plugin_video_coach'].host = sys.modules['jarvis_plugin_simulation_studio'].host = session
        await tasks.refresh()
        visual.current = visual.stream = None      # a new page starts without a card
        tiktok.stop()
        await session.emit('talkKey',spoken_key())
        await session.emit('tiktok_creators',dict(creators=tiktok_bookmarks.listing(),playing=''))
        while tasks.later:
            await session.announce(*tasks.later.pop(0))
        while missed:
            await session.remind(missed.pop(0))
        await session.emit('log',f'{len(team.BOTS)} chatbots · {len(tools)} tools registered · {brains.label()}')
        poll = asyncio.create_task(session.telemetry())
        obs = sys.modules['jarvis_plugin_obs_tools']
        obs.emit = session.emit
        try:
            guard.start(asyncio.get_running_loop(),session.emit,'--no-hotkeys' not in sys.argv)
        except Exception as exc:     # the page must open, and Prepare for stream shows it in red
            activity.event('guard','did not start / '+type(exc).__name__)
            await session.emit('log','My safety keys did not start. The buttons in the window still work. Restart me before you stream.')
        await session.emit('guard',guard.state())
        with contextlib.suppress(Exception):       # the link for LIVE Studio stands on the page Stream from the start
            await sys.modules['jarvis_plugin_maya_tiktok_host'].page()
            sys.modules['jarvis_plugin_maya_tiktok_host'].watch()
            sys.modules['jarvis_plugin_maya_self_learning'].watch()
        studio = asyncio.create_task(obs.watch())
        try:
            desk.start('--no-hotkeys' not in sys.argv)
        except Exception as exc:               # without this page she is as before
            activity.event('desk','did not start / '+type(exc).__name__)
        try:
            import live_parts
            import live_update
            loop = asyncio.get_running_loop()
            live_update.tell = lambda text,how,wire=wire:None if classic else loop.call_soon_threadsafe(lambda:asyncio.ensure_future(wire.send('control',dict(note=text,how=how))))
            live_update.start()
            live_parts.start()
            import signals
            signals.start()
        except Exception as exc:
            activity.event('live control','did not start / '+type(exc).__name__)
        try:
            import playground
            loop = asyncio.get_running_loop()
            playground.start(None if classic else lambda kind,data,wire=wire:loop.call_soon_threadsafe(lambda:asyncio.ensure_future(wire.send(kind,data))),ORIGIN)
        except Exception as exc:
            activity.event('playground','did not start / '+type(exc).__name__)
        if '--no-hotkeys' not in sys.argv:
            await asyncio.to_thread(session.voice.hotkeys)
        async for msg in ws:
            if msg.type==aiohttp.WSMsgType.TEXT:
                packet = json.loads(msg.data)
                if packet.get('kind') in ('careSeen','deskSet','studio','learning','control','playground','question','push','modeSet','coverSet','micSet','guardSet','streamSet','memoryPage','outputSet','interrupt','decision','events','catalogSet','armoryGet','armorySet','armoryConnect','teamSet','mediaStop','autoSet','autoGaming','memoryGet','memoryDelete','memoryClear','memorySet','learnedDelete','reminderGet','reminderDelete','webcamClose','signsGet','signsSet','signsReset','visualizerClose','visualizerSave','streamFailed','taskStop','phoneGet','phonePair','phoneRemove','phoneSet','testVoice','resultReply','fishSet','journalGet','journalSet','journalClear'):
                    await session.receive(packet['kind'],packet.get('data'))
    finally:
        await teach_mode.cancel()         # never watch without the page that shows it
        webcam_vision.host = sys.modules['jarvis_plugin_video_coach'].host = sys.modules['jarvis_plugin_simulation_studio'].host = None
        await webcam_vision.close_camera()
        if present is session:
            present = gcal.tell = tasks.tell = tasks.show = brains.tell = None
        if poll:
            poll.cancel()
        if studio:
            studio.cancel()
            obs.emit = None
        if session:
            session.voice.close()
            leave(session)
            await session.interrupt('HUD disconnected')
        if window.page and window.page.ws is ws:
            window.page = None
        active = None
    return ws

LABEL_STYLE = '\n#mayaVersion{position:fixed;right:10px;bottom:6px;z-index:5;font-size:11px;letter-spacing:.06em;opacity:.45;pointer-events:none}\n#mayaVersion a{pointer-events:auto;color:inherit}\n'
# The window has its own profile here, so what was chosen in the old one (mint, the nodes, the quality) is handed over once. What was chosen since then wins
LOOK_SCRIPT = "try{if(!localStorage.getItem('mayaLook')){localStorage.setItem('noctilux',JSON.stringify({...%s,...JSON.parse(localStorage.getItem('noctilux')||'{}')}));localStorage.setItem('mayaLook','1')}}catch(e){}\n"
def look_before():
    """The settings of the page from the installation before this one, else None."""
    try:
        kept = json.loads((places.STATE/'look.json').read_text('utf-8-sig'))
    except (OSError,ValueError):
        return None
    return {k:v for k,v in kept.items() if k in ('nodes','talk','local','quality','dens','fps') and isinstance(v,(bool,int,float,str))} if isinstance(kept,dict) else None

async def classic(request):
    raise web.HTTPFound('/classic/')

BOXES = ' '.join(f'http://localhost:{n}' for n in range(21320,21326))+' '+' '.join(f'http://127.0.0.1:{n}' for n in range(21320,21326))       # what Maya built, see play_server.py
async def asset(request):
    if request.host!=ORIGIN[7:]:
        raise web.HTTPForbidden()
    name = request.path[1:] or 'index.html'
    new = name in ('index.html','style.css','app.js')
    if not new:
        name = name.removeprefix('classic/') or 'index.html'
        if not request.path.startswith('/classic/') or name not in ('index.html','style.css','hud.js','vendor/hls.min.js','vendor/mpegts.js') or not (INTERFACE/'hud'/name).is_file():
            raise web.HTTPNotFound()
    headers = {
        'Content-Security-Policy':"default-src 'self'; connect-src 'self' "+ORIGIN.replace('http:','ws:')+"; frame-ancestors 'none'; object-src 'none'; img-src 'self' data: "+BOXES+"; frame-src "+BOXES+"; media-src 'self' blob:",
        'X-Content-Type-Options':'nosniff',
        'Cache-Control':'no-store'}
    if new:
        return web.FileResponse(INTERFACE/'maya4'/name,headers=headers)
    # Which version this is, as a small label. The files of the page stay as they are
    if name=='index.html':
        page = (INTERFACE/'hud'/name).read_text(encoding='utf-8-sig').replace('<title>Maya • Local console',f'<title>Maya • {places.VERSION}',1)
        page = page.replace('href="/style.css"','href="/classic/style.css"').replace('src="/hud.js"','src="/classic/hud.js"').replace('<link rel="stylesheet"','<link rel="icon" href="data:,"><link rel="stylesheet"',1)
        return web.Response(text=page.replace('</body>',f'<div id="mayaVersion" aria-label="version">Maya {places.VERSION}. <a href="/">Back to the new window</a></div></body>',1),content_type='text/html',headers=headers)
    if name=='style.css':
        return web.Response(text=(INTERFACE/'hud'/name).read_text(encoding='utf-8-sig')+LABEL_STYLE,content_type='text/css',headers=headers)
    if name=='hud.js':
        code = (INTERFACE/'hud'/name).read_text(encoding='utf-8-sig').replace("location.host+'/ws')","location.host+'/ws?classic=1')").replace('/vendor/','/classic/vendor/')
        old = look_before()
        return web.Response(text=(LOOK_SCRIPT%json.dumps(old) if old else '')+code,content_type='text/javascript',headers=headers)
    return web.FileResponse(INTERFACE/'hud'/name,headers=headers)

async def live(request):
    """The live stream for the player on the page. Only the page itself, and only the stream that is open now."""
    if request.host!=ORIGIN[7:] or request.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':
        raise web.HTTPForbidden()
    now = tiktok.current
    if not now or not secrets.compare_digest(request.match_info['key'],now['id']):
        raise web.HTTPNotFound()
    if request.match_info['name']!='live.flv':
        try:
            kind,data = await asyncio.to_thread(tiktok.part,now,request.match_info['name'],request.query.get('n',''))
        except KeyError:
            raise web.HTTPNotFound()
        except (OSError,ValueError) as exc:
            activity.event('tiktok video',request.match_info['name'][:12]+' / '+str(exc)[:60])
            raise web.HTTPBadGateway()
        return web.Response(body=data,headers={'Content-Type':kind,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    answer = web.StreamResponse(headers={'Content-Type':'video/x-flv','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    await answer.prepare(request)
    with contextlib.suppress(OSError):         # the page or the creator stopped
        async with contextlib.aclosing(tiktok.pieces(now)) as pieces:
            async for piece in pieces:
                await answer.write(piece)
    return answer

async def webcam(request):
    """The small live picture. Only for the page itself, and only while this camera is open."""
    if request.host!=ORIGIN[7:] or request.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':
        raise web.HTTPForbidden()
    cam = webcam_vision.camera
    if not cam or not secrets.compare_digest(request.match_info['key'],cam.key):
        raise web.HTTPNotFound()
    after = request.query.get('after','0')
    at,data = await cam.picture(int(after) if after.isdigit() and len(after)<12 else 0)
    if not webcam_vision.on():
        raise web.HTTPNotFound()
    return web.Response(status=200 if data else 204,body=data,headers={'Content-Type':'image/jpeg','X-Number':str(at),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

async def dropped(request):
    """A video or sound file that the user drops on his own page. It is written to a folder for temporary files, in pieces."""
    if request.headers.get('Origin')!=ORIGIN or request.host!=ORIGIN[7:] or request.headers.get('X-Jarvis')!='1' or present is None:
        raise web.HTTPForbidden()
    size = request.headers.get('Content-Length','')
    status,answer = await sys.modules['jarvis_plugin_video_coach'].receive(request.query.get('name',''),int(size) if size.isdigit() and len(size)<15 else 0,request.content.iter_chunked(1<<20))
    return web.json_response(answer,status=status)

async def media(request):
    """The recording for the player on the card. Only the page itself, and only the last one."""
    if request.host!=ORIGIN[7:] or request.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':
        raise web.HTTPForbidden()
    coach = sys.modules['jarvis_plugin_video_coach']
    now = coach.served
    if not now or not secrets.compare_digest(request.match_info['key'],now['key']) or not now['path'].is_file():
        raise web.HTTPNotFound()
    return web.FileResponse(now['path'],headers={'Content-Type':coach.KINDS[now['path'].suffix.lower()],'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

async def studio(request):
    """A page that the coding model wrote. The headers seal it off from Jarvis."""
    if request.host!=ORIGIN[7:]:
        raise web.HTTPForbidden()
    found = await asyncio.to_thread(sys.modules['jarvis_plugin_simulation_studio'].served,request.match_info['name'])
    if not found:
        raise web.HTTPNotFound()
    return web.Response(body=found[0].encode('utf-8'),content_type='text/html',headers=found[1])

async def studio_beat(request):
    """That page says if it works, and hears which version is the newest. Nothing else goes either way."""
    if request.host!=ORIGIN[7:]:
        raise web.HTTPForbidden()
    answer = await asyncio.to_thread(sys.modules['jarvis_plugin_simulation_studio'].beat,request.match_info['key'].removesuffix('.js'),request.query)
    if not answer:
        raise web.HTTPNotFound()
    return web.Response(body=answer.encode(),content_type='text/javascript',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

async def cleanup(app):
    await sys.modules['jarvis_plugin_simulation_studio'].halt()
    await sys.modules['jarvis_plugin_video_coach'].close()
    if hasattr(sys.modules.get('jarvis_plugin_browser_agent'), 'close'): await sys.modules['jarvis_plugin_browser_agent'].close()
    await webcam_vision.close_camera()
    await godseye.close_eye()
    await phone.close_door()
    with contextlib.suppress(Exception):
        import companion
        await companion.close_door()
    await telegram_bot.stop()
    await tasks.stop('Maya closes')
    if active is not None:
        await active.close()
    await sys.modules['jarvis_plugin_web_search'].shutdown()
    with contextlib.suppress(Exception):
        import play_discord
        import play_maker
        import play_server
        play_maker.stop('Maya closes')
        await play_discord.disconnect()
        await asyncio.to_thread(play_server.close)

def build():
    discover()
    app = web.Application()
    app.router.add_get('/ws',connect)
    app.router.add_get('/ws/stream',window.stream)
    app.router.add_get('/classic',classic)
    app.router.add_get('/stream/{key}/{name}',live)
    app.router.add_get('/webcam/{key}',webcam)
    app.router.add_get('/media/{key}',media)
    app.router.add_post('/media',dropped)
    app.router.add_get('/studio/beat/{key}',studio_beat)
    app.router.add_get('/studio/{name}',studio)
    app.router.add_get('/{asset:.*}',asset)
    app.on_shutdown.append(cleanup)
    async def start(app):
        chronicle.on = True
        asyncio.create_task(asyncio.to_thread(chronicle.digest))
        app['ring'] = asyncio.create_task(ring(app))
        await asyncio.to_thread(sys.modules['jarvis_plugin_video_coach'].leftovers)
        with contextlib.suppress(Exception):
            await asyncio.to_thread(organizer.again)
        phone.get_session = telegram_bot.get_session = for_phone
        telegram_bot.recent = lambda:next((text for who,text in reversed((present or quiet or Nobody).scroll) if who=='jarvis' and text.strip()),'')
        if activity.preferences().get('plugin:send_telegram_alert',True):
            telegram_bot.start()
        with contextlib.suppress(Exception):       # the line for the private call, only when Robin switched it on
            import companion
            await companion.begin()
        if activity.preferences().get('phone',False):
            trouble = await phone.open_door()
            print('Phone:',trouble or 'https://'+phone.place)
    async def stop(app):
        app['ring'].cancel()
        with contextlib.suppress(Exception):
            sys.modules['jarvis_plugin_maya_self_learning'].close()
    import live_update
    live_update.begin()
    app.on_startup.append(start)
    app.on_startup.append(window.start)
    app.on_cleanup.append(window.stop)
    app.on_cleanup.append(stop)
    return app

def already():
    """Is JARVIS running already? Then a second one would only fail."""
    import urllib.request
    try:
        with urllib.request.urlopen(ORIGIN,timeout=3) as r:
            page = r.read(4000)
            return f'<title>Maya {places.VERSION}<'.encode() in page
    except OSError:
        return False

if __name__=='__main__':
    if already():
        print(f'Maya {places.VERSION} is already running. I opened her page. Close this window, the other one keeps working.')
        with contextlib.suppress(Exception):
            if '--no-open' not in sys.argv:
                subprocess.Popen(['cmd', '/c', 'start', '', 'chrome.exe', f'--app={ORIGIN}', f'--user-data-dir={places.DATA/"window"}', '--disable-popup-blocking', '--window-position=-1920,0', '--start-fullscreen'])
        sys.exit(0)
    import startup
    if not startup.check(URL,'--no-ask' not in sys.argv):
        sys.exit(3)
    try:
        app = build()
    except Exception as exc:
        startup.broken(exc,'--no-ask' not in sys.argv)
        sys.exit(1)
    async def launch(app):
        if '--no-open' not in sys.argv:
            asyncio.get_running_loop().call_later(.8, lambda: subprocess.Popen(['cmd', '/c', 'start', '', 'chrome.exe', f'--app={ORIGIN}', f'--user-data-dir={places.DATA/"window"}', '--disable-popup-blocking', '--window-position=-1920,0', '--start-fullscreen']))
    async def warm_whisper(app):
        import hearing
        asyncio.get_running_loop().run_in_executor(None, hearing.load)
    app.on_startup.append(warm_whisper)
    app.on_startup.append(launch)
    try:
        web.run_app(app,host='127.0.0.1',port=PORT)
    except Exception as exc:
        startup.broken(exc,'--no-ask' not in sys.argv)
        sys.exit(1)
    import live_update
    sys.exit(live_update.code())






