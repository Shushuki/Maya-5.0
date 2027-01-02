// Verify the real, compiled SDK graph and configuration without loading a model or proprietary Core.
const {pathToFileURL}=require('node:url'), path=require('node:path'), assert=require('node:assert/strict');
const load=name=>import(pathToFileURL(path.resolve(process.argv[2],'src',name+'.mjs')).href);
global.document={getElementById:()=>({width:720,height:1280})};
(async()=>{
    const {LAppDelegate}=await load('lappdelegate');
    const {LAppModel,LoadStep}=await load('lappmodel');
    const {CubismModel}=await load('../Framework/src/model/cubismmodel');
    const orders=CubismModel.prototype.getDrawableRenderOrders;
    const expected=new Int32Array([1,0]);
    assert.equal(orders.call({_model:{drawables:{renderOrders:expected}}}),expected);
    const newer={drawables:{},values:expected,getRenderOrders(){return this.values;}};
    assert.equal(orders.call({_model:newer}),expected,'Core without drawables.renderOrders');
    const config=await load('lappdefine');
    config.updateModelConfig('./','model','model',1);
    assert.equal(config.ModelFileNames[0],'model');
    assert.equal(config.CanvasSize.height,1280);
    assert.equal(typeof LAppDelegate.getInstance,'function');
    assert.equal(typeof LoadStep.CompleteSetup,'number');
    assert.match(LAppModel.prototype.update.toString(),/mayaMouth/);
    assert.match(LAppModel.prototype.update.toString(),/mayaFace/);
    console.log('Open-LLM-VTuber modules verified.');
})().catch(e=>{console.error(e);process.exitCode=1;});
