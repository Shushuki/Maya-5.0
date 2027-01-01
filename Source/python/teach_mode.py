"""Watch me once: the user shows a task, Jarvis keeps it as numbered steps with blanks, and does it again with new details.

Watching starts only when the user asks, shows on the page, and ends by itself after five minutes. Pictures stay in memory and
go only to the local model. Typed text counts only when Windows says that the field is not a password field.
Doing it again uses the same eyes and hands as "click Save": the same windows stay closed for him. He stops before every save,
send, submit, delete or payment, and before the last step, and goes on only after the user's own yes.
"""
import asyncio
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
import activity
import clock
import eyes
import journal
import registry
import sfx
import tasks
import team
import visual
from config import CODE

LONGEST,MOST,PICTURES = 300,150,40       # seconds, actions and pictures of one demonstration
recorder = None                          # the demonstration that runs now
replay = None                            # the task that is done again now, or that waits

class Problem(eyes.Problem):
    pass

def note(what):
    activity.event('teach',what)

# ---- what happened: pure logic, without devices ----

KEYS = {'enter','tab','esc','delete','up','down','left','right','home','end','page_up','page_down','f2','f5'}
SECRET = re.compile(r'passw|passord|\bpin\b|cvc|cvv|card ?number|kortnummer|security code|sikkerhetskode|personnummer|fødselsnummer|social security|\bssn\b',re.I)

EDITORS = {'notepad.exe','winword.exe','wordpad.exe','excel.exe','soffice.bin','notepad++.exe','onenote.exe','outlook.exe','olk.exe'}
LAG = .25                # seconds after a Tab or click before Windows' answer is about the new field

class Field:
    """Something Windows describes: the field with the keyboard, or the thing under the mouse."""
    def __init__(self,name='',kind='',rect=(0,0,0,0),password=False,id='',value=None):
        self.name,self.kind,self.rect,self.password,self.id,self.value = ' '.join(str(name or '').split())[:80],kind,tuple(rect),bool(password),str(id),value
    @classmethod
    def read(cls,row):
        try:
            name,kind,x,y,w,h,password,key,value = row
            return cls(name,str(kind),(int(x),int(y),int(w),int(h)),password,key,value)
        except (TypeError,ValueError):
            return None
    def safe(self,window):
        # In a browser the whole page can have the keyboard while a password box in it stays unseen. That is not certain enough.
        return self.kind in eyes.FIELDS and (self.kind!='Document' or window['exe'] in EDITORS) and not self.password and not SECRET.search(self.name)

class Log:
    """Turns clicks, keys and what Windows says about the field into actions."""
    def __init__(self):
        self.actions = []
        self.typing = None
        self.pending = []            # keys whose field is not known yet
        self.focus = self.under = None
        self.since = self.seen = -9.0            # the last Tab, click or change of window, and Windows' last answer
        self.where = self.old = None
        self.first = '',None                     # the field that has the keyboard, and what stood in it when he came there
    def add(self,kind,t,window,**more):
        if len(self.actions)<MOST:
            self.actions.append(dict(kind=kind,t=t,window=window,**more))
            return self.actions[-1]
    def info(self,t,focus,under):
        """Windows' newest answer. A key counts once the field is known from before and after it."""
        wait = []
        for at,window,key in self.pending:
            if t<at+LAG or not self.sure(t,focus):
                wait.append((at,window,key))
                continue
            before = self.focus if self.sure(self.seen,self.focus) else focus
            self.letter(at,window,key,before,focus)
        self.pending = wait
        if focus and focus.id!=self.first[0]:
            self.first = focus.id,focus.value
        if self.typing and focus and focus.id==self.typing['id'] and focus.safe(self.typing['window']) and focus.value:
            self.typing['value'] = focus.value
        self.focus,self.under,self.seen = focus,under,t
    def sure(self,t,focus):
        """Is this answer about the field after the last Tab or click? When it still names the old one, it may simply be late."""
        return t>=self.since+LAG and (not focus or focus.id!=self.old or t>=self.since+1.5)
    def letter(self,t,window,key,before,after):
        safe = bool(before and after and before.safe(window) and after.safe(window))
        now = self.typing
        if not now or now['id']!=(before.id if before else '') or now['window']['hwnd']!=window['hwnd'] or now['secret']!=(not safe):
            self.close()
            now = self.typing = dict(t=t,window=window,id=before.id if before else '',field=before.name if before else '',kind_of=before.kind if before else '',text='',start=self.first[1] if safe and before and before.id==self.first[0] else before.value if safe else None,value=None,secret=not safe,last=t)
        now['last'] = t
        if not safe:
            return                   # only that something was typed, never what
        if key=='backspace':
            now['text'] = now['text'][:-1]
        elif len(now['text'])<500:
            now['text'] += key
        if after.id==now['id'] and after.value:
            now['value'] = after.value
    def close(self):
        now,self.typing = self.typing,None
        if not now:
            return
        text = now['text']
        # What stands in the field in the end is better than the keys: it includes corrections and suggestions.
        if now['value'] and not now['start'] and now['kind_of']!='Document' and '\n' not in now['value']:
            text = now['value'].strip()
        if not now['secret'] and journal.sensitive.search(text):
            now['secret'],text = True,''
        if text or now['secret']:
            self.add('type',now['t'],now['window'],label=now['field'],text='' if now['secret'] else text,secret=now['secret'])
    def settle(self):
        """Keys that were never confirmed stay unknown."""
        for at,window,key in self.pending:
            self.letter(at,window,key,None,None)
        self.pending = []
        self.close()
    def key(self,t,window,key):
        """One letter, 'backspace', or a named key such as 'enter' or 'ctrl+s'."""
        if window['hwnd']!=self.where:
            self.flush(t)
            self.since,self.where = t,window['hwnd']
        if len(key)==1 or key=='backspace':
            self.pending.append((t,window,key))
            return
        if key not in KEYS and not re.fullmatch(r'(?:ctrl|alt)\+(?:shift\+)?[a-z0-9]|ctrl\+enter',key):
            return
        self.flush(t)
        self.add('key',t,window,key=key,label=self.focus.name if self.focus and not self.focus.password else '')
    def flush(self,t):
        # The keys before a click or Tab belong to the field that Windows named since the one before. Without such an answer they stay unknown.
        sure = self.focus if self.sure(self.seen,self.focus) else None
        for at,window,key in self.pending:
            self.letter(at,window,key,sure,sure)
        self.pending = []
        self.close()
        self.since,self.old = t,self.focus.id if self.focus else None
    def click(self,t,window,x,y,button='left',picture=None):
        self.flush(t)
        self.where = window['hwnd']
        old = self.actions[-1] if self.actions else None
        if old and old['kind']=='click' and t-old['t']<.5 and abs(old['x']-x)<7 and abs(old['y']-y)<7 and old['button']==button and old['times']<2:
            old['times'],old['t'] = 2,t
            return
        u = self.under
        on = u and u.rect[2]>0 and u.rect[0]-3<=x<=u.rect[0]+u.rect[2]+3 and u.rect[1]-3<=y<=u.rect[1]+u.rect[3]+3
        # A whole page or list under the mouse says nothing about the button in it.
        named = on and u.name and u.kind not in ('Window','Pane','Document','Group','List','Table')
        self.add('click',t,window,label=u.name if named else '',of=u.kind if on else '',x=x,y=y,button=button,times=1,picture=picture)

