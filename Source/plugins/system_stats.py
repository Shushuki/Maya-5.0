import time
import psutil
import gpu
from config import env
from registry import jarvis_tool,schema,choice

HOT,FULL = 85,14.5       # degrees and GB
mine = []                # (model, GB) that Jarvis keeps on the graphics card now

def own():
    """How much of the memory is Jarvis himself."""
    if not mine:
        return ''
    return f"{number(sum(size for _,size in mine))} gigabytes of that {'are' if len(mine)>1 else 'is'} my own {'models, which stay loaded so I answer fast' if len(mine)>1 else 'model, which stays loaded so I answer fast'}. Gaming profiles can change which model stays loaded."

def snapshot():
    """Numbers for the meters on the page."""
    battery = psutil.sensors_battery()
    return dict(cpu=psutil.cpu_percent(interval=.1),ram=psutil.virtual_memory().percent,
                battery=battery.percent if battery else None)

def warnings(info):
    """{'temp': sentence, 'vram': sentence} for what is too high now."""
    found = {}
    if (info.get('temp') or 0)>HOT:
        found['temp'] = f"The graphics card is at {info['temp']} degrees. That is warmer than it should be. Check the fans and the airflow."
    if (info.get('vram') or 0)>FULL and (info.get('gpu_shared') or 0)>=1:
        found['vram'] = f"Graphics memory is nearly full, at {number(info['vram'])} gigabytes. "+(own() or 'Close a program or a game to free some.')
    return found

class Watch:
    """Warns once, and again only after half an hour. Two readings in a row, so one odd number says nothing."""
    def __init__(self):
        self.seen,self.told = {},{}
    def check(self,info,now=None):
        now = time.time() if now is None else now
        high = warnings(info)
        self.seen = {k:self.seen.get(k,0)+1 for k in high}
        due = [k for k in high if self.seen[k]>=2 and now-self.told.get(k,-1e9)>1800]
        self.told.update(dict.fromkeys(due,now))
        return [(k,high[k]) for k in due]

def number(n):
    return f'{n:.1f}'.removesuffix('.0')

def processes(top=3):
    """The programs that use most of the processor, with their memory. Processes of one program are added up."""
    rows = {}
    running = []
    for p in psutil.process_iter(['name']):
        try:
            p.cpu_percent()
            running.append(p)
        except psutil.Error:
            continue
    time.sleep(.6)
    for p in running:
        try:
            name = (p.info['name'] or '').removesuffix('.exe')
            if p.pid and name and name.lower() not in ('system idle process','system'):
                cpu,size = rows.get(name,(0,0))
                rows[name] = cpu+p.cpu_percent()/(psutil.cpu_count() or 1),size+p.memory_info().rss
        except psutil.Error:
            continue
    return sorted(((n,round(cpu),size/2**30) for n,(cpu,size) in rows.items()),key=lambda r:(r[1],r[2]),reverse=True)[:top]

def graphics(info):
    if not any(info.get(k) is not None for k in ('gpu','temp','vram')):
        return 'I cannot read the graphics card.'
    parts = []
    if info.get('gpu') is not None:
        parts.append(f"working at {info['gpu']} percent")
    if info.get('temp') is not None:
        parts.append(f"at {info['temp']} degrees")
    text = 'The graphics card is '+' and '.join(parts)+'.' if parts else ''
    if info.get('vram') is not None:
        text += f" It uses {number(info['vram'])}"+(f" of {number(info['vram_total'])}" if info.get('vram_total') else '')+' gigabytes of memory.'+(' '+own() if mine and info['vram']<=FULL else '')
    if info.get('clock'):
        text += f" The clock runs at {number(info['clock']/1000)} gigahertz."
    return text.strip()

@jarvis_tool('system_stats','How this PC is doing. all: processor, memory, disk and graphics card. gpu: temperature, load, memory and clock of the graphics card. disk: free space. processes: the three busiest programs.',
             schema(about=choice('all','gpu','disk','processes')),'low')
def stats(about='all'):
    if about=='processes':
        rows = processes()
        return 'The busiest programs are '+', '.join(f'{n} with {cpu} percent and {number(size)} gigabytes' for n,cpu,size in rows)+'.' if rows else 'I cannot read the running programs.'
    disk = psutil.disk_usage(env('SystemDrive','/')+('\\' if env('SystemDrive') else ''))
    space = f'The disk has {round(disk.free/2**30)} of {round(disk.total/2**30)} gigabytes free.'
    if about=='disk':
        return space
    card = gpu.reading()
    high = ' '.join(warnings(card).values())
    if about=='gpu':
        return (graphics(card)+' '+high).strip()
    now = snapshot()
    text = f"The processor is at {round(now['cpu'])} percent and memory at {round(now['ram'])} percent. "
    if now['battery'] is not None:
        text += f"The battery is at {round(now['battery'])} percent. "
    return ' '.join(x for x in (text.strip(),graphics(card),space,high) if x)

def parse(text: str):
    return None

