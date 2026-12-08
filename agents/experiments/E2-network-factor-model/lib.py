"""Helpers for E2 (fundamental network factor model of MISO FTR profits; frozen spec: spec.md).

One unit of work is a (delivery month m, class c) "case". For each path i (source s, sink d) the loadings are

    x_ig = sum_{k in group g} e_ik * lamH_k / H_m          [$/MWh of historical expected congestion income]

    e_ik   path exposure to DA constraint k: B[row(k), sink] - B[row(k), source]   (window ridge B, DA sign)
    lamH_k window mean payment of k per class hour (sum of mu over the window / window class hours) times H_m
    g      LISTED (family on the previous month's published auction list), OMIT-RECENT (not listed, bound in
           m-4..m-2), OMIT-OLD (not listed, in the window but not binding in m-4..m-2)

Model inputs come through agents/data_access.py (holdout-locked). The name book, device keys, branch families,
auction listing and calendar helpers are copied from E1's lib.py (never imported from it).
"""
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse, stats as sps

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from agents import data_access as da  # noqa: E402
from miso_ftr.pricing import factors as pricing  # noqa: E402  (shared pricing module: fold(), PAIRS, hac_fit(), MONTHS calendar)

CLASSES = ('Peak', 'Off-peak')
GROUP_NAMES = ('LISTED', 'OMIT-RECENT', 'OMIT-OLD')
HUB = da.REFERENCE
RECENT_LAGS = (4, 2)       # "recent" = delivery months m-4 ... m-2
WINDOW_FIRST_LAG = 13      # "old" = m-13 ... m-5 (the window is m-13 ... m-2, clipped at 2020-01)


# ----------------------------------------------------------------------------------------------------------------
# Constraint names, branch families, auction device keys
# ----------------------------------------------------------------------------------------------------------------
norm = lambda s: re.sub(r'[^A-Z0-9]', '', str(s).upper())


def _strip_paren(b):
    return re.sub(r'\s*\([^)]*\)\s*', ' ', b).strip()


def _branch_family(branch, name):
    """P1 rev1 key A: the Branch field, else the Constraint Name before ' FLO ' (' BASE' stripped)."""
    if isinstance(branch, str) and branch.strip():
        return 'B:' + branch.strip()
    return 'N:' + str(name).split(' FLO ')[0].removesuffix(' BASE').strip()


def _device_keys(branch, name):
    """matcher/common.py: the set of normalised device keys under which a DA constraint can be matched."""
    branch = branch if isinstance(branch, str) else ''
    name = name if isinstance(name, str) else ''
    keys = set()
    if branch:
        for part in branch.split(';'):
            tokens = _strip_paren(part).split()
            if len(tokens) < 2:
                continue
            keys.add(norm(''.join(tokens[1:])))
            keys.add(norm(tokens[0]) + norm(tokens[1]))
            keys.add(norm(tokens[0]) + norm(tokens[-1]))
    else:
        stem = re.sub(r'\s+BASE$', '', name.split(' FLO ')[0].strip())
        tokens = stem.split()
        if len(tokens) >= 2:
            keys.add(norm(''.join(tokens[1:])))
            keys.add(norm(''.join(tokens[1:-1])))
            keys.add(norm(tokens[0]) + norm(tokens[1]))
    keys.add(norm(name))
    keys.discard('')
    return keys


class Names:
    """Branch family of every DA constraint ID known at a date, and the device-key -> DA IDs lookup used to match
    auction rows. Built from a name table (index Constraint_ID; columns 'Constraint Name', 'Branch')."""

    def __init__(self, table):
        t = table.reset_index()
        t['Constraint_ID'] = t.Constraint_ID.astype(str)
        self.family = {cid: _branch_family(b, n) for cid, b, n in
                       zip(t.Constraint_ID, t.Branch, t['Constraint Name'])}
        self.name = dict(zip(t.Constraint_ID, t['Constraint Name'].astype(str)))
        self.key2ids = {}
        for cid, b, n in zip(t.Constraint_ID, t.Branch, t['Constraint Name']):
            for key in _device_keys(b, n):
                self.key2ids.setdefault(key, set()).add(cid)

    def fam(self, cid):
        """Family of an ID; IDs with no name record known at this date are their own family ('ID:<id>')."""
        return self.family.get(cid) or 'ID:' + cid

    def modal_family(self, ids):
        """Most frequent family among matched IDs (ties: alphabetically first, like pandas .mode())."""
        counts = Counter(self.fam(i) for i in ids)
        top = max(counts.values())
        return min(f for f, c in counts.items() if c == top)


