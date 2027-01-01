"""Notes in the user's Obsidian vault: plain Markdown files in a normal folder. Without a vault they go to Notes in the workspace.

Only .md files inside the vault are read or written, and an existing note is only ever added to.
"""
import json
import os
import re
import sys
from datetime import datetime,timedelta
from pathlib import Path
import places
import config

class Problem(RuntimeError):
    """A sentence for the user."""

def folder():
    """Where new notes go, and what that place is called."""
    base = config.vault()
    if not base:
        return config.ROOTS[0]/'Notes','Notes'
    return base/config.subfolder(),'Obsidian'

def inside(path):
    """The real place of a note. A link that leads out of the vault does not count."""
    base = (config.vault() or folder()[0]).resolve()
    real = path.resolve()
    if not real.is_relative_to(base):
        raise PermissionError('Outside the notes folder')
    return real

def harmless(text):
    """Text from websites may not run or load anything when Obsidian opens the note."""
    text = re.sub(r'(?im)^(\s*(?:```|~~~)+ *)(?=dataview|dataviewjs|templater|js-engine|run-|html|iframe|button|meta-bind)',r'\1text-',text)
    text = text.replace('<%','< %')
    text = re.sub(r'`(\s*(?:\$?=))',r"'\1",text)
    text = re.sub(r'!\[([^\]]*)\]\((?=\s*<?(?:https?:|//|file:))',r'[\1](',text)
    return re.sub(r'<(?=/?(?:script|iframe|img|object|embed|link|style|video|audio|webview)\b)','&lt;',text,flags=re.I)

def daily(day=None):
    """Today's Daily Note. A note of that day that already exists comes first, then the folder set in Obsidian, then our own folder."""
    name = (day or datetime.now()).strftime('%Y-%m-%d')+'.md'
    base = config.vault()
    own = folder()[0]/name
    if not base:
        return own
    places = [own]
    try:
        chosen = json.loads((base/'.obsidian/daily-notes.json').read_text(encoding='utf-8-sig'))
        where = str(chosen.get('folder') or '').strip('/\\')
        if chosen.get('format') in (None,'','YYYY-MM-DD') and '..' not in Path(where).parts:
            places.insert(0,base/where/name)
    except (OSError,ValueError,AttributeError):
        pass
    places.append(base/name)
    return next((p for p in places if p.is_file()),places[0])

def append(text):
    text = harmless(' '.join(text.split()))[:2000]
    path = inside(daily())
    path.parent.mkdir(parents=True,exist_ok=True)
    before = b''
    if path.is_file():
        with path.open('rb') as f:
            f.seek(max(0,path.stat().st_size-1))
            before = f.read(1)
    with path.open('a',encoding='utf-8',newline='\n') as f:
        f.write(('' if before in (b'',b'\n') else '\n')+f'- [{datetime.now():%H:%M}] {text}\n')
    return path

def spoken(text):
    """Markdown as something to listen to."""
    text = re.sub(r'\A---\n.*?\n---\n','',text,flags=re.S)
    text = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]|!?\[([^\]]*)\]\([^)]*\)',lambda m:m[1] or m[2] or '',text)
    text = re.sub(r'(?m)^\s*(?:#{1,6} |> ?|[-*+] (?:\[[ xX]\] )?|\d+\. )','',text)
    return re.sub(r'(?m)^\[(\d\d:\d\d)\] ',r'\1, ',re.sub(r'[*_`=~]{2,}|`','',text)).strip()

def read_day(day='today'):
    when = datetime.now()-timedelta(days=day=='yesterday')
    path = daily(when)
    if not path.is_file():
        return f"There is no daily note for {day} yet."
    text = spoken(inside(path).read_text(encoding='utf-8-sig',errors='replace'))
    rows = [r.strip() for r in text.splitlines() if r.strip()]
    if not rows:
        return f"The daily note for {day} is empty."
    more = f' And {len(rows)-12} more lines.' if len(rows)>12 else ''
    return f"Your daily note for {day}: "+' '.join(r if r[-1] in '.!?:' else r+'.' for r in rows[:12])[:1500]+more

def search(query):
    """The notes that hold most of the words, with the line that fits best."""
    wanted = [w for w in re.findall(r'\w+',query.lower()) if len(w)>2 and w not in ('the','and','about','notes','note','for','with','what')] or [query.lower().strip()]
    base = (config.vault() or folder()[0])
    found,count = [],0
    for root,dirs,names in os.walk(base,followlinks=False):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for name in names:
            if not name.lower().endswith('.md'):
                continue
            count += 1
            path = Path(root)/name
            try:
                if count>5000 or path.is_symlink() or path.stat().st_size>1_000_000:
                    continue
                text = spoken(path.read_text(encoding='utf-8-sig',errors='replace'))
            except OSError:
                continue
            low = (path.stem+'\n'+text).lower()
            hits = sum(w in low for w in wanted)
            if hits>=max(1,len(wanted)*.6):
                line = max((x.strip() for x in text.splitlines() if x.strip()),key=lambda x:sum(w in x.lower() for w in wanted),default='')
                found.append((hits+sum(w in path.stem.lower() for w in wanted),path.stat().st_mtime,path.stem,line[:220]))
    found.sort(reverse=True)
    if not found:
        return f'I found nothing about {query} in your notes.'
    return f"I found {len(found)} note{'s' if len(found)!=1 else ''}. "+' '.join(f"{name}: {line.rstrip('.')}." if line else f'{name}.' for _,_,name,line in found[:3])

