"""Check whether downside spreads survive controls for mean exposure and volatility."""
import numpy as np
import pandas as pd
from miso_ftr.network.rank import OUT
from miso_ftr.data.panel import TABLES
from miso_ftr.pricing.factors import MONTHS, infer


def matched(group):
    # Form deciles of the mean, then volatility quintiles within each mean decile.
    mean = pd.qcut(group['mean'].rank(method='first'), 10, labels=False)
    vol = group.volatility.groupby(mean).rank(method='first', pct=True)
    bins = mean*5 + np.ceil(vol*5)
    results = {}
    for field in ['downside','concentration','instability']:
        scores = group[field].groupby(bins)
        rank = scores.rank(method='first')
        size = scores.transform('size')
        low = rank <= size//5
        high = rank > size-size//5
        results[field] = group.profit[high].mean()-group.profit[low].mean()
    return results


def main():
    rows = []
    for month in MONTHS:
        paths = pd.read_pickle(OUT / f'{month}-paths.pkl')
        for label,group in paths.groupby('Class'):
            rows.append(dict(month=month,Class=label,**matched(group)))
    monthly = pd.DataFrame(rows).groupby('month').mean(numeric_only=True)
    original = pd.read_csv(TABLES / 'grid-sort-months.csv').groupby('month').mean(numeric_only=True)
    monthly = monthly.add_prefix('matched_')
    for field in ['mean','volatility','downside']:
        monthly[field+'_minus_compressed'] = original[field]-original['svd_'+field]
    monthly['unconditional_downside'] = original.downside
    tests = []
    for sample,window in [('pooled',monthly),('evaluation',monthly.iloc[36:])]:
        data = window.reset_index().melt(id_vars=['month'])
        data['sample'] = sample
        tests.append(infer(data,['sample','variable'],'value'))
    result = pd.concat(tests)
    result.to_csv(TABLES / 'grid-sensitivity.csv',index=False)
    print(result.to_string(index=False))


if __name__ == '__main__':
    main()
