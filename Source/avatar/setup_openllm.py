"""Private Windows setup. Stage a verified WebSDK build outside of program files."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('MAYA_HOME') or HERE.parents[1])
LOCK = json.loads((HERE/'websdk.lock.json').read_text('utf8'))
UPSTREAM = 'https://raw.githubusercontent.com/Open-LLM-VTuber/Open-LLM-VTuber-Web/'+LOCK['commit']+'/'
LABELS = {'happy':'joy','laughing':'joy','smug':'smirk','shocked':'surprise',
          'angry':'anger','blush':'blush','thinking':'thinking','sad':'sadness'}


def download(url,limit=2_000_000):
    with urllib.request.urlopen(url,timeout=45) as response:
        data = response.read(limit+1)
    if len(data)>limit:
        raise ValueError('Unexpected download size')
    return data


def node_binary(work):
    node = shutil.which('node')
    # Node 26 removed transform mode. The pinned SDK contains enums that need it.
    probe = ("if (Number(process.versions.node.split('.')[0]) < 24) process.exit(1);"
             "require('node:module').stripTypeScriptTypes('enum Probe { Ready }',{mode:'transform'});")
    if node and subprocess.run([node,'-e',probe],capture_output=True,timeout=15).returncode==0:
        return node
    if sys.platform!='win32':
        raise RuntimeError('A local Node 24 installation is required outside Windows.')
    print('Getting a temporary Windows x64 Node 24 compiler from nodejs.org')
    origin='https://nodejs.org/dist/latest-v24.x/'
    checks=download(origin+'SHASUMS256.txt').decode()
    digest,name=re.search(r'^([a-f0-9]{64})\s+(node-v24\.\d+\.\d+-win-x64\.zip)$',checks,re.M).groups()
    archive=download(origin+name,100_000_000)
    if hashlib.sha256(archive).hexdigest()!=digest:
        raise ValueError('Node archive checksum mismatch')
    path=work/name
    path.write_bytes(archive)
    binary=work/'node.exe'
    with zipfile.ZipFile(path) as z:
        binary.write_bytes(z.read(name[:-4]+'/node.exe'))
    subprocess.run([str(binary),'-e',probe],check=True,timeout=15)
    return str(binary)


def build(work,out,local=None):
    src=work/'src-sdk'
    def obtain(item):
        filename,digest=item
        data=(local/filename).read_bytes() if local else download(UPSTREAM+'src/renderer/WebSDK/'+filename)
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('WebSDK checksum mismatch for '+filename)
        path=src/filename
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    print('Checking the pinned Open-LLM-VTuber WebSDK source files...')
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(obtain,LOCK['files'].items()))
    node=node_binary(work)
    subprocess.run([node,str(HERE/'build_websdk.cjs'),str(src),str(out/'sdk')],check=True,timeout=90)
    subprocess.run([node,str(HERE/'verify_websdk.cjs'),str(out/'sdk')],check=True,timeout=30)
    shutil.copyfile(HERE/'OPEN-LLM-LICENSE.txt',out/'OPEN-LLM-LICENSE.txt')
    (out/'revision.txt').write_text(LOCK['commit'],'ascii')


def asset(root,ref):
    if not isinstance(ref,str) or not ref or ref.startswith('/') or Path(ref).is_absolute() or any(c in ref for c in ':?#%\\') or '..' in ref.split('/'):
        raise ValueError('Invalid model reference')
    path=(root/ref).resolve()
    if not path.is_relative_to(root) or not path.is_file() or not path.stat().st_size:
        raise ValueError('Missing or external model asset: '+ref)
    return path


def import_model(descriptor,out,mapping=None):
    descriptor=descriptor.resolve()
    root=descriptor.parent
    if not descriptor.name.lower().endswith('.model3.json'):
        raise ValueError('Choose a Cubism .model3.json export')
    model=json.loads(descriptor.read_text('utf-8-sig'))
    if not isinstance(model,dict):
        raise ValueError('Invalid model descriptor')
    refs=model['FileReferences']
    folder=out/'model'
    folder.mkdir()
    def copy(ref,ext):
        p=asset(root,ref)
        if p.suffix.lower()!=ext or ref.lower()=='model.model3.json':
            raise ValueError('Unexpected asset type: '+ref)
        target=folder/ref
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,target)
    copy(refs['Moc'],'.moc3')
    if not isinstance(refs.get('Textures'),list) or not refs['Textures']:
        raise ValueError('Missing model textures')
    for ref in refs['Textures']:
        copy(ref,'.png')
    for key in ('Physics','Pose','UserData','DisplayInfo'):
        if refs.get(key):
            copy(refs[key],'.json')
    names=[]
    for expr in refs.get('Expressions',[]):
        copy(expr['File'],'.json')
        names.append(expr['Name'])
    for group in refs.get('Motions',{}).values():
        for motion in group:
            copy(motion['File'],'.json')
            motion.pop('Sound',None)  # Lumi Spark owns playback. Leave original export untouched.
    (folder/'model.model3.json').write_text(json.dumps(model,ensure_ascii=False),'utf8')
    choices={}
    if mapping:
        rows=json.loads(mapping.read_text('utf-8-sig'))
        if isinstance(rows,list):
            matches=[row for row in rows if row.get('url','').split('/')[-1]==descriptor.name]
            if len(matches)!=1:
                raise ValueError('Select a model_dict with exactly one matching export')
            choices=matches[0]['emotionMap']
        else:
            choices=rows.get('emotionMap',rows)
    expressions={}
    for face,alias in LABELS.items():
        value=choices.get(face,choices.get(alias))
        if value is None:
            value=next((n for n in names if n.lower() in (face,alias)),None)
        if type(value) is int and 0<=value<len(names):
            value=names[value]
        if value is not None:
            if value not in names:
                raise ValueError('Unknown expression for '+face)
            expressions[face]=value
    (out/'expressions.json').write_text(json.dumps(expressions,ensure_ascii=False,indent=2),'utf8')
    print('Mapped expressions:',', '.join(expressions) or 'none. See README for custom expression names.')


def import_core(path,out):
    if path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as z:
            candidates=[n for n in z.namelist() if n.endswith('Core/live2dcubismcore.min.js')]
            if len(candidates)!=1:
                raise ValueError('Expected one official Cubism Web Core in the SDK archive')
            data=z.read(candidates[0])
    else:
        if path.name!='live2dcubismcore.min.js':
            raise ValueError('Choose the official live2dcubismcore.min.js')
        data=path.read_bytes()
    if b'Live2DCubismCore' not in data:
        raise ValueError('Invalid Live2D Core file')
    (out/'runtime').mkdir()
    (out/'runtime'/'live2dcubismcore.min.js').write_bytes(data)


def activate(staged,live):
    previous=live.with_name('openllm-previous')
    if live.is_symlink() or previous.is_symlink():
        raise ValueError('Unexpected linked installation directory')
    if previous.exists():
        previous.rename(live.with_name('openllm-backup-'+os.urandom(6).hex()))
    if live.exists():
        live.rename(previous)
    try:
        staged.rename(live)
    except BaseException:
        if previous.exists():
            previous.rename(live)
        raise


def rollback(live):
    previous=live.with_name('openllm-previous')
    if not live.is_dir() or live.is_symlink() or previous.is_symlink():
        raise ValueError('No active standalone WebSDK setup to roll back')
    saved=live.with_name('openllm-disabled-'+os.urandom(6).hex())
    live.rename(saved)
    try:
        if previous.exists():
            previous.rename(live)
    except BaseException:
        saved.rename(live)
        raise
    print('Returned to the prior setup. Displaced files kept at',saved)


def choose(title,types):
    from tkinter import filedialog
    name=filedialog.askopenfilename(title=title,filetypes=types)
    if not name:
        raise SystemExit('Cancelled. Existing setup unchanged.')
    return Path(name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',type=Path)
    parser.add_argument('--core',type=Path)
    parser.add_argument('--mapping',type=Path)
    parser.add_argument('--sdk-source',type=Path,help='Optional local pinned WebSDK source directory')
    parser.add_argument('--rollback',action='store_true')
    args=parser.parse_args()
    with socket.socket() as sock:
        sock.settimeout(1)
        if not sock.connect_ex(('127.0.0.1',8766)):
            raise RuntimeError('Close Maya first.')
    live=ROOT/'Data'/'avatar'/'openllm'
    if not (HERE/'openllm.mjs').is_file() or not (HERE.parent/'python'/'avatar_output.py').is_file():
        raise RuntimeError('Run this from the complete Maya avatar branch.')
    if args.rollback:
        rollback(live)
        return
    core=args.core or choose('Your licensed Live2D Cubism SDK for Web',[('SDK or Core','*.zip *.js')])
    model=args.model or choose('Your Live2D model',[('Cubism export','*.model3.json')])
    live.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=live.parent) as tmp:
        work=Path(tmp)
        staged=work/'ready'
        staged.mkdir()
        import_core(core,staged)
        import_model(model,staged,args.mapping)
        build(work,staged,args.sdk_source)
        activate(staged,live)
    print('Installed the Open-LLM-VTuber renderer. Choose Open-LLM-VTuber in Avatar Studio.')

if __name__=='__main__':
    try:
        main()
    except Exception as error:
        print('Setup stopped:',error,file=sys.stderr)
        sys.exit(1)
