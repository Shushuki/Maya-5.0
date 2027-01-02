// Build just the pinned Open-LLM-VTuber WebSDK graph. No React, Electron or second audio engine.
const {stripTypeScriptTypes}=require('node:module');
const fs=require('node:fs'), path=require('node:path');
const [source,dest]=process.argv.slice(2);
if (!source || !dest || !stripTypeScriptTypes) throw Error('Expected Node 24 and source/output folders');
const manifest=require('./websdk.lock.json');
const files=Object.keys(manifest.files);
const read=file=>fs.readFileSync(path.join(source,file),'utf8');
const types=new Set();
for (const file of files) {
    for(const m of read(file).matchAll(/^export (?:declare )?(?:type|interface) (\w+)/gm)) types.add(m[1]);
}
for(const file of files){
    let code=read(file);
    const notice=code.match(/\/\*\*[\s\S]*?Copyright[\s\S]*?\*\//)?.[0] || '';
    if(file==='src/lappmodel.ts'){
        // Expose readiness and replace the sample WAV reader with Maya's post-effects envelope.
        const start=code.indexOf('if (this._lipsync) {'), end=code.indexOf('if (this._pose != null)',start);
        if(start<0||end<0)throw Error('Unrecognized lip hook');
        code=code.slice(0,start)+`
          for (let i=0;i<this._lipSyncIds.getSize();i++)
              this._model.setParameterValueById(this._lipSyncIds.at(i),this.mayaMouth || 0);
          this.mayaRig?.(this._model);
        `+code.slice(end);
        code=code.replace('this._dragManager.update(deltaTimeSeconds);',`
          if (this.mayaRest) {
              this._model.loadParameters();
              for (let i=0;i<this._lipSyncIds.getSize();i++)
                  this._model.setParameterValueById(this._lipSyncIds.at(i),0);
              this.mayaRig?.(this._model);
              this._model.update();
              return;
          }
          this._dragManager.update(deltaTimeSeconds);`);
        code=code.replaceAll('this._model.update();','this.mayaFace?.(); this._model.update();');
        code=code.replace('enum LoadStep {','export enum LoadStep {');
    }
    if(file==='src/lappdefine.ts'){
        code=code.replace("= 'auto';","= {width:document.getElementById('canvas').width,height:document.getElementById('canvas').height};");
    }
    let js=stripTypeScriptTypes(code,{mode:'transform'});
    js=js.replace(/import\s+(\{[^}]+\}|\* as [\w$]+)\s+from\s+['"]([^'"]+)['"];?/g,
        (_,names,spec)=>{
            const target=spec.startsWith('@framework/') ? 'Framework/src/'+spec.slice(11)
                : path.posix.join(path.posix.dirname(file),spec);
            if(!files.includes(target+'.ts'))throw Error(file+' missing '+target);
            if(names.startsWith('{')){
                const keep=names.slice(1,-1).split(',').map(n=>n.trim()).filter(n=>n&&!types.has(n));
                if(!keep.length)return '';
                names='{'+keep.join(',')+'}';
            }
            let rel=path.posix.relative(path.posix.dirname(file),target+'.mjs');
            if(!rel.startsWith('.'))rel='./'+rel;
            return "import "+names+" from '"+rel+"';";
        });
    const out=path.join(dest,file.replace(/\.ts$/,'.mjs'));
    fs.mkdirSync(path.dirname(out),{recursive:true});
    fs.writeFileSync(out,'// Adapted for Maya from Open-LLM-VTuber-Web '+manifest.commit+'\n'+notice+'\n'+js);
}
