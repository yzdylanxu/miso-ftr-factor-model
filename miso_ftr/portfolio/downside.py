"""Check whether the downside sort needs the grid model, and whether auction price explains it.

Two questions about the miso_ftr.network.characteristics downside result:
1. Observed baseline: is downside computed from fitted congestion (exposures x past shadow
   prices) better than downside computed directly from each path's observed historical
   congestion (sink MCC minus source MCC) over the same trailing window and class hours?
2. Price control: does the downside spread survive within clearing-price bins, within
   counterflow (price < 0) and prevailing-flow (price > 0) paths, and with MW weights?

Inputs: work/grid/{month}-paths.pkl (miso_ftr.network.characteristics), work/monthly/{month}-awards.pkl
and work/monthly/{month}-mcc.pkl (miso_ftr.data.panel). Outputs go to work/riskcheck/ and research/.
Run after miso_ftr.network.characteristics:  python -m miso_ftr.portfolio.downside
"""
import numpy as np
import pandas as pd

from miso_ftr.data.panel import ROOT, TABLES, WORK
from miso_ftr.pricing.factors import MONTHS, KEY, infer
from run_analysis import peak_mask

GRID = ROOT / 'work/grid'
OUT = ROOT / 'work/riskcheck'
TAIL = 0.05
_MCC = {}


def mcc(month):
    if month not in _MCC:
        _MCC[month] = pd.read_pickle(WORK / f'{month}-mcc.pkl')
    return _MCC[month]


def window(month):
    """Trailing estimation window used by rolling_factors.training_data."""
    period = pd.Period(month)
    return pd.period_range(max(pd.Period('2020-01'), period - 13), period - 2, freq='M')


def observed_risks(month, paths):
    """Mean, volatility and 5% downside of observed hourly path congestion in the window."""
    nodes = pd.Index(pd.unique(pd.concat([paths.Source, paths.Sink])))
    prices = pd.concat([mcc(m).reindex(columns=nodes) for m in window(month)])
    peak = peak_mask(prices.index)
    out = pd.DataFrame(index=paths.index, columns=['obs_mean', 'obs_volatility', 'obs_downside'], dtype=float)
    for label, group in paths.groupby('Class'):
        hourly = prices.loc[peak if label == 'Peak' else ~peak].to_numpy(dtype='float64').T
        index = {n: i for i, n in enumerate(nodes)}
        s = group.Source.map(index).to_numpy()
        d = group.Sink.map(index).to_numpy()
        for offset in range(0, len(group), 1024):
            gap = hourly[d[offset:offset+1024]] - hourly[s[offset:offset+1024]]
            if not np.isfinite(gap).all():
                raise ValueError(f'Missing observed MCC for {month} {label}')
            count = int(np.ceil(TAIL * gap.shape[1]))
            mean, vol = gap.mean(axis=1), gap.std(axis=1)
            gap.partition(count - 1, axis=1)
            rows = group.index[offset:offset+1024]
            out.loc[rows] = np.column_stack([mean, vol, -gap[:, :count].mean(axis=1)])
    return out


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    for month in MONTHS:
        target = OUT / f'{month}.pkl'
        if target.exists():
            continue
        paths = pd.read_pickle(GRID / f'{month}-paths.pkl')
        awards = pd.read_pickle(WORK / f'{month}-awards.pkl')
        prices = awards.groupby(KEY).agg(price=('ClearingPrice', 'first'), hours=('hours', 'first'))
        paths = paths.join(prices, on=KEY, validate='many_to_one')
        if paths.price.isna().any():
            raise ValueError(f'Unmatched clearing price in {month}')
        paths['price_mwh'] = paths.price / paths.hours
        paths = paths.join(observed_risks(month, paths))
        paths.to_pickle(target)
        print(month, len(paths), flush=True)


def spread(profit, score, weight=None, q=5):
    """Top minus bottom quintile of profit when sorted on score."""
    n = len(score) // q
    if n < 1:
        return np.nan
    order = np.argsort(score, kind='stable')
    low, high = order[:n], order[-n:]
    if weight is None:
        return profit[high].mean() - profit[low].mean()
    return np.average(profit[high], weights=weight[high]) - np.average(profit[low], weights=weight[low])


