"""The separate windows of Maya's page (chat, requests, preview) on Robin's three monitors: where each one stood, and staying on top.

The browser may not move a window to another monitor by itself, so Windows is asked. Only windows with the exact titles of this page are touched, and only windows of a browser.
"""
import re
import sys
import play_store as store

KEYS = ('wishes','desk','studio','preview','play','control','discord')
SETS = dict(default=[],streaming=['desk','wishes'],gaming=['wishes'],development=['preview','control'],practice=['desk','wishes'],compact=['desk'])
def title(key):
    return 'Maya window: '+key
def path():
    return store.HOME/'windows.json'
def _data():
    got = store.read(path(),{})
    return dict(places=got.get('places',{}),top=got.get('top',[]),sets=got.get('sets',{}))

def _api():
    if sys.platform!='win32':
        return None
    import ctypes
    from ctypes import wintypes as wt
    u = ctypes.WinDLL('user32',use_last_error=True)
    u.MonitorFromRect.restype = wt.HMONITOR
    u.MonitorFromRect.argtypes = [ctypes.POINTER(wt.RECT),wt.DWORD]
    u.SetWindowPos.argtypes = [wt.HWND,wt.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wt.UINT]
    return u,ctypes,wt
def _find(key):
    """The window of this key, or None."""
    api = _api()
    if not api:
        return None
    u,c,wt = api
    found = []
    @c.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    def each(h,_):
        kind,text = c.create_unicode_buffer(64),c.create_unicode_buffer(200)
        u.GetClassNameW(h,kind,64)
        u.GetWindowTextW(h,text,200)
        if kind.value.startswith('Chrome_WidgetWin') and (text.value==title(key) or text.value.startswith(title(key)+' ')) and u.IsWindowVisible(h):
            found.append(h)
        return True
    u.EnumWindows(each,0)
    return found[0] if found else None
def _rect(h):
    u,c,wt = _api()
    r = wt.RECT()
    return [r.left,r.top,r.right-r.left,r.bottom-r.top] if not u.IsIconic(h) and u.GetWindowRect(h,c.byref(r)) else None
def _there(rect):
    """Is a good part of this place on a monitor that is connected now?"""
    u,c,wt = _api()
    x,y,w,h = rect
    return bool(u.MonitorFromRect(c.byref(wt.RECT(x+w//4,y,x+w*3//4,y+max(60,h//3))),0))
def fits(rect):
    return isinstance(rect,list) and len(rect)==4 and all(type(v) is int for v in rect) and 200<=rect[2]<=8000 and 150<=rect[3]<=8000
def keep(keys,layout):
    """Where they stand now."""
    d,n = _data(),0
    for k in keys:
        h = _find(k)
        rect = _rect(h) if h else None
        if fits(rect) and d['places'].get(layout,{}).get(k)!=rect:
            d['places'].setdefault(layout,{})[k] = rect
            n += 1
    if n:
        store.write(path(),d)
    return n
def put(key,layout):
    """A window that was just opened goes to its old place. On a monitor that is gone it stays where the browser put it."""
    h = _find(key)
    if not h:
        return False
    u,_,_ = _api()
    d = _data()
    rect = d['places'].get(layout,{}).get(key)
    if fits(rect) and _there(rect):
        u.SetWindowPos(h,None,*rect,0x0014)          # not in front, no focus
    u.SetWindowPos(h,-1 if key in d['top'] else -2,0,0,0,0,0x0013)
    return True
def act(data):
    """From the page."""
    what,key = data.get('what'),data.get('key')
    layout = data.get('layout') if isinstance(data.get('layout'),str) and re.fullmatch(r'[\w ]{1,24}',data['layout']) else 'default'
    if what=='keep':
        keep([k for k in data.get('keys') or () if k in KEYS],layout)
    elif what=='put' and key in KEYS:
        put(key,layout)
    elif what=='top' and key in KEYS:
        d = _data()
        d['top'] = [k for k in d['top'] if k!=key] if key in d['top'] else d['top']+[key]
        store.write(path(),d)
        if not _api():
            return 'That only works on Windows.'
        put(key,layout)
        return 'It stays on top.' if key in d['top'] else 'It is an ordinary window again.'
    elif what=='save':
        d = _data()
        if layout in SETS or len(d['sets'])>=12 and layout not in d['sets']:
            return 'Choose another name.'
        d['sets'][layout] = [k for k in data.get('keys') or () if k in KEYS]
        store.write(path(),d)
        keep(d['sets'][layout],layout)
        return 'The layout is kept.'
    elif what=='drop':
        d = _data()
        d['sets'].pop(layout,None)
        d['places'].pop(layout,None)
        store.write(path(),d)
    return ''
def page():
    d = _data()
    return dict(sets=dict(SETS,**d['sets']),own=list(d['sets']),top=d['top'])
