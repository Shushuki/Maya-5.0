"""Google: login, encrypted keys and requests, and the calendar. Each service has its own key with only the access it needs.

Google wants AI assistants to use its MCP server instead of the ordinary programming interface, so this does.

Nothing is added, moved or deleted here without a proposal that was read out and answered with yes."""
import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime,timedelta
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
from urllib.parse import parse_qs,urlencode,urlsplit
from config import title,DATA
from fish_key import protect

KEY = DATA/'.google.dpapi'
AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN = 'https://oauth2.googleapis.com/token'
REVOKE = 'https://oauth2.googleapis.com/revoke'
API = 'https://calendarmcp.googleapis.com/mcp/v1'
SCOPE = 'https://www.googleapis.com/auth/calendar.events'
PROTOCOL = '2026-07-28'
MAIL_API = 'https://gmailmcp.googleapis.com/mcp/v1'
MAIL_SCOPE = 'https://www.googleapis.com/auth/gmail.readonly'     # reading only, Google refuses anything else
SERVICES = dict(calendar=('Google Calendar','refresh'),mail=('Gmail','mail'))       # name, place of the key
AGAIN = 'Google wants you to log in again. Say: connect my calendar.'
def again(kind):
    return AGAIN.replace('calendar',kind)

class Problem(Exception):
    """Something the user can understand and solve."""

class Approval(Exception):
    """Google itself wants the user to approve this step."""
    def __init__(self,name,args,result):
        self.call = dict(name=name,args=args,state=result.get('requestState'))
        self.key,form = next(iter((result.get('inputRequests') or {}).items()),('',{}))
        form = form.get('params') or {}
        self.field,choice = next(iter(((form.get('requestedSchema') or {}).get('properties') or {}).items()),('',{}))
        self.call.update(key=self.key,field=self.field)
        self.possible = form.get('mode')=='form' and 'ALLOW_ONCE' in (choice.get('enum') or [])
        text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)',r'\1',str(form.get('message') or choice.get('title') or ''))
        text = re.sub(r'<[^>]*>|https?://\S+|[*_`#>|\[\]]',' ',text)
        text = ' '.join(text.split())
        self.message = text[:500]+('…' if len(text)>500 else '')
        super().__init__(self.message)

_tokens = {}           # service: (token, valid until), only in memory
tell = None            # how to reach the user when a login finishes later
_login = None          # the running login
turns = 0              # counts requests, so a yes only answers the question right before it
pending = None         # what was proposed and waits for a yes
last = None            # the appointment talked about last, for "move it"

expired = set()        # services where Google wants a new login

# ---- the key ----

def load():
    try:
        return json.loads(protect(KEY.read_bytes(),False))
    except (OSError,ValueError):
        return {}

def save(data):
    raw = protect(json.dumps(data).encode(),True)
    if json.loads(protect(raw,False))!=data:
        raise OSError('Could not verify the encrypted key.')
    temp = KEY.with_suffix('.tmp')
    temp.write_bytes(raw)
    os.replace(temp,KEY)

def ready(kind='calendar'):
    """True once the user has connected this service."""
    return KEY.is_file() and bool(load().get(SERVICES[kind][1]))

def client_file(path):
    """Client id and secret from the file Google lets the user download."""
    try:
        if path.stat().st_size>20000:
            raise ValueError
        data = json.loads(path.read_text(encoding='utf-8'))
        app = data.get('installed')
        if not app and data.get('web'):
            raise Problem('This is a key for a website. Create one of the type Desktop app.')
        client,secret = app['client_id'],app['client_secret']
        if not re.fullmatch(r'[\w.-]+\.apps\.googleusercontent\.com',client) or not re.fullmatch(r'[\w-]{10,100}',secret):
            raise ValueError
        return dict(client=client,secret=secret)
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        raise Problem('This is not the key file from Google. Its name starts with client_secret and ends with .json.') from None

# ---- talking to Google ----

class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None        # never carry the key to another address

_open = urllib.request.build_opener(_Stay).open

def _http(method,url,body=None,headers=None,form=False,change=False):
    """(status, answer)"""
    raw = None if body is None else (urlencode(body) if form else json.dumps(body)).encode()
    headers = dict(headers or {})
    if raw is not None:
        headers['Content-Type'] = 'application/x-www-form-urlencoded' if form else 'application/json'
    try:
        try:
            r = _open(urllib.request.Request(url,raw,headers,method=method),timeout=12)
        except urllib.error.HTTPError as exc:
            r = exc
        with r:
            text = r.read(4_000_000)
            status = r.status
    except (OSError,ValueError) as exc:
        raise Problem('I could not reach Google.'+(' I do not know if the change was made. Please look in your calendar.' if change else '')) from exc
    try:
        if text.lstrip().startswith((b'event:',b'data:',b':',b'id:')):
            # The answer may also come as a stream of events. The last one with a result counts.
            blocks = re.split(r'\r?\n\r?\n',text.decode('utf-8'))
            found = ['\n'.join(l[5:].strip() for l in b.splitlines() if l.startswith('data:')) for b in blocks]
            found = [d for d in (json.loads(f) for f in found if f) if isinstance(d,dict) and ('result' in d or 'error' in d)]
            data = found[-1] if found else {}
        else:
            data = json.loads(text) if text else {}
    except ValueError:
        data = {}
    return status,data if isinstance(data,dict) else {}

