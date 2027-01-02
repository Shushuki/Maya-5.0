// Run the real compiled Open-LLM-VTuber host, scene, parameters and frame clock.
// Substitute just the licensed Core, local rig and graphics device.
const {pathToFileURL}=require('node:url'), path=require('node:path'), assert=require('node:assert/strict');
const from=file=>import(pathToFileURL(path.resolve(process.argv[2],file)).href);
let draws=0, mouth=-1, expression='', lost=false;
const noop=()=>{};
const gl=new Proxy({NO_ERROR:0,getError:()=>0,isContextLost:()=>lost,
    createShader:()=>({}),createProgram:()=>({}),getShaderParameter:()=>true,
    getProgramParameter:()=>true,getParameter:()=>null},{get:(o,k)=>o[k]??noop});
const canvas={style:{},getContext:()=>gl,addEventListener:noop};
global.document={getElementById:()=>canvas,createElement:()=>canvas,body:{append:noop}};
global.window={devicePixelRatio:1};
global.fetch=async()=>({json:async()=>({happy:'grin'})});
global.Live2DCubismCore={Logging:{csmSetLogFunction:noop,csmGetLogFunction:()=>null},
    Version:{csmGetVersion:()=>0},Memory:{initializeAmountOfMemory:noop}};
(async()=>{
    canvas.width=720; canvas.height=1280;
    const {LAppModel,LoadStep}=await from('sdk/src/lappmodel.mjs');
    LAppModel.prototype.loadAssets=function(dir,file){
        assert.equal(dir+file,'./model/model.model3.json');
        this._modelSetting={getExpressionCount:()=>1,getExpressionName:()=>'grin',getMotionCount:()=>0};
        this._model={getCanvasWidth:()=>1,loadParameters:noop,saveParameters:noop,
            addParameterValueById:noop,update:noop,setParameterValueById:(key,val)=>{mouth=val;}};
        this._lipSyncIds.pushBack('ParamMouthOpenY');
        this._state=LoadStep.CompleteSetup;
        this.setExpression=name=>{expression=name;};
        this.draw=()=>{draws++;};
    };
    const {openLLM}=await from('openllm.mjs');
    const paint=await openLLM(720,1280);
    paint({mouth:.62,face:'happy',move:'nod',rest:false});
    assert.equal(expression,'grin');
    assert.equal(mouth,.62);
    paint({mouth:1,face:'',move:'',rest:true});
    assert.equal(mouth,0);
    assert.equal(draws,2);
    lost=true;
    assert.throws(()=>paint({}),/context lost/);
    console.log('WebSDK frame, expression, lip, rest and context-loss checks passed.');
})().catch(e=>{console.error(e);process.exitCode=1;});
