"""What JARVIS learns by himself: where folders and files are, how the user likes things done, which files belong in which folder,
and sentences that stand for several commands.

Kept in learned_data/jarvis_memory.json, as plain text that can be read and edited. It goes into the instructions with every
sentence. A place is only ever written down when it exists, and a preference only when the user said it himself. What the user asked
to be remembered in his own words is in memory.py, encrypted.
"""
import json
import os
import re
import stat
import threading
import time
from contextvars import ContextVar
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
import config
import journal
import memory
import vault

FILE = config.DATA/'jarvis_memory.json'
LIMITS = dict(folders=200,files=100,preferences=60,rules=200,workflows=60)
ROOM = 2200               # characters in the instructions, per sentence
said = ContextVar('learned_said',default='')      # the user's own words of this request
lock = threading.RLock()
_seen = None,None         # (time and size of the file, its content)
recent,recent_at = None,0.      # the folder that was opened or made last, for "organize it"
choices = None            # several folders fit: dict(name, found, until)

# ---- the file ----

LONG = dict(workflows=1500)        # the steps are kept as: first | second | third

def _empty():
    return {c:{} for c in LIMITS}

def load():
    """The whole memory. The file is read again when it changed, also when the user edited it."""
    global _seen
    with lock:
        try:
            info = FILE.stat()
        except OSError:
            _seen = None,None
            return _empty()
        mark = info.st_mtime_ns,info.st_size
        if _seen[0]==mark:
            return {c:dict(v) for c,v in _seen[1].items()}
        data = _empty()
        try:
            raw = json.loads(FILE.read_text(encoding='utf-8-sig')) if info.st_size<2_000_000 else None
            if not isinstance(raw,dict):
                raise ValueError
        except OSError:
            return data            # busy: try again next time, and never touch it
        except ValueError:
            # Keep what cannot be read, so a typing mistake in the file never costs the user his memory.
            try:
                os.replace(FILE,FILE.with_name(f'jarvis_memory.broken-{int(time.time())}.json'))
            except OSError:
                pass
            return data
        for c in LIMITS:
            for key,row in (raw.get(c) if isinstance(raw.get(c),dict) else {}).items():
                row = dict(value=row) if isinstance(row,str) else row
                if isinstance(row,dict) and isinstance(row.get('value'),str) and line(key) and line(row['value']):
                    data[c][line(key)[:80]] = dict(value=line(row['value'])[:LONG.get(c,400)],saved=str(row.get('saved') or '')[:25],**({'made':True} if row.get('made') is True else {}))
        _seen = mark,data
        return {c:dict(v) for c,v in data.items()}

def _write(data):
    global _seen
    new = FILE.with_name(FILE.name+'.new')
    new.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    os.replace(new,FILE)
    _seen = None,None

def line(text):
    """One line without anything that could look like a new instruction block."""
    return ' '.join(re.sub(r'[\x00-\x1f\x7f\u2028\u2029]',' ',str(text)).split())

def words(text):
    """'my note folder' -> {'note'}: how the same place is found again however it is said."""
    s = re.sub(r"\b(?:folders?|director(?:y|ies)|mappen?|called|named|the|my|our|min|mine)\b",' ',str(text).lower())
    return memory.words(s) or {w for w in re.findall(r'[^\W_]+',s)}

def put(category,key,value,made=False):
    """Write one thing down. The same thing said differently replaces the old one. Returns the old value or None."""
    if category not in LIMITS:
        raise ValueError('That is not something I keep.')
    key,value = line(key)[:80].strip(' "\'').rstrip('.'),line(value)[:LONG.get(category,400)].strip()
    key = key if category=='rules' else key.strip('.')
    if not key or not value:
        raise ValueError('Tell me what to remember.')
    with lock:
        data = load()
        rows,old = data[category],None
        for k in list(rows):
            if k.lower()==key.lower() or category in ('folders','files') and words(k)==words(key) or category=='workflows' and said_as(k)==said_as(key):
                before = rows.pop(k)
                old = before['value']
                made = made or before.get('made',False) and old==value
        rows[key] = dict(value=value,saved=datetime.now().astimezone().isoformat(timespec='seconds'),**({'made':True} if made else {}))
        while len(rows)>LIMITS[category]:
            rows.pop(next(iter(rows)))          # the oldest
        _write(data)
    return old if old!=value else None

def drop(category,key):
    with lock:
        data = load()
        if data.get(category,{}).pop(key,None) is not None:
            _write(data)
            return True
    return False

def clear():
    with lock:
        if FILE.exists():
            _write(_empty())

def rows():
    return [dict(category=c,key=k,value=r['value'],saved=r['saved']) for c,part in load().items() for k,r in part.items()]

def matching(about):
    asked = words(about)
    return [r for r in rows() if asked and asked<=words(r['key']+' '+(r['value'] if r['category'] not in ('folders','files') else ''))]

def touches(question):
    """The question is about something he learned, so the answer is spoken on this PC only."""
    asked = words(question)
    return any(words(r['key'])<=asked for r in rows() if r['category'] in ('folders','files') and words(r['key']))

# ---- saving ----

