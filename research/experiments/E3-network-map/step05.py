import sys,re; sys.path.insert(0,'.')
import pandas as pd, numpy as np
A=pd.read_pickle('work/experiments/E3/auction_resolved.pkl'); I=pd.read_pickle('work/experiments/E3/da_ids.pkl')
blob=' '.join((I.Branch.fillna('')+' | '+I['Constraint Name'].fillna('')).str.upper().tolist())
blobn=re.sub(r'[^A-Z0-9|]','',blob)
nm=A[A.status=='nomatch'].copy()
def element(row):
    t=row.dev.split()
    if row.DeviceType=='Flowgate': return None
    if row.DeviceType=='Nomogram': return t[1] if len(t)>1 else None
    return t[0]
nm['el']=nm.apply(element,axis=1)
def found(el):
    if not el or len(re.sub(r'[^A-Z0-9]','',el))<4: return False
    return re.sub(r'[^A-Z0-9]','',el.upper()) in blobn
u=nm.drop_duplicates('dev').copy(); u['inDA']=u.el.map(found)
nm['inDA']=nm.dev.map(dict(zip(u.dev,u.inDA)))
tot=A.mc.sum()
print('nomatch MC share by (type,inDA):'); print((nm.groupby(['DeviceType','inDA']).mc.sum()/tot).round(4))
print(u[u.inDA].sort_values('mc',ascending=False)[['DeviceName','DeviceType','Contingency']].head(10).to_string())
