"""What she looks up becomes real 3D on the page: the pictures of a card get depth, and "show me a picture of ..." brings more pictures along.

The card itself stays the one of visual.py. After it is on the page this sends 'space' messages with its number:
  {id, n, depth}     the depth of picture n of the card
  {id, pictures}     up to five more pictures of the same subject, from Wikipedia, with their depth and who made them
  {clear}            put all loose pictures away
live-src/space.js draws them. The depth comes from Depth Anything V2 Small (Apache 2.0) on the processor of this PC, in python/models/depth.
No picture leaves the PC for it. Without the model file, or while a game runs, the pictures stay flat and everything else works.
SPACE_3D=0 in .env turns all of it off."""
import asyncio
import base64
import contextlib
import html
import io
import json
import re
import sys
import threading
import time
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import quote,unquote,urlencode,urlsplit
import agent
import armory
import fetching
import phrases
import places
import registry
import team
import visual
from config import env
from registry import jarvis_tool,schema

MODEL = places.MODELS/'depth'/'depth-anything-v2-small.onnx'
MORE = 5                        # extra pictures
REST = 240                      # seconds after which the model leaves the memory again
_net,_used,_lock = None,0,threading.Lock()
_jobs = set()
loose = False                   # more pictures went to the page

def on():
    return env('SPACE_3D','1')!='0'

def playing():
    """A game runs: leave the processor alone."""
    return bool(team.gaming or team.game)

# ---- near and far ----

def depth(image):
    """How near every point is, 0 to 1, or None without the model."""
    global _net,_used
    import numpy as np
    from PIL import Image
    if not MODEL.is_file():
        return None
    k = min(392/min(image.size),700/max(image.size))
    w,h = (max(14,round(v*k/14)*14) for v in image.size)
    x = (np.asarray(image.resize((w,h),Image.BICUBIC),np.float32)/255-[.485,.456,.406])/[.229,.224,.225]
    with _lock:
        if _net is None:
            import onnxruntime as ort
            o = ort.SessionOptions()
            o.intra_op_num_threads = 4                     # not the whole processor: she may be talking
            o.log_severity_level = 3
            _net = ort.InferenceSession(str(MODEL),o,providers=['CPUExecutionProvider'])
        y = _net.run(None,{_net.get_inputs()[0].name:x.transpose(2,0,1)[None].astype(np.float32)})[0].squeeze()
        _used = time.monotonic()
    low,high = np.percentile(y,(1,99.5))
    return np.clip((y-low)/max(high-low,1e-5),0,1).astype(np.float32)

def rest():
    global _net
    with _lock:
        if _net is not None and time.monotonic()-_used>REST-5:
            _net = None

def png(image):
    out = io.BytesIO()
    image.save(out,'PNG')
    return base64.b64encode(out.getvalue()).decode('ascii')

