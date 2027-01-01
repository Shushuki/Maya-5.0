"""Runs in the separate Python of Realtime-Voice-Setup.cmd (.venv-realtime), never inside JARVIS himself: RealtimeTTS and RealtimeSTT bring
their own versions of packages that JARVIS also uses. JARVIS keeps the microphone and the loudspeaker, this side only gets and gives sound.

Both ways the same small packets: a letter, a number, a length, and the data."""
import json
import os
import queue
import struct
import sys
import threading
import time

HEAD = struct.Struct('<cII')

class Pipe:
    def __init__(self,source,sink):
        self.source,self.sink,self.lock = source,sink,threading.Lock()
    def send(self,kind,ticket=0,data=b''):
        with self.lock:
            self.sink.write(HEAD.pack(kind,ticket,len(data))+data)
            self.sink.flush()
    def tell(self,**data):
        self.send(b'J',0,json.dumps(data).encode())
    def packets(self):
        while True:
            head = self.source.read(HEAD.size)
            if len(head)<HEAD.size:
                return
            kind,ticket,size = HEAD.unpack(head)
            yield kind,ticket,self.source.read(size)

def voice():
    """The engine that RealtimeTTS speaks with."""
    name = os.environ.get('REALTIME_ENGINE','kokoro').strip().lower()
    if name=='piper':
        from RealtimeTTS import PiperEngine,PiperVoice
        return PiperEngine(piper_path=os.environ.get('PIPER_PATH') or None,voice=PiperVoice(os.environ['REALTIME_PIPER_MODEL']))
    from RealtimeTTS import KokoroEngine
    return KokoroEngine(voice=os.environ.get('REALTIME_VOICE') or 'bm_george',default_speed=float(os.environ.get('REALTIME_SPEED') or 1.0))

def speak(pipe):
    """T: text to say, X: stop at once. Back: P sound as 16 bit samples, D one text is done."""
    from RealtimeTTS import TextToAudioStream
    try:
        import torch
        torch.set_num_threads(max(2,min(6,(os.cpu_count() or 4)//2)))      # leaves room for a game
    except ImportError:
        pass
    engine = voice()
    stream = TextToAudioStream(engine,muted=True)            # never opens a loudspeaker of its own
    rate = engine.get_stream_info()[2]
    jobs,now = queue.Queue(),[0]
    def say(ticket,text):
        def sound(chunk):
            if now[0]==ticket:
                pipe.send(b'P',ticket,bytes(chunk))
        stream.feed(text)
        stream.play(muted=True,on_audio_chunk=sound,fast_sentence_fragment=False,minimum_first_fragment_length=20,buffer_threshold_seconds=0.0)
    now[0] = 1
    say(0,'Ready.')                                          # the first run is slow, and nobody hears this one
    def read():
        for kind,ticket,data in pipe.packets():
            if kind==b'T':
                now[0] = ticket
                jobs.put((ticket,data.decode('utf-8','replace')))
            elif kind==b'X':
                now[0] = ticket+1
                try:
                    stream.stop()
                except Exception:
                    pass
        jobs.put(None)
        os._exit(0)
    threading.Thread(target=read,daemon=True).start()
    pipe.tell(ready=True,rate=rate,engine=getattr(engine,'engine_name','') or 'realtime')
    while (job := jobs.get()) is not None:
        ticket,text = job
        if ticket!=now[0]:
            continue
        try:
            say(ticket,text)
            pipe.send(b'D',ticket)
        except Exception as exc:
            pipe.tell(id=ticket,error=f'{type(exc).__name__}: {exc}'[:200])

def hear(pipe):
    """A: sound of the microphone, W: listen now as if the name was said, X: forget what is being said."""
    from RealtimeSTT import AudioToTextRecorder
    tell = pipe.tell
    options = json.loads(os.environ.get('REALTIME_STT_OPTIONS') or '{}')
    recorder = AudioToTextRecorder(**dict(dict(use_microphone=False,spinner=False,device='cpu',compute_type='int8',language='en',model='small.en',beam_size=3,no_log_file=True,
        wakeword_backend='pvporcupine',wake_words='jarvis',wake_words_sensitivity=.6,wake_word_timeout=5,wake_word_buffer_duration=.1,
        silero_backend='official_onnx',silero_sensitivity=.4,webrtc_sensitivity=2,post_speech_silence_duration=.5,min_length_of_recording=.3,pre_recording_buffer_duration=.6,
        enable_realtime_transcription=True,realtime_model_type='tiny.en',realtime_processing_pause=.15,
        on_wakeword_detected=lambda *a:tell(wake=True),on_wakeword_timeout=lambda *a:tell(timeout=True),on_vad_start=lambda *a:tell(voice=True),
        on_recording_start=lambda *a:tell(start=True),on_recording_stop=lambda *a:tell(stop=True),on_realtime_transcription_update=lambda text,*a:tell(partial=str(text)[:600])),**options))
    def read():
        for kind,_,data in pipe.packets():
            try:
                if kind==b'A':
                    recorder.feed_audio(data)
                elif kind==b'W':
                    # The same as when the wake word is heard: record the next speech, and give up after wake_word_timeout.
                    recorder.wake_word_detect_time = time.time()
                    recorder.wakeword_detected = True
                elif kind==b'X':
                    recorder.wakeword_detected = False
                    recorder.abort()
            except Exception as exc:
                tell(trouble=type(exc).__name__)
        os._exit(0)
    threading.Thread(target=read,daemon=True).start()
    tell(ready=True)
    while True:
        begun = time.perf_counter()
        text = recorder.text()
        tell(text=str(text or '')[:4000],seconds=round(time.perf_counter()-begun,2))

if __name__=='__main__':
    # These libraries print. Only our own packets may reach the pipe.
    out = os.fdopen(os.dup(1),'wb')
    os.dup2(2,1)
    pipe = Pipe(sys.stdin.buffer,out)
    try:
        (speak if sys.argv[1:]==['tts'] else hear)(pipe)
    except Exception as exc:
        pipe.tell(failed=f'{type(exc).__name__}: {exc}'[:300])
        raise SystemExit(1)