def log_turn(stamp,said,reply):
    """The conversation as a readable day log. Only with OBSIDIAN_JOURNAL=1, because these files are not encrypted."""
    base = config.vault()
    if not base or config.env('OBSIDIAN_JOURNAL','0').strip()!='1' or not said:
        return
    path = inside(folder()[0]/'Log'/(stamp[:10]+'.md'))
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf-8',newline='\n') as f:
        f.write(f"**{stamp[11:16]} You:** {harmless(' '.join(said.split()))}\n\n"+(f"**Maya:** {harmless(' '.join(reply.split()))}\n\n" if reply else ''))

# ---- how it is asked for ----

NOTES = r'(?:obsidian|(?:my |the )?(?:obsidian )?(?:vault|daily note|daily notes|journal|diary)|today\'?s note)'
IT = r'(?:it|that|this|them|those|the (?:answer|result|summary))'
QUICK = re.compile(r"(?:(?:make|take|add|write|create) (?:me )?)?(?:a )?(?:quick note|note to self|obsidian note)(?: that| to| saying| about)?[ ,:.-]+(?P<a>.+)",re.I|re.S)
ADD = re.compile(rf"(?:add|put|write|append)(?: down)? (?P<b>.+?) (?:to|in|into|on) {NOTES}|(?:add|write|append) (?:to|in) {NOTES}(?: that)?[ ,:.-]+(?P<c>.+)",re.I|re.S)
READ = re.compile(rf"(?:what(?:'s| is| was)|read(?: me)?|show(?: me)?|open|tell me what(?:'s| is)) (?:(?:on|in) )?(?:my |the )?(?:obsidian )?(?:daily note|note of today|note for today|(?P<a>today|yesterday)'?s (?:daily )?note)(?: (?:from |for |of )?(?P<b>today|yesterday))?(?: in obsidian)?",re.I)
FIND = re.compile(r"(?:search|look|check)(?: in| through)? (?:my |the )?(?:obsidian(?: notes| vault)?|vault|notes) (?:for|about) (?P<a>.+)|(?:find|look for|search for|look up) (?P<b>.+?) in (?:my |the )?(?:obsidian(?: notes| vault)?|vault|notes)|what (?:do|does) (?:my )?(?:obsidian )?(?:notes|vault|obsidian) say about (?P<c>.+)|what did i (?:write|note)(?: down)? about (?P<d>.+)",re.I)

def parse(s):
    """(tool, arguments), else None."""
    s = s.strip()
    if re.fullmatch(r"(?:(?:make|take|add) (?:me )?)?(?:a )?quick note",s,re.I):
        return 'obsidian_append',{}
    m = QUICK.fullmatch(s) or ADD.fullmatch(s)
    if m:
        text = next(v for v in m.groupdict().values() if v).strip(' "“”')
        return None if re.fullmatch(IT,text,re.I) else ('obsidian_append',dict(text=text[:2000]))
    m = READ.fullmatch(s)
    if m:
        return 'obsidian_search',dict(day=(m['a'] or m['b'] or 'today').lower())
    m = FIND.fullmatch(s)
    if m:
        return 'obsidian_search',dict(query=next(v for v in m.groupdict().values() if v).strip()[:120])
    return None

# ---- Video-Obsidian-Setup.cmd ----

def known():
    """The vaults that Obsidian itself has on its list."""
    try:
        data = json.loads((Path(os.environ['APPDATA'])/'obsidian/obsidian.json').read_text(encoding='utf-8'))
        return [Path(v['path']) for v in data['vaults'].values() if Path(v['path']).is_dir()]
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return []

def choose(path,file=None):
    """Write the vault into .env and leave every other line alone."""
    file = file or config.ENV
    text = file.read_bytes().decode('utf-8') if file.is_file() else ''
    end = '\r\n' if '\r\n' in text else '\n'
    line = "OBSIDIAN_VAULT='"+Path(path).as_posix().replace("'","\\'")+"'"
    rows = [r for r in text.splitlines() if not re.match(r'\s*OBSIDIAN_VAULT\s*=',r)]
    file.write_bytes((end.join([*rows,line])+end).encode('utf-8'))

def setup():
    rows = known()
    if not rows:
        print('I found no Obsidian vault on this PC. Notes keep going to the folder Notes in the workspace.\nInstall Obsidian, make a vault, and run this again. Or put OBSIDIAN_VAULT= and the folder in .env yourself.')
        return
    for n,row in enumerate(rows,1):
        print(f'{n}. {row}')
    answer = input('Which vault may Maya write notes in? Type the number, or press Enter to skip: ').strip()
    if answer.isdigit() and 1<=int(answer)<=len(rows):
        choose(rows[int(answer)-1])
        print('Done. Notes go to the folder',config.subfolder(),'in that vault after you start Maya again.')
    else:
        print('Nothing changed.')

if __name__=='__main__':
    setup()
    sys.exit(0)
