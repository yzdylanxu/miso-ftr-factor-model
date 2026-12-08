"""Helpers for E1 (constraint excess-return factor model of MISO FTR profits).

Everything here is organised around one unit of work, a (delivery month m, class c) "case":

    Y_i - P_i = sum_k e_ik (S_k - lam_k)  +  M_i          (per MW, DA sign convention)

    e_ik  path exposure to constraint k: B[row(k), sink] - B[row(k), source]
    S_k   realized DA congestion payment on constraint k over the class hours (sum of mu)
    lam_k auction price of constraint k in DA sign = - sum of Tier-1 MarginalCost (zero if not Tier-1)
    M_i   residual: network-model mismatch + constraints with no exposure + B error

All model inputs come through agents/data_access.py (holdout-locked). Code that came from the round-2 scratch
folders is copied here (never imported from work/): the auction device keys (matcher/common.py), the branch family
(P1 rev1 probe_family.py) and the nodal-price ridge fit (inverter/invert.py).
"""
import re
import sys
import zlib
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse, stats as sps

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from agents import data_access as da  # noqa: E402
from miso_ftr.pricing import factors as pricing  # noqa: E402  (shared pricing module: fold(), hac_fit(), MONTHS calendar)

CLASSES = ('Peak', 'Off-peak')
GROUPS = ['L-pers', 'L-reg', 'L-spor', 'U-seen', 'N-fam', 'N-dev', 'L-new']   # the 7 constraint groups
COMPONENTS = GROUPS + ['M']                                                   # 7 groups + mismatch
FIRST_WINDOW_MONTH = pd.Period('2020-01', freq='M')
ACTIVE_HOURS = 10          # a window month counts as "active" for a constraint with >= 10 binding class hours
PLACEBO_LAG = 6            # placebo listing = the auction of month m-6 (past only)
HUB = da.REFERENCE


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
        self.cont = ({cid: norm(c) for cid, c in zip(t.Constraint_ID, t['Contingency Description'])}
                     if 'Contingency Description' in t else {})
        self.last = dict(zip(t.Constraint_ID, t['last'])) if 'last' in t else {}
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
            sub = self.recs[self.recs.mo <= key]
            table = self._modal(sub)
            table['last'] = sub.groupby('cid').mo.max().reindex(table.index)
            self._views[key] = Names(table)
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
TIER1 = re.compile(r'^(\d+):')


class CodeBook:
    """E1v2: point-in-time dictionary from auction contingency codes (e.g. 'MEC34112', 'BASE CASE') to the DA
    contingency description, learned from Tier-1 auction rows, which carry both the DA Constraint_ID and the auction's
    contingency code. asof(m) uses only auction files of months <= m and the DA names known at m."""

    def __init__(self, months, book):
        self.book, self.rows = book, []
        for m in months:
            c = da.load_auction(m)['constraints']
            pid = c.DeviceName.astype(str).str.extract(TIER1)[0]
            t1 = c[pid.notna()]
            self.rows.append(pd.DataFrame(dict(month=str(m), code=t1.Contingency.astype(str).str.strip().to_numpy(),
                                               cid=pid[pid.notna()].to_numpy())))
        self.rows = pd.concat(self.rows, ignore_index=True)
        self._views = {}

    def asof(self, month):
        key = str(pd.Period(month, freq='M'))
        if key not in self._views:
            names = self.book.asof(key)
            r = self.rows[self.rows.month <= key]
            r = r.assign(cont=r.cid.map(names.cont)).dropna(subset=['cont'])
            n = r.groupby(['code', 'cont']).size().rename('n').reset_index()
            best = n.sort_values(['n', 'cont'], ascending=[False, True]).drop_duplicates('code')
            self._views[key] = dict(zip(best.code, best.cont))
        return self._views[key]


def _row_keys(dev, dtype):
    """Device keys of an auction row: the normalised DeviceName, plus for Nomogram/Flowgate rows such as
    'FG1973 RUSL_E_RUSL_S5 A EAOKE001' the element code (+ circuit)."""
    keys = {norm(dev)}
    if dtype in ('Nomogram', 'Flowgate'):
        t = dev.split()
        if len(t) >= 2:
            keys.add(norm(t[1]))
        if len(t) >= 3:
            keys.add(norm(t[1] + t[2]))
    keys.discard('')
    return keys