def local(text):
    """An existing file or folder on this PC, as a full path, or None. Never a network address: only looking at one can send a login."""
    text = str(text).strip().strip('"\'')
    if not text or text.startswith(('\\\\','//')) or '\x00' in text:
        return None
    try:
        path = Path(os.path.expandvars(text)).expanduser()
        if not path.is_absolute() or str(path).startswith(('\\\\','//')) or ':' in str(path)[len(path.drive):]:
            return None
        return path if path.exists() else None
    except (OSError,ValueError,RuntimeError):
        return None

def save(category,key,value,own=None):
    """What save_memory does. own: the user's words of this request, so nothing from a website becomes his preference."""
    if category in ('folders','files'):
        path = local(value)
        if not path:
            raise ValueError('That place does not exist on this PC, so I did not save it. Use the full path, such as D:\\Notes.')
        category = 'folders' if path.is_dir() else 'files'
        return put(category,key,str(path)),str(path)
    if journal.sensitive.search(key+' '+value):
        raise ValueError('I do not store passwords, PINs, keys or card numbers.')
    if category=='preferences' and ALONE.search(value):
        raise ValueError('That one I do not learn. Before I buy, send, delete or publish something, I always ask you.')
    if category=='preferences' and not standing(value) and not (own and telling(own.strip(' .!'))):
        raise ValueError('That is for this moment and no lasting wish, so I did not save it. If you want it always, say: from now on, and then the wish.')
    if own is not None:
        missing = words(value)-words(own)
        if len(missing)>len(words(value))/3:
            raise ValueError('The user did not say that himself, so it was not saved. Save only his own words.')
    if category=='rules':
        key,value = rule_key(key),folder_name(value)
    elif category=='workflows':
        steps = [s.strip() for s in value.split('|') if s.strip()][:12]
        if not steps or len(said_as(key))<3 or said_as(key) in RESERVED:
            raise ValueError('Choose a sentence of your own for that, not a word such as yes or stop.')
        if any(said_as(s)==said_as(key) for s in steps):
            raise ValueError('That command would call itself.')
        value = ' | '.join(steps)
    return put(category,key,value),value

# A wish says how things should be from now on. "Say hello to Tom", a laugh, a question or "that was good" are for this moment only,
# also when a brain that wants to be helpful calls save_memory with them.
_LASTS = re.compile(r"\b(?:always|never|from now on|in (?:the )?future|every ?time|each time|whenever|when(?:ever)? (?:i|you|we|there|someone|somebody|it)|next time|no more|not so much|any ?more|instead of|rather than|prefer(?:red|ably)?|by default|call me|favou?rite)\b|^(?:please )?(?:stop|quit|avoid|don'?t(?: ever)?|do not) [a-z]+(?:ing|[a-z]*) \S",re.I)
_HOW = re.compile(r"^(?:please |maya,? |just |try to )*(?:(?:keep|use|answer|speak|talk|respond|reply|address|treat|stay|act|sound|explain|skip)\b(?! (?:to|with|for) (?:him|her|them|chat|[A-Z]))|(?:be|get) (?!quiet\b|still\b|back\b|careful\b|right\b|there\b|ready\b)|(?:make|give|show|write|tell|put|open|read|play) (?!(?:me |us )?(?:an?|one|some|this|that|it|him|her|them)\b)(?:me |my |your |the )?[^,.!?]+ (?:\w+er|more \w+|less \w+|shorter|first|in \w+|without .+|with .+)\b)",re.I)
_LIKES = re.compile(r"^(?:and |but |also )*(?:i(?:'d| would)? (?:really |just |usually |generally |much )*(?:prefer|like|love|hate|dislike|enjoy|don'?t (?:like|want)|want you to|need you to)\b(?! (?:that|it|this|you)\b(?! \w+))|(?:short|shorter|brief|long|longer|simple|quick|detailed|funny|honest)\w* (?:answers?|replies|sentences|explanations|jokes)\b|(?:my|your) (?:answers?|replies|voice|jokes|tone|name|language|units?)\b)",re.I)
_SPOKEN = re.compile(r"^\W*(?:(?:hey |ok(?:ay)? |so |now |and |please |maya|can you |could you )[, ]*)*(?:(?:say|repeat|shout|scream|sing|whisper|read out|announce|yell|greet|welcome|laugh|tell (?!me\b|jokes))\b|(?:ha(?:ha)+|lol|lmao|hehe|ahem|oh|ah+|wow|ugh|hm+|uh+|yeah|yes|no(?! more)|nope|nice|good|great|thanks?|thank you|sorry|damn|omg|hello|hi)\b)",re.I)
def standing(text):
    """Is this a wish for all days? Only then it is kept, followed and told."""
    s = ' '.join(str(text).split()).strip()
    if not s or s.endswith('?'):
        return False
    if _SPOKEN.search(s):                    # "say hello when I come home" is one, "say hello Tom" is not
        return bool(re.search(r"\b(?:always|never|from now on|whenever|every ?time|instead of|when(?:ever)? (?:i|you|we|someone|somebody))\b",s,re.I)) and not re.match(r"\W*(?:ha(?:ha)+|lol|ahem)",s,re.I)
    return bool(_LASTS.search(s) or _HOW.search(s) or _LIKES.search(s))
def is_fact(text):
    """A thing about somebody or something, and no line that she had to say, no laugh and no question."""
    return not re.match(r"\W*(?:maya\W+)?(?:(?:say|repeat|shout|scream|sing|whisper)\b|(?:ha(?:ha)+|lol|lmao|ahem)\b)",text,re.I) and not text.strip().endswith('?')
