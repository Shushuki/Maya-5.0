"""Jarvis Live Bridge: an add-on for Blender 3.6 to 5.x. You watch Jarvis build, change and light a model in the window that is open.

Jarvis starts Blender with it by himself, so installing is not needed. To use it in a Blender that you opened yourself: Blender-Setup.cmd installs it,
or Edit, Preferences, Add-ons, Install from Disk. Then press N in the 3D Viewport, open the Jarvis tab and press Start Jarvis Live Bridge.

It listens on this PC only (127.0.0.1:9876). The requests are JSON, such as {"action":"exec_steps","steps":["...","..."]}. Each one is signed with a key
from the jarvis folder, because every program and website on a PC can reach such a port. The steps are read before they run (python/blender_side.py).
"""
bl_info = dict(name='Jarvis Live Bridge',author='Jarvis',version=(2,0,0),blender=(3,6,0),location='3D Viewport > Sidebar (N) > Jarvis',description='Watch Jarvis build in this window',category='3D View')

import hashlib
import hmac
import importlib.util
import json
import queue
import secrets
import socket
import sys
import threading
from pathlib import Path
import bpy

HELLO = b'JARVIS-BLENDER-2'
LARGEST = 400_000
WAIT = 1800                           # a picture with Cycles can take long
state = dict(server=None,engine=None,running=None,installed=True)
jobs = queue.Queue()

def read_line(s,limit=200):
    line = b''
    while not line.endswith(b'\n'):
        c = s.recv(1)
        if not c or len(line)>=limit:
            return b''
        line += c
    return line

def talk(s,key):
    """One request, in a thread of its own. It never touches Blender: that happens in pump(), in the main thread."""
    with s:
        try:
            s.settimeout(10)
            once = secrets.token_hex(16).encode()
            s.sendall(HELLO+b' '+once+b'\n')
            head = read_line(s).split()
            if len(head)!=2 or not head[1].isdigit() or int(head[1])>LARGEST:
                return
            body = b''
            while len(body)<int(head[1]):
                part = s.recv(65536)
                if not part:
                    return
                body += part
            if not hmac.compare_digest(head[0],hmac.new(key,b'ask'+once+body,hashlib.sha256).hexdigest().encode()):
                return
            ask = json.loads(body)
            if not isinstance(ask,dict):
                return
            job = dict(ask=ask,ready=threading.Event(),answer=None,late=False)
            jobs.put(job)
            if not job['ready'].wait(WAIT):
                job['late'] = True
            back = json.dumps(job['answer'] or dict(ok=False,say='Blender did not get ready.')).encode('utf-8')
            s.sendall(hmac.new(key,b'answer'+once+back,hashlib.sha256).hexdigest().encode()+b' '+str(len(back)).encode()+b'\n'+back)
        except (OSError,ValueError):
            return

def serve(server,key):
    while state['server'] is server:
        try:
            s,_ = server.accept()
        except OSError:
            return
        threading.Thread(target=talk,args=(s,key),daemon=True).start()

def pump():
    """Blender calls this in its main thread. It does one small step and says when it wants to be called again, so the window never freezes for long."""
    if not state['server'] and not state['running']:
        return None
    now = state['running']
    if not now:
        try:
            job = jobs.get_nowait()
        except queue.Empty:
            return .1
        if job['late']:
            return .02
        now = state['running'] = (job,state['engine'].job(job['ask']))
    job,steps = now
    try:
        return max(.01,float(next(steps)))
    except StopIteration:
        job['answer'] = state['engine'].answer
    except Exception as exc:
        job['answer'] = dict(ok=False,error=type(exc).__name__+': '+str(exc)[:300])
    state['running'] = None
    job['ready'].set()
    return .02

def stop():
    server,state['server'] = state['server'],None
    if server:
        server.close()

def folder_of():
    """The jarvis folder: this file is in its setup folder, or the settings of the add-on say where it is."""
    here = Path(__file__).resolve().parent.parent
    if (here/'python'/'blender_side.py').is_file():
        return here
    addon = bpy.context.preferences.addons.get(__name__)
    text = addon.preferences.folder if addon and addon.preferences else ''
    return Path(bpy.path.abspath(text)) if text else here

