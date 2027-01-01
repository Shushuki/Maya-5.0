"""Finding, opening, making and remembering folders. The memory itself is in learned.py."""
import re
import sys
from pathlib import Path
import learned
import memory
import registry
import vault
from registry import jarvis_tool,schema,choice

NAME = dict(type='string',minLength=1,maxLength=300)
OFF = 'My memory is switched off, so I did not save that. You can turn it on in the Memory panel.'

@jarvis_tool('save_memory','Remember something across conversations. folders and files: a short name as key and the full path as value, when you made it or the user said where it is. '
             'preferences: a lasting wish of the user in his own words. rules: which files belong in which folder, key such as .stl, value the folder name. workflows: key the sentence, value the commands with | between them.',
             schema(['category','key','value'],category=choice('folders','files','preferences','rules','workflows'),key=dict(type='string',minLength=1,maxLength=80),value=dict(type='string',minLength=1,maxLength=1500)),'low')
def save_memory(category,key,value):
    if not memory.on:
        return OFF
    if category in ('folders','files') and not learned.local(value) and not learned.looks_like_path(value):
        # "My invoices folder is in Documents": the folder in there, or that place itself.
        places,sure = learned.find(value)
        if len(places)!=1 or sure<2:
            return f'I could not tell which folder {value} is. Say the full path, or open it once by name and I remember it.'
        inner,_ = learned.search(key,category=='files',places[0],3)
        if category=='files' and not inner:
            return f'I found no file called {key} in {places[0].name}.'
        value = str(inner[0] if len(inner)==1 else places[0])
    try:
        old,kept = learned.save(category,key,value,learned.said.get() or None)
    except ValueError as exc:
        return str(exc)
    if category=='preferences':
        return 'I will keep that in mind from now on: '+kept+'.'
    if category=='rules':
        what = learned.rule_key(key)
        what = 'files with '+what[5:]+' in the name' if what.startswith('name:') else what[5:].replace('_',' ').lower() if what.startswith('kind:') else what+' files'
        return f'Learned. When I organise a folder, {what} go in {kept}'+(f', no longer in {old}' if old else '')+'.'
    if category=='workflows':
        steps = kept.split(' | ')
        return f'Learned. When you say {key}, I '+('do this: ' if len(steps)==1 else f'do these {len(steps)} things: ')+'; '.join(f'{n}, {s}' if len(steps)>1 else s for n,s in enumerate(steps,1))+'.'+(' That replaces the old one.' if old else '')
    return f'I will remember that {key} is {learned.where(kept)}.'+(' That replaces the old place.' if old else '')

@jarvis_tool('open_place','Find a folder or file on this PC by its name and open it. Looks in the memory first, then in the usual folders, and remembers where it was. only_say tells the place without opening it.',
             schema(['name'],name=NAME,kind=choice('folder','file'),only_say=dict(type='boolean'),number=dict(type='integer',minimum=1,maximum=5)),'low')
def open_place(name,kind='folder',only_say=False,number=None):
    file = kind=='file'
    exact = learned.local(name)
    if number:
        if not learned.choices or number>len(learned.choices['found']):
            return 'I have no list to choose from now. Ask me for the folder again.'
        name,found,sure = learned.choices['name'],[learned.choices['found'][number-1]],4
    elif exact:
        found,sure,name = [exact],4,''
    elif learned.looks_like_path(name):
        return f'There is nothing at {name}.'
    else:
        found,sure = learned.find(name,file)
    if not found:
        return f'I found no {kind} called {name}, not in my memory and not in your usual folders. Tell me where it is, and I will remember it.'
    if len(found)>1:
        return learned.ask_which(name,found)
    learned.choices = None
    path = found[0]
    place = learned.where(path)
    def learn():
        if name and memory.on and learned.known(name,file)!=path:
            learned.put('files' if path.is_file() else 'folders',re.sub(r'^(?:my|the|our) ','',name,flags=re.I),str(path))
    if sure==1:
        import eyes
        async def run(emit):
            learn()
            learned.now_at(path)
            learned.show(path)
            return f'Opening {place}.'
        return eyes.propose(f'I found no {name}, but there is {place}. Shall I open that?',run,'files')
    learn()
    learned.now_at(path)
    if only_say:
        return f'It is here: {path}.'
    return f'Opening {place}.' if learned.show(path) else f'I show {place} in its folder. I do not run that kind of file.'

BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

@jarvis_tool('make_folder','Make one new, empty folder. where is the name or full path of the folder it goes in: desktop, documents and so on. Without where it goes in the workspace. The path is remembered.',
             schema(['name'],name=dict(type='string',minLength=1,maxLength=80),where=NAME))
def make_folder(name,where=''):
    name = learned.line(BAD.sub(' ',name)).rstrip(' .')
    if not name or Path(name).is_reserved():
        raise ValueError('That is not a name Windows accepts for a folder.')
    if where:
        up = learned.local(where)
        if not up:
            places,sure = learned.find(where)
            if len(places)!=1 or sure<3:
                return f'I could not tell which folder {where} is, so I made nothing.'
            up = places[0]
    else:
        up = learned.config.ROOTS[0]
    if not up.is_dir():
        return f'{up.name} is not a folder, so I made nothing.'
    path = up/name
    if path.is_dir():
        learned.created(path,name)
        return f'There already is a folder {learned.where(path)}. I remember where it is.'
    path.mkdir()
    learned.created(path,name,True)
    learned.now_at(path)
    return f'I made the folder {learned.where(path)}.'+(' I will remember where it is.' if memory.on else '')

def parse(text: str):
    return None

