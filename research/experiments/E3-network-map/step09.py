import sys,re; sys.path.insert(0,'.')
import pandas as pd, numpy as np
from research import data_access as da
I=pd.read_pickle('work/experiments/E3/da_ids.pkl'); br=pd.read_pickle('work/experiments/E3/branches.pkl'); M=pd.read_pickle('work/experiments/E3/station_nodes.pkl')
id2br=I.dropna(subset=['Branch']).sort_values('hours',ascending=False).drop_duplicates('Constraint_ID').set_index('Constraint_ID').Branch
bri=br.set_index('Branch')
def lcp(a,b):
    i=0
    while i<min(len(a),len(b)) and a[i]==b[i]: i+=1
    return i
# define two ends: from = station 0; to = first later station with lcp<3 vs station 0; node sets disjoint
ends={}
for b,g in M[M.n>0].groupby('Branch'):
    g=g.sort_values('pos'); st=g.station.tolist(); nd=g.nodes.tolist()
    a=set(nd[0]); 
    for s,n in zip(st[1:],nd[1:]):
        if lcp(st[0],s)<3 and not (a & set(n)):
            ends[b]=(st[0],sorted(a),s,sorted(n)); break
print('branches with two distinct mapped ends:',len(ends))
rng=np.random.default_rng(0); out=[]
for m in ['2021-06','2022-06','2023-06','2024-06']:
    e=da.window_exposures(m); B=e['B']; nodes=pd.Index(e['nodes']); ids=e['ids']
    ca=np.array([n.split('.')[0] for n in nodes])
    for j,cid in enumerate(ids):
        b=id2br.get(cid)
        if b not in ends: continue
        sa,na,sb,nb=ends[b]; ia=[nodes.get_loc(x) for x in na if x in nodes]; ib=[nodes.get_loc(x) for x in nb if x in nodes]
        if not ia or not ib: continue
        row=B[j]; d=abs(row[ia].mean()-row[ib].mean())
        r=bri.loc[b]; cas={r.fca}|({r.tca} if isinstance(r.tca,str) and r.tca!='*' else set())
        pool=np.where(np.isin(ca,list(cas)))[0]
        rp=np.abs(row[rng.choice(pool,4000)]-row[rng.choice(pool,4000)])
        out.append(dict(month=m,cid=cid,b=b,d=d,pct=(d>rp).mean(),opp=np.sign(row[ia].mean())!=np.sign(row[ib].mean()),range=row.max()-row.min()))
R=pd.DataFrame(out)
print('rows',len(R),' pct vs random same-area pairs: mean %.3f median %.3f, share>0.9 %.3f; opposite signs %.3f; |e(A->B)|/row range median %.3f'%(R.pct.mean(),R.pct.median(),(R.pct>.9).mean(),R.opp.mean(),(R.d/R.range).median()))
print(pd.DataFrame([(b,)+ends[b][::1] for b in list(ends)[:8]]).to_string())