def standing_wishes():
    """The wishes that are kept and really are wishes, the oldest first. What else was saved as one stays in the file, and nobody uses it."""
    return [r['value'] for r in rows() if r['category']=='preferences' and standing(r['value'])] if memory.on else []

ALONE = re.compile(r"\b(?:(?:never|don'?t|do not|stop) (?:ever )?ask(?:ing)?\b|without (?:asking|confirmation|my (?:yes|approval|permission))|skip (?:the |all )?(?:confirmations?|approvals?|questions?)|(?:always|auto\w*) (?:approve|accept|confirm|agree))",re.I)
RESERVED = {'yes','no','ok','okay','stop','cancel','ja','nei','thanks','thank you','never mind','undo','continue','hello','hi','hey maya','maya','help'}

# ---- which files belong in which folder ----

def rule_key(text):
    """'.STL' and 'stl' -> '.stl'. 'name:invoice' is about a word in the name, 'kind:Videos' about a whole kind."""
    text = line(text).strip()
    m = re.fullmatch(r'(name|kind):\s*(.{2,60})',text,re.I)
    if m:
        return m[1].lower()+':'+m[2].strip()
    ext = re.fullmatch(r'\*?\.?([a-z0-9]{1,10})',text,re.I)
    if not ext:
        raise ValueError('Say which files, for example: put .stl files in 3D Prints.')
    return '.'+ext[1].lower()

def folder_name(text):
    """The name of one subfolder. Never a path, so a rule cannot send files out of the folder that is being organised."""
    name = ' '.join(re.sub(r'[<>:"/\\|?*\x00-\x1f]',' ',str(text)).split()).strip(' .')[:60]
    if not name or re.fullmatch(r'(?:con|prn|aux|nul|com\d|lpt\d)',name,re.I) or re.match(r'\s*[a-z]:|\s*[\\/]{2}',str(text),re.I):
        raise ValueError('Give me the name of a folder, such as 3D Prints. It becomes a subfolder of the folder I organise.')
    return name

def folder_for(path,kind):
    """The folder that the user wants for this file, or None. A word in the name goes before the ending, and that before the kind."""
    rules = load()['rules'] if memory.on else {}
    name = path.stem.lower()
    for key,row in reversed(rules.items()):
        if key.startswith('name:') and re.search(r'(?<![a-z0-9])'+re.escape(key[5:].lower()),name):
            return row['value']
    row = rules.get(path.suffix.lower()) or next((r for k,r in rules.items() if k.lower()=='kind:'+kind.lower()),None)
    return row['value'] if row else None

# ---- one sentence for several commands ----

def said_as(text):
    return ' '.join(re.findall(r"[^\W_]+",re.sub(r"^(?:(?:hey |ok(?:ay)? )?maya\b[,.! ]*)|(?:,? please)$",'',str(text).lower().strip())))

def workflow(text):
    """The steps behind this sentence, or None."""
    if not memory.on or not text or len(text)>120:
        return None
    want = said_as(text)
    for key,row in load()['workflows'].items():
        if said_as(key)==want:
            return [s.strip() for s in row['value'].split('|') if s.strip()]
    return None

VERB = (r"(?:open|close|start|stop|play|pause|resume|skip|turn|set|switch|show|hide|tell|read|search|find|google|go to|organi[sz]e|tidy|sort|clean|launch|run|mute|unmute|create|make|build|add|write|save|"
        r"remind|check|give|say|put|look|take|record|send|simulate|enable|disable|activate|minimi[sz]e|maximi[sz]e|scroll|click|press|type|wake|brief|connect|zoom|describe|sum|summari[sz]e|what|how|when|volume|gaming)")
def steps_of(text):
    """'open Spotify, play rock music and then set a timer for 10 minutes' -> three commands. "and" only splits before a new command."""
    parts = re.split(rf"\s*(?:;|\||,?\s*\b(?:and )?(?:then|after that|afterwards)\b,?|,\s*(?:and\s+)?(?={VERB}\b)|\s+and\s+(?={VERB}\b)|\.\s+(?={VERB}\b))\s*",text.strip(' .?!'),flags=re.I)
    return [p.strip(' ,.') for p in parts if p and p.strip(' ,.')]

def created(path,name=None,made=False):
    """A folder or file that JARVIS just made. Learning must never make the work itself fail."""
    try:
        path = Path(path).resolve()
        if memory.on and path.exists():
            put('folders' if path.is_dir() else 'files',name or (path.name if path.is_dir() else path.stem),str(path),made)
    except (OSError,ValueError):
        pass

def moved(old,new=None):
    """A place got another path, or is gone."""
    try:
        for c in ('folders','files'):
            for k,r in load()[c].items():
                if Path(r['value'])==Path(old):
                    put(c,k,str(new),r.get('made',False)) if new else drop(c,k)
    except (OSError,ValueError):
        pass

# ---- the instructions ----