def _refresh(kind):
    title,place = SERVICES[kind]
    key = load()
    if not key.get('client'):
        raise Problem(f'Your {kind} is not connected yet. Run Google-Setup.cmd in the setup folder first.')
    if not key.get(place):
        raise Problem(again(kind) if kind=='calendar' else 'Your mail is not connected yet. Say: connect my mail.')
    status,data = _http('POST',TOKEN,dict(client_id=key['client'],client_secret=key['secret'],refresh_token=key[place],grant_type='refresh_token'),form=True)
    if status!=200 or not data.get('access_token'):
        if data.get('error')=='invalid_grant':
            expired.add(kind)
            raise Problem(again(kind))
        raise Problem('Google refused the login. Run Google-Setup.cmd again.' if status in (400,401) else title+' has a problem right now. Try again later.')
    expired.discard(kind)
    _tokens[kind] = data['access_token'],time.time()+int(data.get('expires_in',3600))-60

def _why(text,status,kind='calendar'):
    """Google's reason in plain words."""
    title = SERVICES[kind][0]
    if status==401:
        return again(kind)
    if re.search(r'accessNotConfigured|SERVICE_DISABLED|has not been used|is disabled',text):
        return title+' is still switched off in your Google project. Follow the end of Google-Setup.txt, wait a few minutes and try again.'
    if re.search(r'insufficient.{0,20}scope|SCOPE_INSUFFICIENT',text,re.I):
        return f'The login does not include your {kind}. Say: connect my {kind}, and allow access.'
    if status==429 or re.search(r'rate.?limit|quota|RESOURCE_EXHAUSTED',text,re.I):
        return 'Google says I am asking too often. Try again later.'
    if re.search(r'AdminPolicyBlock',text):
        return f'Google blocks that for this {kind}.'
    if re.search(r'UserDenied',text):
        return 'You did not allow it at Google, so nothing was changed.'
    if status==404 or re.search(r'not.?found|has been deleted|\b410\b',text,re.I):
        return 'That mail no longer exists.' if kind=='mail' else 'That appointment no longer exists.'
    if status==403 or re.search(r'permission|forbidden',text,re.I):
        return 'Google does not allow that. If nothing in your '+kind+' works, run Google-Setup.cmd again.'
    if 400<=status<500 or status==200:
        return f'Google did not accept that. Try it in {title}.'
    return title+' has a problem right now. Try again later.'

def _call(name,args,answer=None,kind='calendar'):
    """Run one of Google's tools and return what it gives back."""
    body = dict(jsonrpc='2.0',id=secrets.randbelow(10**9)+1,method='tools/call',params=dict(name=name,arguments=args,**(answer or {}),_meta={
        'io.modelcontextprotocol/protocolVersion':PROTOCOL,
        'io.modelcontextprotocol/clientInfo':dict(name='Jarvis',version='12.1'),
        'io.modelcontextprotocol/clientCapabilities':dict(elicitation=dict(form={}))}))
    for attempt in range(2):
        if _tokens.get(kind,('',0))[1]<time.time():
            _refresh(kind)
        status,data = _http('POST',MAIL_API if kind=='mail' else API,body,{'Authorization':'Bearer '+_tokens[kind][0],'Accept':'application/json, text/event-stream',
            'MCP-Protocol-Version':PROTOCOL,'Mcp-Method':'tools/call','Mcp-Name':name},change=name in ('create_event','update_event','delete_event'))
        if status!=401:
            break
        _tokens.pop(kind,None)
    result = data.get('result')
    if status!=200 or not isinstance(result,dict):
        raise Problem(_why(json.dumps(data.get('error',data)),status,kind))
    if result.get('resultType')=='input_required':
        raise Approval(name,args,result)
    words = ' '.join(str(c.get('text','')) for c in result.get('content') or [] if isinstance(c,dict))
    if result.get('isError'):
        raise Problem(_why(words+json.dumps(result.get('_meta') or {}),200,kind))
    found = result.get('structuredContent')
    if not isinstance(found,dict):
        try:
            found = json.loads(words)
        except ValueError:
            found = None
    if not isinstance(found,dict):
        if name not in ('create_event','update_event','delete_event'):
            raise Problem('I could not read the answer from '+SERVICES[kind][0]+'.')
        found = {}
    return found

