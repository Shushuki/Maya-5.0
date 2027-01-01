"""Keeping folders tidy. Files are only moved into subfolders and never deleted, overwritten or renamed beyond a number, and it can all be undone.

His own folders he does at once: the workspace, the notes, the recordings and the folders he made himself. A folder that the user names
himself is sorted at once too. When a model wants to tidy another folder, the user is asked first. His program, in six folders with
Start.cmd and .env beside them, never moves.
"""
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
import config
import places
import learned
import vault

LOG = config.DATA/'organized.json'
KINDS = {
    'Images':'jpg jpeg png gif webp bmp tif tiff heic avif svg ico psd xcf raw cr2 nef','Videos':'mp4 mkv mov webm avi m4v wmv flv mpg mpeg','Audio':'mp3 wav flac m4a ogg opus aac wma mid midi',
    'Documents':'pdf doc docx odt rtf epub txt md xls xlsx xlsm ods csv tsv ppt pptx odp','3D_Models':'stl obj 3mf step stp iges igs glb gltf fbx blend f3d scad ply dae',
    'Archives':'zip 7z rar tar gz bz2 xz iso','Installers':'exe msi msix appx appxbundle',
    'Code_Scripts':'py js mjs ts tsx jsx css html htm json xml yaml yml toml ini ps1 bat cmd sh c cpp h cs java lua sql ipynb'}
KIND = {'.'+e:k for k,all_ in KINDS.items() for e in reversed(all_.split())}
HOME = {'Images':'pictures','Videos':'videos','Audio':'music','Documents':'documents'}      # where Windows keeps these already
CORE = ('setup','python','plugins','interface','docs','sounds')                            # his own six folders. Nothing in them moves
LEAVE = {'.lnk','.part','.crdownload','.tmp','.download','.partial','.dll','.sys'}      # shortcuts, and what is still being downloaded
MOST = 3000
WAIT = 120                # seconds: a file that changed just now may still be written

class Problem(RuntimeError):
    """A sentence for the user."""

def linked(path):
    try:
        return path.is_symlink() or getattr(path.lstat(),'st_reparse_tag',0)==0xA0000003
    except OSError:
        return True

def hidden(path):
    try:
        return path.name.startswith('.') or bool(getattr(path.stat(),'st_file_attributes',0)&6)
    except OSError:
        return True

def same(a,b):
    return os.path.normcase(str(a))==os.path.normcase(str(b))

# ---- which folders ----

def own():
    """[(folder, way)]: his own folders that exist."""
    import recorder
    out = [(config.ROOTS[0],'type'),(config.ROOTS[0]/'Notes','old'),(recorder.folder(),'month')]
    if config.vault():
        out.append((vault.folder()[0],'old'))
    out += [(Path(r['value']),'type') for r in learned.load()['folders'].values() if r.get('made')]
    done,rest = set(),[]
    for path,way in out:
        try:
            path = path.resolve()
        except OSError:
            continue
        if path.is_dir() and os.path.normcase(str(path)) not in done:
            done.add(os.path.normcase(str(path)))
            if way!='type' or not refuse(path,True):
                rest.append((path,way))
    return rest

MARKS = {'.git','.svn','package.json','pyvenv.cfg','cargo.toml','makefile','cmakelists.txt','desktop.ini.lock','.obsidian'}
def refuse(path,mine=False):
    """Why this folder is left alone, or ''."""
    path = path.resolve()
    windows = Path(os.environ.get('SystemDrive','C:')+'\\') if os.name=='nt' else Path(path.anchor)
    if same(path,windows) or same(path,Path.home()) or same(path.parent,windows) and path.name.lower() in ('users','brukere'):
        return 'That is the disk of Windows, or your user folder. Name one folder in it, such as Downloads.'
    parts = {p.lower() for p in path.parts}
    if parts&{'windows','program files','program files (x86)','programdata','appdata','$recycle.bin','steamapps'}:
        return 'Programs need the files there to stay where they are.'
    base = config.BASE.resolve()
    inside = path.is_relative_to(base)
    if base.is_relative_to(path) and not same(base,path) and not mine and same(base.parent,path):
        return 'My own program is in that folder, so I leave it.'
    if inside and not any(path.is_relative_to(p) for p in (*config.ROOTS,config.RECORDINGS)):
        return 'That is a part of my program. If a file moves there, I stop working.'
    if config.vault() and path.is_relative_to(config.vault().resolve()):
        return 'That is your Obsidian vault. Moving notes there can break links, so I leave it as you made it.'
    try:
        names = {p.name.lower() for p in path.iterdir()}
    except OSError:
        return 'Windows does not let me look in that folder.'
    if names&MARKS or any(n.endswith(('.sln','.csproj','.uproject')) for n in names) or any(n.endswith('.dll') for n in names):
        return 'That looks like a program or a project. If a file moves there, it can stop working.'
    return ''