def conditional(frame, field, control, bins=5):
    """Average within-bin top-minus-bottom spread on field, holding control in quintiles."""
    labels = pd.qcut(frame[control].rank(method='first'), bins, labels=False)
    values = [spread(g.profit.to_numpy(), g[field].to_numpy()) for _, g in frame.groupby(labels)]
    return np.nanmean(values)


def zscore(x):
    lo, hi = np.nanpercentile(x, [1, 99])
    x = np.clip(x, lo, hi)
    return (x - x.mean()) / x.std()


def fama_macbeth(frame, columns):
    x = np.column_stack([np.ones(len(frame))] + [zscore(frame[c].to_numpy()) for c in columns])
    y = np.clip(frame.profit.to_numpy(), *np.nanpercentile(frame.profit, [1, 99]))
    return dict(zip(columns, np.linalg.lstsq(x, y, rcond=None)[0][1:]))


SPECS = {
    'fm_fitted': ['downside', 'obs_mean', 'obs_volatility', 'price_mwh'],
    'fm_observed': ['obs_downside', 'obs_mean', 'obs_volatility', 'price_mwh'],
    'fm_both': ['downside', 'obs_downside', 'obs_mean', 'obs_volatility', 'price_mwh'],
}


def monthly_statistics():
    rows = []
    for month in MONTHS:
        paths = pd.read_pickle(OUT / f'{month}.pkl')
        for label, g in paths.groupby('Class'):
            p, w = g.profit.to_numpy(), g.mw.to_numpy()
            row = dict(month=month, Class=label, paths=len(g),
                       corr_fitted_observed=g.downside.corr(g.obs_downside, method='spearman'),
                       corr_downside_price=g.downside.corr(g.price_mwh, method='spearman'),
                       counterflow_share=(g.price < 0).mean())
            for field in ['downside', 'obs_downside', 'obs_mean', 'obs_volatility', 'price_mwh']:
                row[f'sort_{field}'] = spread(p, g[field].to_numpy())
            row['sort_downside_mw'] = spread(p, g.downside.to_numpy(), w)
            row['sort_obs_downside_mw'] = spread(p, g.obs_downside.to_numpy(), w)
            row['fitted_given_observed'] = conditional(g, 'downside', 'obs_downside')
            row['observed_given_fitted'] = conditional(g, 'obs_downside', 'downside')
            row['fitted_given_price'] = conditional(g, 'downside', 'price_mwh')
            row['observed_given_price'] = conditional(g, 'obs_downside', 'price_mwh')
            for name, subset in [('counterflow', g[g.price < 0]), ('prevailing', g[g.price > 0])]:
                row[f'fitted_{name}'] = spread(subset.profit.to_numpy(), subset.downside.to_numpy())
                row[f'observed_{name}'] = spread(subset.profit.to_numpy(), subset.obs_downside.to_numpy())
            for spec, columns in SPECS.items():
                row.update({f'{spec}:{c}': v for c, v in fama_macbeth(g, columns).items()})
            rows.append(row)
    monthly = pd.DataFrame(rows)
    monthly['fitted_minus_observed'] = monthly.sort_downside - monthly.sort_obs_downside
    monthly.to_csv(TABLES / 'risk-checks-monthly.csv', index=False)
    return monthly


def tests(monthly):
    stats = monthly.drop(columns=['Class', 'paths']).groupby('month').mean()
    keep = [c for c in stats.columns if not c.startswith(('corr_', 'counterflow_'))]
    results = []
    for sample, frame in [('pooled', stats), ('2024-2025', stats.iloc[36:])]:
        long = frame[keep].reset_index().melt(id_vars='month')
        long['sample'] = sample
        results.append(infer(long, ['sample', 'variable'], 'value'))
    table = pd.concat(results, ignore_index=True)
    descriptive = stats[['corr_fitted_observed', 'corr_downside_price', 'counterflow_share']].mean()
    for name, value in descriptive.items():
        table.loc[len(table)] = dict(sample='pooled', variable=name, months=len(stats), mean=value)
    table.to_csv(TABLES / 'risk-checks.csv', index=False)
    print(table.to_string(index=False))


if __name__ == '__main__':
    build()
    tests(monthly_statistics())
