import brains
from registry import jarvis_tool,schema

@jarvis_tool('switch_brain','Change the local model that thinks: fast, heavy, uncensored, standard, or the name of a model in Ollama.',schema(['name'],name=dict(type='string',minLength=2,maxLength=100)),'low')
async def switch_brain(name):
    return await brains.switch(name)

@jarvis_tool('which_brain','Which local model thinks now, and which others are ready.',schema(),'low')
async def which_brain():
    return await brains.which()

def parse(text: str):
    return None

