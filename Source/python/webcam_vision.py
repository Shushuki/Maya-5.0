"""The camera that stays open while the user wants it: a small live picture on the page, hand signs, and looking at what is held up.

Pictures exist only in memory. They go to the page on this PC and to the picture model in Ollama on this PC, nowhere else. The camera
opens only when the user asks for it, the page shows that it is on, and it closes when the page closes. What a hand can do is fixed
here: stop talking, say yes to a question that is open, look, the microphone, and the mouse when the user switched that on.
"""
import asyncio
import contextlib
import json
import math
import os
import re
import secrets
import threading
import time
from collections import deque
import activity
import team
from config import env,DATA,MODELS

MODEL = MODELS/'hand_landmarker.task'
SETUP = 'Run Webcam-Setup.cmd once, with me closed. Then I can follow your hands.'
BONES = ((0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),(13,17),(17,18),(18,19),(19,20),(0,17))
camera = None            # the open camera, else None
host = None              # the page: async emit(kind,data), async sign(action,since), async say(text), free() -> bool

class Problem(RuntimeError):
    """A sentence for the user."""

def number(name,default,low,high):
    try:
        return min(high,max(low,float(env(name,str(default)))))
    except ValueError:
        return default

# ---- hand signs ----

# What a sign can do, as it is named on the page. A sentence of the user is kept as "say:pause the music".
ACTIONS = dict(interrupt='Stop talking and listen',approve='Say yes',describe='Look at what I show',mic='Microphone on or off',talk='Start listening',clip='Save a replay in OBS',off='Nothing')
NAMES = dict(palm='Open palm',thumb='Thumbs up',peace='Peace sign',fist='Fist',point='Pointing up',three='Three fingers',pinch='Pinch')
DEFAULT = dict(palm=('interrupt',1.0),thumb=('approve',.8),peace=('describe',.6),fist=('mic',1.5),point=('off',1.0),three=('off',1.0))
CHOSEN = DATA/'gestures.json'        # what the user changed on the page or by voice. It goes before .env
SHORTEST,LAST = .3,5.0

def chosen():
    try:
        data = json.loads(CHOSEN.read_text(encoding='utf-8'))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}

def fine(action):
    """The action when it is one, or the user's own sentence as "say:...", else ''."""
    action = ' '.join(str(action or '').split())
    if action.lower() in ACTIONS:
        return action.lower()
    return action[:204] if re.fullmatch(r'say:.{2,200}',action) else ''

def settings():
    """{sign: (action, seconds to hold)}. In .env: GESTURE_PALM=interrupt,1.0"""
    found,mine = {},chosen()
    for sign,(action,hold) in DEFAULT.items():
        what,_,seconds = env('GESTURE_'+sign.upper(),'').strip().partition(',')
        row = mine.get(sign)
        if isinstance(row,dict):
            what,seconds = str(row.get('action') or ''),str(row.get('hold') or '')
        try:
            hold = min(LAST,max(SHORTEST,float(seconds))) if seconds.strip() else hold
        except ValueError:
            pass
        found[sign] = fine(what) or action,hold
    return found

def rest():
    """Seconds between two signs."""
    value = chosen().get('rest')
    return min(10.,max(.5,float(value))) if type(value) in (int,float) else Holding.REST

# A hand can be seen wrongly, so a sign never starts something that costs money, deletes or goes out, and is never a hidden yes.
RISKY = re.compile(r"(?<![a-z])(?:pay|payment|buy|purchase|order|check ?out|delete|remove|erase|forget|wipe|format|transfer|donate|bid|subscribe|go live|start (?:the |my )?(?:live ?)?stream|send|submit|post|publish|e-?mail|reply|uninstall|kj\u00f8p|betal|slett|bestill|send)(?![a-z])",re.I)
def change(sign,action=None,hold=None):
    """Keeps a new setting and uses it at once. Raises Problem with a sentence when it cannot be."""
    if sign not in DEFAULT:
        raise Problem('I do not know that hand sign.')
    old,time_ = settings()[sign]
    if action is not None:
        old = fine(action)
        if not old:
            raise Problem('Write the sentence that this sign should say.' if str(action).startswith('say:') else 'A hand sign cannot do that.')
        if old.startswith('say:'):
            import tasks
            words = old[4:].strip()
            if RISKY.search(words):
                raise Problem('Not with a hand sign. Buying, sending, deleting and going live need your voice or a click, because a hand can be seen wrongly.')
            if tasks.agrees(words.lower().strip(' .!')):
                raise Problem('For that, choose: Say yes. Then only a hand that goes up after the question counts.')
    if hold is not None:
        if type(hold) not in (int,float) or hold!=hold:
            raise Problem('That is not a number of seconds.')
        time_ = round(min(LAST,max(SHORTEST,float(hold))),1)
    keep(dict(chosen(),**{sign:dict(action=old,hold=time_)}))
    return old,time_

def keep(data):
    CHOSEN.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf-8')
    renew()

def renew():
    if camera:
        camera.holding.rules,camera.holding.REST = settings(),rest()

def reset():
    CHOSEN.unlink(missing_ok=True)
    renew()

def meaning(action):
    return f'"{action[4:]}"' if action.startswith('say:') else ACTIONS[action].lower()

def signs():
    """For the page."""
    return dict(rows=[dict(sign=s,name=NAMES[s],action='say' if a.startswith('say:') else a,text=a[4:] if a.startswith('say:') else '',hold=h) for s,(a,h) in settings().items()],
        actions=[dict(id=k,name=v) for k,v in ACTIONS.items() if k!='off']+[dict(id='say',name='Say a sentence of mine'),dict(id='off',name=ACTIONS['off'])],rest=rest(),hands=MODEL.is_file())

def reach(a,b):
    return math.hypot(a[0]-b[0],a[1]-b[1])

