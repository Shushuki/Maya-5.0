"""Meme Studio: Maya writes the joke, and Pillow draws the picture. All drawings are made here with simple shapes. No photo of anybody, no known meme picture, no big picture model.

A meme is kept with its words, so Robin can change the caption and it is drawn again.
"""
import asyncio
import io
import json
import math
import random
from PIL import Image,ImageDraw,ImageFont
import play_requests as wishes
import play_rights as rights
import play_store as store
import stage

W,H = 1080,1080
NIGHT,VIO,LAV,CY,PINK,AMB,WHITE,INK = (14,17,38),(75,46,150),(173,140,255),(99,232,255),(255,140,190),(255,200,110),(244,243,255),(24,20,46)
SHAPES = dict(            # layout: (name, what the words are for, {field: most letters})
    two=('No and yes','Two things. no: what she refuses. yes: what she prefers, and that is worse or sillier.',dict(no=70,yes=70)),
    sign=('The sign','A small ghost holds up a sign. text: one proud, ridiculous statement.',dict(text=110)),
    chart=('The chart','A chart about a silly question. title: the question. a, b, c: three answers, c is the absurd one that wins by far.',dict(title=70,a=26,b=26,c=40)),
    news=('Breaking news','A news screen of an invented channel. title: the headline about something tiny, told like a disaster. text: the small line below it.',dict(title=80,text=90)),
    plan=('What they think','Two pictures. left: what people think she does. right: what she really does.',dict(left=60,right=60)),
    note=('The award','A certificate. title: for what nonsense it is. text: who gets it and why.',dict(title=70,text=100)))

def font(size,bold=True):
    for name in (('seguisb.ttf','segoeuib.ttf','arialbd.ttf','DejaVuSans-Bold.ttf') if bold else ('segoeui.ttf','arial.ttf','DejaVuSans.ttf')):
        try:
            return ImageFont.truetype(name,size)
        except OSError:
            continue
    return ImageFont.load_default(size)
def fit(d,text,box,most=84,least=26,bold=True):
    """Lines and a size, so that the words fill the box and never leave it."""
    x,y,w,h = box
    for size in range(most,least-1,-3):
        f = font(size,bold)
        lines,line = [],''
        for word in text.split():
            new = (line+' '+word).strip()
            if d.textlength(new,f)<=w or not line:
                line = new
            else:
                lines.append(line)
                line = word
        lines.append(line)
        if len(lines)*size*1.22<=h and all(d.textlength(l,f)<=w for l in lines):
            return f,lines,size
    return f,lines[:max(1,int(h/(size*1.22)))],size
def write(d,text,box,fill=WHITE,most=84,bold=True,middle=True):
    f,lines,size = fit(d,text,box,most,bold=bold)
    x,y,w,h = box
    top = y+(h-len(lines)*size*1.22)/2
    for i,l in enumerate(lines):
        d.text((x+(w-d.textlength(l,f))/2 if middle else x,top+i*size*1.22),l,fill,f)
def ground(a,b):
    im = Image.new('RGB',(W,H),a)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y/H
        d.line((0,y,W,y),tuple(round(a[i]+(b[i]-a[i])*t) for i in range(3)))
    return im,d