def auction_listing(month, cls, names, codes, rep=None):
    """What the auction of `month` says about class `cls` (E1v2 linking).

    Each auction row (monitored element + contingency, with a MarginalCost) is linked to DA constraint IDs in order:
      tier1   DeviceName '<DA id>:...'                      -> that ID
      exact   device key matches a DA branch AND the row's contingency code maps (CodeBook) to the DA contingency
              text of an ID on that branch                  -> that ID (if several, the most recently seen)
      branch  device matches a DA branch, contingency not resolved -> the branch family's representative ID
              (`rep`: in-window ID with the largest window |mu| mass), else the most recently seen matched ID
      none    no match (mostly devices that never bind in DA, and numbered flowgates) -> charge not attributed
    lam_k = - sum of MarginalCost of the rows linked to k (DA sign). Every branch family touched by a linked row
    is 'listed' (as in E1).
    """
    rows = da.load_auction(month)['constraints']
    rows = rows[rows.Class == cls]
    device = rows.DeviceName.astype(str).to_numpy()
    dtype = rows.DeviceType.astype(str).to_numpy()
    code = rows.Contingency.astype(str).str.strip().to_numpy()
    mc = rows.MarginalCost.to_numpy(float)
    rep = rep if rep is not None else pd.Series(dtype=object)
    lam, fams, fams_modal = {}, set(), set()
    status = np.empty(len(rows), dtype=object)
    latest = lambda ids: max(ids, key=lambda i: (names.last.get(i, ''), i))
    for j in range(len(rows)):
        m1 = TIER1.match(device[j])
        if m1:
            ids, pick, st = [m1.group(1)], m1.group(1), 'tier1'
        else:
            ids = sorted(set().union(*[names.key2ids.get(k, set()) for k in _row_keys(device[j], dtype[j])]))
            if not ids:
                status[j] = 'none'
                continue
            target = codes.get(code[j])
            exact = [i for i in ids if target is not None and names.cont.get(i) == target]
            if exact:
                pick, st = latest(exact), 'exact'
            else:
                fam = names.modal_family(ids)
                pick, st = (rep[fam] if fam in rep.index else latest(ids)), 'branch'
        status[j] = st
        lam[pick] = lam.get(pick, 0.0) - mc[j]
        fams.update(names.fam(i) for i in ids)
        fams_modal.add(names.modal_family(ids))
    total = mc.sum()
    share = {s_: mc[status == s_].sum() / total for s_ in ('tier1', 'exact', 'branch', 'none')}
    cov = dict(rows=len(rows), tier1_rows=int((status == 'tier1').sum()), exact_rows=int((status == 'exact').sum()),
               branch_rows=int((status == 'branch').sum()), none_rows=int((status == 'none').sum()),
               matched_rows=int((status != 'none').sum()), mc_total=total,
               mc_tier1_share=share['tier1'], mc_exact_share=share['exact'], mc_branch_share=share['branch'],
               mc_none_share=share['none'], mc_listed_share=1 - share['none'],
               n_listed_devices=len(fams), n_listed_devices_modal=len(fams_modal))
    lam = pd.Series(lam, dtype=float)
    return dict(lam=lam[lam != 0], fams=fams, fams_modal=fams_modal, cov=cov)


@lru_cache(maxsize=None)
def calendar_hours(month):
    """Peak / Off-peak hours of delivery month m from the calendar (fixed-EST hour starts, peak_mask rules).
    Used for H_m and the window hour counts instead of the realized DA index, which is checked against it."""
    m = pd.Period(month, freq='M')
    idx = pd.date_range(m.start_time, m.end_time.floor('h'), freq='h')
    peak = np.asarray(da.peak_mask(idx))
    return {'Peak': int(peak.sum()), 'Off-peak': int((~peak).sum()), 'n': len(idx)}


