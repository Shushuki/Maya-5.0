"""Another look for the page: colours, sounds and a background picture. Noctilux is the standard and always one sentence away.

Colours and sounds change at once and are made here. The picture is painted by ComfyUI on this PC afterwards and kept, so the same theme
is there at once the next time. Everything is measured before it is used: colours are made lighter and pictures darker until text on
them can be read. Red, amber and the health log never change their colour, and the sound that also announces a seizure timer keeps its
loudness."""
import base64
import colorsys
import hashlib
import json
import math
import re
import sfx
from config import DATA

FOLDER = DATA/'themes'
CURRENT = FOLDER/'current.json'
VOID,INK = '#07080D','#E8EAF4'
SIZE = 1920,1080
DARK = .055              # how bright the lightest part of a background may be, 0 to 1. The small grey text needs this too
KEEP = 30                # themes with a picture

def rgb(h):
    return tuple(int(h[i:i+2],16)/255 for i in (1,3,5))
def hexed(c):
    return '#'+''.join(f'{round(min(1,max(0,v))*255):02X}' for v in c)
def light(c):
    """How bright a colour looks, 0 to 1, as WCAG measures it."""
    r,g,b = (v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in (rgb(c) if isinstance(c,str) else c))
    return .2126*r+.7152*g+.0722*b
def contrast(a,b):
    x,y = sorted((light(a),light(b)),reverse=True)
    return (x+.05)/(y+.05)
def readable(c,least=5.5):
    """The same colour, made lighter until it can be read on the dark page."""
    h,l,s = colorsys.rgb_to_hls(*rgb(c))
    while contrast(c,VOID)<least and l<1:
        l = min(1,l+.02)
        c = hexed(colorsys.hls_to_rgb(h,l,s))
    return c
def tone(hue,second=None,strong=.85):
    """The four colours of the core from one hue in degrees: the light, the depth, the highlight and the second light."""
    make = lambda h,s,l:hexed(colorsys.hls_to_rgb(h%360/360,l,s))
    return [readable(make(hue,strong,.68)),make(hue+12,.6*strong,.28),make(hue,.4*strong,.95),readable(make(hue+140 if second is None else second,strong,.7))]

# What a word means for the colours: hue, second hue, how strong
WORDS = ((r'cyber\w*|neon|synthwave|vapou?rwave|outrun',(325,190,1)),(r'stealth|night ?ops|noir|shadows?|ninja|carbon|monochrome|gr[ae]y',(212,170,.22)),
    (r'ocean|sea|underwater|water|deep blue|blue|sky',(204,170,.85)),(r'ice|icy|snow|arctic|frost|winter|glacier|crystal',(195,220,.6)),
    (r'forest|jungle|nature|moss|green|matrix|hacker|emerald',(140,85,.7)),(r'sunset|sunrise|desert|autumn|fall|copper|orange',(24,330,.85)),
    (r'fire|lava|volcano|inferno|ember|red|blood|crimson',(8,38,.9)),(r'gold|golden|egypt|honey|yellow|steampunk|brass',(43,20,.75)),
    (r'space|galaxy|nebula|cosmos|cosmic|stars?|purple|violet|magic',(272,205,.8)),(r'pink|sakura|cherry blossom|rose|candy',(338,280,.75)),
    (r'rain|storm|thunder|fog|mist',(214,190,.55)),(r'teal|turquoise|aurora|northern lights|mint',(168,280,.8)))
def hues(text):
    for words,found in WORDS:
        if re.search(rf'\b(?:{words})\b',text,re.I):
            return found
    return None

# Words that are left when only the start of a sentence was heard. A theme needs at least one other word.
EMPTY = set('''a an the this that these those it its my your our his her me you i we us to too into onto in on at of off for from with and or but as by so be is are was like look looks looking
    style skin theme themes hud page interface screen background wallpaper picture color colour colors colours maya please now then again thanks thank ok okay uh um er eh hmm oh well just some something
    anything one ones thing new another different other nice cool good better best set change switch turn make put use give show want would could can will go get have mode new'''.split())
def real(name):
    """Whether these words name a theme."""
    return any(w not in EMPTY and (len(w)>1 or not w.isascii()) for w in re.findall(r'\w+',name.lower()))

def slug(name):
    plain = re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-')[:40]
    return (plain or 'theme')+'-'+hashlib.sha256(name.lower().encode()).hexdigest()[:6]

# ---- sounds ----

STANDARD = dict(sfx.CUES)
def loud(parts):
    return max(p[3] for p in parts)
def cues(name):
    """The four sounds that a theme may change: listening, heard, looking and done. The error sound stays."""
    seed = hashlib.sha256(name.lower().encode()).digest()
    root = 523*2**((seed[0]%8)/12)              # C5 to G5: small speakers play it well
    note = lambda n:root*2**(n/12)
    steps = ((0,7,12),(0,5,12),(0,3,10),(12,7,14),(0,12,19),(7,0,12))[seed[1]%6]
    slide = (0,.03,-.03)[seed[2]%3]             # a hint of a bend
    if re.search(r'stealth|noir|ninja|shadow',name,re.I):
        steps,slide,root = (0,-5),0,587
    done = []
    for i,n in enumerate(steps):
        done.append((note(n)*(1-slide),note(n)*(1+slide),.1 if i<len(steps)-1 else .2,.9))
        if i<len(steps)-1:
            done.append((0,0,.012,0))
    return dict(done=tuple(done),wake=((note(0),note(2),.075,.9),(note(7),note(7),.105,1)),ack=((note(5),note(3),.07,.7),),
        scan=((note(-3),note(7),.11,.5),(note(7),note(-1),.11,.4)))

