import sys,re; sys.path.insert(0,'.')
import pandas as pd, numpy as np
I=pd.read_pickle('work/experiments/E3/da_ids.pkl')
# one row per branch (monitored element)
I=I.dropna(subset=['Branch'])
br=I.groupby('Branch').agg(name=('Constraint Name',lambda x:x.value_counts().index[0]),absmu=('absmu','sum'),n_ids=('Constraint_ID','nunique')).reset_index()
p=br.Branch.str.extract(r'^(?P<st0>\S+)\s+(?P<el>\S+)\s+(?P<ckt>\S+)?\s*\((?P<typ>\w+)/(?P<fca>[^/]*)/(?P<tca>[^)]*)\)')
br=pd.concat([br,p],axis=1)
def stations(r):
    mon=str(r['name']).split(' FLO ')[0]
    mon=re.sub(r'\b\d{2,3}(/\d{2,3})?\b','',mon)          # drop kV
    parts=[x.strip() for x in re.split(r'\s*-\s*',mon) if x.strip()]
    if r.typ=='XF': parts=parts[:1]
    out=[str(r.st0)]+parts
    seen=[];[seen.append(re.sub(r'[^A-Z0-9]','',s.upper())) for s in out if re.sub(r'[^A-Z0-9]','',s.upper()) not in seen]
    return [s for s in seen if len(s)>=3]
br['stations']=br.apply(stations,axis=1)
br.to_pickle('work/experiments/E3/branches.pkl')
print(len(br), br.typ.value_counts().to_dict())
print(br.sort_values('absmu',ascending=False)[['Branch','name','stations','fca','tca']].head(15).to_string())
