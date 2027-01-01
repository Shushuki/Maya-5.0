import time
import psutil
from registry import jarvis_tool,schema

@jarvis_tool('performance_agent','Diagnose slowdowns or prepare for gaming. Sample CPU, memory pressure and busiest processes. Read-only.',
             schema(),'low')
def performance_agent():
    processes = []
    for p in psutil.process_iter(['name','memory_info']):
        try:
            p.cpu_percent()
            # Copied now: the game watcher reads the same list and replaces what is in p.info.
            processes.append((p,p.info.get('name') or '',p.info.get('memory_info') or p.memory_info()))
        except psutil.Error:
            continue
    psutil.cpu_percent()
    time.sleep(.55)
    rows = []
    for p,name,used in processes:
        try:
            rows.append(dict(app=name,cpu=round(p.cpu_percent()/(psutil.cpu_count() or 1),1),
                             ram_mb=round(used.rss/1048576)))
        except (psutil.Error,AttributeError):
            continue
    mem = psutil.virtual_memory()
    return dict(cpu=psutil.cpu_percent(),ram=mem.percent,available_gb=round(mem.available/1073741824,1),
                by_cpu=sorted(rows,key=lambda r:r['cpu'],reverse=True)[:5],
                by_memory=sorted(rows,key=lambda r:r['ram_mb'],reverse=True)[:5])

def parse(text: str):
    return None

