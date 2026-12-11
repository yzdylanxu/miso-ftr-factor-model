"""Held-out auction nodal prices for one class-month (June 2022, Peak): real map vs map shuffled within area.

    .venv/bin/python research/experiments/E1v2-linked-auction/heldout_points.py

Writes tables/heldout_points_2022-06_Peak.csv (node, actual, pred_real, pred_shuffle_area, all $/MWh), the scatter
in report/attribution (Figure fit). Same protocol as fit_benchmark.py: top-200 window constraints, 5 hash folds,
ridge 1% of the mean Gram diagonal, shuffle seed 202206. Moved here from the retired poster script.
"""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib  # noqa: E402
from lib import da, HUB  # noqa: E402

assert not da.unlocked()
m = [x for x in da.delivery_months() if str(x) == '2022-06'][0]
stats = pickle.load(open(da.ROOT / 'work/experiments/E1/month_stats.pkl', 'rb'))
ctx = lib.month_context(m, stats, lib.NameBook().asof(m))
allnodes = np.asarray(ctx['nodes'])
area = np.array([n.split('.')[0] for n in allnodes])
rng = np.random.default_rng(202206)
rng.permutation(len(allnodes))                     # keep the seed sequence of fit_benchmark.py / fit_errors.py
perm_area = np.arange(len(allnodes))
for a in np.unique(area):
    idx = np.where(area == a)[0]
    perm_area[idx] = idx[rng.permutation(len(idx))]
cls = 'Peak'
H = lib.calendar_hours(m)[cls]
phi = da.load_auction(m)['nodal'].xs(cls, level=1)
phi = phi[~phi.index.duplicated()]
nodes = ctx['nodes'].intersection(phi.index)
pos = ctx['nodes'].get_indexer(nodes)
y = -(phi[nodes].to_numpy() - phi[HUB])
top = np.argsort(-ctx['table'].reindex(ctx['ids'])['mass_' + cls].fillna(0.0).to_numpy())[:200]
fold = np.array([lib._fold_of(n) for n in nodes])


def cv(X):
    f = np.zeros_like(y)
    for k in np.unique(fold):
        tr = fold != k
        f[~tr] = X[~tr] @ lib._ridge(X[tr], y[tr], 0.01)
    return f


pd.DataFrame({'node': nodes, 'actual': y / H, 'pred_real': cv(ctx['B'][top][:, pos].T) / H,
              'pred_shuffle_area': cv(ctx['B'][:, perm_area][top][:, pos].T) / H}).to_csv(
    HERE / 'tables' / 'heldout_points_2022-06_Peak.csv', index=False)
