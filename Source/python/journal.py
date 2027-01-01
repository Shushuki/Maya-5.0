"""Per-turn diagnostics. Only bounded, redacted text is encrypted and saved."""
from contextvars import ContextVar
from datetime import datetime
from time import monotonic
import json
import re
import sqlite3
import activity
import vault
from fish_key import protect  # shared Windows DPAPI function, no service calls

current=ContextVar('turn_record',default=None)
sensitive=re.compile(r'(?i)\b(?:password|passcode|pin|api[ _-]?key|bearer|access token|authorization|secret|otp|verification code|credit card|clipboard|passord|engangskode)\b|(?:gsk_|sk-|ghp_|eyJ)[\w.-]{6,}|[\w-]{30,}|(?:\d[ -]?){12,}')
url=re.compile(r'https?://\S+',re.I)
email=re.compile(r'\b[\w.+-]+@[\w.-]+\.\w+\b')
def clean(text):
    return email.sub('[email]',url.sub('[URL]',text))

def init():
    activity.query('CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)')

def clear():
    init()
    activity.query('DELETE FROM conversations')

KEEP=600
def day(date):
    """All saved turns of one day, oldest first."""
    init()
    rows=[]
    for (blob,) in activity.query('SELECT payload FROM conversations ORDER BY id'):
        try:
            row=json.loads(protect(blob,False))
        except (OSError,ValueError):
            continue
        if row['stamp'][:10]==date:
            rows.append(row)
    return rows

def everything():
    """[(id, row)], the oldest first."""
    init()
    rows=[]
    for key,blob in activity.query('SELECT id,payload FROM conversations ORDER BY id'):
        try:
            rows.append((key,json.loads(protect(blob,False))))
        except (OSError,ValueError):
            continue
    return rows

def open_now():
    """The list for the window. With viewers, or while OBS streams or records, only what was said in public. A row without a mark counts as private."""
    import discreet
    return [r for r in recent() if discreet.alone() or r.get('space')=='public' and discreet.may(str(r.get('command') or '')) and discreet.may(str(r.get('reply') or ''))]

def recent():
    init()
    result=[]
    for (blob,) in activity.query('SELECT payload FROM conversations ORDER BY id DESC LIMIT 100'):
        try:
            result.append(json.loads(protect(blob,False)))
        except (OSError,ValueError):
            continue
    return result

class Record:
    def __init__(self,text,source):
        self.stamp=datetime.now().astimezone().isoformat(timespec='seconds')
        self.started=monotonic()
        self.text=text
        self.source=source
        self.reply=''
        self.trace=[]
        self.status='finished'
        self.hidden=False
        import chronicle
        self.space,self.show=chronicle.where(),chronicle.show()        # at home, in practice, or while a stream is on
        self.kept=chronicle.kept()
        self.calendar=False     # appointments are read from Google again, never kept here

    def add(self,name,state):
        if name=='clipboard':
            self.hidden=True
        if name=='briefing' or name.startswith(('calendar_','mail_')) and not name.endswith('_login'):
            self.calendar=True
        self.trace.append(name+' · '+state)
        if state=='timeout':
            self.status='expired'
        elif state=='declined' and self.status!='expired':
            self.status='declined'
        elif state.startswith('failed'):
            self.status='failed'

    def save(self,ms):
        import chronicle
        if 'practice' in (self.space,chronicle.where()):
            if not self.kept or not chronicle.kept():
                return           # practice is thrown away, unless Robin wants to keep it
            self.space='practice'
        private=self.hidden or chronicle.sensitive(self.text+' '+self.reply)
        payload=dict(stamp=self.stamp,source=self.source,ms=ms,status=self.status,
                     command='[sensitive turn omitted]' if private else clean(self.text)[:2000],
                     reply='' if private else '[Answers from your calendar and mail are not saved]' if self.calendar else clean(self.reply)[:4000],trace=self.trace[:60],space=self.space,show=self.show or chronicle.show())
        encrypted=protect(json.dumps(payload,ensure_ascii=False).encode('utf8'),True)
        init()
        activity.query('INSERT INTO conversations(payload) VALUES (?)',encrypted)
        activity.query('DELETE FROM conversations WHERE id NOT IN (SELECT id FROM conversations ORDER BY id DESC LIMIT ?)',KEEP)
        if payload['reply'] and not private and not self.calendar and self.space!='practice':
            try:
                vault.log_turn(self.stamp,payload['command'],payload['reply'])
            except OSError:
                pass              # the vault may be on a drive that is away

def note(name,state):
    record=current.get()
    if record:
        record.add(name,state)
