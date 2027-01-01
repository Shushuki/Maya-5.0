import json
import sandbox
from registry import jarvis_tool,schema

@jarvis_tool('run_program','Run a small program that Maya wrote. Sealed off: no internet, no files.',
             schema(['purpose','code'],purpose=dict(type='string',minLength=1,maxLength=300),code=dict(type='string',minLength=1,maxLength=8000),data=dict(type='string',maxLength=40000)))
async def run_program(purpose,code,data='{}'):
    return await sandbox.run(code,json.loads(data))

def parse(text: str):
    return None