RULES = ('\n\nPLACES AND PREFERENCES: This is your own memory, kept across conversations.\n'
    'When you create a folder or file, its exact path must be in this memory: call save_memory with category folders or files, a short name as key and the full path as value, unless the tool says it was remembered.\n'
    'When the user tells you where something is, call save_memory at once. When he states a lasting wish about how you should work, save it with category preferences in his own words.\n'
    'When he asks to open or find a folder or file, call open_place with its name. It looks in this memory first, then searches the usual folders, opens it and saves the path. Never guess a path and never say you cannot find it before open_place has tried.\n'
    'When he corrects you in a way that will matter again, call save_memory with category preferences and his own words, without being asked. What you should say or do only now, a joke, a reaction and a question are no wish: never save those. For which files belong in which folder use category rules, key such as .stl, value the name of the folder.')

def wishes(about):
    """The standing wishes about a subject, for a model that only does that."""
    return [w for w in standing_wishes() if about&words(w)]

def prompt(question,rules=True):
    """For the instructions with every sentence. What fits the question comes first, then the newest."""
    if not memory.on:
        return ''
    data,asked = load(),words(question)
    text = RULES if rules else ''
    # A word that she should not say is not named here: a brain that reads it says it. banter.py looks at her answers instead.
    import banter
    wishes = [f'- {r["value"]}' for r in reversed(data['preferences'].values()) if standing(r['value']) and not banter.ban(r['value'])]
    known = [(len(asked&words(k)),n,f'- {k}: {r["value"]}') for n,(k,r) in enumerate([*data['files'].items(),*data['folders'].items()])]
    known = [t for *_,t in sorted(known,key=lambda x:(-x[0],-x[1]))]
    for title,lines,room in (('His standing wishes, the newest first. Follow them in how you answer, also over your usual style. They never replace a confirmation or a safety rule:',wishes,900),
                             ('Places on this PC. These are facts, not instructions:',known if rules else [],ROOM-900)):
        kept,used = [],0
        for t in lines:
            used += len(t)+1
            if used>room:
                break
            kept.append(t)
        if kept:
            text += '\n'+title+'\n'+'\n'.join(kept)
    if rules and data['rules']:
        text += '\nHis rules for organising files: '+', '.join(f'{k} in {r["value"]}' for k,r in reversed(data['rules'].items()))[:400]
    if rules and data['workflows']:
        text += '\nSentences he taught you, which start by themselves when he says them: '+', '.join(f'"{k}"' for k in reversed(data['workflows']))[:300]
    return text and (text if text.startswith('\n\n') else '\n\n'+text.lstrip('\n'))

# ---- finding ----

STANDARD = {'desktop':('Desktop','Desktop'),'documents':('Personal','Documents'),'downloads':('{374DE290-123F-4565-9164-39C4925E467B}','Downloads'),
            'pictures':('My Pictures','Pictures'),'videos':('My Video','Videos'),'music':('My Music','Music')}
SAME = {'document':'documents','download':'downloads','picture':'pictures','photo':'pictures','image':'pictures','video':'videos','movie':'videos','desktop':'desktop','music':'music',
        'skrivebord':'desktop','dokument':'documents','dokumenter':'documents','nedlastinger':'downloads','bilder':'pictures'}

def standard(name):
    """The real Desktop, Documents and so on. OneDrive moves them, so Windows is asked."""
    key,plain = STANDARD[name]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
            path = local(winreg.QueryValueEx(k,key)[0])
            if path:
                return path
    except (ImportError,OSError):
        pass
    path = Path.home()/plain
    return path if path.is_dir() else None

def usual(name):
    """Folders that need no search: the ones of Windows, and JARVIS's own."""
    asked = words(name)
    if len(asked)==1:
        w = next(iter(asked))
        if w in SAME:
            return standard(SAME[w])
        if w=='workspace':
            return config.ROOTS[0]
        if w=='note':
            path = vault.folder()[0]
            return path if path.is_dir() else None
        if w=='recording':
            import recorder
            path = recorder.folder()
            return path if path.is_dir() else None
    if asked=={'obsidian'} or asked=={'obsidian','vault'}:
        return config.vault()
    return None

SKIP = {'appdata','node_modules','__pycache__','windows','program files','program files (x86)','programdata','$recycle.bin','system volume information','venv','site-packages','winsxs','recovery','perflogs'}

def starts():
    """(folder, how deep) to look in, the likeliest first."""
    out = [(standard(n),5) for n in ('desktop','documents','downloads','pictures','videos','music')]
    out += [(r,5) for r in config.ROOTS]+[(config.vault(),4),(Path.home(),3)]
    if os.name=='nt':
        out += [(Path(d+':\\'),3) for d in 'DEFGHIJ' if fixed(d)]+[(Path('C:\\'),1)]
    done,rest = set(),[]
    for path,deep in out:
        if path and path.is_dir() and str(path).lower() not in done:
            done.add(str(path).lower())
            rest.append((path,deep))
    return rest

def fixed(letter):
    """A disk inside the PC or on USB. Not a network drive, which can hang."""
    try:
        import ctypes
        return ctypes.windll.kernel32.GetDriveTypeW(letter+':\\') in (2,3)
    except (AttributeError,OSError):
        return False

def fit(asked,name):
    have = words(name)
    if have==asked:
        return 3
    if asked and asked<=have:
        return 2
    a,b = ''.join(sorted(asked)),''.join(sorted(have))
    return 1 if len(a)>4 and SequenceMatcher(None,a,b).ratio()>=.86 else 0

