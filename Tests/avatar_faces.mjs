import assert from 'node:assert/strict';
import {faceMixer} from '../Source/avatar/openllm.mjs';

const ids=['MouthForm','EyeLOpen','EyeROpen','BrowLY','BrowLAngle','EyeBallX','MouthOpenY'];
let values;
const mix=faceMixer({
    getParameterCount:()=>ids.length,
    getParameterId:i=>({getString:()=>({s:'Param'+ids[i]})}),
    multiplyParameterValueByIndex:(i,v)=>{values[i]*=v;},
    addParameterValueByIndex:(i,v)=>{values[i]+=v;}
});
let now=0;
function draw(name,dt){
    now+=dt;
    values=[0,.5,0,0,0,0,.72];
    mix(name,now,false);
    assert.equal(values[6],.72);
    assert.equal(values[2],0,'blink preserved');
    return values.slice(0,6).map(v=>Math.round(v*1000)/1000);
}
const expected={
    happy:[1,.5,0,.4,0,0],laughing:[1,.075,0,.7,0,0],smug:[.9,.3,0,.5,0,0],
    shocked:[-.3,.65,0,1,0,0],angry:[-1,.5,0,-.8,1,0],blush:[.7,.5,0,0,0,.5],
    thinking:[-.2,.5,0,.3,0,-.5],sad:[-1,.325,0,0,1,0],neutral:[0,.5,0,0,0,0]
};
for(const [name,result] of Object.entries(expected)){
    draw(name,0);
    assert.deepEqual(draw(name,250),result,name);
    assert.deepEqual(draw(name,50),result,'no drift');
}
console.log('Eight fallback faces, neutral, blink, missing channels and lip isolation passed.');