# ---- the plan ----

DAY = re.compile(r'\d{4}-\d\d-\d\d(?:\.\w+)?')
def target(path,way,mine,desktop=False,place=''):
    """The name of the subfolder for this file, or None when it stays."""
    ext = path.suffix.lower()
    if ext in LEAVE or path.name.lower() in ('desktop.ini','thumbs.db') or path.name.startswith(('~$','.')):
        return None
    try:
        changed = path.stat().st_mtime
    except OSError:
        return None
    if time.time()-changed<WAIT and not mine:
        return None
    month = datetime.fromtimestamp(changed).strftime('%Y-%m')
    if way=='month':
        # The folder for recordings can be the user's own Videos. In that case only the recordings are his to sort.
        return month if not mine or path.name.startswith('Webcam ') else None
    if way=='old':
        # Daily notes stay where the notes program looks for them, and so do the notes of the last weeks
        return None if ext!='.md' or DAY.fullmatch(path.name) or time.time()-changed<30*86400 else month
    kind = KIND.get(ext,'Misc')
    # What the user taught goes before everything else
    taught = learned.folder_for(path,kind)
    if taught:
        return None if same(taught,path.parent.name) else taught
    if desktop and kind=='Installers':
        return None
    if kind in HOME and HOME[kind]==place:
        return None                     # pictures in Pictures are where they belong
    if mine and ext in ('.md','.txt') and same(path.parent,config.ROOTS[0].resolve()):
        return 'Notes'
    return kind

def plan(folder,way='type',mine=False):
    """[(from, to)] for the loose files in this folder. What is in a subfolder already stays there."""
    there = {}
    loose = []
    with os.scandir(folder) as entries:
        for e in entries:
            p = Path(e.path)
            if linked(p):
                continue
            if e.is_dir():
                there[e.name.lower()] = e.name
            elif e.is_file() and not hidden(p):
                loose.append(p)
    desktop = learned.standard('desktop')
    desktop = bool(desktop) and same(folder,desktop)
    place = next((n for n in HOME.values() if learned.standard(n) and same(folder,learned.standard(n))),'')
    out,taken = [],set()
    for p in sorted(loose,key=lambda p:p.name.lower())[:MOST]:
        name = target(p,way,mine,desktop,place)
        if not name:
            continue
        home = folder/there.get(name.lower(),name)
        to,n = home/p.name,1
        while to.exists() or os.path.normcase(str(to)) in taken:
            to,n = home/f'{p.stem} ({n}){p.suffix}',n+1
        taken.add(os.path.normcase(str(to)))
        out.append((p,to))
    return out

def counted(moves):
    """'12 pictures ...' as 'Pictures 12, Documents 3'."""
    count = {}
    for _,to in moves:
        count[to.parent.name] = count.get(to.parent.name,0)+1
    rows = sorted(count.items(),key=lambda x:-x[1])
    return ', '.join(f'{n} to {name}' for name,n in rows[:5])+(f' and {sum(n for _,n in rows[5:])} to other folders' if len(rows)>5 else '')

def strays():
    """Loose files next to Start.cmd that are not part of the program. They go to the workspace, so the six folders stay the only ones."""
    out,taken = [],set()
    if (config.BASE.parent/'Config'/'places.json').is_file():
        return out                      # her own project folder: what lies beside the six folders belongs to the program
    if not (config.CODE/'main.py').is_file():
        return out                      # not in six folders yet: then these files are the program itself
    for p in sorted(config.BASE.iterdir()):
        if not p.is_file() or linked(p) or hidden(p) or p.name.startswith('.') or p.name.lower() in ('start.cmd','desktop.ini'):
            continue
        name = learned.folder_for(p,KIND.get(p.suffix.lower(),'Misc')) or KIND.get(p.suffix.lower(),'Misc')
        home = config.ROOTS[0]/name
        to,n = home/p.name,1
        while to.exists() or os.path.normcase(str(to)) in taken:
            to,n = home/f'{p.stem} ({n}){p.suffix}',n+1
        taken.add(os.path.normcase(str(to)))
        out.append((p,to))
    return out

# ---- doing it, and back ----

