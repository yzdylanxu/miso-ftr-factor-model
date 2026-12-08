"""Cross-fitted MISO pricing tests on directed prompt path-class observations."""
import hashlib
from itertools import combinations_with_replacement

import numpy as np
import pandas as pd
from scipy import stats

from miso_ftr.data.panel import WORK, ROOT, TABLES

MONTHS = pd.period_range('2021-01', '2025-12', freq='M').astype(str).tolist()
KEY = ['Class', 'Source', 'Sink']
MODELS = ['bounded', 'statistical', 'ridge']
CACHE = ROOT / 'work/pricing'
PAIRS = list(combinations_with_replacement(range(5), 2))
RANK = 3


def fold(name):
    return int(hashlib.sha256(name.encode()).hexdigest(), 16) % 5


def month_inputs(month):
    awards = pd.read_pickle(WORK / f'{month}-awards.pkl')
    paths = awards.groupby(KEY, sort=False).agg(mw=('MW','sum'), profit=('profit_per_mwh','first'),
                                              low=('ClearingPrice','min'), high=('ClearingPrice','max')).reset_index()
    if not paths.low.eq(paths.high).all():
        raise ValueError(f'Multiple prompt clearing prices per path in {month}')
    paths = paths[paths.Source.ne(paths.Sink)].copy()
    names = pd.unique(pd.concat([paths.Source, paths.Sink]))
    folds = {n: fold(n) for n in names}
    paths['left'] = paths.Source.map(folds)
    paths['right'] = paths.Sink.map(folds)
    paths['pair'] = 10*np.minimum(paths.left,paths.right) + np.maximum(paths.left,paths.right)
    paths['month'] = month
    return paths.drop(columns=['low','high'])


def prepare():
    CACHE.mkdir(exist_ok=True, parents=True)
    for month in MONTHS:
        frame = month_inputs(month)
        frame.to_pickle(CACHE / f'{month}.pkl')
    all_paths = pd.concat([pd.read_pickle(CACHE / f'{m}.pkl')[KEY] for m in MONTHS], ignore_index=True)
    counts = all_paths.groupby(KEY).size().rename('months')
    print(counts.describe(), counts.ge(36).sum(), counts.ge(48).sum(), counts.eq(60).sum(), flush=True)
    counts[counts.ge(36)].to_pickle(CACHE / 'counts.pkl')


def factor_panel():
    """Exclude both endpoint buckets from each test path's explanatory series."""
    factors, observations, forecasts = [], [], []
    counts = pd.read_pickle(CACHE / 'counts.pkl')
    history = {}
    for t, month in enumerate(MONTHS):
        paths = pd.read_pickle(CACHE / f'{month}.pkl')
        nodal = pd.read_pickle(WORK / f'{month}-nodal.pkl')
        bases = {m: pd.read_pickle(ROOT / f'work/rolling/{month}-{m}.pkl') for m in MODELS}
        nodes = bases['bounded'].index
        if not all(v.index.equals(nodes) for v in bases.values()):
            raise ValueError('Bases differ in node support')
        buckets = np.array([fold(n) for n in nodes])
        for label, group in paths.groupby('Class'):
            y = nodal[label].reindex(nodes).to_numpy()
            full = np.average(group.profit, weights=group.mw)
            valid = group.Source.isin(nodes) & group.Sink.isin(nodes)
            sample = group.loc[valid].copy()
            sample['months'] = counts.reindex(pd.MultiIndex.from_frame(sample[KEY])).to_numpy()
            observations.append(sample.loc[sample.months.ge(36), KEY + ['month','pair','profit']])
            for left, right in PAIRS:
                pair = 10*left + right
                exclude = [left, right]
                train = np.isfinite(y) & ~np.isin(buckets, exclude)
                market = group[~group.left.isin(exclude) & ~group.right.isin(exclude)]
                row = dict(month=month, Class=label, pair=pair, full_market=full,
                           market=np.average(market.profit, weights=market.mw), training_nodes=train.sum())
                test = sample[sample.pair.eq(pair)]
                source = nodes.get_indexer(test.Source)
                sink = nodes.get_indexer(test.Sink)
                for model, basis in bases.items():
                    v = basis.to_numpy()[:, :RANK]
                    design = np.column_stack([np.ones(train.sum()), v[train]])
                    beta, _, rank, _ = np.linalg.lstsq(design, y[train], rcond=None)
                    if rank != RANK+1:
                        raise ValueError('Rank deficient factor fit')
                    row.update({model+str(k): f for k, f in enumerate(beta[1:], 1)})
                    past = history.setdefault((label, pair, model), [])
                    if t >= 24:
                        # Use only payoffs through t-2, mirroring the training embargo.
                        expected = (v[sink]-v[source]) @ np.mean(past[:-1], axis=0)
                        by_score = np.argsort(expected)
                        n = len(test)//5
                        if n < 1 or np.ptp(expected) == 0:
                            raise ValueError('Insufficient spread for sorting')
                        profit = test.profit.to_numpy()
                        low, high = by_score[:n], by_score[-n:]
                        forecasts.append(dict(month=month, Class=label, pair=pair, model=model, n=n,
                                              high=profit[high].mean(), low=profit[low].mean(),
                                              spread=profit[high].mean()-profit[low].mean()))
                    past.append(beta[1:])
                factors.append(row)
    pd.concat(observations).to_pickle(CACHE / 'observations.pkl')
    pd.DataFrame(factors).to_pickle(CACHE / 'factors.pkl')
    pd.DataFrame(forecasts).to_pickle(CACHE / 'sorts.pkl')


