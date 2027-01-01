"""Saves the open webcam as an MP4 file, when the user asks for it. Nothing is recorded by itself, and the page shows REC all the time.

The camera thread only puts its pictures in a row. Writing happens in a thread of its own, so a slow disk never holds up the camera, the
page or the voice. The file gets every picture at the moment it was taken, so a camera that slows down in the dark gives no fast film.
"""
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import wave
from pathlib import Path
import places
import activity
from config import BASE,env,DOCS

FULL = 1_000_000_000         # bytes that stay free on the disk

def folder():
    place = Path(os.path.expandvars(env('WEBCAM_RECORDINGS','').strip() or 'recordings')).expanduser()
    return place if place.is_absolute() else places.DATA/'recordings' if str(place)=='recordings' else places.OUTPUT/place

def quiet():
    return dict(creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

class Recorder:
    def __init__(self,shape,speed=0,sound=None,trouble=None):
        """shape: of a picture. speed: pictures a second that the camera gives. sound: with the microphone? trouble: called with a sentence."""
        import cv2
        self.trouble = trouble or (lambda text:None)
        place = folder()
        place.mkdir(parents=True,exist_ok=True)
        if shutil.disk_usage(place).free<FULL*2:
            raise OSError('The disk is almost full, so I do not start recording.')
        name = time.strftime('Webcam %Y-%m-%d %H-%M-%S')
        self.path = place/(name+'.mp4')
        n = 2
        while self.path.exists():
            self.path = place/f'{name} {n}.mp4'
            n += 1
        self.part,self.wav = place/(self.path.stem+'.part.mp4'),place/(self.path.stem+'.part.wav')
        self.size = shape[1],shape[0]
        self.fps = min(60,max(5,round(speed))) if speed else 30
        self.film = cv2.VideoWriter(str(self.part),cv2.VideoWriter_fourcc(*'mp4v'),float(self.fps),self.size)
        if not self.film.isOpened():
            raise OSError('Windows did not let me make the video file.')
        self.row = queue.Queue(60)
        self.began,self.first,self.written,self.lost,self.last = time.monotonic(),None,0,0,None
        self.done,self.failed = threading.Event(),''
        self.ears = None
        want = env('WEBCAM_RECORD_AUDIO','1').strip()!='0' if sound is None else sound
        self.ffmpeg = shutil.which('ffmpeg') if want else None
        if self.ffmpeg:
            self.listen()
        self.thread = threading.Thread(target=self.write,daemon=True)
        self.thread.start()

    @property
    def seconds(self):
        return time.monotonic()-self.began

    def frame(self,now,picture):
        """From the camera thread. It never waits."""
        if self.done.is_set():
            return
        try:
            self.row.put_nowait((now,picture))
        except queue.Full:
            self.lost += 1             # the disk is too slow. The film keeps its length, the picture stands still for a moment.

    def write(self):
        import cv2
        try:
            while True:
                try:
                    now,picture = self.row.get(timeout=.2)
                except queue.Empty:
                    if self.done.is_set():
                        return
                    continue
                if (picture.shape[1],picture.shape[0])!=self.size:
                    picture = cv2.resize(picture,self.size)
                if self.first is None:
                    self.first = now
                # As many as belong to this moment: none when the camera is ahead, two or more when it was slow
                while self.written<=(now-self.first)*self.fps+.01:
                    self.film.write(picture)
                    self.written += 1
                    if self.written%(self.fps*10)==0 and shutil.disk_usage(self.part.parent).free<FULL:
                        self.failed = 'The disk is almost full, so I stopped recording.'
                        self.done.set()
                        self.trouble(self.failed)
                        return
        except Exception as exc:
            self.failed = 'Recording stopped: '+str(exc)[:120]
            self.done.set()
            self.trouble(self.failed)

    def listen(self):
        """The microphone next to the picture, only when ffmpeg can put them together afterwards."""
        try:
            import sounddevice as sd
            device = env('MIC_DEVICE','') or None
            file = wave.open(str(self.wav),'wb')
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(48000)
            self.sound_at = None
            lock = threading.Lock()
            def heard(data,count,*_):
                with lock:
                    if self.sound_at is None:
                        self.sound_at = time.monotonic()-count/48000
                    if not self.done.is_set():
                        file.writeframesraw(bytes(data))
            stream = sd.RawInputStream(samplerate=48000,channels=1,dtype='int16',device=int(device) if device and device.isdigit() else device,callback=heard)
            stream.start()
            def close():
                stream.stop()
                stream.close()
                with lock:
                    file.close()
            self.ears = close
        except Exception as exc:
            activity.event('webcam','recording without sound / '+type(exc).__name__)
            self.wav.unlink(missing_ok=True)

    def stop(self):
        """Finishes the file. Returns (path, seconds, with sound). Not for the camera thread: this waits for the last pictures."""
        self.done.set()
        if self.ears:
            try:
                self.ears()
            except Exception:
                self.ears = None
        self.thread.join(20)
        self.film.release()
        seconds = self.written/self.fps
        if not self.written or not self.part.is_file():
            self.part.unlink(missing_ok=True)
            self.wav.unlink(missing_ok=True)
            raise OSError('No picture was recorded.')
        sound = bool(self.ears) and self.wav.is_file() and self.wav.stat().st_size>2000 and self.join()
        if not sound:
            os.replace(self.part,self.path)
        else:
            self.part.unlink(missing_ok=True)
        self.wav.unlink(missing_ok=True)
        activity.event('webcam',f"recorded {seconds:.0f} s / {self.size[0]}x{self.size[1]} / {self.fps} a second"+(f' / {self.lost} pictures late' if self.lost else ''))
        return self.path,seconds,sound

    def join(self):
        """Picture and sound in one file. The picture is copied as it is, so this takes a moment only."""
        late = (self.sound_at or self.first or 0)-(self.first or 0)
        try:
            done = subprocess.run([self.ffmpeg,'-y','-i',str(self.part),'-itsoffset',f'{late:.3f}','-i',str(self.wav),'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','160k','-t',f'{self.written/self.fps:.3f}','-movflags','+faststart',str(self.path)],timeout=300,**quiet())
            if done.returncode==0 and self.path.is_file() and self.path.stat().st_size>1000:
                return True
        except (OSError,subprocess.SubprocessError):
            pass
        self.path.unlink(missing_ok=True)
        activity.event('webcam','sound could not be added')
        return False

def length(seconds):
    m,s = divmod(max(1,round(seconds)),60)
    return ' and '.join(x for x in (f'{m} minute{"s"*(m!=1)}' if m else '',f'{s} second{"s"*(s!=1)}' if s else '') if x)

def spoken(path):
    """The place, so that a voice can say it."""
    name = path.parent.name
    return f'in the {name} folder'+(' of Maya' if path.parent==places.DATA/'recordings' else '')+', as '+re.sub(r'(\d{4})-(\d\d)-(\d\d) (\d\d)-(\d\d)-(\d\d)',r'\1-\2-\3 \4.\5',path.stem)
