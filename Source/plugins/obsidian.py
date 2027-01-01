import vault
import learned
from registry import jarvis_tool,schema,choice,STRING

@jarvis_tool('obsidian_append','Add one line with the time to the Daily Note of today in Obsidian. Only when the user asks to write something down there.',
             schema(text=dict(type='string',minLength=1,maxLength=2000)))
def obsidian_append(text=''):
    if not text.strip():
        return 'Say quick note, and then what I should write.'
    learned.created(vault.append(text[:1].upper()+text[1:]),'daily note')
    return 'Noted in '+('Obsidian' if vault.config.vault() else 'your notes')+'.'

@jarvis_tool('obsidian_search','Read the Daily Note of today or yesterday, or search all Obsidian notes for words.',schema(query=STRING,day=choice('today','yesterday')),'low')
def obsidian_search(query='',day='today'):
    return vault.search(query) if query.strip() else vault.read_day(day)

def parse(text: str):
    return None

