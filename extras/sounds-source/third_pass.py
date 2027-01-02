# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Third pass: touch layer removed, typing kept inside the notes strip. Approved strips are spliced, not re-rendered, so they stay exactly the same."""
import json,sys,numpy as np,synth,ui,magic
P='./previews/'; SR=synth.SR; S=lambda x:slice(int(round(x[0]*SR)),int(round(sum(x)*SR)))
def finish(folder,k,y,w,mk):
    y=y.copy()
    for i in range(8): s=S(mk[f'key{i}']); y[:,s]=w[:,s]
    synth.write(f'{P}{folder}/audio/{k}-ui.mp3',y,128); np.save(f'/tmp/au/{k}-ui3.npy',y.astype('f4')); return {n:v for n,v in mk.items() if n!='intro'}
def job(a):
    folder,k=a; mk=json.load(open(P+folder+'/audio/marks.json'))[k]; y,w=(np.load(f'/tmp/au/{k}-{n}.npy').astype(float) for n in('ui','touch'))
    if k=='bubble': y2,_,m2=ui.make(k); y[:,S(mk['done'])]=y2[:,S(m2['done'])]
    if k=='core':
        raw=magic.ALL[k](); z=synth._late[0][0]; wh=synth.buf(3.6); synth.put(wh,z,0); wh=wh+synth.rev(wh,3.,2600,.02)*.5; x=synth.master(synth.settle(synth.tone(raw,'soft',.30)),-20,-2.5); np.save('/tmp/au/core.npy',x.astype('f4')); synth.write(P+folder+'/audio/core.mp3',x)
        y,w2,mk=ui.make(k); assert y.shape==w2.shape; wh*=.10/abs(wh).max(); wh[:,-9600:]*=np.linspace(1,0,9600); mk['whoosh']=[round(y.shape[1]/SR,4),3.6]; w=w2; y=np.concatenate([y,wh],1)
    return folder,k,finish(folder,k,y,w,mk)
if __name__=='__main__':
    from multiprocessing import Pool
    J=[('magic-themes',k) for k in 'core bubble glass cube ripple silk'.split()]+[('advanced-themes',k) for k in 'aglass abubble acube acore aripple asilk acyber'.split()]
    J=[j for j in J if len(sys.argv)<2 or j[1] in sys.argv[1:]]
    with Pool(4) as p: R=p.map(job,J,1)
    for f in('magic-themes','advanced-themes'): o=json.load(open(P+f+'/audio/marks.json')); o.update({k:m for g,k,m in R if g==f}); json.dump(o,open(P+f+'/audio/marks.json','w'))
    print(len(R),'done')