def relief(data):
    """data: the JPEG of the page, base64. {map, bg, front, cut} or None. map: red is the depth of what stands in front, green its shape and
    blue the depth of what is behind it. bg is the picture without what stands in front, filled in from its surroundings."""
    import cv2
    import numpy as np
    from PIL import Image
    image = Image.open(io.BytesIO(base64.b64decode(data))).convert('RGB')
    d = depth(image)
    if d is None:
        return None
    k = 400/max(image.size)
    w,h = (max(16,round(v*k)) for v in image.size)
    small = np.asarray(image.resize((w,h),Image.LANCZOS))
    d = cv2.resize(d,(w,h),interpolation=cv2.INTER_LINEAR)
    ring = lambda n:cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*n+1,2*n+1))
    edge = np.concatenate([small[:3].reshape(-1,3),small[-3:].reshape(-1,3),small[:,:3].reshape(-1,3),small[:,-3:].reshape(-1,3)])
    cut = (edge.min(1)>238).mean()>.82                                  # a product on white: the white goes away
    if cut:
        fill = np.zeros((h+2,w+2),np.uint8)
        paper = cv2.copyMakeBorder(small,1,1,1,1,cv2.BORDER_CONSTANT,value=(255,255,255))
        mask = np.zeros((h+4,w+4),np.uint8)
        cv2.floodFill(paper.copy(),mask,(0,0),0,(9,)*3,(9,)*3,4|cv2.FLOODFILL_MASK_ONLY|cv2.FLOODFILL_FIXED_RANGE|(255<<8))
        front = (mask[2:-2,2:-2]==0).astype(np.uint8)
        front = cv2.morphologyEx(front,cv2.MORPH_OPEN,ring(1))
        good = .03<front.mean()<.97
    if cut and good:
        inside = d[front>0]
        low,high = np.percentile(inside,(2,98))
        d = np.clip((d-low)/max(high-low,.08),0,1)*.75+.3
        back = np.zeros_like(d)
    else:
        cut = False
        # What stands in front: the level that lies between near and far at as many sharp edges as possible
        high,low = cv2.dilate(d,ring(2)),cv2.erode(d,ring(2))
        sharp = high-low>.11
        levels = np.linspace(.12,.8,35)
        score = [int((sharp&(low<t-.03)&(high>t+.03)).sum()) for t in levels]
        level = float(levels[int(np.argmax(score))])
        front = (d>level).astype(np.uint8)
        front = cv2.morphologyEx(front,cv2.MORPH_OPEN,ring(1))
        good = .04<front.mean()<.86 and max(score)>.9*(w+h)*.5
        if good:
            # The ground behind it: only from what is really far there
            hole = cv2.dilate(front,ring(4))
            back = cv2.inpaint((np.minimum(d,level)*255).astype(np.uint8),hole,3,cv2.INPAINT_TELEA).astype(np.float32)/255
            back = np.where(hole>0,cv2.GaussianBlur(back,(0,0),5),d)
        else:
            front,back = np.zeros((h,w),np.uint8),d
    if good:
        soft = cv2.GaussianBlur(front.astype(np.float32),(0,0),1.1)
        # the depth of the edge goes on outside, so the rim does not bend away
        near = d*front
        weight = cv2.GaussianBlur(front.astype(np.float32),(0,0),4)
        near = np.where(front>0,d,cv2.GaussianBlur(near,(0,0),4)/np.maximum(weight,1e-3))
        hole = cv2.dilate(front,ring(5))
        if cut:
            bg = np.full_like(small,24)
        else:
            tiny = cv2.resize(small,(w//2,h//2),interpolation=cv2.INTER_AREA)
            gone = cv2.resize(hole,(w//2,h//2),interpolation=cv2.INTER_NEAREST)
            filled = cv2.resize(cv2.inpaint(tiny,gone,4,cv2.INPAINT_TELEA),(w,h),interpolation=cv2.INTER_LINEAR)
            filled = cv2.GaussianBlur(filled,(0,0),3)
            a = cv2.GaussianBlur(hole.astype(np.float32),(0,0),2)[...,None]
            bg = (small*(1-a)+filled*a).astype(np.uint8)
    else:
        soft,near,bg = np.zeros((h,w),np.float32),d,small
    smooth = lambda a:cv2.GaussianBlur(a.astype(np.float32),(0,0),1.3)
    layers = np.stack([smooth(near),soft,smooth(back)],-1)
    out = io.BytesIO()
    Image.fromarray(bg).save(out,'JPEG',quality=84)
    return dict(map=png(Image.fromarray((np.clip(layers,0,1)*255).astype(np.uint8))),bg=base64.b64encode(out.getvalue()).decode('ascii'),front=bool(good),cut=bool(cut and good))

async def deep(data):
    if playing():
        return None
    try:
        found = await asyncio.to_thread(relief,data)
    except Exception as exc:                                 # a card without depth is better than no card
        print('Picture depth:',type(exc).__name__,flush=True)
        return None
    asyncio.get_running_loop().call_later(REST,lambda:later(asyncio.to_thread(rest)))
    return found

def later(work):
    async def quiet():
        with contextlib.suppress(OSError,ValueError,KeyError,TypeError,RuntimeError):
            await work
    job = asyncio.get_running_loop().create_task(quiet())
    _jobs.add(job)
    job.add_done_callback(_jobs.discard)

def open_now(number):
    return bool(visual.current) and visual.current['id']==number

# ---- more pictures of the same subject ----

DRAWN = re.compile(r'\b(?:drawing|painting|watercolou?r|engraving|sketch|illustration|woodcut|poster|foundations?|blueprint|patent|simulated|size of)\b',re.I)
DULL = re.compile(r'\b(?:map|locator|distribution|range|logo|flag|icon|signature|coat of arms|seal|diagram|chart|graph|plan|stamp|coin|sheet|symbol|skeleton|skull)s?\b',re.I)

def words_of(text):
    return ' '.join(html.unescape(re.sub(r'<[^>]{0,2000}>',' ',str(text or ''))).split())

def info(host,**more):
    q = dict(action='query',format='json',formatversion=2,prop='imageinfo',iiprop='url|size|mime|extmetadata',iiurlwidth=960,iiextmetadatafilter='Artist|LicenseShortName',**more)
    return (json.loads(fetching.fetch(f'https://{host}/w/api.php?'+urlencode(q),2_000_000)[0]).get('query') or {}).get('pages') or []

def article(url):
    """The pictures of a Wikipedia page in the order of the page: {file: words below it}"""
    u = urlsplit(url)
    if u.hostname!='en.wikipedia.org' or not u.path.startswith('/wiki/'):
        return {}
    data = json.loads(fetching.fetch('https://en.wikipedia.org/api/rest_v1/page/media-list/'+quote(unquote(u.path[6:]),safe=''),2_000_000)[0])
    return {i['title'].replace('_',' '):words_of((i.get('caption') or {}).get('text')) for i in data.get('items') or [] if i.get('type')=='image' and i.get('showInGallery') and i.get('title')}

def candidates(query,url):
    wanted = [w.rstrip('s') for w in visual.need(query)]
    rows,lead = [],True
    with contextlib.suppress(OSError,ValueError,KeyError,TypeError):
        texts = {f:t for f,t in article(url).items() if re.search(r'\.(?:jpe?g|png|webp)$',f,re.I) and not DULL.search(f+' '+t)}
        names = list(texts)[1:41]                           # the first one is on the card already
        found = {p['title'].replace('_',' '):p for p in info('en.wikipedia.org',titles='|'.join(names))} if names else {}
        rows = [(f,texts[f],found[f]) for f in names if f in found]
        rows.sort(key=lambda r:(bool(DRAWN.search(r[0]+' '+r[1])),not any(w in (r[0]+' '+r[1]).lower() for w in wanted)))
    if len(rows)<MORE:
        with contextlib.suppress(OSError,ValueError,KeyError,TypeError):
            have = {r[0] for r in rows}
            pages = sorted(info('commons.wikimedia.org',generator='search',gsrsearch=query+' filetype:bitmap',gsrnamespace=6,gsrlimit=12),key=lambda p:p.get('index',99))
            rows += [(p['title'],'',p) for p in pages if p['title'] not in have and not DULL.search(p['title'])]
    good = []
    for file,text,p in rows:
        i = (p.get('imageinfo') or [{}])[0]
        w,h = i.get('width') or 0,i.get('height') or 0
        if i.get('mime') not in ('image/jpeg','image/png','image/webp') or min(w,h)<330 or not .45<w/max(h,1)<2.4 or not i.get('thumburl'):
            continue
        more = i.get('extmetadata') or {}
        by = ', '.join(x for x in (visual.cut(words_of((more.get('Artist') or {}).get('value')),60),words_of((more.get('LicenseShortName') or {}).get('value'))) if x)
        name = re.sub(r'\.\w+$','',file.split(':',1)[-1])
        good.append(dict(title=visual.cut(text or re.sub(r'\s*\(\d+\)|\s+\d{5,}\S*','',name),110),by=visual.cut(by,110),image=i['thumburl']))
    return good[:MORE+4]

async def gallery(emit,number,query,url):
    global loose
    sent,room = 0,asyncio.Semaphore(3)
    async def fetch(row):
        async with room:
            return await asyncio.to_thread(fetching.picture,row['image'],(800,600)) if sent<MORE and open_now(number) else ''
    for row,coming in [(r,asyncio.ensure_future(fetch(r))) for r in await asyncio.to_thread(candidates,query,url)]:
        data = await coming
        if not data or sent>=MORE:
            continue
        sent += 1
        depths = await deep(data)
        if open_now(number):
            loose = True
            await emit('space',dict(id=number,pictures=[dict(title=row['title'],by=row['by'],data=data,**(depths or {}))]))

async def furnish(emit,number,items):
    for n,i in enumerate(items):
        found = await deep(i['picture']) if i.get('picture') else None
        if found and open_now(number):
            await emit('space',dict(id=number,n=n,depth=found))

# ---- the cards of visual.py ----

show,picture_card,look_for = visual.show,visual.picture_card,visual.look_for
known = ContextVar('page',default=None)      # the page that look_up_3d found already

async def look_for_known(query):
    page = known.get()
    if page and page['title']==query:
        for wait in (0,.7):                              # the picture store sometimes says no to the first try
            await asyncio.sleep(wait)
            if picture := await asyncio.to_thread(fetching.picture,page['image']):
                return dict(page,picture=picture)
    return await look_for(query)

async def show_deep(mode,title,items=(),*args,**more):
    number = await show(mode,title,items,*args,**more)
    emit = visual.out.get()
    if number and emit and on() and not more.get('loading') and not registry.away() and open_now(number) and any(i.get('picture') for i in items):
        later(furnish(emit,number,list(items)[:3]))
    return number

async def picture_card_more(query):
    said = await picture_card(query)
    card,emit = visual.current,visual.out.get()
    if card and emit and on() and not card['loading'] and not registry.away() and card['items'] and card['items'][0].get('picture'):
        later(gallery(emit,card['id'],query,card['items'][0]['url']))
    return said

visual.show,visual.picture_card,visual.look_for = show_deep,picture_card_more,look_for_known

@jarvis_tool('put_pictures_away','Take the loose 3D pictures off the page.',schema(),'low')
async def put_pictures_away():
    global loose
    emit = visual.out.get()
    if not emit:
        return 'There are no pictures on the page.'
    loose = False
    await emit('space',dict(clear=True))
    return 'Done.'

AWAY = re.compile(r"(?:please )?(?:put|take|clear|remove|clean up|tidy(?: up)?)(?: away)? (?:all )?(?:the |those |these |my )?(?:loose |floating |3d )*(?:pictures|photos|images)(?: away| down| off(?: the screen)?)?",re.I)

def parse(text: str):
    # Only while there are some: else "remove the pictures" is about files
    return ('put_pictures_away',{}) if loose and AWAY.fullmatch(phrases.tidy(text).strip(' .?!')) else None

# ---- "Look up ..." ----
# A thing, an animal or a place goes to the card with its pictures in 3D. Before this it went to Google in Firefox, and without Firefox in front
# to the local model, which often failed. Questions, news, prices, people he saved and "on Google" keep their old way.

ASK = r'(?:please )?(?:(?:can|could|will|would) you )?(?:please )?'
PHOTOS = r'(?:pictures?|photos?|photographs?|images?|pics?)'
END = re.compile(r'(?: (?:for me|please|now|in 3-?d|(?:in|on|with) (?:the |your )?(?:3-?d )?visuali[sz]er|and show (?:me|it|them)(?: to me)?))+$',re.I)
SEEN = re.compile(rf'{ASK}(?:look ?up|find|search(?: for)?|show|get|bring up|pull up)(?: me)? (?:some |a few |the )?(?P<what>.+?) {PHOTOS}',re.I)
SEEN_OF = re.compile(rf'{ASK}(?:look ?up|find|search(?: for)?|show|get|bring up|pull up)(?: me)? (?:some |a few |the |an? )?{PHOTOS} (?:of|with) (?P<what>.+)',re.I)
LOOK = re.compile(rf'{ASK}look ?up (?P<what>.+)',re.I)
FILES = re.compile(r'\b(?:folders?|pc|computer|phone|downloads?|drive|disk|desktop|files?|gallery|saved|newest|last|google|firefox|instagram|facebook|tik ?tok|youtube|pinterest|reddit|discord)\b',re.I)
CHANGES = re.compile(r"\b(?:weather|forecast|news|latest|newest|today|tonight|tomorrow|yesterday|now|current(?:ly)?|prices?|costs?|cheap(?:est)?|deals?|buy|sale|scores?|results?|standings|release date|tickets?|flights?|trains?|bus|hotels?|"
    r"near|nearby|directions|route|address|phone number|opening hours|open|reviews?|best|top|recipes?|lyrics|meaning|definition|define|translat\w+|tutorials?|guide|code|error|fix|download|versus|vs|difference|"
    r"contacts?|e-?mails?|messages?|reminders?|notes?|calendar|logs?|health|on|at|from|if|because|website|site|page|link)\b|\w\.(?:com|net|org|no|io|gg)\b",re.I)
QUESTION = re.compile(r"(?:how|who|what|when|where|why|which|whose|whether|is|are|was|were|does|do|did|can|could|should|will|it|that|this|them|him|her|some|something|more|information|info)\b",re.I)

def subject(text):
    """What must be looked up in 3D, else ''."""
    s = END.sub('',phrases.tidy(text).strip(' .?!'))
    m = SEEN.fullmatch(s) or SEEN_OF.fullmatch(s)
    if m:
        what = m['what']
        if FILES.search(what) or re.match(r'(?:his|her|their|he|she|they|we|i)\b',what,re.I):
            return ''
    else:
        m = LOOK.fullmatch(s)
        what = m['what'] if m else ''
        if not what or CHANGES.search(what) or QUESTION.match(what) or len(what.split())>7 or saved(what):
            return ''
    if visual.MINE.search(what) or visual.EXTRA.search(what) or re.fullmatch(r'(?:the|an?|some|any|all|more|other|new|old|next|few|those|these)(?: (?:the|other|new|old|loose|3-?d))*',what,re.I):
        return ''
    return visual.year(re.sub(r'^(?:an?|the|some) ','',what.strip(' ,'),flags=re.I))[:120].strip()

def saved(name):
    """Somebody from his own contacts is not a subject for Wikipedia."""
    book = sys.modules.get('jarvis_plugin_contact_dossier')
    with contextlib.suppress(Exception):
        return bool(book and book._find_key(book._load_db(),name))
    return False

def fits(query,title):
    """The page is about what was asked, and not about something that only mentions it."""
    wanted,have = visual.need(query),title.lower()
    return bool(wanted) and sum(w.rstrip('s') in have for w in wanted)>=max(1,len(wanted)*.6)

@jarvis_tool('look_up_3d','Look one thing, animal, place or well-known subject up and show it on the page with details and pictures in 3D. For "look up red panda" and "look up dog pictures".',
             schema(['query'],query=dict(type='string',minLength=2,maxLength=120)))
async def look_up_3d(query):
    page = await visual.wiki(query)
    if page and page['image'] and fits(query,page['title']):
        token = known.set(page)
        try:
            return await visual.picture_card(page['title'])
        finally:
            known.reset(token)
    if 'web_answer' in registry.tools and not registry.away():
        return await registry.tools['web_answer'][2](query=query)
    return await visual.picture_card(query)

registry.SAME['look_up_3d'] = 'web_search'           # asks, or does not ask, as show_picture and web_answer do
team.HIDDEN += ('look_up_3d',)
armory.INSIDE |= {'look_up_3d','put_pictures_away'}

_direct = agent.direct
def direct(text):
    if found := parse(text):
        return found
    found = _direct(text)
    if on() and len(text)<200 and (not found or found[0]=='firefox_page' and found[1].get('action')=='google' and found[1].get('where')=='maybe'):
        if what := subject(text):
            return 'look_up_3d',dict(query=what)
    return found
agent.direct = direct