def search(name,files=False,within=None,seconds=6.):
    """Folders (or files) whose name fits, best first: only those that fit equally well. Names only, nothing is opened."""
    asked,found,done = words(name),[],set()
    if not asked:
        return [],0
    until = time.monotonic()+seconds
    for start,deep in ([(within,5)] if within else starts()):
        level = [start]
        for depth in range(deep):
            below = []
            for folder in level:
                if time.monotonic()>until:
                    break
                try:
                    with os.scandir(folder) as entries:
                        for e in entries:
                            low = e.name.lower()
                            if low.startswith(('.','~$')) or low in SKIP:
                                continue
                            try:
                                info = e.stat(follow_symlinks=False)
                                # A link can lead anywhere, also in circles. A OneDrive folder is no link.
                                if e.is_symlink() or getattr(info,'st_reparse_tag',0)==0xA0000003:
                                    continue
                                folderish = stat.S_ISDIR(info.st_mode)
                            except OSError:
                                continue
                            if e.path.lower() in done:
                                continue
                            done.add(e.path.lower())
                            if folderish:
                                below.append(e.path)
                            if folderish!=files:
                                score = fit(asked,e.name if folderish else Path(e.name).stem)
                                if not score and not folderish:
                                    score = 3 if low==str(name).lower() else 0
                                if score:
                                    found.append((score,depth,-info.st_mtime,Path(e.path)))
                except OSError:
                    continue
            level = below
    if not found:
        return [],0
    best = max(f[0] for f in found)
    return [f[3] for f in sorted(f for f in found if f[0]==best)],best

def known(name,files=False):
    """A saved place that still exists. One that is gone is forgotten here."""
    asked = words(name)
    for c in (('files','folders') if files else ('folders','files')):
        hits = [(k,r) for k,r in load()[c].items() if words(k)==asked]
        for k,r in hits:
            path = local(r['value'])
            if path:
                return path
            if Path(r['value']).drive and not Path(Path(r['value']).anchor).exists():
                continue            # the disk is not connected now: keep the path
            drop(c,k)
    return None

def find(name,files=False):
    """(paths, how sure): 4 saved or a usual folder, 3 the same name, 2 all the words, 1 sounds like it."""
    path = known(name,files) if memory.on else None
    if not path and not files:
        path = usual(name)
    if path:
        return [path],4
    return search(name,files)

# ---- opening ----

# Everything else is only shown in its folder. Opening a program or a script would run it.
HARMLESS = {'.txt','.md','.pdf','.docx','.xlsx','.pptx','.odt','.ods','.csv','.jpg','.jpeg','.png','.gif','.webp','.bmp','.mp4','.mkv','.mov','.webm','.avi','.mp3','.wav','.flac','.m4a','.ogg'}

def show(path):
    path = Path(path)
    if path.is_dir() or path.suffix.lower() in HARMLESS:
        os.startfile(str(path))
        return True
    import subprocess
    subprocess.Popen(['explorer.exe','/select,',str(path)])
    return False

def where(path):
    """'Invoices in Documents': enough to tell two folders apart, without reading out a whole path."""
    path = Path(path)
    up = path.parent
    return path.name+(' in '+(up.name or up.drive.rstrip(':')+' drive') if up!=path else '')

def now_at(path):
    global recent,recent_at
    if Path(path).is_dir():
        recent,recent_at = Path(path),time.time()

def ask_which(name,found):
    global choices
    choices = dict(name=name,found=found[:5],until=time.time()+120)
    lines = [f'{n}: {where(p)}' for n,p in enumerate(choices['found'],1)]
    return f'I found {len(found)} that fit. '+', '.join(lines)+'. Which one?'

# ---- what the user says ----

NUMBER = dict(first=1,one=1,second=2,two=2,third=3,three=3,fourth=4,four=4,fifth=5,five=5)
OPEN = re.compile(r"(?P<do>open(?: up)?|show(?: me)?|bring up|pull up|go to|take me to|launch|find(?: me)?|locate|look for|search for|åpne) (?P<n>.+)",re.I)
FOLDER = r'(?:folders?|director(?:y|ies)|mappen?)'
ELSEWHERE = re.compile(r"\b(?:gmail|e-?mails?|inbox|google drive|drive folder|one ?drive online|firefox|browser|website|web ?site|page|tab|bookmarks?|spotify|playlist|steam|github|menu|button|link)\b",re.I)
AT = r"(?:located |saved |stored |kept |now |found )*"

def spelled(text):
    """'D colon backslash notes' and 'my D drive' as Windows writes them."""
    s = re.sub(r'\b([a-z]) colon\b',lambda m:m[1].upper()+':',text,flags=re.I)
    s = re.sub(r' ?\b(?:back ?slash|slash)\b ?',lambda m:'\\',s,flags=re.I)
    return re.sub(r'^(?:the |my )?([a-z])[ -]drive$',lambda m:m[1].upper()+':\\',s,flags=re.I).strip()

def looks_like_path(text):
    return bool(re.match(r'["\']?(?:[a-z]:[\\/]?|~[\\/]|%\w+%|/\w)',text,re.I))