def history():
    try:
        rows = json.loads(LOG.read_text(encoding='utf-8'))
        return rows if isinstance(rows,list) else []
    except (OSError,ValueError):
        return []

def remember(rows):
    new = LOG.with_name(LOG.name+'.new')
    new.write_text(json.dumps(rows[-10:],ensure_ascii=False,indent=1),encoding='utf-8')
    os.replace(new,LOG)

def shift(moves):
    """Move files, one by one. Returns (done, left behind). An existing file is never replaced: Windows refuses that in a rename."""
    done,left = [],0
    places = {os.path.normcase(r['value']) for c in ('folders','files') for r in learned.load()[c].values()}
    for old,new in moves:
        try:
            new.parent.mkdir(parents=True,exist_ok=True)
            if new.exists() or linked(old):
                raise FileExistsError(new)
            old.rename(new)
            done.append((str(old),str(new)))
            if os.path.normcase(str(old)) in places:
                learned.moved(old,new)
        except OSError:                 # open in a program, or gone
            left += 1
    return done,left

def carry(moves,veil=()):
    """Do a plan and write down how to undo it, also when it stops halfway."""
    done,left = [],0
    try:
        for k in range(0,len(moves),50):
            a,b = shift(moves[k:k+50])
            done += a
            left += b
    finally:
        if done or veil:
            remember([*history(),dict(when=datetime.now().isoformat(timespec='seconds'),moves=done,hidden=bool(veil))])
    return done,left

def undo():
    rows = history()
    if not rows:
        return 'I have not organised anything that I can put back.'
    last = rows.pop()
    back,left = shift([(Path(b),Path(a)) for a,b in reversed(last.get('moves',[])) if Path(b).exists()])
    for home in {Path(b).parent for _,b in last.get('moves',[])}:
        try:
            home.rmdir()                # only an empty folder goes
        except OSError:
            pass
    shown = veil(False) if last.get('hidden') else 0
    remember(rows)
    said = [f'{len(back)} files are back where they were' if len(back)!=1 else '1 file is back where it was'] if back else []
    if shown:
        said.append('my hidden folders are visible again')
    return (' and '.join(said)[:1].upper()+' and '.join(said)[1:]+'.' if said else 'There was nothing left to put back.')+(f' {left} could not go back, because they are open or something else is there now.' if left else '')

# ---- his program folder ----

PARTS = ('.venv','.venv-realtime','__pycache__')
def program():
    """What Windows can hide next to the six folders: the Python that Setup.cmd installed."""
    return [config.BASE/n for n in PARTS if (config.BASE/n).is_dir() and not linked(config.BASE/n)]

def flag(path,on):
    """True when the hidden mark of Windows changed."""
    import ctypes
    api = ctypes.windll.kernel32
    now = api.GetFileAttributesW(str(path))
    if now in (-1,0xFFFFFFFF) or bool(now&2)==on:
        return False
    return bool(api.SetFileAttributesW(str(path),now|2 if on else now&~2 or 128))

def veil(on):
    """Hide the program files, or show them again. Returns how many changed."""
    import activity
    if os.name!='nt':
        return 0
    activity.save('program_hidden',on)
    count = 0
    for p in program():
        try:
            count += flag(p,on)
        except OSError:
            continue
    return count

def again():
    """At the start: an update brings new files, which are visible. Hide them too when the user had that."""
    import activity
    if activity.preferences().get('program_hidden',False):
        veil(True)

# ---- what the user says ----