def sign_of(p):
    """The sign that 21 points of one hand make, or ''. p: (x,y) in the same unit both ways, y down."""
    size = reach(p[0],p[9])
    if size<1e-6:
        return ''
    # A finger is straight when its tip is clearly further from the wrist than its middle joint, and bent when it is nearer.
    far = [reach(p[0],p[tip])/max(1e-6,reach(p[0],p[tip-2])) for tip in (8,12,16,20)]
    straight,bent = [f>1.18 for f in far],[f<1.02 for f in far]
    up = p[0][1]-p[9][1]>.55*size                             # the hand stands upright
    thumb_out = reach(p[4],p[5])>.62*size and reach(p[4],p[17])>reach(p[3],p[17])
    if all(straight) and thumb_out and up and reach(p[8],p[20])>.75*size:
        return 'palm'
    if straight[0] and straight[1] and bent[2] and bent[3] and up and reach(p[8],p[12])>.32*size:
        return 'peace'
    if up and straight[0] and all(bent[1:]) and not thumb_out:
        return 'point'
    if up and all(straight[:3]) and bent[3] and reach(p[8],p[16])>.45*size:
        return 'three'
    if all(bent):
        knuckles = min(p[i][1] for i in (5,6,9,10,13,14,17,18))
        if p[4][1]<knuckles-.28*size and p[4][1]<p[3][1]<p[2][1] and abs(p[4][0]-p[2][0])<.75*(p[2][1]-p[4][1]):
            return 'thumb'
        if min(reach(p[4],p[i]) for i in (5,6,9,10,14))<.55*size:
            return 'fist'
    return ''

def pinched(p,was=False):
    """Thumb and index finger together. It lets go a little later than it grabs, so it does not flicker."""
    size = reach(p[0],p[9])
    return size>1e-6 and reach(p[4],p[8])<(.42 if was else .26)*size and reach(p[0],p[8])>1.05*size

class Holding:
    """A sign counts once: held long enough, then let go, and not again right away."""
    GAP,REST = .3,1.5          # seconds that the tracker may lose the sign, and rest after a sign
    def __init__(self,rules=None):
        self.rules = rules or settings()
        self.sign,self.began,self.seen,self.fired,self.last = '',0,0,False,-1e9
    def feed(self,sign,now):
        """(action, when the hand went up) at the moment that a sign counts, else None."""
        if sign and sign==self.sign:
            self.seen = now
        elif sign:
            self.sign,self.began,self.seen,self.fired = sign,now,now,False
        elif self.sign and now-self.seen>self.GAP:
            self.sign,self.fired = '',False
        action,hold = self.rules.get(self.sign,('off',1))
        if not sign or self.fired or action=='off' or now-self.began<hold-.001 or now-self.last<self.REST:
            return None
        self.fired,self.last = True,now
        return action,self.began
    def progress(self,now):
        action,hold = self.rules.get(self.sign,('off',1))
        return 0 if not self.sign or action=='off' else 1 if self.fired else min(1,(now-self.began)/hold)

class AirMouse:
    """Pinch and move the hand: the pointer moves along, as on a touchpad. A short pinch without moving is a click."""
    def __init__(self,move,click):
        self.move,self.click,self.on = move,click,False
        self.speed = number('AIR_MOUSE_SPEED',2.2,.3,8)
        self.reset()
    def reset(self):
        self.down,self.at,self.start,self.way,self.rest = False,None,0,0,(0,0)
    def feed(self,p,now):
        """p: the points of the hand, 0 to 1 across the picture, mirrored, or None."""
        was,self.down = self.down,bool(p) and pinched(p,self.down)
        if not self.down:
            if was and p and now-self.start<.4 and self.way<.025:       # a hand that disappears does not click
                self.click()
            self.at = None
            return
        x,y = (p[4][0]+p[8][0])/2,(p[4][1]+p[8][1])/2
        if not was:
            self.start,self.way,self.at,self.rest = now,0,(x,y),(0,0)
            return
        x,y = self.at[0]+(x-self.at[0])*.55,self.at[1]+(y-self.at[1])*.55      # calms a trembling hand
        dx,dy = x-self.at[0],y-self.at[1]
        self.at = x,y
        self.way += math.hypot(dx,dy)
        if self.way<.012:
            return
        mx,my = self.rest[0]+dx*1920*self.speed,self.rest[1]+dy*1920*self.speed
        self.rest = mx-int(mx),my-int(my)
        if int(mx) or int(my):
            self.move(int(mx),int(my))

# ---- the camera ----

def thumb_of(frame):
    """A tiny grey picture without the brightness of the room, to compare two moments."""
    import cv2
    import numpy as np
    small = cv2.GaussianBlur(cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(64,36),interpolation=cv2.INTER_AREA),(3,3),0).astype(np.float32)
    return small-small.mean()

def differs(a,b):
    """How much of the picture is different, 0 to 1."""
    import numpy as np
    return float((np.abs(a-b)>22).mean())

class Pace:
    """Measures how many pictures the camera gives. When HD is slow, it tries the small size and keeps what is clearly faster."""
    SLOW,STUCK = 20,8
    def __init__(self,size):
        self.size,self.stage,self.hd,self.speed = size,'hd',0,0
        self.bad,self.low = 0,0
        self.again()
    def again(self):
        self.first,self.n = None,0
    def frame(self,now,shape=None):
        if self.first is None:
            self.first,self.n = now+.7,0                       # the first pictures come irregularly
        if now<self.first:
            return
        self.n += 1
        if now-self.first<1.2:
            return
        self.speed = self.n/(now-self.first)
        self.low = min(self.low or self.speed,self.speed)
        self.bad = self.bad+1 if self.stage=='done' and self.speed<self.STUCK else 0
        if self.stage=='hd':
            if self.speed>=self.SLOW:
                self.stage = 'done'
            else:
                self.hd,self.stage = self.speed,'small'
                self.size(640,480)
        elif self.stage=='small':
            self.stage = 'done'
            if self.speed<self.hd*1.4:                         # not the size but, for example, a dark room makes it slow
                self.size(Camera.W,Camera.H)
        self.again()