class NameBook:
    """Point-in-time constraint names. `asof(m)` uses only bc-report records dated on or before month m, so an ID
    that first appears in a later month has no name (family 'ID:<id>') and cannot be matched by device key, and the
    modal Constraint Name / Branch of an ID is taken over records up to m (24% of IDs change name or branch).

    Records come from the pre-holdout bc reports (2020-2024). With final=True (parent only, FINAL_HOLDOUT=1) the
    2025 records are added only for IDs unknown at 2024-12; every ID known at 2024-12 keeps the frozen dev name
    table, whose sha256 (tables/frozen_name_table.sha256, written by the dev run) must match or the run stops.
    """

    def __init__(self, final=False, frozen_dir=None, hash_file=None):
        self.frozen_dir, self.hash_file = frozen_dir, hash_file
        recs = self._records(range(2020, 2025))
        self.final = final
        if final:
            if not da.unlocked():
                raise da.HoldoutLocked('NameBook(final=True) needs FINAL_HOLDOUT=1')
            self.check_frozen(recs)
            rec25 = self._records([2025])
            recs = pd.concat([recs, rec25[~rec25.cid.isin(set(recs.cid))]], ignore_index=True)
        self.recs = recs
        self._views = {}

    @staticmethod
    def _records(years):
        frames = []
        for year in years:
            raw = pd.read_csv(da.report(f'bc-{year}'), skiprows=2, dtype=str)
            day = pd.to_datetime(raw['Market Date'], format='%m/%d/%Y', errors='coerce')
            raw = raw[day.notna()].assign(mo=day[day.notna()].dt.to_period('M').astype(str))
            frames.append(raw[['Constraint_ID', 'Constraint Name', raw.columns[3], 'Contingency Description', 'mo']]
                          .rename(columns={'Constraint_ID': 'cid', 'Constraint Name': 'name', raw.columns[3]: 'branch',
                                           'Contingency Description': 'cont'}))
        data = pd.concat(frames).dropna(subset=['cid'])
        return (data.groupby(['cid', 'name', 'branch', 'cont', 'mo'], dropna=False).size().rename('hours')
                .reset_index())

    @staticmethod
    def _modal(recs):
        t = (recs.groupby(['cid', 'name', 'branch', 'cont'], dropna=False).hours.sum().reset_index()
             .sort_values(['hours', 'name', 'branch'], ascending=[False, True, True], na_position='last')
             .drop_duplicates('cid').sort_values('cid'))
        return t.rename(columns={'cid': 'Constraint_ID', 'name': 'Constraint Name', 'branch': 'Branch',
                                 'cont': 'Contingency Description'}).set_index('Constraint_ID')

    def asof(self, month):
        key = str(pd.Period(month, freq='M'))
        if key not in self._views:
            self._views[key] = Names(self._modal(self.recs[self.recs.mo <= key]))
        return self._views[key]

    # frozen dev name table (the as-of-2024-12 table), checked before any 2025 record is used
    def dev_table_bytes(self, recs):
        return self._modal(recs[recs.mo <= '2024-12']).to_csv().encode()

    def freeze_dev(self):
        """Dev run: write the frozen table and its sha256."""
        import hashlib
        raw = self.dev_table_bytes(self.recs)
        self.frozen_dir.mkdir(parents=True, exist_ok=True)
        (self.frozen_dir / 'names_frozen_dev.csv').write_bytes(raw)
        self.hash_file.write_text(hashlib.sha256(raw).hexdigest() + '\n')
        return hashlib.sha256(raw).hexdigest()

    def check_frozen(self, recs):
        import hashlib
        if not self.hash_file.exists():
            raise FileNotFoundError(f'{self.hash_file} missing: run the dev run first (it freezes the name table)')
        got = hashlib.sha256(self.dev_table_bytes(recs)).hexdigest()
        want = self.hash_file.read_text().strip()
        if got != want:
            raise RuntimeError(f'frozen dev name table changed: sha256 {got} != recorded {want}')


