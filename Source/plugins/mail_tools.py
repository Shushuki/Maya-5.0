import asyncio
import functools
import inspect
from datetime import datetime,timedelta
from urllib.parse import quote,urlsplit
import activity
import firefox
import gcal
import gmail
from registry import jarvis_tool,schema,choice

TEXT = dict(type='string',minLength=1,maxLength=100)
PICK = dict(number=dict(type='integer',minimum=1,maximum=20,description='Place in the list that was just read out'),latest=dict(type='boolean'),sender=TEXT,about=TEXT)

def calm(fn):
    @functools.wraps(fn)
    async def run(*args,**kw):
        try:
            return await fn(*args,**kw)
        except gcal.Problem as exc:
            activity.event('mail','problem / '+str(exc)[:70])       # fixed sentences, nothing from a mail
            return str(exc)
    run.__signature__ = inspect.signature(fn)
    return run

@jarvis_tool('mail_login','Connect or disconnect Gmail, for reading only.',schema(['on'],on=dict(type='boolean')),'low')
@calm
async def mail_login(on):
    if not on:
        gmail.remember([])
        return await asyncio.to_thread(gcal.disconnect,'mail')
    await gcal.connect('mail')
    return "Google's page opens in Firefox. Approve reading there, and I will tell you when it works."

def query(sender='',about='',day=''):
    parts = []
    if gmail.words(sender):
        parts.append(f'from:({gmail.words(sender)})')
    if gmail.words(about):
        parts.append(gmail.words(about))
    if day:
        date = datetime.now().date()-timedelta(days=day=='yesterday')
        parts.append(f'in:inbox after:{date:%Y/%m/%d} before:{date+timedelta(days=1):%Y/%m/%d}')
    return ' '.join(parts)

@jarvis_tool('mail_list','List new mail, or mail from someone, about something or of a day. Without arguments: unread mail of the last 3 days.',
             schema(sender=TEXT,about=TEXT,day=choice('today','yesterday')),'low')
@calm
async def mail_list(sender='',about='',day=''):
    if not (sender or about or day):
        (rows,more,held),(other,plenty,held2) = await asyncio.gather(gmail.search(gmail.NEW+' category:primary'),gmail.search(gmail.NEW+' -category:primary',50))
        gmail.remember(rows or other[:5])
        rest = f"{len(other)}{' or more' if plenty else ''}"
        tail = f" {rest} more under the other tabs." if other and rows else ''
        if held+held2:
            tail += ' Google held back something suspicious.'
        if not rows:
            return (f"No new personal mail, but {rest} under the other tabs. " + ('The newest: ' if len(other)>1 else '')+gmail.listing(other) if other else 'No new mail in the last 3 days.')+(tail if held+held2 else '')
        return f"{len(rows)}{' or more' if more else ''} new mail{'s' if len(rows)!=1 else ''}. "+gmail.listing(rows)+tail
    rows,more,held = await gmail.search((query(sender,about,day)+' -in:sent').strip())
    gmail.remember(rows)
    about_what = ' '.join(filter(None,('from '+sender if sender else '','about '+about if about else '',day)))
    if not rows:
        return f'I found no mail {about_what}.'
    count = '1 mail' if len(rows)==1 else f"{len(rows)}{' or more' if more else ''} mails"
    return f"{count} {about_what}. "+('The newest: ' if len(rows)>5 else '')+gmail.listing(rows)

async def pick(number=0,latest=False,sender='',about=''):
    """One mail, or a sentence that explains why not."""
    if sender or about:
        rows = gmail.recent()
        asked = gmail.words(sender or about).lower()
        near = [m for m in rows if asked and asked in (m['name'] if sender else m['subject']).lower()]
        if near:
            return near[0]
        rows,_,_ = await gmail.search(query(sender,about)+' -in:sent',5)
        gmail.remember(rows)
        return rows[0] if rows else f"I found no mail {'from '+sender if sender else 'about '+about}."
    if latest:
        rows,_,_ = await gmail.search('in:inbox category:primary',5)
        gmail.remember(rows)
        return rows[0] if rows else 'Your inbox is empty.'
    rows = gmail.recent()
    if number:
        return rows[number-1] if number<=len(rows) else 'There is no such mail in the list. Ask me for new mail first.'
    if gmail.current:
        return gmail.current
    return rows[0] if len(rows)==1 else 'Which one? Say the number or who it is from.' if rows else 'Ask me for new mail first.'

@jarvis_tool('mail_read','Summarise one mail, or read it word for word.',schema(**PICK,whole=dict(type='boolean')),'low')
@calm
async def mail_read(number=0,latest=False,sender='',about='',whole=False):
    mail = await pick(number,latest,sender,about)
    if isinstance(mail,str):
        return mail
    mail = await gmail.fetch(mail)
    gmail.current = dict(mail,body='')      # the text itself is not kept
    text = gmail.clean(mail['body'])
    head = f"From {mail['name']}{', '+mail['domain'] if mail['domain'] else ''}, {gmail.when(mail['at'])}. {mail['subject'].rstrip('.')}. "
    files = f" It has {mail['files']} attachment{'s' if mail['files']!=1 else ''}, which I do not open." if mail['files'] else ''
    if not text:
        return head+'It has no text I can read.'+files
    if whole or len(text)<160:
        return head+gmail.line(text,1500)+(' The rest is in Gmail.' if len(text)>1500 else '')+files
    return head+await gmail.summary(mail,text)+files

@jarvis_tool('mail_open','Open one mail in Gmail in Firefox.',schema(**PICK),'low')
@calm
async def mail_open(number=0,latest=False,sender='',about=''):
    mail = await pick(number,latest,sender,about)
    if isinstance(mail,str):
        return mail
    u = urlsplit(mail['url'])
    if u.scheme!='https' or u.hostname!='mail.google.com':
        return 'Google gave me no address for that mail. Open Gmail instead.'
    gmail.current = mail
    await asyncio.to_thread(firefox.open_tab,mail['url'])
    return f"Opening the mail from {mail['name']}."

@jarvis_tool('mail_show','Search inside Gmail in Firefox.',schema(['about'],about=TEXT),'low')
def mail_show(about):
    what = gmail.words(about)
    if not what:
        return 'What should I search for in Gmail?'
    firefox.open_tab('https://mail.google.com/mail/u/0/#search/'+quote(what,safe=''))
    return f'Searching Gmail for {what}.'

@jarvis_tool('mail_help','Explain what is possible with mail.',schema(),'low')
def mail_help():
    return 'I can only read your mail. Sending, answering and deleting you do in Gmail yourself. Say open my Gmail.'

def parse(text: str):
    return None

