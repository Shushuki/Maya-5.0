"""Audio workers own blocking model calls. Only the asyncio thread touches the HUD."""
import queue
import asyncio
import conversation
import cutin
import desk
import engine
import fish_tts
import ms_tts
import qwen_tts
import realtime
import sfx
import sound_device
import speech_gate
from fish_key import read_key
import threading
import time
import hearing
import live
import os
import re
from collections import deque
from config import VOICE,env

def talk_key():
    """The key to talk, as pynput calls it. HOTKEY is the older name of the setting; F8 was its default."""
    if desk.get('talk'):           # chosen in Maya Studio
        return '' if desk.get('talk')=='none' else desk.get('talk')
    old = env('HOTKEY','').strip().lower()
    return env('TALK_KEY','').strip().lower() or (old if old not in ('','f8') else 'caps_lock')

def spoken_key():
    name = talk_key()
    if name.startswith('key:'):
        return name.split(':',3)[3]
    return name.upper() if re.fullmatch(r'f\d+',name) else name.replace('_',' ').title()

CAPS = 0x14         # the Caps Lock key talks, beside Mouse 4. 0x00 switches it off, as it was in the old Jarvis
class Voice:
    def __init__(self,post):
        self.post = post
        self.enabled = False
        self.key = ms_tts.load()
        self.service = 'microsoft' if self.key else 'fish'
        self.key = self.key or read_key()
        self.private = False     # the user let the Microsoft voice read private answers too
        self.fish = False
        self.renew = threading.Event()   # the microphone lets go for a moment, so that the list of devices can be read again
        self.lost = set()                # 'microphone', 'sound': worked before, and the device is gone now
        self.worked = set()
        self.output = False
        speech_gate.muted = lambda:not self.output      # the sound button counts for the anime voice too
        self.playing = False
        self.recording = False
        self.closed = threading.Event()
        self.trigger = threading.Event()
        self.audio = queue.Queue()
        self.epoch = 0
        self.input_version = 0
        self.protected = threading.Event()
        self.quiet = False
        self.asked = -99         # when he last asked something
        self.speaking = lambda:False                 # main.py puts in here whether her anime voice is heard, playing does not know about that one
        self.turned,self.heard_her,self.answering = -1e9,-1e9,False       # for the seconds in which he may go on without her name
        self.closing = False     # he ended the conversation, so this answer opens nothing
        self.unasked = None      # (version, words) that were heard without her name
        self.realtime = True     # use the voice of RealtimeTTS when it is there. The button on the page changes this
        self.echo = realtime.Echo()
        self.cut = None          # when somebody last broke in
        self.expected = None     # listen without the wake word after a question
        self.talked = -99        # when somebody last spoke for a moment, also without the wake word
        self.taking = -1e9       # until when words that went into her line may still be on their way, see desk.holding
        self.began = -99         # and when that began. A film in the room goes on and on, Robin does not
        self.open_talk = lambda:False                # main.py: is she in a show with Robin, where he may simply talk with her?
        self.cutin = cutin.CutIn()
        self.hear = None         # small talk listens along while it is being said, so she stops when the user begins
        self.reader = None
        self.listeners = []
        threading.Thread(target=self.speaker,daemon=True).start()

    def warm(self):
        realtime.tts.look_later()
        qwen_tts.look_later()
        if self.service=='microsoft' and self.key.get('edge') and self.fish and self.output:
            threading.Thread(target=ms_tts.warm,daemon=True).start()

    def mic(self,on):
        self.enabled = on
        if on and (not self.reader or not self.reader.is_alive()):
            self.reader = threading.Thread(target=self.listen,daemon=True)
            self.reader.start()
        if not on:
            self.trigger.clear()
        self.post('mic',on)

    def push(self):
        if self.protected.is_set():
            self.post('log','Finish the current action or use Stop first.')
            return
        self.mic(True)
        self.trigger.set()

    def invite(self,yes=True):
        """She answered, so for some seconds after her last word he may go on without "Hey Maya". False: not any more."""
        yes,self.closing = yes and not self.closing,False
        self.turned,self.answering = time.monotonic() if yes else -1e9,yes

    def window(self):
        """May he talk to her without her name now? Never while she speaks: she would hear herself."""
        mode,seconds = conversation.mode() if engine.three() else ('off',0)
        now = time.monotonic()
        if self.speaking() or self.playing or not self.audio.empty():
            self.heard_her = now
            if self.answering or self.open_talk():       # on a show with him, every line of hers is one that he may answer
                self.turned = now        # the seconds begin after her last word
            return False
        if now-self.heard_her<.35:
            return False
        self.answering = False
        return mode=='on' or mode=='auto' and now-self.turned<(max(45,seconds) if self.open_talk() else seconds)

    def overheard(self,stt,raw,version,over=False):
        """Write down what was said without her name. In a thread of its own, so the microphone goes on listening for "Hey Maya"."""
        try:
            import numpy as np
            begun = time.perf_counter()
            words = hearing.command(hearing.transcribe(stt,np.frombuffer(raw,np.int16).astype('float32')/32768) or '')
            self.post('heardin',time.perf_counter()-begun)
            if over:                 # into her line, and she goes on for now
                if words and self.enabled:
                    self.post('over',(version,words))
                return
            if words and self.enabled and version==self.input_version and (hearing.urgent(words) or not self.protected.is_set()):
                self.unasked = version,words
                self.post('speech',(version,words))
        except Exception as exc:
            self.post('heard','without her name / '+type(exc).__name__)
        finally:
            if over:
                self.taking = time.monotonic()+.3        # the loop needs a moment to take the words

    def talks_over(self,loud,speech):
        """In a show with Robin: does Robin talk into her line now? TALK_OVER=0 in .env turns it off."""
        if speech_gate.now is None or env('TALK_OVER','1')!='1' or self.protected.is_set():
            return False
        cut = self.cutin(loud,speech)            # it learns from every line of hers how much comes back, so it knows that before he talks into one
        return cut and (self.open_talk() or conversation.mode()[0]=='on')

    def expect(self):
        """JARVIS asked something. When he has finished talking, listen once for the answer."""
        self.expected = self.epoch
        self.asked = time.monotonic()

    def interrupt_speech(self):
        """Silence, now. Everything that waits to be said is dropped, and the page stops showing "Speaking" at once."""
        self.epoch += 1
        speech_gate.stop()       # the anime voice
        if self.playing:
            self.cut = time.perf_counter()
            self.playing = False
            self.post('playing',False)
    stop_speaking = interrupt_speech

    def stop(self):
        self.interrupt_speech()
        self.trigger.clear()

    def close(self):
        self.stop()
        self.closed.set()
        for listener in self.listeners:
            listener.stop()

    def speak_local(self,text,lang='en'):
        """Private answers. They leave the PC only if the user chose that in Ryan-Setup.cmd."""
        if text.strip() and self.output and not self.quiet:
            self.audio.put((self.epoch,text.strip(),self.fish and self.private and self.service=='microsoft',lang))

    def speak(self,text,lang='en'):
        if text.strip() and self.output and not self.quiet:
            self.audio.put((self.epoch,text.strip(),self.fish,lang))

    def speaker(self):
        models,held = {},None
        while not self.closed.is_set():
            try:
                epoch,text,cloud,lang = held or self.audio.get(timeout=.3)
                held = None
            except queue.Empty:
                if self.expected is not None and self.speaking() and self.expected==self.epoch and time.monotonic()-self.asked<30:
                    continue             # her question is not over yet. An open microphone would cut it off
                if self.expected is not None:
                    if self.expected==self.epoch and self.enabled and not self.protected.is_set():
                        self.trigger.set()
                    self.expected = None
                continue
            if epoch != self.epoch:
                continue
            # Sentences that are already waiting are spoken in one go. That sounds more natural.
            while not self.fast(lang) and (cloud or qwen_tts.ready(lang)) and len(text)<500 and not held:
                try:
                    more = self.audio.get_nowait()
                except queue.Empty:
                    break
                if (more[0],*more[2:])==(epoch,cloud,lang):
                    text += ' '+more[1]
                else:
                    held = more
            ahead = []                       # sentences that the fast voice already took
            def more():
                nonlocal held
                if held or epoch!=self.epoch:
                    return None
                try:
                    row = self.audio.get_nowait()
                except queue.Empty:
                    return None
                if row[0]==epoch and row[3]==lang:
                    ahead.append(row)
                    return row[1]
                held = row
                return None
            try:
                if self.fast(lang):
                    try:
                        self._play(epoch,text,realtime.tts,lang,more)
                        continue
                    except realtime.RealtimeError as exc:
                        self.post('spoken',f'{lang} / realtime / {str(exc)[:70]}')
                        if epoch!=self.epoch or self.playing:
                            continue            # stopped, or partly heard: do not start the sentence again
                        # Nothing was heard, so another voice says all of it. One private sentence keeps everything on this PC.
                        text,cloud = ' '.join([text,*(row[1] for row in ahead)]),cloud and all(row[2] for row in ahead)
                else:
                    realtime.tts.look_later()
                if cloud and self.fish and self.key:
                    try:
                        self._play(epoch,text,None,lang)
                        continue
                    except ms_tts.Busy as exc:
                        self.post('spoken',f'{lang} / {str(exc)[:60]}')
                    except fish_tts.FishError as exc:
                        if epoch!=self.epoch:
                            continue
                        self.fish=False
                        self.post('fishFallback',str(exc))
                        if self.playing:
                            # Do not repeat a partially played sentence.
                            continue
                if epoch!=self.epoch:
                    continue
                if qwen_tts.ready(lang):
                    try:
                        self._play(epoch,text,qwen_tts,lang)
                        continue
                    except qwen_tts.QwenError as exc:
                        self.post('spoken',f'{lang} / Qwen3 local / {str(exc)[:70]}')
                        if epoch!=self.epoch or self.playing:
                            continue            # stopped, or partly heard: do not start the sentence again
                else:
                    qwen_tts.look_later()       # perhaps the server is on for the next sentence
                path = VOICE if lang=='en' else VOICE.parent/(ms_tts.NORWEGIAN+'.onnx')
                if not path.is_file() and lang!='en':
                    self.post('spoken',lang+' / no local voice for this language')
                    path,text = VOICE,'I wrote it on the page. The local Norwegian voice is not installed.'
                if path not in models:
                    from piper import PiperVoice
                    models[path] = PiperVoice.load(str(path))
                self._play(epoch,text,models[path])
            except Exception as exc:
                if sound_device.gone(exc) and 'sound' in self.worked:      # the headset was pulled out. The next sentence tries again
                    self.miss('sound')
                    self.renew.set()
                    try:
                        sound_device.refresh()
                    finally:
                        self.renew.clear()
                    continue
                self.output = False
                self.stop()
                self.post('output',False)
                sfx.play('error')
                self.post('log','Audio output failed: '+type(exc).__name__+'. Check the device and voice settings.')
            finally:
                self.playing = False
                self.post('playing',False)

    def fast(self,lang='en'):
        return self.realtime and realtime.tts.ready(lang)

    def _play(self,epoch,text,model,lang='en',more=None):
        import sounddevice as sd
        import numpy as np
        near = (qwen_tts,realtime.tts)            # voices of this PC that send sound as they make it
        rate = lambda:model.rate if model in near else model.config.sample_rate if model else fish_tts.RATE
        out = None

        def stopped():
            return epoch!=self.epoch or self.closed.is_set()

        def write(raw):
            nonlocal out
            for i in range(0,len(raw),1024):          # 20 ms, so a stop is heard at once
                if stopped():
                    return False
                if out is None:
                    sound_device.watch()
                    out=sd.RawOutputStream(samplerate=rate(),channels=1,dtype='int16')
                    out.start()
                    self.found('sound')
                    self.playing=True
                    self.post('playing',True)
                    name = f"{'Qwen3' if model is qwen_tts else model.name} local / first sound after {model.first or 0:.2f}s" if model in near else 'local voice' if model else f'first sound after {ms_tts.first or 0:.2f}s' if self.service=='microsoft' else 'Fish'
                    self.post('spoken',f'{lang} / {name}')
                block=raw[i:i+1024]
                loud = float(np.abs(np.frombuffer(block,np.int16).astype(float)).mean())
                late = getattr(out,'latency',0)
                self.echo.out(loud,time.monotonic()+(late if isinstance(late,float) else 0))
                if i%2048==0:
                    self.post('level',min(1,loud/4000))
                out.write(block)
            return True
        try:
            if model is realtime.tts:
                model.play(text,lang,write,stopped,more)
            elif model is qwen_tts:
                qwen_tts.play(text,lang,write,stopped)
            elif model is None and self.service=='microsoft':
                ms_tts.play(self.key,text,lang,write,stopped)
            elif model is None:
                asyncio.run(fish_tts.play(self.key,text,write,stopped))
            else:
                for chunk in model.synthesize(text):
                    if not write(chunk.audio_int16_bytes):
                        break
        finally:
            if out is not None:
                try:
                    if stopped():
                        out.abort()
                    else:
                        out.stop()
                finally:
                    out.close()
            if self.cut and stopped():
                self.post('spoken',f'silent {(time.perf_counter()-self.cut)*1000:.0f} ms after breaking in')
                self.cut = None

    def caps(self,swallow,shift=None,big=None):
        """Caps Lock starts listening and does not switch capital letters on. Together with Shift it is the usual Caps Lock,
        and also when capital letters are on already: then it only switches them off.
        Windows waits for this function at every key, so it must be quick."""
        if shift is None:
            import ctypes
            shift = lambda:ctypes.windll.user32.GetAsyncKeyState(0x10)&0x8000
            big = big or (lambda:ctypes.windll.user32.GetKeyState(CAPS)&1)
        big = big or (lambda:0)
        down = mine = False
        def check(msg,data):
            nonlocal down,mine
            if not CAPS or data.vkCode!=CAPS or data.flags&0x10:            # another key, or one that a program sends
                return
            if msg in (0x100,0x104):
                if not down:                                     # Windows repeats a key that is held
                    down,mine = True,not (shift() or big())
                    if mine:
                        threading.Thread(target=self.push,daemon=True).start()
                if mine:
                    swallow()
            else:
                was,down,mine = mine,False,False
                if was:
                    swallow()
        return check

    def hook(self,vk,mods,swallow,held=None):
        """Any key as the talk key. Nobody else gets it while she runs, so it types nothing and does nothing else. Windows waits for this at every key, so it must be quick."""
        alone = vk in (0xA1,0xA3)                # the right Shift or Ctrl: that one keeps working as usual
        if held is None:
            import ctypes
            state = ctypes.windll.user32.GetAsyncKeyState
            held = lambda:sum(n for n,k in ((1,0x12),(2,0x11),(4,0x10)) if state(k)&0x8000)
        down = mine = False
        def check(msg,data):
            nonlocal down,mine
            if data.vkCode!=vk or data.flags&0x10:
                return
            if msg in (0x100,0x104):
                if not down:
                    down,mine = True,alone or held()==mods
                    if mine:
                        threading.Thread(target=self.push,daemon=True).start()
                if mine and not alone:
                    swallow()
            else:
                was,down,mine = mine,False,False
                if was and not alone:
                    swallow()
        return check

    def rebind(self):
        """Another talk key was chosen. Only when the keys were on before."""
        if self.listeners:
            old,self.listeners = self.listeners,[]
            for listener in old:
                listener.stop()
            self.hotkeys()

    def hotkeys(self):
        try:
            from pynput import keyboard,mouse
            name = talk_key()
            free = name.startswith('key:')
            key = getattr(keyboard.Key,name) if name and not free else None
            held = set()
            def press(k):
                if k == key and k not in held:
                    held.add(k)
                    self.push()
            def release(k):
                held.discard(k)
            if free:
                _,mods,vk,_ = name.split(':',3)
                self.listeners = [keyboard.Listener(win32_event_filter=self.hook(int(vk),int(mods),lambda:self.listeners[0].suppress_event()))]
            elif name=='caps_lock' and os.name=='nt':
                self.listeners = [keyboard.Listener(win32_event_filter=self.caps(lambda:self.listeners[0].suppress_event()))]
            else:
                self.listeners = [keyboard.Listener(on_press=press,on_release=release)] if name else []
            button_ = desk.get('talkmouse')
            if button_=='Mouse5' or button_=='Mouse4' and env('MOUSE4','1')=='1':
                def clicked(x,y,button,down):
                    if button==(mouse.Button.x2 if button_=='Mouse5' else mouse.Button.x1) and down:
                        self.push()
                self.listeners.append(mouse.Listener(on_click=clicked))
            for listener in self.listeners:
                listener.start()
            keys = [*([spoken_key()] if name and (name!='caps_lock' or CAPS) else []),*([button_.replace('e','e ')] if len(self.listeners)>bool(name) else [])]
            self.post('log','Hotkeys ready · '+' / '.join(keys) if keys else 'No talk key is switched on.')
        except Exception as exc:
            self.post('log','Hotkeys unavailable: '+str(exc))

    def listen(self):
        """RealtimeSTT when it is installed and running, otherwise, and until then, the usual ears."""
        while not self.closed.is_set():
            ears = realtime.ears()
            if ears and ears.alive():
                self.listen_realtime(ears)
            else:
                self.listen_usual()
                if not self.enabled:
                    return               # the microphone gave up, and said why
    def better(self):
        ears = realtime.ears()
        return bool(ears and ears.alive())

    def broke_in(self):
        """Somebody speaks to him while he talks."""
        if self.playing and not self.protected.is_set():
            self.quiet = True            # the rest of this answer is not spoken either
            self.interrupt_speech()

    def device(self):
        device = env('MIC_DEVICE','') or None
        return int(device) if device and device.isdigit() else device

    def miss(self,what):
        if what not in self.lost:
            self.lost.add(what)
            self.post('log',f'The {what} device is gone. I keep trying to get it back.')
    def found(self,what):
        self.worked.add(what)
        if what in self.lost:
            self.lost.discard(what)
            self.post('log',f'The {what} device is back.')
    def back(self,exc):
        """The microphone worked and is gone. Waits until one can be opened again. False: it never worked, or it is no matter of the device."""
        if 'microphone' not in self.worked or not sound_device.gone(exc):
            return False
        import sounddevice as sd
        self.miss('microphone')
        self.post('record',False)
        self.post('partial','')
        turn = 0
        while not self.closed.is_set():
            if not self.enabled:         # switched off meanwhile: nothing is opened until it is on again
                self.closed.wait(.15)
                turn = 0
                continue
            self.closed.wait(sound_device.PAUSES[min(turn,len(sound_device.PAUSES)-1)])
            turn += 1
            if self.closed.is_set() or not self.enabled:
                continue
            sound_device.refresh(.5)
            try:
                with sd.RawInputStream(samplerate=16000,channels=1,dtype='int16',blocksize=320,device=self.device()):
                    pass
            except Exception:
                continue
            break
        return True
    def let_go(self):
        while self.renew.is_set() and not self.closed.is_set():
            self.closed.wait(.05)

    def listen_realtime(self,ears):
        """The microphone goes to RealtimeSTT. It waits for the name, sees when a sentence ends, and writes it down."""
        try:
            import numpy as np
            import sounddevice as sd
            import webrtcvad
            vad = webrtcvad.Vad(2)
            while self.enabled is False and not self.closed.is_set():
                self.closed.wait(.15)
            if self.closed.is_set():
                return
            ears.events()
            self.let_go()
            sound_device.watch()
            with sd.RawInputStream(samplerate=16000,channels=1,dtype='int16',blocksize=320,device=self.device()) as stream:
                self.found('microphone')
                self.post('log','Mic ready · '+(env('REALTIME_WAKE_WORD','').strip() or 'Maya').capitalize()+' / PTT · RealtimeSTT')
                open_,spoke,version,streak,tick,begun = False,False,0,0,0,0
                care = False
                def begin(called):
                    nonlocal open_,spoke,version,begun
                    version,open_,spoke,begun = self.input_version,True,False,time.monotonic()
                    self.trigger.clear()
                    self.broke_in()
                    self.post('barge',version)
                    self.post('record',True)
                    sfx.play('wake')
                    if not called:
                        ears.wake()
                def end():
                    nonlocal open_
                    open_ = False
                    self.post('record',False)
                    self.post('partial','')
                while self.enabled and not self.closed.is_set() and not self.renew.is_set() and ears.alive():
                    raw = bytes(stream.read(320)[0])
                    if self.protected.is_set() or open_ and version!=self.input_version:
                        if open_:
                            ears.abort()
                            end()
                        self.trigger.clear()
                        streak = 0
                        continue
                    ears.feed(raw)
                    tick += 1
                    loud = float(np.abs(np.frombuffer(raw,np.int16).astype(float)).mean())
                    if open_ and tick%3==0:
                        self.post('level',min(1,loud/2500))
                    if not open_:
                        streak = streak+1 if self.playing and self.over_him(loud) and vad.is_speech(raw,16000) else 0
                        if self.trigger.is_set() or streak>=6:
                            care = False
                            begin(False)
                    for said in ears.events():
                        if said.get('wake') and not open_:
                            begin(True)
                            care = desk.key_only()       # only the talk key counts, but the health log hears the name always
                        elif not open_:
                            continue
                        elif said.get('voice') or said.get('start'):
                            spoke = True
                        elif 'partial' in said:
                            self.post('partial',hearing.command(said['partial'])[-160:])
                        elif 'text' in said:
                            words = hearing.command(said['text'])
                            if not words and not spoke:
                                continue
                            end()
                            sfx.play('ack')
                            self.post('heard',f"RealtimeSTT / {time.monotonic()-begun:.1f}s from the start to the words")
                            if words and self.enabled and version==self.input_version and (not care or hearing.urgent(words)):
                                self.post('speech',(version,words))
                    if open_ and not spoke and time.monotonic()-begun>6:
                        self.post('heard','nothing in 5 seconds')
                        ears.abort()
                        end()
                if open_:
                    end()
        except Exception as exc:
            if self.back(exc):           # the same ears go on with the new device
                return
            ears.close()                 # the usual ears go on
            self.post('record',False)
            self.post('log','RealtimeSTT stopped: '+str(exc)[:160]+'. I use the usual hearing.')

    def over_him(self,loud):
        """INTERRUPT=voice: is this the user, and not JARVIS himself out of the loudspeakers?"""
        return env('INTERRUPT','wake')=='voice' and self.echo.user(loud,time.monotonic())

    def listen_usual(self):
        try:
            import numpy as np
            import sounddevice as sd
            import webrtcvad
            self.post('log','Loading local speech recognition…')
            ears,stt = hearing.load()
            hearing.current = stt
            self.post('log','Speech recognition ready · '+ears)
            wake = None
            if env('WAKE','1')=='1':
                try:
                    from openwakeword.model import Model
                    # The old name stays in there for the seizure log only, see hearing.urgent
                    wake = Model(wakeword_models=[str(hearing.WAKE),'hey_jarvis'],inference_framework='onnx')
                except Exception as exc:
                    self.post('log','Wake word unavailable. Use push-to-talk. '+str(exc))
            ears_live = live.engine()
            if ears_live:
                self.post('log','Live hearing is loading. Until then the careful model listens.')
            old = still = False             # woken with the old name: only the seizure log may answer, also after a pause
            def words_now(text):
                words = strip(text)
                if not old or hearing.urgent(words):
                    self.post('partial',words[-160:])
            def strip(text):
                return hearing.old_command(text) if old else hearing.command(text)
            vad = webrtcvad.Vad(2)
            from concurrent.futures import ThreadPoolExecutor
            second = ThreadPoolExecutor(1)      # listens again to a short word while the microphone stays open
            third = ThreadPoolExecutor(1)       # writes down what was said without her name
            # While JARVIS talks, the microphone also hears him. Only the wake word, the talk key or Mouse 4 may cut him off.
            # INTERRUPT=voice in .env lets any speech do it, which suits a headset. Without a wake word it needs longer speech.
            over = 8 if env('INTERRUPT','wake')=='voice' else None if wake else 15
            threshold = float(env('WAKE_THRESHOLD','.55'))
            device = env('MIC_DEVICE','') or None
            if device and device.isdigit():
                device = int(device)
            while not self.closed.is_set() and not self.better():
                if not self.enabled:
                    self.closed.wait(.15)
                    continue
                self.let_go()
                sound_device.watch()
                with sd.RawInputStream(samplerate=16000,channels=1,dtype='int16',blocksize=320,device=device) as stream:
                    self.found('microphone')
                    self.post('log','Mic ready · '+('Hey Maya / PTT' if wake else 'PTT'))
                    ring = deque(maxlen=12)
                    back = deque(maxlen=80)     # 1.6 s, so the first word after the name is never cut off
                    now = None                  # the live engine, while it listens
                    peek,limit = None,32
                    again = None
                    frames = []
                    active = voiced = quiet = streak = tick = 0
                    woke = old = still = False
                    free = loose = False        # he may talk without her name, and he does
                    over_her = False            # he talked into her line
                    beside = False              # the same, and she goes on while it is written down
                    ends = 40                   # the pause that ends a sentence without her name
                    said = job = None
                    while self.enabled and not self.closed.is_set() and not self.renew.is_set() and (active or tick%50 or not self.better()):
                        raw = bytes(stream.read(320)[0])
                        if self.protected.is_set() or (active and version!=self.input_version):
                            if active:
                                self.post('record',False)
                            active=streak=0
                            loose = beside = False
                            ring.clear()
                            back.clear()
                            self.trigger.clear()
                            continue
                        ring.append(raw)
                        back.append(raw)
                        tick += 1
                        beep = sfx.sounding()
                        speech = vad.is_speech(raw,16000) and not beep      # his own signal is not the start of a sentence
                        # While he talks, only what is louder than his own voice from the loudspeakers counts.
                        if speech and self.playing and over==8:
                            speech = self.over_him(float(np.abs(np.frombuffer(raw,np.int16).astype(float)).mean()))
                        streak = streak+1 if speech else 0
                        if streak>=10 and not speech_gate.now:       # her own voice out of the loudspeakers is not he
                            if time.monotonic()-self.talked>3:
                                self.began = time.monotonic()
                            self.talked = time.monotonic()
                        cut = (not active or loose) and self.talks_over(float(np.abs(np.frombuffer(raw,np.int16).astype(float)).mean()),speech)
                        if cut and desk.finishes():
                            cut = False
                            if not loose and (job is None or job.done()):
                                frames,active,voiced,quiet,loose,beside = list(back)[-42:-1],1,cutin.NEED,0,True,True
                                version,ends,now = self.input_version,40,None
                                self.taking = time.monotonic()+12
                        if beside and speech_gate.now:       # of what is heard now, only what is louder than she is, is he
                            speech = speech and self.cutin.echo.user(float(np.abs(np.frombuffer(raw,np.int16).astype(float)).mean()),time.monotonic())
                        if hear := self.hear:
                            hear(float(np.abs(np.frombuffer(raw,np.int16).astype(float)).mean()),speech)
                        if tick%5==0:
                            open_,free = free,self.window()
                            if free and not open_:
                                said = 0         # only what is said from now on
                        said = (said or 0)+1 if speech and free else 0
                        if not active or loose:
                            # Her name is heard at any time, also in the middle of a sentence that was said without it.
                            detected = False
                            if wake and tick%4==0 and len(ring)>=4:
                                scores = wake.predict(np.frombuffer(b''.join(list(ring)[-4:]),np.int16))
                                name = max(scores,key=scores.get,default='')
                                detected = scores.get(name,0)>threshold and not beep
                            if not (detected or cut or self.trigger.is_set() or (self.playing and over and streak>=over)):
                                if loose:
                                    frames.append(raw)
                                    active += 1
                                    voiced += int(speech)
                                    quiet = 0 if speech else quiet+1
                                    if now:
                                        now.feed(raw)
                                        if speech:
                                            ends = 40
                                        elif quiet==16 and voiced>=12:
                                            words = now.flush()
                                            if words is None:
                                                now = None           # it does not answer, so the fixed pause counts
                                            ends = 40 if not (words or '').strip() else live.pause(hearing.command(words),True)
                                    # A short word into her line may be "stop", so that one is not waited for
                                    if quiet>=(18 if beside and voiced<45 else ends*desk.patience()) or active>=500:
                                        now = None
                                        if voiced>=12:
                                            job = third.submit(self.overheard,stt,b''.join(frames),version,beside)
                                        active,loose,said,beside = 0,False,0,False
                                elif said>=10 and (job is None or job.done()):
                                    frames,active,voiced,quiet,loose = list(back)[-40:],1,said,0,True
                                    version,ends = self.input_version,40
                                    now = live.engine() if engine.three() else None
                                    if now and now.alive():
                                        now.shown = None             # perhaps it is not for her, so nothing is shown yet
                                        if not now.start(b''.join(frames)):
                                            now = None
                                    else:
                                        now = None
                                continue
                            before,loose,beside = loose,False,False
                            self.trigger.clear()
                            old = name=='hey_jarvis' or desk.key_only() if detected else still        # only the talk key counts, but the health log hears the name always
                            still = False
                            version=self.input_version
                            talked = self.playing
                            over_her = cut and not detected
                            if over_her:
                                self.interrupt_speech()          # at once. If it was nothing for her, she may go on later
                            else:
                                self.broke_in()
                                self.post('barge',version)
                            self.post('record',True)
                            if not old and not over_her:
                                sfx.play('wake')
                            # While he talks himself, his own words must stay out of the recording.
                            frames = list(back)[-42:-1] if over_her else ([] if talked else list(back)[:-1]) if detected or before else list(ring)[:-1]
                            woke = detected
                            peek,limit = None,32
                            again = None
                            ears_live = live.engine()
                            now = ears_live if ears_live and ears_live.alive() else None
                            if now:
                                now.shown = words_now
                                if not now.start(b''.join(frames)):
                                    now = None
                            active,voiced,quiet = 1,cutin.NEED if over_her else 0,0
                            if wake:
                                wake.reset()
                        frames.append(raw)
                        active += 1
                        voiced += int(speech)
                        quiet = 0 if speech else quiet+1
                        if now:
                            now.feed(raw)
                            if speech:
                                peek,limit = None,32
                                again = None
                            elif quiet==16 and voiced>=5:
                                # A short pause. What was said decides if this is the end.
                                peek = now.flush()
                                if peek is None:
                                    now = None
                                else:
                                    limit = live.pause(strip(peek),not old and engine.three())
                                    if limit==250 and (not peek.strip() or time.monotonic()-self.asked<60):
                                        # A short "yes" can be missed completely, so the careful model tries too.
                                        again = second.submit(hearing.missed,stt,np.frombuffer(b''.join(frames),np.int16).astype('float32')/32768,voiced*.02)
                                    if limit==250:
                                        woke = False
                                        if not old:
                                            self.post('log','Yes? I am listening.')
                        if tick%3==0:
                            self.post('level',min(1,float(np.abs(np.frombuffer(raw,np.int16).astype(float)).mean()/2500)))
                        found = again.result() if again and (again.done() or quiet>=limit) and not again.exception() else ''
                        if active>=250 and voiced<5:
                            self.post('heard','nothing in 5 seconds')
                        if found or active>=1250 or (voiced>=5 and quiet>=limit*(desk.patience() if limit<250 else 1)) or (active>=250 and voiced<5):
                            self.post('record',False)
                            active = streak = 0
                            self.trigger.clear()
                            if voiced>=5:
                                if not old and not over_her:
                                    sfx.play('ack')
                                self.post('log','Transcribing locally…')
                                begun = time.perf_counter()
                                words = (now.flush() if peek is None else peek) if now else None
                                if again:
                                    words = found or peek
                                heard = strip(words or '')
                                quickly = words is not None and (not heard or bool(found) or live.sure(heard))
                                samples = np.frombuffer(b''.join(frames),np.int16).astype('float32')/32768
                                stream.stop()
                                if not quickly:
                                    words = hearing.transcribe(stt,samples) or words or ''
                                    if not words.strip() and voiced>=25:       # half a second of sound and not one word: it may have been quiet or unclear speech
                                        words = hearing.meant(hearing.missed(stt,samples,voiced*.02) or '')
                                        self.post('heard','unclear, second try / '+('words' if words else 'no words'))
                                length = f'{len(samples)/16000:.1f}s of speech in {time.perf_counter()-begun+quiet*.02 if quickly else time.perf_counter()-begun:.1f}s'
                                self.post('heard',('second try / '+length+' with the pause') if found else ('live / '+length+' with the pause') if quickly else (('live, then ' if now else '')+ears+' / '+length))
                                self.post('partial','')
                                self.post('heardin',time.perf_counter()-begun)
                                text = strip(words)
                                if old and text and not hearing.urgent(text):
                                    self.post('log','Only the talk key counts right now.' if desk.key_only() else 'I only answer to Maya now.')
                                    text,woke = '',False
                                if text and self.enabled and version==self.input_version and not self.protected.is_set():
                                    if over_her:
                                        self.unasked = version,text          # he did not say her name, so it is judged
                                    self.post('speech',(version,text))
                                over_her = False
                                stream.start()
                                ring.clear()
                                back.clear()
                                if woke and not text and self.enabled and version==self.input_version and not self.protected.is_set():
                                    # Only "Hey Maya" was said, and then a pause. Keep listening once for the command.
                                    if not old:
                                        self.post('log','Yes? I am listening.')
                                    still = old
                                    self.trigger.set()
                                woke = False
                    self.post('record',False)
                    self.post('partial','')
        except Exception as exc:
            if self.back(exc):
                return
            self.enabled = False
            self.post('mic',False)
            self.post('record',False)
            self.post('log','Microphone: '+str(exc))
