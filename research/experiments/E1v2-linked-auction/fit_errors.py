"""Error metrics for the (E) fit check, alongside R^2: MAE, RMSE, median absolute error, and scale.

    OMP_NUM_THREADS=4 .venv/bin/python research/experiments/E1v2-linked-auction/fit_errors.py

Same computation as lib.nodal_fit (top-200 window constraints, ridge 0.01, 5 hash folds by node name / by area
prefix, path = predicted sink - predicted source), and the same shuffled-B benchmarks as fit_benchmark.py (seed =
YYYYMM). Units: auction nodal and path prices are $/MW for the class-month; dividing by the class hours gives $/MWh.
Node metrics are unweighted across nodes; path metrics are MW-weighted across awarded paths.
Scale columns: mean |y| (typical size of the target), sd(y) (its spread across nodes or paths); MAE / sd(y) is a
unit-free error. 2021-2024 only. Output: tables/E_errors_monthly.csv, tables/E_errors_summary.csv.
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

if da.unlocked():
    sys.exit('FINAL_HOLDOUT is set: 2021-2024 only.')
K, RHO = 200, 0.01
stats = pickle.load(open(da.ROOT / 'work/experiments/E1/month_stats.pkl', 'rb'))
BOOK = lib.NameBook()


def wstats(y, f, w=None):
    w = np.ones_like(y) if w is None else w
    e = np.abs(y - f)
    order = np.argsort(e)
    cw = np.cumsum(w[order]) / w.sum()
    ybar = np.average(y, weights=w)
    return dict(mae=np.average(e, weights=w), rmse=np.sqrt(np.average(e ** 2, weights=w)),
                medae=e[order][np.searchsorted(cw, 0.5)], mean_abs_y=np.average(np.abs(y), weights=w),
                sd_y=np.sqrt(np.average((y - ybar) ** 2, weights=w)),
                r2=1 - np.average(e ** 2, weights=w) / np.average((y - ybar) ** 2, weights=w))


def cv_fit(X, y, fold):
    fit = np.zeros_like(y)
    for f in np.unique(fold):
        tr = fold != f
        fit[~tr] = X[~tr] @ lib._ridge(X[tr], y[tr], RHO)
    return fit


rows = []
for m in da.delivery_months():
    ctx = lib.month_context(m, stats, BOOK.asof(m))
    allnodes = np.asarray(ctx['nodes'])
    area = np.array([n.split('.')[0] for n in allnodes])
    rng = np.random.default_rng(int(str(m).replace('-', '')))      # same seeds as fit_benchmark.py
    perm_all = rng.permutation(len(allnodes))
    perm_area = np.arange(len(allnodes))
    for a in np.unique(area):
        idx = np.where(area == a)[0]
        perm_area[idx] = idx[rng.permutation(len(idx))]
    for cls in lib.CLASSES:
        H = lib.calendar_hours(m)[cls]
        paths, _, _ = lib.class_paths(ctx, cls)
        phi = da.load_auction(m)['nodal'].xs(cls, level=1)
        phi = phi[~phi.index.duplicated()]
        nodes = ctx['nodes'].intersection(phi.index)
        pos = ctx['nodes'].get_indexer(nodes)
        y = -(phi[nodes].to_numpy() - phi[HUB])
        top = np.argsort(-ctx['table'].reindex(ctx['ids'])['mass_' + cls].fillna(0.0).to_numpy())[:K]
        fold = np.array([lib._fold_of(n) for n in nodes])
        bfold = np.array([lib._fold_of(n.split('.')[0]) for n in nodes])
        nodepos = pd.Series(np.arange(len(nodes)), index=nodes)
        si, di = nodepos.reindex(paths.Source).to_numpy(), nodepos.reindex(paths.Sink).to_numpy()
        ok = ~(np.isnan(si) | np.isnan(di))
        si, di = si[ok].astype(int), di[ok].astype(int)
        P, MW = paths.P.to_numpy()[ok], paths.MW.to_numpy()[ok]
        for kind, perm in (('real', None), ('shuffle_area', perm_area), ('shuffle_all', perm_all)):
            B = ctx['B'] if perm is None else ctx['B'][:, perm]
            X = B[top][:, pos].T
            fit_n, fit_a = cv_fit(X, y, fold), cv_fit(X, y, bfold)
            for test, yy, ff, w in (('node', y, fit_n, None), ('area', y, fit_a, None),
                                    ('path', P, fit_n[di] - fit_n[si], MW)):
                s = wstats(yy, ff, w)
                rows.append(dict(month=str(m), cls=cls, kind=kind, test=test, hours=H, n=len(yy), **s,
                                 mae_per_mwh=s['mae'] / H, rmse_per_mwh=s['rmse'] / H, medae_per_mwh=s['medae'] / H,
                                 mean_abs_y_per_mwh=s['mean_abs_y'] / H, sd_y_per_mwh=s['sd_y'] / H,
                                 mae_over_sd=s['mae'] / s['sd_y'], mae_over_mean_abs=s['mae'] / s['mean_abs_y']))
    print(m, flush=True)

R = pd.DataFrame(rows)
R.to_csv(HERE / 'tables/E_errors_monthly.csv', index=False, float_format='%.6g')
cols = ['r2', 'mae_per_mwh', 'rmse_per_mwh', 'medae_per_mwh', 'mean_abs_y_per_mwh', 'sd_y_per_mwh',
        'mae_over_sd', 'mae_over_mean_abs']
S = R.groupby(['test', 'kind'])[cols].mean()
S.to_csv(HERE / 'tables/E_errors_summary.csv', float_format='%.6g')
pd.set_option('display.width', 200)
print(S.round(4).to_string())