class Camera:
    W,H = 1280,720
    def __init__(self):
        self.key = secrets.token_hex(16)
        self.lock = threading.Condition()
        self.frames = deque(maxlen=12)            # (time, picture): the last half second, in memory only
        self.count = 0
        self.out,self.waiters,self.wanted = (0,b''),[],0        # the newest JPEG for the page, and who waits for the next one
        self.shown,self.shown_from,self.speed,self.mode = 0,0,0,''
        self.closed,self.ready = threading.Event(),threading.Event()
        self.trouble,self.hands_note = '',''
        self.points,self.points_at,self.took = None,0,0
        self.holding,self.mouse = Holding(),AirMouse(*pointer())
        self.holding.REST = rest()
        self.badge,self.badge_until = '',0
        self.loop = asyncio.get_running_loop()
        self.opened = time.time()
        self.film = None                          # the recorder, while the user records
        threading.Thread(target=self.read,daemon=True).start()
        threading.Thread(target=self.draw,daemon=True).start()

    def read(self):
        """Its own thread, so talking and the page never wait for the camera."""
        cam = None
        try:
            import cv2
            index = int(number('WEBCAM_INDEX',0,0,9))
            start = lambda:cv2.VideoCapture(index,cv2.CAP_DSHOW) if os.name=='nt' else cv2.VideoCapture(index)
            cam = start()
            # Compressed pictures: without them most webcams give 5 to 10 HD pictures a second. The number of pictures a second is
            # not set, because on Windows that starts the camera again and can lose the compressed format.
            def size(w,h):
                for what,value in ((cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*'MJPG')),(cv2.CAP_PROP_FRAME_WIDTH,w),(cv2.CAP_PROP_FRAME_HEIGHT,h)):
                    cam.set(what,value)
            size(self.W,self.H)
            pace = Pace(size)
            missed,fresh = 0,False
            while not self.closed.is_set():
                ok,frame = cam.read()
                if not ok:
                    missed += 1
                    if missed>40:
                        raise OSError('no picture')
                    time.sleep(.05)
                    continue
                missed = 0
                now = time.monotonic()
                with self.lock:
                    if self.closed.is_set():          # closed while this picture came in: it is not kept
                        break
                    self.frames.append((now,frame))
                    self.count += 1
                    self.lock.notify_all()
                self.ready.set()
                film = self.film
                if film:
                    film.frame(now,frame)
                pace.frame(now,frame.shape)
                self.speed,self.mode = pace.speed,f'{frame.shape[1]}x{frame.shape[0]}'
                if pace.bad>=2 and not fresh and not film:
                    # Some webcams get stuck at a few pictures a second until they are opened again. Once is enough: a dark room stays slow.
                    fresh = True
                    activity.event('webcam',f'stuck at {pace.speed:.0f} a second / opening it again')
                    cam.release()
                    cam = start()
                    if self.closed.is_set():
                        break
                    size(frame.shape[1],frame.shape[0])
                    pace.bad = 0
                    pace.again()
        except Exception as exc:
            self.trouble = str(exc)[:80] or type(exc).__name__
        finally:
            if cam is not None:
                cam.release()
            self.ready.set()
            with self.lock:
                self.lock.notify_all()
            if self.trouble and not self.closed.is_set():
                self.later(lost,self)

    def later(self,fn,*args):
        """Run a coroutine function on Jarvis's own loop."""
        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(lambda:asyncio.ensure_future(fn(*args)))

    def newer(self,count,wait=1):
        """(count, picture) of a picture newer than count, or (count, None)."""
        with self.lock:
            self.lock.wait_for(lambda:self.count>count or self.closed.is_set() or self.trouble,wait)
            return (self.count,self.frames[-1][1]) if self.count>count and self.frames else (count,None)

    def best(self):
        """The sharpest picture of the last half second."""
        import cv2
        with self.lock:
            now = time.monotonic()
            rows = [f for t,f in self.frames if now-t<.7] or [f for _,f in list(self.frames)[-1:]]
        if not rows:
            raise Problem('The camera gives no picture.')
        return max(rows[::3] or rows,key=lambda f:cv2.Laplacian(cv2.cvtColor(cv2.resize(f,(640,360)),cv2.COLOR_BGR2GRAY),cv2.CV_64F).var())

    # -- hands --

    def follow(self):
        """Its own thread too. It always takes the newest picture and skips the ones it had no time for."""
        try:
            finder = tracker()
        except Problem as exc:
            self.hands_note = str(exc)
            self.later(show)
            return
        except Exception as exc:
            activity.event('webcam','hands not ready / '+type(exc).__name__)
            self.hands_note = SETUP
            self.later(show)
            return
        self.later(show)
        at,last,failed = 0,-1,0
        try:
            while not self.closed.is_set():
                playing = bool(team.game)
                if playing:                        # a game needs the processor, and a hand must not reach into it
                    self.mouse.reset()
                    if not studio():               # with OBS open, a thumb clips the moment and a palm stops his voice
                        self.points = None
                        self.closed.wait(.5)
                        continue
                at,frame = self.newer(at)
                if frame is None:
                    if self.trouble:
                        return
                    continue
                now = time.monotonic()
                stamp = max(last+1,round(now*1000))
                last = stamp
                try:
                    points = finder(frame,stamp)
                    failed = 0
                except Exception as exc:
                    failed += 1
                    if failed>20:
                        activity.event('webcam','hands stopped / '+type(exc).__name__)
                        self.hands_note = 'The hand tracker stopped.'
                        self.later(show)
                        return
                    continue
                self.took = self.took*.9+(time.monotonic()-now)*100 if self.took else (time.monotonic()-now)*1000
                self.hand(points,frame.shape[1]/frame.shape[0],now,playing)
                self.closed.wait(max(0,(.12 if playing else .04)-(time.monotonic()-now)))          # 25 times a second is plenty, and 8 during a game
        finally:
            getattr(finder,'close',lambda:None)()

    def hand(self,points,wide,now,playing=False):
        """points: 21 of (x,y) from 0 to 1, or None."""
        self.points,self.points_at = points,now
        even = [((1-x)*wide,y) for x,y in points] if points else None        # mirrored, and the same unit both ways
        if self.mouse.on and not playing:
            self.mouse.feed(even,now)
        # While a hand works the mouse, its shapes between two pinches mean nothing, only a clear sign does.
        sign = '' if not points or self.mouse.on and self.mouse.down else sign_of(even)
        hit = self.holding.feed(sign,now)
        if hit:
            action,since = hit
            # A fist is what a hand at the wheel looks like, so it does nothing in a game.
            if playing and (self.holding.sign=='fist' or action in ('describe','mic')):
                return
            activity.event('webcam','sign / '+action.partition(':')[0])
            self.badge,self.badge_until = NAMES[self.holding.sign],now+1.6
            if host:
                self.later(host.sign,action,now-since)

    def label(self):
        now = time.monotonic()
        if now<self.badge_until:
            return self.badge,1
        if self.mouse.on and self.mouse.down:
            return 'Air mouse',1
        return (NAMES.get(self.holding.sign,''),self.holding.progress(now)) if self.holding.rules.get(self.holding.sign,('off',1))[0]!='off' else ('',0)

    # -- the small picture on the page --

    def draw(self):
        """Its own thread as well: makes a JPEG of every new picture, but only while the page asks for them."""
        at = 0
        while not self.closed.is_set() and not self.trouble:
            if time.monotonic()-self.wanted>2:
                self.closed.wait(.05)
                continue
            at,frame = self.newer(at)
            if frame is None:
                continue
            try:
                data = self.small(frame)
            except Exception as exc:
                activity.event('webcam','picture / '+type(exc).__name__)
                self.closed.wait(1)
                continue
            if not self.loop.is_closed():
                self.loop.call_soon_threadsafe(self.publish,at,data)

    def publish(self,at,data):
        self.out = at,data
        rows,self.waiters = self.waiters,[]
        for w in rows:
            if not w.done():
                w.set_result(None)

    async def picture(self,after):
        """(number, JPEG) of the first picture after this number. The page asks for the next one when it has shown the last, so
        nothing can pile up on the way and the picture is never old."""
        self.wanted = time.monotonic()
        if self.out[0]<=after:
            w = self.loop.create_future()
            self.waiters.append(w)
            try:
                await asyncio.wait_for(w,2)
            except asyncio.TimeoutError:
                return after,b''
        self.shown_from = self.shown_from or time.monotonic()
        self.shown += 1
        return self.out

    def report(self):
        """For Logs."""
        page = self.shown/max(.1,time.monotonic()-self.shown_from) if self.shown_from else 0
        return f'{self.mode} / camera {self.speed:.0f} a second / page {page:.0f} a second'+(f' / hands {self.took:.0f} ms' if self.took else '')

    def small(self,frame):
        """One JPEG, as in a mirror, with the bones of the hand and the sign drawn on it."""
        import cv2
        wide = 480
        high = round(frame.shape[0]*wide/frame.shape[1])
        img = cv2.flip(cv2.resize(frame,(wide,high),interpolation=cv2.INTER_AREA),1)
        points = self.points if time.monotonic()-self.points_at<.35 else None
        if points:
            dots = [(round((1-x)*wide),round(y*high)) for x,y in points]
            for a,b in BONES:
                cv2.line(img,dots[a],dots[b],(0,184,255),2,cv2.LINE_AA)
            for d in dots:
                cv2.circle(img,d,3,(60,20,220),-1,cv2.LINE_AA)
        text,part = self.label()
        if text:
            cv2.rectangle(img,(0,high-30),(wide,high),(12,10,10),-1)
            cv2.rectangle(img,(0,high-4),(round(wide*part),high),(0,184,255),-1)
            cv2.putText(img,text,(12,high-11),cv2.FONT_HERSHEY_SIMPLEX,.55,(150,217,255),1,cv2.LINE_AA)
        return cv2.imencode('.jpg',img,[cv2.IMWRITE_JPEG_QUALITY,72])[1].tobytes()

    def close(self):
        self.closed.set()
        with self.lock:
            self.lock.notify_all()
            self.frames.clear()
        self.points = None