def trim(actions,pad=1.0):
    """No dead time at the beginning, the end or in between: the clock starts just before the first action, and long thinking counts as a moment."""
    real = [a for a in actions if a['kind'] in ('click','type','key')]
    if not real:
        return []
    out,clock_,before = [],pad,None
    for a in sorted(real,key=lambda a:a['t']):
        clock_ += min(3.0,a['t']-before) if before is not None else 0
        before = a['t']
        out.append(dict(a,t=round(clock_,2)))
    return out

def tidy(actions):
    """Only what matters: no click into a field that is typed in next, no Tab between fields that are named anyway."""
    out = []
    for n,a in enumerate(actions):
        after = actions[n+1] if n+1<len(actions) else None
        same = after and after['window']['exe']==a['window']['exe']
        if same and after['kind']=='type' and after['label'] and (a['kind']=='click' and a['times']==1 and a['button']=='left' and (a['of'] in eyes.FIELDS or a['label']==after['label']) or a['kind']=='key' and a['key']=='tab'):
            continue
        if a['kind']=='key' and a['key']=='tab' and (not after or same and after['kind']=='click'):
            continue
        out.append(a)
    return out

# ---- the blanks ----

EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
MONTH = r'(?:jan|feb|mar|apr|may|mai|jun|jul|aug|sep|oct|okt|nov|dec|des)[a-zæøå]*\.?'
DATE = re.compile(rf'\b(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[./-]\d{{1,2}}[./-]\d{{2,4}}|\d{{1,2}}(?:st|nd|rd|th|\.)? {MONTH}(?:,? \d{{4}})?|{MONTH} \d{{1,2}}(?:st|nd|rd|th)?(?:,? \d{{4}})?)(?![\w-])',re.I)
NUMBER = r'\d{1,3}(?:[ \u00a0,.]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?'
MONEY = re.compile(rf'[$€£]\s?(?:{NUMBER})|\b(?:{NUMBER})\s?(?:kr|nok|usd|eur|gbp|dollars?|euros?|kroner|pounds?)\b|\b(?:kr|nok|usd|eur|gbp)\.?\s?(?:{NUMBER})',re.I)
TYPES = (('email',EMAIL),('date',DATE),('amount',MONEY))
GENERAL = {'email':'email','date':'date','amount':'amount'}

def slug(text,spare='text'):
    s = re.sub(r'[^a-z0-9]+','_',text.lower().replace('å','a').replace('æ','ae').replace('ø','o')).strip('_')
    s = re.sub(r'_(?:field|box|required|optional|input)$|^(?:enter|type|your|the)_','',s)
    return s[:30].strip('_') if re.match(r'[a-z]',s) else spare

def kind_of(name,value):
    """'email', 'date', 'amount' or 'text'."""
    for kind,pattern in TYPES:
        if pattern.fullmatch(value.strip()):
            return kind
    if re.search(r'amount|price|total|sum|cost|bel[oø]p|pris',name) and re.fullmatch(NUMBER,value.strip()):
        return 'amount'
    return 'text'