async def call(*args,**kw):
    return await asyncio.to_thread(_call,*args,**kw)

async def approve(waiting,allow):
    """Give Google the user's own answer, for this one step only."""
    return await call(waiting['name'],waiting['args'],dict(requestState=waiting['state'],
        inputResponses={waiting['key']:dict(action='accept',content={waiting['field']:'ALLOW_ONCE'}) if allow else dict(action='decline')}))

# ---- appointments ----

def _event(raw):
    try:
        start,end = raw['start'],raw['end']
        allday = 'date' in start
        def at(x):
            return datetime.fromisoformat(x['date']) if allday else datetime.fromisoformat(x['dateTime']).astimezone().replace(tzinfo=None)
        guests = raw.get('attendees') or []
        if raw.get('status')=='cancelled' or raw.get('eventType')=='WORKING_LOCATION' or any(g.get('self') and g.get('responseStatus')=='declined' for g in guests):
            return None
        title = ' '.join(re.sub(r'[\x00-\x1f\x7f]',' ',str(raw.get('summary') or 'Appointment without a name')).split())[:80]
        return dict(id=raw['id'],title=title,start=at(start),end=at(end),allday=allday,series=raw.get('recurringEventId'),guests=any(not g.get('self') for g in guests))
    except (KeyError,TypeError,ValueError):
        return None

def _iso(t):
    return t.isoformat(timespec='seconds')      # local time without an offset, as Google asks

async def events(start,end):
    """Appointments that touch this period, repeating ones written out."""
    found,token = [],None
    for _ in range(4):
        try:
            data = await call('list_events',dict(startTime=_iso(start),endTime=_iso(end),orderBy='startTime',pageSize=250,**(dict(pageToken=token) if token else {})))
        except Approval:
            raise Problem('Google wants an extra approval to read this calendar. Look in Google Calendar instead.') from None
        found += [e for e in map(_event,data.get('events') or []) if e and e['start']<end and e['end']>start]
        token = data.get('nextPageToken')
        if not token:
            break
    return sorted(found,key=lambda e:(e['start'],not e['allday']))

def _span(e):
    return dict(startTime=_iso(e['start']),endTime=_iso(e['end']),**(dict(allDay=True) if e['allday'] else {}))

RULES = dict(daily='RRULE:FREQ=DAILY',weekdays='RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR')

async def add(e):
    args = dict(_span(e),summary=e['title'])
    if e.get('repeat') is not None:
        args['recurrenceData'] = [RULES.get(e['repeat'],'RRULE:FREQ=WEEKLY')]
    return dict(e,id=(await call('create_event',args)).get('id'),series=None)

async def move(e,start,end):
    e = dict(e,start=start,end=end)
    await call('update_event',dict(_span(e),eventId=e['id']))
    return e

async def delete(e):
    await call('delete_event',dict(eventId=e['id']))

# ---- login ----

def _page(text):
    return ('<!doctype html><meta charset="utf-8"><title>Maya</title><body style="background:#07131c;color:#bfefff;font:22px sans-serif;text-align:center;padding-top:20vh">'+text).encode()

def login(show,stop=None,wait=300,kind='calendar'):
    """Open Google's own page and wait for the answer on this PC. The password never comes here."""
    scope = MAIL_SCOPE if kind=='mail' else SCOPE
    key = load()
    if not key.get('client'):
        raise Problem('Run Google-Setup.cmd in the setup folder first.')
    state,verifier = secrets.token_urlsafe(24),secrets.token_urlsafe(64)
    answer = {}
    class Handler(BaseHTTPRequestHandler):
        timeout = 5
        def do_GET(self):
            u = urlsplit(self.path)
            q = {k:v[0] for k,v in parse_qs(u.query).items()}
            good = u.path=='/' and secrets.compare_digest(q.get('state','').encode(),state.encode()) and ('code' in q or 'error' in q)
            if good:
                answer.update(q)
            raw = _page('Maya has your answer. You can close this tab.' if good else 'Nothing to see here.')
            self.send_response(200 if good else 404)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(raw)))
            self.send_header('Referrer-Policy','no-referrer')
            self.end_headers()
            self.wfile.write(raw)
        def log_message(self,*args):
            pass
    with HTTPServer(('127.0.0.1',0),Handler) as server:
        server.timeout = .5
        back = f'http://127.0.0.1:{server.server_port}'
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        show(AUTH+'?'+urlencode(dict(client_id=key['client'],redirect_uri=back,response_type='code',scope=scope,state=state,
            code_challenge=challenge,code_challenge_method='S256',access_type='offline',prompt='consent')))
        until = time.monotonic()+wait
        while not answer:
            if time.monotonic()>until or stop and stop.is_set():
                raise Problem('The Google login was not finished. Say: connect my '+kind+', to try again.')
            server.handle_request()
    if 'code' not in answer:
        raise Problem('Google did not give access. Your '+kind+' is not connected.')
    status,data = _http('POST',TOKEN,dict(client_id=key['client'],client_secret=key['secret'],code=answer['code'],code_verifier=verifier,
        grant_type='authorization_code',redirect_uri=back),form=True)
    if status!=200 or not data.get('refresh_token') or not data.get('access_token'):
        raise Problem('Google refused the login. Run Google-Setup.cmd again.')
    if scope not in str(data.get('scope','')).split():
        raise Problem('You did not tick access to your '+kind+'. Try again and allow it.')
    save(dict(load(),**{SERVICES[kind][1]:data['refresh_token']}))
    expired.discard(kind)
    _tokens[kind] = data['access_token'],time.time()+int(data.get('expires_in',3600))-60

