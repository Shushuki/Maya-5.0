"""Sorts the loose files in Downloads into six folders, by what kind of file they are.

Files are only moved, never deleted, overwritten or opened. What does not belong to one of the six stays where it is. organizer.py does
the moving and writes it down, so "undo the tidying" puts everything back."""
import asyncio
import dataclasses
import os
import re
import time
from collections import Counter
from pathlib import Path
import activity
import agent
import armory
import eyes
import learned
import organizer
import phrases
import registry
from registry import jarvis_tool,schema

KINDS = ('Images','Videos','Audio','Installers','Archives','Documents')
WAIT = 120                # seconds: a file that changed just now may still be written
RUNNING = ('.part','.crdownload','.tmp','.download','.partial','.opdownload')
SYSTEM = ('.ini','.lnk','.sys','.dll')

def plan(folder):
    """(moves, how many are still being downloaded, how many are of another kind). Nothing is moved here."""
    folders,files,busy,other = {},[],0,0
    with os.scandir(folder) as entries:
        for e in entries:
            p = Path(e.path)
            if e.is_dir():
                folders[e.name.lower()] = e.name
            elif e.is_file() and not organizer.linked(p) and not organizer.hidden(p):
                files.append(p)
    loading = any(p.suffix.lower() in RUNNING for p in files)
    moves,taken = [],set()
    for p in sorted(files,key=lambda p:p.name.lower()):
        ext = p.suffix.lower()
        if ext in SYSTEM or p.name.startswith('~$'):
            continue
        try:
            about = p.stat()
        except OSError:
            continue
        # Firefox keeps an empty file with the real name next to its .part file
        if ext in RUNNING or time.time()-about.st_mtime<WAIT or loading and not about.st_size:
            busy += 1
            continue
        kind = organizer.KIND.get(ext,'')
        name = learned.folder_for(p,kind or 'Misc') or (kind if kind in KINDS else '')       # what the user taught goes first
        if not name:
            other += 1
            continue
        home = folder/folders.get(name.lower(),name)
        to,n = home/p.name,1
        while to.exists() or os.path.normcase(str(to)) in taken:
            to,n = home/f'{p.stem} ({n}){p.suffix}',n+1
        taken.add(os.path.normcase(str(to)))
        moves.append((p,to))
    return moves,busy,other

def files(n):
    return '1 file' if n==1 else f'{n} files'

def listed(rows):
    return rows[0] if len(rows)==1 else ', '.join(rows[:-1])+' and '+rows[-1]

def clean(folder):
    moves,busy,other = plan(folder)
    done,left = organizer.carry(moves) if moves else ([],0)
    activity.event('clean_downloads_folder',f'{len(done)} moved / {left} in use / {busy} busy / {other} other')
    count = Counter(Path(to).parent.name for _,to in done)
    said = [f'I moved {files(len(done))} in Downloads: '+listed([f'{n} to {name}' for name,n in count.most_common()])+'.' if done else 'There was nothing to sort in Downloads.']
    if left:
        said.append(f"{files(left)} stayed, because {'it is' if left==1 else 'they are'} in use.")
    if busy:
        said.append(f"I left {files(busy)} alone that {'is' if busy==1 else 'are'} still downloading or only just arrived.")
    if other:
        said.append(f"{files(other)} of another kind stayed where {'it was' if other==1 else 'they were'}.")
    if done:
        said.append('Say undo the tidying to put it back.')
    return ' '.join(said)

@jarvis_tool('clean_downloads_folder','Sort the loose files in the Downloads folder of the user into Images, Videos, Audio, Installers, Archives and Documents. Never deletes or overwrites, and can be undone. Only when the user asks for it.',schema(),'low')
async def clean_downloads_folder():
    folder = await asyncio.to_thread(learned.standard,'downloads')
    if not folder or not folder.is_dir():
        return 'I cannot find your Downloads folder.'
    async def go(emit=None):
        try:
            return await asyncio.to_thread(clean,folder)
        except OSError as exc:
            activity.event('clean_downloads_folder','failed / '+type(exc).__name__)
            return 'Windows did not let me sort Downloads. What I had moved already can be put back with: undo the tidying.'
    if parse(learned.said.get() or ''):
        return await go()
    # The idea of a model, and not a sentence of the user: then a question first
    try:
        moves,_,_ = await asyncio.to_thread(plan,folder)
    except OSError:
        return 'Windows does not let me look in Downloads.'
    return eyes.propose(f'In Downloads I would sort {files(len(moves))} into folders. Nothing is deleted. Shall I?',go,'files') if moves else 'There is nothing to sort in Downloads.'

# ---- sentences ----

# "Sort my downloads by month" stays with organize_folder
SORT = re.compile(rf"{organizer.DO} (?:(?:everything|all(?: of)?(?: the)?(?: loose)? files|(?:the )?(?:loose )?files) (?:in|from) )?(?:my |the )?downloads?(?: folder| directory)?(?: up| out| now| again)*(?:{organizer.INTO})?",re.I)

def parse(text):
    return ('clean_downloads_folder',{}) if SORT.fullmatch(phrases.tidy(text)) else None

_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<200 and not registry.away() else None) or _direct(text)
agent.direct = direct

registry.PC_ONLY.add('clean_downloads_folder')
card = armory.BY.get('files')
if card and 'clean_downloads_folder' not in card.tools:
    new = dataclasses.replace(card,tools=card.tools+('clean_downloads_folder',),words=card.words+' downloads sort clean')
    armory.CARDS = tuple(new if c is card else c for c in armory.CARDS)
    armory.BY['files'] = new