def blanks(actions,named=(),fixed=()):
    """({name: what the user typed}, actions with {name} in place of it).
    named: (value, name) that the model found. fixed: typed texts that are always the same."""
    found,used = {},{}
    def give(value,name):
        value = value.strip()
        if len(value)<2 or value.lower() in used:
            return
        base,n = name,2
        while name in found:
            name,n = f'{base}_{n}',n+1
        found[name],used[value.lower()] = value,name
    typed = [a for a in actions if a['kind']=='type' and a['text']]
    every = ' \n '.join(a['text'] for a in typed)
    proposed = [(str(v).strip(),slug(str(n))) for v,n in named if len(str(v).strip())>1 and str(v).strip() in every]
    for a in typed:
        text,field = a['text'].strip(),slug(a['label'],'')
        whole = kind_of(field,text)
        if whole!='text':
            give(text,field or GENERAL[whole])
            continue
        for kind,pattern in TYPES:
            for m in pattern.finditer(text):
                give(m[0],next((n for v,n in proposed if v==m[0]),GENERAL[kind]))
        inner = [(v,n) for v,n in proposed if v in text and v.lower() not in used]
        for value,name in inner:
            give(value,field if value==text and field else name)
        if text.lower() not in used and field and text not in fixed and not inner and not any(v in text for v in found.values()):
            give(text,field)             # a named field that nobody called fixed can be different next time
    def fill(text):
        for name,value in sorted(found.items(),key=lambda p:-len(p[1])):
            text = re.sub(r'(?<![\w{])'+re.escape(value)+r'(?![\w}])','{'+name+'}',text,flags=re.I)
        return text
    out = [dict(a,**({'text':fill(a['text'])} if a['kind']=='type' else {}),label=fill(a['label']) if len(a.get('label',''))>3 and a['kind']=='click' else a.get('label','')) for a in actions]
    return {n:v for n,v in found.items() if any('{'+n+'}' in a.get('text','')+a.get('label','') for a in out)},out

def fit(value,like):
    """The new value written the way the user wrote the old one: "$3,000" becomes "3000.00" when he typed "1250.00"."""
    value = value.strip()
    if MONEY.fullmatch(like) or re.fullmatch(NUMBER,like):
        m = re.search(NUMBER,value)
        if not m or kind_of('amount',value)!='amount':
            return value
        raw = m[0]
        part = re.search(r'[.,](\d{1,2})$',raw)
        whole = re.sub(r'\D','',raw[:part.start()] if part else raw)
        old = re.search(NUMBER,like)[0]
        cents = re.search(r'([.,])(\d{1,2})$',old)
        group = re.search(r'\d([ \u00a0,.])\d{3}(?!\d)',old)
        # The old amount shows how he writes thousands. Without one, only a number below a thousand is certain, so none is used.
        text = f'{int(whole):,}'.replace(',',group[1]) if group else str(int(whole))
        if cents:
            text += cents[1]+(part[1] if part else '').ljust(len(cents[2]),'0')
        elif part and int(part[1]):
            text += ('.' if group and group[1]==',' else ',' if group and group[1]=='.' else part[0][0])+part[1]
        return like.replace(old,text,1)
    if DATE.fullmatch(like):
        d = day(value)
        if not d:
            return value
        for pattern,form in ((r'\d{4}-\d{2}-\d{2}','%Y-%m-%d'),(r'\d{2}\.\d{2}\.\d{4}','%d.%m.%Y'),(r'\d{2}\.\d{2}\.\d{2}','%d.%m.%y')):
            if re.fullmatch(pattern,like):
                return d.strftime(form)
        m = re.fullmatch(r'(\d{1,2})/(\d{1,2})/(\d{4})',like)
        if m and (int(m[1])>12 or int(m[2])>12):
            return f'{d:%d/%m/%Y}' if int(m[1])>12 else f'{d:%m/%d/%Y}'
    return value

def day(text):
    """A date in words or numbers, else None."""
    from datetime import date,timedelta
    s = text.lower().strip()
    m = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})',s) or None
    try:
        if m:
            return date(int(m[1]),int(m[2]),int(m[3]))
        m = re.fullmatch(r'(\d{1,2})\.(\d{1,2})\.(\d{4})',s)
        if m:
            return date(int(m[3]),int(m[2]),int(m[1]))
        year = re.search(r',? (\d{4})$',s)
        found = clock.when(s[:year.start()] if year else s)
        if found and found[1] is None:
            return found[0].date().replace(year=int(year[1])) if year else found[0].date()
    except ValueError:
        pass
    return None

# ---- the steps ----

FINAL = re.compile(r"\b(?:save|submit|send|delete|remove|discard|pay|payment|buy|purchase|order|book|confirm|finali[sz]e|finish|complete|publish|post|print|sign|approve|transfer|charge|invoice now|create invoice|"
    r"lagre\w*|send\w*|slett\w*|fjern\w*|betal\w*|kjøp\w*|bestill\w*|bekreft\w*|fullfør\w*|publiser\w*|skriv ut|signer\w*|godkjenn\w*|overfør\w*)\b",re.I)
FINAL_KEYS = {'ctrl+s','ctrl+shift+s','alt+s','ctrl+enter','ctrl+p','delete'}

def sentence(a):
    """One step in plain words. Never written by a model, so it says what really happens."""
    where = a['window']['name']
    if a['kind']=='type':
        return (f"Type {a['text']}" if not a['secret'] else 'You type this yourself')+(f" in {a['label']}" if a['label'] else '')+f', in {where}'
    if a['kind']=='key':
        return f"Press {a['key'].replace('+',' + ').title()} in {where}"
    return {1:'Click',2:'Double-click'}[a['times']]+(' with the right button' if a['button']=='right' else '')+f" {a['label'] or 'the marked place'} in {where}"

def final(a,last=False,label='',found=(),spot=None):
    """Does this need the user's own yes? Better one question too many."""
    if last:
        return True
    if a['kind']=='key':
        if a['key'] in FINAL_KEYS:
            return True
        # Enter presses the main button of a form or a dialog.
        return a['key']=='enter' and (not found or any(i.kind in ('Button','SplitButton','Hyperlink') and FINAL.search(i.name) for i in found))
    if a['kind']!='click':
        return False
    return bool(FINAL.search(a['label']) or FINAL.search(label) or spot and eyes.yours(spot,found))

