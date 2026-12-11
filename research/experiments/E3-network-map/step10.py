import sys,re; sys.path.insert(0,'.')
import pandas as pd, numpy as np
I=pd.read_pickle('work/experiments/E3/da_ids.pkl'); br=pd.read_pickle('work/experiments/E3/branches.pkl')
N=lambda s: re.sub(r'[^A-Z0-9]','',str(s).upper())
def stset(text):
    t=re.sub(r'\([^)]*\)','',str(text).upper())
    t=re.sub(r'\b\d{2,3}(/\d{2,3})?\b','',t)
    t=re.sub(r'\b(TR|T|AT|TB|XF|BK)\d*\w*\b','',t)
    parts=[N(x) for x in re.split(r'[-+]',t) if len(N(x))>=3]
    return parts
# index monitored branches by their station key prefixes (first 4 chars of each station)
key=lambda s: s[:4]
idx={}
for r in br.itertuples():
    sts=[s for s in r.stations if len(s)>=3]
    for a in sts:
        for b in sts:
            if a!=b: idx.setdefault((key(a),key(b)),set()).add(r.Branch)
    if r.typ=='XF' and sts: idx.setdefault((key(sts[0]),'XF'),set()).add(r.Branch)
U=I.drop_duplicates(['Constraint_ID','Contingency Description']).copy()
def mapc(c):
    c=str(c)
    if c.upper() in ('ACTUAL','NAN',''): return 'base'
    p=stset(c)
    if len(p)>=2:
        for a,b in zip(p,p[1:]):
            if (key(a),key(b)) in idx: return 'mapped'
    if len(p)==1 and (key(p[0]),'XF') in idx: return 'mapped'
    return 'unmapped'
U['cmap']=U['Contingency Description'].map(mapc)
w=U.absmu
print('by IDs:',U.cmap.value_counts(normalize=True).round(3).to_dict())
print('by DA |mu| mass:',(U.groupby('cmap').absmu.sum()/w.sum()).round(3).to_dict())
print(U[U.cmap=='unmapped'].sort_values('absmu',ascending=False)['Contingency Description'].head(12).tolist())