def tracker():
    """fn(picture, milliseconds) -> 21 points of one hand or None, with MediaPipe. mediapipe.solutions does not exist any more in the
    versions of today, so this is the hand landmarker that came instead. It needs its model file, which Webcam-Setup.cmd fetches."""
    if not MODEL.is_file():
        raise Problem(SETUP)
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions,vision
    except Exception as exc:
        activity.event('webcam','mediapipe / '+type(exc).__name__)
        raise Problem(SETUP) from None
    import cv2
    # The bytes instead of the path: a folder name with special letters is then no problem.
    finder = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=MODEL.read_bytes()),
        running_mode=vision.RunningMode.VIDEO,num_hands=1,min_hand_detection_confidence=.6,min_hand_presence_confidence=.6,min_tracking_confidence=.5))
    def find(frame,stamp):
        small = cv2.resize(frame,(640,round(frame.shape[0]*640/frame.shape[1])),interpolation=cv2.INTER_AREA)
        found = finder.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(small,cv2.COLOR_BGR2RGB)),stamp).hand_landmarks
        return [(p.x,p.y) for p in found[0]] if found else None
    find.close = finder.close
    return find

def pointer():
    import sys
    desktop = sys.modules.get('jarvis_plugin_desktop')
    return (desktop.pointer_move,desktop.pointer_click) if desktop else (lambda x,y:None,lambda:None)

# ---- on and off ----

def on():
    return camera is not None and not camera.trouble and not camera.closed.is_set()

def state():
    if not on():
        return dict(on=False)
    film = camera.film
    return dict(on=True,rec=round(film.seconds) if film else None,key=camera.key,hands=not camera.hands_note,note=camera.hands_note,mouse=camera.mouse.on,watch=watching())

