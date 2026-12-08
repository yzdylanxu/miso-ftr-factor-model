"""Rolling retrospective congestion fit and class-specific factor payoffs."""
import argparse
from functools import lru_cache
import hashlib
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.linalg import cho_factor, cho_solve, orthogonal_procrustes
from sklearn.utils.extmath import randomized_svd

from miso_ftr.data.panel import WORK, TABLES

REFERENCE = 'INDIANA.HUB'
ALPHA = 10000.0
RANK = 20
MODELS = ('ridge', 'bounded', 'statistical')
OUT = WORK.parent / 'rolling'


@lru_cache(maxsize=14)
def load_month(month):
    prices = pd.read_pickle(WORK / f'{month}-mcc.pkl')
    mu = sparse.load_npz(WORK / f'{month}-mu.npz')
    ids = np.load(WORK / f'{month}-ids.npy')
    if len(prices) != mu.shape[0] or mu.shape[1] != len(ids):
        raise ValueError(f'Inconsistent monthly dimensions: {month}')
    return prices, mu, ids


def align(matrix, labels, target):
    columns = target.get_indexer(labels)
    coo = matrix.tocoo()
    keep = columns[coo.col] >= 0
    return sparse.csr_matrix((coo.data[keep], (coo.row[keep], columns[coo.col[keep]])),
                             shape=(matrix.shape[0], len(target)))


def fit_exposures(x, y, alpha=ALPHA, bound=1.0, prior=None, gamma=0.0):
    """Solve independent box QPs by active sets using a common inverse Hessian."""
    gram = (x.T @ x).toarray()
    gram.flat[::len(gram)+1] += alpha
    rhs = x.T @ y
    if gamma:
        # Each group of nodes has the same set of eligible prior rows.
        eligible = np.isfinite(prior[:, 0])
        if not np.array_equal(np.isfinite(prior), np.broadcast_to(eligible[:, None], rhs.shape)):
            raise ValueError('Group nodes with identical prior coverage')
        idx = np.flatnonzero(eligible)
        gram[idx, idx] += gamma
        rhs[eligible] += gamma * prior[eligible]
    factor = cho_factor(gram, check_finite=False)
    ridge = cho_solve(factor, rhs, check_finite=False)
    constrained = ridge.copy()
    changed = np.flatnonzero((np.abs(ridge) > bound).any(axis=0))
    if not len(changed):
        return ridge, constrained, 0.0
    inverse = cho_solve(factor, np.eye(len(gram)), check_finite=False)
    for j in changed:
        free = ridge[:, j]
        active = np.flatnonzero(np.abs(free) > bound)
        signs = np.sign(free[active])
        for _ in range(2 * len(gram)):
            # For fixed active faces the optimum is a low-rank correction to ridge.
            multipliers = np.linalg.solve(inverse[np.ix_(active, active)], free[active] - bound * signs)
            wrong = multipliers * signs < -1e-8
            if wrong.any():
                active, signs = active[~wrong], signs[~wrong]
                continue
            solution = free - inverse[:, active] @ multipliers
            solution[active] = bound * signs
            new = np.flatnonzero(np.abs(solution) > bound + 1e-10)
            if not len(new):
                constrained[:, j] = solution
                break
            active = np.r_[active, new]
            signs = np.r_[signs, np.sign(solution[new])]
        else:
            raise RuntimeError(f'Active set failed to converge on node {j}')
    values = constrained[:, changed]
    gradient = gram @ values - rhs[:, changed]
    projected = values - np.clip(values - gradient, -bound, bound)
    error = np.max(np.abs(projected))
    if error > 1e-5:
        raise RuntimeError(f'QP projected gradient residual {error}')
    return ridge, constrained, error


def basis(data, nodes, anchor=None):
    vectors = randomized_svd(data, n_components=RANK, n_iter=5, random_state=42)[2].T
    frame = pd.DataFrame(vectors, index=nodes)
    if anchor is None:
        return frame, 1.0
    common = nodes.intersection(anchor.index)
    a = frame.loc[common].to_numpy()
    b = anchor.loc[common].to_numpy()
    rotation, overlap = orthogonal_procrustes(a, b)
    return pd.DataFrame(vectors @ rotation, index=nodes), overlap / RANK


