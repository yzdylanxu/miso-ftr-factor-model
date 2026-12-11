import sys,re; sys.path.insert(0,'.'); sys.path.insert(0,'research/experiments/E1-constraint-excess')
import pandas as pd, numpy as np
from lib import _device_keys, norm, _branch_family
A=pd.read_pickle('work/experiments/E3/auction_rows.pkl'); I=pd.read_pickle('work/experiments/E3/da_ids.pkl')
A['dev']=A.DeviceName.astype(str); A['t1']=A.dev.str.extract(r'^(\d+):')[0]
A['code']=A.Contingency.astype(str).str.strip()
# modal contingency text per DA ID
idc=I.sort_values('hours',ascending=False).drop_duplicates('Constraint_ID').set_index('Constraint_ID')
t1=A[A.t1.notna()].copy(); t1['da_cont']=t1.t1.map(idc['Contingency Description'])
print('tier1 rows with DA id known:',t1.da_cont.notna().mean())
cnt=t1.dropna(subset=['da_cont']).groupby(['code','da_cont']).size().rename('n').reset_index()
best=cnt.sort_values('n',ascending=False).drop_duplicates('code')
tot=cnt.groupby('code').n.sum(); best['purity']=best.n/best.code.map(tot)
print('codes learned',len(best),' purity median',best.purity.median(),' share purity>=0.8',(best.purity>=.8).mean())
print(best.head(12).to_string())
code2cont=dict(zip(best.code,best.da_cont))
# non-tier1 rows: Line/Transformer/Nomogram/Flowgate
nt=A[A.t1.isna()].copy()
print('BASE CASE share of nontier1 rows:',(nt.code=='BASE CASE').mean(), ' code known:',nt.code.isin(code2cont).mean())
print('DA contingency ACTUAL-like:',I['Contingency Description'].astype(str).str.upper().str.contains('ACTUAL|BASE').mean())
mc=nt.MarginalCost.astype(float); print('MC share of nontier1 with known code or BASE:',mc[nt.code.isin(code2cont)|(nt.code=='BASE CASE')].sum()/mc.sum())
import pickle; pickle.dump(code2cont,open('work/experiments/E3/code2cont.pkl','wb')); best.to_csv('work/experiments/E3/code2cont.csv',index=False)