# ----------------------------------------------------------------------------------------------------------------
# Monthly constraint statistics from the DA shadow prices (all months from 2020-01 for windows)
# ----------------------------------------------------------------------------------------------------------------
def month_stats(months):
    """Per month: unique constraint IDs and, per class, hours, S (sum mu), |mu| mass and binding hours."""
    out = {}
    for m in months:
        prices, mu, ids = da.load_month(m)
        peak = np.asarray(da.peak_mask(prices.index))
        ids = np.asarray(ids).astype(str)
        uniq, inverse = np.unique(ids, return_inverse=True)
        collapse = sparse.csr_matrix((np.ones(len(ids)), (np.arange(len(ids)), inverse)),
                                     shape=(len(ids), len(uniq)))          # sums duplicate ID columns
        mu = (mu.tocsr() @ collapse).tocsr()
        rec = dict(ids=uniq, hours={}, S={}, abs={}, nbind={})
        cal = calendar_hours(m)
        # missing vs zero: the DA index must cover every calendar hour of the month, so an ID absent from a month's
        # mu matrix (or a zero entry) is a reported absence of binding, not a missing hour
        assert len(prices) == cal['n'] and prices.index.is_unique, (m, len(prices), cal['n'])
        for cls, mask in (('Peak', peak), ('Off-peak', ~peak)):
            sub = mu[mask]
            rec['hours'][cls] = int(mask.sum())
            assert rec['hours'][cls] == cal[cls], (m, cls, rec['hours'][cls], cal[cls])
            rec['S'][cls] = np.asarray(sub.sum(axis=0)).ravel()
            rec['abs'][cls] = np.asarray(abs(sub).sum(axis=0)).ravel()
            rec['nbind'][cls] = np.asarray((sub != 0).sum(axis=0)).ravel()
        out[str(m)] = rec
    return out


def window_table(stats, month):
    """Window (months m-13..m-2, from 2020-01) summary per DA constraint ID, both classes.

    columns: hours_<c> (binding class hours), mass_<c> (sum |mu|), S_<c>, active_<c> (months with >= 10
    binding class hours), and in_window (any nonzero mu in either class). Also returns per-class window hours.
    """
    frames, win_hours = [], {c: 0 for c in CLASSES}
    months = list(da.window(month))
    for w in months:
        rec = stats[str(w)]
        cols = {}
        for c in CLASSES:
            cols['hours_' + c] = rec['nbind'][c]
            cols['mass_' + c] = rec['abs'][c]
            cols['S_' + c] = rec['S'][c]
            cols['active_' + c] = (rec['nbind'][c] >= ACTIVE_HOURS).astype(int)
            win_hours[c] += calendar_hours(w)[c]
        frames.append(pd.DataFrame(cols, index=rec['ids']))
    table = pd.concat(frames).groupby(level=0).sum()
    table['mass_all'] = sum(table['mass_' + c] for c in CLASSES)
    table['in_window'] = table.mass_all > 0
    return table, win_hours, len(months)


def realized(stats, month, cls):
    rec = stats[str(month)]
    return pd.Series(rec['S'][cls], index=rec['ids']), rec['hours'][cls]


# ----------------------------------------------------------------------------------------------------------------
# Month context: B, nodes, window table, awards aggregated to paths
# ----------------------------------------------------------------------------------------------------------------
HIER_LAMBDA_FAMILY, HIER_LAMBDA_ID = 1e4, 1e5     # sensitivity only; not tuned


