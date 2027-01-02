"""Owner-triggered discovery and reversible import of an authorized Cubism export."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]/'avatar'
spec = importlib.util.spec_from_file_location('avatar_setup',ROOT/'setup_openllm.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)
SLOTS = dict(mouth='MouthOpenY',left='EyeLOpen',right='EyeROpen',head='AngleX',
             pitch='AngleY',tilt='AngleZ',body='BodyAngleX',gaze='EyeBallX',breath='Breath')


def folders():
    for var in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
        if os.getenv(var):
            base=Path(os.environ[var])
            for app in (base/'Steam/steamapps/common/VTube Studio',base/'VTube Studio'):
                yield app/'VTube Studio_Data/StreamingAssets/Live2DModels'


def scan(roots):
    found=[]
    for root in roots:
        if not root.is_dir() or root.is_symlink():
            continue
        for base,dirs,files in os.walk(root):
            here=Path(base)
            dirs[:]=[d for d in dirs if len(here.relative_to(root).parts)<4
                     and not (here/d).is_symlink() and (here/d).resolve().is_relative_to(root.resolve())]
            for name in files:
                if name.lower().endswith('.model3.json') and not (here/name).is_symlink():
                    found.append(here/name)
                    if len(found)==40:
                        return found
    return found


def inspect_model(path):
    data=json.loads(path.read_text('utf-8-sig'))
    refs=data['FileReferences']
    textures=refs.get('Textures',[])
    expressions=refs.get('Expressions',[])
    motions=[m for group in refs.get('Motions',{}).values() for m in group]
    files=[refs.get('Moc')]+textures+[m['File'] for m in expressions+motions]
    files.extend(refs[k] for k in ('Physics','Pose','DisplayInfo','UserData') if refs.get(k))
    missing=[] if textures else ['Textures']
    for name in files:
        try:
            setup.asset(path.parent.resolve(),name)
        except (ValueError,OSError):
            missing.append(str(name or 'Moc'))
    groups={g['Name']:g.get('Ids',[]) for g in data.get('Groups',[]) if g.get('Target')=='Parameter'}
    ids=set(groups.get('LipSync',[])+groups.get('EyeBlink',[]))
    if refs.get('DisplayInfo') and not missing:
        meta=setup.asset(path.parent.resolve(),refs['DisplayInfo'])
        ids.update(p['Id'] for p in json.loads(meta.read_text('utf-8-sig')).get('Parameters',[]))
    ids=sorted(i for i in ids if isinstance(i,str) and 0<len(i)<=80)
    mapping={k:'Param'+v for k,v in SLOTS.items() if 'Param'+v in ids}
    for slots,key in [(('mouth',),'LipSync'),(('left','right'),'EyeBlink')]:
        for slot,param in zip(slots,groups.get(key,[])):
            if param in ids:
                mapping.setdefault(slot,param)
    return dict(params=ids,mapping=mapping,missing=missing,names=[e['Name'] for e in expressions],
                facts=[['Moc',refs.get('Moc','Missing')],['Textures',str(len(textures))],
                       ['Physics',refs.get('Physics','Unavailable')],['Motions',str(len(motions))],
                       ['Expressions',str(len(expressions))],['Declared parameters',str(len(ids))]])


def install(path,live,mapping):
    if path.resolve().is_relative_to(live.parent.resolve()/'openllm-previous') or live.is_symlink() or live.resolve().is_relative_to(path.parent.resolve()) or path.resolve().is_relative_to(live.resolve()):
        raise ValueError('Choose a separate source folder')
    if not (live/'revision.txt').is_file() or (live/'revision.txt').read_text('ascii')!=setup.LOCK['commit']:
        return 'Run Setup Maya Avatar.cmd first with an authorized Cubism Core.'
    if 'mayaRig' not in (live/'sdk/src/lappmodel.mjs').read_text('utf8'):
        return 'Update the local renderer first with Setup Maya Avatar.cmd.'
    info=inspect_model(path)
    if info['missing'] or not set(mapping.values()).issubset(info['params']):
        return 'Files changed. Check compatibility again.'
    with tempfile.TemporaryDirectory(dir=live.parent) as temp:
        staged=Path(temp)/'next'
        staged.mkdir()
        for name in ('runtime','sdk','revision.txt','OPEN-LLM-LICENSE.txt'):
            src=live/name
            if src.is_dir():
                shutil.copytree(src,staged/name)
            else:
                shutil.copyfile(src,staged/name)
        setup.import_model(path,staged)
        file=staged/'expressions.json'
        config=json.loads(file.read_text('utf8'))
        config['_parameters']=mapping
        file.write_text(json.dumps(config),'utf8')
        setup.activate(staged,live)
    return 'Imported a local copy. Previous setup retained for rollback. Open a private window to test.'


class Wizard:
    def __init__(self):
        self.paths=[]
        self.index=None
        self.page=0
        self.info={}

    def card(self):
        info=self.info
        rows=[]
        buttons=[dict(text='Select model folder',act='rig.folder'),dict(text='Scan VTube Studio',act='rig.scan')]
        if self.paths:
            rows.append(dict(title='Export',control=dict(kind='choice',act='rig.select',value=str(self.index),
                choices=[[str(i),p.name] for i,p in enumerate(self.paths)])))
        if info and not info['missing']:
            ids=info['params']
            if len(ids)>38:
                buttons.extend([dict(text='Previous parameters',act='rig.prev',off=self.page==0),
                    dict(text='Next parameters',act='rig.next',off=(self.page+1)*38>=len(ids))])
            for key,label in SLOTS.items():
                choices=ids[self.page*38:(self.page+1)*38]
                current=info['mapping'].get(key)
                if current and current not in choices:
                    choices=[current]+choices
                rows.append(dict(title=label,control=dict(kind='choice',act='rig.map.'+key,
                    value=info['mapping'].get(key,''),choices=[('','Unavailable / SDK default')]+[(i,i) for i in choices])))
            buttons.append(dict(text='Import authorized copy',act='rig.import',value='authorized',
                sure='I own or have permission to use this export and the installed Cubism Core. Import this copy and retain the previous version?'))
        return dict(title='Avatar Import Wizard',text='Local Cubism exports only. Setup Maya Avatar.cmd supplies the licensed runtime. Suggestions use declared groups and display metadata. Confirm actual movement in a private window.',
                    rows=rows,buttons=buttons,facts=info.get('facts',[]),log=['Missing or unsafe · '+s for s in info.get('missing',[])])

    def action(self,name,value,live):
        if name in ('rig.scan','rig.folder'):
            roots=folders()
            if name=='rig.folder':
                from tkinter import Tk,filedialog
                ui=Tk()
                ui.withdraw()
                try:
                    folder=filedialog.askdirectory(parent=ui,mustexist=True)
                finally:
                    ui.destroy()
                if not folder:
                    return 'Cancelled.'
                roots=[Path(folder)]
            self.paths=scan(roots)
            self.info={}
            if not self.paths:
                return 'No exports found. Select a custom Steam library model folder.'
            name,value='rig.select','0'
        if name=='rig.select' and str(value) in map(str,range(len(self.paths))):
            self.index=int(value)
            self.page=0
            self.info={}
            self.info=inspect_model(self.paths[self.index])
            return 'Review missing files and parameter suggestions.'
        if self.info:
            if name in ('rig.next','rig.prev'):
                last=max(0,(len(self.info['params'])-1)//38)
                self.page=max(0,min(last,self.page+(1 if name=='rig.next' else -1)))
                return f'Parameter page {self.page+1} of {last+1}.'
            key=name.removeprefix('rig.map.')
            if key in SLOTS and value in self.info['params']+['']:
                if value:
                    self.info['mapping'][key]=value
                else:
                    self.info['mapping'].pop(key,None)
                return 'Mapping updated for import.'
            if name=='rig.import' and value=='authorized':
                return install(self.paths[self.index],live,self.info['mapping'])
        return 'Select a valid export first.'