# ----------------------------------------------------------------------------------------------------------------
# Auction listing
# ----------------------------------------------------------------------------------------------------------------
def auction_listing(month, cls, names):
    """What the auction of `month` says about class `cls`. `names` is the point-in-time view as of that auction's
    month (NameBook.asof(month)).

    lam         Series: DA constraint ID -> lambda^A = - sum of MarginalCost over Tier-1 rows (DeviceName '<id>:...')
    fams        set of branch families of EVERY DA ID matched by any auction row (any tier): the "listed devices"
                (spec reading: a row lists every DA constraint branch family whose device keys match its device)
    ids         sensitivity: only the DA IDs matched by a row's device key (no expansion to the branch family)
    fams_modal  sensitivity: only the modal family of each row's matched IDs (the v1 reading)
    cov         coverage numbers (auction MC mass by tier)
    """
    rows = da.load_auction(month)['constraints']
    rows = rows[rows.Class == cls]
    device = rows.DeviceName.astype(str)
    prefix = device.str.extract(r'^(\d+):')[0]
    tier1 = prefix.notna()
    mc = rows.MarginalCost.to_numpy(float)
    lam = (-pd.Series(mc[tier1.to_numpy()]).groupby(prefix[tier1].to_numpy()).sum())
    fams, fams_modal, matched = set(), set(), np.zeros(len(rows), bool)
    matched_ids = set()       # strict reading: only the DA IDs a row itself matches (no expansion to the whole family)
    for i, (dev, pid) in enumerate(zip(device, prefix)):
        if isinstance(pid, str):
            ids = [pid]
        else:
            ids = sorted(names.key2ids.get(norm(dev), ()))
        if ids:
            matched_ids.update(ids)
            fams.update(names.fam(i_) for i_ in ids)
            fams_modal.add(names.modal_family(ids))
            matched[i] = True
    total = mc.sum()
    cov = dict(rows=len(rows), tier1_rows=int(tier1.sum()), matched_rows=int(matched.sum()), mc_total=total,
               mc_tier1_share=mc[tier1.to_numpy()].sum() / total, mc_listed_share=mc[matched].sum() / total,
               n_listed_devices=len(fams), n_listed_devices_modal=len(fams_modal))
    return dict(lam=lam[lam != 0], fams=fams, fams_modal=fams_modal, ids=matched_ids, cov=cov)


@lru_cache(maxsize=None)
def calendar_hours(month):
    """Peak / Off-peak hours of delivery month m from the calendar (fixed-EST hour starts, peak_mask rules).
    Used for H_m and the window hour counts instead of the realized DA index, which is checked against it."""
    m = pd.Period(month, freq='M')
    idx = pd.date_range(m.start_time, m.end_time.floor('h'), freq='h')
    peak = np.asarray(da.peak_mask(idx))
    return {'Peak': int(peak.sum()), 'Off-peak': int((~peak).sum()), 'n': len(idx)}

# ----------------------------------------------------------------------------------------------------------------
# Monthly statistics from the DA files (all months from 2020-01, for windows)
# ----------------------------------------------------------------------------------------------------------------
def month_stats(months):
    """Per month and class: hours, S (sum of mu per constraint ID), binding hours per ID, and per node the sum and the
    count of non-missing hub-uncorrected MCC over the class hours (a missing MCC is not a zero: the count is kept)."""
    out = {}
    for m in months:
        prices, mu, ids = da.load_month(m)
        peak = np.asarray(da.peak_mask(prices.index))
        ids = np.asarray(ids).astype(str)
        uniq, inverse = np.unique(ids, return_inverse=True)
        collapse = sparse.csr_matrix((np.ones(len(ids)), (np.arange(len(ids)), inverse)),
                                     shape=(len(ids), len(uniq)))          # sums duplicate ID columns
        mu = (mu.tocsr() @ collapse).tocsr()
        cal = calendar_hours(m)
        # the DA index must cover every calendar hour, so an ID absent from the matrix (or a zero) is a reported
        # absence of binding, not a missing hour
        assert len(prices) == cal['n'] and prices.index.is_unique, (m, len(prices), cal['n'])
        rec = dict(ids=uniq, hours={}, S={}, nbind={}, node_sum={}, node_cnt={})
        values = prices.to_numpy(float)
        for cls, mask in (('Peak', peak), ('Off-peak', ~peak)):
            sub = mu[mask]
            rec['hours'][cls] = int(mask.sum())
            assert rec['hours'][cls] == cal[cls], (m, cls, rec['hours'][cls], cal[cls])
            rec['S'][cls] = np.asarray(sub.sum(axis=0)).ravel()
            rec['nbind'][cls] = np.asarray((sub != 0).sum(axis=0)).ravel()
            block = values[mask]
            rec['node_sum'][cls] = pd.Series(np.nansum(block, axis=0), index=prices.columns)
            rec['node_cnt'][cls] = pd.Series((~np.isnan(block)).sum(axis=0), index=prices.columns)
        out[str(m)] = rec
    return out


def recent_months(month):
    return pd.period_range(month - RECENT_LAGS[0], month - RECENT_LAGS[1], freq='M')


