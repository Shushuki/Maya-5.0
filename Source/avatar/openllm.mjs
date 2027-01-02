// Apply only to the current frame, after the rig's own blink, gaze and physics.
// Multipliers are stored as deltas from 1 so neutral is zero for every channel.
const faces={
    happy:{MouthForm:1,EyeLSmile:.7,EyeRSmile:.7,BrowLY:.4,BrowRY:.4,BrowLForm:.6,BrowRForm:.6},
    laughing:{MouthForm:1,EyeLSmile:1,EyeRSmile:1,EyeLOpen:-.85,EyeROpen:-.85,BrowLY:.7,BrowRY:.7},
    smug:{MouthForm:.9,EyeLOpen:-.4,EyeROpen:-.4,BrowLY:.5,BrowRY:-.3},
    shocked:{MouthForm:-.3,EyeLOpen:.3,EyeROpen:.3,BrowLY:1,BrowRY:1},
    angry:{MouthForm:-1,BrowLY:-.8,BrowRY:-.8,BrowLForm:-1,BrowRForm:-1,BrowLAngle:1,BrowRAngle:1},
    blush:{MouthForm:.7,EyeLSmile:.4,EyeRSmile:.4,EyeBallX:.5,EyeBallY:-.4},
    thinking:{MouthForm:-.2,EyeBallX:-.5,EyeBallY:.6,BrowLY:.3,BrowRY:-.2},
    sad:{MouthForm:-1,EyeLOpen:-.35,EyeROpen:-.35,BrowLAngle:1,BrowRAngle:1,EyeBallY:-.4}
};

export function faceMixer(rig) {
    const channels=[];
    for(let i=0;i<rig.getParameterCount();i++){
        const id=rig.getParameterId(i).getString().s;
        if(!id.startsWith('Param')) continue;
        const key=id.slice(5);
        if(Object.values(faces).some(face=>Object.hasOwn(face,key)))
            channels.push({i,key,eye:key==='EyeLOpen'||key==='EyeROpen',start:0,end:0,value:0});
    }
    let last='',since=0;
    return (name,now,rest)=>{
        const target=Object.hasOwn(faces,name)?name:'';
        if(rest || target!==last){
            last=rest?'':target;
            since=now;
            for(const c of channels){
                c.start=rest?0:c.value;
                c.end=faces[last]?.[c.key]??0;
            }
        }
        const t=Math.min(1,Math.max(0,(now-since)/250));
        for(const c of channels){
            c.value=c.start+(c.end-c.start)*t*t*(3-2*t);
            if(c.value===0) continue;
            if(c.eye) rig.multiplyParameterValueByIndex(c.i,1+c.value);
            else rig.addParameterValueByIndex(c.i,c.value);
        }
    };
}