def hier_exposures(month, names):
    """Sensitivity B (E1v2): hierarchical ridge. Each window constraint ID k on monitored branch family f gets
    B_k = F_f + D_k: a shared line row F_f (penalty 1e4, same as the baseline) plus a contingency-specific deviation
    D_k (penalty 1e5, shrunk 10x harder). Same data as data_access.window_exposures (window m-13..m-2, hub-relative
    MCC of nodes priced in every window hour, signed DA shadow prices, no intercept). Families come from the
    point-in-time names; IDs without a branch record are their own family. Returns B with one row per window ID
    followed by one row 'FAM:<family>' per family (the line row F_f, used for new IDs on a known line)."""
    cache = da.ROOT / 'work/agents/E1v2/hier_exposures' / f'{month}.npz'
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        return dict(B=z['B'], ids=pd.Index(z['ids']), nodes=pd.Index(z['nodes']))
    chunks = [da.load_month(m) for m in da.window(month)]
    ids = pd.Index(np.unique(np.concatenate([labels for _, _, labels in chunks])).astype(str))
    x = sparse.vstack([da.align(mu, labels, ids) for _, mu, labels in chunks], format='csr')
    nodes = chunks[0][0].columns
    for prices, _, _ in chunks:
        nodes = nodes.intersection(prices.columns[prices.notna().all()])
    y = np.vstack([prices[nodes].to_numpy() for prices, _, _ in chunks])
    y -= y[:, [nodes.get_loc(da.REFERENCE)]]
    fam = pd.Index(sorted({names.fam(i) for i in ids}))
    g = sparse.csr_matrix((np.ones(len(ids)), (np.arange(len(ids)), fam.get_indexer([names.fam(i) for i in ids]))),
                          shape=(len(ids), len(fam)))
    w = sparse.hstack([x, x @ g], format='csr')
    gram = (w.T @ w).toarray()
    gram.flat[::len(gram) + 1] += np.r_[np.full(len(ids), HIER_LAMBDA_ID), np.full(len(fam), HIER_LAMBDA_FAMILY)]
    from scipy.linalg import cho_factor, cho_solve
    beta = cho_solve(cho_factor(gram, check_finite=False), w.T @ y, check_finite=False)
    d, f = beta[:len(ids)], beta[len(ids):]
    B = np.vstack([d + g @ f, f])
    out_ids = ids.append(pd.Index(['FAM:' + x_ for x_ in fam]))
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, B=B, ids=out_ids.to_numpy(dtype=str), nodes=np.asarray(nodes, dtype=str))
    return dict(B=B, ids=out_ids, nodes=pd.Index(np.asarray(nodes, dtype=str)))


def month_context(month, stats, names, hier=False):
    expo = hier_exposures(month, names) if hier else da.window_exposures(month)
    ids = pd.Index(np.asarray(expo['ids']).astype(str))
    nodes = pd.Index(np.asarray(expo['nodes']).astype(str))
    table, win_hours, n_win = window_table(stats, month)
    assert table.index.isin(ids).all(), 'a window ID is missing from the ridge B'
    table = table.assign(fam=[names.fam(i) for i in table.index])
    inwin = table[table.in_window]
    # same-line fallback: for each family with an in-window ID, the in-window ID with the largest window |mu| mass
    rep = inwin.groupby('fam').mass_all.idxmax()
    rep_brow = rep.copy()
    if hier:   # exposure fallback for new IDs on a known line: the estimated line row F_f
        rep_brow = pd.Series(['FAM:' + f for f in rep.index], index=rep.index)
    awards = da.load_awards(month)
    awards = awards.assign(wy=awards.target_per_mw * awards.MW, wp=awards.ClearingPrice * awards.MW,
                           wg=awards.profit_per_mwh * awards.MW)
    return dict(month=month, B=expo['B'], ids=ids, nodes=nodes, table=table, win_hours=win_hours, n_win=n_win,
                rep=rep, rep_brow=rep_brow, win_fams=set(rep.index), awards=awards, names=names)


def class_paths(ctx, cls):
    """Awards of one class aggregated to (Source, Sink) paths with both endpoints in B's node set."""
    aw = ctx['awards']
    aw = aw[aw.Class == cls]
    hours = aw.hours.unique()
    assert len(hours) == 1
    g = aw.groupby(['Source', 'Sink'], sort=False).agg(MW=('MW', 'sum'), wy=('wy', 'sum'), wp=('wp', 'sum'),
                                                       wg=('wg', 'sum')).reset_index()
    g = g[g.Source.ne(g.Sink)]
    g['Y'], g['P'], g['G_award'] = g.wy / g.MW, g.wp / g.MW, g.wg / g.MW
    pos = pd.Series(np.arange(len(ctx['nodes'])), index=ctx['nodes'])
    g['si'], g['di'] = pos.reindex(g.Source).to_numpy(), pos.reindex(g.Sink).to_numpy()
    kept = g[g.si.notna() & g.di.notna()].copy()
    kept['si'], kept['di'] = kept.si.astype(int), kept.di.astype(int)
    return kept.reset_index(drop=True), int(hours[0]), g.MW.sum()


