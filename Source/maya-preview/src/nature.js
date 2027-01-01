/* ---- shared by the three natural looks: a finely drawn background that is worked out once per window size, and the window of real looking glass ---- */
const NAT=`float fb(vec3 p){float a=0.,w=.5;for(int i=0;i<5;i++){a+=w*n3(p).x;p=p*2.03+vec3(1.7,9.2,3.1);w*=.5;}return a;}
`
/* a soft, camera-like blur from the small copies of the background */
const SOFT=`vec3 soft(sampler2D I,vec2 u,float l){if(l<.3)return textureLod(I,u,l).rgb;vec2 s=vec2(textureSize(I,0));float r=exp2(l)*.9;vec3 c=vec3(0);float a=ign(gl_FragCoord.xy)*6.283;for(float i=0.;i<9.;i++){float k=sqrt((i+.5)/9.),b=a+i*2.39996;c+=textureLod(I,u+vec2(cos(b),sin(b))*k*r*1.5/s,l*.72).rgb;}return c/9.;}
`
const GLASS=HEAD+SOFT+`in vec2 uv;out vec4 o;uniform sampler2D I;uniform vec2 R,SC;uniform vec4 O,VW;uniform vec3 C1,TI;uniform float K,SR,A;uniform int MD;
float box(vec2 p,vec2 b,float r){vec2 q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,q.y),0.)-r;}
float df(vec2 x){vec2 h=O.zw*.5,m=O.xy+h;float rc=MD==0?22.:MD==1?64.:34.;
 if(MD==0){float w=(1.-K)*(n3(vec3(x.x*.006,T*.8,1.)).x*46.+n3(vec3(x.x*.021,T*1.4,5.)).x*16.);return max(box(x-m,h,rc),(O.y+O.w)-K*(O.w+60.)+w-x.y);}
 float e=K*K*(3.-2.*K);vec2 c=mix(SC,m,e),b=mix(vec2(SR),h,e);float r=mix(SR,rc,e*e);vec2 d=x-c;float w=(1.-e)*e*4.;return box(d,b,min(r,min(b.x,b.y)))+w*(n3(vec3(normalize(d+.01)*1.6,T*1.1)).x*26.);}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;float d=df(x);if(d>26.)discard;vec2 g=vec2(df(x+vec2(1.,0.))-d,df(x+vec2(0.,1.))-d);float al=smoothstep(.8,-.8,d),e=clamp(-d/34.,0.,1.),b=pow(1.-e,2.4);vec3 c;
 vec2 q=(x-g*b*90.)/R;vec3 bl=soft(I,vec2(q.x,1.-q.y),mix(1.5,5.4,smoothstep(0.,.8,e)))*TI;float up=dot(g,normalize(vec2(-.45,-.9)));
 if(MD==2){c=bl*1.25+vec3(.46,.52,.38)*mix(.30,1.,smoothstep(0.,.9,e));c+=vec3(1.)*pow(max(up,0.),3.)*b*.8;c*=1.-.35*b*max(-up,0.);/* the place of the picture is dark from the start, so nothing flashes when it comes */c=mix(c,bl*.45+vec3(.010,.018,.010),smoothstep(3.,-9.,box(x-VW.xy-VW.zw*.5,VW.zw*.5,24.)));}
 else{c=bl*(MD==0?.30:.34)+(MD==0?vec3(.010,.014,.026):vec3(.002,.016,.028));c+=bl*b*.9;c+=(MD==0?vec3(1.,.86,.72):vec3(.75,.95,1.))*pow(max(up,0.),2.)*exp(d*.16)*(.14+.36*smoothstep(.75,1.,K));c+=vec3(.5,.6,.8)*pow(max(-up,0.),3.)*exp(d*.22)*.16;
  if(MD==1){vec3 ir=.5+.5*cos(6.283*(vec3(0.,.33,.67)+(x.x+x.y)*.0022+n3(vec3(x*.004,T*.12)).x*.8));c+=ir*exp(d*.14)*.17;}}
 float ed=exp(-abs(d+1.)*1.1);c+=(MD==2?vec3(1.):mix(C1,vec3(1.),.6))*ed*(MD==2?.6:.30)*(.35+.65*smoothstep(.75,1.,K));float sh=(1.-al)*exp(-max(d,0.)*.13)*.35;o=vec4(sqrt(1.-exp(-c*1.5))*al,al+sh)*A;}`
const Nature=(()=>{
 let cur=null,neu=null,key='',row=0,p=null;const N=14,near=(o,k,to,dt,r)=>{o[k]+=(to-o[k])*(1-Math.exp(-dt*r))},ti=[1,1,1],TI={beast:[1.02,.74,1.42],local:[.74,1.12,.96]}
 const free=()=>{Eng.free(cur);if(neu!==cur)Eng.free(neu);cur=neu=null;key='';row=0;Eng.add(0)}
 /* draws the background in strips, so no single picture takes long; the old one stays until the new one is ready */
 function bake(pr,uni,s,name){
  const E=Eng,gl=E.gl,w=Math.min(E.SW,2560),h=Math.round(E.SH*w/E.SW),k=[name,w,h,s.W,s.H].join()
  if(k!==key){if(neu&&neu!==cur)E.free(neu);if(cur&&cur.name!==name){E.free(cur);cur=null}key=k;row=0;neu=E.target(w,h,1+Math.floor(Math.log2(Math.max(w,h))),E.f16?gl.RGBA16F:gl.RGBA8);neu.name=name;gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);E.add(w*h*10.7)}
  if(row<N){gl.disable(gl.BLEND);gl.bindFramebuffer(gl.FRAMEBUFFER,neu.f);gl.viewport(0,0,w,h);gl.enable(gl.SCISSOR_TEST);const y0=Math.floor(h*row/N);gl.scissor(0,y0,w,Math.floor(h*(row+1)/N)-y0);E.use(pr,uni,{R:[s.W,s.H]});E.strip();gl.disable(gl.SCISSOR_TEST);gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,E.SW,E.SH)
   if(++row===N){E.bind(1,neu.t);gl.generateMipmap(gl.TEXTURE_2D);if(cur&&cur!==neu)E.free(cur);cur=neu}}
  if(cur)E.bind(1,cur.t);return !!cur
 }
 function glass(s,md,sc,sr){if(s.dlg<.002||!s.rect)return;const E=Eng,pr=E.prog('glass',FULLV,GLASS);if(!E.ready(pr))return;const r=s.pane||s.rect;E.use(pr,{R:[s.W,s.H],T:s.T,O:[r.x,r.y,r.w,r.h],VW:s.view?[s.view.x,s.view.y,s.view.w,s.view.h]:[0,0,1,1],C1:s.C1,TI:ti,I:1,K:s.kk,SC:sc,SR:sr,A:s.end?s.dlg:Math.min(1,s.dlg*8),MD:md});E.strip()}
 const tint=(s,dt)=>{const w=TI[s.mode]||[1,1,1];for(const i of[0,1,2])ti[i]+=(w[i]-ti[i])*(1-Math.exp(-dt*1.6));return ti}
 /* how far each orb is on its way: 0 at home, 1 arrived */
 const trip=(s,o,j,dt)=>{const k=s.trip&&s.trip.i===j?s.trip.k:s.foc===j&&s.dlg>0?1:0;o.tr=k>=(o.tr||0)?k:Math.max(k,(o.tr||0)-dt*.8);return o.tr*o.tr*(3-2*o.tr)}
 return {bake,glass,free,near,tint,trip,ti,warm:()=>Eng.prog('glass',FULLV,GLASS)}
})()
