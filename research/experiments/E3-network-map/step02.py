import sys; sys.path.insert(0,'.')
import pandas as pd, numpy as np, re
from research import data_access as da
fr=[]
for y in range(2020,2025):
    r=pd.read_csv(da.report(f'bc-{y}'),skiprows=2,dtype=str)
    r=r[pd.to_datetime(r['Market Date'],format='%m/%d/%Y',errors='coerce').notna()]
    r=r.rename(columns={r.columns[3]:'Branch'})
    r['mu']=r['Shadow Price'].str.replace(r'[$,)]','',regex=True).str.replace('(','-',regex=False).astype(float)
    r['month']=pd.to_datetime(r['Market Date'],format='%m/%d/%Y').dt.to_period('M').astype(str)
    fr.append(r[['month','Constraint_ID','Constraint Name','Branch','Contingency Description','mu']])
D=pd.concat(fr).dropna(subset=['Constraint_ID'])
D.to_pickle('work/experiments/E3/da_rows.pkl')
ids=(D.groupby(['Constraint_ID','Constraint Name','Branch','Contingency Description'],dropna=False)
      .agg(hours=('mu','size'),absmu=('mu',lambda x: x.abs().sum()),first=('month','min'),last=('month','max')).reset_index())
ids.to_pickle('work/experiments/E3/da_ids.pkl')
print(len(D), ids.Constraint_ID.nunique(), len(ids))
print(ids.Branch.sample(15,random_state=2).tolist())
print(ids['Contingency Description'].sample(15,random_state=2).tolist())
print(ids.Branch.str.extract(r'\((\w+)/')[0].value_counts().to_dict())