def old_months(month):
    first = max(da.FIRST_DATA, month - WINDOW_FIRST_LAG)
    return pd.period_range(first, month - RECENT_LAGS[0] - 1, freq='M')


def window_constraints(stats, month, cls):
    """DA constraint IDs with a nonzero class payment in the window m-13..m-2.

    Returns a table indexed by ID with S (window class payment, $/MW), recent (any binding class hour in m-4..m-2),
    and the window class hours (calendar). IDs with S = 0 in the window have lamH = 0 and are not in any group."""
    frames = []
    for w in da.window(month):
        rec = stats[str(w)]
        frames.append(pd.DataFrame({'S': rec['S'][cls]}, index=rec['ids']))
    table = pd.concat(frames).groupby(level=0).sum()
    rec_ids = pd.concat([pd.Series(stats[str(w)]['nbind'][cls], index=stats[str(w)]['ids']) for w in recent_months(month)])
    recent = rec_ids.groupby(level=0).sum() > 0
    table['recent'] = recent.reindex(table.index, fill_value=False).astype(bool)
    win_hours = sum(calendar_hours(w)[cls] for w in da.window(month))
    return table[table.S != 0], win_hours


def mean_mcc(stats, months, cls, nodes):
    """Per node mean class-hour MCC over `months`, for the given node index. Returns (mean, hours) arrays; mean is
    NaN where the node has no data. The caller asserts hours equals the calendar hours for the nodes it uses."""
    total = np.zeros(len(nodes))
    count = np.zeros(len(nodes))
    for w in months:
        rec = stats[str(w)]
        total += rec['node_sum'][cls].reindex(nodes).fillna(0.0).to_numpy()
        count += rec['node_cnt'][cls].reindex(nodes).fillna(0.0).to_numpy()
    with np.errstate(invalid='ignore', divide='ignore'):
        return total / count, count


# ----------------------------------------------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------------------------------------------
def class_paths(awards, cls, nodes):
    """Prompt awards of one class aggregated to (Source, Sink) paths (pricing.month_inputs convention): MW = sum of MW,
    G = profit_per_mwh (identical within a path: asserted), price = ClearingPrice (identical: asserted).
    Returns paths with both endpoints in `nodes` plus the kept and total MW and the class hours."""
    aw = awards[awards.Class == cls]
    hours = aw.hours.unique()
    assert len(hours) == 1
    grouped = aw.groupby(['Source', 'Sink'], sort=False)
    paths = grouped.agg(MW=('MW', 'sum'), G=('profit_per_mwh', 'first'), G_max=('profit_per_mwh', 'max'),
                        G_min=('profit_per_mwh', 'min'), price=('ClearingPrice', 'first'),
                        price_max=('ClearingPrice', 'max'), price_min=('ClearingPrice', 'min')).reset_index()
    assert (paths.G_max - paths.G_min).abs().max() < 1e-12, 'profit_per_mwh differs within a path'
    assert (paths.price_max - paths.price_min).abs().max() < 1e-12, 'ClearingPrice differs within a path'
    paths = paths[paths.Source.ne(paths.Sink)].drop(columns=['G_max', 'G_min', 'price_max', 'price_min'])
    mw_all = paths.MW.sum()
    pos = pd.Series(np.arange(len(nodes)), index=nodes)
    paths['si'], paths['di'] = pos.reindex(paths.Source).to_numpy(), pos.reindex(paths.Sink).to_numpy()
    kept = paths[paths.si.notna() & paths.di.notna()].copy()
    kept['si'], kept['di'] = kept.si.astype(int), kept.di.astype(int)
    kept['p'] = kept.price / hours[0]
    assert np.isfinite(kept[['MW', 'G', 'p']].to_numpy()).all()
    return kept.reset_index(drop=True), int(hours[0]), mw_all


# ----------------------------------------------------------------------------------------------------------------
# Groups and loadings
# ----------------------------------------------------------------------------------------------------------------
def assign_groups(ids, recent, names, listing):
    """Group of each window ID. `listing` is auction_listing() output of the list in use; an ID is listed if its branch
    family (names as of the list's month) is in the listed families or it is a Tier-1 ID of the list."""
    fams, tier1 = listing['fams'], set(listing['lam'].index)
    listed = np.array([names.fam(i) in fams or i in tier1 for i in ids])
    return np.where(listed, 'LISTED', np.where(recent, 'OMIT-RECENT', 'OMIT-OLD')), listed


