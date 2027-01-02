const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert');
const code=fs.readFileSync('Source/avatar/render.js','utf8');
async function test(kind){
 let sock,img,core={},rendered=false;
 const model={anchor:{set(){}},internalModel:{on(_,f){model.frame=f},coreModel:{setParameterValueById(k,v){core[k]=v}}},update(){model.frame()},position:{set(){}},scale:{set(){}},width:50,height:80};
 const context={URL,performance,setTimeout,clearTimeout,fetch:async()=>({ok:false}),location:new URL('http://127.0.0.1/id/?'+kind+'&portrait'),
  document:{body:{append(){},style:{}},head:{append(s){s.onload()}},createElement(){return {getContext(){return {clearRect(){},save(){},restore(){},translate(){},rotate(){},scale(){},drawImage(i){img=i.src}}}}}},
  Image:class{async decode(){}},WebSocket:class{constructor(){sock=this}send(s){assert.equal(s,'drawn');rendered=true}close(){}},
  PIXI:{Application:class{stage={addChild(){}};renderer={render(){}}},live2d:{Live2DModel:{from:async()=>model}}}};
 vm.runInNewContext(code,context);
 await new Promise(r=>setImmediate(r));
 sock.onmessage({data:JSON.stringify({mouth:.82,rest:false,face:'',move:'nod',key:'#0000ff'})});
 assert(rendered);
 if(kind==='png')assert.equal(img,'open.png');else assert.equal(core.ParamMouthOpenY,.82);
 sock.onclose();
 if(kind==='png')assert.equal(img,'closed.png');else assert.equal(core.ParamMouthOpenY,0);
 console.log(kind,'mock renderer ok');
}
test('png').then(()=>test('live2d'));