async def connect(kind='calendar'):
    """Start a login without keeping JARVIS busy. The result is announced later."""
    global _login
    import firefox
    if not load().get('client'):
        raise Problem('Run Google-Setup.cmd in the setup folder first.')
    if _login:
        _login[1].set()
    stop = threading.Event()
    async def run():
        try:
            await asyncio.to_thread(login,firefox.open_tab,stop,300,kind)
            text = f'Your {kind} is connected, {title()}.'
        except (Problem,OSError) as exc:
            text = str(exc)
        if tell and not stop.is_set():
            await tell(text)
    _login = asyncio.create_task(run()),stop

def disconnect(kind='calendar'):
    global pending,last
    place = SERVICES[kind][1]
    key = load()
    pending = last = None
    _tokens.pop(kind,None)
    if not key.get(place):
        return f'No {kind} is connected.'
    old = key.pop(place)
    save(key)
    others = [k for k,(_,p) in SERVICES.items() if key.get(p)]
    if others:
        # Google can only take back everything at once, which would also cut the other one off.
        return f'I deleted my key to your {kind}. Google still lists the access until your {others[0]} is disconnected too.'
    try:
        gone = _http('POST',REVOKE,dict(token=old),form=True)[0]==200
    except Problem:
        gone = False
    return f'Your {kind} is disconnected.'+('' if gone else ' Also remove Jarvis under third-party access in your Google account, because I could not tell Google.')

# ---- proposals ----

def propose(**what):
    global pending
    pending = dict(what,turn=turns,until=time.time()+120)
    return what['question']

def waiting():
    """The question that was just asked, if it still counts."""
    return pending if pending and pending['turn']>=turns-1 and time.time()<pending['until'] else None

def asked_now():
    return bool(pending) and pending['turn']==turns

def drop():
    global pending
    pending = None

# ---- Google-Setup.cmd ----

def setup():
    import firefox
    print('Google Calendar and Gmail | Jarvis\n')
    print('The steps in Google are in Google-Setup.txt. You need the key file you downloaded there.')
    print('Your Google password is only typed on Google\'s own page. Maya never sees it.\n')
    path = None
    found = sorted((Path.home()/'Downloads').glob('client_secret*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
    if found and input(f'Found {found[0].name} in Downloads. Use it? [Y/n] ').strip().lower() in ('','y','yes','j','ja'):
        path = found[0]
    elif load().get('client') and input('Use the key that is already saved? [Y/n] ').strip().lower() in ('','y','yes','j','ja'):
        pass
    else:
        path = Path(input('Drag the key file into this window and press Enter: ').strip().strip('"\'& '))
    if path:
        save(dict(load(),**client_file(path),refresh='',mail=''))
        print('Key saved, encrypted for this Windows user.')
    print('\nFirefox opens now. Choose your account.')
    print('Use the same account that made the key, and allow access to your calendar.')
    login(firefox.open_tab)
    data = _call('list_events',dict(pageSize=1,startTime=_iso(datetime.now()),endTime=_iso(datetime.now()+timedelta(days=7))))
    print('\nConnected to calendar:',str(data.get('summary','')).encode('ascii','replace').decode())
    if path and input('Delete the downloaded key file? It is no longer needed. [Y/n] ').strip().lower() in ('','y','yes','j','ja'):
        path.unlink(missing_ok=True)
        print('Deleted.')
    print('\nDone. Start Maya and say: Hey Maya, what is on my calendar this week?')
    print('For Gmail, say: Hey Maya, connect my mail.')

if __name__=='__main__':
    try:
        setup()
    except (Problem,OSError,EOFError,KeyboardInterrupt) as exc:
        print('\nNot connected.',exc)
        raise SystemExit(1)
