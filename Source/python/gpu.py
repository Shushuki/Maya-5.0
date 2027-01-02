"""Graphics card readings on Windows: load, memory, temperature and clocks.

AMD's own driver library (atiadlxx.dll) comes first. It needs no administrator rights. What it does not give is read from
the Windows performance counters, by their English names, so a localised Windows works too. Nothing readable gives None.
"""
import ctypes as c
import os
import threading
import time

class Value(c.Structure):
    _fields_ = [('status',c.c_uint32),('number',c.c_double)]

class Entry(c.Structure):
    _fields_ = [('name',c.c_wchar_p),('value',Value)]

def counter(path,wait=0):
    """{instance: number} for one Windows counter. Rates need two samples, so they wait in between."""
    try:
        pdh = c.WinDLL('pdh')
        query,handle = c.c_void_p(),c.c_void_p()
        if pdh.PdhOpenQueryW(None,0,c.byref(query)):
            return {}
        try:
            if pdh.PdhAddEnglishCounterW(query,path,0,c.byref(handle)):
                return {}
            failed = pdh.PdhCollectQueryData(query)
            if wait:
                time.sleep(wait)
                failed = pdh.PdhCollectQueryData(query)
            if failed:
                return {}
            size,count = c.c_uint32(),c.c_uint32()
            args = (handle,0x200,c.byref(size),c.byref(count))
            pdh.PdhGetFormattedCounterArrayW(*args,None)
            if not size.value:
                return {}
            buf = c.create_string_buffer(size.value)
            if pdh.PdhGetFormattedCounterArrayW(*args,buf):
                return {}
            rows = c.cast(buf,c.POINTER(Entry))
            return {rows[i].name:rows[i].value.number for i in range(count.value) if rows[i].value.status in (0,1)}
        finally:
            pdh.PdhCloseQuery(query)
    except (OSError,AttributeError,ValueError):
        return {}

def gpu_load():
    engines = {}
    for name,number in counter(r'\GPU Engine(*)\Utilization Percentage',.65).items():
        key = name.partition('_luid_')[2]
        engines[key] = engines.get(key,0)+number
    return min(100,max(0,round(max(engines.values())))) if engines else None

def used():
    """Bytes of dedicated memory in use, on the card that uses most."""
    return max(counter(r'\GPU Adapter Memory(*)\Dedicated Usage').values(),default=None)

def total():
    """Bytes of dedicated memory according to the display driver's registry entry."""
    try:
        import winreg
        found = []
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}') as root:
            for n in range(12):
                try:
                    with winreg.OpenKey(root,f'{n:04d}') as key:
                        found.append(int(winreg.QueryValueEx(key,'HardwareInformation.qwMemorySize')[0]))
                except (OSError,TypeError,ValueError):
                    continue
        return max(found,default=None)
    except (ImportError,OSError):
        return None

class Adapter(c.Structure):
    _fields_ = [('size',c.c_int),('index',c.c_int),('udid',c.c_char*256),('bus',c.c_int),('device',c.c_int),('function',c.c_int),('vendor',c.c_int),
                ('name',c.c_char*256),('display',c.c_char*256),('present',c.c_int),('exist',c.c_int),('path',c.c_char*256),('path_ext',c.c_char*256),
                ('pnp',c.c_char*256),('screen',c.c_int)]

class Memory(c.Structure):
    _fields_ = [('size',c.c_longlong),('kind',c.c_char*256),('bandwidth',c.c_longlong),('hyper',c.c_longlong),('invisible',c.c_longlong),('visible',c.c_longlong)]

# Numbers from AMD's adl_defines.h. The first supported one counts.
SENSORS = dict(gpu=(19,),temp=(8,28),hot=(27,),clock=(1,),memory_clock=(2,),power=(73,23))
RANGE = dict(gpu=(0,100),temp=(1,130),hot=(1,130),clock=(0,6000),memory_clock=(0,6000),power=(0,1000))

class Radeon:
    """One open connection to AMD's driver library."""
    def __init__(self,dll=None,malloc=None):
        self.dll = dll or c.WinDLL(os.path.join(os.environ['SystemRoot'],'System32','atiadlxx.dll'))
        if malloc is None:
            grab = c.CDLL('msvcrt').malloc
            grab.restype,grab.argtypes = c.c_void_p,[c.c_size_t]
            malloc = c.CFUNCTYPE(c.c_void_p,c.c_int)(lambda size:grab(size))
        self.malloc = malloc          # must live as long as the connection
        self.context = c.c_void_p()
        self._ok(self.dll.ADL2_Main_Control_Create(self.malloc,1,c.byref(self.context)))
        count = c.c_int()
        self._ok(self.dll.ADL2_Adapter_NumberOfAdapters_Get(self.context,c.byref(count)))
        rows = (Adapter*max(1,count.value))()
        self._ok(self.dll.ADL2_Adapter_AdapterInfo_Get(self.context,rows,c.sizeof(rows)))
        cards = {}
        for row in rows:
            # The driver lists each card once per screen, and gives AMD's vendor number in decimal.
            if row.vendor in (1002,0x1002) and row.exist and row.bus not in cards:
                memory = Memory()
                size = memory.size if not self.dll.ADL2_Adapter_MemoryInfo2_Get(self.context,row.index,c.byref(memory)) else 0
                cards[row.bus] = max(0,size),row.index,row.name.decode(errors='replace').strip()
        if not cards:
            raise OSError('No Radeon card')
        # A processor with built-in graphics is listed too. The card has the most memory of its own.
        self.total,self.index,self.name = max(cards.values())

    def _ok(self,code):
        if code:
            raise OSError(f'AMD driver answered {code}')

    def read(self):
        log = (c.c_int*513)()
        self._ok(self.dll.ADL2_New_QueryPMLogData_Get(self.context,self.index,log))
        found = {}
        for key,numbers in SENSORS.items():
            low,high = RANGE[key]
            found[key] = next((log[2+2*n] for n in numbers if log[1+2*n] and low<=log[2+2*n]<=high),None)
        return found

_card = None          # Radeon, or False when there is none
_lock = threading.Lock()

def card():
    global _card
    with _lock:
        if _card is None:
            try:
                _card = Radeon()
            except (OSError,AttributeError,KeyError,ValueError):
                _card = False
        return _card

def reading():
    """gpu %, temp and hot in degrees, clock and memory_clock in MHz, power in watts, vram and vram_total in GB."""
    found = dict.fromkeys(SENSORS)
    radeon = card()
    if radeon:
        try:
            with _lock:
                found = radeon.read()
        except OSError:
            pass
    if found['gpu'] is None:
        found['gpu'] = gpu_load()
    size = radeon.total if radeon and radeon.total else total()
    dedicated = counter(r'\GPU Adapter Memory(*)\Dedicated Usage')
    adapter = max(dedicated,key=dedicated.get) if dedicated else None
    now = dedicated.get(adapter)
    shared = counter(r'\GPU Adapter Memory(*)\Shared Usage').get(adapter)
    found['gpu_shared'] = round(shared/2**30,2) if shared is not None else None
    found['vram_total'] = round(size/2**30,1) if size else None
    found['vram'] = round(now/2**30,1) if now is not None else None
    found['card'] = radeon.name if radeon else ''
    return found