DO = r"(?:organi[sz]e|re-?organi[sz]e|tidy(?: up)?|clean(?: up)?|sort(?: out)?|arrange|declutter|neaten(?: up)?|rydd(?: opp)?(?: i)?)"
PLACE = r"(?:desktop|downloads?|documents|pictures|photos|videos|music|workspace|recordings|notes)"
MAIN = r"(?:(?:your|the|my|maya'?s?|jarvis'?s?) (?:own )?(?:main|root|home|program|base)(?: jarvis)? (?:folder|directory)|(?:the |your )?jarvis (?:main|root) (?:folder|directory))"
INTO = r"(?:,? (?:in|into|to|by making|and (?:create|make)|by creating) (?:some |the |their |its )?(?:own |separate|different|clean|neat|own|sub|new|category|tidy|,| |and )*(?:sub-?)?folders?(?: (?:for|by|with) .+)?)"
def parse(s):
    """(tool, arguments), else None."""
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    s = re.sub(r",? (?:so (?:that )?(?:it|they|everything) (?:looks?|is|are)|to make (?:it|them) look|and make (?:it|them)(?: look)?|to look) (?:.*\b(?:clean|nice|tidy|neat|organi[sz]ed|good|better)\b.*)$",'',s,flags=re.I)
    # The folder is opened afterwards anyway, so "and open it" says nothing new
    s = re.sub(r",? (?:and|then|and then) (?:open|show)(?: me)? (?:it|them|that|the (?:folder|result))(?: (?:for me|afterwards|after|again))*$",'',s,flags=re.I)
    m = re.fullmatch(rf"(?:open|go to|go into|look in|show me) (?P<x>.+?),? (?:and|then|and then) (?:please )?(?:(?:create|make|add) (?:some |the )?(?:separate |different |new |own |sub ?|category |clean )*folders? (?:for|from|with|of|out of|to|based on|by) .+|{DO} (?:it|everything|all|them|that|the files|what(?:'s| is))\b.*)",s,re.I)
    if m:
        s = 'organize '+m['x']
    s = re.sub(INTO+'$','',s,flags=re.I)
    if re.fullmatch(r"(?:undo|reverse|revert) (?:the |that |your |my |last )*(?:organi[sz]ing|tidying(?: up)?|clean ?up|cleaning|sorting)|(?:put|move) (?:(?:all )?(?:the |my |your )?files|everything|them) back(?: (?:where|how|as) .+| again)?|un-?organi[sz]e .+",s,re.I):
        return 'undo_organize',{}
    m = re.fullmatch(r"(?P<a>show|unhide|hide) (?:me )?(?:your|the|maya'?s?|jarvis'?s?)(?: own)? (?:program|code|system|jarvis) files(?: again)?",s,re.I)
    if m:
        return ('organize_folder',dict(where='program')) if m['a'].lower()=='hide' else ('undo_organize',dict(what='program'))
    m = re.fullmatch(rf"{DO} (?P<x>.+?)(?: (?:up|out|for me|now|yourself|by yourself))*(?: by (?P<by>date|month|type|kind))?(?: (?:for me|now))?",s,re.I)
    if not m:
        return None
    x,by = m['x'],dict(by='month') if (m['by'] or '').lower() in ('date','month') else {}
    x = re.sub(r"^(?:everything|all(?: of)?(?: the| my)?(?: loose)? (?:files|things|stuff)|(?:the |my )?(?:loose )?files|the contents?|what(?:'s| is)|all)(?: that(?:'s| is| are))? (?:inside|in|on|from|of|within) (?:of )?",'',x,flags=re.I)
    if re.fullmatch(MAIN,x,re.I):
        return 'organize_folder',dict(where='main',**by)
    place = re.sub(r"^(?:the |my )?(?:folder |directory )?",'',learned.spelled(x),flags=re.I)
    if not learned.local(place):          # "D:\\Games folder", but not "D:\\My Folder"
        place = re.sub(r" (?:folder|directory)$",'',place,flags=re.I)
    if learned.looks_like_path(place):
        return 'organize_folder',dict(where=place[:300],**by)
    if re.fullmatch(r"(?:it|that|this|(?:this|that|the) folder|everything in (?:it|there))",x,re.I):
        return 'organize_folder',dict(where='it',**by)
    if re.fullmatch(r"(?:(?:all )?(?:of )?(?:your|maya'?s?|her|jarvis'?s?|his) (?:own |jarvis )*(?:folders?|files|stuff|things|workspace|place|directory)(?: and (?:folders?|files))?|yourself|(?:the |my )?(?:maya|jarvis)(?:'s)? (?:folders?|files|directory)|(?:the |my )?folders?(?: you (?:made|created|use))|(?:the )?workspace)",x,re.I):
        return 'organize_folder',by
    f = re.fullmatch(rf"(?:all )?(?:(?:the )?files (?:in|on) )?(?:my |the |our )?(?P<n>{PLACE})(?: folder)?|(?:(?:the )?files in )?(?:my |the |our )(?P<m>[^,]+?) (?:folder|directory)|(?:the )?folder (?:called |named )?(?P<k>[^,]+)",x,re.I)
    if f and not re.search(r'\b(?:and|then|calendar|mail|inbox|gmail|bookmarks?|playlist)\b',x,re.I):
        name = f['n'] or f['m'] or f['k']
        # "Clean the pictures" and "sort music" alone are not about folders.
        if f['n'] and not re.search(r'\b(?:my|folder|files|desktop|downloads?|workspace)\b',x,re.I):
            return None
        return 'organize_folder',dict(where=name,**by)
    return None
