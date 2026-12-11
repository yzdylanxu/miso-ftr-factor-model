import sys; sys.path.insert(0,'.')
import pandas as pd, numpy as np, re, pickle
from research import data_access as da
rows=[]
for m in pd.period_range('2020-12','2024-12',freq='M'):
    try: c=da.load_auction(m)['constraints'].copy()
    except Exception as ex: print(m,ex); continue
    c['month']=str(m); rows.append(c)
A=pd.concat(rows,ignore_index=True)
A.to_pickle('work/experiments/E3/auction_rows.pkl')
A['dev']=A.DeviceName.astype(str)
A['tier1_id']=A.dev.str.extract(r'^(\d+):')[0]
print(len(A), A.DeviceType.value_counts().to_dict())
print('tier1 rows',A.tier1_id.notna().sum())
print(A.groupby(A.tier1_id.notna()).DeviceType.value_counts())
print(A[A.DeviceType=='Nomogram'].dev.str[:3].value_counts().head(10))
