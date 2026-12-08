from pathlib import Path
import numpy as np,pandas as pd
from miso_ftr.pricing.comparison import OUT,MONTHS,KEY,SPECS,batch_fit,infer
D=Path(__file__).resolve().parent
assert len(set(MONTHS))==60 and MONTHS[47]=='2024-12'
f=pd.read_pickle(OUT/'factors.pkl')
o=pd.concat(pd.read_pickle(OUT/f'{m}-paths.pkl')[KEY+['month','pair','profit']] for m in MONTHS)
eligible=o[o.month<='2024-12'].groupby(KEY).profit.agg(['size','min','max'])
eligible=eligible[(eligible['size']>=24)&(eligible['max']-eligible['min']>1e-10)]
o=o.merge(eligible[[]],left_on=KEY,right_index=True,how='inner')
rows=[]
for last in [48,60]:
 m=MONTHS[:last]
 res={k:[] for k in ['market','physical_3','statistical_3']}
 for (c,p),g in o.groupby(['Class','pair']):
  y=g.pivot(index=KEY,columns='month',values='profit').reindex(columns=m).to_numpy()
  for k in res:
   x=f[(f.Class==c)&(f.pair==p)].set_index('month').loc[m,SPECS[k]].to_numpy()
   res[k].append(batch_fit(y,x))
 for k,ps in res.items():
  a,p,_=np.vstack(ps).T
  rows.append([m[-1],k,len(a),a.mean(),(p<=.10).mean()])
t=pd.DataFrame(rows,columns=['through','model','paths','abs_alpha','sig10'])
assert (t.paths==5496).all()
assert np.allclose(t.iloc[:3,3:].values,pd.read_csv(D/'evidence/alpha.csv').iloc[:,2:].values)
print(t);t.to_csv(D/'same_paths.csv',index=False)
print('with 2025 observations',o[o.month>'2024-12'].groupby(KEY).ngroups)
v=pd.read_csv('poster/data/cvar-monthly.csv')
out=[]
for end in ['2024-12','2025-12']:
 z=v[v.month.between('2022-01',end)&v.portfolio.isin(['equal_weight','premium_theta_0.50'])].groupby(['month','portfolio']).mean(numeric_only=True).reset_index()
 z['gain']=z.realized_profit-z.month.map(z[z.portfolio=='equal_weight'].set_index('month').realized_profit)
 out.append(z.groupby('portfolio')[['realized_profit','realized_cvar']].mean().join(infer(z,['portfolio'],'gain').set_index('portfolio')).assign(through=end))
c=pd.concat(out);print(c.to_string());c.to_csv(D/'portfolio_windows.csv')
g=pd.read_csv(D/'evidence/A_mismatch_split_by_year_M.csv').iloc[-1]
total=pd.read_csv(D/'evidence/A2_group_dollars_with_U_split.csv').set_index('group').dollars_M.Total
a=g.actual_charge;b=a+total
print('observed, fitted, percent covered',a,b,g.attributed_charge,b-g.M_payoff,100*g.attributed_charge/a,100*(b-g.M_payoff)/b,'gap',g.M_payoff-g.M_charge)