def score(month, bases, diagnostic):
    profits = pd.read_pickle(WORK / f'{month}-nodal.pkl')
    rows = []
    for label in ['Peak', 'Off-peak']:
        target = profits[label].reindex(bases['ridge'].index).dropna()
        held = np.array([int(hashlib.sha256(node.encode()).hexdigest(), 16) % 5 == 0
                         for node in target.index])
        values = target.to_numpy()
        for model, vectors in bases.items():
            design = np.column_stack([np.ones(len(target)), vectors.loc[target.index]])
            slopes, _, rank, _ = np.linalg.lstsq(design, values, rcond=None)
            training, _, split_rank, _ = np.linalg.lstsq(design[~held], values[~held], rcond=None)
            if min(rank, split_rank) < RANK + 1:
                raise ValueError(f'Rank deficient projection {month} {label} {model}')
            residual = values[held] - design[held] @ training
            rows.append(dict(month=str(month), peak_class=label, model=model, nodes=len(target),
                             held_nodes=int(held.sum()), held_rmse=np.sqrt(np.mean(residual**2)),
                             intercept=slopes[0], **{f'F{k}': v for k,v in enumerate(slopes[1:], 1)}))
    pd.DataFrame(rows).to_csv(OUT / f'{month}-scores.csv', index=False)
    pd.DataFrame([diagnostic]).to_csv(OUT / f'{month}-fit.csv', index=False)


def training_data(month):
    # Omit the entire month immediately preceding delivery as an auction timing buffer.
    start = max(pd.Period('2020-01'), month - 13)
    training = pd.period_range(start, month - 2, freq='M')
    chunks = [load_month(m) for m in training]
    ids = pd.Index(np.unique(np.concatenate([labels for _, _, labels in chunks])))
    x = sparse.vstack([align(mu, labels, ids) for _, mu, labels in chunks], format='csr')
    nodes = chunks[0][0].columns
    for prices, _, _ in chunks:
        nodes = nodes.intersection(prices.columns[prices.notna().all()])
    y = np.vstack([prices[nodes].to_numpy() for prices, _, _ in chunks])
    y -= y[:, [nodes.get_loc(REFERENCE)]]
    return training, nodes, ids, x, y


def run_month(month):
    training, nodes, ids, x, y = training_data(month)
    ridge, bounded, residual = fit_exposures(x, y)
    current, mu, labels = load_month(month)
    test = align(mu, labels, ids)
    good = current.reindex(columns=nodes).notna().all().to_numpy()
    observed = current[nodes[good]].sub(current[REFERENCE], axis=0).to_numpy()
    if not np.isfinite(observed).all():
        raise ValueError(f'Missing reference price in {month}')
    diagnostic = dict(month=str(month), first_train=str(training[0]), last_train=str(training[-1]),
                      nodes=len(nodes), ids=len(ids), held_observations=observed.size,
                      ridge_outside=int((np.abs(ridge)>1).sum()), bound_active=int((np.abs(bounded)==1).sum()),
                      affected_nodes=int((np.abs(ridge)>1).any(axis=0).sum()), kkt_residual=residual,
                      mean_rmse=np.sqrt(np.mean((observed - y[:, good].mean(axis=0))**2)))
    bases = {}
    for model, coefficients in [('ridge', ridge), ('bounded', bounded), ('statistical', None)]:
        if coefficients is not None:
            error = observed - test @ coefficients[:, good]
            diagnostic[model + '_rmse'] = np.sqrt(np.mean(error**2))
        anchor = None if str(month) == '2021-01' else pd.read_pickle(OUT / f'2021-01-{model}.pkl')
        vectors, overlap = basis(y if coefficients is None else x @ coefficients, nodes, anchor)
        diagnostic[model + '_overlap'] = overlap
        vectors.to_pickle(OUT / f'{month}-{model}.pkl')
        bases[model] = vectors
    score(month, bases, diagnostic)
    print(month, diagnostic['affected_nodes'], diagnostic['ridge_rmse'], diagnostic['bounded_rmse'], flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', default='2021-01')
    parser.add_argument('--end', default='2025-12')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    for month in pd.period_range(args.start, args.end, freq='M'):
        run_month(month)
    for kind in ['fit', 'scores']:
        files = [OUT / f'{m}-{kind}.csv' for m in pd.period_range('2021-01','2025-12',freq='M')]
        if all(p.exists() for p in files):
            pd.concat(pd.read_csv(p) for p in files).to_csv(TABLES / f'rolling-{kind}.csv', index=False)


if __name__ == '__main__':
    main()
