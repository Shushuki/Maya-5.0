"""Optional add-on for Blender: lets Jarvis build in the Blender window that is open.

Blender-Setup.cmd installs it. By hand: Edit, Preferences, Add-ons, Install from Disk, choose this file, and fill in the jarvis folder.
It listens only on this PC (127.0.0.1), only after you press Start, and only to who knows the key in the jarvis folder. Every program is
read first: it may build, but not open files, use the network, start programs or delete your own objects. One Ctrl+Z takes a model away.
"""
bl_info = dict(name='Jarvis',author='Jarvis',version=(1,0,0),blender=(3,6,0),location='3D Viewport > Sidebar (N) > Jarvis',description='Lets Jarvis build in this window',category='3D View')

import hashlib
import hmac
import importlib.util
import json
import queue
import secrets
import socket
import threading
import time
from pathlib import Path
import bpy

HELLO = b'JARVIS-BLENDER-1'
LARGEST = 400_000
state = dict(server=None,key=b'',side=None,port=9876,said='')
jobs = queue.Queue()

def read_line(s,limit=200):
    line = b''
    while not line.endswith(b'\n'):
        c = s.recv(1)
        if not c or len(line)>=limit:
            return b''
        line += c
    return line

def serve(server,key):
    """In a thread of its own. It never touches Blender: that happens in pump(), in the main thread."""
    while state['server'] is server:
        try:
            s,_ = server.accept()
        except OSError:
            return
        with s:
            try:
                s.settimeout(10)
                once = secrets.token_hex(16).encode()
                s.sendall(HELLO+b' '+once+b'\n')
                head = read_line(s).split()
                if len(head)!=2 or not head[1].isdigit() or int(head[1])>LARGEST:
                    continue
                body = b''
                while len(body)<int(head[1]):
                    part = s.recv(65536)
                    if not part:
                        break
                    body += part
                if not hmac.compare_digest(head[0],hmac.new(key,b'ask'+once+body,hashlib.sha256).hexdigest().encode()):
                    continue
                ask = json.loads(body)
                if ask.get('what')=='ping':
                    answer = dict(ok=True)
                elif ask.get('what')=='run':
                    done = dict(ready=threading.Event(),out=None)
                    jobs.put((str(ask.get('code','')),str(ask.get('title','Model'))[:60],done))
                    done['ready'].wait(170)
                    answer = done['out'] or dict(ok=False,error='busy',say='Blender is busy. Try again in a moment.')
                    done['late'] = True
                else:
                    answer = dict(ok=False,error='unknown request')
                back = json.dumps(answer).encode('utf-8')
                s.sendall(hmac.new(key,b'answer'+once+back,hashlib.sha256).hexdigest().encode()+b' '+str(len(back)).encode()+b'\n'+back)
            except (OSError,ValueError,AttributeError):
                continue

def pump():
    """Blender calls this again and again, in its main thread."""
    if not state['server']:
        return None
    try:
        code,title,done = jobs.get_nowait()
    except queue.Empty:
        return .25
    if not done.get('late'):
        try:
            done['out'] = state['side'].live(code,title)
        except Exception as exc:
            done['out'] = dict(ok=False,error=type(exc).__name__+': '+str(exc)[:300])
        done['ready'].set()
    return .25

def stop():
    server,state['server'] = state['server'],None
    if server:
        server.close()

def start(folder,port):
    folder = Path(folder)
    side = folder/'python'/'blender_side.py'
    key = folder.parent/'Data'/'blender_bridge.key'
    if not side.is_file():
        return 'Choose the jarvis folder in the settings of this add-on.'
    try:
        state['key'] = bytes.fromhex(key.read_text(encoding='ascii').strip())
    except (OSError,ValueError):
        state['key'] = b''
    if len(state['key'])<16:
        return 'Run Blender-Setup.cmd in the jarvis folder first.'
    spec = importlib.util.spec_from_file_location('jarvis_blender_side',side)
    state['side'] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(state['side'])
    stop()
    server = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
        server.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
    try:
        server.bind(('127.0.0.1',port))
        server.listen(2)
    except OSError:
        server.close()
        return f'Port {port} is in use. Is another Blender already listening?'
    state['server'] = server
    threading.Thread(target=serve,args=(server,state['key']),daemon=True).start()
    if not bpy.app.timers.is_registered(pump):
        bpy.app.timers.register(pump,persistent=True)
    return ''

class JarvisSettings(bpy.types.AddonPreferences):
    bl_idname = __name__
    folder: bpy.props.StringProperty(name='Jarvis folder',subtype='DIR_PATH')
    port: bpy.props.IntProperty(name='Port',default=9876,min=1024,max=65535)
    def draw(self,context):
        self.layout.prop(self,'folder')
        self.layout.prop(self,'port')

class JARVIS_OT_switch(bpy.types.Operator):
    bl_idname,bl_label,bl_description = 'jarvis.switch','Start or stop','Let Jarvis build in this window, or stop that'
    def execute(self,context):
        if state['server']:
            stop()
            return {'FINISHED'}
        p = context.preferences.addons[__name__].preferences
        wrong = start(bpy.path.abspath(p.folder),p.port)
        if wrong:
            self.report({'ERROR'},wrong)
            return {'CANCELLED'}
        return {'FINISHED'}

class JARVIS_PT_panel(bpy.types.Panel):
    bl_idname,bl_label,bl_space_type,bl_region_type,bl_category = 'JARVIS_PT_panel','Jarvis','VIEW_3D','UI','Jarvis'
    def draw(self,context):
        on = bool(state['server'])
        self.layout.label(text='Jarvis may build here' if on else 'Jarvis is not connected')
        self.layout.operator('jarvis.switch',text='Stop' if on else 'Start',icon='PAUSE' if on else 'PLAY')
        if on:
            self.layout.label(text='Say: make a chair in my open Blender')

CLASSES = (JarvisSettings,JARVIS_OT_switch,JARVIS_PT_panel)
def register():
    for c in CLASSES:
        bpy.utils.register_class(c)

def unregister():
    stop()
    if bpy.app.timers.is_registered(pump):
        bpy.app.timers.unregister(pump)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
