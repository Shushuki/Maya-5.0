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
    const view=app.getView()._viewMatrix;
    LAppPal.updateTime();
    return p=>{
        if(gl.isContextLost()) throw Error('WebGL context lost');
        const now=performance.now(), t=now/1000;
        const ease=p.rest?1:1-Math.exp(-Math.min(120,now-last)/95);
        last=now;
        const face=Number.isInteger(p.expression)?p.expression:p.face;
        if(previous!==face) {
            const entry=Number.isInteger(face)?face:config[p.face];
            const name=Number.isInteger(entry)?names[entry]:entry;
            model._expressionManager?.stopAllMotions();
            if(names.includes(name)) model.setExpression(name);
            previous=face;
        }
        const wave=Math.sin(9*t);
        const x=p.rest?0:p.move==='shake'?wave*.46:p.move==='tilt'?-.38:
            (p.face==='smug' ? .2 : 0)+(p.gaze||0)+.035*Math.sin(.83*t);
        const y=p.rest?0:p.move==='nod'?wave*.5:p.move==='bounce'?Math.abs(wave)*.45:
            p.move==='gasp' ? .4 : .08*Math.cos(.61*t);
        turn+=ease*(x-turn);
        lift+=ease*(y-lift);
        zoom+=ease*((p.rest?1:p.move==='zoom_in'?1.15:p.move==='gasp'?1.07:1)-zoom);
        view.loadIdentity();
        view.scale(zoom,zoom);
        manager.onDrag(turn,lift);
        model.mayaMouth=p.rest?0:p.mouth;
        model.mayaRest=p.rest;
        model.mayaRig=rig=>{
            function set(slot,v,standard){
                const i=actual.get(slots[slot]||standard);
                if(i!==undefined) rig.setParameterValueByIndex(i,v);
            }
            set('mouth',model.mayaMouth);
            set('head',turn*30);
            set('pitch',lift*30);
            set('tilt',p.move==='tilt'?-10:0,'ParamAngleZ');
            set('body',turn*10);
            set('gaze',turn);
            if(slots.breath && slots.breath!=='ParamBreath') set('breath',.5+.3*Math.sin(t*1.4));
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
}
