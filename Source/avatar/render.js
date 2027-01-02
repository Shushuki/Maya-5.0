'use strict';
const [kind,size] = location.search.slice(1).split('&');
const [w,h] = {portrait:[720,1280], compact:[540,960], landscape:[1280,720]}[size];
const quiet = {mouth:0,rest:true,face:'',move:''};
function gesture(p,t) {
    const wave = Math.sin(t*9);
    return {
        y:p.move==='bounce' ? -0.04*Math.abs(wave) : p.move==='nod' ? wave*.018 : 0,
        x:p.move==='shake' ? wave*.035 : 0,
        roll:p.move==='tilt' ? -.14 : 0,
        zoom:(p.zoom??1)*(p.move==='zoom_in' ? 1.12 : p.move==='gasp' ? 1.06 : 1)
    };
}
async function png() {
    const images = await Promise.all(['closed.png','open.png'].map(async src=>{
        const img = new Image();
        img.src=src;
        await img.decode();
        return img;
    }));
    const canvas = document.createElement('canvas');
    canvas.width=w; canvas.height=h;
    document.body.append(canvas);
    const ctx=canvas.getContext('2d');
    return p=>{
        const img=images[Number(p.mouth>.09)], g=gesture(p,performance.now()/1000);
        const ratio=Math.min(w/img.width,h/img.height)*g.zoom;
        ctx.clearRect(0,0,w,h);
        ctx.save();
        ctx.translate(w*(.5+g.x),h*(.5+g.y-(p.height??0)/2));
        ctx.rotate(g.roll);
        ctx.scale(ratio,ratio);
        ctx.drawImage(img,-img.width/2,-img.height/2);
        ctx.restore();
    };
}
function script(name) {
    return new Promise((resolve,reject)=>{
        const s=document.createElement('script');
        s.src='runtime/'+name+'.min.js';
        s.onload=resolve; s.onerror=reject; document.head.append(s);
    });
}
async function live() {
    for(const name of ['pixi','live2dcubismcore','cubism4']) await script(name);
    const app=new PIXI.Application({width:w,height:h,backgroundAlpha:0,autoStart:false});
    document.body.append(app.view);
    const model=await PIXI.live2d.Live2DModel.from('model/model.model3.json',
        {autoInteract:false,autoUpdate:false});
    app.stage.addChild(model);
    model.anchor.set(.5,.5);
    const ratio=Math.min(w/model.width,h/model.height);
    const response=await fetch('expressions.json');
    const map=response.ok ? await response.json() : {};
    let pose=quiet, last=performance.now(), previous='';
    model.internalModel.on('beforeModelUpdate',()=>{
        const core=model.internalModel.coreModel;
        core.setParameterValueById('ParamMouthOpenY',pose.mouth);
        const t=performance.now()/1000;
        const blink=pose.rest ? 1 : pose.blink?0:1;
        for(const side of ['L','R']) core.setParameterValueById('ParamEye'+side+'Open',blink);
        core.setParameterValueById('ParamAngleX',pose.rest?0:15*(pose.gaze||0)+2*Math.sin(t*.85));
        core.setParameterValueById('ParamAngleY',pose.rest?0:3*Math.cos(t*.61));
    });
    return p=>{
        if(app.renderer.gl?.isContextLost()) throw Error('context lost');
        const now=performance.now(), g=gesture(p,now/1000);
        pose=p;
        if(p.face!==previous) {
            previous=p.face;
            const exp=map[p.face];
            if(Number.isInteger(exp)||typeof exp==='string') model.expression(exp);
            else model.internalModel.motionManager.expressionManager?.resetExpression();
        }
        model.position.set(w*(.5+g.x),h*(.5+g.y-(p.height??0)/2));
        model.rotation=g.roll;
        model.scale.set(ratio*g.zoom);
        model.update(Math.min(now-last,100));
        last=now;
        app.renderer.render(app.stage);
    };
}
async function run() {
    let draw;
    if(kind==='openllm'){
        await script('live2dcubismcore');
        const {openLLM}=await import('./openllm.mjs');
        draw=await openLLM(w,h);
    } else {
        draw=await (kind==='live2d'?live():png());
    }
    draw(quiet);
    const url=new URL('pose',location.href);
    url.protocol='ws:';
    let retry=500;
    function connect() {
        const ws=new WebSocket(url);
        let timer, first=true;
        function rest() {
            clearTimeout(timer);
            ws.close();
            draw(quiet);
        }
        ws.onclose=event=>{
            clearTimeout(timer);
            try { draw(quiet); } catch { location.reload(); return; }
            if(event && event.code!==1001 && retry<=8000){
                setTimeout(connect,retry);
                retry*=2;
            }
        };
        ws.onmessage=e=>{
            clearTimeout(timer);
            try {
                const pose=JSON.parse(e.data);
                document.body.style.background=pose.key;
                draw(pose);
                ws.send(first && draw.support ? 'drawn:'+draw.support : 'drawn');
                first=false;
                retry=500;
                timer=setTimeout(rest,1500);
            } catch {ws.close();}
        };
    }
    connect();
}
run().catch(()=>{document.title='Maya Avatar Output · Check assets';});
