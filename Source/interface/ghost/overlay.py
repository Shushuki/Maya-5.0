"""Ghost Mode: a small living light in the corner of the screen. Clicks go through it and it never takes the focus.
Started by plugins/noctilux_modes.py, which writes one [kind, data] per line. It closes when those lines end."""
import ctypes
import json
import math
import queue
import random
import sys
import threading
import time

CLEAR = '#07080d'
COLORS = dict(idle=('#9875ff','#38237e'),listening=('#65ffd5','#0f6a5a'),speaking=('#e8eaf4','#9875ff'),working=('#b79dff','#5210d8'),error=('#ff8414','#7a2a06'))
WORDS = dict(idle='',listening='Listening',speaking='',working='Thinking',error='Something went wrong')

def blend(a,b,k):
    return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-k)+int(b[i:i+2],16)*k):02x}' for i in (1,3,5))

class Light:
    def __init__(self):
        self.now = dict(state='Standing by',record=False,playing=False,mic=False)
        self.level = self.shown = self.wrong = self.turn = 0
        self.seen = time.monotonic()
        rnd = random.Random(7)
        self.dots = []
        for i in range(64):
            y = 1-2*(i+.5)/64
            r,a = math.sqrt(1-y*y),i*2.39996
            self.dots.append((r*math.cos(a),y,r*math.sin(a),rnd.random()))
    def take(self,kind,data):
        self.seen = time.monotonic()
        if kind=='level':
            self.level = max(self.level,min(1,float(data or 0)*1.7))
        elif kind=='error':
            self.wrong = self.seen+2.4
        elif kind in self.now:
            self.now[kind] = data
    def mode(self):
        n = self.now
        return 'error' if self.wrong>time.monotonic() else 'listening' if n['record'] else 'speaking' if n['playing'] else 'idle' if n['state']=='Standing by' else 'working'

def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    import tkinter as tk
    lines,light = queue.Queue(),Light()
    def read():
        for row in sys.stdin:
            try:
                lines.put(json.loads(row))
            except ValueError:
                pass
        lines.put(None)
    threading.Thread(target=read,daemon=True).start()
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.attributes('-topmost',True)
    root.attributes('-transparentcolor',CLEAR)
    root.attributes('-alpha',.85)
    scale = root.winfo_fpixels('1i')/96
    w,h,R = round(300*scale),round(110*scale),26*scale
    root.geometry(f'{w}x{h}+{root.winfo_screenwidth()-w-round(12*scale)}+{root.winfo_screenheight()-h-round(56*scale)}')
    canvas = tk.Canvas(root,width=w,height=h,bg=CLEAR,highlightthickness=0)
    canvas.pack()
    cx,cy = w-R*1.9,h/2
    dots = [canvas.create_oval(0,0,0,0,width=0) for _ in light.dots]
    words = canvas.create_text(cx-R*1.9,cy,anchor='e',font=('Segoe UI',11),fill='#e8eaf4')
    root.deiconify()
    root.update_idletasks()
    user = ctypes.windll.user32
    handle = user.GetParent(root.winfo_id()) or root.winfo_id()
    # Layered, transparent for the mouse, no taskbar button, never takes the focus
    user.SetWindowLongW(handle,-20,user.GetWindowLongW(handle,-20)|0x80000|0x20|0x80|0x8000000)
    size,color = 1.,list(COLORS['idle'])
    before = time.monotonic()
    def step():
        nonlocal size,color,before
        while not lines.empty():
            row = lines.get()
            if row is None:
                return root.destroy()
            light.take(*row)
        t = time.monotonic()
        dt,before = t-before,t
        mode = light.mode()
        light.shown += (light.level-light.shown)*.5
        light.level *= math.exp(-dt*6)
        aim = dict(idle=.8+.05*math.sin(t*1.1),listening=.68,speaking=.85,working=.9+.05*math.sin(t*5),error=.9)[mode]+light.shown*.5
        size += (aim-size)*min(1,dt*8)
        color = [blend(a,b,min(1,dt*6)) for a,b in zip(color,COLORS[mode])]
        light.turn += dt*(1.9 if mode=='working' else .35)
        ca,sa = math.cos(light.turn),math.sin(light.turn)
        for item,(x,y,z,k) in zip(dots,light.dots):
            X,Z = x*ca+z*sa,z*ca-x*sa
            far = R*size*(1+light.shown*.5*k)
            r = (1.1+1.5*(Z+1)/2)*scale*(1+light.shown*.5)
            canvas.coords(item,cx+X*far-r,cy+y*far-r,cx+X*far+r,cy+y*far+r)
            canvas.itemconfigure(item,fill=blend(color[1],color[0],(Z+1)/2))
        canvas.itemconfigure(words,text=WORDS[mode] or ('' if light.now['mic'] or mode!='idle' else 'Microphone off'))
        root.after(33 if mode!='idle' else 66,step)
    step()
    root.mainloop()

if __name__=='__main__':
    main()