# ----------------------------------------------------------------------------------------------------------------
# The decomposition for one (m, c, listing)
# ----------------------------------------------------------------------------------------------------------------
def class_case(ctx, cls, listing, stats, key='fams'):
    """Constraint table (groups, exposure rows, excess returns) and the path-level decomposition.

    listing: dict from auction_listing() for the real auction (month m) or the placebo (month m-6); `key` picks
    'fams' (all matched families, spec reading) or 'fams_modal' (sensitivity).
    """
    m, B, ids, table, names = ctx['month'], ctx['B'], ctx['ids'], ctx['table'], ctx['names']
    S, H = realized(stats, m, cls)
    H = calendar_hours(m)[cls]
    lam = listing['lam']
    k_ids = pd.Index(sorted(set(S.index[S != 0]) | set(lam.index)))
    df = pd.DataFrame(index=k_ids)
    df['S'] = S.reindex(k_ids).fillna(0.0)
    df['lam'] = lam.reindex(k_ids).fillna(0.0)
    df['fam'] = [names.fam(i) for i in k_ids]
    win = table.reindex(k_ids)
    df['in_window'] = win.in_window.eq(True)   # NaN (ID absent from the window) -> False
    df['win_hours'] = win['hours_' + cls].fillna(0.0)
    df['active'] = win['active_' + cls].fillna(0.0)
    df['fam_in_window'] = df.fam.isin(ctx['win_fams'])
    df['listed'] = df.fam.isin(listing[key]) | df.index.isin(lam.index)
    # group (ex ante: auction for m + window ending m-2)
    group = np.where(df.in_window,
                     np.where(df.listed, np.where(df.active >= 8, 'L-pers', np.where(df.active >= 4, 'L-reg', 'L-spor')),
                              'U-seen'),
                     np.where(df.listed, 'L-new', np.where(df.fam_in_window, 'N-fam', 'N-dev')))
    df['group'] = group
    # exposure row in B: own row if in window, else the family's representative window ID, else none
    pos_in_B = pd.Series(np.arange(len(ids)), index=ids)
    row = np.full(len(df), -1)
    own = df.in_window.to_numpy()
    row[own] = pos_in_B.reindex(df.index[own]).to_numpy()
    fall = (~own) & df.fam_in_window.to_numpy()
    row[fall] = pos_in_B.reindex(ctx['rep_brow'].reindex(df.fam[fall]).to_numpy()).to_numpy()
    df['brow'] = row
    df['exposed'] = row >= 0
    df['c'] = df.S - df.lam                                   # constraint excess return $/MW (DA sign)
    # market net position w (MW) by node, and the market's exposure X_k = sum_i MW_i e_ik
    paths, hours, mw_all = class_paths(ctx, cls)
    n_nodes = len(ctx['nodes'])
    w = np.bincount(paths.di, paths.MW, n_nodes) - np.bincount(paths.si, paths.MW, n_nodes)
    ok = df.exposed.to_numpy()
    X = np.zeros(len(df))
    X[ok] = B[df.brow[ok]] @ w
    df['X'] = X
    # group nodal vectors V_g = sum_{k in g} c_k B[row(k)]  ->  path value e.V_g = V_g[sink] - V_g[source]
    comps = np.zeros((len(GROUPS), len(paths)))
    for gi, g in enumerate(GROUPS):
        sel = ok & (df.group.to_numpy() == g)
        if sel.any():
            v = df.c.to_numpy()[sel] @ B[df.brow[sel]]
            comps[gi] = v[paths.di] - v[paths.si]
    profit = (paths.Y - paths.P).to_numpy()
    resid = profit - comps.sum(axis=0)                           # M_i
    # E1v2: split M_i = (Y_i - sum_k e_ik S_k) - (P_i - sum_k e_ik lam_k) over exposed constraints:
    # payoff side (DA congestion not explained by B x S: new devices, B error) and charge side (auction price not
    # attributed: unlinked auction rows, network-model differences)
    vS = df.S.to_numpy()[ok] @ B[df.brow[ok]]
    vL = df.lam.to_numpy()[ok] @ B[df.brow[ok]]
    resid_pay = paths.Y.to_numpy() - (vS[paths.di] - vS[paths.si])
    resid_chg = paths.P.to_numpy() - (vL[paths.di] - vL[paths.si])
    assert np.allclose(resid, resid_pay - resid_chg, atol=1e-6 * max(1.0, np.abs(profit).max()))
    num = np.concatenate([comps @ paths.MW.to_numpy(), [resid @ paths.MW.to_numpy()]])   # $ (MW x $/MW)
    # same group totals through the constraint-level route, as a bookkeeping cross-check
    num_x = np.array([(df.X * df.c)[(df.group == g) & df.exposed].sum() for g in GROUPS])
    mwh = paths.MW.sum() * hours
    assert hours == calendar_hours(m)[cls] == stats[str(m)]['hours'][cls], 'award hours differ from the calendar class hours'
    mw = paths.MW.to_numpy()
    ybar = (profit @ mw) / mw.sum()
    path_r2 = 1 - (resid ** 2 @ mw) / ((profit - ybar) ** 2 @ mw)   # MW-weighted share of path-profit variance in sum e c
    mwv = paths.MW.to_numpy()
    return dict(df=df, paths=paths, comps=comps, resid=resid, H=hours, M_payoff=resid_pay @ mwv, M_charge=resid_chg @ mwv,
                attributed_charge=(paths.P.to_numpy() - resid_chg) @ mwv, actual_charge=paths.P.to_numpy() @ mwv, mw_kept=paths.MW.sum(), mw_all=mw_all,
                num=num, num_x=num_x, mwh=mwh, F=num / mwh, path_r2=path_r2,
                mean_profit=(paths.G_award @ paths.MW) / paths.MW.sum(), mean_profit_yp=(profit @ paths.MW) / mwh)


