"""E2: fundamental (BARRA-style) network factor model of MISO FTR profits (frozen spec: spec.md).

    OMP_NUM_THREADS=4 .venv/bin/python agents/experiments/E2-network-factor-model/run.py     # 2021-2024
    FINAL_HOLDOUT=1 ... run.py --final      # parent only: months 2021-2025, frozen names, 2025 reported separately

Each month and class, every path has three ex-ante loadings x_ig = sum_{k in g} e_ik lamH_k / H ($/MWh of historical
expected congestion income) with g in {LISTED, OMIT-RECENT, OMIT-OLD}, defined with the PREVIOUS month's published
auction list. A weighted cross-sectional regression of path profit on the loadings (price controlled) gives the factor
returns f_g,t. Sections follow the spec: primary test, premia, (A) cross-fitted alphas, (B) out-of-sample expected
profit and sorted portfolio, (C) interpretation table, (D) diagnostics, figures.
"""
import argparse
import json
import os
import pickle
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib  # noqa: E402
from lib import CLASSES, GROUP_NAMES, da, pricing  # noqa: E402

pd.set_option('display.width', 220)
pd.set_option('display.max_columns', 40)
pd.set_option('display.float_format', lambda v: f'{v:,.4f}')

# ----------------------------------------------------------------------------------------------------------------
# Frozen configuration (spec.md). Nothing here is tuned.
# ----------------------------------------------------------------------------------------------------------------
DEV_MONTHS = list(da.TRAIN)                      # 2021-01 ... 2024-12 (the unlocked set before --final)
WINSOR_COLS = ['G', 'p', 'x_LISTED', 'x_OMITREC', 'x_OMITOLD', 'x_RECENT', 'x_OLD']
PASS = dict(t_main=2.5, share_pos=0.55, t_half=1.0, t_joint=2.0, alpha_fall=0.10)
MIN_PATH_MONTHS = 24            # (A): paths present in >= 24 months
OOS_START = pd.Period('2022-01', freq='M')
STALE_LAG = 7                   # D3: the m-7 list (first usable month 2021-07; the earliest auction file is 2020-12)
BH_LEVEL = 0.10
NW_LAGS = 3
FACTORS = ['x_LISTED', 'x_OMITREC', 'x_OMITOLD']
SHORT = {'x_LISTED': 'f_L', 'x_OMITREC': 'f_R', 'x_OMITOLD': 'f_O', 'x_RECENT': 'h_R', 'x_OLD': 'h_O'}
IDENTITY_TOL = 1e-9


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument('--final', action='store_true', help='adds 2025 delivery months; refuses unless FINAL_HOLDOUT=1')
    return ap.parse_args()


def say(*a):
    print(*a, flush=True)


def hline(title):
    say('\n' + '=' * 100 + f'\n{title}\n' + '=' * 100)


def bh(p):
    """Benjamini-Hochberg q-values; NaN p-values (degenerate series) are treated as p = 1."""
    p = np.where(np.isnan(p), 1.0, p)
    return sps.false_discovery_control(p) if len(p) else p


# ----------------------------------------------------------------------------------------------------------------
# Setup and the 2025 lock check
# ----------------------------------------------------------------------------------------------------------------
args = parse()
if args.final and os.environ.get('FINAL_HOLDOUT') != '1':
    sys.exit('--final refuses to run: FINAL_HOLDOUT=1 is not set (only the parent runs --final).')
if not args.final and da.unlocked():
    sys.exit('FINAL_HOLDOUT is set but --final was not given: refusing to run on a possibly unlocked holdout.')
TAG = 'final' if args.final else 'dev'
MONTHS = DEV_MONTHS + (list(da.HOLDOUT) if args.final else [])
MONTH_STR = [str(m) for m in MONTHS]
assert len(set(MONTHS)) == len(MONTHS) and not set(DEV_MONTHS).intersection(da.HOLDOUT)
DEV_STR = [str(m) for m in DEV_MONTHS]
OUT = HERE / 'final' if args.final else HERE
TABLES, FIGS = OUT / 'tables', OUT / 'figures'
WORK = da.ROOT / ('work/agents/E2/final' if args.final else 'work/agents/E2')
for d in (TABLES, FIGS, WORK):
    d.mkdir(parents=True, exist_ok=True)
NAME_HASH_FILE = HERE / 'tables' / 'frozen_name_table.sha256'   # dev name table hash; --final refuses if it changed

T0 = time.time()
hline(f'E2 run: mode={TAG}, {len(MONTHS)} delivery months {MONTHS[0]}..{MONTHS[-1]}, output {OUT}')
if not args.final:
    try:
        da.load_awards('2025-01')
        sys.exit('LOCK CHECK FAILED: 2025 awards were readable without FINAL_HOLDOUT')
    except da.HoldoutLocked as err:
        say(f'2025 lock check passed (load_awards(2025-01) raised HoldoutLocked: {err})')
        LOCK_MESSAGE = str(err)

# Point-in-time constraint names (as-of each month; see lib.NameBook). The dev run freezes the 2024-12 table.
BOOK = lib.NameBook(final=args.final, frozen_dir=da.ROOT / 'work/agents/E2', hash_file=NAME_HASH_FILE)
if not args.final:
    say(f'frozen dev name table sha256 {BOOK.freeze_dev()} (work/agents/E2/names_frozen_dev.csv, {NAME_HASH_FILE.name})')
else:
    say('--final: frozen dev name table verified against the recorded sha256; 2025 records added for unseen IDs only')

# Window statistics need every month from 2020-01 (windows) up to the last delivery month.
stat_months = list(pd.period_range('2020-01', MONTHS[-1], freq='M'))
cache = WORK / 'month_stats.pkl'
stats = pickle.load(open(cache, 'rb')) if cache.exists() else {}
stats.update(lib.month_stats([m for m in stat_months if str(m) not in stats]))
pickle.dump(stats, open(cache, 'wb'))
say(f'monthly DA constraint and nodal statistics ready for {len(stats)} months ({time.time() - T0:.0f}s)')

BUCKET = {}


def bucket(name):
    if name not in BUCKET:
        BUCKET[name] = pricing.fold(name)
    return BUCKET[name]


PAIR_LIST = pricing.PAIRS                  # the 15 endpoint-bucket pairs of pricing.factor_panel


# ----------------------------------------------------------------------------------------------------------------
# Main loop over delivery months and classes
# ----------------------------------------------------------------------------------------------------------------
def fit_case(frame, specs, w):
    """Weighted cross-sectional fits for one case; returns list of slope rows and the counts of rank-deficient designs."""
    rows = []
    for model in specs:
        x, y = lib.design(frame, model), frame.G.to_numpy(float)
        coef, rank = lib.wls(y, x, w)
        res = y - x @ coef
        ybar = np.average(y, weights=w)
        r2 = 1 - (w * res ** 2).sum() / (w * (y - ybar) ** 2).sum()
        for term, b in zip(lib.MODEL_TERMS[model], coef):
            rows.append(dict(model=model, term=term, coef=b, r2=r2, n=len(y), rank_deficient=int(rank < x.shape[1])))
    return rows


