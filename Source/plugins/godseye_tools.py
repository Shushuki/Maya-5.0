"""God's Eye View by voice. See godseye.py."""
import godseye
from registry import jarvis_tool,schema
from result_link import Elsewhere

@jarvis_tool('gods_eye',"Open or close God's Eye View, the live 3D globe with planes, ships, satellites and weather.",schema(['on'],on=dict(type='boolean')),'low')
async def gods_eye(on):
    if not on:
        return "God's Eye is closed." if await godseye.close_eye() else "God's Eye was not open."
    try:
        return await godseye.open_eye()
    except (godseye.Problem,OSError) as exc:
        return str(exc)

@jarvis_tool('gods_eye_do',"Do something on the open globe of God's Eye View: fly to a place, zoom, layers, styles, tracking, time and questions about what it shows.",
             schema(['request'],request=dict(type='string',minLength=1,maxLength=500),maybe=dict(type='boolean')),'low')
async def gods_eye_do(request,maybe=False):
    try:
        said = await godseye.do(request,maybe)
    except godseye.Problem as exc:
        return str(exc)
    if said is None:
        raise Elsewhere()            # it was about something else after all
    return said

def parse(text: str):
    return None