# ----------------------------------------------------------------------------------------------------------------
# Time-series inference
# ----------------------------------------------------------------------------------------------------------------
def month_index(month_strs):
    return pd.Index(pricing.MONTHS).get_indexer(list(month_strs))


def hac_mean(values, month_strs, lags=3):
    """Mean and Newey-West (Bartlett, 3 lags) t-stat of a monthly series via pricing.hac_fit (constant only)."""
    values = np.asarray(values, float)
    if len(values) < 3 or np.ptp(values) < 1e-12:
        return float(values.mean()) if len(values) else np.nan, np.nan, np.nan
    mean, tstat, _ = pricing.hac_fit(values, np.empty((len(values), 0)), month_index(month_strs), lags)
    return mean, tstat, 2 * sps.t.sf(abs(tstat), len(values) - 1)


def hac_alpha(y, factors, calendar, lags=3):
    """Same estimator as pricing.hac_fit (intercept, Bartlett HAC) but tolerant of a rank-deficient design.

    Returns alpha, t, adjusted R^2, number of parameters (rank). With the factor set MKT + 7 groups + M the
    columns satisfy MKT = sum of the rest exactly; the intercept is still estimable and pinv gives it.
    """
    x = np.column_stack([np.ones(len(y)), factors])
    inverse = np.linalg.pinv(x)
    coef = inverse @ y
    resid = y - x @ coef
    n, k = len(y), np.linalg.matrix_rank(x)
    if n <= k:
        return np.nan, np.nan, np.nan, k
    influence = np.zeros(len(pricing.MONTHS))
    influence[calendar] = inverse[0] * resid
    variance = influence @ influence
    for lag in range(1, lags + 1):
        variance += 2 * (1 - lag / (lags + 1)) * (influence[lag:] @ influence[:-lag])
    se = np.sqrt(max(0.0, variance * n / (n - k)))
    total = ((y - y.mean()) ** 2).sum()
    adj = 1 - (resid @ resid / total) * (n - 1) / (n - k) if total > 1e-15 else np.nan
    return coef[0], (coef[0] / se if se > 1e-12 else np.nan), adj, k