def assign_groups_strict(ids, recent, listing):
    """Sensitivity: an ID is listed only if a row of the list matches it directly (ID level, no family expansion)."""
    matched = listing['ids'] | set(listing['lam'].index)
    listed = np.array([i in matched for i in ids])
    return np.where(listed, 'LISTED', np.where(recent, 'OMIT-RECENT', 'OMIT-OLD')), listed


GROUP_NAMES_4 = ('LISTED-RECENT', 'LISTED-OLD', 'OMIT-RECENT', 'OMIT-OLD')


def assign_groups_4(listed, recent):
    """Diagnostic split of LISTED by recent binding, so that LISTED-RECENT and OMIT-RECENT are both recently binding and
    differ only in whether the previous auction listed them."""
    return np.where(listed & recent, 'LISTED-RECENT', np.where(listed, 'LISTED-OLD', np.where(recent, 'OMIT-RECENT', 'OMIT-OLD')))


def loadings(B, rows, lam_h, group, si, di, H, names=GROUP_NAMES):
    """x_g = sum_{k in g} e_ik lamH_k / H for the three groups. B[rows] is (constraints x nodes); lam_h aligned to rows.
    Group vector v_g = lamH_g @ B[rows_g] (one value per node); path value = v_g[sink] - v_g[source]."""
    x = np.zeros((len(si), len(names)))
    for gi, g in enumerate(names):
        sel = group == g
        if sel.any():
            v = lam_h[sel] @ B[rows[sel]]
            x[:, gi] = (v[di] - v[si]) / H
    return x


def trailing_payoff(B, rows, lam_h, si, di, H, chunk=2000):
    """Independent route to sum_g x_ig: constraint by constraint, sum_k e_ik lamH_k / H over all window IDs with lamH != 0."""
    bsel = B[rows]
    out = np.empty(len(si))
    for s in range(0, len(si), chunk):
        e = bsel[:, di[s:s + chunk]] - bsel[:, si[s:s + chunk]]
        out[s:s + chunk] = lam_h @ e / H
    return out


# ----------------------------------------------------------------------------------------------------------------
# Regressions
# ----------------------------------------------------------------------------------------------------------------
def winsorize(frame, cols, lo=1, hi=99):
    """Clip each column at its own 1st / 99th percentile (this cross-section only). Returns the new frame and counts."""
    out, counts = frame.copy(), {}
    for c in cols:
        a, b = np.percentile(frame[c].to_numpy(), [lo, hi])
        counts[c] = int(((frame[c] < a) | (frame[c] > b)).sum())
        out[c] = frame[c].clip(a, b)
    return out, counts


def wls(y, x, w):
    """Weighted least squares with an intercept column already in x. Returns (coef, rank); lstsq gives the minimum-norm
    solution if the design is rank deficient (the caller counts those cases)."""
    sw = np.sqrt(w)
    coef, _, rank, _ = np.linalg.lstsq(x * sw[:, None], y * sw, rcond=None)
    return coef, rank


MODEL_TERMS = {
    'M0': ['const', 'p'],
    'M1': ['const', 'p', 'x_LISTED', 'x_OMITREC', 'x_OMITOLD'],
    'T': ['const', 'p', 'x_RECENT', 'x_OLD'],
    'M2': ['const', 'p', 'x_LISTREC', 'x_LISTOLD', 'x_OMITREC', 'x_OMITOLD'],   # diagnostic D6: LISTED split by recency
    'J': ['const', 'p', 'x_LISTED', 'x_OMITREC', 'x_OMITOLD', 'x_RECENT', 'x_OLD'],
}


def design(frame, model):
    terms = MODEL_TERMS[model]
    return np.column_stack([np.ones(len(frame))] + [frame[t].to_numpy(float) for t in terms[1:]])


# ----------------------------------------------------------------------------------------------------------------
# Time-series inference
# ----------------------------------------------------------------------------------------------------------------
def month_index(month_strs):
    return pd.Index(pricing.MONTHS).get_indexer(list(month_strs))


def hac_mean(values, month_strs, lags=3):
    """Mean and Newey-West (Bartlett, 3 lags) t-stat and two-sided p of a monthly series via pricing.hac_fit."""
    values = np.asarray(values, float)
    if len(values) < 3 or np.ptp(values) < 1e-12:
        return (float(values.mean()) if len(values) else np.nan), np.nan, np.nan
    mean, tstat, _ = pricing.hac_fit(values, np.empty((len(values), 0)), month_index(month_strs), lags)
    return mean, tstat, 2 * sps.t.sf(abs(tstat), len(values) - 1)