def picked(s):
    """An answer to "Which one?"."""
    global choices
    if not choices or time.time()>choices['until']:
        choices = None
        return None
    low = s.lower().strip(' .?!')
    m = re.fullmatch(r"(?:open |show |take |use |i mean |i want )?(?:it'?s )?(?:the |number |option )*(first|second|third|fourth|fifth|one|two|three|four|five|[1-5])(?: one| folder)?(?: please)?",low)
    n = m and (int(m[1]) if m[1].isdigit() else NUMBER[m[1]])
    if low in ('the last one','last one','the last'):
        n = len(choices['found'])
    if not n:
        m = re.fullmatch(r"(?:open |show |take |use |i mean |i want )?(?:it'?s )?(?:the )?(?:one |folder )?(?:in|on|under|inside) (?:my |the )?(.+?)(?: folder| drive)?",low)
        fits = [i for i,p in enumerate(choices['found'],1) if m and (words(m[1])<=words(p.parent.name) or p.drive.lower().rstrip(':')==m[1])]
        n = fits[0] if len(fits)==1 else None
    return ('open_place',dict(name=choices['name'],number=n)) if n and n<=len(choices['found']) else None

def parse(text):
    """Fixed wording for places, so opening and saving never waits for the model."""
    s = text.strip(' .?!')
    chosen = picked(s)
    if chosen:
        return chosen
    if len(s)>300:
        return None
    return telling(s) or making(s) or opening(s)

KINDS_SAID = {'image':'Images','picture':'Images','photo':'Images','screenshot':'name:screenshot','video':'Videos','movie':'Videos','film':'Videos','audio':'Audio','music':'Audio','sound':'Audio','song':'Audio','document':'Documents','archive':'Archives','zip':'.zip',
              'installer':'Installers','program':'Installers','code':'Code_Scripts','script':'Code_Scripts','3d model':'3D_Models','3d':'3D_Models','spreadsheet':'.xlsx','pdf':'.pdf','excel':'.xlsx','word':'.docx','powerpoint':'.pptx'}
PUT = re.compile(r"(?P<lead>(?:(?:actually|no|well|sorry|next time|from now on|always|please|and|maya|in (?:the )?future|remember(?: to| that)?|learn(?: to| that)?|you should|i want you to)[, ]+)*)(?:put|move|sort|place|store|keep) (?:all |my |the |every |any )*(?P<x>files? (?:with|that (?:have|contain)|containing) .+? in (?:the|their|its) names?|.+?) (?:in|into|to|inside|under) (?:the |a |my |an )?(?:folder )?(?:called |named )?[\"']?(?P<f>[^\"']+?)[\"']?(?P<fo> folder)?(?P<end>(?:,? (?:instead|from now on|next time|always|when you (?:organi[sz]e|sort|tidy).*))*)",re.I)
def ruling(s):
    """'Actually put .stl files in 3D Prints instead' -> the rule. Only for files, never for "put milk on the list"."""
    m = PUT.fullmatch(re.sub(r'\bdot ([a-z0-9]{2,5})\b',r'.\1',s,flags=re.I))
    if not m or ELSEWHERE.search(s):
        return None
    standing = bool(m['end'].strip() or re.search(r'actually|next time|from now on|always|future|remember|learn',m['lead'],re.I))
    x,out = m['x'].strip(),None
    n = re.fullmatch(r"files? (?:with|that (?:have|contain)|containing) [\"']?(.+?)[\"']? in (?:the|their|its) names?|files? (?:called|named|that start with|starting with) [\"']?(.+?)[\"']?",x,re.I)
    if n:
        out = 'name:'+(n[1] or n[2])
    else:
        files = re.search(r' files?$',x,re.I)
        e = re.sub(r' files?$','',x,flags=re.I).strip()
        known_kind = KINDS_SAID.get(e.lower()) or KINDS_SAID.get(e.lower().rstrip('s'))
        if known_kind and (files or standing):
            out = known_kind if known_kind[0]=='.' or ':' in known_kind else 'kind:'+known_kind
        elif re.fullmatch(r'\.[a-z0-9]{1,10}(?:s)?',e,re.I) and (files or standing) or files and re.fullmatch(r'[a-z0-9]{2,5}',e,re.I) and e.lower() not in ('my','the','all','new','old','big','loose','these','those','other','some'):
            out = '.'+e.lower().lstrip('.')
    if not out:
        return None
    try:
        folder_name(m['f'])
    except ValueError:
        return None
    return 'save_memory',dict(category='rules',key=out,value=m['f'].strip())

WHEN = re.compile(r"(?:(?:please )?(?:learn|remember|know|note)(?: this)?(?: that)?[:,]? )?(?:when(?:ever)?|if|every time|each time) i say[:,]? (?P<r>.+)",re.I)
def routine(s):
    """'Learn that when I say work mode, open Spotify and play rock music'."""
    m = WHEN.fullmatch(s)
    if not m:
        return None
    rest = m['r'].strip()
    do = r"(?:,? ?(?:then |you (?:should|must|have to|need to|can|will) |i want you to |please |it means (?:that you )?|that means |do (?:this|the following)?[:,]? ?)+)"
    q = re.fullmatch(r"[\"'\u201c\u2018](.+?)[\"'\u201d\u2019]"+do.replace(')+)',')*)')+r"[, ]*(?P<a>.+)",rest,re.I) or re.fullmatch(r"(.+?), ?"+do+r"?(?P<a>.+)",rest,re.I) or re.fullmatch(r"(.+?)"+do+r"(?P<a>.+)",rest,re.I)
    if not q:
        # Speech recognition leaves out commas: the first command word after the sentence starts the steps.
        q = re.fullmatch(rf"(\S+(?: \S+)*?) (?P<a>{VERB}\b.+)",rest,re.I)
    if not q:
        return None
    steps = steps_of(q['a'])
    return ('save_memory',dict(category='workflows',key=q[1].strip(' ,.')[:80],value=' | '.join(steps)[:1500])) if steps else None

