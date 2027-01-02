# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Magic only. The Advanced files in previews/advanced-themes are the first version and stay as they are until the maker has reviewed them."""
import sys,json,os; from multiprocessing import Pool
LOUD=dict(glass=-21,bubble=-21,cube=-20.5,core=-21,ripple=-21,silk=-24)
def job(k):
    import synth,magic,ui,numpy as np
    O=os.environ.get('OUT','/tmp/au'); raw=magic.ALL[k](); z,t0,g,v=synth._late[0]; wh=synth.buf(3.6); synth.put(wh,z,0); wh=wh+synth.rev(wh,2.,5000,.015)*.45
    x=synth.master(synth.settle(synth.tone(raw,'soft',.5)),LOUD[k],-3); np.save(f'/tmp/au/{k}.npy',x.astype('f4')); synth.write(f'{O}/{k}.mp3',x)
    y,w,mk=ui.make(k); wh*=.10/abs(wh).max(); wh[:,-9600:]*=np.linspace(1,0,9600); mk['whoosh']=[round(y.shape[1]/synth.SR,4),3.6]; y=np.concatenate([y,wh],1); w=np.concatenate([w,wh*0],1)
    for n,q in(('ui',y),('touch',w)): np.save(f'/tmp/au/{k}-{n}.npy',q.astype('f4')); synth.write(f'{O}/{k}-{n}.mp3',q,128)
    return k,mk
if __name__=='__main__':
    ks=sys.argv[1:] or 'glass bubble cube core ripple silk'.split()
    with Pool(4) as p: r=dict(p.imap_unordered(job,ks))
    json.dump(r,open(os.environ.get('OUT','/tmp/au')+'/marks.json','w')); print(len(r),'done')