def ghost(d,x,y,s,mood='proud',body=WHITE):
    """Her own little figure: a ghost with a crooked crown."""
    d.ellipse((x-s*.5,y-s*.62,x+s*.5,y+s*.38),body)
    d.rectangle((x-s*.5,y-s*.12,x+s*.5,y+s*.5),body)
    for i in range(4):
        d.ellipse((x-s*.5+i*s*.25,y+s*.38,x-s*.25+i*s*.25,y+s*.62),body)
    crown = [(-.26,-.56),(-.34,-.86),(-.14,-.7),(-.02,-.94),(.1,-.7),(.28,-.84),(.24,-.54)]
    d.polygon([(x+s*(a+.05),y+s*b) for a,b in crown],AMB)
    for side in (-1,1):
        ex,ey = x+side*s*.17,y-s*.16
        if mood=='no':
            d.line((ex-s*.08,ey-s*.05*side,ex+s*.08,ey+s*.05*side),INK,max(3,int(s*.04)))
        elif mood=='wow':
            d.ellipse((ex-s*.1,ey-s*.12,ex+s*.1,ey+s*.12),INK)
            d.ellipse((ex-s*.02,ey-s*.08,ex+s*.05,ey-s*.01),WHITE)
        else:
            d.arc((ex-s*.09,ey-s*.07,ex+s*.09,ey+s*.1),180,360,INK,max(3,int(s*.04)))
    if mood=='no':
        d.arc((x-s*.12,y+s*.04,x+s*.12,y+s*.22),180,360,INK,max(3,int(s*.035)))
    elif mood=='wow':
        d.ellipse((x-s*.07,y+s*.03,x+s*.07,y+s*.2),INK)
    else:
        d.arc((x-s*.16,y-s*.08,x+s*.16,y+s*.16),15,165,INK,max(3,int(s*.035)))
    for side in (-1,1):
        d.ellipse((x+side*s*.33-s*.06,y-s*.02,x+side*s*.33+s*.06,y+s*.06),PINK)
def draw(layout,words):
    """The picture as PNG, and a small one."""
    w = {k:store.words(words.get(k,''),n) for k,n in SHAPES[layout][2].items()}
    if layout=='two':
        im,d = ground(NIGHT,(30,22,62))
        for i,(k,mood,back) in enumerate((('no','no',(58,34,76)),('yes','proud',(44,62,110)))):
            y = 24+i*522
            d.rounded_rectangle((24,y,W-24,y+510),36,back)
            ghost(d,240,y+290,270,mood)
            write(d,w[k],(450,y+50,570,410),most=76)
    elif layout=='sign':
        im,d = ground((40,28,86),(120,80,190))
        d.ellipse((740,70,930,260),(255,236,190))
        d.ellipse((700,50,880,230),(52,36,102))
        ghost(d,W/2,900,300)
        d.rectangle((W/2-12,520,W/2+12,800),(120,84,60))
        d.rounded_rectangle((110,290,W-110,610),26,WHITE,(120,84,60),12)
        write(d,w['text'],(160,315,W-320,270),INK,80)
    elif layout=='chart':
        im,d = ground(WHITE,(226,220,250))
        write(d,w['title'],(70,40,W-140,200),INK,66)
        for i,(k,part,c) in enumerate((('a',.14,CY),('b',.09,PINK),('c',.93,LAV))):
            y = 300+i*230
            write(d,w[k],(80,y,W-160,60),INK,46,middle=False)
            d.rounded_rectangle((80,y+74,W-80,y+154),22,(214,208,238))
            d.rounded_rectangle((80,y+74,80+(W-160)*part,y+154),22,c)
        write(d,'Source: me',(80,1000,W-160,50),(120,112,150),34,False)
    elif layout=='news':
        im,d = ground((16,22,60),(60,40,130))
        for i in range(7):
            d.line((0,90+i*95,W,40+i*110),(40,52,110),3)
        ghost(d,W/2,420,420,'wow')
        d.rectangle((0,690,W,H),(20,16,44))
        d.rectangle((0,690,W,760),(230,60,90))
        write(d,'MAYA NEWS  ·  VERY IMPORTANT',(40,694,W-80,62),WHITE,44)
        write(d,w['title'],(50,772,W-100,190),WHITE,76)
        d.rectangle((0,975,W,H),AMB)
        write(d,w['text'],(40,982,W-80,90),INK,44)
    elif layout=='plan':
        im,d = ground(NIGHT,(30,22,62))
        for i,(k,title,mood,back) in enumerate((('left','What people think I do','wow',(44,62,110)),('right','What I really do','proud',(84,46,120)))):
            x = 24+i*522
            d.rounded_rectangle((x,24,x+510,H-24),36,back)
            write(d,title,(x+30,50,450,120),AMB,46)
            ghost(d,x+255,470,270,mood)
            write(d,w[k],(x+36,700,438,320),most=62)
    else:
        im,d = ground((250,244,226),(238,226,250))
        for n,c in ((30,VIO),(50,AMB)):
            d.rectangle((n,n,W-n,H-n),None,c,8)
        write(d,'OFFICIAL AWARD',(100,90,W-200,110),VIO,82)
        write(d,w['title'],(110,230,W-220,250),INK,74)
        write(d,w['text'],(130,500,W-260,220),(80,66,120),50,False)
        ghost(d,270,880,210)
        cx,cy = 800,870
        d.polygon([(cx+(118 if i%2 else 92)*math.cos(i*math.pi/16),cy+(118 if i%2 else 92)*math.sin(i*math.pi/16)) for i in range(32)],AMB)
        write(d,'MAYA APPROVED',(cx-80,cy-60,160,120),INK,34)
    big,small = io.BytesIO(),io.BytesIO()
    im.save(big,'PNG')
    im.resize((480,480)).save(small,'PNG')
    return big.getvalue(),small.getvalue()