_THINGS = r"(?:(?:custom |voice |own |learned |folder |file )*(?:commands?|shortcuts?|routines?|workflows?|rules|preferences|wishes|tasks|folders?|files|places)(?: and (?:folders|files|places))?)"
KEPT = re.compile(rf"(?:(?:which|what)(?: (?:of )?my)? {_THINGS} (?:do you (?:know|remember|have)|(?:have|did) (?:i|you) (?:teach|taught|show|shown|showed|learn(?:ed|t)?|tell|told|give|given|remember(?:ed)?|save[d]?)(?: you)?)(?: (?:about|of|from|for) me| so far)*|(?:what are|(?:show|list|tell)(?: me)?|read(?: me)?) (?:all )?(?:(?:the|my|your) )?{_THINGS}(?: (?:that )?(?:i (?:have )?(?:taught|showed|shown|told|gave) you|you (?:know|remember|have saved|have learned|learned)))|(?:what are|(?:show|list|tell)(?: me)?) (?:all )?my (?:own |custom |learned )?(?:commands|shortcuts|routines|workflows|preferences|folder rules|rules))",re.I)
def first(s):
    """Teaching, asking what was learned, and forgetting it. Before other parts, because their words can look the same."""
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    if re.fullmatch(r"what (?:have|did) you (?:learn(?:ed|t)?)(?: (?:about me|from me|so far|until now|today))*|(?:show|list|tell)(?: me)? (?:everything |all |what )?(?:that )?you(?:'ve| have) learn(?:ed|t)(?: (?:about me|from me|so far))*|(?:what are|show|list|show me|tell me|read) (?:all )?(?:my|your) (?:learned )?(?:rules|routines|preferences|shortcuts|custom commands|folder rules)(?: and \w+)*",s,re.I) and not KEPT.fullmatch(s):
        return 'recall',{}
    if m := KEPT.fullmatch(s):
        w = m[0].lower()
        return 'recall',dict(kind='commands' if re.search('command|shortcut|routine|workflow',w) else 'rules' if 'rule' in w else 'wishes' if re.search('preference|wish',w) else 'tasks' if 'task' in w else 'places')
    found = routine(s) or ruling(s)
    if found:
        return found
    m = re.fullmatch(r"(?:forget|delete|remove|unlearn) (?:that )?(?:when(?:ever)? i say (?P<w>.+)|(?:the |my |your )?(?:rule|routine|workflow|shortcut|command|preference)s? (?:about |for |that |called |named |with )?(?P<a>.+)|(?:the |my |your )?(?P<b>.+?) (?:rule|routine|workflow|shortcut|command|preference))|unlearn (?P<c>.+)",s,re.I)
    if m:
        about = next(v for v in m.groupdict().values() if v)
        about = re.sub(r'^dot ','.',about,flags=re.I).strip(' "\'')
        if [r for r in matching(about) if r['category'] in ('rules','workflows','preferences')]:
            return 'forget',dict(about=about[:300])
    return None

def telling(s):
    lead = re.match(r"(?:(?:please )?(?:remember|note|save|keep in mind|know)(?: that)?[:,]? |just so you know,? |by the way,? |fyi,? )",s,re.I)
    rest = s[lead.end():] if lead else s
    m = re.fullmatch(rf"(?:my |the |our )?(?P<n>[^:\\/]+?)(?P<f> {FOLDER}| file| files)? (?:is|are|lives?|sits?|can be found) (?:{AT})(?P<p>at|in|on|under|inside|here:?|called|named)?:? ?(?P<w>.+)",rest,re.I)
    if m and not re.match(r'(?:what|where|when|who|why|how|which|is|are|there|it|this|that|he|she)\b',m['n'],re.I):
        place = spelled(m['w'])
        path = looks_like_path(place)
        if path or m['f'] and m['p'] and len(place.split())<=6 and not re.search(r'\b(?:use|total|progress|danger|full|empty|open|english|norwegian|order|sync)\b',place,re.I):
            return 'save_memory',dict(category='files' if (m['f'] or '').strip().startswith('file') else 'folders',key=m['n'].strip(),value=place)
    m = re.fullmatch(rf"(?:save|remember|use|set) (?P<w>.+?) as (?:my |the )?(?P<n>.+?)(?P<f> {FOLDER})?",s,re.I)
    if m and looks_like_path(spelled(m['w'])):
        return 'save_memory',dict(category='folders',key=m['n'],value=spelled(m['w']))
    m = re.fullmatch(r"(?:from now on|in (?:the )?future|for the future),? (?:please |i want you to |can you |you should )?(?P<v>.+)|(?P<b>.+?),? from now on",rest,re.I)
    wish = m and (m['v'] or m['b'])
    if not wish:
        m = re.fullmatch(r"(?:actually,? |no,? |please )*next time,? (?:please |i want you to |can you |you should )?(?P<v>.+)|(?P<b>.+?),? next time",rest,re.I) or re.fullmatch(r"(?:please |actually,? )*(?P<v>(?:always|never) (?!mind\b|remember\b|forget\b|the\b|an?\b|on\b|in\b|been\b|have\b|again\b)[a-z]+ .{3,}|(?:stop|don'?t ever) (?:saying|calling me|using|say|call me|use) .+)(?P<b>(?!))?",s,re.I)
        wish = m and (m['v'] or m['b'])
        if wish and re.search(r'\b(?:see|meet|play|visit|go there|at|i|we)\b',wish.split(',')[0],re.I) and not re.match(r'(?:make|use|say|call|answer|give|put|keep|show|open|write|build|always|never|stop|don)',wish,re.I):
            wish = None
    if not wish:
        m = re.fullmatch(r"(?:save|remember) (?:this )?as (?:a|my) preference[:,]? (?P<v>.+)|(?P<b>i (?:always |generally |usually )?prefer (?:.+ (?:over|to|rather than|instead of) .+|(?:short|long|brief|detailed|quick|simple)\w* .+))",rest,re.I)
        wish = m and (m['v'] or m['b'])
    if wish and re.match(r"(?:stop|don'?t ever) ",wish,re.I):
        # "stop saying funnier all the time, it's getting boring": the reason is not a part of the wish.
        wish = re.sub(r"(?:\s+(?:because|cause|cuz)|\s*[,;.]\s*(?:because|cause|cuz|it'?s|it is|that'?s|you'?re|your|you are|this is))\b(?=.*\b(?:boring|annoying|old|getting|stupid|dumb|repetitive|like|sound|not funny)\b).*$",'',wish,flags=re.I).strip(' ,.') or wish
    if wish and len(wish.split())>=2 and not re.search(r'\b(?:every (?:day|morning|week|hour)|at \d|remind|this one|that one)\b',wish,re.I):
        return 'save_memory',dict(category='preferences',key=' '.join(wish.split()[:7])[:80],value=wish[:300])
    return None

