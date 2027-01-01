import os
import subprocess
import time
from pathlib import Path
import psutil
from registry import jarvis_tool, schema, choice, STRING

APPS = {'notepad':'notepad.exe','calculator':'calc.exe','paint':'mspaint.exe',
        'firefox':str(Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Mozilla Firefox/firefox.exe')}

@jarvis_tool('application','Open or close an application. Close may affect every window and lose unsaved work.',
             schema(['action','app'],action=choice('open','close'),app=choice(*APPS)))
def app_control(action,app):
    target = APPS[app]
    if action == 'open':
        if app=='firefox':
            from firefox import open_tab
            return open_tab()
        if app!='firefox':
            target = str(Path(os.environ['SystemRoot'])/'System32'/target)
        return subprocess.Popen([target]).pid
    names = {Path(target).name.lower()}
    if app=='calculator':
        names.update(['calculatorapp.exe','calculator.exe'])
    count = 0
    for process in psutil.process_iter(['name']):
        if (process.info['name'] or '').lower() in names:
            process.terminate()
            count += 1
    return f'Termination requested for {count} processes'

@jarvis_tool('media','Adjust volume by steps or control playback.',
             schema(['key'],key=choice('volumeup','volumedown','volumemute','playpause','nexttrack','prevtrack'),
                    steps=dict(type='integer',minimum=1,maximum=15)),'low')
def media(key,steps=1):
    import pyautogui
    pyautogui.press(key,presses=steps,interval=.05)
    return 'Key sent'

@jarvis_tool('clipboard','Read or set Windows clipboard text',schema(['action'],action=choice('read','set'),text=STRING))
def clipboard(action,text=None):
    import pyperclip
    if action=='read':
        return pyperclip.paste()[:4000]
    pyperclip.copy(text)
    return 'Copied'

def pointer_move(dx,dy):
    """For the gesture mouse: the user's own hand moves the pointer. No tool, so no chatbot can call it."""
    from pynput.mouse import Controller
    Controller().move(dx,dy)

def pointer_click():
    from pynput.mouse import Button,Controller
    Controller().click(Button.left)

coord = dict(type='integer',minimum=-20000,maximum=20000)
def drag(x1,y1,x2,y2,seconds=.6):
    """Hold the left button from one place to the other. The button is always let go, also when something fails."""
    import pyautogui as gui
    gui.moveTo(x1,y1,duration=.15)
    gui.mouseDown(button='left')
    try:
        time.sleep(.12)
        # A first small step, because many programs only see a drag after the pointer has moved a little.
        gui.moveTo(x1+(x2>x1)*6-(x2<x1)*6,y1+(y2>y1)*6-(y2<y1)*6,duration=.08)
        gui.moveTo(x2,y2,duration=seconds)
        time.sleep(.15)
    finally:
        gui.mouseUp(button='left')

@jarvis_tool('drag_item','Drag something on the screen with the mouse, from one place to another in pixels: a puzzle piece, a slider, a card. After approval.',
             schema(['x1','y1','x2','y2'],x1=coord,y1=coord,x2=coord,y2=coord))
async def drag_item(x1,y1,x2,y2):
    import eyes
    return await eyes.drag_between((x1,y1),(x2,y2))

@jarvis_tool('macro','After approval gives 4 seconds to focus target. Click absolute coordinates, type ASCII or send a shortcut.',
             schema(['action'],action=choice('click','type','shortcut'),x=coord,y=coord,text=STRING,
                    keys=choice('ctrl+a','ctrl+c','ctrl+v','ctrl+s','ctrl+z','alt+tab','enter','tab')))
def macro(action,x=None,y=None,text=None,keys=None):
    import pyautogui as gui
    time.sleep(4)
    if action=='click' and None not in (x,y):
        gui.click(x,y)
    elif action=='type' and text and text.isascii() and text.isprintable():
        gui.write(text,interval=.015)
    elif action=='shortcut' and keys:
        gui.hotkey(*keys.split('+'))
    else:
        raise ValueError('Missing coordinates, ASCII text or shortcut')
    return 'Input sent'

@jarvis_tool('shell','Run one allowlisted read-only Windows diagnostic. No free-form shell.',
             schema(['command'],command=choice('hostname','whoami','ipconfig')))
def diagnostic(command):
    exe = Path(os.environ['SystemRoot'])/'System32'/(command+'.exe')
    return subprocess.check_output([str(exe)],timeout=10,creationflags=subprocess.CREATE_NO_WINDOW).decode(errors='replace')

def parse(text: str):
    return None

