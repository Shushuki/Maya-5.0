// The few WebGL 2 helpers that the lines need. No library.
export function context(canvas){
 const gl=canvas.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:false,depth:false,stencil:false,powerPreference:'high-performance',preserveDrawingBuffer:false})
 if(!gl)return null
 gl.getExtension('EXT_color_buffer_float');gl.getExtension('EXT_color_buffer_half_float');gl.getExtension('OES_texture_float_linear')
 return gl
}
export function program(gl,vs,fs,defs=''){
 const p=gl.createProgram(),head='#version 300 es\nprecision highp float;precision highp int;precision highp sampler2D;precision highp sampler2DShadow;\n'+defs
 for(const[t,s]of[[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
  const o=gl.createShader(t);gl.shaderSource(o,head+s);gl.compileShader(o)
  if(!gl.getShaderParameter(o,gl.COMPILE_STATUS)&&!gl.isContextLost()){const log=gl.getShaderInfoLog(o),n=+(/0:(\d+)/.exec(log)||[])[1];throw Error(log+'\n'+(head+s).split('\n').slice(Math.max(0,n-3),n+2).join('\n'))}
  gl.attachShader(p,o);gl.deleteShader(o)
 }
 gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS)&&!gl.isContextLost())throw Error(gl.getProgramInfoLog(p))
 const u={},n=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS)
 for(let i=0;i<n;i++){const a=gl.getActiveUniform(p,i),k=a.name.replace('[0]','');u[k]={at:gl.getUniformLocation(p,a.name),type:a.type}}
 return{p,u}
}
/** Sets every uniform of the program that has a value in one of the given objects. */
export function feed(gl,pr,...sets){
 let unit=0
 for(const k in pr.u){
  let v;for(let i=sets.length-1;i>=0;i--)if(k in sets[i]){v=sets[i][k];break}
  const{at,type}=pr.u[k]
  if(v===undefined){if(type===gl.SAMPLER_2D||type===gl.SAMPLER_2D_SHADOW)throw Error('no texture '+k);continue}
  if(type===gl.FLOAT)v.length?gl.uniform1fv(at,v):gl.uniform1f(at,v)
  else if(type===gl.INT||type===gl.BOOL)gl.uniform1i(at,v)
  else if(type===gl.FLOAT_VEC2)gl.uniform2fv(at,v)
  else if(type===gl.FLOAT_VEC3)gl.uniform3fv(at,v)
  else if(type===gl.FLOAT_VEC4)gl.uniform4fv(at,v)
  else if(type===gl.FLOAT_MAT4)gl.uniformMatrix4fv(at,false,v)
  else if(type===gl.SAMPLER_2D||type===gl.SAMPLER_2D_SHADOW){gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,v);gl.uniform1i(at,unit++)}
 }
}
