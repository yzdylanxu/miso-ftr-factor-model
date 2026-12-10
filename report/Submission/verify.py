"""Validate the report against saved data without the raw archives or local caches."""
import pandas as pd
import numpy as np
from pathlib import Path
from miso_ftr.pricing.factors import infer
D=Path(__file__).resolve().parent
E=D/'evidence'
T=Path('poster/data')
s=pd.read_csv(E/'S_coverage.csv').iloc[-1]
g=pd.read_csv(E/'A2_group_dollars_with_U_split.csv').set_index('group').dollars_M
assert np.isclose(s.profit,g.Total)
assert np.isclose(s.M_payoff-(s.actual_charge-s.attributed_charge),g.M)
assert np.isclose(g.drop('Total').sum(),g.Total)
# Where the money comes from: seen vs unseen, placebo, delivery-month refit, ridge range
u=pd.read_csv(E/'seen_vs_unseen_stats.csv').set_index('item')
seen=g.filter(regex='^[LU]-(?!new)').sum()
assert np.isclose(u.loc['seen','dollars_M'],seen) and np.isclose(u.loc['unseen','dollars_M'],g['L-new']+g['N-fam']+g.M)
print('Seen vs unseen');print(u.round(3).to_string())
sh=pd.read_csv(E/'P_shuffle_means.csv').set_index('kind')
assert np.isclose(sh.loc['real','M'],g.M,atol=.05)
print('Shuffle placebo (mean of draws)');print(sh[['charge_attributed_share','payoff_reproduced_share']].to_string())
o=pd.read_csv(E/'M_oracle_base_tstats.csv').set_index('item')
print('Delivery-month refit of missed payoff');print(o.loc[['payoff residual','dB N-dev','dB L-new','dB N-fam','dB seen (L+U)'],['dollars_M','nw_t','share_months_pos']].round(3).to_string())
print('No-history devices by year',pd.read_csv(E/'M_oracle_base_by_year.csv').set_index('year')['dB_N-dev'].round(1).to_dict())
lg=pd.read_csv(E/'M_oracle_groups_by_lambda.csv')
lg['seen']=lg[['L-pers','L-reg','L-spor','U-pers','U-reg','U-spor']].sum(1)
print('Seen and M by ridge weight');print(lg[['lam','seen','M']].round(1).to_string(index=False))
r=pd.read_csv(E/'M_oracle_summary.csv').query('lam>=100')
print('Penalty range and historical fit');print(r[['lam','M','r2_cv_mean']].to_string(index=False))
a=pd.read_csv(T/'annual_accounting_millions.csv')
print('Earlier direct-price-link residual, millions',a.query('year<2025').M.sum())
p=pd.read_csv(T/'prompt-60.csv');print('Awards, matched, total, first 48 months',p.eligible.sum(),p.awards.sum(),p.target_profit.sum(),p.target_profit.iloc[:48].sum())
p=pd.read_csv(D/'same_paths.csv');q=pd.read_csv(T/'pricing.csv')
assert np.allclose(p.iloc[:3,3:].values,pd.read_csv(E/'alpha.csv').iloc[:,2:].values)
assert len(p)==6 and len(q)==6
print('Table 1');print(p.to_string(index=False));print(q.to_string(index=False))
z=pd.read_csv(D/'dependence.csv')
assert len(z)==384 and z.groupby(['month','class']).draw.nunique().eq(4).all()
x=z.groupby(['month',z.draw.gt(0)])[['realized_tail','profit','joint_tail','model_tail']].mean()
print(x.groupby(level=1).mean());diff=x.xs(True,level=1)-x.xs(False,level=1)
for label,d in [('full',diff),('post2022',diff.iloc[12:])]:
 t=infer(d.reset_index().melt(id_vars='month'),['variable'],'value')
 print(label,t.to_string(index=False));print('months of increased realized risk',d.realized_tail.gt(0).sum())
 if label=='full':
  assert np.allclose(t.set_index('variable').sort_index(),pd.read_csv(D/'paired.csv').set_index('variable').sort_index())
 else: assert np.isclose(t.set_index('variable').loc['realized_tail','mean'],.093113,atol=1e-6)
for f in ['dispatch','qp_times','lp_times']:
 a=pd.read_csv(D/(f+'.csv'));print(f,len(a),a.seconds.agg(['min','median','max']).to_dict())
print('All assertions passed.')
