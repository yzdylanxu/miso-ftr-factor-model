"""Holdout-locked access to the monthly panel for agent experiments.

Every agent experiment reads model inputs through this module. Delivery months in the
holdout (2025) raise HoldoutLocked unless the environment variable named in
config.json (FINAL_HOLDOUT) is set to 1. Only the parent agent sets it, once.

Data map (all hourly series use fixed-EST hour-starting timestamps):
  load_month(m)    -> mcc (hours x nodes, $/MWh MCC, NaN = node missing that hour),
                      mu (sparse hours x constraints, signed DA shadow price $/MWh),
                      ids (constraint IDs for mu columns)
  load_awards(m)   -> prompt-month BUY/PTP/OBL awards with target_per_mw, ClearingPrice,
                      profit_per_mwh = (target_per_mw - ClearingPrice)/hours, Class, Source, Sink, MW
  load_nodal(m)    -> per-node leg profit ($/MWh) by class; sink minus source = path profit
  window_exposures(m) -> ridge effective shift factors B (constraints x nodes), relative to
                      INDIANA.HUB, fitted on the 12 months ending two months before m.
"""
import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.linalg import cho_factor, cho_solve

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from miso_ftr.data.panel import WORK, report  # noqa: E402
from run_analysis import peak_mask  # noqa: E402,F401

CONFIG = json.loads((ROOT / 'agents/config.json').read_text())
OUT = ROOT / CONFIG['output_root']
REFERENCE = CONFIG['reference_node']
LAMBDA = CONFIG['ridge_lambda']
TRAIN = pd.period_range(*CONFIG['train_months'], freq='M')
HOLDOUT = pd.period_range(*CONFIG['holdout_months'], freq='M')
FIRST_DATA = pd.Period('2020-01', freq='M')


class HoldoutLocked(PermissionError):
    pass


def unlocked():
    return os.environ.get(CONFIG['holdout_flag']) == '1'


def check(month):
    month = pd.Period(month, freq='M')
    if month >= HOLDOUT[0] and not unlocked():
        raise HoldoutLocked(f'{month} is in the locked 2025 holdout')
    return month


def delivery_months():
    """Delivery months the caller may use: 2021-2024, plus 2025 only when unlocked."""
    return TRAIN.append(HOLDOUT) if unlocked() else TRAIN


@lru_cache(maxsize=16)
def load_month(month):
    month = check(month)
    prices = pd.read_pickle(WORK / f'{month}-mcc.pkl')
    mu = sparse.load_npz(WORK / f'{month}-mu.npz').tocsr()
    ids = np.load(WORK / f'{month}-ids.npy')
    if len(prices) != mu.shape[0] or mu.shape[1] != len(ids):
        raise ValueError(f'Inconsistent monthly dimensions: {month}')
    return prices, mu, ids


def load_awards(month):
    return pd.read_pickle(WORK / f'{check(month)}-awards.pkl')


def load_nodal(month):
    return pd.read_pickle(WORK / f'{check(month)}-nodal.pkl')


def align(matrix, labels, target):
    """Reindex the columns of a sparse constraint-price matrix to the ID list `target`."""
    columns = target.get_indexer(labels)
    coo = matrix.tocoo()
    keep = columns[coo.col] >= 0
    return sparse.csr_matrix((coo.data[keep], (coo.row[keep], columns[coo.col[keep]])),
                             shape=(matrix.shape[0], len(target)))


def window(month):
    """Training months for delivery month m: up to 12 months ending at m-2 (one-month buffer)."""
    month = check(month)
    start = max(FIRST_DATA, month - 13)
    return pd.period_range(start, month - 2, freq='M')


def window_exposures(month, alpha=LAMBDA):
    """Ridge effective shift factors for delivery month m, cached under work/agents/exposures.

    Returns dict(B=(constraints x nodes) array, ids=Index, nodes=Index). Node prices are
    hub-relative; only nodes priced in every window hour are kept (same as rolling_factors.py).
    """
    month = check(month)
    cache = OUT / 'exposures' / f'{month}-a{alpha:g}.npz'
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        return dict(B=z['B'], ids=pd.Index(z['ids']), nodes=pd.Index(z['nodes']))
    chunks = [load_month(m) for m in window(month)]
    ids = pd.Index(np.unique(np.concatenate([labels for _, _, labels in chunks])))
    x = sparse.vstack([align(mu, labels, ids) for _, mu, labels in chunks], format='csr')
    nodes = chunks[0][0].columns
    for prices, _, _ in chunks:
        nodes = nodes.intersection(prices.columns[prices.notna().all()])
    y = np.vstack([prices[nodes].to_numpy() for prices, _, _ in chunks])
    y -= y[:, [nodes.get_loc(REFERENCE)]]
    gram = (x.T @ x).toarray()
    gram.flat[::len(gram) + 1] += alpha
    B = cho_solve(cho_factor(gram, check_finite=False), x.T @ y, check_finite=False)
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(f'.{os.getpid()}.tmp.npz')
    np.savez_compressed(tmp, B=B, ids=ids.to_numpy(dtype=str), nodes=nodes.to_numpy(dtype=str))
    tmp.replace(cache)
    return dict(B=B, ids=ids, nodes=nodes)