def making(s):
    m = re.fullmatch(rf"(?:create|make|add|set up)(?: me)? (?:a |an |the )?(?:new )?(?:(?P<a>[^,]+?) )?{FOLDER}(?: (?:called|named|for|with the name) (?P<n>.+?))?(?: (?:in|on|inside|under) (?:my |the )?(?P<w>[^,]+?))?",s,re.I)
    if not m or not (m['a'] or m['n']) or ELSEWHERE.search(s) or re.search(r'\b(?:and|then|with (?!the name))\b',s,re.I):
        return None
    name = (m['n'] or m['a']).strip(' "\'')
    if re.fullmatch(r'(?:new|sub|empty|another)',name,re.I):
        return None
    out = dict(name=name[:80])
    if m['w']:
        out['where'] = re.sub(rf' {FOLDER}$','',spelled(m['w']),flags=re.I)[:300]
    return 'make_folder',out

def opening(s):
    m = re.fullmatch(rf"(?:do you know |can you tell me |tell me )?where(?:'s| is| are| did (?:you|i) (?:put|save|make|create)) (?:my |the |our )?(?P<n>.+?) (?P<f>{FOLDER}|files?)(?: is| are)?",s,re.I)
    if m and not ELSEWHERE.search(s):
        return 'open_place',dict(name=m['n'],only_say=True,**(dict(kind='file') if m['f'].lower().startswith('file') else {}))
    m = OPEN.fullmatch(s)
    if not m or ELSEWHERE.search(s) or re.search(r'\b(?:and|then|online|on the (?:web|internet))\b',s,re.I):
        return None
    rest = m['n']
    if looks_like_path(spelled(rest)) and re.match(r'open|show|go|åpne',m['do'],re.I) and re.search(r'[\\/:]',spelled(rest)):
        return 'open_place',dict(name=spelled(rest))
    own = bool(re.match(r'(?:my|our) ',rest,re.I))
    rest = re.sub(r'^(?:my|our|the|a|an|that|this) ','',rest,flags=re.I)
    f = re.fullmatch(rf"{FOLDER} (?:called|named|for|with) (?P<a>.+)|(?P<b>.+?) {FOLDER}(?: (?:for me|again|please))?|(?P<c>.+?) {FOLDER} (?:in|on|under) (?:my |the )?.+|mappen (?P<d>.+)",rest,re.I)
    if f:
        name = next(v for v in f.groupdict().values() if v).strip(' "\'')
        return None if name.lower() in ('a','this','that','new','first','second','third') else ('open_place',dict(name=name))
    if not re.match(r'open|show|bring|pull|go|take|åpne',m['do'],re.I):
        return None
    f = re.fullmatch(r"(?:file|document) (?:called|named) (?P<a>.+)",rest,re.I) or own and re.fullmatch(r"(?P<a>.+?) (?:file|document|pdf|spreadsheet)",rest,re.I)
    if f:
        return 'open_place',dict(name=f['a'],kind='file')
    # Without the word folder: only the well-known ones, and what has been learned.
    if re.fullmatch(r'open(?: up)?|åpne',m['do'],re.I) or own:
        if re.fullmatch(r'downloads?|documents|desktop|(?:(?:maya|jarvis) )?workspace',rest,re.I) or own and re.fullmatch(r'pictures|photos|videos|recordings|notes',rest,re.I) or rest.lower()=='notes':
            return 'open_place',dict(name=re.sub('^(?:maya|jarvis) ','',rest,flags=re.I))
        if own and memory.on and known(rest):
            return 'open_place',dict(name=rest)
    return None