slope_rows, case_rows, group_rows, omit_rows, wins_rows, coll_rows, port_rows = [], [], [], [], [], [], []
panel_frames, tmax_err = [], 0.0
for month in MONTHS:
    t_index = lib.month_index([str(month)])[0]
    expo = da.window_exposures(month)
    B, ids, nodes = expo['B'], pd.Index(np.asarray(expo['ids']).astype(str)), pd.Index(np.asarray(expo['nodes']).astype(str))
    id_pos = pd.Series(np.arange(len(ids)), index=ids)
    awards = da.load_awards(month)
    names_prev, names_now = BOOK.asof(month - 1), BOOK.asof(month)
    for ci, cls in enumerate(CLASSES):
        paths, H, mw_all = lib.class_paths(awards, cls, nodes)
        assert H == lib.calendar_hours(month)[cls] == stats[str(month)]['hours'][cls], 'award hours differ from calendar hours'
        table, win_hours = lib.window_constraints(stats, month, cls)
        assert table.index.isin(ids).all(), 'a window constraint ID is missing from the ridge B'
        rows = id_pos.reindex(table.index).to_numpy()
        lam_h = table.S.to_numpy() / win_hours * H                       # lamH_k scaled to month m class hours
        si, di = paths.si.to_numpy(), paths.di.to_numpy()

        # trailing nodal MCC (nodal data only; hub cancels in sink - source). Endpoints are priced in every window hour.
        mcc = {}
        for label, months_ in (('RECENT', lib.recent_months(month)), ('OLD', lib.old_months(month)), ('WIN', da.window(month))):
            mean, hours = lib.mean_mcc(stats, months_, cls, nodes)
            need = sum(lib.calendar_hours(w)[cls] for w in months_)
            assert (hours[np.r_[si, di]] == need).all(), f'a path endpoint has missing MCC hours in the {label} window'
            mcc[label] = mean[di] - mean[si]

        # listings: previous month's published auction (primary), the m auction (NOT ex ante), the m-7 auction (stale)
        listings = {'prev': (lib.auction_listing(month - 1, cls, names_prev), names_prev),
                    'now': (lib.auction_listing(month, cls, names_now), names_now)}
        listings['strict'] = (listings['prev'][0], names_prev)          # sensitivity: ID-level listing (no family expansion)
        if month - STALE_LAG >= pd.Period('2020-12', freq='M'):
            names_old = BOOK.asof(month - STALE_LAG)
            listings['stale'] = (lib.auction_listing(month - STALE_LAG, cls, names_old), names_old)

        frames, groups = {}, {}
        for variant, (listing, names) in listings.items():
            if variant == 'strict':
                group, listed = lib.assign_groups_strict(table.index, table.recent.to_numpy(), listing)
            else:
                group, listed = lib.assign_groups(table.index, table.recent.to_numpy(), names, listing)
            x = lib.loadings(B, rows, lam_h, group, si, di, H)
            frame = pd.DataFrame(dict(Source=paths.Source, Sink=paths.Sink, MW=paths.MW, G_raw=paths.G, G=paths.G,
                                      p=paths.p, x_LISTED=x[:, 0], x_OMITREC=x[:, 1], x_OMITOLD=x[:, 2],
                                      x_RECENT=mcc['RECENT'], x_OLD=mcc['OLD'], x_WIN=mcc['WIN']))
            frames[variant], groups[variant] = frame, (group, listed)
            if variant == 'prev':
                # check: sum_g x_ig = window-B trailing payoff per MWh, by the constraint-by-constraint route (1e-9)
                trailing = lib.trailing_payoff(B, rows, lam_h, si, di, H)
                err = np.abs(x.sum(axis=1) - trailing).max()
                tmax_err = max(tmax_err, err)
                assert err < IDENTITY_TOL, (month, cls, err)

        # --- primary case: groups, loadings, winsorized cross-section, regressions
        group, listed_prev = groups['prev']
        raw = frames['prev']
        w_mw = raw.MW.to_numpy(float)
        wz, counts = lib.winsorize(raw, WINSOR_COLS)
        wins_rows.append(dict(month=str(month), cls=cls, variant='prev', n=len(raw), **{f'n_wins_{c}': v for c, v in counts.items()}))
        for variant in ('now', 'stale', 'strict'):
            if variant in frames:
                fz, cnt = lib.winsorize(frames[variant], WINSOR_COLS)
                frames[variant] = fz
                wins_rows.append(dict(month=str(month), cls=cls, variant=variant, n=len(fz), **{f'n_wins_{c}': v for c, v in cnt.items()}))
        base = dict(month=str(month), cls=cls)
        for r in fit_case(wz, ['M0', 'M1', 'T', 'J'], w_mw):
            slope_rows.append(dict(base, spec='primary', **r))
        for r in fit_case(wz, ['M1'], np.ones(len(wz))):
            slope_rows.append(dict(base, spec='equal_weight', **r))
        for variant, spec in (('stale', 'stale_m7'), ('now', 'listed_now'), ('strict', 'strict_id_list')):
            if variant in frames:
                for r in fit_case(frames[variant], ['M1'], frames[variant].MW.to_numpy(float)):
                    slope_rows.append(dict(base, spec=spec, **r))

        # --- J collinearity: weighted R2 of each regressor on the other four (+ constant), and VIF
        reg5 = ['x_LISTED', 'x_OMITREC', 'x_OMITOLD', 'x_RECENT', 'x_OLD']
        coll = {}
        for j, name in enumerate(reg5):
            others = np.column_stack([np.ones(len(wz))] + [wz[c].to_numpy(float) for c in reg5 if c != name])
            yv = wz[name].to_numpy(float)
            cf, _ = lib.wls(yv, others, w_mw)
            rs = yv - others @ cf
            coll['R2_' + SHORT[name]] = 1 - (w_mw * rs ** 2).sum() / (w_mw * (yv - np.average(yv, weights=w_mw)) ** 2).sum()
        coll_rows.append(dict(month=str(month), cls=cls, **coll))

        # --- factor-mimicking portfolio weights of M1: f_g = sum_i h_ig G_i with h = W X (X'WX)^-1 e_g.
        # Each portfolio has unit loading on g, zero loading on the other loadings, price and the intercept (asserted).
        Xm = lib.design(wz, 'M1')
        Wx = w_mw[:, None] * Xm
        Hmat = Wx @ np.linalg.inv(Xm.T @ Wx)                           # column j = weights of the portfolio on term j
        assert np.allclose(Hmat.T @ Xm, np.eye(Xm.shape[1]), atol=1e-6), 'portfolio weights do not have unit own / zero other exposure'
        ret = Hmat.T @ wz.G.to_numpy(float)
        slope_check = lib.wls(wz.G.to_numpy(float), Xm, w_mw)[0]
        assert np.allclose(ret, slope_check, atol=1e-8), 'portfolio return differs from the regression slope'
        for j, term in enumerate(lib.MODEL_TERMS['M1']):
            gross = np.abs(Hmat[:, j]).sum()
            port_rows.append(dict(month=str(month), cls=cls, term=term, slope=ret[j], gross_weight=gross,
                                  ret_per_gross=ret[j] / gross, long_share=Hmat[Hmat[:, j] > 0, j].sum() / gross,
                                  top1pct_paths_share_gross=np.sort(np.abs(Hmat[:, j]))[::-1][:max(1, len(wz) // 100)].sum() / gross))

        # --- D6: LISTED split by recent binding (both LISTED-RECENT and OMIT-RECENT bound in m-4..m-2)
        g4 = lib.assign_groups_4(listed_prev, table.recent.to_numpy())
        x4 = lib.loadings(B, rows, lam_h, g4, si, di, H, names=lib.GROUP_NAMES_4)
        f4 = pd.DataFrame(dict(x_LISTREC=x4[:, 0], x_LISTOLD=x4[:, 1]))
        f4z, _ = lib.winsorize(f4, ['x_LISTREC', 'x_LISTOLD'])
        d6 = wz.copy()
        d6['x_LISTREC'], d6['x_LISTOLD'] = f4z.x_LISTREC.to_numpy(), f4z.x_LISTOLD.to_numpy()
        assert np.abs(x4[:, 2] - raw.x_OMITREC.to_numpy()).max() < 1e-9      # same OMIT groups as the primary split
        for r in fit_case(d6, ['M2'], w_mw):
            slope_rows.append(dict(base, spec='d6_listed_split', **r))
        stale_unknown = np.nan
        if 'stale' in groups:
            nm = listings['stale'][1]
            unk = np.array([nm.fam(i).startswith('ID:') for i in table.index])
            stale_unknown = np.abs(lam_h[unk]).sum() / np.abs(lam_h).sum()
        listed_recent_share = np.abs(lam_h[listed_prev & table.recent.to_numpy()]).sum() / max(np.abs(lam_h[listed_prev]).sum(), 1e-300)

        # --- loadings summary (cross-sectional correlations, shares of sum |x|), group sizes and lambda mass
        xs = wz[FACTORS]
        corr = xs.corr()
        absmass = (xs.abs().mul(w_mw, axis=0)).sum()
        case = dict(base, n_paths=len(raw), kept_mw_share=raw.MW.sum() / mw_all, n_window_ids=len(table),
                    n_listed_mc_share=listings['prev'][0]['cov']['mc_listed_share'],
                    n_listed_devices=listings['prev'][0]['cov']['n_listed_devices'],
                    corr_L_R=corr.loc['x_LISTED', 'x_OMITREC'], corr_L_O=corr.loc['x_LISTED', 'x_OMITOLD'],
                    corr_R_O=corr.loc['x_OMITREC', 'x_OMITOLD'],
                    corr_sum_trailing_window_mcc=np.corrcoef(raw[FACTORS].sum(axis=1), raw.x_WIN)[0, 1],
                    stale_unknown_id_lamH_share=stale_unknown, listed_lamH_share_recent=listed_recent_share)
        for f in FACTORS:
            case['share_abs_' + SHORT[f]] = absmass[f] / absmass.sum()
        case_rows.append(case)
        for g in GROUP_NAMES:
            sel = group == g
            group_rows.append(dict(base, group=g, n_ids=int(sel.sum()), abs_lamH=np.abs(lam_h[sel]).sum()))

        # --- constraint-level records of OMIT-RECENT for the interpretation table (C)
        net_mw = np.bincount(di, w_mw, len(nodes)) - np.bincount(si, w_mw, len(nodes))     # market net position by node
        sel = group == 'OMIT-RECENT'
        exposure_x = B[rows[sel]] @ net_mw                                                  # X_k = sum_i MW_i e_ik
        _, listed_now = lib.assign_groups(table.index, table.recent.to_numpy(), names_now, listings['now'][0])
        for cid, lam, xk, ln in zip(table.index[sel], lam_h[sel], exposure_x, listed_now[sel]):
            omit_rows.append(dict(month=str(month), cls=cls, cid=cid, lamH=lam, X=xk, usd=xk * lam, listed_now=bool(ln)))

        # --- cross-fitted residuals (A): train on paths touching neither endpoint bucket of the held-out pair
        left, right = raw.Source.map(bucket).to_numpy(), raw.Sink.map(bucket).to_numpy()
        lo, hi = np.minimum(left, right), np.maximum(left, right)
        res = {m: np.full(len(wz), np.nan) for m in ('M0', 'M1', 'T')}
        designs = {m: lib.design(wz, m) for m in res}
        y = wz.G.to_numpy(float)
        for l, r in PAIR_LIST:
            test = (lo == l) & (hi == r)
            train = ~(np.isin(left, (l, r)) | np.isin(right, (l, r)))
            if not test.any():
                continue
            for m, x in designs.items():
                coef, _ = lib.wls(y[train], x[train], w_mw[train])
                res[m][test] = y[test] - x[test] @ coef
        out = wz.drop(columns=['x_WIN']).assign(cls=cls, cidx=ci, tidx=t_index, month=str(month), left=left, right=right,
                                                  res_M0=res['M0'], res_M1=res['M1'], res_T=res['T'])
        out['Source'] = out.Source.astype('category')
        out['Sink'] = out.Sink.astype('category')
        panel_frames.append(out)
    say(f'{month} done ({time.time() - T0:.0f}s)')

SL = pd.DataFrame(slope_rows)
CASES, GROUPS_DF, OMIT, WINS = pd.DataFrame(case_rows), pd.DataFrame(group_rows), pd.DataFrame(omit_rows), pd.DataFrame(wins_rows)
COLL, PORT = pd.DataFrame(coll_rows), pd.DataFrame(port_rows)
PF = pd.concat(panel_frames, ignore_index=True)
for name in ('Source', 'Sink'):
    PF[name] = PF[name].astype(str)
assert not PF[['res_M0', 'res_M1', 'res_T']].isna().any().any(), 'a path is missing its cross-fitted residual'


def save(df, name):
    df.to_csv(TABLES / name, index=False, float_format='%.6g')


RESULT = dict(mode=TAG, months=[MONTH_STR[0], MONTH_STR[-1]], findings={}, tables={}, figures={})

# ----------------------------------------------------------------------------------------------------------------
# Software checks and coverage
# ----------------------------------------------------------------------------------------------------------------
hline('SOFTWARE CHECKS AND COVERAGE (not findings)')
say(f'Identity: sum_g x_ig equals the window-B trailing payoff per MWh (constraint-by-constraint route), max abs error over '
    f'{len(CASES)} cases and all kept paths = {tmax_err:.2e} (asserted < {IDENTITY_TOL:g})')
say('G (profit_per_mwh) and ClearingPrice are identical within a (Class, Source, Sink) path in every case (asserted in lib.class_paths).')
say(f'Lock: {"--final run" if args.final else "FINAL_HOLDOUT unset; HoldoutLocked verified at the start; no 2025 data read"}.')
rank_def = int(SL.groupby(['month', 'cls', 'spec', 'model']).rank_deficient.max().sum())
say(f'Rank-deficient regression designs (all specs, models, cases): {rank_def}')
say(f'Kept-MW share (paths with both endpoints in B nodes): mean {CASES.kept_mw_share.mean():.3f}, '
    f'min {CASES.kept_mw_share.min():.3f}; paths per case mean {CASES.n_paths.mean():,.0f}')
say(f'Mean listed share of the m-1 auction marginal cost (any tier): {CASES.n_listed_mc_share.mean():.3f}; '
    f'mean listed devices {CASES.n_listed_devices.mean():.0f}')
say(f'Window-ID counts per case: {CASES.n_window_ids.mean():.0f}; corr(sum_g x_g, window-mean MCC difference) mean '
    f'{CASES.corr_sum_trailing_window_mcc.mean():.4f} (the identity of INSIGHTS I1; sum x is the trailing average payoff)')
wins_tot = WINS[WINS.variant == 'prev'].drop(columns=['month', 'cls', 'variant']).sum()
say('Winsorized values, primary groups, all cases (1st/99th percentile within month x class):\n' + wins_tot.to_string())
save(CASES, 'coverage_by_case.csv')
save(WINS, 'winsorization_counts.csv')
save(SL, 'slopes_monthly_all.csv')
RESULT['software_checks'] = dict(
    sum_x_equals_trailing_payoff_max_abs_error=float(tmax_err), tolerance=IDENTITY_TOL,
    G_and_price_identical_within_path='asserted in every case', rank_deficient_designs=rank_def,
    lock_check=('--final run: FINAL_HOLDOUT=1, 2025 read only because --final was given' if args.final else
                '2025 not read: load_awards(2025-01) raised HoldoutLocked at the start and FINAL_HOLDOUT is unset'),
    holdout_locked_run=(not args.final),
    kept_mw_share_mean=float(CASES.kept_mw_share.mean()), kept_mw_share_min=float(CASES.kept_mw_share.min()),
    winsorized_values_primary=wins_tot.astype(int).to_dict(),
    mean_corr_sum_x_with_window_mean_mcc=float(CASES.corr_sum_trailing_window_mcc.mean()))


# ----------------------------------------------------------------------------------------------------------------
# Monthly factor-return series
# ----------------------------------------------------------------------------------------------------------------
def series(spec, model, term, cls=None, months=None):
    """Monthly slope series (index month string). cls=None gives the mean of the two class slopes in each month."""
    d = SL[(SL.spec == spec) & (SL.model == model) & (SL.term == term)]
    wide = d.pivot(index='month', columns='cls', values='coef').reindex(MONTH_STR if months is None else months)
    s = wide.mean(axis=1) if cls is None else wide[cls]
    return s.dropna()


def tstat(s):
    mean, t, p = lib.hac_mean(s.to_numpy(), s.index)
    return dict(mean=mean, hac_t=t, p=p, months=len(s), share_pos=float((s > 0).mean()))


HALVES = {'2021-22': [m for m in DEV_STR if m[:4] in ('2021', '2022')], '2023-24': [m for m in DEV_STR if m[:4] in ('2023', '2024')]}

# ----------------------------------------------------------------------------------------------------------------
# Primary test
# ----------------------------------------------------------------------------------------------------------------
hline('PRIMARY: d_t = f_R,t - f_L,t (M1), mean of the two classes per month; PASS rule from the frozen spec')


def contrast(spec, model, cls=None, months=None):
    return series(spec, model, 'x_OMITREC', cls, months) - series(spec, model, 'x_LISTED', cls, months)


d_all = contrast('primary', 'M1')
d_dev = d_all.loc[DEV_STR]
prim = tstat(d_dev)
half = {k: tstat(d_dev.loc[v]) for k, v in HALVES.items()}
j_dev = contrast('primary', 'J').loc[DEV_STR]
joint = tstat(j_dev)
crit = dict(
    mean_pos_and_t=bool(prim['mean'] > 0 and prim['hac_t'] >= PASS['t_main']),
    share_pos=bool(prim['share_pos'] >= PASS['share_pos']),
    halves=bool(all(h['mean'] > 0 and h['hac_t'] >= PASS['t_half'] for h in half.values())),
    joint=bool(joint['mean'] > 0 and joint['hac_t'] >= PASS['t_joint']))
PRIMARY_PASS = all(crit.values())
say(f"mean d = {prim['mean']:.4f}  NW t = {prim['hac_t']:.2f}  (n={prim['months']})   need mean>0 and t >= {PASS['t_main']}  -> {crit['mean_pos_and_t']}")
say(f"share of months d_t > 0 = {prim['share_pos']:.3f}   need >= {PASS['share_pos']}  -> {crit['share_pos']}")
for k, h in half.items():
    say(f"half {k}: mean {h['mean']:.4f}  t {h['hac_t']:.2f}  share>0 {h['share_pos']:.2f}   (need mean>0, t >= {PASS['t_half']})")
say(f"halves criterion -> {crit['halves']}")
say(f"joint model J: contrast f_R - f_L mean {joint['mean']:.4f}  NW t {joint['hac_t']:.2f}   need t >= {PASS['t_joint']} -> {crit['joint']}")
say(f'PRIMARY PASS = {PRIMARY_PASS}   (criteria: {crit})')
prim_by_class = {}
for cls in CLASSES:
    prim_by_class[cls] = tstat(contrast('primary', 'M1', cls).loc[DEV_STR])
    say(f"  class {cls}: mean {prim_by_class[cls]['mean']:.4f} t {prim_by_class[cls]['hac_t']:.2f} share>0 {prim_by_class[cls]['share_pos']:.2f}")
dmon = pd.DataFrame({'d_t': d_all, 'd_J': contrast('primary', 'J')})
for cls in CLASSES:
    dmon['d_' + cls] = contrast('primary', 'M1', cls)
    for f in FACTORS:
        dmon[f'{SHORT[f]}_{cls}'] = series('primary', 'M1', f, cls)
dmon.index.name = 'month'
save(dmon.reset_index(), 'primary_d_monthly.csv')
primary_table = pd.DataFrame([dict(statistic='d (M1), both classes', period='2021-2024', **prim),
                              *[dict(statistic='d (M1), both classes', period=k, **v) for k, v in half.items()],
                              dict(statistic='J contrast f_R - f_L', period='2021-2024', **joint),
                              *[dict(statistic=f'd (M1), {c}', period='2021-2024', **v) for c, v in prim_by_class.items()]])
primary_table['threshold'] = ['mean>0, t>=2.5; share>=0.55', 'mean>0, t>=1.0', 'mean>0, t>=1.0', 'mean>0, t>=2.0', '', '']
save(primary_table, 'primary_test.csv')
RESULT['tables']['primary'] = ['tables/primary_test.csv', 'tables/primary_d_monthly.csv']
RESULT['findings']['primary'] = dict(
    statistic='d_t = f_R,t - f_L,t from M1, averaged over Peak and Off-peak within a month; mean over 48 months, Newey-West(3) t',
    mean_d=prim['mean'], hac_t=prim['hac_t'], share_months_positive=prim['share_pos'], months=prim['months'],
    half_2021_22=half['2021-22'], half_2023_24=half['2023-24'], joint_contrast=joint, criteria=crit, PASS=PRIMARY_PASS,
    table='tables/primary_test.csv')
if args.final:
    hold = [m for m in MONTH_STR if m not in DEV_STR]
    RESULT['findings']['primary']['holdout_2025_only'] = tstat(d_all.loc[hold])
    RESULT['findings']['primary']['dev_plus_2025'] = tstat(d_all)

# ----------------------------------------------------------------------------------------------------------------
# Premia
# ----------------------------------------------------------------------------------------------------------------
hline('PREMIA: time-series mean of the monthly cross-sectional slopes, NW(3) t; units $/MWh of profit per $/MWh of loading')


def premia_table(spec, model, terms, months=None, label=None):
    rows = []
    for term in terms:
        for cls in list(CLASSES) + ['Both (mean of classes)']:
            s = series(spec, model, term, None if cls.startswith('Both') else cls, months)
            if months is None:
                s = s.loc[DEV_STR]
            rows.append(dict(spec=label or spec, model=model, term=term, factor=SHORT.get(term, term), cls=cls, **tstat(s)))
    t = pd.DataFrame(rows)
    one = t.cls.isin(CLASSES)
    t.loc[one, 'bh_q_family'] = bh(t.loc[one, 'p'].to_numpy())
    t.loc[~one, 'bh_q_both_extra'] = bh(t.loc[~one, 'p'].to_numpy())
    sds = []
    for _, r in t.iterrows():
        ser = series(spec, model, r.term, None if r.cls.startswith('Both') else r.cls, months)
        sds.append(ser.loc[DEV_STR].std() if months is None else ser.std())
    t['sd_monthly'] = sds
    t['sharpe_annualized'] = t['mean'] / t.sd_monthly * np.sqrt(12)
    t['se'] = (t['mean'] / t.hac_t).abs()
    t['ci95_lo'], t['ci95_hi'] = t['mean'] - 1.96 * t.se, t['mean'] + 1.96 * t.se
    return t


PREM_M1 = premia_table('primary', 'M1', FACTORS)
PREM_T = premia_table('primary', 'T', ['x_RECENT', 'x_OLD'])
PREM_J = premia_table('primary', 'J', FACTORS + ['x_RECENT', 'x_OLD'])
PREM = pd.concat([PREM_M1, PREM_T, PREM_J], ignore_index=True)
say('M1 (BH over 3 premia x 2 classes = 6 tests; "Both" rows have their own extra BH over 3):')
say(PREM_M1.drop(columns=['spec', 'model', 'se']).to_string(index=False))
say('T time-split benchmark, no network, no auction (BH over 2 premia x 2 classes = 4 tests):')
say(PREM_T.drop(columns=['spec', 'model', 'se']).to_string(index=False))
say('J joint model:')
say(PREM_J.drop(columns=['spec', 'model', 'se']).to_string(index=False))
save(PREM, 'premia.csv')
fit_stats = SL[SL.spec.eq('primary')].drop_duplicates(['month', 'cls', 'model'])
r2_tab = fit_stats.groupby('model').r2.mean()
say('Mean weighted cross-sectional R2 by model:\n' + r2_tab.to_string())
save(r2_tab.rename('mean_weighted_R2').reset_index(), 'cross_section_r2.csv')

# controls: the monthly intercept is the market-level return (profit of a zero-loading, zero-price path) and p is the price slope
PREM_CTRL = premia_table('primary', 'M1', ['const', 'p'])
PREM_CTRL['factor'] = PREM_CTRL.term.map({'const': 'a (intercept = market level)', 'p': 'c (price slope)'})
say('Controls in M1 (intercept = the market-level return; there is no separate MKT regressor, it is not identified next to the intercept):')
say(PREM_CTRL.drop(columns=['spec', 'model', 'se', 'term']).to_string(index=False))
save(PREM_CTRL, 'premia_controls.csv')

# factor-mimicking portfolios: weights h = W X (X'WX)^-1 e_g, return = sum h G = slope (asserted), gross weight = sum |h|
pf = PORT[PORT.term.isin(FACTORS)].copy()
pf_rows = []
for term in FACTORS:
    g = pf[pf.term == term]
    wide = g.pivot(index='month', columns='cls', values='ret_per_gross').reindex(DEV_STR)
    ser = wide.mean(axis=1)
    st = tstat(ser)
    pf_rows.append(dict(factor=SHORT[term], mean_slope_both=series('primary', 'M1', term).loc[DEV_STR].mean(),
                        mean_gross_weight=g.gross_weight.mean(), median_gross_weight=g.gross_weight.median(),
                        mean_long_share_of_gross=g.long_share.mean(), mean_top1pct_paths_share_of_gross=g.top1pct_paths_share_gross.mean(),
                        mean_return_per_unit_gross=st['mean'], hac_t_per_unit_gross=st['hac_t'], share_pos=st['share_pos']))
PORT_SUM = pd.DataFrame(pf_rows)
say('Factor-mimicking portfolios of M1 (asserted: unit exposure to own loading, zero to the others, price, intercept; return = slope).')
say('Return per unit gross weight = slope / sum|h|: profit $/MWh per MW of gross position. No capacity, clearing-cost, fee or collateral treatment:')
say(PORT_SUM.to_string(index=False))
save(PORT_SUM, 'E_factor_portfolios.csv')
save(PORT, 'E_factor_portfolios_monthly.csv')

# J collinearity
cs = COLL[COLL.month.isin(DEV_STR)].drop(columns=['month', 'cls'])
COLL_SUM = pd.DataFrame(dict(regressor=[c[3:] for c in cs.columns], mean_R2_on_other_four=cs.mean().to_numpy(), min=cs.min().to_numpy(),
                             max=cs.max().to_numpy(), mean_VIF=(1 / (1 - cs)).mean().to_numpy()))
say('Collinearity inside J: weighted R2 of each regressor on the other four (+ constant), over class-months:')
say(COLL_SUM.to_string(index=False))
save(COLL_SUM, 'J_collinearity.csv')
RESULT['tables']['premia'] = ['tables/premia.csv', 'tables/cross_section_r2.csv', 'tables/slopes_monthly_all.csv']
RESULT['findings']['premia'] = {f"{r.factor}|{r.model}|{r.cls}": dict(mean=r['mean'], hac_t=r.hac_t, bh_q=(r.bh_q_family if r.cls in CLASSES else r.bh_q_both_extra))
                                 for _, r in PREM.iterrows() if r.model in ('M1', 'T')}
RESULT['findings']['mean_weighted_cross_section_R2'] = r2_tab.to_dict()

# ----------------------------------------------------------------------------------------------------------------
# (A) Cross-fitted path alphas
# ----------------------------------------------------------------------------------------------------------------
hline('(A) PRICING RESTRICTION: cross-fitted path alphas, M0 (price only) vs M1 (network) vs T (time split)')
PF['key'] = PF.cls + '|' + PF.Source + '|' + PF.Sink


def alpha_tables(sub, min_months=1):
    """Path alphas (mean held-out residual, NW t) and the M0 / M1 / T summary for the rows in `sub`."""
    sub = sub.sort_values(['key', 'tidx'])
    starts = np.flatnonzero(np.r_[True, sub.key.to_numpy()[1:] != sub.key.to_numpy()[:-1]])
    ends = np.r_[starts[1:], len(sub)]
    month_arr, key_arr, cls_arr = sub.month.to_numpy(), sub.key.to_numpy(), sub.cls.to_numpy()
    res_arr = {m: sub['res_' + m].to_numpy() for m in ('M0', 'M1', 'T')}
    rows = []
    for s_, e_ in zip(starts, ends):
        if e_ - s_ < min_months:
            continue
        row = dict(key=key_arr[s_], cls=cls_arr[s_], months=e_ - s_)
        for m, vals in res_arr.items():
            mean, t, p = lib.hac_mean(vals[s_:e_], month_arr[s_:e_])
            row.update({f'alpha_{m}': mean, f't_{m}': t, f'p_{m}': p})
        rows.append(row)
    PA_ = pd.DataFrame(rows)
    out = []
    for label, g in [('Both', PA_)] + [(c, PA_[PA_.cls == c]) for c in CLASSES]:
        row = dict(group=label, paths=len(g))
        for m in ('M0', 'M1', 'T'):
            row[f'mean_abs_alpha_{m}'] = g[f'alpha_{m}'].abs().mean()
            row[f'share_abs_t_gt2_{m}'] = (g[f't_{m}'].abs() > 2).mean()
            ok = g[f'p_{m}'].notna()
            row[f'share_BH10_{m}'] = (bh(g.loc[ok, f'p_{m}'].to_numpy()) <= BH_LEVEL).mean()
            row[f'n_t_undefined_{m}'] = int((~ok).sum())
        row['change_M1_vs_M0'] = row['mean_abs_alpha_M1'] / row['mean_abs_alpha_M0'] - 1
        row['change_T_vs_M0'] = row['mean_abs_alpha_T'] / row['mean_abs_alpha_M0'] - 1
        row['pass_M1_falls_10pct'] = bool(row['change_M1_vs_M0'] <= -PASS['alpha_fall'])
        out.append(row)
    return PA_, pd.DataFrame(out)


counts = PF.groupby('key').size()
keep_keys = counts[counts >= MIN_PATH_MONTHS].index
sub = PF[PF.key.isin(keep_keys)]
say(f'Paths present in >= {MIN_PATH_MONTHS} of {len(MONTHS)} months: {len(keep_keys)} of {len(counts)} '
    f'({sub.MW.sum() / PF.MW.sum():.1%} of MW-months). NOTE: presence in all months uses future information (spec-mandated sample).')
PA, A = alpha_tables(sub)
PA.to_csv(WORK / 'A_path_alphas.csv', index=False)
say(A.T.to_string())
say('Alpha = mean held-out residual of a path over its months, in $/MWh (winsorized G); cross-fit trains on paths touching neither endpoint '
    'bucket of the held-out pair (pricing.fold buckets, 15 pairs); NW(3) t from the monthly residual series; BH 10% within model and group. '
    'Training uses current-month profits, so this is a pricing restriction check on a retrospective cross-section, not a forecast.')

# (A-ex-ante sample) sensitivity: select paths on information from 2021-22 only (present in >= 12 of the 24 months), then measure
# alphas on 2023-24 residuals only (>= 12 months each). The sample no longer uses future presence.
SEL_END = '2022-12'
c1 = PF[PF.month <= SEL_END].groupby('key').size()
keys1 = c1[c1 >= MIN_PATH_MONTHS // 2].index
sub2 = PF[PF.key.isin(keys1) & (PF.month > SEL_END)]
PA2, A2 = alpha_tables(sub2, min_months=MIN_PATH_MONTHS // 2)
say(f'(A) ex-ante sample sensitivity: paths present in >= {MIN_PATH_MONTHS // 2} of the 24 months of 2021-22, alphas from 2023-24 residuals '
    f'(>= {MIN_PATH_MONTHS // 2} months): {len(PA2)} paths')
say(A2.T.to_string())
save(A2, 'A_alpha_summary_exante_sample.csv')
save(A, 'A_alpha_summary.csv')
RESULT['tables']['A'] = ['tables/A_alpha_summary.csv', 'tables/A_alpha_summary_exante_sample.csv']
RESULT['findings']['A_alpha'] = {k: (bool(v) if isinstance(v, (bool, np.bool_)) else (v if isinstance(v, str) else float(v)))
                                 for k, v in A.iloc[0].items()} | dict(table='tables/A_alpha_summary.csv')
RESULT['findings']['A_alpha_exante_sample'] = {k: (bool(v) if isinstance(v, (bool, np.bool_)) else (v if isinstance(v, str) else float(v)))
                                               for k, v in A2.iloc[0].items()} | dict(table='tables/A_alpha_summary_exante_sample.csv')

# ----------------------------------------------------------------------------------------------------------------
# (B) Out-of-sample expected profit and the sorted portfolio
# ----------------------------------------------------------------------------------------------------------------
hline('(B) OUT-OF-SAMPLE EXPECTED PROFIT: coefficients = expanding mean of monthly slopes through t-2 (one-month buffer)')
FORECAST = {}
for model in ('M0', 'M1', 'T'):
    for ci, cls in enumerate(CLASSES):
        d = SL[SL.spec.eq('primary') & SL.model.eq(model) & SL.cls.eq(cls)]
        wide = d.pivot(index='month', columns='term', values='coef').reindex(MONTH_STR)[lib.MODEL_TERMS[model]]
        FORECAST[(model, ci)] = wide.expanding().mean().shift(2)     # row t = mean of slopes of months <= t-2
oos = PF[PF.month >= str(OOS_START)].copy()
for model in ('M0', 'M1', 'T'):
    pred = np.full(len(oos), np.nan)
    for (month, ci), idx in oos.groupby(['month', 'cidx']).indices.items():
        coef = FORECAST[(model, ci)].loc[month].to_numpy(float)
        assert not np.isnan(coef).any(), (model, month)
        pred[idx] = lib.design(oos.iloc[idx], model) @ coef
    oos['pred_' + model] = pred
oos['pred_diff'] = oos.pred_M1 - oos.pred_M0

# honest benchmark: constant forecast = expanding mean (through t-2, same buffer) of the class's monthly MW-weighted mean profit
BENCH = {}
for ci, cls in enumerate(CLASSES):
    sel_c = PF[PF.cls == cls]
    for col, key in (('G', 'wins'), ('G_raw', 'raw')):
        mm = pd.Series({mo: np.average(g[col], weights=g.MW) for mo, g in sel_c.groupby('month')}).reindex(MONTH_STR)
        BENCH[(key, ci)] = mm.expanding().mean().shift(2)
for key in ('wins', 'raw'):
    arr = np.full(len(oos), np.nan)
    for (month, ci), idx in oos.groupby(['month', 'cidx']).indices.items():
        arr[idx] = BENCH[(key, ci)].loc[month]
    assert not np.isnan(arr).any()
    oos['bench_' + key] = arr


def wr2(y, f, w, center=None):
    """1 - SSE(model) / SSE(constant `center`). center=None uses the pooled evaluation-sample mean (an oracle constant that
    uses future outcomes); pass the expanding historical mean for an honest benchmark."""
    center = np.average(y, weights=w) if center is None else center
    return 1 - (w * (y - f) ** 2).sum() / (w * (y - center) ** 2).sum()


def wcorr2(y, f, w):
    my, mf = np.average(y, weights=w), np.average(f, weights=w)
    cov = (w * (y - my) * (f - mf)).sum()
    return cov ** 2 / ((w * (y - my) ** 2).sum() * (w * (f - mf) ** 2).sum())


rows = []
for scope, sel in [('all', slice(None))] + [(str(y), oos.month.str[:4] == str(y)) for y in sorted(set(oos.month.str[:4]))] + \
        [(c, oos.cls == c) for c in CLASSES]:
    g = oos[sel] if not isinstance(sel, slice) else oos
    w = g.MW.to_numpy(float)
    for model in ('M0', 'M1', 'T'):
        rows.append(dict(scope=scope, model=model, n=len(g),
                         R2_oos_vs_expanding_mean_winsG=wr2(g.G.to_numpy(), g['pred_' + model].to_numpy(), w, g.bench_wins.to_numpy()),
                         R2_oos_vs_expanding_mean_rawG=wr2(g.G_raw.to_numpy(), g['pred_' + model].to_numpy(), w, g.bench_raw.to_numpy()),
                         R2_oos_vs_pooled_sample_mean_winsG_oracle=wr2(g.G.to_numpy(), g['pred_' + model].to_numpy(), w),
                         R2_oos_vs_pooled_sample_mean_rawG_oracle=wr2(g.G_raw.to_numpy(), g['pred_' + model].to_numpy(), w),
                         corr2_winsorizedG=wcorr2(g.G.to_numpy(), g['pred_' + model].to_numpy(), w)))
OOS_R2 = pd.DataFrame(rows)
say('OOS R2 columns: "vs_expanding_mean" benchmarks against the expanding historical mean of profit through t-2 (honest, headline); '
    '"oracle" benchmarks against the pooled 2022-24 sample mean, which uses future outcomes and is shown only for comparison.')
say(OOS_R2.to_string(index=False))
# monthly gain of M1 over M0 in squared error, as a share of the month's total variation (mean of classes), NW t
gain_rows = []
for (month, ci), g in oos.groupby(['month', 'cidx']):
    w, y = g.MW.to_numpy(float), g.G.to_numpy()
    sst = (w * (y - np.average(y, weights=w)) ** 2).sum()
    gain_rows.append(dict(month=month, cidx=ci, gain_M1_vs_M0=((w * (y - g.pred_M0) ** 2).sum() - (w * (y - g.pred_M1) ** 2).sum()) / sst,
                          gain_T_vs_M0=((w * (y - g.pred_M0) ** 2).sum() - (w * (y - g.pred_T) ** 2).sum()) / sst))
gain = pd.DataFrame(gain_rows).groupby('month')[['gain_M1_vs_M0', 'gain_T_vs_M0']].mean()
gain_stats = {c: tstat(gain[c]) for c in gain.columns}
for c, v in gain_stats.items():
    say(f"monthly SSE gain {c}: mean {v['mean']:.4f} NW t {v['hac_t']:.2f} share>0 {v['share_pos']:.2f}")
save(OOS_R2, 'B_oos_r2.csv')
save(gain.reset_index(), 'B_monthly_sse_gain.csv')

# sorted portfolio: per (month, class) quintiles of the network's extra predicted profit (M1 - M0 prediction)
sort_rows, q_rows = [], []
for (month, ci), g in oos.groupby(['month', 'cidx']):
    q = pd.qcut(g.pred_diff.rank(method='first'), 5, labels=False)
    w = g.MW.to_numpy(float)
    rec = dict(month=month, cls=CLASSES[ci])
    for qi in range(5):
        sel = (q == qi).to_numpy()
        rec[f'q{qi + 1}_G'] = np.average(g.G.to_numpy()[sel], weights=w[sel])
        rec[f'q{qi + 1}_Graw'] = np.average(g.G_raw.to_numpy()[sel], weights=w[sel])
        rec[f'q{qi + 1}_mean_pred_diff'] = np.average(g.pred_diff.to_numpy()[sel], weights=w[sel])
    rec['top_minus_bottom'] = rec['q5_G'] - rec['q1_G']
    rec['top_minus_bottom_rawG'] = rec['q5_Graw'] - rec['q1_Graw']
    sort_rows.append(rec)
SORT = pd.DataFrame(sort_rows)
SORT_M = SORT.groupby('month')[['top_minus_bottom', 'top_minus_bottom_rawG'] + [f'q{i}_G' for i in range(1, 6)]].mean()
SORT_M['cum_top_minus_bottom'] = SORT_M.top_minus_bottom.cumsum()
save(SORT, 'B_sorted_quintiles_by_class_month.csv')
save(SORT_M.reset_index(), 'B_sorted_monthly.csv')
mids = sorted(SORT_M.index)
first_half, second_half = mids[:len(mids) // 2], mids[len(mids) // 2:]
sort_summary = [dict(sample='all OOS months', **tstat(SORT_M.top_minus_bottom)),
                dict(sample=f'half 1 ({first_half[0]}..{first_half[-1]})', **tstat(SORT_M.top_minus_bottom.loc[first_half])),
                dict(sample=f'half 2 ({second_half[0]}..{second_half[-1]})', **tstat(SORT_M.top_minus_bottom.loc[second_half]))]
for yr in sorted({m[:4] for m in mids}):
    sub_m = [m for m in mids if m[:4] == yr]
    sort_summary.append(dict(sample=yr, **tstat(SORT_M.top_minus_bottom.loc[sub_m])))
for cls in CLASSES:
    s = SORT[SORT.cls == cls].set_index('month').top_minus_bottom
    sort_summary.append(dict(sample=f'class {cls}', **tstat(s)))
sort_summary.append(dict(sample='all OOS months, raw (unwinsorized) G', **tstat(SORT_M.top_minus_bottom_rawG)))
SORT_SUM = pd.DataFrame(sort_summary)
say('Sorted portfolio: top minus bottom quintile of (M1 - M0 predicted profit), MW-weighted mean G, $/MWh, mean of the two classes per month')
say(SORT_SUM.to_string(index=False))
say('Quintile mean G (winsorized), $/MWh:\n' + SORT_M[[f'q{i}_G' for i in range(1, 6)]].mean().to_string())
save(SORT_SUM, 'B_sort_summary.csv')
save(SORT_M[[f'q{i}_G' for i in range(1, 6)]].mean().rename('mean_G').reset_index().rename(columns={'index': 'quintile'}), 'B_quintile_means.csv')
RESULT['tables']['B'] = ['tables/B_oos_r2.csv', 'tables/B_sort_summary.csv', 'tables/B_sorted_monthly.csv', 'tables/B_quintile_means.csv',
                         'tables/B_monthly_sse_gain.csv']
allr2 = OOS_R2[OOS_R2.scope == 'all'].set_index('model')
RESULT['findings']['B_oos'] = dict(
    R2_vs_expanding_mean_winsorizedG={m: float(allr2.loc[m, 'R2_oos_vs_expanding_mean_winsG']) for m in allr2.index},
    R2_vs_expanding_mean_rawG={m: float(allr2.loc[m, 'R2_oos_vs_expanding_mean_rawG']) for m in allr2.index},
    R2_vs_pooled_sample_mean_oracle_winsorizedG={m: float(allr2.loc[m, 'R2_oos_vs_pooled_sample_mean_winsG_oracle']) for m in allr2.index},
    monthly_SSE_gain=gain_stats, sorted_top_minus_bottom=SORT_SUM.iloc[0].to_dict(),
    sorted_halves=[SORT_SUM.iloc[1].to_dict(), SORT_SUM.iloc[2].to_dict()],
    table='tables/B_oos_r2.csv, tables/B_sort_summary.csv')

# ----------------------------------------------------------------------------------------------------------------
# (C) Interpretation table
# ----------------------------------------------------------------------------------------------------------------
hline('(C) INTERPRETATION: which constraints sit in OMIT-RECENT, and does the m auction catch up (listed-now)?')
n_cases = len(DEV_STR) * len(CLASSES)
omit_dev = OMIT[OMIT.month.isin(DEV_STR)].copy()
omit_dev['abs_usd'] = omit_dev.usd.abs()
omit_dev['is_peak'] = (omit_dev.cls == 'Peak').astype(int)
grp = omit_dev.groupby('cid')
top = pd.DataFrame(dict(total_abs_usd=grp.abs_usd.sum(), mean_abs_usd_over_all_cases=grp.abs_usd.sum() / n_cases,
                        mean_abs_usd_when_omitted=grp.abs_usd.mean(), class_months_omitted=grp.size(),
                        months_omitted_peak=grp.is_peak.sum(),
                        months_omitted_offpeak=grp.size() - grp.is_peak.sum(),
                        share_listed_now_when_omitted=grp.listed_now.mean(),
                        mean_signed_usd_when_omitted=grp.usd.mean())).sort_values('mean_abs_usd_over_all_cases', ascending=False)
table_names = BOOK._modal(BOOK.recs[BOOK.recs.mo <= DEV_STR[-1]])
top15 = top.head(15).copy()
top15['name'] = table_names['Constraint Name'].reindex(top15.index).fillna('').to_numpy()
branch = table_names['Branch'].reindex(top15.index)
top15['branch'] = branch.fillna('').to_numpy()
# owner area: the control areas in the branch field's last parenthesis, '(LN/WAUE/MDU)' -> 'WAUE/MDU'
top15['owner_area'] = [(re.findall(r'\(([^)]*)\)\s*$', b) or [''])[0].split('/', 1)[-1] for b in top15.branch]
top15 = top15.reset_index(names='constraint_id')
say(top15.drop(columns=['total_abs_usd']).to_string(index=False))
save(top15, 'C_top15_omit_recent.csv')
save(top.reset_index(names='constraint_id').head(200), 'C_omit_recent_top200.csv')
omit_dev['abs_lam'] = omit_dev.lamH.abs()
catch = []
for label, sel in [('Both', omit_dev), *[(c, omit_dev[omit_dev.cls == c]) for c in CLASSES],
                   *[(y, omit_dev[omit_dev.month.str[:4] == y]) for y in sorted(set(omit_dev.month.str[:4]))]]:
    catch.append(dict(sample=label, n_constraint_cases=len(sel), share_lamH_mass_listed_now=(sel.abs_lam * sel.listed_now).sum() / sel.abs_lam.sum(),
                      share_exposure_dollars_listed_now=(sel.abs_usd * sel.listed_now).sum() / sel.abs_usd.sum(),
                      share_ids_listed_now=sel.listed_now.mean()))
CATCH = pd.DataFrame(catch)
say('Share of OMIT-RECENT mass that the m auction DID list (listed-now; not ex ante, the m auction is published after clearing):')
say(CATCH.to_string(index=False))
save(CATCH, 'C_catch_up.csv')
gm = GROUPS_DF[GROUPS_DF.month.isin(DEV_STR)].groupby('group')[['n_ids', 'abs_lamH']].sum()
gm['share_abs_lamH'] = gm.abs_lamH / gm.abs_lamH.sum()
say('Window constraint IDs and |lamH| mass by group (sum over class-months):\n' + gm.to_string())
save(gm.reset_index(), 'C_group_mass.csv')
RESULT['tables']['C'] = ['tables/C_top15_omit_recent.csv', 'tables/C_catch_up.csv', 'tables/C_group_mass.csv']
RESULT['findings']['C_catch_up'] = CATCH.iloc[0].to_dict() | dict(table='tables/C_catch_up.csv')

# ----------------------------------------------------------------------------------------------------------------
# (D) Diagnostics
# ----------------------------------------------------------------------------------------------------------------
hline('(D) DIAGNOSTICS')
cd = CASES[CASES.month.isin(DEV_STR)]
d1 = cd.groupby('month')[['corr_L_R', 'corr_L_O', 'corr_R_O']].mean()
d1_tab = pd.DataFrame([dict(pair=k.replace('corr_', ''), mean_monthly_corr=d1[k].mean(), min=d1[k].min(), max=d1[k].max()) for k in d1.columns])
shares = cd[[c for c in cd.columns if c.startswith('share_abs_')]].mean().rename_axis('loading').rename('mean_share_of_sum_abs_x').reset_index()
say('D1 cross-sectional correlations of the (winsorized) loadings, mean of Peak/Off-peak within a month, then over months:')
say(d1_tab.to_string(index=False))
say('D1 share of MW-weighted sum |x| by group (mean over class-months):\n' + shares.to_string(index=False))
save(d1.reset_index(), 'D1_loading_correlations_monthly.csv')
save(d1_tab, 'D1_loading_correlations.csv')
save(shares, 'D1_loading_shares.csv')

STALE_MONTHS = [m for m in DEV_STR if pd.Period(m, freq='M') - STALE_LAG >= pd.Period('2020-12', freq='M')]
variants = [('primary (MW weights)', 'primary', DEV_STR), ('D2 equal weights', 'equal_weight', DEV_STR),
            ('D3 stale m-7 list', 'stale_m7', STALE_MONTHS), ('primary on the D3 months (m>=2021-07)', 'primary', STALE_MONTHS),
            ('D4 listed-now groups (NOT ex ante)', 'listed_now', DEV_STR),
            ('D7 ID-level list (no family expansion)', 'strict_id_list', DEV_STR)]
rows = []
for label, spec, months in variants:
    for cls in list(CLASSES) + ['Both']:
        sel = None if cls == 'Both' else cls
        row = dict(variant=label, cls=cls)
        for f in FACTORS:
            s = series(spec, 'M1', f, sel, months)
            st = tstat(s)
            row[SHORT[f]], row['t_' + SHORT[f]] = st['mean'], st['hac_t']
        dd = contrast(spec, 'M1', sel, months)
        st = tstat(dd)
        row.update(d=st['mean'], t_d=st['hac_t'], share_d_pos=st['share_pos'], months=st['months'])
        rows.append(row)
DVAR = pd.DataFrame(rows)
say('Premia and d under variant definitions (D2, D3, D4, D5 = the class rows):')
say(DVAR.to_string(index=False))
save(DVAR, 'D_variants_and_class_split.csv')

# D6: isolate the auction's own choice. LISTED is split by recent binding; f_R - f_LISTREC compares two recently binding groups.
d6_terms = ['x_LISTREC', 'x_LISTOLD', 'x_OMITREC', 'x_OMITOLD']
D6_NAMES = {'x_LISTREC': 'f_LR', 'x_LISTOLD': 'f_LO', 'x_OMITREC': 'f_R', 'x_OMITOLD': 'f_O'}
d6_rows = []
for term in d6_terms:
    for cls in list(CLASSES) + ['Both']:
        st = tstat(series('d6_listed_split', 'M2', term, None if cls == 'Both' else cls).loc[DEV_STR])
        d6_rows.append(dict(item=D6_NAMES[term], cls=cls, **st))
d6_contrast = {}
for cls in list(CLASSES) + ['Both']:
    sel_c = None if cls == 'Both' else cls
    dd6 = (series('d6_listed_split', 'M2', 'x_OMITREC', sel_c) - series('d6_listed_split', 'M2', 'x_LISTREC', sel_c)).loc[DEV_STR]
    d6_contrast[cls] = dd6
    d6_rows.append(dict(item='f_R - f_LR (both recently binding; differ only in being listed)', cls=cls, **tstat(dd6)))
for k, v in HALVES.items():
    d6_rows.append(dict(item=f'f_R - f_LR, half {k}', cls='Both', **tstat(d6_contrast['Both'].loc[v])))
D6 = pd.DataFrame(d6_rows)
D6['share_of_listed_lamH_that_is_recent'] = CASES[CASES.month.isin(DEV_STR)].listed_lamH_share_recent.mean()
say('D6 LISTED split by recent binding (M2). f_R - f_LR isolates the auction choice among recently binding constraints:')
say(D6.to_string(index=False))
save(D6, 'D6_listed_split_recent.csv')
RESULT['findings']['D6_listed_recent_vs_omitted_recent'] = {k: v for k, v in D6[D6.item.str.startswith('f_R - f_LR (')].set_index('cls')[['mean', 'hac_t', 'share_pos']].to_dict('index').items()}

# D3 caveat: how much of the stale-list window lamH mass could not be matched because the ID had no name record at m-7
say(f"D3 caveat: mean share of window |lamH| on IDs with no name record at m-7 (they cannot be matched, so they fall in OMIT by construction) "
    f"= {CASES.stale_unknown_id_lamH_share.mean():.3f}; share of listed |lamH| mass that is recently binding (primary list) = {CASES.listed_lamH_share_recent.mean():.3f}")

RESULT['findings']['J_collinearity'] = COLL_SUM.set_index('regressor').to_dict('index')
RESULT['findings']['factor_portfolios'] = PORT_SUM.set_index('factor').to_dict('index')
RESULT['findings']['premia_controls'] = {f"{r.factor}|{r.cls}": dict(mean=r['mean'], hac_t=r.hac_t) for _, r in PREM_CTRL.iterrows()}
RESULT['findings']['stale_list_caveat'] = dict(mean_share_window_lamH_with_no_name_at_m7=float(CASES.stale_unknown_id_lamH_share.mean()))
RESULT['tables']['D'] = ['tables/D6_listed_split_recent.csv', 'tables/J_collinearity.csv', 'tables/E_factor_portfolios.csv', 'tables/premia_controls.csv', 'tables/D1_loading_correlations.csv', 'tables/D1_loading_shares.csv', 'tables/D_variants_and_class_split.csv']
RESULT['findings']['D_variants'] = {f"{r.variant}|{r.cls}": dict(d=r.d, t_d=r.t_d) for _, r in DVAR.iterrows()}

# ----------------------------------------------------------------------------------------------------------------
# Figures
# ----------------------------------------------------------------------------------------------------------------
hline('FIGURES')
import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, GRID = '#191919', '#666666', '#e7e7e7'
COL = {'x_LISTED': '#1757ac', 'x_OMITREC': '#f47230', 'x_OMITOLD': '#84b9f3', 'x_RECENT': '#6a4ce2', 'x_OLD': '#b9a8f0'}
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': '#c2c2c2', 'axes.labelcolor': MUTED, 'xtick.color': MUTED,
                     'ytick.color': MUTED, 'text.color': INK, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6, 'axes.axisbelow': True,
                     'figure.facecolor': 'white', 'axes.facecolor': 'white'})
MINUS = '−'

# F1: premia with 95% intervals
fig, ax = plt.subplots(figsize=(8.4, 4.6))
order = [('M1', 'x_LISTED'), ('M1', 'x_OMITREC'), ('M1', 'x_OMITOLD'), ('T', 'x_RECENT'), ('T', 'x_OLD')]
offsets = {'Peak': -0.22, 'Off-peak': 0.0, 'Both (mean of classes)': 0.22}
marks = {'Peak': ('o', '#8a8a8a'), 'Off-peak': ('s', '#8a8a8a'), 'Both (mean of classes)': ('D', None)}
for cls, off in offsets.items():
    for i, (model, term) in enumerate(order):
        r = PREM[(PREM.model == model) & (PREM.term == term) & (PREM.cls == cls)].iloc[0]
        marker, colour = marks[cls]
        ax.errorbar(i + off, r['mean'], yerr=1.96 * r.se, fmt=marker, color=colour or COL[term], ms=6, mec='white', capsize=3, lw=1.4,
                    label=cls if i == 0 else None)
ax.axhline(0, color='#c2c2c2', lw=0.8)
ax.set_xticks(range(len(order)))
ax.set_xticklabels(['f_L  LISTED', 'f_R  OMIT-RECENT', 'f_O  OMIT-OLD', 'h_R  RECENT\n(time split)', 'h_O  OLD\n(time split)'])
ax.set_ylabel(r'premium: profit \$/MWh per \$/MWh of loading')
ax.set_title(f'Factor premia, mean of monthly slopes with 95% Newey-West intervals ({DEV_STR[0]}..{DEV_STR[-1]})', loc='left', fontsize=10)
ax.legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(FIGS / 'F1_premia.png', dpi=150)
plt.close(fig)

# F2: monthly d_t
fig, ax = plt.subplots(figsize=(10.2, 4.2))
dd = d_dev
ax.bar(range(len(dd)), dd.to_numpy(), color=np.where(dd > 0, COL['x_OMITREC'], COL['x_LISTED']), width=0.8)
ax.axhline(prim['mean'], color=INK, lw=1.4, label=f"mean {prim['mean']:.3f} (NW t {prim['hac_t']:.1f})")
ax.axhline(0, color='#c2c2c2', lw=0.8)
ticks = list(range(0, len(dd), 6))
ax.set_xticks(ticks)
ax.set_xticklabels([dd.index[i] for i in ticks], rotation=0)
ax.set_ylabel('d_t = f_R,t ' + MINUS + ' f_L,t')
ax.set_title('Monthly contrast d_t: OMIT-RECENT minus LISTED factor return (mean of Peak and Off-peak)', loc='left', fontsize=10)
ax.legend(frameon=False, fontsize=9)
fig.tight_layout()
fig.savefig(FIGS / 'F2_d_monthly.png', dpi=150)
plt.close(fig)

# F3: cumulative sorted-portfolio profit
fig, ax = plt.subplots(figsize=(9.2, 4.2))
cum = SORT_M.cum_top_minus_bottom
ax.plot(range(len(cum)), cum.to_numpy(), color=COL['x_OMITREC'], lw=2)
ax.axhline(0, color='#c2c2c2', lw=0.8)
ticks = list(range(0, len(cum), 6))
ax.set_xticks(ticks)
ax.set_xticklabels([cum.index[i] for i in ticks])
ax.set_ylabel('cumulative top ' + MINUS + ' bottom quintile, $/MWh')
v = SORT_SUM.iloc[0]
ax.set_title(f"Sorted portfolio on the network's extra predicted profit (M1 {MINUS} M0): mean {v['mean']:.3f} $/MWh/month, NW t {v.hac_t:.1f}",
             loc='left', fontsize=10)
fig.tight_layout()
fig.savefig(FIGS / 'F3_sorted_cumulative.png', dpi=150)
plt.close(fig)

# F4: one large path, 2024-06 Peak
sel = PF[(PF.month == '2024-06') & (PF.cls == 'Peak')]
big = sel.loc[sel.MW.idxmax()]
wm, wc = pd.Period('2024-06', freq='M'), 'Peak'
bexp = da.window_exposures(wm)
bnodes = pd.Index(np.asarray(bexp['nodes']).astype(str))
bpaths, bH, _ = lib.class_paths(da.load_awards(wm), wc, bnodes)
brow = bpaths[(bpaths.Source == big.Source) & (bpaths.Sink == big.Sink)].iloc[0]
btable, bwin = lib.window_constraints(stats, wm, wc)
bgroup, _ = lib.assign_groups(btable.index, btable.recent.to_numpy(), BOOK.asof(wm - 1), lib.auction_listing(wm - 1, wc, BOOK.asof(wm - 1)))
bid = pd.Series(np.arange(len(bexp['ids'])), index=pd.Index(np.asarray(bexp['ids']).astype(str)))
brows = bid.reindex(btable.index).to_numpy()
bx = lib.loadings(bexp['B'], brows, btable.S.to_numpy() / bwin * bH, bgroup, np.array([brow.si]), np.array([brow.di]), bH)[0]
raw_load = dict(zip(FACTORS, bx))
vals = [('x_LISTED', raw_load['x_LISTED']), ('x_OMITREC', raw_load['x_OMITREC']), ('x_OMITOLD', raw_load['x_OMITOLD'])]
fig, axs = plt.subplots(1, 2, figsize=(10.2, 4.2), gridspec_kw=dict(width_ratios=[3, 2]))
ax = axs[0]
for i, (f, v_) in enumerate(vals):
    ax.bar(i, v_, color=COL[f], width=0.6)
    ax.text(i, v_, f'{v_:.3f}'.replace('-', MINUS), ha='center', va='bottom' if v_ >= 0 else 'top', fontsize=8.5)
ax.set_xticks(range(3))
ax.set_xticklabels(['x_L  LISTED', 'x_R  OMIT-RECENT', 'x_O  OMIT-OLD'])
ax.axhline(0, color='#c2c2c2', lw=0.8)
ax.set_ylabel('loading, $/MWh of historical expected congestion income')
ax.set_title('Ex-ante loadings (raw)', loc='left', fontsize=9.5)
ax = axs[1]
outcomes = [('sum of loadings\n(trailing avg payoff)', sum(v_ for _, v_ in vals), '#8a8a8a'), ('auction price p', brow.p, '#84b9f3'),
            ('realized profit G', brow.G, INK)]
for i, (lab, v_, c_) in enumerate(outcomes):
    ax.bar(i, v_, color=c_, width=0.6)
    ax.text(i, v_, f'{v_:.3f}'.replace('-', MINUS), ha='center', va='bottom' if v_ >= 0 else 'top', fontsize=8.5)
ax.set_xticks(range(3))
ax.set_xticklabels([o[0] for o in outcomes], fontsize=8)
ax.axhline(0, color='#c2c2c2', lw=0.8)
ax.set_ylabel('$/MWh')
ax.set_title('Realized outcome', loc='left', fontsize=9.5)
fig.suptitle(f'{big.Source} to {big.Sink}, 2024-06 Peak, {big.MW:,.0f} MW (largest kept path)', x=0.01, ha='left', fontsize=10)
fig.tight_layout(rect=(0, 0, 1, 0.94))
fig.savefig(FIGS / 'F4_example_path_2024-06_peak.png', dpi=150)
plt.close(fig)
save(pd.DataFrame([dict(Source=big.Source, Sink=big.Sink, MW=big.MW, G=brow.G, p=brow.p,
                        **{f'{f}_raw': raw_load[f] for f in FACTORS}, **{f'{f}_winsorized': big[f] for f in FACTORS},
                        sum_loadings_raw=sum(raw_load.values()))]), 'F4_example_path_data.csv')
RESULT['figures'] = {k: f'figures/{k}' for k in ['F1_premia.png', 'F2_d_monthly.png', 'F3_sorted_cumulative.png', 'F4_example_path_2024-06_peak.png']}
say('figures written:', sorted(p.name for p in FIGS.glob('*.png')))

# ----------------------------------------------------------------------------------------------------------------
# result.json
# ----------------------------------------------------------------------------------------------------------------
RESULT['runtime_minutes'] = (time.time() - T0) / 60
GLOSSARY = {
    'FTR': 'financial transmission right: pays the day-ahead (DA) congestion price difference sink minus source over the delivery hours',
    'target profit G': 'contractual congestion target minus the auction clearing price, per MWh of class hours (profit_per_mwh); not cash profit, not net of fees or collateral. Dollars per MWh. Winsorized at the 1st/99th percentile of each month and class cross-section (the thresholds use that month\'s realized values; predictions never use them)',
    'p': 'auction clearing price of the path divided by the class hours of month m ($/MWh)',
    'loading x_g': 'path exposure to constraint group g, known before the auction: sum over constraints k in g of (shift-factor difference e_ik) x (lamH_k), per MWh ($/MWh). It is a trailing average payment (a window mean of realized payments), not a forecast or an expectation',
    'lamH_k': 'trailing average DA payment of constraint k per class hour over the window m-13..m-2, times the class hours of m; uses no auction information',
    'LISTED': 'window constraints whose branch family appears on the previous month (m-1) published auction binding list (any tier), or whose ID is a Tier-1 ID of that list. Matching is at the branch-family level: one matched contingency lists every constraint on the same branch, so the listed group can be larger than the auction\'s own list (the ID-level variant D7 removes the expansion)',
    'OMIT-RECENT': 'not listed, but binding in at least one class hour in m-4..m-2: recently binding constraints the previous auction omitted',
    'OMIT-OLD': 'not listed, in the window, not binding in m-4..m-2',
    'f_g,t (factor return)': 'slope on loading g in the month-t cross-sectional MW-weighted regression of path profit G on the loadings, controlling for price. Units: $/MWh of profit per $/MWh of loading (dimensionless). It equals the return of a factor-mimicking portfolio with unit exposure to g and zero exposure to the other loadings, price and the intercept (weights built and checked in E_factor_portfolios.csv); no capacity, clearing-cost, fee or collateral treatment is applied, so it is a regression slope, not a tradable return. A value of 0.1 means that a path with 1 $/MWh more trailing payment from group g earned 0.1 $/MWh more profit, other loadings held fixed',
    'premium': 'time-series mean of f_g,t over the 48 months, with a Newey-West (Bartlett, 3 lags) t statistic. Sharpe = mean / monthly standard deviation x sqrt(12), a risk-scaled summary of a regression slope, not a tradable Sharpe ratio',
    'MKT / intercept': 'the frozen spec has no separate market regressor: the monthly intercept of each cross-sectional regression is the market-level profit of a zero-loading, zero-price path, and a separate MKT column would be collinear with it. The intercept premium is reported in premia_controls.csv',
    'd_t': 'f_R,t - f_L,t averaged over the two classes: the primary contrast (positive means omitted-recent exposure earned more than listed exposure)',
    'M0 / M1 / T / J / M2': 'M0: G on price. M1: plus the three network loadings (primary). T: price plus the time-split trailing MCC differences (no network, no auction). J: M1 plus the two time-split regressors. M2 (diagnostic D6): M1 with LISTED split into LISTED-RECENT and LISTED-OLD',
    'x_RECENT / x_OLD': 'path average class MCC difference (sink minus source, $/MWh) over m-4..m-2 / m-13..m-5, from nodal prices only (pure history)',
    'cross-fit / endpoint bucket': 'each endpoint node is assigned to one of 6 buckets (pricing.fold); for each of the 15 bucket pairs, fit on paths whose endpoints touch neither bucket and predict the held-out paths of that pair, so a path never helps price itself',
    'alpha (A)': 'mean held-out residual of a path over its months, in $/MWh of profit. It is a cross-fitted residual of a retrospective cross-sectional model, not a time-series intercept',
    'out-of-sample R2 (B)': 'MW-weighted 1 - SSE(model) / SSE(constant). The constant in the headline columns is the expanding mean of past monthly average profit through t-2 (no future information). Negative means the model forecasts worse than that historical average. The "oracle" columns use the pooled 2022-24 sample mean and are shown only for comparison',
    'sorted portfolio': 'each month and class, quintiles of the network\'s extra predicted profit (M1 minus M0 prediction); the MW-weighted mean G of the top quintile minus the bottom quintile ($/MWh), using coefficients estimated through t-2',
    'BH': 'Benjamini-Hochberg false discovery adjustment (q-values)',
    'listed-now': 'listed by the auction of month m itself; published after clearing, so NOT ex ante (diagnostic only, never in a headline)',
}
HEADLINE = (f"The network-factor hypothesis H1 (omitted-recent constraints earn more than listed ones) is NOT supported: mean d = "
            f"{prim['mean']:.3f} $/MWh per $/MWh of loading, NW t {prim['hac_t']:.2f}, positive in {prim['share_pos']:.1%} of months, "
            f"but 2021-22 only (t {half['2021-22']['hac_t']:.2f}; 2023-24 t {half['2023-24']['hac_t']:.2f}) and not in the joint model "
            f"(t {joint['hac_t']:.2f}). The contrast is positive because listed exposure earned less (f_L {PREM_M1[(PREM_M1.factor == 'f_L') & (PREM_M1.cls.str.startswith('Both'))]['mean'].iloc[0]:.3f}), "
            f"not because omitted-recent exposure earned more (f_R {PREM_M1[(PREM_M1.factor == 'f_R') & (PREM_M1.cls.str.startswith('Both'))]['mean'].iloc[0]:.3f}). "
            f"The network split does not forecast out of sample better than price alone (R2 vs historical mean: M1 {float(allr2.loc['M1', 'R2_oos_vs_expanding_mean_winsG']):.3f}, "
            f"M0 {float(allr2.loc['M0', 'R2_oos_vs_expanding_mean_winsG']):.3f}) and the cross-fitted alpha test fails (mean |alpha| rises {A.iloc[0].change_M1_vs_M0:.1%}).")
OUT_JSON = dict(
    mode=TAG, months=RESULT['months'], runtime_minutes=RESULT['runtime_minutes'], spec='agents/experiments/E2-network-factor-model/spec.md',
    headline=HEADLINE,
    plain_words=dict(
        what_it_is='A characteristics-based (BARRA-style) factor model of MISO FTR target profits. Each path has ex-ante loadings on three constraint '
                   'groups (listed on the previous auction list, recently binding but omitted, older and omitted), each in $/MWh of trailing average '
                   'payment. Monthly cross-sectional regressions give factor returns; the question is whether the "recently binding but omitted" '
                   'factor earns more than the "listed" factor.',
        one_conclusion='Not supported. The listed/omitted split adds no detectable information beyond payment history: the sign of the contrast is positive '
                       '(62.5% of months), but it is insignificant, confined to 2021-22, absent in the joint model, and the factor model does not '
                       'forecast or price paths better than price alone.',
        why_negative_f_L='The auction list is drawn from recently binding constraints and many of them stop binding, so the average payment on listed '
                         'exposure overstates later profit. The history-only benchmark T shows the same pattern (h_O), so it is a property of using trailing '
                         'payments, not evidence about the auction.',
        units='Loadings, profits, alphas and sorted-portfolio returns are in $/MWh over class hours. Factor returns and premia are $/MWh of profit per '
              '$/MWh of loading (dimensionless). DA sign convention: a binding constraint has negative mu and negative payment S, so a positive loading '
              'means trailing congestion income for the path.',
        target_profit_not_cash='All profits are contractual congestion target minus auction price, not cash settlement, fees or collateral.',
        not_pricing_evidence_by_itself='The factor returns are retrospective slopes of ex-ante loadings over 48 months. A positive premium on OMIT-RECENT '
                                       'relative to LISTED would say which paths earned more, not that the risk is priced. Only (B), built from '
                                       'coefficients through t-2, is a forecasting test, and it is negative. The spec was written after E1 used the same '
                                       '2021-2024 data, so the dev result is not a fresh test; the 2025 holdout has not been run.',
        what_is_not_built='No time-series beta estimation or GRS joint test of pricing errors, no errors-in-variables correction for the estimated lamH and B, '
                          'and no executable portfolio (capacity, fees, collateral). The factor-mimicking weights are built and their gross size is reported, but '
                          'unconstrained.',
        sample_caveats='Paths need both endpoints in the ridge B node set (kept MW share about 96%). The primary alpha test (A) keeps only paths present in '
                       'at least 24 of 48 months, which selects on future presence; the ex-ante sample sensitivity (A_alpha_summary_exante_sample.csv) '
                       'selects on 2021-22 and measures 2023-24. Listing is at the branch-family level with a point-in-time name book; flowgate rows list nothing.',
        listed_now_is_not_ex_ante='Diagnostic D4 and the catch-up shares use the auction of month m itself, which is published after clearing.'),
    glossary=GLOSSARY, software_checks=RESULT['software_checks'],
    findings=RESULT['findings'], tables=RESULT['tables'], figures=RESULT['figures'])
if args.final:
    result = RESULT['findings']['primary']['holdout_2025_only']
    assert result['months'] == len(da.HOLDOUT)
    OUT_JSON['headline'] = f"2025 only: omitted-recent minus listed {result['mean']:.4f}, NW t {result['hac_t']:.2f}."
    OUT_JSON['plain_words'] = {k: OUT_JSON['plain_words'][k] for k in ('what_it_is', 'units', 'target_profit_not_cash')}
    OUT_JSON['plain_words']['scope'] = 'See findings.primary.holdout_2025_only for the locked test. Development thresholds remain on 2021-24. Secondary tables have mixed periods.'
json.dump(OUT_JSON, open(OUT / 'result.json', 'w'), indent=1, default=float)
hline(f'DONE in {RESULT["runtime_minutes"]:.1f} min; PRIMARY PASS = {PRIMARY_PASS}; result.json written to {OUT / "result.json"}')
