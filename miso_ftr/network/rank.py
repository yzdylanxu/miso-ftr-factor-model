"""Produce rolling full exposures, independently ranked bases, and stability diagnostics."""
import numpy as np
import pandas as pd
from sklearn.utils.extmath import randomized_svd

from miso_ftr.data.panel import ROOT, TABLES, report
from miso_ftr.pricing.factors import MONTHS
from miso_ftr.network.rolling import ALPHA, REFERENCE, align, load_month, training_data, fit_exposures

OUT = ROOT / 'work/grid'
RANKS = (1, 2, 3, 5, 8, 10)
GAMMA = ALPHA


def metadata():
    fields = ['Constraint Name', 'Branch Name ( Branch Type / From CA / To CA )', 'Contingency Description']
    history = {}
    for year in range(2020, 2026):
        raw = pd.read_csv(report(f'bc-{year}'), skiprows=2, dtype=str)
        raw['month'] = pd.to_datetime(raw['Market Date'], format='%m/%d/%Y', errors='coerce').dt.to_period('M')
        for month, rows in raw.dropna(subset=['Constraint_ID']).groupby('month'):
            history[month] = rows[['Constraint_ID', *fields]].fillna('').drop_duplicates()
    return history


def identities(history, dates):
    rows = pd.concat([history[m] for m in dates]).drop_duplicates()
    unique = rows.drop_duplicates('Constraint_ID', keep=False).set_index('Constraint_ID')
    return unique.agg(tuple, axis=1)


def prior_for(previous, signatures, ids, nodes):
    old, old_signatures = previous[:2]
    shared = signatures.index.intersection(old_signatures.index)
    same = shared[signatures.loc[shared].eq(old_signatures.loc[shared])]
    return old.reindex(index=same, columns=nodes).reindex(ids).to_numpy()


def fit_month(month, history, previous):
    dates, nodes, ids, x, y = training_data(month)
    signatures = identities(history, dates)
    _, base, residual = fit_exposures(x, y)
    stable = base.copy()
    prior = np.full_like(base, np.nan)
    if previous is not None:
        prior = prior_for(previous, signatures, ids, nodes)
        shared = np.isfinite(prior).any(axis=0)
        if shared.any():
            _, stable[:, shared], err = fit_exposures(x, y[:, shared], prior=prior[:, shared], gamma=GAMMA)
            residual = max(residual, err)
    if np.any(stable[:, nodes.get_loc(REFERENCE)]):
        raise ValueError('Nonzero reference')
    prices, mu, labels = load_month(month)
    test = align(mu, labels, ids)
    actual = prices.reindex(columns=nodes).sub(prices[REFERENCE], axis=0)
    good = actual.notna().all().to_numpy()
    observed = actual.to_numpy()[:, good]
    row = dict(month=str(month), observations=observed.size, kkt=residual,
               prior_cells=np.isfinite(prior).sum(), eligible_ids=len(signatures))
    archive = dict(nodes=nodes.to_numpy(dtype=str), ids=ids.to_numpy(dtype=str), coefficients=base)
    for model, coefficients in [('physical',base), ('stable',stable), ('statistical',None)]:
        data = y if coefficients is None else x @ coefficients
        vectors = randomized_svd(data, n_components=20, n_iter=5, random_state=42)[2].T
        archive[model] = vectors
        if coefficients is None:
            continue
        fitted = test @ coefficients
        row[model] = np.mean((observed-fitted[:, good])**2)
        if previous is not None:
            last = previous[0] if model == 'stable' else previous[2]
            aligned = last.reindex(index=ids, columns=nodes).to_numpy()
            row[model+'_change'] = np.nansum(np.where(np.isfinite(prior), (coefficients-aligned)**2, 0))
        for rank in RANKS:
            v = vectors[:, :rank]
            projected = (fitted @ v) @ v[good].T
            row[f'{model}_{rank}'] = np.mean((observed-projected)**2)
    np.savez(OUT / f'{month}.npz', **archive)
    return row, (pd.DataFrame(stable,index=ids,columns=nodes), signatures,
                 pd.DataFrame(base,index=ids,columns=nodes))


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    history = metadata()
    previous = None
    rows = []
    for month in MONTHS:
        row, previous = fit_month(pd.Period(month), history, previous)
        rows.append(row)
        pd.DataFrame(rows).to_csv(OUT / 'fit.csv', index=False)
        print(month, row['prior_cells'], row['physical'], row['stable'], flush=True)
    pd.DataFrame(rows).to_csv(TABLES / 'grid-fit.csv', index=False)


if __name__ == '__main__':
    main()