def hac_fit(values, predictors, calendar, lags=3):
    """OLS with a calendar-spaced Bartlett HAC estimate for the intercept."""
    x = np.column_stack([np.ones(len(values)), predictors])
    inverse = np.linalg.pinv(x)
    coef = inverse @ values
    residual = values - x @ coef
    n, k = x.shape
    if np.linalg.matrix_rank(x) < k:
        raise ValueError('Degenerate design')
    influence = np.zeros(len(MONTHS))
    influence[calendar] = inverse[0] * residual
    variance = influence @ influence
    for lag in range(1, lags+1):
        variance += 2 * (1-lag/(lags+1)) * (influence[lag:] @ influence[:-lag])
    se = np.sqrt(max(0, variance*n/(n-k)))
    tstat = coef[0]/se if se > 1e-12 else np.nan
    total = ((values-values.mean())**2).sum()
    adjusted = 1-(residual@residual/total)*(n-1)/(n-k) if total > 1e-15 else np.nan
    return coef[0], tstat, adjusted


def alpha_tests():
    obs = pd.read_pickle(CACHE / 'observations.pkl')
    factors = pd.read_pickle(CACHE / 'factors.pkl')
    merged = obs.merge(factors, on=['Class','pair','month'], how='left', validate='many_to_one')
    merged['t'] = pd.Index(MONTHS).get_indexer(merged.month)
    specs = {'full_market':['full_market'], 'market':['market']}
    for model in MODELS:
        cols = [model+str(i) for i in range(1, RANK+1)]
        specs[model] = cols
        specs['market+'+model] = ['market']+cols
    specs['market+statistical+bounded'] = specs['market+statistical'] + specs['bounded']
    rows = []
    omissions = []
    matrix = merged.select_dtypes(include='number')
    indices = {m:matrix.columns.get_indexer(cols) for m,cols in specs.items()}
    data = matrix.to_numpy()
    for path, loc in merged.groupby(KEY, sort=False).indices.items():
        if len(loc) < 36:
            continue
        sample = data[loc]
        y = sample[:, matrix.columns.get_loc('profit')]
        t = sample[:, matrix.columns.get_loc('t')].astype(int)
        if np.ptp(y) < 1e-10:
            continue
        for name, cols in indices.items():
            alpha, test, adj = hac_fit(y, sample[:, cols], t)
            rows.append((*path, len(y), name, alpha, test, adj))
            if name in ('market', 'bounded', 'statistical', 'market+bounded'):
                design = np.column_stack([np.ones(len(y)), sample[:, cols]])
                for year in range(5):
                    keep = t//12 != year
                    intercept = np.linalg.lstsq(design[keep], y[keep], rcond=None)[0][0]
                    omissions.append((2021+year, name, abs(intercept)))
    pd.DataFrame(omissions, columns=['excluded_year','model','abs_alpha']).groupby(
        ['excluded_year','model']).abs_alpha.mean().unstack().to_csv(TABLES / 'pricing-omit-year.csv')
    result = pd.DataFrame(rows, columns=KEY+['months','model','alpha','t','adj_r2'])
    parameters = result.model.map({name: len(cols)+1 for name, cols in specs.items()})
    result['p'] = 2*stats.t.sf(result.t.abs(), result.months-parameters)
    result['absolute'] = result.alpha.abs()
    result.to_csv(CACHE / 'path-alphas.csv', index=False)
    summaries = []
    for cutoff in [36,48]:
        sub = result[result.months.ge(cutoff)]
        for label in ['pooled','Peak','Off-peak']:
            selected = sub if label == 'pooled' else sub[sub.Class.eq(label)]
            for model, group in selected.groupby('model'):
                if group.p.isna().any():
                    raise ValueError('Undefined alpha test')
                q = stats.false_discovery_control(group.p)
                summaries.append(dict(min_months=cutoff, peak_class=label, model=model, paths=len(group),
                                      mean_abs_alpha=group.absolute.mean(), median_abs_alpha=group.absolute.median(),
                                      rms_alpha=np.sqrt(np.mean(group.alpha**2)), mean_adj_r2=group.adj_r2.mean(),
                                      sig_10=group.p.le(.10).mean(), sig_05=group.p.le(.05).mean(),
                                      bh_10=int((q<=.10).sum())))
    summary = pd.DataFrame(summaries)
    summary.to_csv(TABLES / 'pricing-alphas.csv', index=False)
    print(summary.query("min_months==36 and peak_class=='pooled'").to_string(index=False))


