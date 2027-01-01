import asyncio
import importlib.util
import inspect
import json
import sys
import time
from contextvars import ContextVar
import activity
from jsonschema import Draft202012Validator
from config import PLUGINS
from result_link import Elsewhere

tools = {}
disabled = set()
# Risky tools the user may let run without a click. The value is the setting on a new installation.
# Everything else that is risky always asks.
CAN_RUN = {'web_search':True,'save_note':True,'weather':False,'inspect_view':True,'browser':False}
auto = set()
# These follow the setting of another tool: a search on a website, or writing a note.
WEB = ('shop_prices','show_picture','compare_items','price_card','brief_topic','video_summary','tiktok_stream','tiktok_who_is_live')
SAME = dict(dict.fromkeys(WEB,'web_search'),obsidian_append='save_note')
def allowed(name):
    """True when the user lets this tool run without a click."""
    name = SAME.get(name,name)
    return name in auto and name in CAN_RUN
busy_callback=ContextVar('busy_callback',default=None)
TOOL_LIMIT = 600                 # seconds. A tool that never answers must not hold the turn. A video takes minutes, so not less

# 'phone' while a sentence from the phone is handled. What acts on this PC, or looks at it, only works at the PC.
device = ContextVar('device',default='pc')
PC_ONLY = {'web_agent','stop_web_agent','continue_web_agent','analyze_media_file','gods_eye','start_webcam_recording','open_webcam','what_am_i_holding','keep_watching','toggle_continuous_watch','set_hand_sign','hand_signs','gesture_mouse','inspect_view','macro','drag_item','build_in_blender','change_blender_model','open_in_blender','blender_scene','build_simulation_or_3d','modify_simulation_or_3d','shell','clipboard','application','change_file','open_place','make_folder','organize_folder','undo_organize','firefox_page','firefox_url','google_result','open_site','play_game','gaming_mode','calendar_login','mail_login','mail_open','forget_everything','open_source','tiktok_stream','start_watching_demo','stop_watching_demo','replay_learned_task'}
class AtThePC(PermissionError):
    pass
def away(name=''):
    return device.get()=='phone' and (not name or name in PC_ONLY)

def available():
    return [v[0] for k,v in tools.items() if k not in disabled and not away(k) and k not in ('google_result','firefox_page')]

def catalog():
    return [dict(name=k,enabled=k not in disabled,risk=v[1],auto=(k in auto) if k in CAN_RUN and v[1]=='high' else None,description=v[0]['function']['description'])
            for k,v in tools.items()]
STRING = {'type':'string','minLength':1,'maxLength':2048}

def choice(*values):
    return {'type':'string','enum':list(values)}

def schema(required=(), **fields):
    return dict(type='object', properties=fields, required=list(required), additionalProperties=False)

def jarvis_tool(name, description, parameters, safety='high'):
    def add(fn):
        if name in tools or safety not in ('low','high'):
            raise ValueError(name)
        # What the function cannot do without, the model must fill in. Left out, it ended in a TypeError.
        must = [k for k,p in inspect.signature(fn).parameters.items() if p.default is p.empty and k in parameters.get('properties',{})]
        needed = list(dict.fromkeys([*parameters.get('required',[]),*must]))
        parameters_ = dict(parameters,required=needed)
        Draft202012Validator.check_schema(parameters_)
        spec = dict(type='function', function=dict(name=name,description=description,parameters=parameters_))
        tools[name] = spec, safety, fn
        return fn
    return add

def discover():
    for path in sorted(PLUGINS.glob('*.py')):
        key = 'jarvis_plugin_' + path.stem
        if key in sys.modules:
            continue
        spec = importlib.util.spec_from_file_location(key,path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        spec.loader.exec_module(module)
        if path.stem=='seizure_tracker':
            import one_record
            one_record.join(module)
            import quiet_answer
            quiet_answer.join(module)

class Declined(Exception):
    pass

async def execute(call, approve, log):
    name = call['name']
    label = name if name in tools else 'unknown'
    start = time.monotonic()
    status = 'completed'
    busy=busy_callback.get()
    if busy:
        busy(True)
    try:
        return await _execute(call,approve,log)
    except Declined:
        status = 'declined'
        raise
    except asyncio.CancelledError:
        status = 'cancelled'
        raise
    except Elsewhere:
        status = 'passed to model'
        raise
    except Exception as exc:
        status = 'failed / '+type(exc).__name__
        raise
    finally:
        if busy:
            busy(False)
        activity.event(label,status,round((time.monotonic()-start)*1000))

async def _execute(call, approve, log):
    name, args = call['name'], call['arguments']
    if name in disabled:
        raise PermissionError(name+' is disabled in Plugins.')
    if away(name):
        raise AtThePC('That only works at the PC, not from the phone.')
    if isinstance(args,str):
        args = json.loads(args)
    spec, risk, fn = tools[name]
    Draft202012Validator(spec['function']['parameters']).validate(args)
    inspect.signature(fn).bind(**args)
    if risk == 'high' and not await approve(name,args):
        raise Declined()
    if name in disabled:
        raise PermissionError('Plugin disabled')
    activity.event(name,'started')
    await log('Executing · '+name)
    try:
        async with asyncio.timeout(TOOL_LIMIT):         # not wait_for: that runs the tool as another task
            result = await (fn(**args) if inspect.iscoroutinefunction(fn) else asyncio.to_thread(fn,**args))
    except asyncio.TimeoutError:
        raise TimeoutError(name+' took too long')
    await log('Completed · '+name)
    return str(result)[:12000]