def fama_macbeth(frames, cols, weight='w'):
    """Weighted cross-sectional regressions S ~ const + cols, one per frame; returns slope table (n x (1+len(cols)))."""
    slopes, r2s, nobs = [], [], []
    for d in frames:
        x = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in cols])
        y, w = d.S.to_numpy(float), d[weight].to_numpy(float)
        sw = np.sqrt(w)
        beta = np.linalg.lstsq(x * sw[:, None], y * sw, rcond=None)[0]
        res = y - x @ beta
        ybar = np.average(y, weights=w)
        slopes.append(beta)
        r2s.append(1 - (w * res ** 2).sum() / (w * (y - ybar) ** 2).sum())
        nobs.append(len(d))
    return np.array(slopes), np.array(r2s), np.array(nobs)


# ----------------------------------------------------------------------------------------------------------------
# (E) nodal-price fit of the auction (copied from inverter/invert.py, I10)
# ----------------------------------------------------------------------------------------------------------------
def _fold_of(name, nfold=5):
    return zlib.crc32(name.encode()) % nfold


def _ridge(X, y, rho):
    """Ridge without intercept; penalty rho * mean diag(X'X)."""
    gram = X.T @ X
    scale = np.trace(gram) / gram.shape[0]
    return np.linalg.solve(gram + rho * scale * np.eye(gram.shape[0]), X.T @ y)


def _r2(y, yhat):
    return 1 - np.sum((y - yhat) ** 2) / np.sum((y - y.mean()) ** 2)


def _wr2(y, f, w):
    return 1 - np.average((y - f) ** 2, weights=w) / np.average((y - np.average(y, weights=w)) ** 2, weights=w)


def nodal_fit(ctx, cls, paths, K=200, rho=0.01):
    """Regress the auction's nodal prices on window exposures of the top-K window constraints.

    Returns hash-fold-0 out-of-node R^2 and the cross-fitted MW-weighted R^2 of e.lam_hat against the path price.
    lam_hat is a network-fit diagnostic only; it is never used as a premium.
    """
    phi = da.load_auction(ctx['month'])['nodal'].xs(cls, level=1)
    phi = phi[~phi.index.duplicated()]
    nodes = ctx['nodes'].intersection(phi.index)
    pos = ctx['nodes'].get_indexer(nodes)
    y = -(phi[nodes].to_numpy() - phi[HUB])                  # DA-sign hub-relative nodal "price"
    top = np.argsort(-ctx['table'].reindex(ctx['ids'])['mass_' + cls].fillna(0.0).to_numpy())[:K]
    X = ctx['B'][top][:, pos].T
    fold = np.array([_fold_of(n) for n in nodes])
    fitted = np.zeros_like(y)
    for f in range(5):
        train = fold != f
        fitted[~train] = X[~train] @ _ridge(X[train], y[train], rho)
    out = dict(n_nodes=len(nodes), r2_fold0=_r2(y[fold == 0], fitted[fold == 0]), r2_cv=_r2(y, fitted))
    # harder variant: hold out whole utility areas (node-name prefix, e.g. 'AMIL.'), 5 folds by a hash of the prefix
    bfold = np.array([_fold_of(n.split('.')[0]) for n in nodes])
    bfit = np.zeros_like(y)
    for f in range(5):
        train = bfold != f
        if (~train).any():
            bfit[~train] = X[~train] @ _ridge(X[train], y[train], rho)
    out['r2_block_cv'] = _r2(y, bfit)
    nodepos = pd.Series(np.arange(len(nodes)), index=nodes)
    si, di = nodepos.reindex(paths.Source).to_numpy(), nodepos.reindex(paths.Sink).to_numpy()
    ok = ~(np.isnan(si) | np.isnan(di))
    si, di = si[ok].astype(int), di[ok].astype(int)
    sub = paths[ok]
    path_price = (phi[nodes].to_numpy()[si] - phi[nodes].to_numpy()[di])      # = P, checked against awards below
    out['path_price_max_abs_diff'] = float(np.abs(path_price - sub.P.to_numpy()).max())
    out['path_r2_cv_mw'] = _wr2(sub.P.to_numpy(), fitted[di] - fitted[si], sub.MW.to_numpy())
    out['n_paths'] = int(ok.sum())
    return out

