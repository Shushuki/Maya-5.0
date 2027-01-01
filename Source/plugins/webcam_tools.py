"""The open webcam, hand signs, and questions about what the user holds up. See webcam_vision."""
import asyncio
import webcam_vision as webcam
from registry import jarvis_tool,schema

FLAG = dict(type='boolean')

async def ready():
    """Opens the camera if needed. Returns a sentence when that did not work."""
    try:
        await webcam.open_camera()
    except webcam.Problem as exc:
        return str(exc)

@jarvis_tool('open_webcam','Open the webcam with a small live picture on the page, and follow hand signs.',schema(),'low')
async def open_webcam():
    if webcam.on():
        return 'The camera is already open.'
    trouble = await ready()
    if trouble:
        return trouble
    return 'I can see you.'+('' if webcam.MODEL.is_file() else ' Hand signs need Webcam-Setup.cmd once.')

@jarvis_tool('close_webcam','Close the webcam and stop watching.',schema(),'low')
async def close_webcam():
    return 'The camera is off.' if await webcam.close_camera() else 'The camera was not on.'

@jarvis_tool('what_am_i_holding','Look at what the user holds up or shows, in the webcam that is open now.',schema(question=dict(type='string',minLength=1,maxLength=500)),'low')
async def what_am_i_holding(question='What am I holding?'):
    try:
        return await webcam.look(question)
    except webcam.Problem as exc:
        return str(exc)

@jarvis_tool('keep_watching','on: keep looking through the webcam and tell the user when something new is in view. off: stop telling.',schema(['on'],on=FLAG),'low')
async def keep_watching(on):
    if not on:
        stopped = webcam.stop_watching()
        await webcam.show()
        return 'I stopped commenting. The camera is still on.' if stopped and webcam.on() else 'I was not commenting.'
    trouble = await ready()
    if trouble:
        return trouble
    webcam.start_watching()
    await webcam.show()
    return 'I keep watching, and tell you when something changes.'

@jarvis_tool('toggle_continuous_watch','Switch telling what changes in front of the webcam on, or off when it is on.',schema(),'low')
async def toggle_continuous_watch():
    return await keep_watching(not webcam.watching())

@jarvis_tool('set_hand_sign','Change what a hand sign in front of the webcam does, or how long to hold it. action is one of the fixed ones, or say: and a sentence.',
             schema(['sign'],sign=dict(type='string',enum=list(webcam.DEFAULT)),action=dict(type='string',minLength=2,maxLength=210),seconds=dict(type='number',minimum=.1,maximum=60)),'low')
async def set_hand_sign(sign,action=None,seconds=None):
    try:
        done,hold = await asyncio.to_thread(webcam.change,sign,action,seconds)
    except webcam.Problem as exc:
        return str(exc)
    name = webcam.NAMES[sign]
    if done=='off':
        return f'{name} does nothing now.'
    return f'{name}, held for {hold:g} second{"" if hold==1 else "s"}, now means: {webcam.meaning(done)}.'

@jarvis_tool('hand_signs','Show what the hand signs do, with the settings to change them. reset puts them back to how they were at first.',schema(reset=FLAG),'low')
async def hand_signs(reset=False):
    if reset:
        await asyncio.to_thread(webcam.reset)
    if webcam.host:
        await webcam.host.emit('signs',dict(webcam.signs(),open=not reset))
    if reset:
        return 'The hand signs do what they did at first.'
    return '. '.join(f'{webcam.NAMES[s]}: {webcam.meaning(a)}' for s,(a,_) in webcam.settings().items() if a!='off')+'. You can change them on the page.'

@jarvis_tool('gesture_mouse','Move the mouse pointer with a pinched hand in front of the webcam.',schema(['on'],on=FLAG),'low')
async def _disabled_gesture_mouse(on):
    if not on:
        if webcam.on():
            webcam.camera.mouse.on = False
            webcam.camera.mouse.reset()
        await webcam.show()
        return 'The gesture mouse is off.'
    if not webcam.MODEL.is_file():
        return webcam.SETUP
    trouble = await ready()
    if trouble:
        return trouble
    webcam.camera.mouse.on = True
    await webcam.show()
    return 'The gesture mouse is on. Pinch your thumb and index finger and move your hand. A short pinch clicks.'

@jarvis_tool('start_webcam_recording','Record the webcam to a video file, until the user says stop recording.',schema(),'low')
async def start_webcam_recording():
    try:
        return await webcam.start_recording()
    except webcam.Problem as exc:
        return str(exc)

@jarvis_tool('stop_webcam_recording','Stop recording the webcam and save the file.',schema(),'low')
async def stop_webcam_recording():
    return await webcam.stop_recording()

def parse(text: str):
    return None