// Thin host for the locally built Open-LLM-VTuber WebSDK. Maya owns the frame clock.
export async function openLLM(width,height) {
    const canvas=document.createElement('canvas');
    canvas.id='canvas';
    canvas.width=width;
    canvas.height=height;
    canvas.style.pointerEvents='none';
    document.body.append(canvas);
    if(!canvas.getContext('webgl2',{alpha:true,antialias:false})) throw Error('WebGL2 unavailable');
    const {LAppDelegate}=await import('./sdk/src/lappdelegate.mjs');
    const {LAppGlManager}=await import('./sdk/src/lappglmanager.mjs');
    const {updateModelConfig}=await import('./sdk/src/lappdefine.mjs');
    const {LAppLive2DManager}=await import('./sdk/src/lapplive2dmanager.mjs');
    const {LAppPal}=await import('./sdk/src/lapppal.mjs');
    const {LoadStep}=await import('./sdk/src/lappmodel.mjs');
    const config=await (await fetch('expressions.json')).json();
    LAppGlManager.getInstance();
    const gl=canvas.getContext('webgl2');
    updateModelConfig('./','model','model',1);
    const app=LAppDelegate.getInstance();
    if(!app.initialize()) throw Error('WebSDK initialization failed');
    const manager=LAppLive2DManager.getInstance();
    const model=manager.getModel(0);
    const until=performance.now()+45000;
    while(model._state!==LoadStep.CompleteSetup) {
        if(performance.now()>until || gl.isContextLost()) throw Error('Model load failed');
        await new Promise(resolve=>setTimeout(resolve,50));
    }
    let previous='', turn=0, lift=0, zoom=1, last=performance.now(), checked=false;
    const setting=model._modelSetting;
    const names=Array.from({length:setting.getExpressionCount()},(_,i)=>setting.getExpressionName(i));
    const core=model.getModel();
    const actual=new Map();
    for(let i=0;i<(core.getParameterCount?.()||0);i++)
        actual.set(core.getParameterId(i).getString().s,i);
    const slots=config._parameters||{};
    const mix=faceMixer(model.getModel());
    let fallback='';
    const view=app.getView()._viewMatrix;
    LAppPal.updateTime();
    const draw=p=>{
        if(gl.isContextLost()) throw Error('WebGL context lost');
        const now=performance.now(), t=now/1000;
        const ease=p.rest?1:1-Math.exp(-Math.min(120,now-last)/95);
        last=now;
        const face=Number.isInteger(p.expression)?p.expression:p.face;
        if(previous!==face) {
            const entry=Number.isInteger(face)?face:config[p.face];
            const name=Number.isInteger(entry)?names[entry]:entry;
            model._expressionManager?.stopAllMotions();
            const mapped=names.includes(name);
            fallback=mapped?'':p.face;
            if(mapped) model.setExpression(name);
            previous=face;
        }
        const wave=Math.sin(9*t);
        const x=p.rest?0:p.move==='shake'?wave*.46:p.move==='tilt'?-.38:
            (p.face==='smug' ? .2 : 0)+(p.gaze||0)+.035*Math.sin(.83*t);
        const y=p.rest?0:p.move==='nod'?wave*.5:p.move==='bounce'?Math.abs(wave)*.45:
            p.move==='gasp' ? .4 : p.face==='blush' ? -.22 : p.face==='thinking' ? .14 : .04*Math.cos(.61*t);
        turn+=ease*(x-turn);
        lift+=ease*(y-lift);
        zoom+=ease*((p.rest?1:p.move==='zoom_in'?1.15:p.move==='gasp'?1.07:1)-zoom);
        view.loadIdentity();
        const scale=zoom*(p.zoom??1);
        view.scale(scale,scale);
        view.translate(0,p.height??0);
        manager.onDrag(turn,lift);
        model.mayaFace=()=>mix(fallback,now,p.rest);
        model.mayaMouth=p.rest?0:p.mouth;
        model.mayaRest=p.rest;
        model.mayaRig=rig=>{
            function set(slot,v,standard){
                const i=actual.get(slots[slot]||standard);
                if(i!==undefined) rig.setParameterValueByIndex(i,v);
            }
            set('mouth',model.mayaMouth,'ParamMouthOpenY');
            set('head',turn*30);
            set('pitch',lift*30);
            if(p.move==='tilt') set('tilt',-10,'ParamAngleZ');
            set('body',turn*10);
            set('gaze',turn);
            if(!p.rest && slots.breath && slots.breath!=='ParamBreath') set('breath',.5+.3*Math.sin(t*1.4));
            if(p.blink){
                set('left',0,'ParamEyeLOpen');
                set('right',0,'ParamEyeROpen');
            }
        };
        LAppPal.updateTime();
        gl.viewport(0,0,width,height);
        gl.clearColor(0,0,0,0);
        gl.clearDepth(1);
        gl.enable(gl.DEPTH_TEST);
        gl.depthFunc(gl.LEQUAL);
        gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
        app.getView().render();
        if(!checked) {
            if(gl.getError()!==gl.NO_ERROR) throw Error('WebGL drawing failed');
            checked=true;
        }
    };
    // Only fixed flags go back to the private preview. Never transmit parameter names.
    const has=(key,id)=>actual.has(slots[key]||id);
    const lips=Array.from({length:model._lipSyncIds.getSize()},(_,i)=>model._lipSyncIds.at(i));
    const mapped=typeof model.update==='function' && model.update.toString().includes('mayaRig');
    draw.support=[
        (mapped && has('mouth','ParamMouthOpenY')) || lips.some(id=>actual.has(id.getString?.().s)),
        mapped && (has('left','ParamEyeLOpen')||has('right','ParamEyeROpen')),
        has('head','ParamAngleX')||has('body','ParamBodyAngleX')
    ].map(Number).join('');
    return draw;
}