# ---- watching ----

class Recorder:
    def __init__(self,title,emit):
        self.title,self.emit = title,emit
        self.log = Log()
        self.events = queue.Queue()
        self.begun = time.monotonic()
        self.stopped = threading.Event()
        self.listeners,self.held = [],set()
        self.proc = self.reader = self.timer = None
        self.heard = asyncio.Event()
        self.pictures = 0
        self.closed = set()              # windows he may not learn from
        self.lock = threading.Lock()

    async def start(self):
        from pynput import keyboard,mouse
        await self.watch()
        threading.Thread(target=self.work,daemon=True).start()
        self.listeners = [mouse.Listener(on_click=self.on_click),keyboard.Listener(on_press=self.on_press,on_release=self.on_release)]
        for listener in self.listeners:
            listener.start()
        self.timer = asyncio.get_running_loop().call_later(LONGEST,lambda:asyncio.ensure_future(self.enough()))

    async def watch(self):
        """The little helper that asks Windows about fields. Without it, clicks still count, but nothing that is typed."""
        if os.name!='nt':
            return
        exe = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        self.proc = await asyncio.create_subprocess_exec(str(exe),'-NoProfile','-NonInteractive','-Command',(CODE/'teach_watch.ps1').read_text(encoding='utf-8-sig'),
            creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        self.reader = asyncio.create_task(self.read())
        try:
            await asyncio.wait_for(self.heard.wait(),9)
        except asyncio.TimeoutError:
            note('no answer from Windows about fields')

    async def read(self):
        while line := await self.proc.stdout.readline():
            try:
                data = json.loads(line.decode('utf-8',errors='replace'))
                focus,under = Field.read(data['focus']),Field.read(data['under'])
            except (ValueError,KeyError,TypeError):
                continue
            self.heard.set()
            self.events.put(('info',time.monotonic(),focus,under))

    # These three run in the listener's own thread and must be quick.
    def on_click(self,x,y,button,down):
        if down and button.name in ('left','right'):
            self.events.put(('click',time.monotonic(),x,y,button.name))
    def on_press(self,key):
        name = getattr(key,'name',None)
        if name=='caps_lock':                # the key to talk to Jarvis
            return
        if name in ('ctrl_l','ctrl_r','alt_l','alt_gr','alt_r','shift','shift_l','shift_r','cmd','cmd_l','cmd_r'):
            self.held.add(name)
            return
        self.events.put(('key',time.monotonic(),spell(key,self.held)))
    def on_release(self,key):
        self.held.discard(getattr(key,'name',None))

    def work(self):
        while not self.stopped.is_set() or not self.events.empty():
            try:
                kind,t,*rest = self.events.get(timeout=.2)
            except queue.Empty:
                continue
            try:
                with self.lock:
                    self.handle(kind,t,*rest)
            except Exception as exc:
                note('event skipped / '+type(exc).__name__)

    def handle(self,kind,t,*rest):
        if kind=='info':
            return self.log.info(t,*rest)
        if kind=='key' and not rest[0]:
            return
        found = eyes.windows()
        if kind=='click':
            x,y,button = rest
            hwnd = eyes.root_at(x,y)
            w = next((w for w in found if w.hwnd==hwnd),None)
        else:
            w = next(iter(found),None)
        if not w or w.own:
            return                         # the taskbar, or Jarvis' own page
        if eyes.closed(w):
            self.closed.add(w.name)
            return
        window = dict(hwnd=w.hwnd,exe=w.exe,title=w.title[:120],name=w.name)
        if kind=='key':
            if rest[0]=='ctrl+v':
                return self.paste(t,window)
            return self.log.key(t,window,rest[0])
        self.log.click(t,window,x,y,button,self.photo(w,x,y))

    def paste(self,t,window):
        import pyperclip
        focus = self.log.focus
        text = pyperclip.paste() if focus and focus.safe(window) else ''
        if text and text.isprintable() and len(text)<=500:
            for letter in text:
                self.log.key(t,window,letter)
        else:
            self.log.pending.append((t,window,' '))

    def photo(self,w,x,y):
        """The window at the moment of a click, in memory only."""
        if self.pictures>=PICTURES:
            return None
        import mss
        from PIL import Image
        eyes.aware()
        with mss.mss() as s:
            full = s.monitors[0]
            left,top = max(w.rect[0],full['left']),max(w.rect[1],full['top'])
            right,bottom = min(w.rect[0]+w.rect[2],full['left']+full['width']),min(w.rect[1]+w.rect[3],full['top']+full['height'])
            shot = s.grab(dict(left=left,top=top,width=max(1,right-left),height=max(1,bottom-top)))
        self.pictures += 1
        return Image.frombytes('RGB',shot.size,shot.rgb),(x-left,y-top)

    async def enough(self):
        """Five minutes are over."""
        if recorder is self and tasks.tell:
            await tasks.tell(await stop(),False)

    async def end(self):
        for listener in self.listeners:
            listener.stop()
        if self.timer:
            self.timer.cancel()
        if self.proc:
            await asyncio.sleep(.35)            # the last keys still need an answer
        self.stopped.set()
        if self.reader:
            self.reader.cancel()
        if self.proc and self.proc.returncode is None:
            try:
                self.proc.kill()
            except ProcessLookupError:
                pass
            await self.proc.wait()
        for _ in range(20):
            if self.events.empty():
                break
            await asyncio.sleep(.05)
        with self.lock:
            self.log.settle()
        return self.log.actions

def spell(key,held):
    """'a', 'backspace', 'enter' or 'ctrl+s', else ''."""
    name = getattr(key,'name',None)
    char = getattr(key,'char',None)
    ctrl,alt = any(h.startswith('ctrl') for h in held),any(h in ('alt_l','alt') for h in held)
    if any(h.startswith('cmd') for h in held):
        return ''
    if name=='space':
        return ' ' if not ctrl else ''
    if name:
        return 'ctrl+enter' if name=='enter' and ctrl else name if name in KEYS or name=='backspace' else ''
    if 'alt_gr' in held and char and char.isprintable():
        return char                    # @ and € on a Norwegian keyboard
    if ctrl or alt:
        code = getattr(key,'vk',None)
        letter = chr(code).lower() if code and (48<=code<=57 or 65<=code<=90) else char.lower() if char and char.isascii() and char.isalnum() else chr(ord(char)+96) if char and 1<=ord(char)<=26 else ''
        return ('ctrl+' if ctrl else 'alt+')+('shift+' if any(h.startswith('shift') for h in held) else '')+letter if letter else ''
    return char if char and len(char)==1 and char.isprintable() else ''

# ---- the page ----

async def show(state,skill=None,title='',at=None,emit=None,line=''):
    """The steps on the page, in the holographic window."""
    emit = emit or visual.out.get()
    if not emit:
        return
    steps = [dict(text=s['say'],final=s['final'],state='done' if at is not None and n<at else 'now' if n==at else '') for n,s in enumerate(skill['steps'])] if skill else []
    card = dict(id=-7,mode='skill',state=state,title=visual.cut(skill['title'] if skill else title or 'Watch me once',100),steps=steps,inputs=[dict(name=k.replace('_',' '),value=visual.cut(v,60)) for k,v in (skill or {}).get('inputs',{}).items()],text=line,items=[],points=[],save='',loading=state in ('watching','learning'),url='')
    visual.current = card
    await emit('visualizer',card)

# ---- from the demonstration to a task ----

async def label_of(a):
    """What a click hit, read from the picture when Windows gave no name."""
    if not a.get('picture'):
        return ''
    from PIL import ImageDraw
    image,(x,y) = a['picture']
    cut = image.crop((max(0,x-260),max(0,y-170),min(image.width,x+260),min(image.height,y+170))).copy()
    cx,cy = min(x,260),min(y,170)
    d = ImageDraw.Draw(cut)
    d.line((cx-16,cy,cx-5,cy),fill='#ff00ff',width=3);d.line((cx+5,cy,cx+16,cy),fill='#ff00ff',width=3)
    d.line((cx,cy-16,cx,cy-5),fill='#ff00ff',width=3);d.line((cx,cy+5,cx,cy+16),fill='#ff00ff',width=3)
    try:
        data = await eyes.ask("The user clicked in the middle of the pink cross. 'name' is the exact text on the button, link or field there. Without text, describe it in at most five words, such as \"blue plus icon\".",[eyes.jpeg(cut)],eyes.shape(name=eyes.TEXT),60)
    except eyes.Problem:
        return ''
    return ' '.join(str(data.get('name') or '').split())[:60]

async def understand(actions,title):
    """(title, [(value, name)], fixed texts) from the picture model. It sees the pictures and the log, and only names things."""
    typed = [a['text'] for a in actions if a['kind']=='type' and a['text']]
    shots = [a['picture'][0] for a in actions if a.get('picture')]
    shots = [shots[n] for n in sorted({0,len(shots)//3,2*len(shots)//3,len(shots)-1})] if shots else []
    rows = '\n'.join(f'{n}. {sentence(a)}' for n,a in enumerate(actions,1))
    try:
        data = await eyes.ask(f"A user showed a task on his PC. This is what he did:\n{rows}\n'title' says in two to five words what the task is, such as \"Create an invoice\". 'inputs' are the typed texts, or parts of them, that will be different next time, such as names, emails, dates and amounts: 'value' is copied exactly from the list, 'name' is one or two words such as client_name. 'fixed' are typed texts that are the same every time.",
            [eyes.jpeg(s,(1100,825)) for s in shots],eyes.shape(title=eyes.TEXT,inputs=dict(type='array',items=eyes.shape(value=eyes.TEXT,name=eyes.TEXT),maxItems=10),fixed=dict(type='array',items=eyes.TEXT,maxItems=10)),500)
    except eyes.Problem:
        data = {}
    rows = data.get('inputs') if isinstance(data.get('inputs'),list) else []
    named = [(str(r.get('value') or ''),str(r.get('name') or '')) for r in rows if isinstance(r,dict)]
    fixed = [t for t in data.get('fixed') or [] if isinstance(t,str) and t in typed] if isinstance(data.get('fixed'),list) else []
    guess = re.sub(r'[^\w &-]','',' '.join(str(data.get('title') or '').split()))[:50].strip()
    return title or guess or 'Task in '+actions[0]['window']['name'],named,fixed

def build(title,actions,named=(),fixed=()):
    inputs,rows = blanks(actions,named,fixed)
    steps = []
    for n,a in enumerate(rows):
        step = {k:a[k] for k in ('kind','label','text','secret','key','times','button','of') if k in a}
        step.update(window={k:a['window'][k] for k in ('exe','name','title')},say=sentence(a),final=final(a,n==len(rows)-1))
        steps.append(step)
    return dict(title=title[:1].upper()+title[1:],steps=steps,inputs=inputs)

async def begin(title=''):
    global recorder
    if recorder:
        return 'I am already watching. Say got it when you are done.'
    if registry.away():
        raise registry.AtThePC('I can only watch at the PC.')
    if 'vision' in team.disabled:
        return 'Vision is switched off.'
    if team.game:
        return f'I do not learn tasks while {team.game[0]} is running, because I do not play for you.'
    emit = visual.out.get()
    if not emit:
        return 'Open my page first, so you can see when I am watching.'
    new = Recorder(title,emit)
    try:
        await new.start()
    except Exception as exc:
        await new.end()
        note('failed / '+type(exc).__name__)
        return 'I cannot watch your mouse and keyboard here.'
    recorder = new
    note('watching')
    await emit('teaching',True)
    await show('watching',title=title,line='I see your clicks and what you type. Not passwords. Say "got it" when you are done.')
    return 'I am watching. Show me once, and say got it when you are done.'

async def stop():
    """The end of the demonstration: make a task of it."""
    global recorder
    now,recorder = recorder,None
    if not now:
        return 'I was not watching.'
    actions = tidy(trim(await now.end()))
    await now.emit('teaching',False)
    note(f'stopped / {len(actions)} actions')
    if not actions:
        await visual.close(-7)
        blocked = f" I never learn from {', '.join(sorted(now.closed))}." if now.closed else ''
        return 'I saw nothing I can repeat.'+blocked
    token = visual.out.set(now.emit)
    try:
        await show('learning',title=now.title,line='Working out the steps…')
        for a in actions:
            if a['kind']=='click' and not a['label']:
                a['label'] = await label_of(a)
        lost = [a for a in actions if a['kind']=='click' and not a['label']]
        actions = [a for a in actions if a not in lost]
        if not actions:
            await visual.close(-7)
            return 'I could not see what you clicked. Try it again a little slower.'
        title,named,fixed = await understand(actions,now.title)
        skill = build(title,actions,named,fixed)
        for a in actions:
            a.pop('picture',None)
        tasks.save_skill(skill)
        await show('learned',skill)
    finally:
        visual.out.reset(token)
    note(f"learned / {len(skill['steps'])} steps / {len(skill['inputs'])} blanks")
    names = [n.replace('_',' ') for n in skill['inputs']]
    secret = sum(s.get('secret',False) for s in skill['steps'])
    return (f"I learned {skill['title']}, in {len(skill['steps'])} steps."+(f" What can change: {listed(names)}." if names else '')+(' I did not record a password or a field I was unsure of. You type that yourself.' if secret else '')
        +(f' I missed {len(lost)} click{"s" if len(lost)>1 else ""}, so check the steps on the page.' if lost else '')+(' Say: your turn, for, and the new details.' if names else ' Say your turn when I should do it.'))

async def cancel():
    """Throw the demonstration away."""
    global recorder
    now,recorder = recorder,None
    if not now:
        return False
    await now.end()
    now.log.actions.clear()
    try:
        await now.emit('teaching',False)
    except Exception:
        pass               # the page is gone
    note('thrown away')
    return True

def listed(names):
    return ' and '.join([', '.join(names[:-1]),names[-1]] if len(names)>1 else names)

# ---- the new details ----

async def details_for(skill,said):
    """{name: new value} for what the sentence mentions. Nothing is taken that the user did not say."""
    inputs,out = skill['inputs'],{}
    rest = said
    for kind,pattern in TYPES:
        names = [n for n,v in inputs.items() if kind_of(n,v)==kind]
        hits = [m[0] for m in pattern.finditer(said)]
        if len(names)==1 and len(hits)==1:
            out[names[0]] = hits[0]
            rest = rest.replace(hits[0],' ')
    left = {n:v for n,v in inputs.items() if n not in out}
    if left and re.search(r'\w{2}',re.sub(r'\b(?:for|to|with|bill|it|the|and|at|on|is|due|of|please)\b','',rest,flags=re.I)):
        try:
            data = await tasks.ask_json("The user wants a task done again with new details. Fill in the form with what he says now. The value in brackets is the old one and only shows what is meant. Copy the words of the user exactly. Leave a field empty when he does not mention it.",
                'Fields:\n'+'\n'.join(f'{n} (old: {v})' for n,v in left.items())+f'\n\nThe user says: {said}',tasks.form(**{n:tasks.TEXT for n in left}))
        except RuntimeError:
            data = {}
        have = set(re.findall(r'\w+',said.lower()))
        for name in left:
            value = ' '.join(str(data.get(name) or '').split()).strip(' .,')
            words = re.findall(r'\w+',value.lower())
            if words and all(w in have for w in words) and value not in out.values():
                out[name] = value
    return {n:fit(v,inputs[n]) for n,v in out.items()}

def filled(text,values):
    return re.sub(r'\{(\w+)\}',lambda m:values.get(m[1],m[0]),text)

class Replay:
    def __init__(self,skill,values,emit):
        self.skill,self.values,self.emit = skill,values,emit
        self.at = 0
        self.state = 'ready'
        self.promised = None         # exactly what the user was shown when he said yes

async def again(details='',name=''):
    """Ask once with the new details read back, then do it."""
    global replay
    if registry.away():
        raise registry.AtThePC('That only works at the PC, not from the phone.')
    if recorder:
        return 'I am still watching. Say got it first.'
    if team.game:
        return f'Not while {team.game[0]} is running.'
    skill = tasks.skill(name)
    if not skill:
        return f'I have not learned {name}.' if name else 'I have not learned a task yet. Say: watch me do this.'
    values = dict(skill['inputs'])
    new = await details_for(skill,details) if details and values else {}
    if values and not new:
        names = listed([n.replace('_',' ') for n in values])
        return f"What are the new details? For {skill['title']} I need {names}. Say: your turn, for, and then the details."
    values.update(new)
    replay = Replay(skill,values,visual.out.get())
    await show('ready',dict(skill,inputs=values,steps=[dict(s,say=filled(s['say'],values)) for s in skill['steps']]))
    said = [f"{n.replace('_',' ')} {v}" for n,v in new.items()]
    kept = [f"{n.replace('_',' ')} {v}" for n,v in values.items() if n not in new]
    note('asks to start')
    return eyes.propose(f"{skill['title']}"+(f", with {listed(said)}" if said else '')+'.'+(f' As before: {listed(kept)}.' if kept else '')+' Shall I start?',go,'vision')

async def resume():
    if not replay or replay.state not in ('waiting','stopped'):
        return 'There is nothing to go on with.'
    step = replay.skill['steps'][replay.at]
    return eyes.propose(f"I go on with step {replay.at+1}: {filled(step['say'],replay.values)}. Shall I?",go,'vision')

async def tell(text):
    if tasks.tell and not (team.gaming or team.game):
        await tasks.tell(text,False)

async def go(emit,agreed=None):
    """Do the steps from where it stands. agreed: the number of the step that the user just said yes to."""
    now = replay
    steps = now.skill['steps']
    shown = dict(now.skill,inputs=now.values,steps=[dict(s,say=filled(s['say'],now.values)) for s in steps])
    sfx.quiet = True
    now.state = 'running'
    place = None
    try:
        while now.at<len(steps):
            n,step = now.at,dict(steps[now.at])
            for k in ('text','label'):
                step[k] = filled(step.get(k) or '',now.values)
            await show('running',shown,at=n,emit=now.emit)
            if step['window']['name']!=place:
                place = step['window']['name']
                await tell(f'Working in {place}.')
            question = await do(step,n==len(steps)-1,agreed==n,emit)
            if question:
                now.state = 'waiting'
                await show('waiting',shown,at=n,emit=now.emit,line=question)
                note('waits for a yes')
                return eyes.propose(question,lambda e:go(e,n),'vision')
            now.at += 1
            agreed = None
            await asyncio.sleep(.6)
        now.state = 'done'
        await show('done',shown,at=len(steps),emit=now.emit)
        note('done')
        sfx.quiet = False
        sfx.play('done')
        return f"{now.skill['title']} is done."
    except asyncio.CancelledError:
        now.state = 'stopped'
        raise
    except eyes.Problem as exc:
        now.state = 'stopped'
        await show('stopped',shown,at=now.at,emit=now.emit,line=str(exc))
        note(f'stopped at step {now.at+1}')
        return f'I stopped at step {now.at+1}. {exc} Put it right, then say continue the task.'
    finally:
        sfx.quiet = False

async def window_for(step):
    """The window of this step: same program, best title. A dialog may need a moment to open."""
    want = step['window']
    for _ in range(8):
        found = [w for w in eyes.windows() if w.exe==want['exe'] and not w.own]
        if found:
            best = max(found,key=lambda w:(round(eyes.close(want['title'],w.title),1),-found.index(w)))
            if len(found)==1 or eyes.close(want['title'],best.title)>=.45 or want['name']==best.name:
                return best
        await asyncio.sleep(.6)
    if found:
        return found[0]
    raise Problem(f"{want['name']} is not open.")

async def do(step,last,agreed,emit):
    """One step. Returns a question when the user must say yes first, else None."""
    w = await window_for(step)
    why = eyes.closed(w)
    if why:
        raise Problem(why)
    if step['kind']=='type':
        if agreed:
            return None                    # it was typed before the question
        if step['secret']:
            await asyncio.to_thread(eyes.forward,w)
            return f"This one is yours: type it in {step['label'] or 'the field'} yourself. Say yes when it is there."
        if re.search(r'\{\w+\}',step['text']) or not step['text'].isprintable():
            raise Problem('I do not know what to type there.')
        await tell(f"Filling in {step['label'] or 'the text'}.")
        spot = None
        if step['label']:
            shot,found = await asyncio.gather(asyncio.to_thread(eyes.photograph,w),eyes.items(w))
            i = eyes.named(step['label'],found,eyes.FIELDS)
            spot = eyes.Spot(i.name,i.rect,w,shot,i) if i else await eyes.locate(step['label']+' (a text field)',shot)
            if not spot:
                raise Problem(f"I cannot find {step['label']} in {w.name}.")
            if i and i.password or SECRET.search(step['label']):
                raise Problem('That is a password field. I never type in those.')
        await eyes.type_in(spot,w,step['text'])
        return 'Everything is filled in. Check it, please. Is it right?' if last else None
    if step['kind']=='key':
        found = await eyes.items(w)
        if final(step,last,found=found) and not (agreed and replay.promised==(w.hwnd,w.title,step['key'])):
            replay.promised = w.hwnd,w.title,step['key']
            return f"Next I press {step['key'].replace('+',' and ')} in {w.name}, and that can save or send. Check the screen. Shall I?"
        await asyncio.to_thread(strike,w,step['key'])
        return None
    spot,_,found = await eyes.find(step['label'],w)
    if not spot:
        raise Problem(f"I cannot find {step['label']} in {w.name}.")
    if spot.item and spot.item.password:
        raise Problem('That is a password field. I leave it alone.')
    if final(step,last,spot.label,found,spot) and not (agreed and replay.promised==(w.hwnd,w.title,spot.label)):
        replay.promised = w.hwnd,w.title,spot.label
        await asyncio.to_thread(eyes.mark,spot.rect)
        await emit('look',dict(picture=eyes.preview(spot),ask=True))
        return f'Next I press {spot.label} in {w.name}. Check the screen. Shall I press it?'
    if step.get('times')==2 or step.get('button')=='right':
        await eyes.still(spot)
        await asyncio.to_thread(eyes.mouse,spot,step.get('times',1),step.get('button','left'))
    else:
        await eyes.press(spot)
    return None

def strike(w,key):
    """One key or shortcut, only when that window has the keyboard."""
    import pyautogui
    eyes.forward(w)
    if (next(iter(eyes.windows()),None) or w).hwnd!=w.hwnd:
        raise Problem('Another window came to the front, so I pressed nothing.')
    names = dict(esc='escape',page_up='pageup',page_down='pagedown')
    pyautogui.hotkey(*(names.get(k,k) for k in key.split('+')))

# ---- how it is asked for ----

WATCH = re.compile(r"(?:(?:now |just )?watch (?:me|this|closely|how i)(?: (?:once|do (?:this|it|that)(?: once)?|closely))*(?: (?:and learn|carefully))?|let me show you(?: (?:something|how(?: it works| it's done)?|once))?|(?:learn|record) (?:this|a (?:new )?)(?: ?(?:task|workflow|job|from me))?|learn from me)",re.I)
NAMED = re.compile(r"(?:watch (?:me|how i) (?P<a>(?!do (?:this|it|that)\b)\w+ .{2,50})|(?:let me|i(?:'ll| will)) show you how (?:to|i) (?P<b>.{4,50})|(?:learn|record) how (?:to|i) (?P<c>.{4,50}))",re.I)
DONE = re.compile(r"(?:ok(?:ay)?,? )?(?:stop|(?:you )?got it|stop watching|stop recording|(?:that(?:'s| is| was)|this is) (?:it|all|how(?: (?:it's|it is) done)?)|(?:i(?:'m| am) )?(?:done|finished)|end of (?:the )?demo|you can stop watching)(?: now)?",re.I)
DROP = re.compile(r"(?:cancel|forget (?:it|that|this)|never ?mind|throw (?:it|that) away|don'?t (?:save|learn) (?:it|that|this)|start over)",re.I)
TURN = re.compile(r"(?:(?:now )?(?:it'?s )?your turn|(?:now )?you (?:do it|try(?: it)?))(?:[ ,.:;–—-]+(?P<d>.+))?",re.I)
SAME = re.compile(r"(?:and )?(?:(?:now )?do|repeat|run) (?:the )?same(?: thing| task| again)?(?: again)?(?:[ ,:]+(?P<d>(?:for|with|but|to)\b.+))?",re.I)
RUN = re.compile(r"(?:do|run|repeat|start|replay) (?:the |my )?(?:learned )?(?P<n>.+?) (?:task|workflow|skill)(?: again)?(?:[ ,:]+(?P<d>(?:for|with|but|to)\b.+))?",re.I)
KNOWN = re.compile(r"(?:what|which)(?: (?:tasks|workflows|skills))? (?:have you|did you) learn(?:ed|t)?(?: from me)?|(?:show|list|read)(?: me)? (?:the |my |your )?(?:learned (?:tasks|workflows|skills)|skills|workflows)",re.I)
FORGET = re.compile(r"(?:forget|delete|remove|unlearn) (?:the |my )?(?:learned )?(?P<n>.+?) (?:task|workflow|skill)|unlearn (?P<m>.+)",re.I)
ON = re.compile(r"(?:continue|resume|go on|carry on)(?: with)?(?: (?:the |that |it|this)? ?(?:task|workflow|steps?)?)?",re.I)

def parse(s):
    """(tool, arguments), else None. s is a tidied sentence."""
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    if recorder:
        if DONE.fullmatch(s):
            return 'stop_watching_demo',{}
        if DROP.fullmatch(s):
            return 'stop_watching_demo',dict(discard=True)
    if WATCH.fullmatch(s):
        return 'start_watching_demo',{}
    m = NAMED.fullmatch(s)
    if m and not re.search(r'\b(?:play|game|video|movie|dance|sleep)\b',s,re.I):
        return 'start_watching_demo',dict(title=next(v for v in m.groupdict().values() if v).strip()[:50])
    if not tasks.has_skills():
        return ('replay_learned_task',{}) if re.fullmatch(r"(?:now )?(?:it'?s )?your turn",s,re.I) else None
    m = TURN.fullmatch(s) or SAME.fullmatch(s)
    if m:
        d = re.sub(r'^(?:(?:and )?(?:do|repeat|run) (?:the )?same(?: thing| task| again)?[ ,:]*)','',m['d'] or '',flags=re.I).strip()
        return 'replay_learned_task',dict(details=d[:400]) if d else {}
    if replay and replay.state in ('waiting','stopped') and ON.fullmatch(s):
        return 'replay_learned_task',dict(resume=True)
    if KNOWN.fullmatch(s):
        return 'list_learned_tasks',{}
    m = RUN.fullmatch(s)
    if m and tasks.skill(m['n'],exact=True):
        return 'replay_learned_task',dict(task=m['n'][:60],**(dict(details=m['d'][:400]) if m['d'] else {}))
    m = FORGET.fullmatch(s)
    if m and tasks.skill(m['n'] or m['m'],exact=True):
        return 'forget_learned_task',dict(task=(m['n'] or m['m'])[:60])
    return None