def infer(frame, keys, column):
    rows = []
    for key, group in frame.groupby(keys):
        y = group[column].to_numpy()
        t = pd.Index(MONTHS).get_indexer(group.month)
        mean, stat, _ = hac_fit(y, np.empty((len(y),0)), t)
        rows.append((*key, len(y), mean, stat, 2*stats.t.sf(abs(stat), len(y)-1)))
    return pd.DataFrame(rows, columns=keys+['months','mean','hac_t','p'])


def premium_tests():
    factors = pd.read_pickle(CACHE / 'factors.pkl')
    columns = [m+str(i) for m in MODELS for i in range(1,RANK+1)] + ['market']
    series = factors.groupby(['month','Class'])[columns].mean().reset_index()
    series.to_csv(TABLES / 'pricing-factors.csv', index=False)
    premia = infer(series.melt(id_vars=['month','Class']), ['Class','variable'], 'value')
    premia['bh_q'] = stats.false_discovery_control(premia.p)
    premia.to_csv(TABLES / 'pricing-premia.csv', index=False)
    sorts = pd.read_pickle(CACHE / 'sorts.pkl')
    monthly = (sorts[['high','low','spread']].multiply(sorts.n,axis=0)
               .groupby([sorts.month,sorts.Class,sorts.model]).sum()
               .div(sorts.groupby(['month','Class','model']).n.sum(),axis=0).reset_index())
    pooled = monthly.groupby(['month','model'],as_index=False)[['high','low','spread']].mean()
    pooled['Class'] = 'pooled'
    monthly = pd.concat([monthly,pooled], ignore_index=True)
    monthly.to_csv(TABLES / 'pricing-sorts.csv', index=False)
    pivot = monthly.pivot(index=['month','Class'], columns='model', values='spread')
    pivot['bounded-statistical'] = pivot.bounded - pivot.statistical
    tests = infer(pivot.reset_index().melt(id_vars=['month','Class'], var_name='variable'), ['Class','variable'], 'value')
    tests.to_csv(TABLES / 'pricing-spreads.csv', index=False)
    print(tests.to_string(index=False))


if __name__ == '__main__':
    prepare()
    factor_panel()
    premium_tests()
    alpha_tests()