async def show():
    if host:
        await host.emit('webcam',state())

async def open_camera():
    """Returns True when it was closed before."""
    global camera
    if on():
        return False
    if camera:
        camera.close()
    cam = camera = Camera()
    await asyncio.to_thread(cam.ready.wait,12)
    if cam.trouble or not cam.frames or cam.closed.is_set():
        cam.close()
        if camera is cam:
            camera = None
        raise Problem('The camera is not available. Another program may be using it, or Windows does not allow it under Privacy, Camera.')
    threading.Thread(target=cam.follow,daemon=True).start()
    activity.event('webcam','open')
    await show()
    return True

async def close_camera():
    """Returns True when it was open."""
    global camera
    old,camera = camera,None
    stop_watching()
    if old is None:
        return False
    old.close()                              # the light goes off first, then the file is finished
    old.publish(*old.out)
    saved = await finish(old)
    activity.event('webcam','closed / '+old.report())
    await show()
    if saved and host:
        await host.emit('log',saved)
    return True

async def lost(cam):
    if camera is cam:
        activity.event('webcam','lost / '+cam.trouble)
        filming = bool(cam.film)
        await close_camera()
        if host:
            await host.say('I lost the camera.'+(' What I recorded is saved.' if filming else ''))

# ---- recording ----

def recording():
    return on() and camera.film is not None

_opened = False          # the camera was opened only to record, so it closes afterwards
async def start_recording():
    """Returns a sentence."""
    global _opened
    import recorder
    if recording():
        return 'I am already recording.'
    opened = await open_camera()
    cam = camera
    try:
        film = await asyncio.to_thread(recorder.Recorder,cam.frames[-1][1].shape,cam.speed,None,lambda text:cam.later(broken,cam,text))
    except Exception as exc:
        if opened:
            await close_camera()
        activity.event('webcam','recording failed / '+type(exc).__name__)
        return str(exc)[:200] or 'I could not start recording.'
    if camera is not cam or cam.film:            # closed, or asked twice, in that moment
        film.done.set()
        with contextlib.suppress(OSError):
            await asyncio.to_thread(film.stop)
        return 'The camera was closed.' if camera is not cam else 'I am already recording.'
    cam.film,_opened = film,opened
    activity.event('webcam','recording'+(' with sound' if film.ears else ''))
    await show()
    return 'Recording.'+('' if film.ears or env('WEBCAM_RECORD_AUDIO','1').strip()=='0' else ' Without sound, because ffmpeg is not installed.' if not film.ffmpeg else ' Without sound, because the microphone did not open.')

async def finish(cam):
    """Closes the file of this camera, if there is one. Returns the sentence about it, or ''."""
    import recorder
    film,cam.film = cam.film,None
    if not film:
        return ''
    try:
        path,seconds,sound = await asyncio.to_thread(film.stop)
    except Exception as exc:
        return 'The recording could not be saved. '+str(exc)[:150]
    if host:
        await host.emit('log','Saved · '+str(path))
    return f'Saved {recorder.length(seconds)} of video {recorder.spoken(path)}.'

async def stop_recording():
    global _opened
    if not recording():
        return 'I am not recording.'
    said = await finish(camera)
    if _opened:
        _opened = False
        await close_camera()
        said += ' The camera is off again.'
    await show()
    return said

async def broken(cam,text):
    if cam.film:
        said = await finish(cam)
        await show()
        if host:
            await host.say(text+' '+said)

def shot():
    """What eyes.camera() gives, from the open camera."""
    import cv2
    import eyes
    from PIL import Image
    return eyes.Shot(Image.fromarray(cv2.cvtColor(camera.best(),cv2.COLOR_BGR2RGB)),source='camera')

async def look(question='What am I holding?'):
    """Looks at the picture of this moment. No question first: the camera is on because the user switched it on."""
    import eyes
    if not on():
        raise Problem('The camera is off. Say: open the webcam.')
    global _last
    _last = time.monotonic(),question
    picture = eyes.keep(await asyncio.to_thread(shot))
    eyes.note('webcam')
    if camera:
        camera.badge,camera.badge_until = 'Looking',time.monotonic()+1.5
    return await eyes.ask(eyes.CAMERA+question,[eyes.jpeg(picture.image,(1280,960))],model=env('WEBCAM_VISION_MODEL','').strip())

# ---- keep watching ----

_watch = None
def studio():
    """Is OBS connected? Then a thumb without a question to answer saves a replay."""
    import sys
    obs = sys.modules.get('jarvis_plugin_obs_tools')
    return bool(obs and obs.status.get('on'))

def watching():
    return _watch is not None and not _watch.done()

def stop_watching():
    global _watch
    old,_watch = _watch,None
    if old and not old.done():
        old.cancel()
    return bool(old)

def start_watching():
    global _watch
    stop_watching()
    _watch = asyncio.get_running_loop().create_task(watch())

class Changes:
    """Asks the picture model only when something new stands still in view, not while a hand is still moving."""
    NEW,CALM = .07,.035
    def __init__(self,first):
        self.known = self.before = first
    def check(self,now):
        calm = differs(now,self.before)<self.CALM
        self.before = now
        return calm and differs(now,self.known)>self.NEW
    def learned(self,now):
        self.known = now

