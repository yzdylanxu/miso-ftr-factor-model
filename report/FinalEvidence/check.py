"""Run from the repository root with python -m report.FinalEvidence.check."""
from pathlib import Path
import numpy as np
import pandas as pd
from miso_ftr.pricing.factors import infer

out = Path(__file__).resolve().parent
risk = pd.read_csv('research/risk-checks-monthly.csv').groupby('month').mean(numeric_only=True)
profits = pd.read_csv('research/cvar-monthly.csv').pivot_table(
    index='month', columns='portfolio', values='realized_profit')
rows = []
for name, difference in [
    ('counterflow minus prevailing', risk.fitted_counterflow-risk.fitted_prevailing),
    ('historical minimum minus characteristic midpoint',
     (profits['naive_theta_0.00']-profits['premium_theta_0.50']).loc['2022':]),
]:
    for y in [difference, difference.loc['2024':]]:
        assert y.notna().all()
        test = infer(y.rename('value').reset_index().assign(contrast=name), ['contrast'], 'value')
        test['start'], test['end'] = y.index[0], y.index[-1]
        rows.append(test)
tests = pd.concat(rows, ignore_index=True)
tests.to_csv(out/'paired_comparisons.csv',index=False)
print(tests.to_string(index=False))
p = pd.read_csv('poster/data/pricing.csv').query('sample=="pooled"').set_index('model')
print('Reduction in mean absolute alpha',1-p.mean_abs_alpha/p.loc['market','mean_abs_alpha'])
a = pd.read_csv('research/rolling-fit.csv')
print('Active, total',a.bound_active.sum(),(a.nodes*a.ids).sum())
t = pd.read_csv('report/Submission/dispatch.csv')
for mesh, spread, relief in [(0,50,50),(1,100,150)]:
    d = t.loc[t.mesh==mesh].set_index('limit')
    np.testing.assert_allclose(d.loc[50,['gA','gC','fAB','fCB']], [50]*4)
    np.testing.assert_allclose(d.loc[50,'pB']-d.loc[50,'pA'],spread)
    np.testing.assert_allclose(d.loc[50,'cost']-d.loc[51,'cost'],relief)
