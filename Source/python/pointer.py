"""A yellow frame on the screen for a few seconds. Clicks go through it. Started as its own process by eyes.py."""
import ctypes
import sys

def main(x,y,w,h,seconds):
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    import tkinter as tk
    pad = 8
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.attributes('-topmost',True)
    root.attributes('-transparentcolor','#010203')
    root.geometry(f'{w+2*pad}x{h+2*pad}+{x-pad}+{y-pad}')
    canvas = tk.Canvas(root,width=w+2*pad,height=h+2*pad,bg='#010203',highlightthickness=0)
    canvas.pack()
    frame = canvas.create_rectangle(3,3,w+2*pad-3,h+2*pad-3,outline='#ffc400',width=5)
    root.deiconify()
    root.update_idletasks()
    user = ctypes.windll.user32
    handle = user.GetParent(root.winfo_id()) or root.winfo_id()
    # Layered, transparent for the mouse, no taskbar button, never takes the focus
    user.SetWindowLongW(handle,-20,user.GetWindowLongW(handle,-20)|0x80000|0x20|0x80|0x8000000)
    def blink(n=0):
        canvas.itemconfigure(frame,outline=('#ffc400','#fff3b0')[n%2])
        root.after(350,blink,n+1)
    blink()
    root.after(int(seconds*1000),root.destroy)
    root.mainloop()

if __name__=='__main__':
    main(*(int(float(v)) for v in sys.argv[1:6]))