async def watch():
    import eyes
    every = number('WATCH_SECONDS',2.5,1,30)
    old,changes,last,wrong = None,None,0,0
    while on():
        cam = camera
        if not team.game and host and host.free() and cam.frames:
            frame = cam.frames[-1][1]
            now = await asyncio.to_thread(thumb_of,frame)
            if changes is None:
                changes,old = Changes(now),await asyncio.to_thread(shot)
            elif changes.check(now) and time.monotonic()-last>6:
                last = time.monotonic()
                new = await asyncio.to_thread(shot)
                try:
                    found = await eyes.ask('The first picture is from a moment ago, the second is from now, both from the user\'s own camera. Is there something new to tell, such as another object that is held up, or something that came or went? '
                        'Moving, turning or other light is nothing new. \'say\' is one short sentence to the user about what is new, and quotes text on it. Never guess who a person is, and do not judge how a person looks.',
                        [eyes.jpeg(old.image,(800,600)),eyes.jpeg(new.image,(800,600))],eyes.shape(new=eyes.YES,say=eyes.TEXT),120,model=env('WEBCAM_VISION_MODEL','').strip())
                    wrong = 0
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    wrong += 1
                    activity.event('webcam','watching failed / '+type(exc).__name__)
                    if wrong>=3:
                        await host.say('I stopped watching, because the picture model does not answer.')
                        break
                    found = {}
                changes.learned(now)
                old = new
                text = ' '.join(str(found.get('say') or '').split())[:300]
                activity.event('webcam','change / '+('told' if found.get('new') is True and text else 'nothing new'))
                # The answer took a moment. Do not talk over somebody who began to speak.
                if found.get('new') is True and text and on() and host.free():
                    await host.say(text)
        await asyncio.sleep(every)
    global _watch
    _watch = None
    await show()

# ---- how it is asked for ----

CAM = r"(?:web ?-?cam(?:era)?|camera|cam|web cam)"
OPEN = re.compile(rf"(?:open|start|turn on|switch on|activate|enable|show(?: me)?)(?: up)? (?:the |my |your )?{CAM}(?: (?:feed|view|please|up))?|turn (?:the |my |your )?{CAM} on|(?:watch|look at) me(?: (?:now|please|through the {CAM}|on the {CAM}|with the {CAM}))?|open your eyes",re.I)
CLOSE = re.compile(rf"(?:close|stop|turn off|switch off|deactivate|disable|hide|shut(?: down| off)?)(?: down)? (?:the |my |your )?{CAM}(?: (?:feed|view|please))?|turn (?:the |my |your )?{CAM} off|(?:stop|quit) (?:watching|looking at)(?: me)?|close your eyes",re.I)
KEEP = re.compile(r"(?:keep|start|continue) (?:watching|looking|an eye)(?: (?:on )?(?:me|this|it|through the \w+))?(?:,? and)? ?(?:(?:tell|say|let) (?:me )?(?:know )?(?:if|when) (?:anything|something) (?:changes|happens|is new|moves)|comment(?:ing)?(?: on (?:it|what you see))?)?|(?:turn on |start |enable )?(?:watch mode|continuous commentary|commentary(?: mode)?)(?: on)?|tell me (?:if|when) (?:anything|something) changes(?: (?:on|in front of) (?:the )?camera)?",re.I)
UNKEEP = re.compile(r"(?:stop|end|turn off|disable) (?:the )?(?:watch mode|continuous commentary|commentary(?: mode)?|commenting|telling me what changes)|(?:watch mode|commentary) off",re.I)
TOGGLE = re.compile(r"(?:toggle|switch) (?:the )?(?:continuous watch(?:ing)?|watch mode|commentary)(?: mode)?",re.I)
MOUSE = re.compile(r"(?P<on>enable|start|turn on|switch on|activate|use)?(?P<off>disable|stop|turn off|switch off|deactivate)? ?(?:the |my )?(?:gesture|air|hand|virtual)[ -]?(?:mouse|cursor|pointer)(?: (?:control|mode))?(?: (?P<late>on|off))?",re.I)
# With the camera open, these are about what the camera sees. Otherwise they are about the screen or something said before.
HERE = re.compile(r"(?:(?:now |please |hey )?look(?: at (?:this|that|it|here|me))?(?: one)?(?: here)?|what(?:'s| is) (?:this|that|it)(?: (?:thing|here|in my hands?))?|what(?:'s| is) (?:on|written on) (?:this|the|that) (?:label|box|bottle|package|card|paper|can|tin|book)|read (?:this|that|it)(?: (?:label|text|here|to me|for me))?|read what(?:'s| is) (?:on|written on) (?:this|the|that) \w+|(?:can you )?(?:describe|identify|recogni[sz]e) (?:this|that|it)(?: \w+)?|what (?:do|can) you see(?: now)?|do you (?:see|recogni[sz]e) (?:this|that|me|it)|what (?:colou?r|brand|kind(?: of \w+)?|model) is (?:this|that|it)|how many (?:fingers|\w+) (?:am i (?:holding(?: up)?|showing)|do i (?:hold|have)(?: up)?)|what am i (?:showing you|showing|doing|wearing))",re.I)

# Questions about the user or the room. Without a day or a time in them, because those belong to the calendar.
_NOW = rf"(?: (?:now|right now|here|at the moment|currently|exactly|again|(?:on|in|through|in front of|with|to|from) (?:the |my |your |this )?{CAM}|with my (?:hands?|fingers?|face|head)))*"
ME = re.compile(rf"(?:(?:can you |do you |could you )?(?:see|tell(?: me)?|say|describe|guess|know|look at|watch)(?: me)? )?what (?:am i|i am|i'm|im|are we|is he|is she|are they) (?:doing|wearing|showing(?: you)?|making|eating|drinking|pointing (?:at|to)|looking like)(?P<day> today)?{_NOW}"
    rf"|(?:how|what) do i look(?: like)?(?: today)?{_NOW}|what (?:do|does) (?:my|the) (?:\w+ )?(?:room|face|hair|shirt|desk|background|outfit) look like{_NOW}"
    rf"|(?:can|do) you see (?:me|my \w+|anything|anyone|anybody|someone|what i(?:'m| am) (?:doing|holding|wearing|showing(?: you)?)){_NOW}|am i (?:smiling|sitting|standing|waving|alone|holding (?:something|anything)|wearing .{{2,30}}){_NOW}"
    rf"|(?:who|what)(?:'s| is) (?:in (?:the|my|this) room|behind me|next to me|in front of me|on my (?:head|face|desk|shirt|t-shirt|wall)|in (?:the )?(?:background|view|front of you)){_NOW}|(?:is|are) (?:there )?(?:anyone|anybody|someone|something|people) (?:behind me|next to me|in (?:the|my) room|here){_NOW}"
    rf"|how many (?:people|persons|fingers|hands|\w+) (?:do|can) you see{_NOW}|(?:describe|look at) (?:me|my \w+|the room|this|what i(?:'m| am) (?:doing|holding|wearing)){_NOW}|what (?:colou?r|kind of \w+) (?:is|are) (?:my|this|these|the) \w+{_NOW}",re.I)
