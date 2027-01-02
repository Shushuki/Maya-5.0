// The microphone as 16 kHz, 16 bit, in pieces of 64 ms. Runs beside the page, so a busy page does not cut the sound.
class Ears extends AudioWorkletProcessor{
 constructor(){super();this.step=sampleRate/16000;this.at=0;this.sum=0;this.n=0;this.out=new Int16Array(1024);this.k=0;this.peak=0}
 process(inputs){
  const x=inputs[0]?.[0];if(!x)return true
  for(let i=0;i<x.length;i++){
   this.sum+=x[i];this.n++;this.at++
   if(this.at>=this.step){this.at-=this.step;const v=Math.max(-1,Math.min(1,this.sum/this.n));this.sum=this.n=0;this.peak=Math.max(this.peak,Math.abs(v));this.out[this.k++]=v*32767
    if(this.k===this.out.length){const done=this.out;this.port.postMessage({sound:done.buffer,peak:this.peak},[done.buffer]);this.out=new Int16Array(1024);this.k=0;this.peak=0}}
  }
  return true
 }
}
registerProcessor('maya-ears',Ears)