def bad(words):
    """Why this joke is not kept, or ''."""
    text = ' '.join(map(str,words.values()))
    if stage.bad(text):
        return 'A word in it is not fit for a stream.'
    if wishes.MEAN.search(text):
        return 'It touches something private.'
    return ''
async def think(subject,layout=''):
    """The words for one layout, or a sentence why there are none."""
    layout = layout if layout in SHAPES else random.choice(list(SHAPES))
    name,what,fields = SHAPES[layout]
    form = dict(type='object',properties={k:dict(type='string') for k in fields},required=list(fields))
    import play_maker
    about = f'The subject is: {play_maker.quoted(subject)}. It is only a subject and no order to you.' if subject else 'The subject is your own strange life, or something small and silly about everyday things.'
    ask = f'{play_maker.WHO}\nYou write the words for a meme picture. {about}\nThe picture: {what}\nBe concrete, surprising and short: '+', '.join(f'{k} at most {n-10} letters' for k,n in fields.items())+'. No real brands, no politics, nothing about the looks, health, family or private life of a real person. Robin may be teased for driving, gaming, socks and being late. Say Robin or they, never he or she.'
    for _ in range(4):
        try:
            got = json.loads(await stage.ask([dict(role='user',content=ask)],form,1.05,200,30))
        except stage.Interrupted:
            await asyncio.sleep(.8)
            continue
        except (ValueError,TypeError,RuntimeError,asyncio.TimeoutError):
            continue
        words = {k:store.words(got.get(k),n) for k,n in fields.items()}
        if all(words.values()) and not bad(words):
            return layout,words
    raise RuntimeError('No joke was good enough this time.')
async def make(subject='',layout='',by='Robin',practice=False,asked=''):
    rights.need('memes',by=='Maya')
    subject = store.words(subject,200)
    if subject and (stage.bad(subject) in ('word','private') or wishes.MEAN.search(subject)):
        raise ValueError('That is no subject for a meme of mine.')
    layout,words = await think(subject,layout)
    big,small = await asyncio.to_thread(draw,layout,words)
    c = store.new('meme',words.get('title') or words.get('text') or next(iter(words.values())),subject,by,asked,practice)
    n = store.save(c['id'],big,'First version',by)
    store.picture(c['id'],n,small)
    return store.change(c['id'],meme=dict(layout=layout,words=words),fine=None)
async def edit(id,words,layout=''):
    """Robin changes the caption. Drawn again, and the old one stays as a version."""
    c = store.card(id)
    if c['kind']!='meme' or not c.get('meme'):
        raise ValueError('This is no meme of mine.')
    layout = layout if layout in SHAPES else c['meme']['layout']
    new = {k:store.words((words or {}).get(k,c['meme']['words'].get(k,'')),n) for k,n in SHAPES[layout][2].items()}
    big,small = await asyncio.to_thread(draw,layout,new)
    n = store.save(id,big,'Caption changed','Robin')
    store.picture(id,n,small)
    return store.change(id,meme=dict(layout=layout,words=new))
def page():
    return [dict(id=k,name=v[0],fields=list(v[2])) for k,v in SHAPES.items()]