# These name the camera, so they are about it also when it is still closed. Then he asks first.
NAMED = re.compile(rf"(?:hey |now |and )?(?:what|who|how|is|are|am|can|do|does|tell|describe|look|see|read|check)\b.{{0,80}} (?:on|in|through|in front of|from|with|to) (?:the |my |your |this ){CAM}(?: .{{0,25}})?",re.I)
MORE = re.compile(r"(?:and |ok(?:ay)? |so )?(?:(?:what|how) about )?(?:now|this(?: one)?|that(?: one)?)|(?:and )?(?:look|check|try) again|(?:and )?what (?:about|is it) now|(?:and )?what do you see now",re.I)
_last = None             # (time, question) of the last look, for "and now?"
def about(s):
    """The question for the camera in this sentence, else ''."""
    s = re.sub(r'\s+',' ',s).strip(' .,!?')
    if parse(s):
        return ''
    if not on():
        return s if NAMED.fullmatch(s) and not re.search(r'\b(?:cost|price|buy|settings?)\b',s,re.I) else ''
    if _last and time.monotonic()-_last[0]<90 and MORE.fullmatch(s):
        return _last[1]
    if not re.search(rf'\b{CAM}\b',s,re.I) and re.search(r'\b(?:calendar|schedule|mails?|e-?mails?|inbox|messages?|screen|desktop|pc|computer|files?|folders?|notes?|reminders?|tasks?|downloads?|clipboard|windows?|monitor|website|page|tabs?|game|map)\b',s,re.I):
        return ''
    m = ME.fullmatch(s)
    if m and m['day'] and re.search(r'\bdoing\b',s,re.I):
        m = None             # "what am I doing today" is the calendar, also with the camera open
    return s if m or HERE.fullmatch(s) or NAMED.fullmatch(s) or seen(s) else ''

# With the camera open, other ways to ask about what is in front of it: "tell me what I have in my hand", "can you see my new hat".
ELSE = re.compile(r"\b(?:weather|news|price|prices|cost|google|internet|youtube|tik ?tok|stream|live|song|movie|when|tomorrow|yesterday|look(?:ing)? (?:up|for|into)|see (?:if|you|whether)|on (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|globe|planes?|flights?|appointments?|meetings?|second hand|hand ?writing)\b",re.I)
def seen(s):
    return bool(len(s.split())<=14 and not ELSE.search(s) and re.match(r"(?:maya,? |hey |ok(?:ay)?,? |so |and )?(?:what|who|which|how many|is|are|do|does|did|can|could|am|have|tell me|describe|look|see|read|check|guess|identify)\b",s,re.I)
        and re.search(r"\b(?:(?:do|can|could) you see|you (?:are )?seeing|i(?:'m| am) (?:holding|wearing|showing|pointing|waving|doing)|holding|wearing|in (?:my|this|the other) hands?|my (?:\w+ )?(?:hands?|fingers?|face|hair|shirt|hat|cap|glasses|beard|eyes|room|desk|wall|t-?shirt|hoodie|jacket|headset)|behind me|next to me|in front of me|look(?:s|ing)? at me|this (?:thing|object|item))\b",s,re.I))

FILM = rf"(?:video|film|clip|{CAM}|webcam video|video (?:of|with|from|on) (?:me|(?:the |my )?{CAM}))"
RECORD = re.compile(rf"(?:record|film)(?: (?:the|my|a|with (?:the|my)|from (?:the|my)))? (?:{FILM}|me)(?: (?:now|video|footage|of me|with the {CAM}))?|(?:start|begin) (?:recording|filming|to record|to film)(?: (?:the|my|a|on (?:the|my)|with (?:the|my)))? (?:{FILM}|me)(?: (?:now|video|of me))?|(?:start|begin) (?:the |my |a )?(?:{CAM}|video) recording|(?:start )?film(?:ing)? me",re.I)
UNRECORD = re.compile(rf"(?:stop|end|finish) (?:(?:the|my) )?(?:(?:{CAM}|video) )?(?:recording|filming)(?: (?:(?:the|my) )?(?:{FILM}|me|now))?",re.I)
def loose(s):
    """Only "start recording" or "stop recording", when neither OBS nor anything else felt meant."""
    m = re.fullmatch(r'(start|begin|stop|end) (?:the |a )?recording(?: now)?',re.sub(r'\s+',' ',s).strip(' .?!'),re.I)
    return ('start_webcam_recording' if m[1].lower() in ('start','begin') else 'stop_webcam_recording',{}) if m else None

