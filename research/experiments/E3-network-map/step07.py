import sys,re; sys.path.insert(0,'.')
import pandas as pd, numpy as np
from research import data_access as da
br=pd.read_pickle('work/experiments/E3/branches.pkl')
N=lambda s: re.sub(r'[^A-Z0-9]','',str(s).upper())
def stations(r):
    out=[N(r.st0)]
    name=str(r['name'])
    if ' FLO ' in name or re.search(r'\w\s*-\s*\w',name.split(' FLO ')[0]) and not name.endswith('_LN'):
        mon=re.sub(r'\b\d{2,3}(/\d{2,3})?\b','',name.split(' FLO ')[0])
        parts=[N(x) for x in re.split(r'\s*-\s*',mon) if N(x)]
        out+= parts[:1] if r.typ=='XF' else parts
    m=re.match(r'^([A-Z0-9_]{5})([A-Z0-9_]{5})\d{2}_\d$',str(r.el))
    if m and r.typ=='LN': out+=[N(m.group(1)),N(m.group(2))]
    res=[];[res.append(s) for s in out if len(s)>=3 and s not in res and len(s)<=12]
    return res
br['stations']=br.apply(stations,axis=1)
# node universe: union of B nodes for a few months
nodes=set()
for m in ['2021-06','2022-06','2023-06','2024-06']: nodes|=set(da.window_exposures(m)['nodes'])
nodes=sorted(nodes)
STOP={'AZ','ARR','AGG','CC','DR','LD','UN','GEN','CT','ST'}
ntab=[]
for n in nodes:
    parts=n.split('.')
    if len(parts)<2: continue
    toks=[N(p) for p in parts[1:] if N(p) not in STOP and len(N(p))>=3]
    if toks: ntab.append((n,parts[0],toks[0]))
ntab=pd.DataFrame(ntab,columns=['node','ca','tok'])
def lcp(a,b):
    i=0
    while i<min(len(a),len(b)) and a[i]==b[i]: i+=1
    return i
def match_station(st,cas):
    c=ntab[ntab.ca.isin(cas)]
    need=min(5,len(st))
    sc=c.tok.map(lambda t: lcp(st,t))
    ok=c[sc>=need]
    return ok.node.tolist()
rows=[]
for r in br.itertuples():
    cas={r.fca} if r.tca in ('*','',None) or pd.isna(r.tca) else {r.fca,r.tca}
    for i,st in enumerate(r.stations):
        nd=match_station(st,cas)
        rows.append(dict(Branch=r.Branch,station=st,pos=i,cas='/'.join(sorted(cas)),nodes=nd,n=len(nd)))
M=pd.DataFrame(rows); M.to_pickle('work/experiments/E3/station_nodes.pkl'); br.to_pickle('work/experiments/E3/branches.pkl')
bm=M.groupby('Branch').agg(n_st=('station','size'),n_hit=('n',lambda x:(x>0).sum()))
w=br.set_index('Branch').absmu.reindex(bm.index).fillna(0)
print('branches',len(bm),' with >=1 station mapped',(bm.n_hit>=1).mean().round(3),' >=2 stations mapped',(bm.n_hit>=2).mean().round(3))
print('weighted by DA |mu| mass: >=1',(w[bm.n_hit>=1].sum()/w.sum()).round(3),' >=2',(w[bm.n_hit>=2].sum()/w.sum()).round(3))
print(M[M.n>0].sample(15,random_state=3)[['Branch','station','nodes']].to_string())
