"""Is somebody at the desk? A look at the open webcam every few seconds, with the face model that is on this PC already.

Off until the user asks for it, and off again after a restart. It uses the camera of webcam_vision, so the page shows the picture and
the sign that the camera is on. Pictures stay in memory and go nowhere.
Leaving pauses what is playing, and nothing else. The microphone and the sound of the PC are never touched: the seizure log has to hear
the user from the other side of the room, and the user has to hear its calls. While its timer runs, nothing here does anything."""
import asyncio
import contextlib
import sys
import time
import activity
import music
import registry
import team
import webcam_vision as webcam
from config import MODELS

MODEL = MODELS/'face_landmarker.task'
SETUP = 'I need the face model for that. Run Resolve-Setup.cmd in the setup folder once, with me closed.'
EVERY = 3                # seconds between two looks
MOVED = .03              # a part of the picture that changes when somebody sits there without looking up
STILL = 60               # after this long without a face or a hand, movement alone does not count: a video lights up an empty room too
LONG = 60                # away for this long, and he says welcome back
FORGET = 1800            # what was paused longer ago than this stays paused

def patience():
    return webcam.number('WEBCAM_AWAY_SECONDS',20,6,600)

class Desk:
    """Decides from what each look shows. No camera and no clock in here, so it can be tested."""
    def __init__(self,now,wait):
        self.here,self.wait = True,wait
        self.sure = self.seen = now             # the last face or hand, and the last sign of life of any kind
        self.left = 0
    def look(self,person,moved,now):
        """person: a face or a hand. Returns 'left', 'back' or ''."""
        if person:
            self.sure = self.seen = now
            if not self.here:
                self.here = True
                return 'back'
        elif moved and self.here and now-self.sure<STILL:
            self.seen = now
        if self.here and now-self.seen>=self.wait:
            self.here,self.left = False,self.seen
            return 'left'
        return ''

def finder():
    """fn(picture) -> True when there is a face in it."""
    if not MODEL.is_file():
        raise webcam.Problem(SETUP)
    try:
        import cv2
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions,vision
        look = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=MODEL.read_bytes()),num_faces=1))
    except Exception as exc:
        activity.event('desk','face model / '+type(exc).__name__)
        raise webcam.Problem(SETUP) from None
    def find(frame):
        small = cv2.resize(frame,(640,round(frame.shape[0]*640/frame.shape[1])),interpolation=cv2.INTER_AREA)
        return bool(look.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(small,cv2.COLOR_BGR2RGB))).face_landmarks)
    find.close = look.close
    return find

_task = None
desk = None              # the Desk of now
_opened = False          # the camera was opened only for this
held = None              # what was paused: (title, app, when)

def on():
    return _task is not None and not _task.done()

def state():
    return ('here' if desk is None or desk.here else 'away') if on() else ''

def timing():
    """Does the timer of the seizure log run? Only yes or no, nothing else is asked."""
    log = sys.modules.get('jarvis_plugin_seizure_tracker')
    return bool(log and log.active())

def quiet():
    """Moments in which this does nothing."""
    return bool(timing() or team.game or team.gaming)

async def start():
    """Returns a sentence. Raises webcam.Problem when the camera or the model is not there."""
    global _task,_opened,desk,held
    if on():
        return 'I am already watching your desk.'
    find = await asyncio.to_thread(finder)
    try:
        _opened = await webcam.open_camera()
    except BaseException:
        find.close()
        raise
    desk,held = Desk(time.monotonic(),patience()),None
    _task = asyncio.create_task(watch(webcam.camera,find))
    activity.event('desk','on')
    await webcam.show()
    return f'I am watching your desk. When you leave for {round(patience())} seconds I pause what is playing, and when you are back I go on with it.'

async def stop():
    """Returns True when it was on."""
    global _task,desk,_opened
    old,_task,desk = _task,None,None
    if not old or old.done():
        return False
    old.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await old
    activity.event('desk','off')
    if _opened and webcam.on() and not webcam.recording() and not webcam.watching():
        await webcam.close_camera()
    _opened = False
    await webcam.show()
    return True

async def watch(cam,find):
    global _task,desk
    before,wrong = None,0
    try:
        while webcam.on() and webcam.camera is cam and 'webcam_watch' not in registry.disabled:
            if quiet():
                desk,before = Desk(time.monotonic(),patience()),None       # afterwards it starts from the beginning
            elif cam.frames:
                now,frame = time.monotonic(),cam.frames[-1][1]
                try:
                    small = await asyncio.to_thread(webcam.thumb_of,frame)
                    person = cam.points is not None and now-cam.points_at<EVERY or await asyncio.to_thread(find,frame)
                    wrong = 0
                except Exception as exc:
                    wrong += 1
                    if wrong>=5:
                        activity.event('desk','stopped / '+type(exc).__name__)
                        break
                    await asyncio.sleep(EVERY)
                    continue
                moved,before = before is not None and webcam.differs(small,before)>MOVED,small
                away = now-desk.seen
                what = desk.look(person,moved,now)
                if what and not quiet():
                    activity.event('desk',what)
                    await webcam.show()
                    await (left() if what=='left' else back(away))
            await asyncio.sleep(EVERY)
    finally:
        find.close()
        if _task is asyncio.current_task():          # the camera was closed, or the card was paused
            _task = desk = None
            with contextlib.suppress(Exception):
                await webcam.show()

async def left():
    global held
    held = None
    with contextlib.suppress(music.Problem):
        now = await music.session('now')
        if now.get('session') and now.get('playing'):
            done = await music.session('pause')
            if done.get('done'):
                held = now.get('title'),now.get('app'),time.monotonic()
    if webcam.host:
        await webcam.host.emit('log','Desk · nobody there'+(', music paused' if held else ''))

async def back(away):
    """Welcome back, one moment to say something without the wake word, and then the music again."""
    global held
    mine,held = held,None
    here = webcam.host
    if here:
        await here.emit('log','Desk · you are back')
    if here and away>=LONG and here.free():
        text = 'Welcome back.'
        await here.emit('reminder',text)
        here.voice.quiet = False
        here.voice.speak_local(text)            # here at the desk, also when the last sentence came from the phone
        if here.voice.enabled:
            here.voice.expect()
        await asyncio.sleep(7 if here.voice.enabled else 2)
        until = time.monotonic()+60
        while not here.free() and time.monotonic()<until:
            await asyncio.sleep(.5)
    if not mine or time.monotonic()-mine[2]>FORGET or timing():
        return
    with contextlib.suppress(music.Problem):
        now = await music.session('now')
        if now.get('session') and not now.get('playing') and (now.get('title'),now.get('app'))==mine[:2]:      # the user did nothing with it in the meantime
            await music.session('play')

# The page hears it together with the rest about the camera
_state = webcam.state
def with_desk():
    data = _state()
    return dict(data,desk=state()) if data.get('on') else data
webcam.state = with_desk