def dress_sounds(name):
    """'' is the standard."""
    sfx.CUES.clear()
    sfx.CUES.update(STANDARD,**(cues(name) if name else {}),alarm=STANDARD['done'])
    sfx._made.clear()

# ---- one theme ----

def make(name):
    """A new theme, without a picture yet."""
    name = ' '.join(name.split())[:60]
    found = hues(name)
    row = dict(name=name,id=slug(name),known=bool(found))
    row['tone'] = tone(*(found or (int(hashlib.sha256(name.lower().encode()).hexdigest()[:4],16)%360,)))
    return row
def picture(row):
    return FOLDER/(row['id']+'.jpg')
def file(row):
    return FOLDER/(row['id']+'.json')
def load(name):
    """The theme with this name: the one that was made before, or a new one."""
    try:
        row = json.loads((FOLDER/(slug(' '.join(name.split())[:60])+'.json')).read_text(encoding='utf-8'))
        if len(row['tone'])==4 and all(re.fullmatch(r'#[0-9A-Fa-f]{6}',c) for c in row['tone']):
            return row
    except (OSError,ValueError,KeyError,TypeError):
        pass
    return make(name)
def save(row):
    FOLDER.mkdir(parents=True,exist_ok=True)
    file(row).write_text(json.dumps(row,ensure_ascii=False),encoding='utf-8')

def chosen():
    """dict(now, before): names, '' is the standard."""
    try:
        data = json.loads(CURRENT.read_text(encoding='utf-8'))
        return {k:n if real(n := str(data.get(k) or '')) else '' for k in ('now','before')}         # an empty name of before 25 December counts as the standard
    except (OSError,ValueError,AttributeError):
        return dict(now='',before='')
def choose(name):
    old = chosen()
    if name.lower()!=old['now'].lower():
        FOLDER.mkdir(parents=True,exist_ok=True)
        CURRENT.write_text(json.dumps(dict(now=name,before=old['now']),ensure_ascii=False),encoding='utf-8')

def for_page(row):
    """What the page needs. None is the standard."""
    if not row:
        return dict(name='')
    try:
        wall = 'data:image/jpeg;base64,'+base64.b64encode(picture(row).read_bytes()).decode()
    except OSError:
        wall = ''
    return dict(name=row['name'],tone=row['tone'],wall=wall)

# ---- the picture ----

def prompt(name):
    return (f'{name}. Wide atmospheric background scenery at night for a desktop, moody, rich colours, clearly visible shapes, soft haze, '
            'large calm empty area in the middle, cinematic, highly detailed. No people, no text, no letters, no logo, no frame.')

def wallpaper(source,row):
    """Cuts the picture to the page, makes it dark enough for text, and takes the colours from it when the name did not say them."""
    import numpy as np
    from PIL import Image,ImageOps
    with Image.open(source) as im:
        im = ImageOps.fit(im.convert('RGB'),SIZE,Image.Resampling.LANCZOS)
    px = np.asarray(im).astype(np.float32)/255
    if not row.get('known'):
        hue = main_hue(px)
        if hue is not None:
            row['tone'] = tone(hue)
    straight = np.where(px<=.04045,px/12.92,((px+.055)/1.055)**2.4)
    # The lightest places, a little blurred: one bright pixel does not matter, a bright patch does
    grey = straight@np.array([.2126,.7152,.0722],dtype=np.float32)
    patch = grey[:1080,:1920].reshape(108,10,192,10).mean(axis=(1,3))
    straight *= exposure(grey,patch)[...,None]
    px = np.where(straight<=.0031308,straight*12.92,1.055*np.maximum(straight,1e-9)**(1/2.4)-.055)
    FOLDER.mkdir(parents=True,exist_ok=True)
    part = picture(row).with_suffix('.part')
    Image.fromarray((px.clip(0,1)*255).round().astype(np.uint8)).save(part,'JPEG',quality=84)
    part.replace(picture(row))
    save(row)
    for old in sorted(FOLDER.glob('*.jpg'),key=lambda p:p.stat().st_mtime,reverse=True)[KEEP:]:
        old.unlink(missing_ok=True)
        old.with_suffix('.json').unlink(missing_ok=True)

def exposure(grey,patch):
    """What every pixel is multiplied by. A painting that came out almost black is made visible, a light one is made dark, and no patch gets lighter than DARK."""
    import numpy as np
    usual = max(float(np.percentile(patch,85)),1e-5)
    strength = min(.9/usual,14/DARK)                      # not more than 14 times lighter, or the noise shows
    out = DARK*(1-np.exp(-strength*grey))
    # Lamps and stars are too small to be in the way of text, so they may shine
    for spark in (.5,.25,.12,.06,.03,0):
        lit = out+spark*np.maximum(grey-4*usual,0)
        if lit.reshape(108,10,192,10).mean(axis=(1,3)).max()<=DARK:
            break
    return lit/np.maximum(grey,1e-6)

def main_hue(px):
    """The hue that most of the colourful places share, in degrees, or None for a grey picture."""
    small = px[::12,::12].reshape(-1,3)
    high,low = small.max(axis=1),small.min(axis=1)
    x = y = total = 0.
    for (r,g,b),h,l in zip(small.tolist(),high.tolist(),low.tolist()):
        if h-l>.12:
            a = colorsys.rgb_to_hsv(r,g,b)[0]*2*math.pi
            x,y,total = x+math.cos(a)*(h-l),y+math.sin(a)*(h-l),total+(h-l)
    return math.degrees(math.atan2(y,x))%360 if total>.02*len(small) else None
