// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// Looks for Magic: KryoSuite's own look stays the default; six more can be chosen, each with a startup movie and sounds.
// The drawing, the movies and the sounds are the person's own designs, taken over as they are (HEAD, FX, THEMES, glassShapes, sound.js, audio/). Here they are wired to the real Magic.
// With the KryoSuite look there is no canvas, no graphics context and no movie; it has a few quiet sounds of its own (sound-kryo.js): everything is made when a look is chosen and thrown away when it is left.
(() => {
  'use strict';
  const q = s => document.querySelector(s), B = document.body, root = q('#magic'), OWN = 'kryosuite';
const THEMES={
 glass:{name:'Clear glass',dot:'radial-gradient(circle at 30% 20%,#fff9,transparent 42%),linear-gradient(130deg,#2b49c9,#a13bb0 45%,#f0704e 72%,#17a0a8)'},
 bubble:{name:'Soft bubbles',dot:'linear-gradient(#fff,#e3edf2 60%,#8fd3ee)'},
 cube:{name:'Indigo cube',dot:'linear-gradient(140deg,#a79cff,#4a3bc4 55%,#1d1470)'},
 core:{name:'Green core',dot:'radial-gradient(circle at 50% 50%,#d6ff7a,#4f9f1a 45%,#071204)'},
 ripple:{name:'Color ripple',dot:'linear-gradient(170deg,#ffd58a,#ec8a2b 50%,#b9560e)'},
 silk:{name:'Dusk silk',dot:'linear-gradient(170deg,#0d2a4d,#5d9ccb 55%,#dff1ff)'}
};
const HEAD=`#version 300 es
precision highp float;uniform vec2 R;uniform float T,I,W,B,C;uniform vec4 Y;out vec4 O;
float S(float a,float b,float x){x=clamp((x-a)/(b-a),0.,1.);return x*x*(3.-2.*x);}
float h1(float n){return fract(sin(n*91.7)*4375.5);}
float h2(vec2 p){return fract(sin(dot(p,vec2(12.98,78.2)))*43758.5);}
mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,-s,s,c);}
vec2 P(){return(gl_FragCoord.xy*2.-R)/min(R.x,R.y);}
void out_(vec3 c){vec2 q=P();float z=B*max(1.,R.x/min(R.x,R.y))*.95,l=exp(-pow((q.x-z+.10*sin(q.y*2.+T*.5))*2.3,2.))*C;
 float lum=dot(c,vec3(.3,.6,.1));vec3 hi=normalize(c+.12)*1.25;c+=hi*l*(lum>.6?-.045:.13);
 float d=length(q-Y.xy),k=Y.z;c+=hi*(lum>.6?-.10:.16)*exp(-pow((d-k*.55)*9.,2.))*Y.w*exp(-k*2.6);c+=(h2(gl_FragCoord.xy)-.5)/200.;O=vec4(c,1);}
`;
const FX={
silk:`void main(){vec2 u=gl_FragCoord.xy/R,p=P();float a=R.x/R.y;
 vec3 c=mix(vec3(.17,.39,.60),vec3(.025,.085,.19),S(0.,1.,u.y+.12*sin(u.x*3.+T*.1)));
 c+=vec3(.20,.30,.36)*exp(-length((u-vec2(.68,.28))*vec2(1.2,2.2))*2.6);
 float open=S(.02,.6,I),x=u.x*a;
 for(int i=0;i<7;i++){float f=float(i),t=T*(.16+.02*f)+f*.37;
  float amp=mix(.01,.13+.012*f,open)*(1.+W*.5);
  float w=.46+amp*sin(x*1.35+t*1.7+f*.22)+amp*.55*sin(x*2.6-t*1.2+f*.5)+(f-3.)*.018*open;
  float d=u.y-w,th=.05+.05*sin(x*1.1+t+f);
  float body=S(0.,.004,-d)*exp(d/(abs(th)+.03));
  float edge=exp(-abs(d)*(260.+120.*sin(x*2.+t*2.+f)));
  float along=S(-.1,.35,u.x)*S(1.15,.6,u.x)*(.55+.45*sin(x*1.7+t*1.3+f*1.1));
  float draw=S(u.x-.15,u.x+.1,I*2.2);
  c+=(vec3(.42,.68,.88)*body*.13+vec3(.85,.95,1.)*edge*.34)*along*draw;}
 for(int i=0;i<26;i++){float f=float(i);vec2 q=vec2(fract(h1(f)+T*.006*(.4+h1(f+9.))),.46+.2*(h1(f+3.)-.5)+.09*sin(T*.3+f+h1(f)*6.));
  vec2 e=(u-q)*vec2(a,1.);float tw=pow(.5+.5*sin(T*(.6+h1(f+5.))+f*2.),3.);c+=vec3(.9,.97,1.)*tw*open*.0000135/(dot(e,e)+.000012);}
 c+=vec3(.7,.88,1.)*exp(-pow((I-.72)*9.,2.))*.35*exp(-abs(u.y-.46)*3.);
 c*=S(0.,.12,I);out_(c);}`,
ripple:`void main(){vec2 u=gl_FragCoord.xy/R;float a=R.x/R.y,x=u.x*a;
 vec3 lo=vec3(.62,.27,.05),hi=vec3(.47,.17,.03);
 vec3 c=mix(lo,hi,S(0.,1.,u.y+.1*sin(x+T*.08)));
 c+=vec3(.10,.06,.01)*exp(-length((u-vec2(.2,.1))*vec2(1.,1.6))*1.8);
 float rise=S(.05,.75,I);
 for(int i=0;i<5;i++){float f=float(i),t=T*(.13+.03*f);
  float w=mix(-.35,.17+.095*f,rise-.0)+ (.05+.016*f)*(1.+W)*sin(x*(1.25-.1*f)+t*2.+f*1.4)+.022*sin(x*2.7-t*2.6+f);
  float d=w-u.y;float px=1.6/R.y;
  float m=S(-px,px,d);
  c=mix(c,c+vec3(.085,.05,.018)*(1.-S(0.,.42,d)),m*.85);
  c+=vec3(1.,.90,.70)*exp(-abs(d)*R.y*.42)*.20*(.5+.5*sin(x*1.4+t*3.+f*2.));}
 vec2 q=(u-vec2(.5,.5))*vec2(a,1.);float r=length(q),k=I*1.7;
 for(int i=0;i<3;i++){float z=k-.22*float(i);c+=vec3(1.,.93,.8)*exp(-abs(r-z)*28.)*.22*S(0.,.1,z)*S(1.35,.5,z)*S(1.,.8,I);}
 c=mix(vec3(1.,.96,.88),c,S(0.,.16,I));out_(c);}`,
bubble:`void main(){vec2 u=gl_FragCoord.xy/R,p=P();float a=R.x/R.y;
 vec3 c=mix(vec3(.855,.905,.93),vec3(.985,.992,.995),S(0.,.75,u.y));
 c=mix(c,vec3(.74,.88,.94),.5*S(.34,.0,u.y+.03*sin(u.x*a*2.+T*.25)));
 c=mix(c,vec3(.62,.84,.92),.42*S(.19,.0,u.y+.03*sin(u.x*a*2.6-T*.3+1.)));
 float grow=S(.12,.7,I);
 for(int i=0;i<16;i++){float f=float(i),s=.05+.17*h1(f+2.);
  float y=fract(h1(f+7.)+T*(.011+.012*h1(f))*(1.+W*0.));
  vec2 q=vec2((h1(f)*2.4-1.2)*max(1.,R.x/min(R.x,R.y))+.07*sin(T*.3+f),y*3.-1.5)*mix(.05,1.,grow);
  s*=mix(.2,1.,grow);vec2 e=p-q;float d=length(e)-s,px=3./min(R.x,R.y);
  float in_=S(px,-px,d),fade=S(1.5,.9,abs(q.y));
  vec3 g=mix(vec3(1.),vec3(.70,.88,.95),S(-s,.0,d)*.75);
  c=mix(c,g,in_*.55*fade);c=mix(c,vec3(.45,.74,.86),exp(-abs(d)*150.)*.30*fade);
  float hl=length((e-s*vec2(-.32,.42))*vec2(1.,1.5))/s;c=mix(c,vec3(1.),S(.26,.08,hl)*.9*fade);}
 float r=length(p),k=I*2.6;
 for(int i=0;i<4;i++){float z=k-.3*float(i);c=mix(c,vec3(.35,.72,.88),exp(-abs(r-z)*42.)*.42*S(0.,.1,z)*S(2.2,.7,z)*S(1.,.8,I));}
 float drop=length((p-vec2(0.,mix(1.7,0.,S(0.,.14,I))))*vec2(1.,.92))-.07;
 c=mix(c,vec3(.25,.66,.85),S(.01,-.01,drop)*S(.24,.14,I));
 out_(c);}`,
glass:`uniform vec4 L[7];uniform vec2 Lr[7];uniform float Lk;uniform vec3 Pt;
/* The wallpaper: big folded sheets of color, bright enough to bend and dark enough to read on. */
vec3 wall(vec2 p){float t=T*.07;vec3 c=mix(vec3(.10,.22,.62),vec3(.05,.09,.36),S(.9,2.4,p.y+.25*sin(p.x*.8+t)));
 for(int i=0;i<6;i++){float f=float(i),w=.78-.36*f+(.24+.03*f)*sin(p.x*(.82+.13*f)+t*(1.6-.2*f)+f*2.1)+.10*sin(p.x*(1.9-.15*f)-t*1.9+f*1.3)+p.x*(.20-.11*f);float d=w-p.y;
  vec3 a=i==0?vec3(.23,.24,.80):i==1?vec3(.46,.20,.74):i==2?vec3(.74,.17,.53):i==3?vec3(.84,.29,.27):i==4?vec3(.47,.13,.44):vec3(.05,.33,.48);vec3 b=i==0?vec3(.38,.52,.98):i==1?vec3(.70,.35,.90):i==2?vec3(.95,.38,.50):i==3?vec3(.96,.53,.30):i==4?vec3(.80,.25,.46):vec3(.10,.58,.62);
  c*=1.-.30*exp(-max(-d,0.)*7.)*step(d,0.);vec3 s=mix(b,a,S(0.,.62,d));s+=.10*exp(-max(d,0.)*26.);c=mix(c,s,S(-.0022,.0022,d));}

 return c*.86;}
float bx(vec2 p,vec4 b,float r){vec2 q=abs(p-b.xy)-b.zw+r;return length(max(q,0.))+min(max(q.x,q.y),0.)-r;}
float U(vec2 p){float d=9.;for(int i=0;i<7;i++){float e=bx(p,L[i],Lr[i].x);float h=max(Lk-abs(d-e),0.)/max(Lk,1e-4);d=min(d,e)-h*h*Lk*.25;}return d;}
void main(){vec2 p=P();float px=2./min(R.x,R.y),d=U(p),e=px*.75;vec2 n=vec2(U(p+vec2(e,0.))-d,U(p+vec2(0.,e))-d)/e;n/=max(length(n),.001);
 vec3 c=wall(p);float sh=U(p-vec2(0.,-.022));c*=1.-.34*exp(-max(sh,0.)*15.)*S(-px,px,d);c+=.07*exp(-pow((sh-.018)*46.,2.))*max(-n.y,0.);
 if(d<px){float D=max(-d,0.),w=.062,x=clamp(D/w,0.,1.),k=1.-x,b=1.-sqrt(max(1.-k*k,0.));
  vec2 o=-n*(b*.30+k*k*.035);vec3 g=vec3(wall(p+o*.93).r,wall(p+o).g,wall(p+o*1.08).b);
  float lum=dot(g,vec3(.3,.6,.1));g=mix(g,vec3(lum),-.18);g*=mix(1.06,.70,x);g+=vec3(.045,.05,.07)*x;
  float lt=.65+.18*sin(T*.23)+(Pt.x)*.25;vec2 ld=vec2(cos(lt+.9),sin(lt+.9));float dl=dot(n,ld);
  float rim=exp(-D/(px*1.5)),soft=exp(-D*34.);g+=vec3(1.)*rim*(.16+.95*pow(max(dl,0.),2.5)+.70*pow(max(-dl,0.),3.5));g+=vec3(1.)*soft*(.24*pow(max(dl,0.),2.)+.13*pow(max(-dl,0.),2.));g-=.10*exp(-pow((D-.040)*60.,2.))*(.5-.5*dl);
  float hv=0.;for(int i=0;i<7;i++)hv=max(hv,Lr[i].y*S(.01,-.02,bx(p,L[i],Lr[i].x)));vec2 pd=p-Pt.xy;g+=(vec3(.30)+g*.35)*exp(-dot(pd,pd)*13.)*hv*.62;
  float a=S(px*.75,-px*.75,d);c=mix(c,g,a);}
 c=mix(vec3(.03,.04,.12),c,S(-.02,.10,I));out_(c);}`,
cube:`mat3 M;float G;
float map(vec3 p){p=M*p;vec3 k=clamp(floor(p/G+.5),-1.,1.);vec3 q=abs(p-G*k)-.17;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-.125;}
void main(){vec2 p=P();float e=S(.0,.62,I);e=e*e*(3.-2.*e);
 G=mix(3.6,.655,e)+.05*(.5+.5*sin(T*.8))+W*.16*(.5+.5*sin(T*4.));
 float a=T*.22+(1.-e)*5.,b=.55+.18*sin(T*.17)+(1.-e)*2.;
 mat2 A=rot(a),C=rot(b);M=mat3(A[0][0],0.,A[0][1],0.,1.,0.,A[1][0],0.,A[1][1])*mat3(1.,0.,0.,0.,C[0][0],C[0][1],0.,C[1][0],C[1][1]);
 vec3 c=mix(vec3(.085,.05,.35),vec3(.34,.27,.80),S(-1.3,1.5,p.y+.25*sin(p.x*1.3+T*.15)));
 vec2 cp0=p-vec2(0.,.2);c+=vec3(.36,.30,.62)*exp(-dot(cp0,cp0)*1.5)*.55;
 for(int i=0;i<3;i++){float f=float(i);c+=vec3(.5,.45,.9)*.05*S(.5,.0,abs(p.y-.5+f*.55-.18*sin(p.x*1.1+T*.2+f*2.)));}
 float oy=R.y>R.x*1.2?mix(.2,-1.38,S(.8,1.,I)):.2;vec2 cp=p-vec2(0.,oy);vec3 ro=vec3(0.,0.,6.2),rd=normalize(vec3(cp*.50,-1.));
 float t=2.2,gl=0.,hit=0.,cov=9.,tc=0.;
 for(int i=0;i<64;i++){float d=map(ro+rd*t);gl+=.012/(1.+d*d*60.);if(d/t<cov){cov=d/t;tc=t;}if(d<.002){hit=1.;break;}t+=d*.85;if(t>12.)break;}
 float al=hit>.5?1.:S(1.3/min(R.x,R.y),0.,cov);if(hit<.5)t=tc;
 if(al>.01){vec3 q=ro+rd*t;vec2 h=vec2(.003,0.);vec3 n=normalize(vec3(map(q+h.xyy)-map(q-h.xyy),map(q+h.yxy)-map(q-h.yxy),map(q+h.yyx)-map(q-h.yyx)));
  float fr=pow(1.-max(dot(n,-rd),0.),2.6),li=max(dot(n,normalize(vec3(-.5,.8,.6))),0.);
  vec3 r=reflect(rd,n);float sp=pow(max(dot(r,normalize(vec3(-.5,.8,.6))),0.),42.);
  float sky=S(-.3,.9,r.y);
  vec3 body=mix(vec3(.24,.17,.70),vec3(.56,.50,1.),li);
  vec3 s=body*(.55+.5*li)+vec3(.70,.66,1.)*fr*.75+vec3(.8,.78,1.)*sky*.16+sp*.9;
  c=mix(c,s,al*mix(.62,.95,fr+sp)*S(12.,8.,t));}
 c+=vec3(.55,.48,1.)*gl*.35;
 c+=vec3(.9,.87,1.)*exp(-pow((I-.64)*13.,2.))*.5*exp(-length(p)*1.1);
 c*=S(0.,.1,I);out_(c);}`,
core:`uniform float X;float map(vec3 p){float k=S(.0,.65,I),r=mix(.25,1.02,k)+W*.05*sin(T*6.);
 float am=mix(.34,.085,k);p+=.12*sin(p.yzx*2.3+T*.5);float n=sin(p.x*3.1+T*.9)*sin(p.y*3.4-T*.7)*sin(p.z*2.9+T*.8)+.5*sin(p.x*6.3-T*1.1+p.z*2.)*sin(p.y*5.7+T*.9);
 return(length(p)-r-n*am)*.62;}
void main(){vec2 p=P(),q=p-vec2(X,mix(.2,R.y>R.x*1.2?-1.38:.06,S(.75,1.,I)));float r=length(q);
 vec3 c=vec3(.008,.022,.006)+vec3(.10,.26,.03)*exp(-r*1.15)*S(0.,.4,I);
 for(int i=0;i<5;i++){float f=float(i),z=1.25+f*.2+.03*sin(T*.5+f);float an=atan(q.y,q.x);
  float arc=S(.15,.85,sin(an*(1.+f)+T*(.22-.09*f)+f*2.)*.5+.5);c+=vec3(.36,.75,.12)*exp(-abs(r-z)*110.)*arc*.38*S(.35,.7,I);}
 vec3 ro=vec3(0.,0.,4.2),rd=normalize(vec3(q*.52,-1.));float t=2.,hit=0.,cov=9.,tc=2.;
 for(int i=0;i<64;i++){float d=map(ro+rd*t);if(d/t<cov){cov=d/t;tc=t;}if(d<.002){hit=1.;break;}t+=d;if(t>7.)break;}
 float al=hit>.5?1.:S(1.2/min(R.x,R.y),0.,cov);if(hit<.5)t=tc;
 if(al>.01){vec3 s=ro+rd*t;vec2 h=vec2(.004,0.);vec3 n=normalize(vec3(map(s+h.xyy)-map(s-h.xyy),map(s+h.yxy)-map(s-h.yxy),map(s+h.yyx)-map(s-h.yyx)));
  float fr=pow(1.-max(dot(n,-rd),0.),1.8),sp=pow(max(dot(reflect(rd,n),normalize(vec3(-.4,.9,.5))),0.),36.);
  vec3 w=s*1.5;for(int i=0;i<4;i++)w+=.62*sin(w.yzx*1.6+vec3(T*.35,T*.28,-T*.31)+float(i)*1.9);float v=sin(w.x*1.7+w.y+w.z*.6);float vein=exp(-abs(v)*7.);
  vec3 g=vec3(.03,.10,.012)+vec3(.55,.95,.18)*fr*.95+vec3(.42,.82,.10)*vein*.42*(.7+.3*sin(T*1.6))+vec3(.9,1.,.75)*sp*.65;
  c=mix(c,g,.96*al);}
 c+=vec3(.85,1.,.55)*exp(-pow((I-.60)*11.,2.))*.85*exp(-r*.8);
 c+=vec3(.5,.9,.2)*exp(-abs(q.y)*46.)*exp(-abs(q.x)*.9)*exp(-pow((I-.6)*7.,2.))*.6;
 c*=S(0.,.08,I);out_(c);}`
};
  // which looks can be chosen where. A new look for Developer later: one line in DEV with its name, its picture and its colours, { '--bg': '#...', ... }
  const KRYO = { name: 'KryoSuite', dot: '' }, DEV = { [OWN]: { ...KRYO, colours: {} }, ...(window.KSDev || {}).LOOKS };
  const LISTS = { magic: { [OWN]: KRYO, ...THEMES }, dev: DEV };
  // the steps of the first setup come from the app (SETUP_STEPS in home_server.py); a step without a screen here is left alone
  const SCREENS = { mode: modeScreen, look: lookScreen };
  // what was chosen is kept by the app itself, on this PC (config\settings.json); the page already brings it along
  const KEPT = window.KSSaved || {}, steps = KEPT.steps || [], done = { ...KEPT.setup_done }, saved = { magic: OWN, dev: OWN, movie: true, sound: true, typing: true, glow: true, vol: 1, ...KEPT.looks };      // all on from the first start
  // Once, at the update to 0.2.17: older versions kept "off" for switches nobody had touched. They go on, with one line that says where to turn them off. Sound that somebody turned off (quiet) stays off.
  const news = KEPT.looks && !KEPT.looks.on && ('sound' in KEPT.looks || 'movie' in KEPT.looks) ? [!saved.movie && 'startup movie', !saved.sound && !saved.quiet && 'sounds', 'a soft glow while it works'].filter(Boolean) : null;
  if (news) { saved.movie = true; if (!saved.quiet) saved.sound = true; } saved.on = 217;
  if (news) { const tell = () => { if (choosing() || playing() || typeof toast !== 'function' || !document.body.offsetWidth) return setTimeout(tell, 1000); store(); (root && !root.hidden && window.KSMagic && KSMagic.say || toast)('New and on: ' + news.join(', ').replace(/, ([^,]*)$/, ' and $1') + '. Switch them off in Settings, below the themes.', 14000); }; setTimeout(tell, 2500); }
  let line = Promise.resolve(); const store = more => { const body = JSON.stringify({ looks: saved, ...more }); line = line.then(() => fetch('/api/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, keepalive: true })).catch(() => { }); };
  for (const w of ['magic', 'dev']) if (!LISTS[w][saved[w]]) saved[w] = OWN;

  const LEN = 6000, IDLE = 60000, calm = matchMedia('(prefers-reduced-motion: reduce)'), nap = ms => new Promise(r => setTimeout(r, ms)), now0 = () => performance.now(), has = c => B.classList.contains(c);
  const url = new URLSearchParams(location.search).get('look'); let kept = null, first = true;
  try { kept = localStorage.getItem('ks-look'); first = !sessionStorage.getItem('ks-magic-started'); sessionStorage.setItem('ks-magic-started', '1'); } catch (e) { }      // the movie: once per app start, not after every reload
  const opensMagic = !!root && (url === 'magic' || url !== 'dev' && kept === 'magic');
  let where = opensMagic ? 'magic' : 'dev'; const known = () => LISTS[where][saved[where]] ? saved[where] : OWN, dev = () => where === 'dev';
  let theme = known();      // wide: the first screen offers the looks of Magic
  const plain = () => theme === OWN, playing = () => has('th-play'), choosing = () => has('th-first'), inMagic = () => !!root && !root.hidden;
  const st = () => (typeof S !== 'undefined' && S) || {}, busyHere = () => !!(st().busy || q('#magic .kc-entry.busy'));
  const working = () => { const l = st().lastStatus || {}; return !!(busyHere() || l.reply_streaming || l.generating || (l.jobs || []).some(j => /^(running|queued)$/.test(j.state))); };

  // ---------- drawing: one small program per look; the page never waits for the graphics card ----------
  function painter(cv) {
    let gl = null, more = null, made = {}, lost = 0; const me = { ok: false, soft: false };
    const init = () => {
      gl = cv.getContext('webgl2', { antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'low-power' }); made = {}; me.ok = !!gl; if (!gl) return;
      more = gl.getExtension('KHR_parallel_shader_compile'); const who = gl.getExtension('WEBGL_debug_renderer_info'); me.soft = !!who && /swiftshader|llvmpipe|basic render|software/i.test(gl.getParameter(who.UNMASKED_RENDERER_WEBGL));
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    };
    cv.addEventListener('webglcontextlost', e => { if (paint !== me) return; e.preventDefault(); me.ok = false; made = {}; if (now0() - me.at > 36e5) lost = 0; me.at = now0(); lost++; shown(false); });   // the plain colours behind it show
    cv.addEventListener('webglcontextrestored', () => { if (paint !== me || lost > 3) return; init(); show(); });
    me.build = async k => {
      if (!me.ok) return null; if (made[k]) return made[k];
      const g = gl, p = g.createProgram(), parts = [[g.VERTEX_SHADER, '#version 300 es\nin vec2 a;void main(){gl_Position=vec4(a,0,1);}'], [g.FRAGMENT_SHADER, HEAD + FX[k]]].map(([t, s]) => { const o = g.createShader(t); g.shaderSource(o, s); g.compileShader(o); g.attachShader(p, o); return o; });
      g.bindAttribLocation(p, 0, 'a'); g.linkProgram(p);
      while (more && !g.isContextLost() && !g.getProgramParameter(p, more.COMPLETION_STATUS_KHR)) await nap(30);
      if (made[k]) { g.deleteProgram(p); return made[k]; }   // asked for twice
      if (g.isContextLost() || !me.ok || !g.getProgramParameter(p, g.LINK_STATUS)) { if (!g.isContextLost()) console.warn('[themes] no moving picture for', k, g.getShaderInfoLog(parts[1])); return null; }
      parts.forEach(o => g.deleteShader(o)); const u = {}; for (const n of ['R', 'T', 'I', 'W', 'X', 'B', 'C', 'Y', 'L', 'Lr', 'Lk', 'Pt']) u[n] = g.getUniformLocation(p, n); return made[k] = { p, u };
    };
    me.has = k => !!(me.ok && made[k]); me.free = () => { me.ok = false; made = {}; const x = gl && gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); };
    me.draw = (k, o) => {
      const m = made[k]; if (!me.ok || !m) return false; const u = m.u;
      gl.viewport(0, 0, cv.width, cv.height); gl.useProgram(m.p); gl.uniform2f(u.R, cv.width, cv.height); gl.uniform1f(u.T, o.t); gl.uniform1f(u.I, o.i); gl.uniform1f(u.W, 0); gl.uniform1f(u.B, o.b); gl.uniform1f(u.C, o.c); gl.uniform4f(u.Y, ...o.y);
      if (u.X) gl.uniform1f(u.X, o.x);
      if (u.L) { const m2 = Math.min(innerWidth, innerHeight); glassShapes(o.s, o.dt); gl.uniform4fv(u.L, LB); gl.uniform2fv(u.Lr, LR); gl.uniform1f(u.Lk, Math.max(glue, .0005)); gl.uniform3f(u.Pt, (ptr.x * 2 - innerWidth) / m2, (innerHeight - ptr.y * 2) / m2, 0); }
      gl.drawArrays(gl.TRIANGLES, 0, 3); return true;
    };
    init(); return me;
  }

  // ---------- behind Magic: made for the first chosen look, gone with the last ----------
  const add = (tag, id, html) => { const e = document.createElement(tag); e.id = id; e.className = 'th-top'; e.innerHTML = html; B.prepend(e); return e; };
  let paint = null, cv = null, word = null, raf = 0, last = 0, seen = 0, until = 0, clock = 20, scale = 1, slow = 0, still = false, frames = 0, ticket = 0;
  let start = now0() - LEN * 2, stopAt = 0, glue = 0, soon = 0, leave = null, ease = 0, good = 0, shrunk = 0, sharp = 10000, again = 0, pause = 30000, cover = null, veil = 0, veilClock = 0, snap = false, jerk = 0, small = 0, tired = 0, tire = 20000, fine = 0; const ring = { x: 0, y: 0, t: -1e6, v: 0 };
  function setUp() {
    if (cv) return; const skipBtn = add('button', 'th-skip', 'Skip'); skipBtn.type = 'button';
    const w = add('div', 'th-word', '<div>' + [...'KryoSuite'].map((c, i) => `<span style="--i:${i}">${c}</span>`).join('') + '</div>'), back = add('div', 'th-bg', '<canvas></canvas>' + (dev() ? '' : '<canvas></canvas>'));
    word = w.firstChild; cv = back.firstChild; cover = back.children[1] || null; veil = jerk = small = tired = fine = 0; tire = 20000; snap = false; w.setAttribute('aria-hidden', 'true'); back.setAttribute('aria-hidden', 'true'); scale = 1; slow = 0; still = false; ease = again = 0; sharp = 10000; pause = 30000;
    paint = dev() ? KSDev.painter(cv, { mine: me => paint === me, lost: () => shown(false), back: () => show(), again: () => moved(true), working, hum: () => hum }) : painter(cv); if (paint.soft && !window.KSThemesTest) { still = true; again = Infinity; }      // no graphics card to draw with: a still picture
  }
  function tearDown() {
    ticket++; if (raf) cancelAnimationFrame(raf); if (soon) cancelAnimationFrame(soon); raf = soon = 0; clearTimeout(stopAt); B.classList.remove('th-play', 'th-hold', 'th-swap', 'th-lens', 'th-dev'); delete B.dataset.th; dropSound(); ideas(false); if (window.KSDev) KSDev.undress();
    if (!cv) return; const p = paint; paint = cv = word = cover = null; p.free(); ['#th-skip', '#th-word', '#th-bg'].forEach(s => { const e = q(s); if (e) e.remove(); });
  }
  const shown = v => { if (cv) cv.classList.toggle('on', v); if (!v) lift(); B.classList.toggle('th-lens', v && theme === 'glass'); };      // clear glass: the picture itself draws the boxes, so the real ones are see-through
  const canMove = () => !!(paint && paint.ok) && !still && !calm.matches;
  const covered = () => has('mg-staged') || has('mg-full') || !!q('#mg-things') || !!q('.modal:not(.hidden)');
  // stands still while the window is hidden, while something covers it, after a minute without a touch when nothing is being made, and for a while when the card has no room for it
  const may = () => canMove() && !document.hidden && !window.KSUnseen && (playing() || choosing() || (dev() ? now0() < until : inMagic() && !covered() && now0() >= tired && (now0() < until || working())));
  function size() {
    const m = Math.min(1, (dev() ? KSDev.px(theme, ease) : (theme === 'glass' ? 2560 : 1500) * Math.pow(theme === 'glass' ? 1 : 1, Math.round(ease * 8) / 8)) / Math.max(innerWidth, innerHeight, 1)) * Math.min(devicePixelRatio || 1, 1.5) * scale, w = Math.max(2, innerWidth * m | 0), h = Math.max(2, innerHeight * m | 0);
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  }
  function draw(now, quiet) {      // quiet: one finished picture, nothing is moving
    if (!paint || !paint.has(theme)) return; size();
    const el = quiet ? LEN * 2 : now - start, dt = quiet ? 1e4 : Math.min(1000, Math.max(0, now - seen)); seen = now; if (!quiet) { clock += dt / 1000; ease = playing() ? 0 : Math.min(1, Math.max(0, ease + (working() || now < small ? dt : -dt) / 1500)); }
    const I = Math.min(1, Math.max(0, el / LEN)), s = el / 1000; if (I >= 1 && playing() && !quiet) home();
    let b = 0, c = 0;      // the light passes twice in the opening and once at its end, together with the sound
    if (I < 1 && s > 0 && s < 2.85) { const g = s < 1.4, f = g ? s / 1.45 : (s - 1.35) / 1.5; b = (g ? 1 : -1) * (f * 2 - 1); c = .8 * Math.pow(Math.sin(Math.PI * Math.min(1, Math.max(0, f))), 1.2); }
    else if (I < 1 && s > 4.95) { const f = Math.min(1, (s - 4.95) / 1.9); b = f * 2 - 1; c = .9 * Math.sin(Math.PI * f); }
    const k = innerWidth >= 900 ? Math.max(0, (I - .72) / .28) : 0, x = k * k * (3 - 2 * k) * innerWidth / Math.min(innerWidth, innerHeight) * .5;
    if (paint.draw(theme, { t: calm.matches ? 12 : clock, i: I, b, c, y: [ring.x, ring.y, quiet ? 9 : (now - ring.t) / 1000, calm.matches ? 0 : ring.v], x, s, dt })) { frames++; if (!cv.classList.contains('on')) shown(true); if (snap && cover) { snap = false; veilClock = clock; cover.width = cv.width; cover.height = cv.height; cover.getContext('2d', { alpha: false }).drawImage(cv, 0, 0); cover.classList.add('on'); } }
  }
  // Clear glass. One drop lands, divides, gathers under the name, and then that same piece of glass becomes the chat box and its cards.
  const LB = new Float32Array(28), LR = new Float32Array(14), swell = new Float32Array(7), ptr = { x: 0, y: 0, on: null, down: false, t: 0 };
  const ez = x => { x = Math.min(1, Math.max(0, x)); return x * x * x * (x * (x * 6 - 15) + 10); }, spring = x => x <= 0 ? 0 : 1 - Math.exp(-6 * x) * Math.cos(9 * x), mixr = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
  function glassShapes(t, dt) {
    const W = innerWidth, H = innerHeight, m = Math.min(W, H), cx = W / 2, cy = H / 2, box = (e, g = 0) => { const b = e.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2, b.width / 2 + g, b.height / 2 + g]; };
    const first = choosing(), there = e => e && e.offsetWidth && (first || !has('mg-full')) ? e : null;
    const list = first ? [...document.querySelectorAll('#th-first .looks button')] : [q('.mg-box'), ...document.querySelectorAll('.th-ideas button'), q('.mg-gear'), q('#magic .kc-entry')]; while (!first && list.length < 7) list.splice(1, 0, null);
    const homes = list.slice(0, 7).map(there).map((e, i) => { if (!e) return null; const on = ptr.on === e; swell[i] += ((on ? 1 : 0) - swell[i]) * Math.min(1, dt / 130); return box(e, swell[i] * (ptr.down && on ? 1 : 4)); });
    const ww = word.offsetWidth / 2 + m * .062, wh = Math.min(word.offsetHeight / 2 + m * .012, m * .17), name = [cx, cy, Math.min(ww, cx - 10), wh]; let out = homes; glue = 0;
    if (t < 7 && !first) {
      const grow = spring((t - .30) / 1.1), part = ez((t - 1.05) / .95), join = ez((t - 2.05) / .85), go = t - 4.95; glue = .30 * (1 - ez((t - 5.9) / .8));
      out = homes.map((h, i) => {
        if (i === 5 && h && t > 4.9) return [h[0], h[1] - (1 - ez((t - 5.35) / .8)) * 160, h[2], h[3]]; h = h || homes[0] || name;
        const s0 = m * .115 * grow, an = i * 1.047 + t * .55, far = m * (.24 + .05 * (i % 2)) * part, s = m * (.115 * (1 - part) + part * (.052 + .018 * ((i * 5) % 3))) * grow; let b = [cx + Math.cos(an) * far * (W > H ? 1.5 : 1), cy + Math.sin(an) * far, s, s];
        b = mixr(b, i ? [cx + (i - 3) * name[2] * .3, cy, wh * .6, wh * .6] : name, join); const w = ez((go - (i ? .22 + i * .07 : 0)) / (i ? .95 : 1.0)); return mixr(b, h, w);
      });
    }
    for (let i = 0; i < 7; i++) {
      const b = out[i] || [cx, -9e3, 1, 1]; LB[i * 4] = (b[0] * 2 - W) / m; LB[i * 4 + 1] = (H - b[1] * 2) / m; LB[i * 4 + 2] = Math.max(.001, b[2] * 2 / m); LB[i * 4 + 3] = Math.max(.001, b[3] * 2 / m);
      const cap = Math.min(b[2], b[3]), card = first || i > 0 && i < 5 || !i && t > 6 && cap > 46, fr = t >= 7 ? 1 : ez((t - 5.3) / 1.1); LR[i * 2] = (card ? Math.min(cap, cap + (30 - cap) * fr) : cap) * 2 / m; LR[i * 2 + 1] = t < 6 && !first ? 0 : swell[i];      // a box with many lines is a card too
    }
  }
  // a slow PC: fewer dots, then a still picture. Only when it lasts, and it is tried again later, less and less often
  function strain(gap, now) {
    slow = slow * .97 + Math.min(gap, 120) * .03;
    if (slow > 55 && scale > .4) { if (now - good < 15000) sharp = Math.min(sharp * 4, 36e5); scale *= .8; slow = 33; shrunk = now; }
    else if (slow > 90 && !playing()) { still = true; again = now + pause; pause = Math.min(pause * 4, 36e5); }
    else if (scale < 1 && slow < 40 && now - shrunk > sharp) { scale = scale > .79 ? 1 : scale / .8; shrunk = good = now; }
  }
  // Magic never just stops: a still picture fades in over the moving one, and out again when it moves on from there
  const lift = () => { if (!veil) return; veil = 0; snap = false; if (cover) cover.classList.remove('on'); };
  function settle(now) {      // true: still fading, go on drawing
    if (dev() || !cover || playing() || document.hidden || window.KSUnseen || !canMove()) return false; if (!veil) { veil = now; veilClock = clock; snap = true; return true; } if (now - veil < 550) return true;
    clock = veilClock; return false;
  }
  function room(gap, now) {      // Magic: pictures come late for a while: fewer dots, and if that doesn't help, a still picture for a time
    if (working()) small = now + 3000; if (gap > 1000 || veil) return; jerk = jerk * .9 + (gap > 60 ? .1 : 0); if (jerk > .1 || !fine) fine = now; else if (now - fine > 60000) tire = 20000;
    if (jerk > .45) { small = Math.max(small, now + 10000); if (ease >= 1) { tired = now + tire; tire = Math.min(tire * 2, 600000); jerk = fine = 0; } }
    if (scale < 1 && now - shrunk > 10000) { scale = scale > .79 ? 1 : scale / .8; shrunk = now; }      // made smaller during the movie
  }
  function tick(now) {
    raf = 0; if (!cv) return; if (may()) lift(); else if (!settle(now)) { rest(); return; } raf = requestAnimationFrame(tick);
    const gap = now - last, light = dev() && !playing() && working(); if (playing() && gap < 13) return; if (!playing() && gap < 31 && !(theme === 'glass' && now - ptr.t < 700)) return;
    if (!dev() && !playing()) room(gap, now); else if (gap < 400 && !light) strain(gap, now);
    last = now; draw(now);
  }
  function rest() { if (playing() && working()) home(); if (!cv || playing() || document.hidden || window.KSUnseen) return; snap = !!veil; draw(now0(), true); }      // stops on a finished picture
  const wake = () => { if (!cv) return; until = now0() + IDLE; if (still && now0() > again) { still = false; slow = 33; } run(); };
  // clear glass lies under the real buttons: when they move (scrolling a small window, a button that makes room), it moves along, also while the picture stands still
  let along = 0; const follow = () => { if (!along && cv && theme === 'glass') along = requestAnimationFrame(() => { along = 0; if (!cv || theme !== 'glass' || dev() || !inMagic()) return; wake(); if (!may()) rest(); }); };
  document.addEventListener('scroll', follow, true); document.addEventListener('ks-moved', follow);
  const run = () => { if (raf || !may()) return; if (clock > 7200) clock = 20; last = 0; seen = now0(); raf = requestAnimationFrame(tick); };
  const moved = any => { if (raf || soon || !cv || theme !== 'glass' && !any) return; soon = requestAnimationFrame(() => { soon = 0; if (!raf) rest(); }); };     // the box grew while the picture stands still: one new picture
  async function show() {      // the chosen look on the screen, now
    if (plain() || !(dev() || inMagic() || choosing() || opensMagic && document.readyState === 'loading')) { tearDown(); if (wanted() && !choosing()) sounds(); return; }
    setUp(); B.dataset.th = theme; B.classList.toggle('th-dev', dev()); if (dev()) KSDev.dress(); else ideas(true); const k = theme; await paint.build(k); if (k !== theme || !cv) return; if (!playing() || !canMove()) draw(now0(), true); wake();
  }
  async function pick(k) {
    if (!LISTS[where][k]) return; theme = saved[where] = k; if (!choosing()) store(); marks();
    if (plain()) { tearDown(); if (!dev()) ideas(true); if (wanted()) sounds(); return; }      // back to KryoSuite: at once, and nothing is left running
    const me = ++ticket; if (snd) snd.quiet(); if (playing()) home(); sounds(); start = now0() - LEN * 2;
    if (cv) { B.classList.add('th-swap'); paint.build(k); await nap(calm.matches ? 0 : 420); if (me !== ticket) return; shown(false); }
    await show(); if (me === ticket) B.classList.remove('th-swap');
  }
  function devColours() { const c = (DEV[saved.dev] || KRYO).colours || {}; for (const k in B._th || {}) B.style.removeProperty(k); B._th = c; for (const k in c) B.style.setProperty(k, c[k]); }

  // ---------- the startup movie: the app loads behind it, and nothing ever waits for it ----------
  const toBox = () => { const i = inMagic() ? q('.mg-input') : q('#input'); if (i) i.focus({ preventScroll: true }); };
  const home = () => { const was = playing(); B.classList.remove('th-play', 'th-hold'); clearTimeout(stopAt); moved(); wake(); if (was) toBox(); };
  async function play(atStart) {
    if (plain()) return; const me = ++ticket; B.classList.remove('th-swap'); if (snd) snd.quiet(); setUp();
    if (calm.matches) { start = now0() - LEN; show(); if (await heard()) snd.movie(theme).catch(() => { }); return; }
    B.classList.remove('th-play'); void B.offsetWidth; start = now0() + 1e6; B.classList.add('th-play', 'th-hold'); clearTimeout(stopAt); stopAt = setTimeout(() => { if (me === ticket) skip(); }, 3000);      // the picture is not ready in time: no movie
    await show(); const named = !dev() || !canMove() || !paint.has(theme) || await paint.name(theme); if (me !== ticket) return; if (!named || atStart && (!canMove() || !paint.has(theme) || working())) { start = now0() - LEN; home(); return; }
    // the picture waits for the first sample, so what you see and what you hear stay together
    let wait = 0; if (await heard()) { try { wait = await Promise.race([snd.movie(theme), nap(2000).then(() => { throw Error('sound was slow'); })]); } catch (e) { if (snd) snd.quiet(); } }
    if (me !== ticket) return; start = now0() + wait; clearTimeout(stopAt); stopAt = setTimeout(() => { if (me === ticket) home(); }, LEN + wait + 200); wake(); setTimeout(() => { if (me === ticket) B.classList.remove('th-hold'); }, wait);
  }
  function skip() { if (!playing()) return; ticket++; start = now0() - LEN; home(); if (snd) snd.quiet(.3); }
  window.addEventListener('click', e => { if (!playing()) return; e.preventDefault(); e.stopImmediatePropagation(); skip(); }, true);
  window.addEventListener('keydown', e => {      // Esc skips; so does typing, and the letter lands in the box
    if (choosing()) { e.stopImmediatePropagation(); return; }      // the app behind the first screen does not listen yet
    if (!playing()) return; if (/^(Escape|Enter| )$/.test(e.key)) { e.preventDefault(); e.stopImmediatePropagation(); skip(); } else if (e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) skip();
  }, true);

  // ---------- sound: only there while it is wanted; the browser allows it after the first click or key ----------
  let made = '', loud = null, snd = null, ctx = null, loading = null, hearing = false, hum = null, job = 0, was = false, due = false, tries = 0, tried = 0;      // was: a model works; due: the working sound is missing although it does
  const kind = () => plain() ? 'kryo' : dev() ? 'dev' : 'magic', wanted = () => (dev() || inMagic() || choosing() || opensMagic && document.readyState === 'loading') && (saved.sound || hearing), gaming = () => { const l = typeof S !== 'undefined' && S && S.lastStatus || {}; return /game/i.test(l.mode || '') || !!(l.modes && l.modes.game); }, ui = (...a) => snd && (a[0] === 'ask' || !gaming()) ? snd.ui(...a) : Promise.resolve();
  function loadSound() {      // a load that was given up meanwhile (the look changed) must not come in late: null
    if (loading) return loading; const s = document.createElement('script'); s.src = { kryo: '/static/sound-kryo.js?v=g1', dev: '/static/sound-dev.js?v=1224a', magic: '/static/sound.js?v=1224a' }[made = kind()];
    const mine = loading = new Promise((good, bad) => {
      s.onload = () => { s.remove(); const k = window.KryoSound; if (loading === mine) { snd = k; good(k); return; } if (snd) window.KryoSound = snd; else delete window.KryoSound; good(null); };
      s.onerror = () => { s.remove(); if (loading === mine) bad(Error('sound.js')); else good(null); };
    }); document.head.append(s); return mine;
  }
  function dropSound() { job++; due = was; tries = tried = 0; if (hum) hum.stop(.05); hum = null; if (snd) { snd.quiet(); snd.turn(false); } if (ctx) ctx.close().catch(() => { }); snd = ctx = loading = null; hearing = false; delete window.KryoSound; }
  async function sounds() {      // false: they could not be loaded
    if (!wanted()) { dropSound(); return true; } if (loading && made !== kind()) { const h = hearing; dropSound(); hearing = h; } let s = null;
    try {
      s = await loadSound(); if (!s || s !== snd || !wanted()) return true; s.setKeys(saved.typing); const AC = window.AudioContext; if (!ctx) window.AudioContext = function (o) { ctx = new AC(o); loud = ctx.createGain(); loud.gain.value = volume(); loud.connect(ctx.destination); Object.defineProperty(ctx, 'destination', { value: loud }); return ctx; }; let t; try { t = s.turn(true); } finally { window.AudioContext = AC; }
      s.theme(theme); await t; return true;
    } catch (e) { if (s !== snd) return true; console.warn('[themes] sounds', e); dropSound(); return false; }
  }
  const heard = async () => { if (!wanted()) return false; sounds(); for (let i = 0; i < 12 && !(ctx && ctx.state === 'running'); i++) await nap(25); return !!(ctx && ctx.state === 'running'); };
  const unlock = () => { if (wanted() && !(ctx && ctx.state === 'running')) sounds(); };
  window.addEventListener('pointerdown', unlock, true); window.addEventListener('keydown', unlock, true);
  const volume = () => { const v = +saved.vol; return v >= 0 && v <= 1 ? v * v : 1; };
  async function turnSound() {
    saved.sound = !saved.sound; saved.quiet = !saved.sound; hearing = false; if (!choosing()) store(); marks(); const good = await sounds(); if (good && saved.sound) ui('keep');
    if (!good) { saved.sound = false; if (!choosing()) store(); marks(); if (dev()) toast('The sounds could not be loaded.', 6000); else if (window.KSMagic) KSMagic.say('The sounds could not be loaded.', 6000); }
  }
  // told by magic.js a few times a second: is something being made, and what does the line above the box say
  let said = '', asked = true, stopped = false, stepped = 0, halted = 0, asked0 = 0; const users = () => (S.chat && S.chat.id) + '|' + (S.sent || 0), halt = () => { stopped = true; halted = now0(); asked0 = users(); };
  // the sound's own file may still be on its way: then nothing comes back, and it is asked for again, up to 20 times, half a second apart
  const hums = (h, me) => { hum = h || null; if (hum) tries = 0; else if (me === job && busyHere()) { due = true; tried = now0() + (tries++ < 20 ? 0 : 4500); } };      // after 20 tries every five seconds, never given up while a model works
  let woke = 0; const revive = () => {      // the output was put to sleep by the browser or Windows, or the sounds could not be loaded: tried again while a model works, once the person has clicked here
    if (!wanted() || now0() - woke < 3000 || !(navigator.userActivation && navigator.userActivation.hasBeenActive)) return;
    if (!snd && !loading) { woke = now0(); sounds(); } else if (ctx && ctx.state !== 'running' && ctx.state !== 'closed') { woke = now0(); ctx.resume().catch(() => { }); }
  };
  function status(text) {
    const b = busyHere(); if (b) revive(); if (was && !b) { wake(); tired = Math.min(tired, now0() + 5000); } if (cv && !dev() && !raf) run(); if (!snd) { was = due = b; asked = true; if (hum) hum = null; return; } if (!b) due = false;
    const ask = !!q('#messages .approve button, #mg-later button'), t = String(text || '').split('\u2026')[0];
    if (b && !was && stopped && now0() - halted < 4000 && asked0 === users()) { said = t; due = true; tried = halted + 4000; }      // still at work four seconds after Stop: the sound comes back
    else if (b && !was) { const me = ++job; due = false; tries = 0; stopped = false; said = t; stepped = now0(); ui('send'); setTimeout(async () => { if (me !== job || hum) return; const h = await ui('think'); if (me !== job) { if (h) h.stop(); return; } hums(h, me); }, 700); }
    else if (b && due && !hum && ctx && ctx.state === 'running' && now0() - tried > 500) { const me = ++job; due = false; said = t; Promise.resolve(ui('think')).then(h => { if (me !== job || !busyHere()) { if (h) h.stop(); return; } hums(h, me); }); }
    else if (b && t && t !== said) { said = t; if (now0() - stepped > 2500) { stepped = now0(); ui('step'); } }
    if (!b && was) { job++; if (hum) hum.stop(.9); hum = null; if (!stopped) setTimeout(() => { const m = [...document.querySelectorAll('#messages .msg.assistant')].pop(); ui(m && m.querySelector('.mg-oops:not(#mg-later)') || dev() && (window.KSDev ? KSDev.failed(m) : m && [...m.querySelectorAll('.md b')].some(x => x.textContent === 'Error:')) ? 'oops' : 'done'); }, 400); }
    if (ask && !asked) ui('ask'); was = b; asked = ask;
  }

  // ---------- the parts the first screen and Settings share ----------
  const looks = list => '<div class="looks">' + Object.entries(list).map(([k, t]) => `<button type="button" data-k="${k}" aria-pressed="false"><i${k === OWN ? ' class="th-own"' : ` style="background:${t.dot}"`}></i><span>${t.name}</span></button>`).join('') + '</div>';
  const sw = (k, name) => `<button type="button" class="sw" data-sw="${k}" role="switch" aria-checked="false" aria-label="${name}"></button>`;
  // dark or light belongs to the KryoSuite look; in the first screen and in Magic's Settings
  const toneRow = () => '<div class="th-tone" role="radiogroup" aria-label="KryoSuite, dark or light"><span>KryoSuite</span><button type="button" role="radio" data-tone="dark">Dark</button><button type="button" role="radio" data-tone="light">Light</button></div>';
  const toneIn = el => {
    const r = el.querySelector('.th-tone'), show = () => { const l = B.classList.contains('light'); r.querySelectorAll('[data-tone]').forEach(b => b.setAttribute('aria-checked', (b.dataset.tone === 'light') === l)); }; show();
    r.onclick = e => { const b = e.target.closest('[data-tone]'); if (b && typeof toggleTheme === 'function') toggleTheme(b.dataset.tone); }; new MutationObserver(show).observe(B, { attributes: true, attributeFilter: ['class'] });
  };
  const glowRow = () => '<div class="row"><span>Glow while it works<small>A soft light around the whole window. In another color it waits for you</small></span>' + sw('glow', 'Glow while it works') + '</div>', volRow = () => '<div class="row"><span>Volume</span><input type="range" min="0" max="100" step="5" data-vol aria-label="Volume of the sounds" style="width:min(200px,40vw);padding:0;accent-color:var(--acc)"></div>';
  document.addEventListener('input', e => { if (!e.target.matches || !e.target.matches('[data-vol]')) return; saved.vol = e.target.value / 100; if (loud) loud.gain.value = volume(); });
  document.addEventListener('change', e => { if (!e.target.matches || !e.target.matches('[data-vol]')) return; if (!choosing()) store(); marks(); ui('tap'); });
  // the title bar of KryoSuite's window takes this colour (measured at the top edge of each look); the other looks have a background of their own that the window can read
  const EDGE = { glass: '#11256c', bubble: '#fbfdfe', cube: '#5846cf', core: '#081503', ripple: '#792c08', silk: '#081834' };
  function edge() { const c = !dev() && EDGE[theme]; let m = q('meta[name="theme-color"]'); if (!c) { if (m) m.remove(); return; } if (!m) { m = document.createElement('meta'); m.name = 'theme-color'; document.head.append(m); } if (m.content !== c) m.content = c; }
  function marks() {
    edge();
    document.querySelectorAll('[data-vol]').forEach(i => { i.value = Math.round(100 * (saved.vol >= 0 && saved.vol <= 1 ? saved.vol : 1)); });
    const now = theme; document.querySelectorAll('.looks [data-k]').forEach(b => b.setAttribute('aria-pressed', b.dataset.k === now));
    document.querySelectorAll('[data-sw]').forEach(b => b.setAttribute('aria-checked', !!saved[b.dataset.sw])); document.querySelectorAll('.th-note').forEach(e => { e.hidden = now !== OWN; });
  }
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('.looks [data-k]'), s = e.target.closest && e.target.closest('[data-sw]');
    if (b && b.getAttribute('aria-pressed') !== 'true') { pick(b.dataset.k); setTimeout(() => ui('tap'), calm.matches ? 0 : 440); }
    if (s && s.dataset.sw === 'sound') turnSound(); else if (s) { const k = s.dataset.sw; saved[k] = !saved[k]; if (!choosing()) store(); marks(); if (k === 'typing' && snd) { snd.setKeys(saved.typing); if (saved.typing) ui('key'); } }
  });

  // ---------- setup steps that were not done yet, one after the other ----------
  const mark = x => x.id === 'look' && dev() && window.KSDev ? 'look_dev' : x.id;      // each layout asks for its own look, when it is opened the first time
  function setup() { const s = steps.find(x => !done[mark(x)] && SCREENS[x.id] && (x.id !== 'mode' || root)); if (!s) return false; SCREENS[s.id](s, () => { done[mark(s)] = true; store({ setup_done: done }); if (!setup()) { if (saved.movie && !plain()) play(); else { show(); toBox(); } } }); return true; }
  // Magic or Developer comes before the looks, because each has looks of its own. No sound and no movie before this.
  const MINI = { magic: '<rect x="30" y="8" width="60" height="5" rx="2.5" opacity=".55"/><rect x="16" y="22" width="88" height="15" rx="7.5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="96" cy="29.500" r="4.500"/><g opacity=".45"><rect x="16" y="46" width="19" height="14" rx="3"/><rect x="39" y="46" width="19" height="14" rx="3"/><rect x="62" y="46" width="19" height="14" rx="3"/><rect x="85" y="46" width="19" height="14" rx="3"/></g>',
    dev: '<g opacity=".45"><rect x="4" y="5" width="24" height="58" rx="3"/><rect x="82" y="16" width="34" height="47" rx="3"/></g><rect x="32" y="5" width="14" height="6" rx="3"/><rect x="50" y="5" width="14" height="6" rx="3"/><rect x="68" y="5" width="14" height="6" rx="3"/><rect x="86" y="5" width="14" height="6" rx="3"/><g opacity=".7"><rect x="34" y="20" width="42" height="4" rx="2"/><rect x="34" y="28" width="34" height="4" rx="2"/><rect x="34" y="36" width="38" height="4" rx="2"/></g><rect x="33" y="49" width="44" height="13" rx="4" fill="none" stroke="currentColor" stroke-width="2"/>' };
  let chose = false; function modeScreen(step, next) {
    let w = chose || done.look || done.look_dev ? where : url === 'dev' ? 'dev' : 'magic'; const card = (k, n, t) => `<button type="button" role="radio" data-mode="${k}"><svg viewBox="0 0 120 68" aria-hidden="true" fill="currentColor">${MINI[k]}</svg><b>${n}</b><small>${t}</small></button>`;
    const box = add('section', 'th-first', `<h1>${step.title}</h1><p>You can switch any time in Settings.</p><div class="th-modes" role="radiogroup" aria-label="${step.title}">` + card('magic', 'Magic', 'One box. Say what you want and KryoSuite does the rest.') + card('dev', 'Developer', 'All buttons in sight: models, tools, projects and files.') + '</div><div class="go"><button type="button" id="th-begin">Next</button></div>');
    const paintIt = () => box.querySelectorAll('[data-mode]').forEach(b => { const on = b.dataset.mode === w; b.setAttribute('aria-checked', on); b.tabIndex = on ? 0 : -1; });
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', step.title); B.classList.add('th-first'); paintIt(); show();
    box.addEventListener('click', e => { const b = e.target.closest('[data-mode]'); if (b) { w = b.dataset.mode; paintIt(); } });
    box.addEventListener('keydown', e => { if (!e.target.matches('[data-mode]') || !/^Arrow/.test(e.key)) return; e.preventDefault(); w = w === 'dev' ? 'magic' : 'dev'; paintIt(); box.querySelector(`[data-mode=${w}]`).focus(); });
    q('#th-begin').focus({ preventScroll: true }); q('#th-begin').onclick = () => {
      if (w !== where) { tearDown(); where = w; theme = known(); } chose = true; saved.mode = w; try { localStorage.setItem('ks-look', w); } catch (e) { }
      if (window.KSMagic && KSMagic.on !== (w === 'magic')) w === 'magic' ? KSMagic.enter() : KSMagic.exit(); B.classList.remove('th-first'); box.remove(); next();
    };
  }
  function redo() { if (choosing() || playing() || !root) return false; chose = true; delete done[dev() && window.KSDev ? 'look_dev' : 'look']; return setup(); }      // one step back from "How do you want to start?"
  function lookScreen(step, next) {
    const list = LISTS[where], box = add('section', 'th-first', `<h1>${step.title}</h1><p>You can change this any time in Settings. Startup movie, sounds and the soft glow while it works are on; each can be turned off there, right below the themes.</p>` + looks(list) + toneRow() + '<div class="go">' + (chose ? '<button type="button" id="th-back">Back</button>' : '') + `<button type="button" id="th-begin">${KEPT.more ? 'Next' : 'Start'}</button></div>`
      + `<p class="th-note">${Object.keys(list).length > 1 ? 'KryoSuite itself has no startup movie, the others do.' : 'The simple screen, Magic, has six more themes in its Settings, each with a startup movie.'}</p>`);
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', step.title); box.style.setProperty('--n', Math.min(4, Object.keys(list).length)); B.classList.add('th-first'); marks(); show();
    q('#th-begin').focus({ preventScroll: true }); q('#th-begin').onclick = () => { B.classList.remove('th-first'); box.remove(); next(); };
    toneIn(box);
    if (chose) q('#th-back').onclick = () => { B.classList.remove('th-first'); box.remove(); modeScreen(steps.find(x => x.id === 'mode') || { title: 'How do you like to work?' }, () => { done.mode = true; store({ setup_done: done }); if (!setup()) { show(); toBox(); } }); };
  }

  // ---------- Settings: behind Magic's one gear, with the way out at its end ----------
  const FXS = [['whoosh', 'Whoosh to the chat box'], ['hover', 'Pointing at a button'], ['tap', 'Pressing a button'], ['send', 'Starting to make'], ['think', 'Working on it'], ['step', 'One step done'], ['done', 'Finished'], ['ask', 'Needs your answer'], ['oops', 'Something went wrong'], ['open', 'Opening'], ['close', 'Closing'], ['keep', 'Saved'], ['key', 'Typing']];
  const GEAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.2"/><path d="M12 2.8l1.2 2.7 2.4 1 2.8-1 1.6 2.8-1.8 2.2v2.9l1.8 2.2-1.6 2.8-2.8-1-2.4 1-1.2 2.8-1.2-2.8-2.4-1-2.8 1L4 15.600l1.800-2.200v-2.900L4 8.300l1.600-2.800 2.800 1 2.400-1z"/></svg>';
  let test = null; async function hear(k) {
    if (!snd) { hearing = true; if (!await sounds()) return; } if (!snd) return; snd.quiet(); if (test) test.stop(); test = null;
    if (k === 'key') { for (let i = 0; i < 9; i++) setTimeout(() => ui('key', 1, 1, true), i * 135 + Math.random() * 50); return; }
    test = await ui(k); if (k === 'think') { const mine = test; setTimeout(() => { if (mine) mine.stop(1); }, 8000); }
  }
  function panel() {
    leave = root.querySelector('.mg-leave'); const gear = root.querySelector('.mg-gear'); if (!leave || !gear) return; gear.innerHTML = '<span>\u2699</span>' + GEAR; gear.title = 'Settings'; gear.setAttribute('aria-label', 'Settings');
    const p = document.createElement('div'); p.className = 'th-set';
    p.innerHTML = '<h2>Settings</h2><h3>Theme</h3>' + looks(LISTS.magic) + toneRow() + '<p class="th-note">KryoSuite itself has no startup movie. Glow and sound work with every theme.</p>' + glowRow()
      + '<h3>Startup</h3><div class="row"><span>Startup movie<small>Plays when the app opens</small></span><span class="th-two"><button type="button" class="plain th-again">Play it</button>' + sw('movie', 'Startup movie') + '</span></div>'
      + '<h3>Sound</h3><div class="row"><span>Sound</span>' + sw('sound', 'Sound') + '</div>' + volRow() + '<div class="row"><span>Typing sound<small>A quiet key sound while you type, when Sound is on</small></span>' + sw('typing', 'Typing sound') + '</div>'
      + '<details class="th-hear"><summary>Hear each sound</summary><div class="th-fx">' + FXS.map(([k, t]) => `<button type="button" data-s="${k}">${t}</button>`).join('') + '</div></details>';
    leave.prepend(p); toneIn(p); leave.setAttribute('role', 'dialog'); leave.setAttribute('aria-label', 'Settings');
    p.addEventListener('click', e => { const s = e.target.closest('[data-s]'); if (s) hear(s.dataset.s); });
    p.querySelector('.th-again').onclick = () => { leave.hidden = true; if (working()) KSMagic.say('I\u2019m making something right now. Try the movie again when it\u2019s done.', 6000); else play(); };
    gear.addEventListener('click', () => { if (leave.hidden) return; leave.scrollTop = 0; const b = leave.querySelector('[aria-pressed=true]'); if (b) b.focus({ preventScroll: true }); });
    document.addEventListener('pointerdown', e => { if (!leave.hidden && !leave.contains(e.target) && !gear.contains(e.target)) leave.hidden = true; });
    new MutationObserver(() => { ui(leave.hidden ? 'close' : 'open'); if (leave.hidden) { if (test) test.stop(); test = null; if (hearing) { hearing = false; setTimeout(() => { if (!wanted()) dropSound(); }, 900); } } wake(); }).observe(leave, { attributes: true, attributeFilter: ['hidden'] }); marks();
    new MutationObserver(moveTo).observe(root, { attributes: true, attributeFilter: ['hidden'] });      // Magic was opened or left
  }

  // ---------- the other layout was opened: it has its own look, and its own question the first time ----------
  function moveTo() {
    const w = root.hidden ? 'dev' : 'magic'; if (w !== where) { if (choosing()) return; B.classList.remove('th-play', 'th-hold'); tearDown(); where = w; theme = known(); marks(); if (setup()) return; if (!plain() && saved.sound) sounds(); }
    if (!dev() && plain()) ideas(true); show();
  }

  // ---------- four of Magic's own ideas as cards ----------
  const ICON = { pic: '<rect x="5" y="8" width="32" height="26" rx="5"/><circle cx="15" cy="17" r="3"/><path d="M6 30l10-9 8 7 5-4 7 6"/>', song: '<circle cx="13" cy="32" r="5"/><circle cx="31" cy="28" r="5"/><path d="M18 32V11l18-4v21"/>',
    toy: '<path d="M21 5l15 8v16l-15 8-15-8V13z"/><path d="M6 13l15 8 15-8M21 21v16"/>', game: '<rect x="4" y="13" width="34" height="19" rx="9.5"/><path d="M13 18v8M9 22h8"/><circle cx="27" cy="25" r="1.6"/><circle cx="31" cy="20" r="1.6"/>' };
  let see = null; function ideas(on) {
    const old = q('.th-ideas'), box = q('#magic .mg-box'), inp = q('#magic .mg-input'); if (!on) { if (old) old.remove(); if (see) see.disconnect(); see = null; return; } if (old || !box || !inp) return;
    const d = document.createElement('div'); d.className = 'th-ideas';
    d.innerHTML = [['pic', 'Paint a castle made of candy'], ['song', 'Sing a silly song about socks'], ['toy', 'Make a 3D model of a little owl'], ['game', 'Make a game where we catch stars']].map(x => {
      const no = window.KS_OFF || [], other = { pic: ['pictures', 'Make a web page about frogs'], song: ['music', 'Write a silly poem about socks'], toy: ['3d', 'Plan a birthday party'] }[x[0]];      // only ideas this PC can do
      return other && no.includes(other[0]) ? [x[0], other[1]] : x; }).map(([i, t]) => `<button type="button"><svg viewBox="0 0 42 42" aria-hidden="true">${ICON[i]}</svg><span>${t}</span></button>`).join('');
    d.onclick = e => { const b = e.target.closest('button'); if (!b) return; inp.value = b.textContent; inp.dispatchEvent(new Event('input', { bubbles: true })); inp.focus(); ui('tap'); };
    d.addEventListener('pointerdown', e => { if (e.target.closest('button')) touchAt(e.clientX, e.clientY, 1); }); box.after(d);
    see = new ResizeObserver(moved); [root, box, d, q('.mg-status'), q('.mg-foot')].forEach(e => e && see.observe(e));
  }

  // ---------- pointer, keys, window: all of it does nothing with the KryoSuite look ----------
  const touchAt = (x, y, v) => { const s = Math.min(innerWidth, innerHeight); ring.x = (x * 2 - innerWidth) / s; ring.y = (innerHeight - y * 2) / s; ring.t = now0(); ring.v = v; };
  const near = (e, s) => cv && e.target.closest ? e.target.closest(s) : null;
  window.addEventListener('pointermove', e => {
    if (!cv) return; ptr.x = e.clientX; ptr.y = e.clientY; ptr.t = now0(); ptr.on = near(e, '.th-ideas button,.mg-box,.mg-gear,.kc-entry,#th-first .looks button');
    const b = near(e, '.th-ideas button,.th-fx button'); if (b) { const r = b.getBoundingClientRect(); b.style.setProperty('--x', e.clientX - r.left + 'px'); b.style.setProperty('--y', e.clientY - r.top + 'px'); }
  }, { passive: true });
  for (const [n, v] of [['pointerdown', true], ['pointerup', false], ['pointercancel', false]]) window.addEventListener(n, () => { ptr.down = v; ptr.t = now0(); }, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => { ptr.on = null; });
  window.addEventListener('pointerover', e => { const b = near(e, '.th-ideas button,.looks [data-k],.th-fx button'); if (b && !b.contains(e.relatedTarget) && e.pointerType === 'mouse') ui('hover', 1, [1, 1.06, 1, .944][[...b.parentNode.children].indexOf(b) % 4]); });
  document.addEventListener('click', e => { if (near(e, '.mg-send.stopping')) halt(); else if (near(e, '.mg-new,.mg-chip,.mg-thing,.mg-bar button,.mg-newer,.mg-oops button,.approve button,.kc-entry')) ui('tap'); }, true);
  document.addEventListener('keydown', e => {
    const i = near(e, '.mg-input'); if (!i) return; if (e.key === 'Enter' && !e.shiftKey && !i.value.trim() && !busyHere()) { ui('ask'); KSMagic.say('Tell me anything, or tap an idea.', 4000); }
    if (e.repeat || e.key.length > 1 && e.key !== 'Backspace' || e.ctrlKey || e.metaKey) return; ui('key'); const r = i.getBoundingClientRect(); touchAt(Math.min(r.right, r.left + 8 + i.value.split('\n').pop().length * 9.5), r.bottom - 26, .55);
  }, true);
  for (const n of ['pointermove', 'pointerdown', 'keydown', 'wheel']) window.addEventListener(n, wake, { passive: true, capture: true });
  document.addEventListener('ks-seen', () => { if (!window.KSUnseen) { seen = now0(); wake(); } });      // said by our server, because the window program's page isn't told that nobody sees it
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { seen = now0(); wake(); } });      // the time out of sight does not count
  window.addEventListener('resize', () => { if (cv && !raf) rest(); });
  calm.addEventListener('change', () => { if (cv) { rest(); wake(); } });

  // ---------- start ----------
  devColours(); if (!setup() && !plain()) { if (saved.sound) sounds(); if (first && saved.movie) play(true); else show(); } else if (plain() && !choosing() && saved.sound) sounds();
  if (root) document.addEventListener('DOMContentLoaded', () => { panel(); if (cv && dev()) KSDev.dress(); else if (!dev()) ideas(true); });
  const unhear = () => { if (test) test.stop(); test = null; if (hearing) { hearing = false; setTimeout(() => { if (!wanted()) dropSound(); }, 900); } };
  window.KSThemes = { redo, parts: { on: k => !!saved[k], plain, glowRow, volRow, ui, touchAt, looks, sw, marks, hear, unhear, working, sounds: FXS, list: () => LISTS[where], stopped: halt }, pick, status, play, skip, get state() { return { where, theme, saved: { ...saved }, done: { ...done }, frames, canvas: !!cv, running: !!raf, playing: playing(), choosing: choosing(), scale, still, veiled: !!veil, gl: !!(paint && paint.ok), size: cv ? [cv.width, cv.height] : null, sound: ctx ? ctx.state : 'none', hum: !!hum, waiting: { stopAt, soon } }; } };
})();
