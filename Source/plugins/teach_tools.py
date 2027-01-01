import tasks
import teach_mode
import visual
from registry import jarvis_tool,schema

SHORT = dict(type='string',minLength=1,maxLength=60)

@jarvis_tool('start_watching_demo','Watch the mouse and keyboard while the user shows a task once.',schema(title=SHORT),'low')
async def start_watching_demo(title=''):
    return await teach_mode.begin(title)

@jarvis_tool('stop_watching_demo','Stop watching and keep the task, or throw it away.',schema(discard=dict(type='boolean')),'low')
async def stop_watching_demo(discard=False):
    if discard:
        done = await teach_mode.cancel()
        await visual.close(-7)
        return 'Thrown away. I kept nothing.' if done else 'I was not watching.'
    return await teach_mode.stop()

@jarvis_tool('replay_learned_task','Do a learned task again with new details. Asks first, and again before every final click.',
             schema(details=dict(type='string',minLength=1,maxLength=400),task=SHORT,resume=dict(type='boolean')),'low')
async def replay_learned_task(details='',task='',resume=False):
    return await (teach_mode.resume() if resume else teach_mode.again(details,task))

@jarvis_tool('list_learned_tasks','Name the tasks that the user showed.',schema(),'low')
async def list_learned_tasks():
    rows = tasks.skills()
    if not rows:
        return 'I have not learned a task yet. Say: watch me do this.'
    await teach_mode.show('learned',rows[-1])
    return f"I know {teach_mode.listed([r['title'] for r in rows[-8:]])}. The newest one is on the page."

@jarvis_tool('forget_learned_task','Delete one learned task.',schema(['task'],task=SHORT),'low')
async def forget_learned_task(task):
    found = tasks.skill(task,exact=True)
    if not found:
        return 'I have not learned that.'
    tasks.delete_skill(found['id'])
    await visual.close(-7)
    return f"I forgot {found['title']}."

def parse(text: str):
    return None

