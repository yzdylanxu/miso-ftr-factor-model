import sys,re; sys.path.insert(0,'.')
import pandas as pd, numpy as np
from research import data_access as da
I=pd.read_pickle('work/experiments/E3/da_ids.pkl'); br=pd.read_pickle('work/experiments/E3/branches.pkl'); M=pd.read_pickle('work/experiments/E3/station_nodes.pkl')
id2br=I.dropna(subset=['Branch']).sort_values('hours',ascending=False).drop_duplicates('Constraint_ID').set_index('Constraint_ID').Branch
bri=br.set_index('Branch')
rng=np.random.default_rng(0)
out=[]
for m in ['2021-06','2022-06','2023-06','2024-06']:
    e=da.window_exposures(m); B=e['B']; nodes=pd.Index(e['nodes']); ids=e['ids']
    ca=np.array([n.split('.')[0] if '.' in n else '' for n in nodes])
    # window mass per id to focus on well-estimated rows
    X=[da.load_month(w) for w in da.window(m)]
    mass=pd.Series(0.0,index=ids)
    for _,mu,lab in X: mass=mass.add(pd.Series(np.abs(mu).sum(0).A1,index=lab),fill_value=0)
    mass=mass.reindex(ids).fillna(0)
    for j,cid in enumerate(ids):
        b=id2br.get(cid)
        if b is None or b not in bri.index: continue
        r=bri.loc[b]; row=B[j]
        top=np.argsort(row)[-10:]; bot=np.argsort(row)[:10]
        ends={r.fca} | ({r.tca} if r.tca not in ('*',) and isinstance(r.tca,str) else set())
        ext=np.r_[top,bot]
        share_ca=np.isin(ca[ext],list(ends)).mean()
        # null: share of all nodes in those CAs
        base=np.isin(ca,list(ends)).mean()
        # station-mapped nodes: percentile of |row - median| 
        nd=M[(M.Branch==b)&(M.n>0)]
        pct=np.nan; opp=np.nan; epct=np.nan
        dev=np.abs(row-np.median(row))
        sides=[]
        for _,s in nd.iterrows():
            idx=[nodes.get_loc(x) for x in s.nodes if x in nodes]
            if idx: sides.append(row[idx].mean()); 
        allidx=[nodes.get_loc(x) for L in nd.nodes for x in L if x in nodes]
        if allidx: pct=(dev[allidx].mean()>dev).mean()
        if len(sides)>=2:
            d=max(sides)-min(sides)
            # null: random node pairs within same CAs
            pool=np.where(np.isin(ca,list(ends)))[0]
            rp=np.abs(row[rng.choice(pool,2000)]-row[rng.choice(pool,2000)])
            epct=(d>rp).mean()
        out.append(dict(month=m,cid=cid,Branch=b,tie=len(ends)>1,mass=mass[cid],share_ca=share_ca,base=base,station_pct=pct,pair_pct=epct,range=row.max()-row.min()))
R=pd.DataFrame(out); R.to_pickle('work/experiments/E3/validation.pkl')
def wm(x,w): return np.average(x,weights=w)
R['w']=R.mass
for nm,g in R.groupby('tie'):
    print('tie' if nm else 'internal', 'n',len(g),' extreme-node share in end CAs: %.3f (null %.3f), mass-weighted %.3f (null %.3f)'%(g.share_ca.mean(),g.base.mean(),wm(g.share_ca,g.w),wm(g.base,g.w)))
s=R.dropna(subset=['station_pct']); print('station-mapped rows',len(s),' mean percentile of |B| at station nodes %.3f (null 0.5), mass-wtd %.3f'%(s.station_pct.mean(),wm(s.station_pct,s.w)))
p=R.dropna(subset=['pair_pct']); print('both-ends mapped rows',len(p),' percentile of |e(A->B)| vs random same-CA pairs %.3f (null 0.5), mass-wtd %.3f; share >0.9: %.3f'%(p.pair_pct.mean(),wm(p.pair_pct,p.w),(p.pair_pct>.9).mean()))
print('range of B row: median %.3f, 90pct %.3f, max %.3f'%(R.range.median(),R.range.quantile(.9),R.range.max()))
