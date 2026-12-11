"""Benchmark for the (E) fit check: rerun lib.nodal_fit with deliberately wrong B.
  real          : window B (as in run.py)
  shuffle_all   : B's node columns randomly permuted across all nodes (destroys all geography)
  shuffle_area  : node columns permuted only within each utility area (name prefix): keeps area-level structure,
                  destroys within-area geography
Same 200 constraints, ridge 0.01, folds as run.py. Seed = int(YYYYMM). Output tables/E_benchmark*.csv."""
import pickle, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib
from lib import da
stats = pickle.load(open(da.ROOT / 'work/experiments/E1/month_stats.pkl', 'rb'))
BOOK = lib.NameBook()
rows = []
for m in da.delivery_months():
    ctx = lib.month_context(m, stats, BOOK.asof(m))
    nodes = np.asarray(ctx['nodes'])
    area = np.array([n.split('.')[0] for n in nodes])
    rng = np.random.default_rng(int(str(m).replace('-', '')))
    perm_all = rng.permutation(len(nodes))
    perm_area = np.arange(len(nodes))
    for a in np.unique(area):
        idx = np.where(area == a)[0]
        perm_area[idx] = idx[rng.permutation(len(idx))]
    for cls in lib.CLASSES:
        paths, _, _ = lib.class_paths(ctx, cls)
        for kind, perm in (('real', None), ('shuffle_all', perm_all), ('shuffle_area', perm_area)):
            c = dict(ctx)
            if perm is not None:
                c['B'] = ctx['B'][:, perm]
            fit = lib.nodal_fit(c, cls, paths)
            rows.append(dict(month=str(m), cls=cls, kind=kind, r2_node=fit['r2_cv'], r2_area=fit['r2_block_cv'],
                             r2_path=fit['path_r2_cv_mw']))
    print(m, flush=True)
R = pd.DataFrame(rows)
R.to_csv(HERE / 'tables/E_benchmark_monthly.csv', index=False, float_format='%.6g')
S = R.groupby('kind')[['r2_node', 'r2_area', 'r2_path']].agg(['mean', 'median'])
S.columns = ['_'.join(c) for c in S.columns]
S.to_csv(HERE / 'tables/E_benchmark.csv', float_format='%.6g')
print(S.round(3).to_string())
