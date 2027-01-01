import os
import re
from pathlib import Path
from config import ROOTS
import vault
import learned
from registry import jarvis_tool, schema, STRING, choice

def checked(value):
    p = Path(value)
    if p.drive.startswith('\\\\') or ':' in str(p)[len(p.drive):] or any(
        part.rstrip(' .') != part or Path(part).is_reserved() for part in p.parts if part != p.anchor):
        raise ValueError('Invalid path')
    path = (ROOTS[0]/p).resolve()
    if not any(path.is_relative_to(root) for root in ROOTS):
        raise PermissionError('Outside approved folders')
    return path

def read(path):
    if path.stat().st_size>16_000_000:
        raise ValueError('File exceeds 16 MB')
    ext = path.suffix.lower()
    if ext == '.pdf':
        from pypdf import PdfReader
        text = '\n'.join(page.extract_text() or '' for page in PdfReader(path).pages[:20])
    elif ext == '.docx':
        from docx import Document
        text = '\n'.join(p.text for p in Document(path).paragraphs)
    elif ext in ('.txt','.md','.csv','.json','.py','.log','.html','.srt'):
        text = path.read_text(encoding='utf-8-sig',errors='replace')
    else:
        raise ValueError('Unsupported document type')
    return text[:6500]+(' [excerpt]' if len(text)>6500 else '')

@jarvis_tool('files','List directory, recursively search names by substring, or read document excerpt.',
             schema(['action'],action=choice('list','search','read'),path=STRING,query=STRING),'low')
def files(action,path='.',query=''):
    p = checked(path)
    if action == 'read':
        return read(p)
    if action == 'list':
        return sorted(c.name for c in p.iterdir())[:150]
    if not query:
        raise ValueError('Supply a query')
    hits = []
    for base,dirs,names in os.walk(p,followlinks=False):
        dirs[:] = [d for d in dirs if not (getattr((Path(base)/d).lstat(),'st_file_attributes',0)&1024)]
        for name in dirs+names:
            if query.casefold() in name.casefold():
                hits.append(str(Path(base)/name))
                if len(hits)>=80:
                    return hits
    return hits

@jarvis_tool('save_note','Save text as a new note: in Obsidian when a vault is connected, otherwise in the Notes folder of the workspace. Never overwrites.',
             schema(['title','text'],title=dict(type='string',minLength=1,maxLength=80),
                    text=dict(type='string',minLength=1,maxLength=12000)))
def save_note(title,text):
    name = ' '.join(re.sub(r'[^\w -]',' ',title).split())[:60].strip() or 'Note'
    if Path(name).is_reserved():
        name = 'Note '+name
    notes,label = vault.folder()
    outside = label=='Obsidian'
    folder = vault.inside(notes) if outside else checked('Notes')
    folder.mkdir(parents=outside,exist_ok=True)
    for n in range(1,100):
        file = name+('' if n==1 else f' {n}')+'.md'
        path = vault.inside(folder/file) if outside else checked('Notes/'+file)
        try:
            with path.open('x',encoding='utf-8') as f:
                f.write(vault.harmless(text) if outside else text)
            learned.created(folder,'notes')
            learned.created(path)
            return f'Saved {label}/'+path.name
        except FileExistsError:
            continue
    raise FileExistsError(name)

@jarvis_tool('change_file','Create folder, move or rename a file to an exact destination, or recycle a file. No overwrite.',
             schema(['action','path'],action=choice('mkdir','move','rename','recycle'),path=STRING,destination=STRING))
def change(action,path,destination=None):
    src = checked(path)
    if src in ROOTS or (ROOTS[0]/path).is_symlink():
        raise PermissionError('Protected root or link')
    if action == 'mkdir':
        src.mkdir()
        learned.created(src,made=True)
        return str(src)+(' (its path is remembered)' if learned.memory.on else '')
    if not src.is_file():
        raise ValueError('Select a regular file')
    if action == 'recycle':
        from send2trash import send2trash
        send2trash(str(src))
        learned.moved(src)
        return 'Sent to Recycle Bin'
    dst = checked(destination)
    if dst.exists() or dst.is_symlink():
        raise FileExistsError(dst)
    new = src.rename(dst)
    learned.moved(src,new)
    return str(new)

def parse(text: str):
    return None