SIGN = r"(?:(?:an? |the |my )?(?:(?:hand )?(?:sign|gesture)(?: for| of| with)? )?(?:an? |the |my )?(?P<sign>open palm|(?:open |flat )?(?:palm|hand)|thumbs? ?up|thumb|peace(?: sign)?|v[ -]?sign|two fingers|(?:closed )?fist|pointing(?: up| finger)?|(?:one|index) finger|point(?:ing)? up|three fingers)(?: (?:sign|gesture))?)"
SIGN_OF = (('palm','palm|hand'),('thumb','thumb'),('peace','peace|v.?sign|two'),('fist','fist'),('point','point|one|index'),('three','three'))
DOES = (('interrupt',r"(?:stop|interrupt|silence|shut|quiet)(?:s)?(?: (?:you|him|her|maya|talking|yourself|everything|speaking))*(?: up)?(?: and listen)?|be quiet|make (?:you|him) (?:stop|quiet)(?: talking)?|(?:make )?(?:you|him) stop talking"),
    ('approve',r"(?:say |mean |means |be )?(?:a )?(?:yes|ok(?:ay)?|approve|approval|confirm|agree)(?: (?:things|it|actions?))?"),
    ('describe',r"(?:describe|look at|identify|tell me|say)(?: (?:what|the thing))?(?: (?:i am|i'm|i) (?:holding|showing|show|hold)| (?:this|it|that))(?: up)?|take a look|look"),
    ('clip',r"(?:clip (?:that|this|it)|(?:save|make|take) (?:a |the )?(?:replay|clip)(?: in obs)?|(?:a |the )?(?:replay|clip))"),
    ('mic',r"(?:(?:mute|unmute|toggle|switch|turn)(?: (?:or|and) unmute)? )?(?:my |the )?(?:mic|microphone)(?: (?:on|off|on or off|on and off))?|mute|mute me"),
    ('talk',r"(?:start |begin )?(?:listen|listening)(?: to me)?|let me talk|talk"),
    ('off',r"(?:do |does )?nothing|be off|off|(?:not )?(?:do )?anything"))
_TO = r"(?:to|so (?:that )?it|so (?:that )?you|do|does|for|should|into|as|=|mean|means|must|will)"
BIND = re.compile(rf"(?:(?:please |can you |could you )?(?:(?:make|set|change|configure|let|use|program|map|bind|put) {SIGN}(?: (?:gesture|sign))?(?:,? {_TO})* (?P<what>.+)|(?:when|if|whenever) i (?:make|show|do|give|hold up|use|hold)(?: you)? {SIGN.replace('sign>','sign2>')}(?:,| then|, then)? (?:(?:you )?(?:should|must|have to|can) |please |i want you to |it should )?(?P<what2>.+)|{SIGN.replace('sign>','sign3>')} (?:should|must|will|has to) (?P<what3>.+)))",re.I)
UNBIND = re.compile(rf"(?:turn off|disable|switch off|ignore|stop using) {SIGN}(?: (?:gesture|sign))?",re.I)
HOLD_FOR = re.compile(rf"(?:hold|make me hold|i (?:want to )?hold|set) {SIGN}(?: (?:gesture|sign))?(?: (?:for|to|at))? (?P<n>\d+(?:[.,]\d+)?|half a|one|two|three|four|five|one and a half) seconds?",re.I)
SHOW_SIGNS = re.compile(r"(?:(?:show|open|change|edit|configure|list|set up|customi[sz]e)(?: me)? (?:the |my |your )?(?:hand (?:signs?|gestures?)|gestures?)(?: (?:settings|menu|panel))?|(?:hand (?:sign|gesture)|gesture) settings|(?:what|which) (?:do (?:the |my )?)?(?:hand (?:signs|gestures)|gestures) (?:do|are there|can i use|mean|do you know)|what (?:can|do) (?:my |the )?(?:hand (?:signs|gestures)|gestures) (?:do|mean)?)",re.I)
RESET_SIGNS = re.compile(r"(?:reset|restore) (?:the |my |all )?(?:hand (?:signs|gestures)|gestures)(?: (?:to normal|back|settings|to default))?|(?:put|set) (?:the |my )?(?:hand (?:signs|gestures)|gestures) back(?: to normal)?",re.I)
def sign_named(words):
    return next(s for s,w in SIGN_OF if re.search(w,words,re.I))

def bound(s):
    """A sentence that changes what a hand sign does, else None."""
    if SHOW_SIGNS.fullmatch(s):
        return 'hand_signs',{}
    if RESET_SIGNS.fullmatch(s):
        return 'hand_signs',dict(reset=True)
    m = HOLD_FOR.fullmatch(s)
    if m:
        n = {'half a':.5,'one':1,'two':2,'three':3,'four':4,'five':5,'one and a half':1.5}.get(m['n'].lower()) or float(m['n'].replace(',','.'))
        return 'set_hand_sign',dict(sign=sign_named(m['sign']),seconds=n)
    m = UNBIND.fullmatch(s)
    if m:
        return 'set_hand_sign',dict(sign=sign_named(m['sign']),action='off')
    m = BIND.fullmatch(s)
    if not m:
        return None
    sign,what = sign_named(m['sign'] or m['sign2'] or m['sign3']),(m['what'] or m['what2'] or m['what3']).strip(' ,.')
    known = next((a for a,wording in DOES if re.fullmatch(wording,what,re.I)),None)
    if known:
        return 'set_hand_sign',dict(sign=sign,action=known)
    what = re.sub(r'^(?:say|run|do)[:,]? (?=\w+ \w)','',what,flags=re.I)
    return ('set_hand_sign',dict(sign=sign,action='say:'+what[:200])) if len(what)>3 else None

def parse(s):
    """(tool, arguments), else None."""
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    found = bound(s)
    if found:
        return found
    if RECORD.fullmatch(s) or on() and not recording() and (loose(s) or ('',))[0]=='start_webcam_recording':
        return 'start_webcam_recording',{}
    if UNRECORD.fullmatch(s) and (recording() or re.search(rf'{CAM}|video|film',s,re.I)):
        return 'stop_webcam_recording',{}
    if TOGGLE.fullmatch(s):
        return 'toggle_continuous_watch',{}
    if UNKEEP.fullmatch(s):
        return 'keep_watching',dict(on=False)
    if CLOSE.fullmatch(s) and (on() or re.search(CAM,s,re.I)):
        return 'close_webcam',{}
    if OPEN.fullmatch(s):
        return 'open_webcam',{}
    if KEEP.fullmatch(s) and (on() or not re.fullmatch(r'(?:keep|start|continue) (?:watching|looking)(?: (?:it|this))?',s,re.I)):
        return 'keep_watching',dict(on=True)
    m = MOUSE.fullmatch(s)
    if m and (m['on'] or m['off'] or m['late']):
        return 'gesture_mouse',dict(on=not (m['off'] or (m['late'] or '').lower()=='off'))
    return None