def start(port=9876):
    """'' when it listens, else what is wrong."""
    folder = folder_of()
    side = folder/'python'/'blender_side.py'
    if not side.is_file():
        return 'Choose the jarvis folder in the settings of this add-on.'
    try:
        key = bytes.fromhex((folder.parent/'Data'/'blender_bridge.key').read_text(encoding='ascii').strip())
    except (OSError,ValueError):
        key = b''
    if len(key)<16:
        return 'Start Jarvis once and say: make a cup in Blender. Then this works too.'
    spec = importlib.util.spec_from_file_location('jarvis_blender_side',side)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    stop()
    server = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
        server.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
    try:
        server.bind(('127.0.0.1',port))
        server.listen(4)
    except OSError:
        server.close()
        return f'Port {port} is in use. Another Blender window is already connected to Jarvis.'
    state.update(server=server,engine=module.Live(bpy,str(folder/'docs'/'workspace'/'Exports_3D')))
    threading.Thread(target=serve,args=(server,key),daemon=True).start()
    if not bpy.app.timers.is_registered(pump):
        bpy.app.timers.register(pump,persistent=True)
    return ''

class JarvisSettings(bpy.types.AddonPreferences):
    bl_idname = __name__
    folder: bpy.props.StringProperty(name='Jarvis folder',subtype='DIR_PATH')
    port: bpy.props.IntProperty(name='Port',default=9876,min=1024,max=65535)
    automatic: bpy.props.BoolProperty(name='Start with Blender',default=False)
    def draw(self,context):
        for name in ('folder','port','automatic'):
            self.layout.prop(self,name)

def chosen_port():
    addon = bpy.context.preferences.addons.get(__name__)
    return addon.preferences.port if addon and addon.preferences else state.get('port',9876)

class JARVIS_OT_switch(bpy.types.Operator):
    bl_idname = 'jarvis.live_bridge'
    bl_label = 'Start or stop the Jarvis Live Bridge'
    bl_description = 'Let Jarvis build in this window, or stop that'
    def execute(self,context):
        if state['server']:
            stop()
            return {'FINISHED'}
        wrong = start(chosen_port())
        if wrong:
            self.report({'ERROR'},wrong)
            return {'CANCELLED'}
        return {'FINISHED'}

class JARVIS_PT_panel(bpy.types.Panel):
    bl_idname = 'JARVIS_PT_live_bridge'
    bl_label = 'Jarvis Live Bridge'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Jarvis'
    def draw(self,context):
        on = bool(state['server'])
        self.layout.label(text='Jarvis is building' if state['running'] else 'Connected to Jarvis' if on else 'Not connected')
        self.layout.operator('jarvis.live_bridge',text='Stop' if on else 'Start Jarvis Live Bridge',icon='PAUSE' if on else 'PLAY')
        if on:
            self.layout.label(text='Say: make a dragon in Blender')

def register():
    if state['installed']:
        bpy.utils.register_class(JarvisSettings)
    bpy.utils.register_class(JARVIS_OT_switch)
    bpy.utils.register_class(JARVIS_PT_panel)
    addon = bpy.context.preferences.addons.get(__name__)
    if addon and addon.preferences and addon.preferences.automatic:
        # A moment later: Blender is still starting now
        def later():
            start(addon.preferences.port)
        bpy.app.timers.register(later,first_interval=1)

def unregister():
    stop()
    if bpy.app.timers.is_registered(pump):
        bpy.app.timers.unregister(pump)
    bpy.utils.unregister_class(JARVIS_PT_panel)
    bpy.utils.unregister_class(JARVIS_OT_switch)
    if state['installed']:
        bpy.utils.unregister_class(JarvisSettings)

def opened_by_jarvis():
    """blender --python jarvis_live_bridge.py -- --port 9876"""
    port = int(sys.argv[sys.argv.index('--port')+1]) if '--port' in sys.argv else 9876
    module = sys.modules.get('jarvis_live_bridge') if bpy.context.preferences.addons.get('jarvis_live_bridge') else None
    if not module:
        # Loaded as a real module, so it stays when Blender is done with this start-up script
        spec = importlib.util.spec_from_file_location('jarvis_live_bridge',Path(__file__).resolve())
        module = importlib.util.module_from_spec(spec)
        sys.modules['jarvis_live_bridge'] = module
        spec.loader.exec_module(module)
        module.state.update(port=port,installed=False)
        module.register()
    module.begin_soon(port)

def begin_soon(port):
    view = bpy.context.preferences.view
    splash = view.show_splash
    view.show_splash = False              # the welcome picture would stand in front of the model
    def begin():
        view.show_splash = splash
        wrong = start(port)
        if wrong:
            print('Jarvis Live Bridge:',wrong)
    bpy.app.timers.register(begin,first_interval=.6)

if __name__=='__main__':
    opened_by_jarvis()
