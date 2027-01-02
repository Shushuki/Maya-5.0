"""Pages in Maya's window for parts that somebody else builds: Avatar Studio, Performance Center, Gaming Mode, Brain Benchmark, Hardware Monitor.

register('performance',page=...,act=...,look=...) and the page is in the menu. Without it, the menu does not have it: no button without something behind it.
page() says what stands on the page, in the building blocks of Maya's own design (see INTEGRATION-CONTRACT.md). act(name, value) is a click in the window on this PC. Nobody else gets there.
"""
import asyncio
import inspect
import re

PLACES = dict(avatar=('Avatar Studio','person'),performance=('Performance Center','sliders'),gaming=('Gaming Mode','game'),benchmark=('Brain Benchmark','flask'),hardware=('Hardware Monitor','monitor'),companion=('Mobile Companion','chat'))
rows = {}                        # {id: dict}
changed = None                   # tells the window, see playground.py

def register(id,page,act=None,look=None,again=None,stops=''):
    """page() -> dict(sub, cards=[...]), quick or async. look() -> ('green', 'a sentence') for the list of components. again() -> (worked, 'a sentence') begins the part again."""
    if id not in PLACES:
        raise ValueError('There is no place for this page. Ask for one in SHARED-ROADMAP.md.')
    if not callable(page):
        raise ValueError('page has to be a function.')
    rows[id] = dict(page=page,act=act,look=look,again=again)
    if look:
        import live_parts
        live_parts.join(id,PLACES[id][0],'A part of its own',look,again,stops)
    _tell()
def unregister(id):
    if rows.pop(id,None):
        import live_parts
        live_parts.leave(id)
    _tell()
def refresh():
    """Something on a page changed. The window asks for the page that is open, at most three times a second. From any thread."""
    _tell()
def _tell():
    if changed:
        changed()
def menu():
    return [dict(id=i,name=PLACES[i][0],icon=PLACES[i][1]) for i in PLACES if i in rows]

KINDS = ('facts','rows','text','bars','buttons','log')
def clean(got):
    """Only the known building blocks, and only as much as a page can show."""
    word = lambda v,n=200:str('' if v is None else v)[:n]
    number = lambda v:v if type(v) in (int,float) and v==v and abs(v)<1e12 else None
    def button(b):
        return dict(text=word(b.get('text'),60),act=word(b.get('act'),60),value=b.get('value') if isinstance(b.get('value'),(str,int,float,bool,type(None))) else None,main=b.get('main') is True,danger=b.get('danger') is True,sure=word(b.get('sure'),300),off=b.get('off') is True)
    def control(c):
        kind = c.get('kind') if isinstance(c,dict) else ''
        if kind=='button':
            return dict(button(c),kind=kind)
        if kind=='switch':
            return dict(kind=kind,act=word(c.get('act'),60),on=c.get('on') is True)
        if kind=='choice':
            return dict(kind=kind,act=word(c.get('act'),60),value=word(c.get('value'),80),choices=[[word(a,80),word(b,80)] for a,b in list(c.get('choices') or ())[:40]])
        if kind=='slider':
            return dict(kind=kind,act=word(c.get('act'),60),**{k:number(c.get(k)) or 0 for k in ('value','low','high')},step=number(c.get('step')) or 1,unit=word(c.get('unit'),12))
        if kind=='lamp':
            return dict(kind=kind,color=c.get('color') if c.get('color') in ('green','blue','yellow','orange','red','purple','off') else 'off',text=word(c.get('text'),60))
        return None
    cards = []
    for c in list((got or {}).get('cards') or ())[:24]:
        if isinstance(c,dict):
            cards.append(dict(title=word(c.get('title'),80),sub=word(c.get('sub'),300),lamp=control(dict(c['lamp'],kind='lamp')) if isinstance(c.get('lamp'),dict) else None,text=word(c.get('text'),2000),
                facts=[[word(a,60),word(b,80)] for a,b in list(c.get('facts') or ())[:40]],rows=[dict(title=word(r.get('title'),90),text=word(r.get('text'),300),control=control(r.get('control'))) for r in list(c.get('rows') or ())[:60] if isinstance(r,dict)],
                bars=[dict(name=word(b.get('name'),60),value=number(b.get('value')),of=number(b.get('of')) or 100,text=word(b.get('text'),40)) for b in list(c.get('bars') or ())[:20] if isinstance(b,dict)],buttons=[button(b) for b in list(c.get('buttons') or ())[:12] if isinstance(b,dict)],log=[word(l,300) for l in list(c.get('log') or ())[-60:]],
                picture=c['picture'] if isinstance(c.get('picture'),str) and len(c['picture'])<200000 and re.fullmatch(r'data:image/png;base64,[A-Za-z0-9+/=]+',c['picture']) else ''))
    return dict(sub=word((got or {}).get('sub'),300),cards=cards)
async def _call(fn,*a):
    got = fn(*a) if inspect.iscoroutinefunction(fn) else await asyncio.to_thread(fn,*a)
    return await got if inspect.isawaitable(got) else got
async def page(id):
    """What stands on it now. A part that hangs or falls over says so on its page, and nothing else notices."""
    if id not in rows:
        return dict(id=id,gone=True,sub='This part is not installed.',cards=[])
    try:
        return dict(clean(await asyncio.wait_for(_call(rows[id]['page']),4)),id=id)
    except asyncio.TimeoutError:
        why = 'It did not answer within four seconds.'
    except Exception as exc:
        why = f'It could not be shown: {type(exc).__name__}.'
    return dict(id=id,sub='',cards=[dict(title='This part has a fault',sub=why,lamp=None,text='',facts=[],rows=[],bars=[],buttons=[],log=[])])
async def act(id,name,value=None):
    """A click. Returns a sentence for Robin, or ''."""
    row = rows.get(id)
    if not row or not row['act']:
        return 'This part is not installed.'
    try:
        return str(await asyncio.wait_for(_call(row['act'],str(name)[:60],value),60) or '')[:300]
    except asyncio.TimeoutError:
        return 'That took too long.'
    except Exception as exc:
        return f'That did not work: {str(exc)[:160] or type(exc).__name__}'
