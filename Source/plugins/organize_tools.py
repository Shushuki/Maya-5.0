"""Tidying folders by voice. How it works, and what is never touched, is in organizer.py."""
import asyncio
import activity
import config
import eyes
import learned
import organizer
import phrases
from pathlib import Path
from registry import jarvis_tool,schema,choice

def many(n):
    return '1 file' if n==1 else f'{n} files'

def explorer(folder):
    """Show the result in the File Explorer. The tidying is done, so a failure here is not worth a word."""
    try:
        learned.show(folder)
        learned.now_at(folder)
    except (OSError,AttributeError):
        pass

def tidy_own():
    """All of his own folders. Loose files next to Start.cmd go to the workspace."""
    moves,looked = organizer.strays(),0
    for folder,way in organizer.own():
        try:
            moves += organizer.plan(folder,way,True)
            looked += 1
        except OSError:
            continue
    shown = [p for p in organizer.program() if not organizer.hidden(p)] if organizer.os.name=='nt' else []
    gone = organizer.veil(True) if shown else 0
    done,left = organizer.carry(moves,('program',) if gone else ())
    activity.event('organizer',f'own folders / {len(done)} moved / {gone} hidden / {left} left')
    if not done and not gone:
        explorer(config.BASE)
        return 'My folders are tidy already.'+(f' I left {many(left)} that are in use.' if left else '')
    said = []
    if done:
        said.append(f'I sorted {many(len(done))}: {organizer.counted([(None,Path(b)) for _,b in done])}.')
    if left:
        said.append(f'{many(left)[:1].upper()+many(left)[1:]} stayed, because they are in use.')
    explorer(config.ROOTS[0] if done else config.BASE)
    return 'All tidy. '+' '.join(said)+' Say undo the tidying to put it back.'

def tidy_main():
    """The folder with Start.cmd. His six folders stay, and what lies loose beside them goes to the workspace."""
    done,left = organizer.carry(organizer.strays())
    organizer.veil(True)
    explorer(config.BASE)
    names = [n for n in organizer.CORE if (config.BASE/n).is_dir()]
    six = 'This is my main folder. Everything of mine is in '+', '.join(names[:-1])+' and '+names[-1]+', and those stay as they are, or I stop working.'
    if not done:
        return six+' There is nothing loose to sort.'
    return six+f' I sorted {many(len(done))} that lay beside them into my workspace: {organizer.counted([(None,Path(b)) for _,b in done])}.'+' Say undo the tidying to put it back.'

def tidy(folder,way,mine):
    moves = organizer.plan(folder,way,mine)
    done,left = organizer.carry(moves)
    activity.event('organizer',f'folder / {len(done)} moved / {left} left')
    explorer(folder)
    if not done:
        return f'{folder.name} is tidy already.' if not left else f'I could not move the files in {folder.name}, because they are in use.'
    return f'{folder.name or folder} is tidy, and open. I sorted {many(len(done))}: {organizer.counted([(None,Path(b)) for _,b in done])}.'+(f' {many(left)} stayed, because they are in use.' if left else '')+' Say undo the tidying to put it back.'

@jarvis_tool('organize_folder','Tidy a folder: sort its loose files into subfolders by type or by month. Without where: all of your own folders, at once. Never deletes, and can be undone. where can also be a full path, or main for the folder of Maya herself. Opens the folder afterwards.',
             schema(where=dict(type='string',minLength=1,maxLength=300),by=choice('type','month')),'low')
async def organize_folder(where='',by='type'):
    if where=='program':
        gone = await asyncio.to_thread(organizer.veil,True)
        return 'My Python folder is out of sight. Say show your program files to see it again.' if gone else 'It is hidden already. You only see my six folders and Start.cmd.'
    if where=='it':
        folder = learned.recent if learned.recent and learned.time.time()-learned.recent_at<900 else None
        if not folder:
            return await asyncio.to_thread(tidy_own)
    elif where=='main':
        return await asyncio.to_thread(tidy_main)
    elif learned.looks_like_path(where):
        folder = learned.local(where)
        if not folder:
            return f'There is no folder at {where}.'
    elif where:
        found,sure = await asyncio.to_thread(learned.find,where)
        if len(found)!=1 or sure<2:
            return f'I found no folder called {where}.' if not found else f'I found several folders called {where}. Open the right one first, and then say: organize it.'
        folder = found[0]
    else:
        return await asyncio.to_thread(tidy_own)
    folder = folder.resolve()
    if not folder.is_dir():
        return 'That is not a folder.'
    if organizer.same(folder,config.BASE.resolve()):
        return await asyncio.to_thread(tidy_own)
    way = next((w for p,w in await asyncio.to_thread(organizer.own) if organizer.same(p,folder)),'')
    if way:
        return await asyncio.to_thread(tidy,folder,by if by=='month' else way,True)
    why = await asyncio.to_thread(organizer.refuse,folder)
    if why:
        return why
    moves = await asyncio.to_thread(organizer.plan,folder,by)
    if not moves:
        await asyncio.to_thread(explorer,folder)
        return f'{folder.name or folder} is tidy already.'
    if organizer.parse(phrases.tidy(learned.said.get() or '')):
        # He named this folder himself, and it can be undone. Only what a model thinks of needs a question.
        return await asyncio.to_thread(tidy,folder,by,False)
    async def go(emit):
        return await asyncio.to_thread(tidy,folder,by,False)
    return eyes.propose(f'In {folder.name} I would sort {many(len(moves))}: {organizer.counted(moves)}. Nothing is deleted. Shall I?',go,'files')

@jarvis_tool('undo_organize','Put the files of the last tidying back where they were. program: only show the hidden program files again.',schema(what=choice('last','program')),'low')
async def undo_organize(what='last'):
    if what=='program':
        shown = await asyncio.to_thread(organizer.veil,False)
        return 'My hidden folders are visible again.' if shown else 'They are visible already.'
    return await asyncio.to_thread(organizer.undo)

def parse(text: str):
    return None