def path_exposure(expo, source, sink):
    """Effective shift factor of a source->sink path to each constraint: B[:, sink] - B[:, source]."""
    nodes = expo['nodes']
    if source not in nodes or sink not in nodes:
        return None
    return expo['B'][:, nodes.get_loc(sink)] - expo['B'][:, nodes.get_loc(source)]


def constraint_prices(month, ids, mask=None):
    """Sum of signed DA shadow prices per constraint over the month's hours (optionally a mask)."""
    _, mu, labels = load_month(month)
    m = align(mu, labels, pd.Index(ids))
    if mask is not None:
        m = m[np.asarray(mask)]
    return np.asarray(m.sum(axis=0)).ravel()


def constraint_names():
    """Most frequent name/branch/contingency per Constraint_ID, from pre-holdout records only."""
    cache = OUT / ('constraint_names_all.csv' if unlocked() else 'constraint_names.csv')
    if cache.exists():
        return pd.read_csv(cache, dtype=str).set_index('Constraint_ID')
    frames = []
    years = range(2020, 2026 if unlocked() else 2025)
    for year in years:
        raw = pd.read_csv(report(f'bc-{year}'), skiprows=2, dtype=str)
        raw = raw[pd.to_datetime(raw['Market Date'], format='%m/%d/%Y', errors='coerce').notna()]
        frames.append(raw[['Constraint_ID', 'Constraint Name', raw.columns[3], 'Contingency Description']]
                      .rename(columns={raw.columns[3]: 'Branch'}))
    data = pd.concat(frames).dropna(subset=['Constraint_ID'])
    names = (data.groupby(['Constraint_ID', 'Constraint Name', 'Branch', 'Contingency Description'],
                          dropna=False).size().rename('hours').reset_index()
             .sort_values('hours', ascending=False).drop_duplicates('Constraint_ID'))
    cache.parent.mkdir(parents=True, exist_ok=True)
    names.to_csv(cache, index=False)
    return names.set_index('Constraint_ID')


def research_table(name):
    """Read a committed research/ CSV with holdout rows removed (month column >= 2025-01)."""
    table = pd.read_csv(ROOT / 'research' / name)
    if 'month' in table.columns and not unlocked():
        table = table[pd.PeriodIndex(table['month'].astype(str), freq='M') < HOLDOUT[0]]
    return table


def _archive_files(archive, out):
    import io
    from zipfile import ZipFile
    for name in archive.namelist():
        if name.endswith('.zip'):
            with ZipFile(io.BytesIO(archive.read(name))) as inner:
                _archive_files(inner, out)
        elif name.endswith('.csv'):
            out[Path(name).name] = archive.read(name)
    return out


@lru_cache(maxsize=8)
def load_auction(month):
    """Prompt-month product of the monthly auction for delivery month m (holdout-locked).

    Returns dict(product, nodal, constraints):
      nodal: Series of auction nodal shadow prices phi indexed by (SourceSink, Class), $/MW for
             the whole month; path price P = phi_source - phi_sink (verified in build_panel).
      constraints: auction BindingConstraint rows (DeviceName, DeviceType, ControlArea, Direction,
             Limit, Flow, Contingency, Class, MarginalCost, ...) as published, unmodified.
    """
    import io
    from zipfile import ZipFile
    month = check(month)
    with ZipFile(report(f'ftr-{month}')) as archive:
        files = _archive_files(archive, {})
    for name, raw in files.items():
        if not name.startswith('MarketResults_'):
            continue
        awards = pd.read_csv(io.BytesIO(raw), usecols=['StartDate', 'EndDate'])
        starts = pd.to_datetime(awards.StartDate, format='%m/%d/%Y')
        ends = pd.to_datetime(awards.EndDate, format='%m/%d/%Y')
        if (starts.eq(month.start_time) & ends.eq(month.end_time.normalize())).any():
            product = name.removeprefix('MarketResults_')
            nodal = pd.read_csv(io.BytesIO(files['SourceSinkShadowPrices_' + product])) \
                .set_index(['SourceSink', 'Class']).ShadowPrice
            constraints = pd.read_csv(io.BytesIO(files['BindingConstraint_' + product]))
            return dict(product=product, nodal=nodal, constraints=constraints)
    raise ValueError(f'No prompt product for {month}')
