// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* Sound for KryoSuite. Each theme has a startup track and one strip of short sounds. Typing has its own switch. */
window.KryoSound=(()=>{
 let ac,out,music,on=false,keys=true,marks=null,theme='',lastHover=0,turn=0,keyTurn=0;const data={};
 try{keys=localStorage.typingSound!=='off'}catch{}
 const get=f=>data[f]??=fetch('audio/dev/'+f).then(r=>{if(!r.ok)throw Error(f+' '+r.status);return r.arrayBuffer()}).then(b=>ac.decodeAudioData(b)).catch(e=>{delete data[f];throw e});
 const wake=()=>{if(!ac){ac=new AudioContext({latencyHint:'interactive'});out=ac.createGain();out.gain.value=.85;out.connect(ac.destination);}return ac.resume();};
 const quiet=(s=.18)=>{turn++;if(!music)return;const m=music;music=null;m.g.gain.setTargetAtTime(0,ac.currentTime,s/3);m.n.stop(ac.currentTime+s*2.5);};
 return{
  get on(){return on},get keys(){return keys},
  async turn(v){on=v;if(v){await wake();marks??=await fetch('audio/dev/marks.json').then(r=>r.json());}else quiet();},
  setKeys(v){keys=v;try{localStorage.typingSound=v?'on':'off'}catch{}},
  theme(k){theme=k;if(on)for(const f of['','-ui'])get(k+f+'.mp3').catch(()=>{});},
  /* Resolves with how many ms from now the first sample is heard, so the picture can start with it. */
  async movie(k){quiet();if(!on)return 0;const me=turn;await wake();const b=await get(k+'.mp3');if(me!==turn||!on)return 0;
   const n=ac.createBufferSource(),g=ac.createGain();n.buffer=b;n.connect(g);g.connect(out);n.start(ac.currentTime+.05);const mine=music={n,g};n.onended=()=>{if(music===mine)music=null;};
   return 50+1000*(ac.outputLatency||ac.baseLatency||0);},
  /* Returns a handle with stop(). began is when a looping sound is first heard, in page time. */
  async ui(name,vol=1,rate=1,force=false){if(!on||!marks)return;if(name==='key'){if(!keys&&!force)return;let i;do i=Math.random()*8|0;while(i===keyTurn);keyTurn=i;name='key'+i;}
   const m=marks[theme]?.[name];if(!m)return;if(name==='hover'){const t=performance.now();if(t-lastHover<110)return;lastHover=t;}
   const b=await get(theme+'-ui.mp3').catch(()=>null);if(!b||!on)return;
   const loop=name==='think',at=ac.currentTime+.005,g=ac.createGain(),n=ac.createBufferSource();g.connect(out);n.buffer=b;n.playbackRate.value=rate*(loop?1:.985+Math.random()*.03);n.connect(g);
   g.gain.setValueAtTime(loop?0:vol,at);if(loop){g.gain.linearRampToValueAtTime(vol,at+.6);n.loop=true;n.loopStart=m[0]+.06;n.loopEnd=m[0]+8.06;n.start(at,m[0]);}else n.start(at,m[0],m[1]);
   return{began:performance.now()+5+1000*(ac.outputLatency||0),stop(s=.35){g.gain.cancelScheduledValues(ac.currentTime);g.gain.setTargetAtTime(0,ac.currentTime,s/3);n.stop(ac.currentTime+s*2);}};},
  quiet,
  get state(){return{on,keys,theme,playing:!!music,ctx:ac?.state,loaded:Object.keys(data).length}}
 };
})();
