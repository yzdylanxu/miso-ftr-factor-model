import sys,re,pickle; sys.path.insert(0,'.'); sys.path.insert(0,'research/experiments/E1-constraint-excess')
import pandas as pd, numpy as np
from lib import _device_keys, norm
A=pd.read_pickle('work/experiments/E3/auction_rows.pkl'); I=pd.read_pickle('work/experiments/E3/da_ids.pkl')
code2cont=pickle.load(open('work/experiments/E3/code2cont.pkl','rb'))
A['dev']=A.DeviceName.astype(str); A['t1']=A.dev.str.extract(r'^(\d+):')[0]; A['code']=A.Contingency.astype(str).str.strip()
A['mc']=A.MarginalCost.astype(float)
key2ids={}
for cid,b,n in zip(I.Constraint_ID,I.Branch,I['Constraint Name']):
    for k in _device_keys(b,n): key2ids.setdefault(k,set()).add(cid)
cont_of={}  # id -> set of contingency texts
for cid,c in zip(I.Constraint_ID,I['Contingency Description'].astype(str)): cont_of.setdefault(cid,set()).add(norm(c))
def devkeys(row):
    d=row.dev; ks={norm(d)}
    if row.DeviceType in ('Nomogram','Flowgate'):
        t=d.split()
        if len(t)>=3: ks|={norm(t[1]+t[2]), norm(t[1])}
        if len(t)>=2: ks.add(norm(t[1]))
    return ks
def resolve(row):
    if isinstance(row.t1,str): return 'tier1',[row.t1]
    ids=set().union(*[key2ids.get(k,set()) for k in devkeys(row)])
    if not ids: return 'nomatch',[]
    target=code2cont.get(row.code)
    if target is None: return 'branch_only',sorted(ids)
    hit=[i for i in ids if norm(target) in cont_of.get(i,())]
    return ('exact',sorted(hit)) if hit else ('branch_only',sorted(ids))
res=A.apply(resolve,axis=1); A['status']=res.str[0]; A['da_ids']=res.str[1]
A['n_ids']=A.da_ids.str.len()
s=A.groupby('status').mc.sum()/A.mc.sum(); print('MC share by status:\n',s.round(4))
print(A.groupby(['status','DeviceType']).mc.sum().unstack().fillna(0).div(A.mc.sum()).round(4))
print('exact rows: n_ids dist', A[A.status=='exact'].n_ids.value_counts().head(5).to_dict())
A.to_pickle('work/experiments/E3/auction_resolved.pkl')
nm=A[A.status=='nomatch'].sort_values('mc',ascending=False)
print(nm.groupby('DeviceType').mc.sum()/A.mc.sum())
print(nm.drop_duplicates('dev')[['month','DeviceName','DeviceType','ControlArea','Contingency','mc']].head(25).to_string())
