// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// Looks for Developer: seven looks with their own backgrounds, startup movies and sounds. KryoSuite's own look stays the default, and with it nothing in this file does anything.
// The drawing and the name in the movies are the approved designs, letter for letter (HEAD, SCENES, circuit, field). The engine around them (choosing, switches, movie, sound, saving) is themes.js.
(() => {
  'use strict';
const THEMES={
 aglass:{name:'Prism',b:60/128,k:[0,1,2,3,4],s:[1,3]},abubble:{name:'Rubber pop',b:60/129,k:[0,.75,2,3.5,4,4.75],s:[1,3,5]},
 acube:{name:'Shatter',b:60/140,k:[0,.75,2.5,4,4.75],s:[2]},acore:{name:'Overload',b:60/118,k:[0,1,2,3,4],s:[1,3]},
 aripple:{name:'Undertow',b:60/172,k:[0,2.5,4,6.5,8],s:[1,3,5,7]},asilk:{name:'Black silk',b:60/153,k:[0,1.5,2.5,4,5.5],s:[1,3,5]},acyber:{name:'Cyberpunk',b:60/104,k:[0,.75,1.5,2,3.25,4,4.75],s:[1,3,5]}};
const HEAD=`#version 300 es
precision highp float;uniform vec2 R;uniform float T,M,K,H,N,Q,G,B,C;uniform vec4 Y;uniform sampler2D X,Z;out vec4 O;
#define S(a,b,x) ss(a,b,x)
float ss(float a,float b,float x){x=clamp((x-a)/(b-a),0.,1.);return x*x*(3.-2.*x);}
float h1(float n){return fract(sin(n*91.7)*4375.5);}
float h2(vec2 p){return fract(sin(dot(p,vec2(12.98,78.2)))*43758.5);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h2(i),h2(i+vec2(1,0)),f.x),mix(h2(i+vec2(0,1)),h2(i+1.),f.x),f.y);}
float fb(vec2 p){return .5*ns(p)+.27*ns(p*2.03+7.)+.15*ns(p*4.1+3.)+.08*ns(p*8.2);}
mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,-s,s,c);}
vec2 P(){return(gl_FragCoord.xy*2.-R)/min(R.x,R.y);}
float hw(){return min(1.45,.92*R.x/min(R.x,R.y));}
/* The wordmark as a picture, so light, glass and water can bend it. l is softness. */
float wd(vec2 p,float l){vec2 u=p/vec2(hw(),hw()*.25)*.5+.5;if(u.x<0.||u.x>1.||u.y<0.||u.y>1.)return 0.;return textureLod(X,u,l).r;}
/* Distance to the edge of the letters, in screen units: minus inside, plus outside. Only the themes that sculpt the name use it. */
float sd(vec2 p){vec2 u=p/vec2(hw(),hw()*.25)*.5+.5,k=clamp(u,.002,.998);return texture(Z,k).r*hw()+length((u-k)*vec2(2.,.5))*hw();}
float on(){return S(2.86,2.92,M)*(1.-S(5.15,5.85,M));}
float leave(){return S(5.0,5.9,M);}
/* In the workspace only: a soft light that travels with the brush sound, and a small ring where a key was pressed. */
vec3 touch_(vec3 c){if(Q<.99)return c;vec2 q=P();float z=B*max(1.,R.x/min(R.x,R.y))*.95;vec3 hi=normalize(c+.10)*1.25;c+=hi*exp(-pow((q.x-z+.10*sin(q.y*2.+T*.5))*2.1,2.))*C*.22;return c+hi*.22*exp(-pow((length(q-Y.xy)-Y.z*.55)*9.,2.))*Y.w*exp(-Y.z*2.6);}
void out_(vec3 c){c=touch_(c);c=mix(c,vec3(dot(c,vec3(.3,.6,.1))),.12*Q)*mix(1.,.62,Q);c*=S(0.,.35,M);c+=(h2(gl_FragCoord.xy+fract(T))-.5)/150.;O=vec4(c,1);}
`;
const SCENES={
aglass:`vec3 sp(float h){return .5+.5*cos(6.283*(h+vec3(0.,.33,.62)));}
void main(){vec2 p=P();float dr=S(2.86,3.05,M),build=S(0.,2.9,M),s=max(M-2.9,0.),go=S(5.02,5.68,M),op=M-5.72;
 float z=mix(3.0,1.55,1.-pow(1.-build,1.6));vec2 q=rot(.35+T*.02+.16*S(2.7,4.4,M))*p*z+vec2(0.,T*.05);vec2 g=floor(q),f=fract(q);float a=9.,b=9.;vec2 id;
 for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){vec2 o=vec2(i,j),h=vec2(h2(g+o),h2(g+o+31.));h=.5+.42*sin(T*.12+6.28*h);float d=length(o+h-f);if(d<a){b=a;a=d;id=g+o;}else if(d<b)b=d;}
 float ed=b-a,r=h2(id),ang=6.28*h2(id+5.);vec2 n=vec2(cos(ang),sin(ang));
 float li=pow(.5+.5*dot(n,normalize(vec2(sin(T*.21),.8))),5.);
 vec3 c=vec3(.018,.02,.028)+vec3(.09,.10,.13)*li*(.4+.6*r);
 float sweep=pow(.5+.5*sin(dot(p,n)*2.2+r*6.+T*.35+M*1.2),14.);
 float ray=exp(-pow((dot(p,normalize(vec2(1.,.38)))+2.3-s*2.1)*1.7,2.))*S(0.,.1,s);
 float pick=step(.62,h2(id+N*7.));c+=sp(dot(p,n)*.28+r*.5+T*.03)*sweep*(.24+.42*pick*S(0.,.6,K)*dr)*mix(.25,1.,build);
 c+=sp(dot(p,n)*.3+r*.4)*ray*(.10+.5*li);
 float ln=S(.055,.0,ed);c+=mix(vec3(.75,.85,1.),sp(p.x*.35+p.y*.2+T*.05),.65)*ln*(.14+.26*build*(1.-dr)+.55*ray);
 float set=exp(-s*3.4);vec2 off=n*(.011+.19*set*(.4+r));float e=S(2.84,3.02,M);
 vec3 t=vec3(0.),wt=vec3(0.);vec2 dir=normalize(vec2(1.,.10));float far=go*go*(1.1+.5*r);
 for(int i=0;i<9;i++){float h=float(i)/8.;vec3 k=clamp(vec3(1.6-abs(h-.10)*4.2,1.6-abs(h-.5)*4.2,1.6-abs(h-.90)*4.2),0.,1.);wt+=k;t+=k*wd(p+off*(1.+.25*h)-dir*(h-.5)*far,.3+go*4.5);}
 t/=wt;float shade=.86+.10*li+.16*ray;vec3 face=t*shade*(1.-.10*r)*(1.+1.2*go*(1.-go));
 float fade=1.-S(.55,1.,go);c=mix(c,c*.28,wd(p,4.6)*e*fade);c+=face*e*fade;
 c*=1.-.55*S(.35,1.,go)*(1.-S(5.72,6.3,M));
 float rim=length(p*vec2(.62,1.))-op*2.4;if(op>0.)c+=(sp(rim*.9+.2)*.55+.35)*exp(-abs(rim)*5.)*exp(-op*3.)*(.25+.9*ln+.5*li);
 out_(c);}`,
abubble:`float sm(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
void main(){vec2 p=P();float dr=S(2.88,2.92,M);vec3 red=vec3(.93,.13,.22),cy=vec3(.03,.66,.80),cr=vec3(1.,.95,.86),ink=vec3(.07,.045,.10),ye=vec3(1.,.78,.10);
 float bt=max(M-2.9,0.)/.4651,n0=min(floor(bt+.001),5.),ph=(bt-n0)*.4651,wipe=S(-.02,.02,length(p-vec2(.0,-.1))-pow(min(ph/.26,1.),.7)*3.4)*dr*step(.5,n0);
 float side=mod(n0+wipe,2.);vec3 A=mix(red,cy,side),C=mix(cy,red,side);A=mix(mix(ink,red*.9,S(.2,1.6,M)),A,dr);A=mix(A,vec3(.15,.06,.17),Q);C=mix(C,vec3(.55,.12,.24),Q);
 float px=2./min(R.x,R.y);vec3 c=A;
 vec2 hq=rot(.6)*p*13.;vec2 hc=fract(hq)-.5;float hs=.46*S(1.3,-1.4,p.y+.25*sin(p.x*1.6+T*.4));c=mix(c,A*.72,S(13.*px,-13.*px,length(hc)-hs));
 float st=S(.0,.02,sin(atan(p.y+1.4,p.x)*26.+T*.15));c=mix(c,A*1.13,st*.35*(1.-Q));
 float d=9.;float sx=max(1.,R.x/min(R.x,R.y)),call=S(2.35,2.86,M)*(1.-S(2.9,3.5,M))+S(5.12,5.60,M)*(1.-S(5.64,6.5,M));
 for(int i=0;i<9;i++){float f=float(i),t=T*.35+f*1.7;vec2 o=vec2(sin(t+f*f)*(.95*sx),cos(t*.83+f*2.1)*.86);o=mix(vec2(0.,-1.9),o,S(.1*f,.1*f+1.1,M));o=mix(o,vec2((f-4.)*.24,.03*sin(f*2.)),call*.82);
  d=sm(d,length(p-o)-(.10+.17*h1(f+3.))*(1.-.45*call),.24);}
 float s=max(M-2.9,0.),spring=exp(-s*6.5)*cos(s*24.)*.16*step(2.9,M),pull=S(5.12,5.62,M)*step(M,5.635),snap=S(5.635,5.72,M);
 float grow=S(2.42,2.96,M),lod=mix(5.6,.2,pow(grow,.6))+pull*2.6,th=mix(.20,.5,grow)-.10*pull;
 vec2 w=p;w.x*=1.+spring+pull*.42;w.y*=1.-spring-pull*.40;w=rot(-.045)*w;w.y+=.05*sin(w.x*3.2+T*1.4)*(.16+pull);
 float e=step(2.42,M)*(1.-snap),W=wd(w,lod),aa=mix(.10,.16,grow);
 float dw=(th-W)*mix(.34,.12,grow);d=sm(d,mix(9.,dw+.05,e*(1.-S(2.95,3.2,M)+S(5.1,5.4,M))),.12);
 c=mix(c,ink,S(px,-px,d-.028));c=mix(c,C,S(px,-px,d));float cut=S(px,-px,d+.055);c=mix(c,mix(C*1.18+.05,vec3(1.),.12),cut*S(.1,.6,fract(p.x*.5+p.y*.7+T*.03)));
 float dots=S(.0,-.02,d+.03)*S(8.*px,-8.*px,length(fract(rot(.3)*p*9.)-.5)-.17);c=mix(c,C*.8,dots*.6);
 float o3=0.,sh=0.,sh2=0.,dep=S(2.9,3.15,M)*(1.-pull);for(int i=0;i<12;i++){float a=float(i)*.5236;vec2 v=vec2(cos(a),sin(a))*.032;o3=max(o3,wd(w+v,lod+.8));sh2=max(sh2,wd(w+v+vec2(-.06,.075)*dep,lod+.8));}
 for(int i=1;i<7;i++)sh=max(sh,wd(w+vec2(-.011,.014)*float(i)*dep,lod+.8));
 c=mix(c,ink,e*S(th-aa-.06,th+aa-.06,max(max(o3,sh2),sh)));c=mix(c,ye,e*S(th-aa,th+aa,sh));c=mix(c,ink,e*S(th-aa,th+aa,o3)*(1.-S(th-aa,th+aa,W)));
 float gl=S(.55,.95,fract(w.x*.30-w.y*.22-s*.42))*S(3.1,3.4,M);c=mix(c,mix(cr,mix(cr,vec3(1.),.8),gl)*mix(1.,.93,S(.0,-.16,w.y)),e*S(th-aa*.6,th+aa*.6,W));
 float po=M-5.635;if(po>0.)c=mix(c,cr,exp(-abs(length(p)-po*3.2)*26.)*exp(-po*4.5)*.8);
 out_(c);}`,
acube:`void main(){vec2 p=P();float dr=S(2.88,2.92,M),bd=S(0.,2.9,M),slow=S(5.04,5.56,M),back=S(5.60,6.15,M);
 float ck=M<5.04?floor(T*18.):floor((1.-pow(1.-slow,2.))*9.);float row=floor(p.y*mix(7.,15.,h1(floor(ck*.5)))),j=(h1(row+ck)-.5);vec2 q=p;q.x+=j*(.42*H+.16*slow*(1.-back));
 float zz=mix(5.2,3.6,S(0.,1.,bd));q=q*zz+vec2(T*.12,-T*.20);
 vec2 r=vec2(1.,1.732),hh=r*.5,a=mod(q,r)-hh,b=mod(q-hh,r)-hh;vec2 g=dot(a,a)<dot(b,b)?a:b,id=q-g;
 float rnd=h2(floor(id*7.)),an=atan(g.x,g.y);float face=floor(mod((an+3.14159+1.0472)/2.0944,3.));
 float hx=max(abs(g.x),dot(abs(g),normalize(vec2(1.,1.732))));
 float climb=S(0.,.35,M*.36-(p.y*.5+.5)-.25*rnd+.12);float live=step(mix(.80,.25,bd),h2(floor(id*3.)+floor(T*.7+rnd*3.)))*max(climb,dr);
 float wave=exp(-pow((length(p)-(M-2.9)*1.5)*2.2,2.))*dr+exp(-pow((length(p)-(1.-back)*2.6)*2.4,2.))*S(5.58,5.7,M)*(1.-S(6.0,6.5,M));float pop=step(.66,h2(floor(id*5.)+3.))*min(wave,1.);
 vec3 ind=vec3(.23,.17,.78),dk=vec3(.030,.022,.10),orr=vec3(1.,.42,.10);
 float sh=face<.5?1.:(face<1.5?.50:.22);float inner=S(.5,.44,hx);
 vec3 c=dk*(.6+.7*sh)+ind*live*sh*(.32+.55*rnd)*mix(.5,1.,bd);c=mix(c,orr*(.35+.75*sh),pop*.9);
 float tw=step(.965,h2(floor(id*9.)+floor(T*1.3)));c+=vec3(.55,.45,1.)*tw*sh*.6;c*=mix(.62,1.,inner);c*=1.-.55*S(.7,2.3,length(p));
 /* The name is made of the same blocks: coarse first, finer with each slice of the chord, then solid. */
 float s=M-2.9,lv=s<.0?0.:s<.32?1.:s<.50?2.:s<.64?3.:s<.86?4.:5.;if(slow>0.)lv=slow<.35?4.:slow<.62?3.:slow<.86?2.:1.;float e=step(2.9,M)*(1.-S(5.50,5.58,M));
 vec2 w=p;w.x+=j*(.34*H+.55*slow*slow);float sz=.17*pow(.52,lv-1.);vec2 cl=floor(w/sz),lc=fract(w/sz);vec2 sp=lv>4.5?w:(cl+.5)*sz;float ld=lv>4.5?0.:max(0.,5.4-lv*1.1);
 float th=lv>4.5?.5:.36,W=S(th-.14,th+.14,wd(sp,ld)),ex=0.;for(int i=1;i<14;i++){float f=float(i);vec2 o=w+vec2(-.005,.005)*f;vec2 o2=lv>4.5?o:(floor(o/sz)+.5)*sz;ex=max(ex,S(th-.14,th+.14,wd(o2,ld)));}
 c*=1.-.60*wd(p,5.5)*e;c=mix(c,mix(ind*.42,ind*.75,S(.2,-.2,p.y)),e*ex*step(lv,4.5));
 vec3 top=vec3(.95,.93,1.);if(lv<4.5){float bev=S(.0,.12,min(min(lc.x,1.-lc.x),min(lc.y,1.-lc.y)));top=mix(ind*1.15,mix(vec3(.80,.76,1.),orr,step(.84,h2(cl+lv))),.35+.65*bev)*(.82+.25*h2(cl));}
 float run=exp(-pow((w.x+1.8-(s-.95)*1.9)*2.4,2.))*step(4.5,lv);top=mix(top,vec3(1.),run*.6);c=mix(c,top,e*W*step(lv,4.5));
 /* finished face: fat blocks. Pale fronts with rounded edges, and the same light and dark sides as the cubes behind them. */
 if(lv>4.5&&e>0.){float d=sd(w),qx=1.1/min(R.x,R.y),dx=9.,at=0.,ca=2.*hw()*30./2048.;for(int i=1;i<37;i++){float f=float(i)*.0026,v=sd(w+vec2(-f,f));if(v<0.){float lo=f-.0026,hi=f;for(int n=0;n<6;n++){float mid=(lo+hi)*.5;if(sd(w+vec2(-mid,mid))<0.)hi=mid;else lo=mid;}at=hi;dx=-qx;break;}if(v<dx){dx=v;at=f;}}
  c*=1.-.55*S(.09,-.02,sd(w+vec2(-.105,.125)))*e;
  if(dx<qx){vec2 y=w+vec2(-at,at);float ee=.004;vec2 gd=vec2(sd(y+vec2(ee,0.))-sd(y-vec2(ee,0.)),sd(y+vec2(0.,ee))-sd(y-vec2(0.,ee)));gd/=max(length(gd),1e-4);
   float bot=S(-.12,.12,-gd.y-gd.x);vec3 si=mix(ind*.30,ind*.92,bot)*.9;c=mix(c,si,S(qx,-qx,dx)*e);}
  vec2 cu=vec2((w.x/hw()*.5+.5)*2048.-154.,(.5-w.y/hw()*2.)*512.-136.)/30.;/* blocks are two cells wide, counted from each letter's own left edge */float X=cu.x+.5,st=X<42.?floor(X/7.)*7.:X<45.?42.:X<52.?45.:52.;bool ess=st==28.;cu.x=(cu.x-st)*.5;cu.y=ess?(cu.y<3.?cu.y/3.:cu.y<5.?1.+(cu.y-3.)*.5:2.+(cu.y-5.)/3.):cu.y*.5;cu.x+=st;vec2 f=fract(cu),m=min(f,1.-f);float groove=S(.0,.045,min(m.x,m.y)),lip=S(.045,.11,min(f.x,f.y)),low=S(.045,.11,min(1.-f.x,1.-f.y));
  float in_=S(.0,-.020,d);vec2 g2=vec2(sd(w+vec2(.004,0.))-d,sd(w+vec2(0.,.004))-d)/.004;float li=dot(g2,normalize(vec2(-.6,.8)));
  vec3 fc=vec3(.90,.87,1.)*(.97+.05*h2(floor(cu)));fc=mix(fc,vec3(1.),(1.-lip)*.75);fc=mix(fc,vec3(.70,.64,.96),(1.-low)*.55);fc=mix(vec3(.60,.53,.93),fc,.35+.65*groove);
  fc=mix(li>0.?mix(fc,vec3(1.),li):mix(fc,vec3(.52,.44,.95),-li),fc,in_);fc=mix(fc,vec3(1.),exp(-pow((w.x+1.8-(s-.95)*1.9)*2.4,2.))*.6);c=mix(c,fc,S(qx,-qx,d)*e);}
 float g1=wd(w+vec2(.05*H,0.),0.),g2=wd(w-vec2(.05*H,0.),0.),oo=e*S(.02,.2,H)*step(4.5,lv)*(1.-max(W,ex));c=mix(c,orr,oo*g1);c=mix(c,vec3(.35,.75,1.),oo*g2*.8);
 out_(c);}`,
acore:`/* One shot: a low, fast flight over a processor the size of a city, up over its core, and down through the name into the workspace. */
const vec3 g=vec3(.16,1.,.10);
bool core(vec2 c){return abs(c.x+.5)<6.&&abs(c.y+.5)<3.;}
bool street(vec2 c){return mod(c.x,5.)<.5||mod(c.y,7.)<.5;}
float hg(vec2 c){if(core(c)||street(c))return 0.;vec2 b=floor(c/vec2(5.,7.));float a=h2(b+3.),f=h2(c+.5),near=S(4.,15.,length(c*vec2(.7,1.)));float h=.10+.25*floor(f*4.)/4.+step(.45,a)*(.30+2.3*a*a*a)*step(.22,f);return h*mix(.42,1.,near);}
float wave(vec2 q){float s=M-2.9;if(s<0.||M>6.)return 0.;float r=length(q*vec2(.62,1.)),b=60./118.,k=mod(s,b);return exp(-pow((r-1.5-k*17.)*.55,2.))*exp(-k*2.2)*1.3;}
/* light running along the lines */
float run(float x,float id,float sp){float f=fract(x*.085-T*sp*(.5+h1(id))-h1(id+7.));return exp(-(1.-f)*22.)+.35*exp(-(1.-f)*5.);}
vec3 ground(vec2 q,float dist){vec2 c=floor(q);float aa=dist*.0045+.004,e=0.,sp=.45+.8*G+1.6*S(0.,2.6,M)*(1.-Q);vec2 f=q-c;
 float ax=mod(c.x,5.)<.5?1.:0.,ay=mod(c.y,7.)<.5?1.:0.;float base=.10;
 if(ax>.5){float l=f.x*7.,id=floor(l)+c.x*13.;float w=S(.16+aa*7.,.16,abs(fract(l)-.5));e+=w*(base+1.5*run(q.y,id,sp));}
 if(ay>.5){float l=f.y*7.,id=floor(l)+c.y*17.+91.;float w=S(.16+aa*7.,.16,abs(fract(l)-.5));e+=w*(base+1.5*run(q.x,id,sp))*(1.-.5*ax);}
 return vec3(.006,.012,.008)+(g*e+vec3(.7,1.,.6)*max(e-.75,0.))*(1.+2.2*wave(q));}
/* The name is a live circuit. ct: the copper traces. ml: the middle of each stroke, which the lightning follows. */
vec4 ct(vec2 q){vec2 u=vec2(q.x/10.8+.5,q.y/4.9+.5);return texture(Z,vec2(clamp(u.x,.001,.999),.5+.5*clamp(u.y,.002,.998)));}
vec4 ml(vec2 q){vec2 u=vec2(q.x/10.8+.5,q.y/4.9+.5);vec2 s=vec2(textureSize(Z,0));return texelFetch(Z,ivec2(clamp(u.x,0.,.9995)*s.x,clamp(u.y,.001,.998)*s.y*.5),0);}
/* a jagged line: straight runs between random corners, three sizes of corner */
float zz(float x,float k){float v=0.,a=1.;for(int i=0;i<3;i++){float n=floor(x),f=x-n;v+=a*(mix(h2(vec2(n,k)),h2(vec2(n+1.,k)),f)-.5);x=x*2.7+5.;k+=3.7;a*=.5;}return v;}
float bolt(float d,float w){d=abs(d);return S(w,w*.35,d)+.42*exp(-d/(w*2.6))+.10*exp(-d/(w*11.));}
vec3 die(vec2 q,vec3 rd,float dist){vec2 a=abs(q)-vec2(5.4,2.45);float bd=max(a.x,a.y),px=dist*.0016+.001;if(bd>0.){/* the lines that feed it */
  vec2 l=a.x>a.y?q.yx:q;float id=floor(l.x*5.),w=S(.17+px*8.,.17,abs(fract(l.x*5.)-.5));float o=a.x>a.y?a.x:a.y;float e=w*(.16+1.4*run((a.x>a.y?abs(q.x):abs(q.y))*1.6,id+33.,1.1));return vec3(.006,.012,.008)+g*e*(1.+2.5*wave(q))+vec3(.7,1.,.6)*max(e-.8,0.);}
 float s=M-2.9;
 /* the surface: banks of tiny cells, etched */
 vec2 m=q*vec2(1.6,2.2),b=floor(m);float r=h2(b+2.);vec2 dn=r<.5?vec2(26.,4.):vec2(5.,18.);vec2 k=fract(fract(m)*dn);float cell=S(.0,.2,k.x)*S(1.,.8,k.x)*S(0.,.2,k.y)*S(1.,.8,k.y);cell=mix(cell,.62,S(5.,12.,dist));
 float gap=S(.0,.05,min(min(fract(m.x),1.-fract(m.x)),min(fract(m.y),1.-fract(m.y))));vec3 c=vec3(.010,.022,.015)*(.6+.9*r)*(.45+.55*cell)*gap;
 c+=g*step(.90,h2(floor(m*dn)+floor(T*3.)))*cell*gap*.16;c+=g*.5*exp(-abs(bd+.16)*60.)+vec3(.6,1.,.5)*exp(-abs(bd+.02)*70.)*.5;
 /* copper, dark until the current reaches it */
 vec4 k4=ct(q);float d=k4.x,ag=s-k4.y,let_=k4.w,cu=S(px,-px,d),live=S(0.,.05,ag),gapd=S(.05,.0,d);c*=1.-.72*S(.09,.0,d)*let_;
 vec3 copper=mix(vec3(.020,.050,.032),vec3(.05,.13,.075),let_);c=mix(c,copper*(1.+.8*S(-.012,.0,d)),cu);
 float beat=.80+.30*K,pulse=run(k4.y*22.,k4.z,1.5),hot=exp(-max(ag,0.)*5.)*live,buzz=.88+.12*h2(vec2(k4.z,floor(T*24.)));
 float power=live*mix(.30+.75*pulse,(.80+.55*pulse)*beat*buzz,let_);
 c+=cu*(g*1.25+vec3(.50,.62,.36)*let_*S(-.002,-.013,d))*power+cu*vec3(1.1,1.5,.95)*hot*mix(.6,1.6,let_);
 c+=g*exp(-max(d,0.)*mix(46.,15.,let_))*(power*.26+hot*.5)*(1.-cu);
 /* light the arcs throw on the board below them */
 vec4 m4=ml(q);float near=exp(-abs(m4.x)*7.);c+=g*near*S(0.,.1,s-m4.w)*(.05+.10*h2(vec2(m4.z,floor(T*12.))));
 /* where the strike lands, current spreads through the board in jagged branches */
 float rr=length(q*vec2(.62,1.)),fr=s*7.5;if(s>0.&&s<1.1&&rr<fr){float an=atan(q.y,q.x*.62)*2.2282,id=floor(an);float o=(fract(an)-.5)*rr*.449+zz(rr*3.,id+floor(s*11.)*7.)*.34*min(rr,1.);c+=(g+vec3(.55,.8,.5))*bolt(o,.010+px)*exp(-(fr-rr)*.9)*S(0.,.9,fr-rr-.5*h1(id+floor(s*11.)))*S(1.1,.5,s)*S(.05,.3,rr)*1.5;}
 return c;}
/* Lightning that lives on the letters: it hangs just above the copper, crawls along each stroke and jumps. */
vec3 arcs(vec3 ro,vec3 rd,float far){vec3 c=vec3(0.);float s=M-2.9;if(s<0.||M>5.72||rd.y>-.02)return c;
 for(int i=0;i<4;i++){float f=float(i),y=.05+.07*f,t=(y-ro.y)/rd.y;if(t<0.||t>far+.6)continue;vec2 q=(ro+rd*t).xz;if(abs(q.x)>5.2||abs(q.y)>2.3)continue;vec4 m=ml(q);if(abs(m.x)>.35)continue;
  float ag=s-m.w;if(ag<0.)continue;float seed=floor(T*(9.+2.*f)+h1(m.z+f)*5.),id=m.z*3.+f*17.;float gate=step(mix(.10,.66,S(.1,.9,ag)),h2(vec2(id,seed)));
  float amp=.13+.035*f,o=m.x-zz(m.y*(1.5+.5*f)+seed*3.1,id+seed)*amp*2.;float part=S(.0,.10,fract(m.y*.55+h2(vec2(seed,id))) )*S(1.,.72,fract(m.y*.55+h2(vec2(seed,id))));
  float w=.0085+t*.0008;c+=mix(vec3(.75,1.35,.65),vec3(1.2,1.5,1.15),S(w,.0,abs(o)))*(S(w,w*.35,abs(o))+.40*exp(-abs(o)/(w*1.7)))*gate*mix(part,1.,exp(-ag*3.))*S(.35,.24,abs(m.x))*(.75+1.6*exp(-ag*5.)+.5*K);}
 /* on the beat, one long bolt runs the whole width of the name */
 if(s>.45&&M<5.4){float t=(.30-ro.y)/rd.y;vec2 q=(ro+rd*t).xz;float n=floor((s-.45)*118./60.),e=fract((s-.45)*118./60.),k=n*13.+floor(e*7.)*3.,x=(q.x+4.6)/9.2;if(x>0.&&x<1.){float o=q.y-.05-zz(q.x*.55+k,k)*1.25*S(0.,.12,x)*S(1.,.88,x),dir=mod(n,2.)<.5?x:1.-x;c+=vec3(.9,1.45,.8)*bolt(o,.013)*S(0.,.05,e*5.-dir)*exp(-max(e*5.-dir,0.)*1.5)*1.3;}}
 return c;}
/* The strike itself, out of the sky and into the middle of the chip. */
vec3 strike(vec2 p,vec2 hit){float s=M-2.88;if(s<0.||s>.62)return vec3(0.);float top=1.5,u=(p.y-hit.y)/(top-hit.y);if(u<-.02)return vec3(0.);float k=s<.09?1.:s<.22?2.:3.,v=0.,L=exp(-s*5.5)*(.72+.28*sin(s*70.));
 float x=mix(hit.x,hit.x+.32,u)+zz(u*4.5,k)*.42*S(0.,.25,u);v+=bolt(p.x-x,.011);
 for(int i=0;i<4;i++){float f=float(i),b=.24+.19*f;if(u>b)continue;float sg=mod(f,2.)<.5?-1.:1.,xb=mix(hit.x,hit.x+.32,b)+zz(b*4.5,k)*.42*S(0.,.25,b),l=(b-u)/(.20+.05*f);if(l>1.)continue;v+=.55*bolt(p.x-xb-sg*l*(.26+.05*f)-zz(l*3.,k+f*9.)*.16*l,.006)*(1.-l);}
 return vec3(.85,1.5,.75)*v*L*2.2*S(-.02,.0,u);}
vec3 world(vec3 ro,vec3 rd,out float dist){vec2 c=floor(ro.xz),sg=sign(rd.xz),inv=1./max(abs(rd.xz),1e-5);vec2 tx=(sg*(c-ro.xz)+max(sg,0.))*inv;float t=0.;int ax=0;dist=70.;vec3 lamp=normalize(vec3(.35,.8,-.45));
 for(int i=0;i<58;i++){float h=hg(c),y=ro.y+rd.y*t;
  if(t>0.&&y<h){dist=t;vec3 q=ro+rd*t;float u=ax==0?q.z:q.x,sh=ax==0?.55:.95;vec3 col=vec3(.016,.026,.020)*sh*(.5+.5*S(0.,h,y));/* walls: ribs, floors and rows of small lights */
   float r=h2(c+9.);float rib=S(.42,.36,abs(fract(u*8.)-.5));col*=.65+.35*mix(rib,.6,S(6.,16.,t));vec2 lc=vec2(floor(u*12.),floor(y*16.));float on=step(.80-.30*r,h2(lc+c*3.+floor(T*.8+h2(lc)*5.)*.37));vec2 lf=abs(fract(vec2(u*12.,y*16.))-.5);col+=mix(g,vec3(.75,1.,.65),h2(lc+1.))*on*S(.34,.22,lf.x)*S(.22,.12,lf.y)*.75*exp(-t*.06)*step(.12,h);
   col+=g*exp(-y*5.5)*.16*(1.+2.*wave(q.xz));col+=g*S(.035,.0,h-y)*(.35+1.5*wave(q.xz));return col;}
  float te=min(tx.x,tx.y);if(rd.y<0.){float th=(h-ro.y)/rd.y;if(th>=t&&th<te){dist=th;vec3 q=ro+rd*th;if(h<.001)return core(c)?die(q.xz,rd,th):ground(q.xz,th);
    vec2 f=abs(fract(q.xz)-.5);float ed=.5-max(f.x,f.y),r=h2(c+4.);vec3 col=vec3(.030,.046,.036)*(.45+.6*h);/* tops: fins, plates, a lit edge */
    float fin=r<.45?S(.30,.38,abs(fract(q.x*9.)-.5)):r<.7?S(.30,.38,abs(fract(q.z*9.)-.5)):1.-.6*S(.02,.0,abs(max(f.x,f.y)-.30));col*=mix(1.,.35+.65*fin,S(.10,.13,ed)*S(20.,8.,th));col+=g*S(.045+th*.002,.0,ed)*(.16+.25*step(.8,r)+1.7*wave(q.xz));
    if(r>.86)col+=vec3(.7,1.,.6)*S(.11,.06,length(q.xz-floor(q.xz)-.5))*(.3+.7*step(.5,fract(T*.7+r*9.)));return col;}}
  if(tx.x<tx.y){t=tx.x;tx.x+=inv.x;c.x+=sg.x;ax=0;}else{t=tx.y;tx.y+=inv.y;c.y+=sg.y;ax=1;}if(t>60.||(rd.y>0.&&ro.y+rd.y*t>3.2))break;}
 return vec3(0.);}
void main(){vec2 p=P();float D=3.75*1.6/hw();
 /* the camera */
 float u=clamp(M/2.9,0.,1.),arr=S(2.05,2.96,M),go=max(M-5.06,0.),pl=S(0.,.62,go);
 float z=mix(-46.,-3.2,pow(u,1.55));vec3 ro=vec3(.5+.16*sin(M*1.9)-.5*S(.86,1.,u),mix(.42,1.35,u*u),z);float pit=mix(.10,.16,u),rol=.16*sin(M*1.9)*(1.-arr);
 vec3 r1=vec3(.45*sin((M-3.9)*.35),D*(1.12-.045*(M-2.9))+.15,-.50*D);float p1=atan(r1.y,-r1.z);ro=mix(ro,r1,arr);pit=mix(pit,p1,arr);
 if(go>0.){ro=mix(ro,vec3(-.02,.02,0.),pl*pl);pit=mix(pit,1.45,pl);}
 float fl=S(.42,.58,go)*(1.-S(.60,.84,go));if(M>5.66){/* the workspace: a slow, high drift */float a=T*.05;ro=vec3(22.+14.*sin(a),4.3,30.+22.*cos(a*.7));pit=.62;rol=0.;p=rot(.55+a*.35)*p;p=rot(-.55-a*.35)*p;}
 float yaw=M>5.66?.5+T*.012:.05*sin(M*1.3)*(1.-arr);p+=.010*K*vec2(sin(M*90.),cos(M*77.));p=rot(rol)*p;
 vec3 f=vec3(sin(yaw)*cos(pit),-sin(pit),cos(yaw)*cos(pit)),ri=normalize(vec3(cos(yaw),0.,-sin(yaw))),up=cross(f,ri);vec3 rd=normalize(f*1.6+ri*p.x+up*p.y);
 float dist;vec3 c=world(ro,rd,dist);vec3 sky=arcs(ro,rd,dist);float fog=1.-exp(-dist*.050);vec3 fc=g*.050+vec3(.002,.008,.005);fc+=g*.22*exp(-abs(rd.y+.02)*9.);c=mix(c,fc,fog)+sky;if(M>2.86&&M<3.6){vec3 v=-ro;c+=strike(p,vec2(dot(v,ri),dot(v,up))*1.6/dot(v,f));}
 /* speed: thin streaks past the camera while it flies */
 float sp_=S(.4,2.3,M)*(1.-S(2.55,2.9,M));if(sp_>0.){float an=atan(p.y,p.x)*26.,id=floor(an);float rr=fract(length(p)*.55-T*(1.8+1.6*h1(id))+h1(id+3.));c+=mix(g,vec3(1.),.4)*S(.10,.0,abs(fract(an)-.5))*step(.72,h1(id*1.3))*exp(-(1.-rr)*9.)*S(.35,1.3,length(p))*sp_*.55;}
 c+=vec3(.75,1.7,.55)*exp(-pow((M-2.93)*11.,2.))*(.16+.55*exp(-dot(p,p)*1.2))*step(2.88,M);c=mix(c,vec3(.62,5.,.34)*(1.+.8*Q),fl*(.55+.45*exp(-dot(p,p)*.8)));
 c*=1.-.35*S(1.,2.4,length(p*vec2(.7,1.)));c=1.-exp(-c*1.7);out_(c);}`,
aripple:`void main(){vec2 p=P(),q=p*1.05;float t=T*.10+M*.05;float wv=0.;vec2 dsp=vec2(0.);
 float r=length(p),z=(M-2.9);for(int i=0;i<3;i++){float k=(z-.349*(1.+2.*float(i)))*2.1;if(k>0.){float x=exp(-pow((r-k)*6.,2.))*exp(-k*.55);wv+=x;dsp+=p/max(r,.05)*x*sin((r-k)*26.)*.09;}}
 q+=dsp;vec2 a=vec2(fb(q*1.3+t),fb(q*1.3-t+5.2)),b=vec2(fb(q*1.2+3.2*a+vec2(1.7,9.2)+t*1.3),fb(q*1.2+3.2*a+vec2(8.3,2.8)-t));float f=fb(q*1.1+3.4*b+.35*K);
 vec3 c=mix(vec3(.022,.012,.075),vec3(.10,.05,.36),S(.2,.7,f));c=mix(c,vec3(.02,.42,.50),S(.45,.9,b.x)*.85);c=mix(c,vec3(.98,.33,.42),pow(S(.52,.86,a.y*f*2.1),2.)*.75);
 float iso=abs(fract(f*9.+T*.05)-.5);c+=vec3(.55,.85,1.)*S(.07,.0,iso)*.085*(1.+2.6*K)*S(0.,2.,M);
 vec2 e2=vec2(.02,0.);float sl=fb((q+e2)*1.1+3.4*b)-f;c+=vec3(.8,.9,1.)*min(pow(max(sl*13.,0.),2.),1.6)*.13;
 c+=vec3(.45,.85,1.)*wv*.20;
 float e=on();vec2 w=p+dsp*.75+(b-.45)*(.030+.03*K)+vec2(0.,leave()*.6)*(a.x-.1);float bl=leave()*4.;
 vec3 tt=vec3(wd(w+dsp*.18+vec2(.006,0.),.3+bl),wd(w,.3+bl),wd(w-dsp*.18-vec2(.006,0.),.3+bl));
 float rf=wd(vec2(w.x+.02*sin(w.y*40.+T*3.),-w.y-.36*hw()*.62),2.2);c+=vec3(.35,.55,.9)*rf*e*.22*S(-.7,-.05,p.y);
 c*=1.-.45*wd(w,5.5)*e;c=mix(c,vec3(.95,.98,1.),tt*e);c+=vec3(.3,.6,1.)*wd(w,5.)*e*.16;
 c*=1.-.35*S(1.,2.4,length(p));out_(c);}`,
asilk:`/* Sheets of black silk woven from light. Each one is thousands of fine threads; where it twists edge-on the threads gather and it burns bright. */
vec3 sheet(vec2 p,float i,float t,float grow,float calmr){float x=p.x*.62+i*.37,ph=i*2.399;
 float taut=S(2.62,2.90,M)*(1.-S(2.95,4.3,M));float am=(1.-.90*taut);
 float c0=(.34*sin(x*1.15+t*.62+ph)+.16*sin(x*2.3-t*.47+ph*1.7))*am+(-.12+.07*i)*am;
 float tw=x*(1.25+.16*i)+t*(.50+.05*i)+ph*1.3;float w=(.30+.05*i)*sin(tw)+.09*sin(tw*2.1+1.+i);w*=am*grow+.0001;float aw=abs(w)+.010;
 float v=(p.y-c0)/aw;float px=2./min(R.x,R.y);float m=S(1.,1.-min(.5,px*2.5/aw)-.02,abs(v));if(m<=0.)return vec3(0.);
 float den=.034/(aw+.018);/* threads */
 float n=46.,q=v*n*.5+3.*sin(x*.8+i),wpx=px*n*.5/aw;float th=.5+.5*cos(q*6.2832);th=mix(pow(th,3.)*2.2,.68,S(.22,.62,wpx));
 float lit=.30+.95*pow(.5+.5*sin(x*1.5-t*.9+v*1.3+ph),4.);float ed=exp(-(1.-abs(v))*aw*42.)*.75;
 vec3 front=vec3(.80,.89,1.),back=mix(vec3(.16,.34,.95),vec3(.46,.24,.92),.5+.5*sin(x*.9+i*1.4));vec3 k=mix(back,front,S(-.10,.12,w));
 float reach=S(grow*3.4-1.9+.25,grow*3.4-1.9-.35,p.x/max(1.,R.x/R.y)*.95+.2*sin(i*3.));
 return k*(den*th*lit*1.15+ed*lit*.42)*m*reach*calmr;}
vec3 silks(vec2 p,float t,float pw){vec3 c=vec3(0.);for(int i=0;i<6;i++){float f=float(i),gr=S(.15+.30*f,1.6+.24*f,M);c+=sheet(p,f,t,gr,pw);}return c;}
void main(){vec2 p=P();float px=2./min(R.x,R.y),t=T*.42+M*.30,s=max(M-2.9,0.),asp=max(1.,R.x/R.y);
 float el=step(2.86,M)*(1.-S(5.75,6.0,M)),lv=S(5.04,5.72,M);vec3 c=vec3(.004,.005,.009)+vec3(.012,.020,.045)*exp(-dot(p*vec2(.45,1.),p*vec2(.45,1.))*1.6);
 float dim=mix(1.,.50,S(2.95,3.4,M)*(1.-S(5.2,5.9,M)));c+=silks(p,t,dim*mix(1.,.74,Q))*(1.+.8*G*(.5+.5*sin(T*3.1416-p.x*1.5)));
 /* polished black below, so everything has a faint double */
 float fy=-.175*hw()/1.45;
 /* the pull: every sheet is drawn tight into one line, and the name opens out of it */
 float ln=S(2.55,2.88,M)*(1.-S(2.92,3.35,M));c+=vec3(.86,.93,1.)*ln*(exp(-abs(p.y)*210.)*1.5+exp(-abs(p.y)*26.)*.35)*exp(-p.x*p.x*.28);
 if(el>0.){float open=1.-exp(-s*8.5);vec2 w=p;w.y/=max(open,.02);/* leaving, each row of threads slides away on its own */
  float row=floor(p.y*95.),rr=h1(row+3.);float sl=lv*lv*(1.6+2.6*rr)*(1.+.0*asp);w.x-=sl*(mod(row,2.)*2.-1.);float str=lv*.55;
  float d=sd(w),in_;if(lv>0.){float a=0.;for(int i=0;i<7;i++)a+=S(px*1.2,-px*1.2,sd(w+vec2((float(i)/6.-.5)*str,0.)));in_=a/7.*S(.5,.5-min(.45,.30+lv*.2),abs(fract(p.y*95.)-.5)*(lv>0.05?1.:0.))*(1.-S(.55,1.,lv));}else in_=S(px*.75,-px*.75,d);
  float ee=.006;vec2 gd=vec2(sd(w+vec2(ee,0.))-d,sd(w+vec2(0.,ee))-d)/ee;
  c*=1.-.62*exp(-max(d,0.)*13.)*open*(1.-lv);
  /* the face: polished platinum with the silk moving in it */
  vec3 rf=silks(w*vec2(.8,1.7)+gd*.14+vec2(.4,.05),t*1.15+2.,1.);float hz=S(-.10,.12,w.y+.035*sin(w.x*1.6+T*.5));vec3 fc=mix(vec3(.62,.70,.86),vec3(1.10,1.12,1.16),hz)+rf*.50;
  float be=S(-.0085-px,-.0085+px,d);float li=dot(gd,normalize(vec2(-.5,.86)));fc=mix(fc,li>0.?vec3(1.):vec3(.30,.38,.56),be*S(.08,.5,abs(li))*.85);
  float sw=exp(-pow((w.x-w.y*.7+2.2-s*2.0)*4.,2.));fc+=vec3(.9,.95,1.)*sw*.5;fc=mix(vec3(1.),fc,S(0.,.35,s));
  c=mix(c,fc,in_);c+=vec3(.55,.72,1.)*exp(-max(d,0.)*30.)*(1.-in_)*(.10+.5*exp(-s*4.))*(1.-lv);c+=vec3(.75,.86,1.)*sw*exp(-max(d,0.)*20.)*.25*(1.-lv);
  float ry=2.*fy-p.y;if(p.y<fy){float dr=sd(vec2(p.x+.004*sin(p.y*90.+T*2.),ry/max(open,.02)));c+=vec3(.42,.52,.70)*S(.012,-.012,dr)*exp((p.y-fy)*11.)*.40*open*(1.-S(0.,.4,lv));}}
 c*=1.-.42*S(1.,2.5,length(p*vec2(.75,1.)));c=1.-exp(-c*1.35);out_(c);}`,
acyber:`float bl(vec2 u,float k,out float win){float s=mix(5.,15.,k),x=u.x*s+k*17.+T*.05*(2.-k),i=floor(x),f=fract(x);float h=.15+.65*h1(i+k*31.)*h1(i*1.7+k*7.);h+=step(.4,f)*step(f,.6)*.10*step(.6,h1(i+5.));
 vec2 g=vec2(f*7.,u.y*70.);vec2 c=fract(g);win=step(.55,h2(floor(g)+i*13.+k*5.+floor(T*.13+h1(i))))*step(.25,c.x)*step(c.x,.75)*step(.3,c.y)*step(c.y,.7)*step(.08,f)*step(f,.92);return step(u.y,h);}
void main(){vec2 p=P(),u=gl_FragCoord.xy/R;float asp=max(1.,R.x/min(R.x,R.y));float dr=step(2.89,M);
 float tk=floor(T*20.),row=floor(u.y*mix(9.,34.,h1(tk+3.)));float tr=(h1(row+tk)-.5)*step(.55,h1(row*3.+tk*1.3));vec2 q=p;q.x+=tr*(.32*H+.10*K)*(1.-Q);
 vec3 ye=vec3(.96,.90,.10),pk=vec3(1.,.16,.52),bu=vec3(.28,.80,1.),ni=vec3(.018,.026,.075),gn=vec3(.55,1.,.20);
 float m3=mod(N,4.);vec3 sk=m3<.5?ye:m3<1.5?pk*.88:m3<2.5?ye:bu*.82;
 vec3 pre=mix(ni*1.2,vec3(.13,.05,.19),S(1.2,-1.,q.y));vec3 hot=mix(sk*1.02,sk*.72,S(-.9,1.1,q.y));vec3 cl=mix(vec3(.10,.07,.23),vec3(.012,.02,.06),S(-.9,1.,q.y));
 float calm=S(5.0,5.9,M);vec3 c=mix(pre,hot,dr);c=mix(c,cl,calm);float drk=mix(1.-dr,1.,calm);
 vec2 mo=q-vec2(.62*asp*.75,.38+.04*S(0.,3.,M));mo=mix(mo,q-vec2(0.,.08),dr*(1.-calm));float R0=mix(.34,.82+.03*K,dr*(1.-calm)),md=length(mo);
 float cr=fb(mo*5.+3.)*.5+fb(mo*13.)*.18;vec3 mc=mix(vec3(.80,.90,1.)*(.62+.55*cr),mix(vec3(.045,.03,.085),vec3(.09,.05,.13),cr),dr*(1.-calm));
 c+=bu*.22*exp(-max(md-R0,0.)*3.2)*drk;c=mix(c,mc,S(.006,-.006,md-R0));
 float ln=S(.055,.0,abs(fract((q.y+.06*sin(q.x*3.+T*.7)*ns(vec2(q.x*2.,T)))*13.-T*.4)-.5));c+=mix(pk,bu,S(-.8,.8,q.x))*ln*.10*S(R0+.02,R0-.3,md);
 vec2 cu=vec2(q.x*.5,(q.y+1.)*.5);float w0,w1,w2;float b0=bl(vec2(cu.x+.3,cu.y-.10),1.,w0),b1=bl(vec2(cu.x*1.05+T*.004,cu.y-.0),.45,w1),b2=bl(vec2(cu.x*1.2-T*.006,cu.y+.10),.0,w2);
 vec3 l0=mix(sk*.62,vec3(.055,.06,.16),drk),l1=mix(sk*.30,vec3(.030,.030,.095),drk),l2=mix(vec3(.05,.02,.07),vec3(.010,.012,.04),drk);
 c=mix(c,l0+bu*w0*.16*drk,b0);c=mix(c,l1+mix(pk,ye,h1(floor(cu.x*30.)))*w1*(.30*drk+.35),b1);c=mix(c,l2+mix(bu,pk,h1(floor(cu.x*17.)))*w2*.62,b2);
 float e=step(2.88,M)*(1.-S(5.55,5.9,M));vec2 w=p*(1.-.05*K)-vec2(0.,.05);float gs=leave();w.x+=tr*(.55*H+.12*K+gs*1.2);
 vec3 co[6];co[0]=bu;co[1]=pk;co[2]=gn;co[3]=vec3(.55,.25,1.);co[4]=vec3(1.,.45,.10);co[5]=bu;
 for(int i=5;i>=0;i--){float f=float(i)+1.;float sp=(.018+.115*K+.05*H+.30*gs)*f*.62;vec2 o=vec2(sp*(mod(N,2.)*2.-1.),sp*.16*sin(N*2.+f));float g=wd(w+o,0.);c=mix(c,co[i],S(.35,.6,g)*e*(.95-.09*f)*step(.30,1.-gs*h1(f)));}
 float f0=wd(w,0.);vec3 ft=mix(vec3(1.),vec3(.04,.02,.07),m3>2.5?0.:0.);float cut=step(.5,fract(p.y*42.))*S(-.02,-.14,p.y-.05);
 float ol=0.;for(int i=0;i<8;i++){float a=float(i)*.785;ol=max(ol,wd(w+vec2(cos(a),sin(a))*.011,0.));}c=mix(c,vec3(.05,.02,.08),S(.35,.6,ol)*e);c=mix(c,mix(ft,ft*.80,cut),S(.4,.6,f0)*e);
 float rn=ns(vec2(p.x*90.+p.y*9.,p.y*2.5+T*7.));c+=bu*pow(rn,14.)*.7*calm;
 out_(c);}`
};
/* Overload's name is a circuit: every stroke is a bus of four copper traces with 45 degree corners, ending in drilled pads, and the letters are wired to the edges of the chip.
 One texture, two maps stacked. Top: the traces (distance to copper, when the current arrives, a number per trace, 1 for letters and 0 for wiring).
 Bottom: the middle line of each stroke, for the lightning to follow (which side, how far along, a number per stroke, when it arrives). World units: the chip is 10.8 by 4.9. */
function circuit(){const W=2048,H=928,U=.152,X0=-27.2,Y0=-3.4,PX=W/10.8,wx=x=>(x+X0)*U,wy=y=>(y+Y0)*U;
 const L={K:[5,[[0,0],[0,8]],[[5,8],[5,7.4],[1.6,4],[5,.6],[5,0]]],r:[3.4,[[0,0],[0,4.4],[1.2,5.6],[3.4,5.6]]],y:[4.2,[[0,5.6],[0,1.2],[1.2,0],[4.2,0]],[[4.2,5.6],[4.2,-1.4],[3,-2.6],[.4,-2.6]]],o:[4.4,[[2.2,5.6],[1.2,5.6],[0,4.4],[0,1.2],[1.2,0],[3.2,0],[4.4,1.2],[4.4,4.4],[3.2,5.6],[2.2,5.6]]],
  S:[4.8,[[4.8,8],[1.2,8],[0,6.8],[0,5.2],[1.2,4],[3.6,4],[4.8,2.8],[4.8,1.2],[3.6,0],[0,0]]],u:[4.2,[[0,5.6],[0,1.2],[1.2,0],[4.2,0]],[[4.2,5.6],[4.2,0]]],i:[0,[[0,0],[0,5.6]]],t:[3.8,[[1.3,8],[1.3,1.2],[2.5,0],[3.8,0]],[[0,5.6],[3.8,5.6]]],e:[4.4,[[0,2.8],[4.4,2.8],[4.4,4.4],[3.2,5.6],[1.2,5.6],[0,4.4],[0,1.2],[1.2,0],[4.3,0]]]};
 const top=new Float32Array(W*H*4),mid=new Float32Array(W*H*4);for(let q=0;q<W*H;q++){top[q*4]=9;mid[q*4]=9;mid[q*4+3]=99;top[q*4+1]=99;}
 const seg=(m,a,b,s0,at,id,kind,reach,hw,sp,tip=0)=>{const dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy)||1e-6,px=v=>(v+5.4)*PX,py=v=>(2.45-v)*(H/4.9);
  const x0=Math.max(0,px(Math.min(a[0],b[0])-reach)|0),x1=Math.min(W-1,px(Math.max(a[0],b[0])+reach)|0),y0=Math.max(0,py(Math.max(a[1],b[1])+reach)|0),y1=Math.min(H-1,py(Math.min(a[1],b[1])-reach)|0);
  for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++){const X=(x+.5)/PX-5.4-a[0],Y=2.45-(y+.5)*4.9/H-a[1];const u=Math.max(0,Math.min(1,(X*dx+Y*dy)/(l*l))),ex=X-u*dx,ey=Y-u*dy,r=Math.hypot(ex,ey),q=(y*W+x)*4;
   if(m===mid){const raw=(X*dx+Y*dy)/l;if((tip&1&&raw<-.03)||(tip&2&&raw>l+.03))continue;if(r<Math.abs(m[q])){m[q]=(X*dy-Y*dx>0?1:-1)*r;m[q+1]=s0+u*l;m[q+2]=id;m[q+3]=at+(s0+u*l)*sp;}}else if(r-hw<m[q]){m[q]=r-hw;m[q+1]=at+(s0+u*l)*sp;m[q+2]=id;m[q+3]=kind;}}};
 const ring=(c,at,id,kind,R,w)=>{const px=(c[0]+5.4)*PX,py=(2.45-c[1])*(H/4.9),k=(R+.12)*PX;for(let y=Math.max(0,py-k|0);y<Math.min(H,py+k);y++)for(let x=Math.max(0,px-k|0);x<Math.min(W,px+k);x++){const r=Math.hypot((x+.5-px)/PX,(y+.5-py)/PX),q=(y*W+x)*4,d=Math.abs(r-R)-w;if(d<top[q]||r<R){top[q]=d;top[q+1]=at;top[q+2]=id;top[q+3]=kind;}}};
 const run=(p,at,id,kind,hw,sp,s=0)=>{for(let i=1;i<p.length;i++){seg(top,p[i-1],p[i],s,at,id,kind,.14,hw,sp);s+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);}return s;};
 /* a parallel copy of a path, corners kept sharp the way a board is routed */
 const beside=(p,o)=>p.map((c,i)=>{const n=(a,b)=>{const l=Math.hypot(b[0]-a[0],b[1]-a[1]);return[-(b[1]-a[1])/l,(b[0]-a[0])/l];};const e=i?n(p[i-1],c):n(c,p[1]),f=i<p.length-1?n(c,p[i+1]):e,k=o/(1+e[0]*f[0]+e[1]*f[1]);return[c[0]+(e[0]+f[0])*k,c[1]+(e[1]+f[1])*k];});
 const jobs=[];let x=0,n=0;for(const c of'KryoSuite'){const[w,...st]=L[c];const at=.10+Math.abs(wx(x+w/2))*.085;
  for(const p0 of st){n++;const p=p0.map(v=>[wx(v[0]+x),wy(v[1])]);let s=0;for(let i=1;i<p.length;i++){seg(mid,p[i-1],p[i],s,at,n,1,.36,0,.055,c==='o'?0:(i===1?1:0)|(i===p.length-1?2:0));s+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);}
   const shut=c==='o';[-.66,-.22,.22,.66].forEach((o,j)=>{const b=beside(p,o*U),id=n*4+j,out=j%2?.0:.34*U;if(shut){b[0]=[wx(x+2.2),wy(5.6-o)];b[b.length-1]=b[0];}else for(const[i,k]of[[0,1],[b.length-1,b.length-2]]){const l=Math.hypot(b[i][0]-b[k][0],b[i][1]-b[k][1]);b[i]=b[i].map((v,q)=>v+(v-b[k][q])/l*out);}
    const e=run(b,at,id,1,.0155,.055);
    if(!shut)for(const[i,k,s]of[[0,1,0],[b.length-1,b.length-2,e]]){const v=b[i],down=v[1]-b[k][1];jobs.push([v,down,b[i][0]-b[k][0],at+s*.055,id,j,p[i?p.length-1:0][0]]);}});}
  if(c==='i'){for(const[r,w]of[[.105,.0155],[.045,.03]])ring([wx(x),wy(8)],at+.05,n*4+1,1,r,w);seg(mid,[wx(x),wy(7.6)],[wx(x),wy(8.3)],0,at,n+20,1,.3,0,.055,3);}
  x+=w+2.55;}
 /* wiring: strokes that end pointing up or down carry on to the edge of the chip, spreading out in steps of 45 degrees */
 for(const[v,dy,dx,at,id,j,cx]of jobs){if(Math.abs(dy)>Math.abs(dx)){const g=dy>0?1:-1,far=2.33*g,lean=(v[0]-cx)*.9+Math.sign(cx)*.16,y1=v[1]+g*(.20+.9*Math.max(0,.12-(v[0]-cx)*Math.sign(cx))),y2=y1+g*Math.abs(lean);if((far-y2)*g>0){run([v,[v[0],y1],[v[0]+lean,y2],[v[0]+lean,far]],at,id+200,0,.0085,.16);ring([v[0]+lean,far],at+.35,id+200,0,.030,.010);}}}
 for(const[v,,,at,id]of jobs)ring(v,at,id,1,.030,.0135);
 /* loose nets around the name, so the whole chip is a working board */
 let k=5;const R=()=>(k=k*16807%2147483647)/2147483647;for(let i=0;i<120;i++){const side=R()<.5?-1:1,a=[(R()*2-1)*5.1,side*(1.5+R()*.8)],b=(R()<.5?-1:1)*(.3+R()*.9),c=(R()-.5)*.5,p=[a,[a[0]+b,a[1]],[a[0]+b+Math.abs(c)*Math.sign(b),a[1]+c]];if(Math.abs(p[2][0])>5.2||Math.abs(p[2][1])>2.3||Math.abs(p[2][1])<1.35)continue;const clear=p.every((c,i)=>{const e=p[i+1]||c;for(let u=0;u<=1;u+=.02){const X=((c[0]+(e[0]-c[0])*u+5.4)*PX)|0,Y=((2.45-c[1]-(e[1]-c[1])*u)*H/4.9)|0;if(top[(Y*W+X)*4]<.075)return false;}return true;});if(!clear)continue;const at=.35+Math.abs(a[0])*.09;run(p,at,500+i,0,.0085,.16);ring(p[0],at,500+i,0,.028,.010);ring(p[2],at+.2,500+i,0,.028,.010);}
 const all=new Float32Array(W*H*8);const put=(m,o)=>{for(let y=0;y<H;y++)all.set(m.subarray(y*W*4,(y+1)*W*4),((H-1-y)+o)*W*4);};put(mid,0);put(top,H);
 const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA16F,W,H*2,0,gl.RGBA,gl.FLOAT,all);for(const[a,b]of[[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,a,b);return t;}

/* How far every point is from the edge of the letters (exact, Felzenszwalb and Huttenlocher), so the name can be sculpted instead of pasted on. */
function field(g,smooth){const W=2048,H=512,big=1e6,src=g.getImageData(0,0,2048,512).data,run=ink=>{const a=new Float32Array(W*H),n=Math.max(W,H),f=new Float32Array(n),v=new Int32Array(n),z=new Float32Array(n+1);
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){const c=src[(y*W+x)*4+3]/255;const q=ink?Math.max(0,.5-c):Math.max(0,c-.5);a[y*W+x]=(ink?c>0:c<1)?q*q:big;}
  const line=(at,step,m)=>{for(let i=0;i<m;i++)f[i]=a[at+i*step];let k=0;v[0]=0;z[0]=-1e9;z[1]=1e9;for(let q=1;q<m;q++){let s;do{const r=v[k];s=(f[q]+q*q-f[r]-r*r)/(2*q-2*r);}while(s<=z[k]&&--k>-1);k++;v[k]=q;z[k]=s;z[k+1]=1e9;}k=0;for(let q=0;q<m;q++){while(z[k+1]<q)k++;const r=q-v[k];a[at+q*step]=r*r+f[v[k]];}};
  for(let x=0;x<W;x++)line(x,W,H);for(let y=0;y<H;y++)line(y*W,1,W);return a;};
 const o=run(true),i=run(false),d=new Float32Array(W*H);for(let q=0;q<W*H;q++)d[q]=(Math.sqrt(o[q])-Math.sqrt(i[q]))*2/W;
 /* light smoothing, so bevels have clean planes; none for thin serifs */
 for(let r=0;r<smooth;r++)for(const s of[1,W]){const c=d.slice();for(let q=2*s;q<W*H-2*s;q++)d[q]=(c[q-2*s]+c[q-s]*4+c[q]*6+c[q+s]*4+c[q+2*s])/16;}
 const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);const fl=new Float32Array(W*H);for(let y=0;y<H;y++)fl.set(d.subarray(y*W,y*W+W),(H-1-y)*W);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.R16F,W,H,0,gl.RED,gl.FLOAT,fl);for(const[a,b]of[[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,a,b);return t;}

  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)], B = document.body, now0 = () => performance.now(), DROP = 2.9, T = () => window.KSThemes && KSThemes.parts, app = () => typeof S === 'undefined' ? {} : S;
  // the pictures on the cards of the first screen and Settings: --dot of each design
  const DOTS = {aglass: "conic-gradient(from 40deg,#7fd8ff,#c59bff,#ff9bb5,#ffe08a,#8ff0c5,#7fd8ff)", abubble: "linear-gradient(120deg,#ed2138 50%,#08a8cc 50%)", acube: "linear-gradient(135deg,#6a5bff 60%,#ff6b1a 60%)", acore: "radial-gradient(circle,#efffcf,#79e01d 40%,#0a1206 75%)", aripple: "linear-gradient(140deg,#1a0f5c,#0b8f9c 55%,#ff6b78)", asilk: "radial-gradient(120% 60% at 20% 85%,#6f8dff,transparent 60%),linear-gradient(160deg,#05060a 40%,#dfeaff 52%,#2a3f8f 58%,#05060a 72%)", acyber: "linear-gradient(120deg,#f5e61a 34%,#ff2a85 34% 67%,#48ccff 67%)"};
  const OUT = [];      // looks left out of the picker for now: patch_themes_dev.py --without abubble
  const LOOKS = {}; for (const k of ['acyber', 'aglass', 'abubble', 'acube', 'acore', 'aripple', 'asilk'].filter(k => !OUT.includes(k))) { THEMES[k].dot = DOTS[k]; LOOKS[k] = THEMES[k]; }      // in the order of the design

  // ---------- the name for the movie: made on another processor thread, so the app goes on loading ----------
  // circuit() and field() run as they are; their calls to the graphics card are written down and done here afterwards
  function away(job, data) {
    return new Promise((good, bad) => {
      const code = 'const calls=[],gl=new Proxy({},{get:(_,n)=>/^[A-Z0-9_]+$/.test(n)?{c:n}:(...a)=>{calls.push([n,a]);return n==="createTexture"?{tex:1}:undefined}});\n' + circuit + '\n' + field
        + '\nonmessage=e=>{const d=e.data;if(d.job==="circuit")circuit();else field({getImageData:()=>({data:d.data})},0);const b=[];for(const[,a]of calls)for(const x of a)if(x&&x.buffer)b.push(x.buffer);postMessage(calls,b);};';
      const url = URL.createObjectURL(new Blob([code], { type: 'text/javascript' })), w = new Worker(url), end = () => { clearTimeout(t); w.terminate(); URL.revokeObjectURL(url); }, t = setTimeout(() => { end(); bad(Error('slow')); }, 20000);
      w.onmessage = e => { end(); good(e.data); }; w.onerror = e => { end(); bad(Error(e.message)); }; w.postMessage({ job, data }, data ? [data.buffer] : []);
    });
  }
  const again = (gl, calls) => { let t = null; for (const [n, a] of calls) { const r = gl[n](...a.map(x => x && x.c ? gl[x.c] : x && x.tex ? t : x)); if (n === 'createTexture') t = r; } return t; };
  function letters(k) {      // the wordmark as a picture, as in the design
    const c = getComputedStyle(B), font = `${c.getPropertyValue('--bw')} 100px ${c.getPropertyValue('--big')},system-ui`;
    return Promise.race([document.fonts.load(font, 'KryoSuite').catch(() => { }), new Promise(r => setTimeout(r, 1500))]).then(() => {
 const t=document.createElement('canvas');t.width=2048;t.height=512;const g=t.getContext('2d',{willReadFrequently:true});g.font=font;const m=g.measureText('KryoSuite');const s=Math.min(1700/m.width,3.6);
 g.font=font.replace('100px',100*s+'px');g.fillStyle='#fff';g.textAlign='center';const n=g.measureText('KryoSuite');g.fillText('KryoSuite',1024,256+(n.actualBoundingBoxAscent-n.actualBoundingBoxDescent)/2);
 if(k==='acube'){/* Shatter has its own fat block letters, drawn on a grid */
  const L={K:['##..##','##..##','##.###','#####.','#####.','##.###','##..##','##..##'],r:['','','######','######','##...','##...','##...','##...'],y:['','','##..##','##..##','##..##','##..##','######','.#####','....##','.#####'],o:['','','######','######','##..##','##..##','######','######'],S:['######','######','##....','######','######','....##','######','######'],u:['','','##..##','##..##','##..##','##..##','######','######'],i:['##','##','','##','##','##','##','##'],t:['..##..','..##..','######','######','..##..','..##..','..####','..####'],e:['','','######','##..##','######','##....','######','######']};
  g.clearRect(0,0,2048,512);g.lineJoin='round';g.strokeStyle='#fff';g.lineWidth=11;let x=154;for(const c of'KryoSuite'){const q=L[c];g.beginPath();q.forEach((l,j)=>[...l].forEach((v,i)=>{if(v==='#')g.rect(x+i*30,136+j*30,30,30);}));g.fill();g.stroke();x+=(Math.max(...q.map(l=>l.length))+1)*30;}}
      return { t, g };
    });
  }

  // ---------- drawing: the same doors as the painter of themes.js ----------
  const env = (list, b, t, fall) => { let v = 0; for (const x of list) { const d = t - DROP - x * b; if (d >= 0) v = Math.max(v, Math.exp(-d / fall)); } return v; }, clear = matchMedia('(prefers-reduced-motion: reduce)');
  function painter(cv, on) {
    let gl = null, more = null, made = {}, texs = {}, dists = {}, making = {}, lost = 0, none = null, work = 0, at = 0, begun = 0; const me = { ok: false, soft: false, at: 0 };
    const init = () => {
      gl = cv.getContext('webgl2', { antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'low-power' }); made = {}; texs = {}; dists = {}; making = {}; me.ok = !!gl; if (!gl) return;
      more = gl.getExtension('KHR_parallel_shader_compile'); const who = gl.getExtension('WEBGL_debug_renderer_info'); me.soft = !!who && /swiftshader|llvmpipe|basic render|software/i.test(gl.getParameter(who.UNMASKED_RENDERER_WEBGL));
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      none = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, none); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    };
    cv.addEventListener('webglcontextlost', e => { if (!on.mine(me)) return; e.preventDefault(); me.ok = false; made = {}; if (now0() - me.at > 36e5) lost = 0; me.at = now0(); lost++; on.lost();      /* a hiccup now and then over months is no reason to give up */ });
    cv.addEventListener('webglcontextrestored', () => { if (!on.mine(me) || lost > 3) return; init(); on.back(); });
    me.build = async k => {
      if (!me.ok) return null; if (made[k]) return made[k];
      const g = gl, p = g.createProgram(), parts = [[g.VERTEX_SHADER, '#version 300 es\nin vec2 a;void main(){gl_Position=vec4(a,0,1);}'], [g.FRAGMENT_SHADER, HEAD + SCENES[k]]].map(([t, s]) => { const o = g.createShader(t); g.shaderSource(o, s); g.compileShader(o); g.attachShader(p, o); return o; });
      g.bindAttribLocation(p, 0, 'a'); g.linkProgram(p);
      while (more && !g.isContextLost() && !g.getProgramParameter(p, more.COMPLETION_STATUS_KHR)) await new Promise(r => setTimeout(r, 30));
      if (made[k]) { g.deleteProgram(p); return made[k]; }
      if (g.isContextLost() || !me.ok || !g.getProgramParameter(p, g.LINK_STATUS)) { if (!g.isContextLost()) console.warn('[looks] no moving picture for', k, g.getShaderInfoLog(parts[1])); return null; }
      parts.forEach(o => g.deleteShader(o)); const u = {}; for (const n of 'RTMKHNQGXBCYZ') u[n] = g.getUniformLocation(p, n); if (k === 'acore') me.name(k).then(v => { if (v && on.mine(me)) on.again(); }); return made[k] = { p, u };      // Overload's workspace flies past the same chip
    };
    // the name, only when a movie needs it. false: it could not be made, so there is no movie
    me.name = k => making[k] = making[k] || (async () => {
      if (!me.ok) return false; const g0 = gl;
      try {
        const { t, g } = await letters(k), calls = k === 'acore' ? await away('circuit') : k === 'asilk' || k === 'acube' ? await away('field', g.getImageData(0, 0, 2048, 512).data) : null; if (gl !== g0 || !me.ok || !on.mine(me)) return false; if (calls) dists[k] = again(gl, calls);
        const x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, t); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); for (const w of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, w, gl.CLAMP_TO_EDGE); texs[k] = x; return true;
      } catch (e) { console.warn('[looks] no name for', k, e.message); return false; }
    })();
    me.has = k => !!(me.ok && made[k]); me.named = k => !!texs[k]; me.free = () => { me.ok = false; made = {}; const x = gl && gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); };
    me.draw = (k, o) => {
      const m = made[k]; if (!me.ok || !m) return false; const u = m.u, h = THEMES[k], t = o.s, live = t >= 0 && t < 6, Q = Math.min(1, Math.max(0, (t - 5.2) / .9)), now = now0(), busy = on.working() ? 1 : 0;
      work += (busy - work) * Math.min(1, .05 * Math.max(1, (now - at) / 16)); at = now; if (busy && !begun) begun = now + 500; if (!busy && work < .01) begun = 0;
      gl.viewport(0, 0, cv.width, cv.height); gl.useProgram(m.p); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, dists[k] || none); gl.uniform1i(u.Z, 1); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, texs[k] || none); gl.uniform1i(u.X, 0); gl.uniform2f(u.R, cv.width, cv.height);
      gl.uniform1f(u.T, clear.matches ? 12 : o.t % 3600); gl.uniform1f(u.M, Math.min(Math.max(0, t), 60)); gl.uniform1f(u.K, live ? env(h.k, h.b, t, .15) * (1 - Q) : 0); gl.uniform1f(u.H, live ? env(h.s, h.b, t, .11) * (1 - Q) : 0);
      gl.uniform1f(u.N, live ? Math.max(0, Math.floor((t - DROP) / Math.max(h.b, .43) + 1e-3)) : 0); gl.uniform1f(u.Q, Q); gl.uniform1f(u.G, work);
      // the same clock as the working sound: one brush stroke, one pass of light, two seconds
      const hum = on.hum(), w = (now - (hum && hum.began || begun || now)) / 2000, f = ((w % 1) + 1) % 1; gl.uniform1f(u.B, (Math.floor(w) % 2 ? -1 : 1) * (f * 2 - 1) * .92); gl.uniform1f(u.C, clear.matches || w < 0 ? 0 : work * Math.pow(Math.sin(Math.PI * f), 1.2)); gl.uniform4f(u.Y, o.y[0], o.y[1], Math.min(9, o.y[2]), o.y[3]);
      gl.drawArrays(gl.TRIANGLES, 0, 3); return true;
    };
    init(); return me;
  }
  // how many dots at most: three looks have fine lines. While a model works (busy goes from 0 to 1) fewer, in steps too small to see; the two with fine lines that are quick to draw keep more
  const FULL = k => /^a(core|silk|cube)$/.test(k) ? 2880 : 1600, SMALL = {}, px = (k, busy) => FULL(k) * Math.pow((SMALL[k] || 960) / FULL(k), Math.round(busy * 12) / 12);

  // ---------- on the page: only while a look is on ----------
  const full = g => String(g.name || '').replace(/NVIDIA |GeForce |AMD |Laptop GPU/g, '').replace(/\bSUPER\b/, 'Super').trim(), put = (e, t) => { if (e.textContent !== t) e.textContent = t; };
  const bar = (name, right, p, tip) => { const d = document.createElement('div'); d.className = 'bar'; d.innerHTML = '<span></span><small></small><em><i></i></em><small class="what"></small>'; return d; };
  let side = null, dressed = false, tick = 0, seen = null, said = '', more = '';      // side: Cards and Work, there in every look; dressed: one of the seven looks is on
  function cards() {      // the real cards, the chat's memory and the jobs: the same answer app.js gets every two seconds
    if (!side || document.hidden) return; const s = app().lastStatus || {}, c = side.firstChild, gs = s.gpus || [], rows = [...gs.map((g, i) => { const old = qa('#stats .gpu')[i]; return [full(g), KSSize.num(g.used) + ' of ' + KSSize.whole(g.total), Math.round(100 * g.used / (g.total || 1)), old ? old.title : '', old && old.querySelector('.gst') ? old.querySelector('.gst').textContent : '']; })]; if (s.ram) { const r = s.ram, old = q('#stats .gpu.ram'); rows.push(['RAM', KSSize.num(r.used) + ' of ' + KSSize.whole(r.total), Math.round(100 * r.used / r.total), old ? old.title : '', old ? old.querySelector('.gst').textContent : '']); }
    const m = (q('#ctx-text') || {}).textContent || '', n = /([\d.]+K?) \/ (\S+)/.exec(m); if (n) rows.push(['Context', n[1] + ' of ' + n[2], parseFloat(q('#ctx-bar').style.getPropertyValue('--p')) || 0, m, '']);
    const box = c.querySelector('.bars'), quick = q('#stats .speed'), sp = c.querySelector('.speed'); const now = quick && /^Now/.test(quick.textContent); put(sp.children[0], now ? 'Writing now' : 'Last answer'); put(sp.children[1], quick ? quick.textContent.replace(/^(Last|Now): -?/, '') || 'none yet' : ''); if (quick && sp.title !== quick.title) sp.title = quick.title;
    while (box.children.length > rows.length) box.lastChild.remove(); while (box.children.length < rows.length) box.append(bar());
    rows.forEach(([name, right, p, tip, what], i) => { const d = box.children[i]; put(d.children[0], name); put(d.children[1], right); if (d.title !== tip) d.title = tip; const v = d.querySelector('i'); if (v.style.width !== p + '%') v.style.width = p + '%'; put(d.children[3], what); });
    const jobs = [...(s.jobs || [])].sort((a, b) => (b.state === 'running') - (a.state === 'running') || (b.started || 0) - (a.started || 0)).slice(0, 3), list = side.querySelector('ul'), key = JSON.stringify([jobs.map(j => [j.id, j.state, j.stage, Math.round((j.progress || 0) * 100)]), s.later]); if (key === said) return; said = key;
    list.replaceChildren(...jobs.map(j => row((j.title || j.tool || 'Job').split('__').pop(), (j.state === 'running' ? 'Running' : j.state === 'queued' ? 'Waiting its turn' : j.state === 'error' ? 'Did not work' : 'Finished') + (j.state === 'running' && j.progress ? ', ' + Math.round(j.progress * 100) + '%' : '') + (j.stage ? ', ' + j.stage : ''), 'Open', 'jobs')), ...(+s.later && !(window.ksFull && ksFull.on()) ? [row(s.later + (s.later === 1 ? ' step' : ' steps') + ' set aside', 'Needs your yes', 'Look', 'later')] : []));
    if (!list.children.length) { const li = document.createElement('li'); li.innerHTML = '<small>Nothing is running.</small>'; list.append(li); }
  }
  function row(name, small, button, go) { const li = document.createElement('li'), a = document.createElement('span'), b = document.createElement('small'), c = document.createElement('button'); a.textContent = name; b.textContent = small; c.textContent = button; c.type = 'button'; c.onclick = e => { e.stopPropagation(); go === 'later' ? q('#later-btn') && q('#later-btn').click() : typeof openTab === 'function' && openTab('jobs'); }; li.append(a, b, c); return li; }
  function beat() { cards(); if (T()) { const live = q('#messages .steps.live .steps-btn'), n = live ? /\d+/.exec(live.textContent) : null; KSThemes.status(n && +n[0] > 1 ? 'Step ' + n[0] : ''); } }
  // the places of the design: the model's name at the right end of the chat's header, the name on top of the menu's column where the design has a column. The parts themselves move, so all their buttons go on working
  const spots = new Map(), move = (e, how, to) => { if (!e || !to) return; if (!spots.has(e)) { const c = document.createComment(''); e.before(c); spots.set(e, c); } to[how](e); };
  const home = e => { const c = spots.get(e); if (c) { c.replaceWith(e); spots.delete(e); } };
  function place(k) { const m = q('#model'), t = q('#chat-title'), b = q('.brand'), s = q('#sidebar'); if (m && t && t.nextElementSibling !== m) move(m, 'after', t); if (!/^a(cyber|glass|cube|core)$/.test(k)) home(b); else if (s && s.firstElementChild !== b) move(b, 'prepend', s); }

  // Cards and Work belong to every look, also to KryoSuite's own (it shows the cards in its top row, so there only Work is seen)
  function sections() {
    if (side || !q('#panel')) return; side = document.createElement('div'); side.id = 'kd-side'; side.innerHTML = '<section class="kd-pane"><h2>Cards</h2><div class="bars"></div><div class="speed"><span>Last answer</span><small></small></div></section><section class="kd-pane"><h2>Work</h2><ul></ul></section>';
    q('#panel').prepend(side); edge(); said = ''; cards(); tick = setInterval(() => dressed ? beat() : document.body.classList.contains('magic') || cards(), 400);
  }
  // The edge above the preview: always there, in every look and window. It goes from the very top down to a small rest of the preview. Remembered; double-click or Home = normal
  function edge() {
    const g = document.createElement('div'), KEY = 'panelSide', B = document.body; g.id = 'pv-grip'; g.tabIndex = 0; g.setAttribute('role', 'separator'); g.setAttribute('aria-orientation', 'horizontal'); g.setAttribute('aria-label', 'Height of the preview');
    g.title = 'Drag up or down to put the preview where you want it. Double-click: normal size. Arrow keys work too.'; side.after(g);
    // pulled up, a strip with its name and a button stays there, so there is always a way back to be seen
    const LOW = 34, strip = document.createElement('div'), back = document.createElement('button'), word = document.createElement('span'); strip.id = 'kd-back'; word.textContent = 'Cards and Work'; back.type = 'button'; back.textContent = 'Bring back'; back.title = 'Shows Cards and Work in full again, the preview goes back to its normal height'; strip.append(word, back); side.append(strip); back.addEventListener('click', e => { e.stopPropagation(); keep(null); });
    const panes = [...side.querySelectorAll('.kd-pane')], full = () => { const r = panes.map(p => p.getBoundingClientRect()).filter(x => x.height); return r.length ? Math.round(Math.max(...r.map(x => x.bottom)) - Math.min(...r.map(x => x.top))) : 0; };
    // a low or narrow window shows no Cards and Work by itself: there the edge starts at the top, and that height is remembered apart
    const small = matchMedia('(max-height:760px),(max-width:900px)'), REST = 130, key = () => KEY + (small.matches ? 'Small' : '');
    const most = () => { const p = q('#panel').getBoundingClientRect(), t = (side.offsetHeight ? side : g).getBoundingClientRect().top; return Math.max(LOW, Math.round(p.bottom - t - q('#tabs').offsetHeight - 20 - REST)); };
    // how tall the boxes are by themselves (all), and how tall Cards and Work are together (both); measured apart from what is set right now
    let all = 0, both = 0; const measure = () => { const c = side.className, h = side.style.height; side.style.height = ''; side.className = ''; all = small.matches ? 0 : full(); side.className = 'sized tall roomy'; both = full(); side.className = c; side.style.height = h; };
    const set = h => {
      const n = h === null || (small.matches ? h < LOW : Math.abs(h - all) <= 6); if (!n) h = Math.min(most(), Math.max(LOW, h));
      side.classList.toggle('sized', !n); side.classList.toggle('tall', !n && (small.matches || h > all)); side.classList.toggle('roomy', !n && h > all && h >= both + 4); side.classList.toggle('small', small.matches); side.style.height = n ? '' : h + 'px'; B.classList.toggle('sidefold', !n && h < 60); g.setAttribute('aria-valuenow', Math.round(n ? all : h)); return n ? null : h;
    };
    const keep = h => { const v = set(h); if (v === null) localStorage.removeItem(key()); else localStorage.setItem(key(), Math.round(v)); }, old = () => { const v = localStorage.getItem(key()); return v === null ? null : +v || 0; };
    const fit = () => { g.hidden = B.classList.contains('magic') || !q('#panel').offsetHeight; if (!B.classList.contains('sizing') && !g.hidden) { measure(); set(old()); } };
    g.addEventListener('pointerdown', e => {
      e.preventDefault(); g.setPointerCapture(e.pointerId); B.classList.add('resizing', 'sizing'); measure(); const from = side.offsetHeight, y = e.clientY; let h = null, raf = 0;
      const mv = v => { h = Math.max(small.matches ? 0 : LOW, from + v.clientY - y); if (!raf) raf = requestAnimationFrame(() => { raf = 0; set(h); }); };
      const up = () => { ['pointermove', 'pointerup', 'pointercancel'].forEach((n, i) => g.removeEventListener(n, i ? up : mv)); cancelAnimationFrame(raf); if (h !== null) keep(h); B.classList.remove('resizing', 'sizing'); };
      g.addEventListener('pointermove', mv); g.addEventListener('pointerup', up); g.addEventListener('pointercancel', up);
    });
    g.addEventListener('dblclick', () => keep(null));
    g.addEventListener('keydown', e => { const w = { ArrowUp: -1, ArrowDown: 1 }[e.key]; if (e.key === 'Home') { e.preventDefault(); keep(null); } else if (w) { e.preventDefault(); keep(side.offsetHeight + w * (e.shiftKey ? 100 : 30)); } });
    const seen = new ResizeObserver(fit); [side, ...side.children, B, q('#panel')].forEach(x => seen.observe(x)); addEventListener('resize', fit); fit();
  }
  document.addEventListener('DOMContentLoaded', sections);
  function dress() {      // the look is on the screen
    if (q('#panel')) place(document.body.dataset.th); if (dressed || !q('#panel')) return; dressed = true; sections(); more = q('#tab-more') ? q('#tab-more').innerHTML : ''; for (const w of ['#top', '#center', '#panel']) { const i = document.createElement('i'); i.className = 'kd-skin'; i.setAttribute('aria-hidden', 'true'); q(w).prepend(i); }
    seen = new MutationObserver(l => l.forEach(m => { const was = /\bhidden\b/.test(m.oldValue || ''), is = m.target.classList.contains('hidden'); if (was !== is) sound(is ? 'close' : 'open'); })); qa('.modal,#view-pop,#more-pop').forEach(m => seen.observe(m, { attributes: true, attributeFilter: ['class'], attributeOldValue: true })); window.dispatchEvent(new Event('resize'));
  }
  // app.js fits the tabs from the number that stands there: from the same number it finds the same tabs
  function undress() { [...spots.keys()].forEach(home); if (seen) seen.disconnect(); seen = null; if (dressed) { dressed = false; qa('.kd-skin').forEach(e => e.remove()); if (more) q('#tab-more').innerHTML = more; window.dispatchEvent(new Event('resize')); } }

  // ---------- sounds of the buttons, one quiet one per press ----------
  const sound = (...a) => { if (dressed && T()) T().ui(...a); }, near = (e, s) => dressed && e.target.closest ? e.target.closest(s) : null;
  const HOVER = '#sidebar .item,#new-chat,#tabs button,#top button,#send-btn,.ks-start button,#kd-side button,.km-row,#suggest button,.looks [data-k],.th-fx button';
  window.addEventListener('pointerover', e => { const b = near(e, HOVER); if (b && !b.contains(e.relatedTarget) && e.pointerType === 'mouse') sound('hover'); });
  document.addEventListener('click', e => {
    if (near(e, '#stop-btn') && T()) return T().stopped(); if (near(e, '.km-row,.km-c button')) return sound('keep'); if (near(e, '#kd-side button,#tabs button')) return sound('open');
    if (near(e, 'button,summary') && !near(e, '#send-btn,#settings-btn,#adv-btn,#more-btn,#later-btn,[data-k],[data-sw],[data-s],#th-skip,#th-begin')) sound('tap');
  }, true);
  document.addEventListener('keydown', e => {
    const i = near(e, '#input'); if (!i || !T()) return; if (e.key === 'Enter' && !e.shiftKey && !i.value.trim()) return sound('oops');
    if (e.repeat || e.key.length > 1 && e.key !== 'Backspace' || e.ctrlKey || e.metaKey || e.altKey) return; sound('key'); const r = i.getBoundingClientRect(); T().touchAt(Math.min(r.right, r.left + 12 + i.value.split('\n').pop().length * 7.8), r.top + Math.min(r.height / 2, 24), .5);
  }, true);
  const failed = m => !!m && [...m.querySelectorAll('.md strong, .md b')].some(x => x.textContent === 'Error:');

  // ---------- Settings: a part of its own at the top of the real window ----------
  function settings() {
    const save = q('#dialog-body #s-save'); if (!save || q('#kd-set') || !T()) return; const t = T(), d = document.createElement('section'); d.id = 'kd-set'; d.className = 'ks-set';
    d.innerHTML = '<h4>Theme</h4>' + t.looks(t.list()) + '<p class="th-note">KryoSuite itself has no startup movie. Glow and sound work with every theme.</p>' + t.glowRow()
      + '<div class="row"><span>Startup movie<small>Plays when the app opens</small></span><span class="th-two"><button type="button" class="kd-again">Play it</button>' + t.sw('movie', 'Startup movie') + '</span></div><div class="row"><span>Sound</span>' + t.sw('sound', 'Sound') + '</div>' + t.volRow() + '<div class="row"><span>Typing sound<small>A quiet key sound while you type, when Sound is on</small></span>' + t.sw('typing', 'Typing sound') + '</div>'
      + '<details class="kd-hear"><summary>Hear each sound</summary><div class="th-fx">' + t.sounds.map(([k, x]) => `<button type="button" data-s="${k}">${k === 'whoosh' ? 'Way into the workspace' : k === 'send' ? 'Sending a message' : x}</button>`).join('') + '</div></details>';
    save.closest('.form').before(d); t.marks(); d.addEventListener('click', e => { const s = e.target.closest('[data-s]'); if (s) t.hear(s.dataset.s); });
    d.querySelector('.kd-again').onclick = () => { if (typeof closeModals === 'function') closeModals(); if (t.working()) toast('A model is working right now. Try the movie again when it is done.', 6000); else KSThemes.play(); };
  }
  document.addEventListener('DOMContentLoaded', () => {
    const b = q('#dialog-body'); if (!b) return; new MutationObserver(settings).observe(b, { childList: true });
    new MutationObserver(() => { if (q('#dialog').classList.contains('hidden') && q('#kd-set') && T()) T().unhear(); }).observe(q('#dialog'), { attributes: true, attributeFilter: ['class'] });
    // a look brings its own colours: say so instead of doing nothing that can be seen
    q('#theme-btn').addEventListener('click', () => { if (side) toast('This theme has its own colors. Light and dark belong to the theme \u201CKryoSuite\u201D.', 5000); });
    // some looks have the side panel on the left: there it grows the other way
    const grip = q('#panel-grip'); const flip = e => { if (!side || getComputedStyle(q('#panel')).order !== '-1') return; const o = e.clientX, r = q('#panel').getBoundingClientRect(); const x = innerWidth - (o - r.left); Object.defineProperty(e, 'clientX', { get: () => x }); };
    grip.addEventListener('pointermove', flip, true);
  });
  window.KSDev = { LOOKS, painter, px, dress, undress, failed };
})();
