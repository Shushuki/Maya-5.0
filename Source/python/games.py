"""Know which game is running and for how long. Reads process names only, never the game itself."""
import re
import time
from difflib import SequenceMatcher
import psutil
import activity
from config import env

# process name -> (name, Steam number or address, words that mean it)
KNOWN = {
    'eurotrucks2.exe':('Euro Truck Simulator 2','steam://rungameid/227300',r'euro ?trucks?(?: sim(?:ulator)?)?(?: (?:2|two|to|too))?|e\.?t\.?s\.? ?(?:2|two)?'),
    'amtrucks.exe':('American Truck Simulator','steam://rungameid/270880',r'american trucks?(?: sim(?:ulator)?)?|a\.?t\.?s\.?'),
    'wow.exe':('World of Warcraft','battlenet://WoW',r'world of warcraft|wow|war ?craft'),
    'wowclassic.exe':('World of Warcraft Classic',None,None),
    'lfs.exe':('Live for Speed','C:/LFS/LFS.exe',r'live for speed|l\.?f\.?s\.?'),
    'acs.exe':('Assetto Corsa',None,None),
    'beamng.drive.x64.exe':('BeamNG.drive',None,None)}

def table():
    """The list above plus GAMES=game.exe:Name;other.exe:Name from .env."""
    extra = {}
    for part in env('GAMES','').split(';'):
        exe,_,name = part.partition(':')
        if re.fullmatch(r'[\w .-]{1,60}\.exe',exe.strip(),re.I) and name.strip():
            extra[exe.strip().lower()] = (name.strip()[:60],None,None)
    return {**KNOWN,**extra}

def running():
    """(name, start time) of the game that started last, or None."""
    names,found = table(),[]
    for p in psutil.process_iter(['name','create_time']):
        info = dict(p.info)
        hit = names.get((info.get('name') or '').lower())
        if hit:
            found.append((info.get('create_time') or time.time(),hit[0]))
    return (max(found)[1],max(found)[0]) if found else None

# What speech recognition makes of the spelled-out names. There is no ATS 2, so that one means ETS 2.
SOUNDS = {'Euro Truck Simulator 2':('ets','ets2','ets02','ats2','etsy2','eats2','its2','eds2','es2','ects2','ets2game','etes2','eetees2','8s2','etf2','hts2','eets2','edits2','ts2','ets22','etstwo','eurotruck','eurotrucks'),
          'American Truck Simulator':('ats','aets','atis','atf','americantruck','americantrucks'),
          'World of Warcraft':('wow','warcraft','wowgame'),
          'Live for Speed':('lfs','elfs','lfas','alfs','liveforspeed','lifeforspeed')}

def spoken(text):
    """The game somebody means by "ETS two" or "world of warcraft", if it can be started from here."""
    text = re.sub(r'^(?:the )?(?:game )?|(?: game| now| for me)$','',text.strip().lower())
    exact = next((name for name,_,words in KNOWN.values() if words and re.fullmatch(words,text)),None)
    if exact:
        return exact
    text = re.sub(r'\b(?:two|too|to)\b','2',re.sub(r'\beight\b','8',text))
    plain = re.sub(r'[^a-z0-9]','',text)
    for name,sounds in SOUNDS.items():
        if plain in sounds:
            return name
    if len(plain)<8:
        return None
    score = {name:SequenceMatcher(None,plain,re.sub(r'[^a-z0-9]','',name.lower())).ratio() for name in SOUNDS}
    best = max(score,key=score.get)
    return best if score[best]>=.72 else None

def target(name):
    return next(where for n,where,_ in KNOWN.values() if n==name)

def save(name,start,end):
    if end-start<60:
        return
    activity.query('CREATE TABLE IF NOT EXISTS played(name TEXT, start REAL, end REAL)')
    # The same run may be saved again later with a new end.
    activity.query('DELETE FROM played WHERE name=? AND abs(start-?)<5',name,start)
    activity.query('INSERT INTO played VALUES (?,?,?)',name,start,end)
    activity.query('DELETE FROM played WHERE end<?',time.time()-60*86400)

def total(name,since):
    activity.query('CREATE TABLE IF NOT EXISTS played(name TEXT, start REAL, end REAL)')
    rows = activity.query('SELECT start,end FROM played WHERE end>?'+(' AND name=?' if name else ''),since,*([name] if name else []))
    return sum(end-max(start,since) for start,end in rows)

def length(seconds):
    minutes = round(seconds/60)
    hours,rest = divmod(minutes,60)
    parts = ([f"{hours} hour{'s' if hours!=1 else ''}"] if hours else [])+([f"{rest} minute{'s' if rest!=1 else ''}"] if rest or not hours else [])
    return ' and '.join(parts)

def midnight():
    now = time.localtime()
    return time.mktime((now.tm_year,now.tm_mon,now.tm_mday,0,0,0,0,0,-1))
