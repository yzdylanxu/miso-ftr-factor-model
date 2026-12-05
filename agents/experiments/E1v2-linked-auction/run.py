"""E1v2: E1 (frozen spec ../E1-constraint-excess/spec.md) rerun with the E3 auction-DA linking (see notes.md).

    OMP_NUM_THREADS=4 .venv/bin/python agents/experiments/E1v2-linked-auction/run.py            # 2021-2024
    ... run.py --smoke                                  # 12 months of 2024, writes to work/agents/E1/smoke (debugging only)
    FINAL_HOLDOUT=1 ... run.py --final                  # parent only: 2025 delivery months

Sections follow the spec: (A) market group factors, (B) selection control, (C) does the auction see constraints
coming, (D) constraint-level forecast comparison, (E) network-fit diagnostic, (F) path alpha test, (G) figures.
"""
import argparse
import json
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib  # noqa: E402
from lib import CLASSES, COMPONENTS, GROUPS, da, pricing  # noqa: E402

pd.set_option('display.width', 220)
pd.set_option('display.max_columns', 40)
pd.set_option('display.float_format', lambda v: f'{v:,.4f}')

# ----------------------------------------------------------------------------------------------------------------
# Frozen configuration (spec.md). Nothing here is tuned.
# ----------------------------------------------------------------------------------------------------------------
CUT_QUANTILES = [0.2, 0.4, 0.6, 0.8]       # quintiles of window binding hours, cut points from pooled 2021-2024
TOP_NODES_K, RIDGE_RHO = 200, 0.01          # (E) as in inverter/invert.py
PASS_ALPHA_FALL = 0.10                      # (F) pass if mean |alpha| falls by >= 10%
BH_LEVEL = 0.10
MIN_PATH_FRAC = 0.5                         # (F) paths present in >= half of the sample months (spec: 24 of 48)
IDENTITY_TOL = 1e-6


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument('--final', action='store_true', help='2025 delivery months; refuses unless FINAL_HOLDOUT=1')
    ap.add_argument('--hier', action='store_true', help='sensitivity: hierarchical line + contingency ridge B')
    ap.add_argument('--smoke', action='store_true', help='12 months of 2024, separate output folder (debugging only)')
    return ap.parse_args()


def say(*a):
    print(*a, flush=True)


def hline(title):
    say('\n' + '=' * 100 + f'\n{title}\n' + '=' * 100)


def bh(p):
    """Benjamini-Hochberg q-values; NaN p-values (degenerate factors) are treated as p = 1."""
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

if args.final:
    MONTHS = list(pd.period_range('2025-01', '2025-12', freq='M'))
    TAG = 'final'
elif args.smoke:
    MONTHS = list(pd.period_range('2024-01', '2024-12', freq='M'))
    TAG = 'smoke'
else:
    MONTHS = list(da.delivery_months())
    TAG = 'dev'
# spec: >= 24 of 48 months. The same half-of-the-sample rule is used whatever the sample length (dev 24 of 48,
# final 6 of 12), so --final is not stricter than the frozen spec.
MIN_PATH_MONTHS = int(np.ceil(MIN_PATH_FRAC * len(MONTHS)))
OUT = {'dev': HERE, 'final': HERE / 'final', 'smoke': da.ROOT / 'work/agents/E1v2/smoke'}[TAG]
if args.hier:
    OUT = OUT / 'hier'
TABLES, FIGS = OUT / 'tables', OUT / 'figures'
WORK = da.ROOT / ('work/agents/E1v2' if TAG != 'final' else 'work/agents/E1v2/final') / ('hier' if args.hier else '')
for d in (TABLES, FIGS, WORK):
    d.mkdir(parents=True, exist_ok=True)
CUT_FILE = HERE / 'tables' / 'B_quintile_cutpoints.csv'   # frozen from the 2021-2024 run, reused by --final
NAME_HASH_FILE = HERE / 'tables' / 'frozen_name_table.sha256'   # dev name table hash; --final refuses if it changed

T0 = time.time()
hline(f'E1 run: mode={TAG}, {len(MONTHS)} delivery months {MONTHS[0]}..{MONTHS[-1]}, output {OUT}')
if not args.final:
    try:
        da.load_awards('2025-01')
        sys.exit('LOCK CHECK FAILED: 2025 awards were readable without FINAL_HOLDOUT')
    except da.HoldoutLocked as err:
        say(f'2025 lock check passed (load_awards(2025-01) raised HoldoutLocked: {err})')

# Point-in-time constraint names (as-of each month; see lib.NameBook). The dev run freezes the 2024-12 table.
BOOK = lib.NameBook(final=args.final, frozen_dir=da.ROOT / 'work/agents/E1v2', hash_file=NAME_HASH_FILE)
if not args.final:
    say(f'frozen dev name table sha256 {BOOK.freeze_dev()} (work/agents/E1/names_frozen_dev.csv, {NAME_HASH_FILE.name})')
else:
    say('--final: frozen dev name table verified against the recorded sha256; 2025 records added for unseen IDs only')

# Auction contingency codebook (E1v2), point in time: auctions of months <= m (placebo months included)
CODES = lib.CodeBook(list(pd.period_range('2020-12', MONTHS[-1], freq='M')), BOOK)   # first auction file: 2020-12
say(f'auction contingency codebook: {CODES.rows.code.nunique()} codes in Tier-1 rows')

# Window statistics need every month from 2020-01 (windows) up to the last delivery month.
stat_months = list(pd.period_range('2020-01', MONTHS[-1], freq='M'))
cache = da.ROOT / 'work/agents/E1/month_stats.pkl' if TAG == 'dev' else WORK / 'month_stats.pkl'
if cache.exists():
    stats = pickle.load(open(cache, 'rb'))
    stats.update(lib.month_stats([m for m in stat_months if str(m) not in stats]))
else:
    stats = lib.month_stats(stat_months)
pickle.dump(stats, open(cache, 'wb'))
for k_, rec_ in stats.items():   # cached months too: realized class hours must equal the calendar class hours
    assert all(rec_['hours'][c] == lib.calendar_hours(k_)[c] for c in CLASSES), k_
say(f'monthly DA constraint statistics ready for {len(stats)} months ({time.time() - T0:.0f}s)')


# ----------------------------------------------------------------------------------------------------------------
# Main loop over delivery months and classes
# ----------------------------------------------------------------------------------------------------------------
BUCKET = {}


def bucket(name):
    if name not in BUCKET:
        BUCKET[name] = pricing.fold(name)
    return BUCKET[name]


def history_price(ctx, cls, ids, H):
    """lambda^H_k = window-mean S_k x (H_m / mean window H) = window sum of S / window class hours x H_m.
    H_m and the window hours are calendar class-hour counts (lib.calendar_hours), not counts of realized DA rows."""
    s = ctx['table']['S_' + cls].reindex(ids).fillna(0.0).to_numpy()
    return s / ctx['win_hours'][cls] * H


def listing_shares(case, ctx, cls, listings, month):
    """(C): share of realized |S| mass on a listed device, by constraint category, for four lists."""
    df = case['df'][case['df'].S != 0]
    cat = np.where(df.in_window, 'seen', np.where(df.fam_in_window, 'N-fam', 'N-dev'))
    abs_s = df.S.abs().to_numpy()
    real = listings['real']['fams']
    n_dev = len(real)
    in_win = ctx['table'][ctx['table'].in_window]
    fam_mass = in_win.groupby('fam')['mass_' + cls].sum().sort_values(ascending=False)
    top = set(fam_mass[fam_mass > 0].index[:n_dev])
    # variant: N = listed families that are window families (the history list can only hold window families)
    top_matched = set(fam_mass[fam_mass > 0].index[:len(real & ctx['win_fams'])])
    window_fams = sorted(ctx['win_fams'])
    rng = np.random.default_rng(int(f'{month.year}{month.month:02d}'))
    random = set(rng.choice(window_fams, size=min(n_dev, len(window_fams)), replace=False))
    lists = {'real': real, 'placebo': listings['placebo']['fams'] if listings.get('placebo') else None,
             'history_topN': top, 'random': random, 'history_topN_matchedN': top_matched}
    rows = []
    for name, fams in lists.items():
        if fams is None:
            continue
        hit = df.fam.isin(fams).to_numpy()
        for c in ('seen', 'N-fam', 'N-dev'):
            mass = abs_s[cat == c].sum()
            rows.append(dict(month=str(month), cls=cls, list=name, category=c, mass=mass,
                             mass_listed=abs_s[(cat == c) & hit].sum(), n_devices=n_dev,
                             share=abs_s[(cat == c) & hit].sum() / mass if mass > 0 else np.nan))
    return rows


factor_rows, cover_rows, ident_rows, group_mass_rows, msplit_rows = [], [], [], [], []
constraint_frames, share_rows, nodal_rows, path_frames = [], [], [], []
for month in MONTHS:
    ctx = lib.month_context(month, stats, BOOK.asof(month), hier=args.hier)        # names as of month m
    placebo_month = month - lib.PLACEBO_LAG
    has_placebo = (placebo_month >= pd.Period('2021-01', freq='M')) if TAG != 'final' else True
    for cls in CLASSES:
        listings = {'real': lib.auction_listing(month, cls, BOOK.asof(month), CODES.asof(month), ctx['rep'])}
        if has_placebo:       # the placebo auction is matched with the names and codes known at ITS date (past only)
            listings['placebo'] = lib.auction_listing(placebo_month, cls, BOOK.asof(placebo_month),
                                                      CODES.asof(placebo_month), ctx['rep'])
        cases = {k: lib.class_case(ctx, cls, v, stats) for k, v in listings.items()}
        # sensitivity: the v1 reading of "listed" (modal family of each auction row only)
        cases['real_modal'] = lib.class_case(ctx, cls, listings['real'], stats, key='fams_modal')
        real = cases['real']
        # --- factors and identity checks, real and placebo listing
        for kind, case in cases.items():
            sum_f = case['F'].sum()
            err_total = abs(sum_f - case['mean_profit'])
            err_route = np.abs(case['num'][:len(GROUPS)] - case['num_x']).max() / case['mwh']
            ident_rows.append(dict(month=str(month), cls=cls, listing=kind, sum_F=sum_f, mw_weighted_mean_profit=case['mean_profit'],
                                   err_total=err_total, err_path_vs_constraint_route=err_route))
            assert err_total < IDENTITY_TOL and err_route < IDENTITY_TOL, (month, cls, kind, err_total, err_route)
            for comp, num, f in zip(COMPONENTS, case['num'], case['F']):
                factor_rows.append(dict(month=str(month), cls=cls, listing=kind, component=comp, dollars=num, F=f,
                                        mwh=case['mwh']))
        # --- coverage
        cov = listings['real']['cov']
        aw_cls = ctx['awards'][ctx['awards'].Class == cls]
        cover_rows.append(dict(month=str(month), cls=cls, kept_mw_share=real['mw_kept'] / real['mw_all'],
                               kept_dollars=real['num'].sum(), all_awards_dollars=(aw_cls.wy - aw_cls.wp).sum(),
                               tier1_mc_share=cov['mc_tier1_share'], listed_mc_share=cov['mc_listed_share'],
                               exact_mc_share=cov['mc_exact_share'], branch_mc_share=cov['mc_branch_share'],
                               none_mc_share=cov['mc_none_share'], exact_rows=cov['exact_rows'],
                               branch_rows=cov['branch_rows'],
                               tier1_rows=cov['tier1_rows'], matched_rows=cov['matched_rows'], rows=cov['rows'],
                               n_listed_devices=cov['n_listed_devices'],
                               path_recon_r2=real['path_r2'],
                               mean_profit_all_awards=aw_cls.wg.sum() / aw_cls.MW.sum()))
        msplit_rows.append(dict(month=str(month), cls=cls, M=real['num'][-1], M_payoff=real['M_payoff'],
                                M_charge=real['M_charge'], attributed_charge=real['attributed_charge'],
                                actual_charge=real['actual_charge']))
        d = real['df']
        for g in GROUPS:
            sel = d.group == g
            group_mass_rows.append(dict(month=str(month), cls=cls, group=g, abs_S=d.S.abs()[sel].sum(), n=int(sel.sum()),
                                        abs_S_exposed=d.S.abs()[sel & d.exposed].sum()))
        # --- constraint table for (B) quintiles and (D) forecast comparison
        d = d.copy()
        d['month'], d['cls'] = str(month), cls
        d['lamH'] = history_price(ctx, cls, d.index, real['H'])
        lag, _ = lib.realized(stats, month - 2, cls)
        d['S_lag'] = lag.reindex(d.index).fillna(0.0).to_numpy()
        d['H'] = real['H']
        constraint_frames.append(d.reset_index(names='cid'))
        # --- (C) listing shares
        share_rows += listing_shares(real, ctx, cls, listings, month)
        # --- (E) network fit of the auction prices
        fit = lib.nodal_fit(ctx, cls, real['paths'], K=TOP_NODES_K, rho=RIDGE_RHO)
        nodal_rows.append(dict(month=str(month), cls=cls, **fit))
        # --- (F) per-path decomposition (real listing), in $/MWh
        p = real['paths']
        H = real['H']
        left = p.Source.map(bucket).to_numpy()
        right = p.Sink.map(bucket).to_numpy()
        frame = pd.DataFrame(dict(cls=cls, Source=p.Source.astype('category'), Sink=p.Sink.astype('category'),
                                  tidx=lib.month_index([str(month)])[0], MW=p.MW,
                                  left=left, right=right, G=(p.Y - p.P) / H))
        for gi, g in enumerate(GROUPS):
            frame['F_' + g] = real['comps'][gi] / H
        frame['F_M'] = real['resid'] / H
        path_frames.append(frame)
    say(f'{month} done ({time.time() - T0:.0f}s)')

FAC = pd.DataFrame(factor_rows)
COVER, IDENT, GMASS = pd.DataFrame(cover_rows), pd.DataFrame(ident_rows), pd.DataFrame(group_mass_rows)
CONS = pd.concat(constraint_frames, ignore_index=True)
SHARES, NODAL = pd.DataFrame(share_rows), pd.DataFrame(nodal_rows)
CONS.to_pickle(WORK / 'constraint_months.pkl')
MSPLIT = pd.DataFrame(msplit_rows)


def save(df, name):
    df.to_csv(TABLES / name, index=False, float_format='%.6g')


RESULT = dict(mode=TAG, months=[str(MONTHS[0]), str(MONTHS[-1])], tables={}, figures={}, headline={})

# ----------------------------------------------------------------------------------------------------------------
# Honesty checks
# ----------------------------------------------------------------------------------------------------------------
hline('HONESTY CHECKS')
max_err = float(max(IDENT.err_total.max(), IDENT.err_path_vs_constraint_route.max()))
say(f'Identity: sum_g F_g + F_M = MW-weighted mean profit, max abs error over {len(IDENT)} case-listings = {IDENT.err_total.max():.2e}')
say(f'Identity: group totals via paths vs via constraint-level X_k c_k, max abs error (in $/MWh) = {IDENT.err_path_vs_constraint_route.max():.2e}')
say('(Both identities are bookkeeping, not evidence about the network or the auction. F_M is the per-path residual, so the first holds '
    'by construction; its only data content is that the MW-weighted (Y - P)/H of the kept paths equals the awards-file profit_per_mwh on '
    'those paths. The second compares the path route with the constraint route, which share c_k, B rows and groups, so it only tests '
    'the aggregation algebra. Neither says anything about B or PTDF accuracy; the reconstruction R2 below does.)')
save(IDENT, 'identity_check.csv')
RESULT['identity_check_max_error'] = max_err
agg_cov = dict(kept_mw_share=float(COVER.kept_mw_share.mean()), tier1_mc_share=float(COVER.tier1_mc_share.mean()),
               listed_mc_share=float(COVER.listed_mc_share.mean()))
say('Coverage (mean over class-months): kept MW share %.3f | Tier-1 share of auction MC %.3f | listed (any tier) share of MC %.3f'
    % (agg_cov['kept_mw_share'], agg_cov['tier1_mc_share'], agg_cov['listed_mc_share']))
say('Coverage by class:\n' + COVER.groupby('cls')[['kept_mw_share', 'tier1_mc_share', 'listed_mc_share', 'n_listed_devices']].mean().to_string())
say('Reconstruction R2 of path profit (Y-P) by sum_k e_ik (S_k - lam_k), MW-weighted within class-month; mean %.3f, median %.3f '
    '(uses realized S: a reconstruction check of B and the bookkeeping, not a forecast)' % (COVER.path_recon_r2.mean(), COVER.path_recon_r2.median()))
kept_d, all_d = COVER.kept_dollars.sum() / 1e6, COVER.all_awards_dollars.sum() / 1e6
say(f'Scope of the totals: kept-path target profit ${kept_d:,.2f}M vs ${all_d:,.2f}M over ALL awards '
    f'({(all_d - kept_d) / all_d:.1%} of dollars on paths with an endpoint outside the node set of B); '
    f'every dollar figure below is "kept paths" and is not the market total.')
RESULT['coverage_dollars'] = dict(kept_paths_M=float(kept_d), all_awards_M=float(all_d))
save(COVER, 'coverage_by_month.csv')
gm = GMASS.groupby('group')[['abs_S', 'abs_S_exposed', 'n']].sum()
gm['share_of_abs_S'] = gm.abs_S / gm.abs_S.sum()
gm['share_with_exposure'] = gm.abs_S_exposed / gm.abs_S
say('Share of realized |S| mass by group (pooled over all class-months):\n' + gm.to_string())
save(gm.reset_index(), 'coverage_group_mass.csv')
RESULT['coverage'] = agg_cov
RESULT['tables']['honesty'] = ['tables/identity_check.csv', 'tables/coverage_by_month.csv', 'tables/coverage_group_mass.csv']
say(f'Lock: no 2025 data was read in this run ({"--final" if args.final else "FINAL_HOLDOUT unset, HoldoutLocked verified above"}).')

# ----------------------------------------------------------------------------------------------------------------
# (A) Market group factors
# ----------------------------------------------------------------------------------------------------------------
hline('(A) MARKET GROUP FACTORS  F_g = MW-weighted profit from each constraint group, $/MWh')
real = FAC[FAC.listing == 'real']
wide_num = real.pivot_table(index=['month', 'cls'], columns='component', values='dollars')[COMPONENTS]
wide_mwh = real.drop_duplicates(['month', 'cls']).set_index(['month', 'cls']).mwh
monthly = {}
for cls in CLASSES:
    n = wide_num.xs(cls, level='cls')
    monthly[cls] = n.div(wide_mwh.xs(cls, level='cls'), axis=0)
pooled_num = wide_num.groupby(level='month').sum()
pooled_mwh = wide_mwh.groupby(level='month').sum()
monthly['Pooled'] = pooled_num.div(pooled_mwh, axis=0)
for k in monthly:
    monthly[k]['Total'] = monthly[k][COMPONENTS].sum(axis=1)
rows = []
for cls, mdf in monthly.items():
    for comp in COMPONENTS + ['Total']:
        mean, t, p = lib.hac_mean(mdf[comp].to_numpy(), mdf.index)
        rows.append(dict(class_=cls, component=comp, mean_F=mean, hac_t=t, p=p, share_months_pos=(mdf[comp] > 0).mean(),
                         months=len(mdf)))
A = pd.DataFrame(rows).rename(columns={'class_': 'class'})
# BH across 7 groups x 2 classes; pooled-class tests corrected separately across the 7 groups
mask14 = A['class'].isin(CLASSES) & A.component.isin(GROUPS)
A.loc[mask14, 'bh_q'] = bh(A.loc[mask14, 'p'].to_numpy())
maskp = (A['class'] == 'Pooled') & A.component.isin(GROUPS)
A.loc[maskp, 'bh_q_pooled7'] = bh(A.loc[maskp, 'p'].to_numpy())
say(A.to_string(index=False))
say('bh_q = Benjamini-Hochberg over the spec family (7 groups x 2 classes = 14 tests, Peak and Off-peak rows). bh_q_pooled7 is an '
    'EXTRA BH over the 7 pooled-class tests only (less strict, not the spec family); cite bh_q for the headline.')
say('N-dev has no exposure by spec (its payoff sits in F_M); its factor is exactly 0, p treated as 1 in BH.')
save(A, 'A_group_factors.csv')
mon_out = pd.concat([m.assign(**{'class': k}).reset_index() for k, m in monthly.items()])
save(mon_out, 'A_group_factors_monthly.csv')

# sensitivity: v1 reading of "listed" (modal family per auction row), pooled series
rm = FAC[FAC.listing == 'real_modal']
num_m = rm.pivot_table(index=['month', 'cls'], columns='component', values='dollars')[COMPONENTS].groupby(level='month').sum()
mwh_m = rm.drop_duplicates(['month', 'cls']).set_index(['month', 'cls']).mwh.groupby(level='month').sum()
fm_ = num_m.div(mwh_m, axis=0)
rows = []
for comp in COMPONENTS:
    mean_, t_, _ = lib.hac_mean(fm_[comp].to_numpy(), fm_.index)
    rows.append(dict(component=comp, mean_F_modal_family=mean_, hac_t=t_, dollars_M=num_m[comp].sum() / 1e6,
                     mean_F_all_families=float(A[(A['class'] == 'Pooled') & (A.component == comp)].mean_F.iloc[0])))
SENS = pd.DataFrame(rows)
say('\nSensitivity, pooled: "listed" = modal family per auction row (v1) vs all matched families (headline):\n' + SENS.to_string(index=False))
save(SENS, 'A_sensitivity_modal_family.csv')

dollars = real.groupby(['component', 'cls']).dollars.sum().unstack()
dollars['Pooled'] = dollars.sum(axis=1)
dollars.loc['Total'] = dollars.sum()
dollars = dollars.loc[COMPONENTS + ['Total']] / 1e6
real_year = real.assign(year=real.month.str[:4]).groupby(['year', 'component']).dollars.sum().unstack()[COMPONENTS] / 1e6
real_year['Total'] = real_year.sum(axis=1)
say('\nDollar totals, $M (target profit basis, kept paths):\n' + dollars.round(2).to_string())
say('\nDollar totals by year, $M:\n' + real_year.round(2).to_string())
save(dollars.reset_index(), 'A_group_dollars_M.csv')
save(real_year.reset_index(), 'A_group_dollars_by_year_M.csv')
RESULT['tables']['A'] = ['tables/A_group_factors.csv', 'tables/A_group_factors_monthly.csv', 'tables/A_group_dollars_M.csv',
                         'tables/A_group_dollars_by_year_M.csv']
RESULT['headline']['A_total_profit_M'] = float(dollars.loc['Total', 'Pooled'])
for comp in COMPONENTS:
    r = A[(A['class'] == 'Pooled') & (A.component == comp)].iloc[0]
    q = {c: A[(A['class'] == c) & (A.component == comp)].bh_q for c in CLASSES}
    RESULT['headline'][f'A_pooled_F_{comp}'] = dict(
        mean=float(r.mean_F), t=None if pd.isna(r.hac_t) else float(r.hac_t), dollars_M=float(dollars.loc[comp, 'Pooled']),
        bh_q_spec14_peak=None if q['Peak'].isna().all() else float(q['Peak'].iloc[0]),
        bh_q_spec14_offpeak=None if q['Off-peak'].isna().all() else float(q['Off-peak'].iloc[0]),
        bh_q_extra_pooled7=None if pd.isna(r.get('bh_q_pooled7')) else float(r.bh_q_pooled7), table='tables/A_group_factors.csv')
r = A[(A['class'] == 'Pooled') & (A.component == 'Total')].iloc[0]
RESULT['headline']['A_pooled_total_F'] = dict(mean=float(r.mean_F), t=float(r.hac_t), table='tables/A_group_factors.csv')

# ----------------------------------------------------------------------------------------------------------------
# (B) Selection control
# ----------------------------------------------------------------------------------------------------------------
hline('(B1) PLACEBO LISTING: groups rebuilt from the auction of month m-6 (past only)')
pl_months = sorted(FAC[FAC.listing == 'placebo'].month.unique())
say(f'{len(pl_months)} months with a placebo listing ({pl_months[0] if pl_months else None}..{pl_months[-1] if pl_months else None})')
rows = []
for cls in list(CLASSES) + ['Pooled']:
    series = {}
    for kind in ('real', 'placebo'):
        f = FAC[(FAC.listing == kind) & FAC.month.isin(pl_months)]
        num = f.pivot_table(index=['month', 'cls'], columns='component', values='dollars')[COMPONENTS]
        mwh = f.drop_duplicates(['month', 'cls']).set_index(['month', 'cls']).mwh
        if cls == 'Pooled':
            series[kind] = num.groupby(level='month').sum().div(mwh.groupby(level='month').sum(), axis=0)
        else:
            series[kind] = num.xs(cls, level='cls').div(mwh.xs(cls, level='cls'), axis=0)
    for comp in COMPONENTS:
        r, p_ = series['real'][comp], series['placebo'][comp]
        mr, tr, _ = lib.hac_mean(r.to_numpy(), r.index)
        mp, tp, _ = lib.hac_mean(p_.to_numpy(), p_.index)
        md, td, pd_ = lib.hac_mean((r - p_).to_numpy(), r.index)
        rows.append(dict(class_=cls, component=comp, months=len(r), real_mean=mr, real_t=tr, placebo_mean=mp,
                         placebo_t=tp, real_minus_placebo=md, diff_hac_t=td, diff_p=pd_))
B1 = pd.DataFrame(rows).rename(columns={'class_': 'class'})
say(B1.to_string(index=False))
save(B1, 'B_placebo_groups.csv')

hline('(B2) BINDING-FREQUENCY-MATCHED COMPARISON on auction-priced constraint-months (lam != 0; E1v2 linking; exposure-free)')
T1 = CONS[CONS.lam != 0].copy()
if args.final:
    cuts = pd.read_csv(CUT_FILE).cut.to_numpy()
    say(f'--final: cut points loaded from the 2021-2024 run ({CUT_FILE})')
else:
    cuts = np.quantile(T1.win_hours.to_numpy(), CUT_QUANTILES)
    save(pd.DataFrame(dict(quantile=CUT_QUANTILES, cut=cuts)), 'B_quintile_cutpoints.csv')
say(f'auction-priced constraint-months: {len(T1)}; window-hours cut points (pooled 2021-2024 quintiles): {cuts}')
T1['quintile'] = np.searchsorted(cuts, T1.win_hours.to_numpy(), side='right') + 1   # 1..5 (ties collapse lower bins)
T1['ratio_auc'] = T1.S / T1.lam                      # realized share of the auction price
hist_ok = T1.lamH != 0
T1['ratio_hist'] = np.where(hist_ok, T1.S / T1.lamH.where(hist_ok, np.nan), np.nan)
rows = []
for q, g in T1.groupby('quintile'):
    h = g[g.lamH != 0]
    rows.append(dict(quintile=q, n=len(g), window_hours_min=g.win_hours.min(), window_hours_max=g.win_hours.max(),
                     auction_mean_ratio=g.ratio_auc.mean(), auction_median_ratio=g.ratio_auc.median(),
                     auction_pooled_ratio=g.S.sum() / g.lam.sum(), auction_share_S0=(g.S == 0).mean(),
                     n_hist_nonzero=len(h), hist_mean_ratio=h.ratio_hist.mean(), hist_median_ratio=h.ratio_hist.median(),
                     hist_pooled_ratio_all=g.S.sum() / g.lamH.sum() if g.lamH.sum() != 0 else np.nan,
                     hist_pooled_ratio_nonzero=h.S.sum() / h.lamH.sum() if len(h) else np.nan,
                     hist_share_S0_nonzero=(h.S == 0).mean() if len(h) else np.nan))
B2 = pd.DataFrame(rows)
say(B2.T.to_string())
# the auction vs history on the SAME rows (those with a nonzero history price): paired comparison
same = T1[hist_ok]
say(f'\nSame-rows comparison (lamH != 0, n={len(same)}): auction pooled S/lam = {same.S.sum() / same.lam.sum():.3f}; '
    f'history pooled S/lamH = {same.S.sum() / same.lamH.sum():.3f}; '
    f'auction mean ratio {same.ratio_auc.mean():.3f} vs history {same.ratio_hist.mean():.3f}')
save(B2, 'B_quintiles.csv')
RESULT['tables']['B'] = ['tables/B_placebo_groups.csv', 'tables/B_quintiles.csv', 'tables/B_quintile_cutpoints.csv']
RESULT['headline']['B_quintiles'] = dict(
    spec_statistic_mean_of_ratios_S_over_lamA=B2.auction_mean_ratio.round(3).tolist(),
    median_of_ratios_S_over_lamA=B2.auction_median_ratio.round(3).tolist(),
    pooled_ratio_sumS_over_sumlamA=B2.auction_pooled_ratio.round(3).tolist(),
    share_S_equal_0=B2.auction_share_S0.round(3).tolist(),
    history_mean_of_ratios=B2.hist_mean_ratio.round(3).tolist(), history_median_of_ratios=B2.hist_median_ratio.round(3).tolist(),
    history_pooled_ratio_nonzero_lamH=B2.hist_pooled_ratio_nonzero.round(3).tolist(),
    note='The spec statistic (mean of S/lamA per constraint-month) is dominated by near-zero denominators and is not monotone; '
         'the medians are 0 in most quintiles; the pooled ratio is dominated by a few large constraint-months. Read all three.',
    table='tables/B_quintiles.csv')
RESULT['headline']['B_real_minus_placebo_pooled'] = {
    r.component: dict(diff=float(r.real_minus_placebo), t=None if pd.isna(r.diff_hac_t) else float(r.diff_hac_t))
    for r in B1[B1['class'] == 'Pooled'].itertuples()}

# ----------------------------------------------------------------------------------------------------------------
# (C) Does the auction see constraints coming?
# ----------------------------------------------------------------------------------------------------------------
hline('(C) SHARE OF REALIZED |S| MASS ON A LISTED DEVICE')
rows = []
sh_month = SHARES.groupby(['month', 'list', 'category']).share.mean().unstack(['list', 'category'])   # mean over 2 classes
for cat in ('seen', 'N-fam', 'N-dev'):
    both = sh_month.index[sh_month[('placebo', cat)].notna()] if ('placebo', cat) in sh_month else []
    for lst in ('real', 'placebo', 'history_topN', 'random', 'history_topN_matchedN'):
        if (lst, cat) not in sh_month:
            continue
        sub = sh_month.loc[both, (lst, cat)]
        row = dict(category=cat, list=lst, months=len(sub), mean_share=sub.mean())
        if lst != 'real':
            d = sh_month.loc[both, ('real', cat)] - sub
            m_, t_, p_ = lib.hac_mean(d.to_numpy(), d.index)
            row.update(real_minus_list=m_, paired_hac_t=t_, p=p_)
        else:
            row['mean_share_all_months'] = sh_month[('real', cat)].mean()
        rows.append(row)
C = pd.DataFrame(rows)
say('(sample = months with a placebo listing, shares averaged over the two classes)')
say(C.to_string(index=False))
by_cls = SHARES[SHARES.month.isin(pl_months)].groupby(['cls', 'category', 'list']).share.mean().unstack('list')
say('\nBy class:\n' + by_cls.to_string())
pooled_mass = SHARES[SHARES.month.isin(pl_months)].groupby(['category', 'list'])[['mass', 'mass_listed']].sum()
pooled_mass['pooled_share'] = pooled_mass.mass_listed / pooled_mass.mass
say('\nMass-pooled shares (sum of listed |S| over sum of |S|):\n' + pooled_mass.pooled_share.unstack('list').to_string())
save(C, 'C_listing_shares.csv')
save(by_cls.reset_index(), 'C_listing_shares_by_class.csv')
save(pooled_mass.reset_index(), 'C_listing_shares_mass_pooled.csv')
SHARES.to_csv(TABLES / 'C_listing_shares_monthly.csv', index=False, float_format='%.6g')
RESULT['tables']['C'] = ['tables/C_listing_shares.csv', 'tables/C_listing_shares_by_class.csv',
                         'tables/C_listing_shares_mass_pooled.csv', 'tables/C_listing_shares_monthly.csv']
RESULT['headline']['C_listing_shares'] = {f'{r.category}|{r.list}': dict(
    mean_share=float(r.mean_share), real_minus_list=None if pd.isna(getattr(r, 'real_minus_list', np.nan)) else float(r.real_minus_list),
    t=None if pd.isna(getattr(r, 'paired_hac_t', np.nan)) else float(r.paired_hac_t)) for r in C.itertuples()}

# ----------------------------------------------------------------------------------------------------------------
# (D) Constraint-level forecast comparison: S = a + b1 lam^A + b2 lam^H + b3 S_{m-2}, Fama-MacBeth, weight |X_k|
# ----------------------------------------------------------------------------------------------------------------
hline('(D) CONSTRAINT-LEVEL FORECAST COMPARISON (auction-priced constraint-months with market exposure, weights |X_k|)')
D = T1[T1.X.abs() > 0].copy()
D['w'] = D.X.abs()
say(f'auction-priced constraint-months {len(T1)}; with nonzero market exposure {len(D)} ({len(D) / len(T1):.1%}); '
    f'the rest are new-device constraints with no exposure row.')
SPECS = {'full: lamA + lamH + S_lag': ['lam', 'lamH', 'S_lag'], 'lamA only': ['lam'], 'lamH only': ['lamH'],
         'S_lag only': ['S_lag'], 'lamA + lamH': ['lam', 'lamH'], 'lamA + S_lag': ['lam', 'S_lag']}
rows = []
for spec, cols in SPECS.items():
    series = {}
    r2_by = {}
    for cls in CLASSES:
        frames, mlist = [], []
        for mm, g in D[D.cls == cls].groupby('month'):
            if len(g) >= len(cols) + 3:
                frames.append(g)
                mlist.append(mm)
        beta, r2s, nobs = lib.fama_macbeth(frames, cols)
        series[cls] = pd.DataFrame(beta, index=mlist, columns=['const'] + cols)
        r2_by[cls] = pd.Series(r2s, index=mlist)
    series['Pooled'] = (series[CLASSES[0]] + series[CLASSES[1]]) / 2
    r2_by['Pooled'] = (r2_by[CLASSES[0]] + r2_by[CLASSES[1]]) / 2
    for cls in list(CLASSES) + ['Pooled']:
        for term in ['const'] + cols:
            s = series[cls][term]
            mean, t, p = lib.hac_mean(s.to_numpy(), s.index)
            rows.append(dict(spec=spec, class_=cls, term=term, mean_slope=mean, nw_t=t, months=len(s),
                             mean_cs_wR2=r2_by[cls].mean()))
FM = pd.DataFrame(rows).rename(columns={'class_': 'class'})
# pooled-sample weighted R2 for each spec (single regression on all constraint-months)
pooled_r2 = {}
for spec, cols in SPECS.items():
    x = np.column_stack([np.ones(len(D))] + [D[c].to_numpy() for c in cols])
    sw = np.sqrt(D.w.to_numpy())
    b = np.linalg.lstsq(x * sw[:, None], D.S.to_numpy() * sw, rcond=None)[0]
    res = D.S.to_numpy() - x @ b
    ybar = np.average(D.S, weights=D.w)
    pooled_r2[spec] = 1 - (D.w * res ** 2).sum() / (D.w * (D.S - ybar) ** 2).sum()
FM['pooled_sample_wR2'] = FM.spec.map(pooled_r2)
say(FM[FM['class'] == 'Pooled'].to_string(index=False))
# why are the three full-spec slopes so alike (about 0.28)? regressors are strongly collinear proxies of one signal
cc = []
for (mm, cls_), g in D.groupby(['month', 'cls']):
    if len(g) >= 8:
        cc.append(g[['lam', 'lamH', 'S_lag', 'S']].corr().stack().rename('corr'))
cc = pd.concat(cc, axis=1).mean(axis=1).unstack()
say('\nMean cross-sectional (unweighted) correlations among the regressors and S, 96 class-month cross-sections:\n' + cc.to_string())
x_full = np.column_stack([np.ones(len(D))] + [D[c].to_numpy() for c in ('lam', 'lamH', 'S_lag')])
sw_ = np.sqrt(D.w.to_numpy())
b_full = np.linalg.lstsq(x_full * sw_[:, None], D.S.to_numpy() * sw_, rcond=None)[0]
say(f'Single pooled weighted OLS on all {len(D)} constraint-months (not Fama-MacBeth): const {b_full[0]:.2f}, lamA {b_full[1]:.3f}, '
    f'lamH {b_full[2]:.3f}, S_lag {b_full[3]:.3f}')
cfull = FM[(FM.spec == 'full: lamA + lamH + S_lag') & (FM.term == 'const') & (FM['class'] != 'Pooled')].set_index('class')
say('The Fama-MacBeth slopes are means of monthly cross-section slopes. The class constants (Peak %.1f, Off-peak %.1f; NW t %.2f, %.2f) '
    'offset in the pooled mean and are not significant. The near-equal slopes reflect three noisy, correlated proxies (pairwise '
    'correlations about 0.5-0.6) that each carry part of one signal; the single pooled weighted OLS is similar (0.25/0.24/0.20).'
    % (cfull.mean_slope['Peak'], cfull.mean_slope['Off-peak'], cfull.nw_t['Peak'], cfull.nw_t['Off-peak']))
RESULT['headline']['D_regressor_correlations'] = cc.round(3).to_dict()
RESULT['headline']['D_single_pooled_ols_full'] = dict(const=float(b_full[0]), lam=float(b_full[1]), lamH=float(b_full[2]), S_lag=float(b_full[3]))
say('\nPeak and Off-peak:\n' + FM[(FM['class'] != 'Pooled') & (FM.spec == 'full: lamA + lamH + S_lag')].to_string(index=False))
save(FM, 'D_fama_macbeth.csv')
RESULT['tables']['D'] = ['tables/D_fama_macbeth.csv']
full = FM[(FM['class'] == 'Pooled') & (FM.spec == 'full: lamA + lamH + S_lag')]
RESULT['headline']['D_full_pooled'] = {r.term: dict(slope=float(r.mean_slope), t=float(r.nw_t)) for r in full.itertuples()}
RESULT['headline']['D_full_pooled_R2'] = dict(mean_cs_wR2=float(full.mean_cs_wR2.iloc[0]), pooled_wR2=float(full.pooled_sample_wR2.iloc[0]),
                                              table='tables/D_fama_macbeth.csv')
RESULT['headline']['D_univariate_pooled'] = {
    r.spec: dict(slope=float(r.mean_slope), t=float(r.nw_t), mean_cs_wR2=float(r.mean_cs_wR2), pooled_wR2=float(r.pooled_sample_wR2))
    for r in FM[(FM['class'] == 'Pooled') & FM.spec.str.endswith('only') & (FM.term != 'const')].itertuples()}

# ----------------------------------------------------------------------------------------------------------------
# (E) Network-fit diagnostic
# ----------------------------------------------------------------------------------------------------------------
hline('(E) NETWORK FIT OF THE AUCTION PRICES (diagnostic only; lam_hat is never used for premia)')
E = NODAL.copy()
summary = dict(r2_fold0_mean=E.r2_fold0.mean(), r2_fold0_median=E.r2_fold0.median(), r2_cv_mean=E.r2_cv.mean(),
               r2_block_cv_mean=E.r2_block_cv.mean(), r2_block_cv_median=E.r2_block_cv.median(),
               path_r2_cv_mw_mean=E.path_r2_cv_mw.mean(), path_r2_cv_mw_median=E.path_r2_cv_mw.median(),
               max_abs_P_diff=E.path_price_max_abs_diff.max(), cases=len(E))
say(pd.Series(summary).to_string())
say('Note: the path R2 here is the mean over class-months of the MW-weighted cross-fitted R2 (I10 quotes a pooled number, 0.70).')
save(E, 'E_nodal_fit.csv')
hline('(A2) MISMATCH SPLIT: M = payoff residual - unattributed auction charge ($M, kept paths)')
MS = MSPLIT.assign(year=MSPLIT.month.str[:4]).groupby('year')[['M', 'M_payoff', 'M_charge', 'attributed_charge', 'actual_charge']].sum() / 1e6
MS.loc['Total'] = MS.sum()
MS['attributed_share_of_charge'] = MS.attributed_charge / MS.actual_charge
say(MS.to_string())
save(MS.reset_index(), 'A_mismatch_split_by_year_M.csv')
save(MSPLIT, 'A_mismatch_split_monthly.csv')
save(pd.DataFrame([summary]), 'E_summary.csv')
RESULT['tables']['E'] = ['tables/E_nodal_fit.csv', 'tables/E_summary.csv']
RESULT['headline']['E'] = {k: float(v) for k, v in summary.items()} | dict(table='tables/E_summary.csv')

# ----------------------------------------------------------------------------------------------------------------
# (F) Path alpha test (secondary, exploratory)
# ----------------------------------------------------------------------------------------------------------------
hline('(F) PATH ALPHA TEST (exploratory): M0 G = a + b MKT   vs   M1 adds the 7 group factors and F_M')
PF = pd.concat(path_frames, ignore_index=True)
PF['cidx'] = (PF.cls == CLASSES[1]).astype(int)
FCOLS = ['F_' + c for c in COMPONENTS]
PAIRS = pricing.PAIRS                                     # 15 bucket pairs, as in pricing.factor_panel
PAIR_ID = {(l, r): i for i, (l, r) in enumerate(PAIRS)}
PF['pair'] = [PAIR_ID[(min(a, b), max(a, b))] for a, b in zip(PF.left, PF.right)]
t_all = PF.tidx.to_numpy()
tmax = int(t_all.max()) + 1
panel = np.full((tmax, 2, len(PAIRS), 1 + len(FCOLS)), np.nan)         # [month, class, pair, (MKT, F_g..., F_M)]
for (t, c), g in PF.groupby(['tidx', 'cidx']):
    mw = g.MW.to_numpy()
    vals = np.column_stack([g.G.to_numpy()] + [g[f].to_numpy() for f in FCOLS])
    for pi, (l, r) in enumerate(PAIRS):
        keep = ~(np.isin(g.left.to_numpy(), (l, r)) | np.isin(g.right.to_numpy(), (l, r)))
        panel[t, c, pi] = mw[keep] @ vals[keep] / mw[keep].sum()
assert not np.isnan(panel[np.unique(t_all)]).any(), 'a factor cell is empty'
err = np.abs(panel[..., 0] - panel[..., 1:].sum(axis=-1))
say(f'Endpoint-excluded identity MKT = sum of the 8 components: max abs error {np.nanmax(err):.2e}')
assert np.nanmax(err) < IDENTITY_TOL

PF['key'] = PF.cls.astype(str) + '|' + PF.Source.astype(str) + '|' + PF.Sink.astype(str)
counts = PF.groupby('key').size()
keep_keys = counts[counts >= MIN_PATH_MONTHS].index
sub = PF[PF.key.isin(keep_keys)].sort_values(['key', 'tidx'])
say(f'Paths present in >= {MIN_PATH_MONTHS} months: {len(keep_keys)} of {len(counts)} '
    f'({sub.MW.sum() / PF.MW.sum():.1%} of MW-months)')
starts = np.flatnonzero(np.r_[True, sub.key.to_numpy()[1:] != sub.key.to_numpy()[:-1]])
ends = np.r_[starts[1:], len(sub)]
y_all, t_arr = sub.G.to_numpy(), sub.tidx.to_numpy()
c_arr, p_arr = sub.cidx.to_numpy(), sub.pair.to_numpy()
keys_arr = sub.key.to_numpy()
rows = []
check_rows = 0
for s, e in zip(starts, ends):
    y, t = y_all[s:e], t_arr[s:e]
    fac = panel[t, c_arr[s], p_arr[s]]                                 # (n, 9)
    a0, t0, adj0, k0 = lib.hac_alpha(y, fac[:, :1], t)
    a1, t1, adj1, k1 = lib.hac_alpha(y, fac, t)
    if check_rows < 50 and np.ptp(fac[:, 0]) > 0:                      # M0 must equal pricing.hac_fit exactly
        ref = pricing.hac_fit(y, fac[:, :1], t)
        assert abs(ref[0] - a0) < 1e-10 and abs(ref[1] - t0) < 1e-8, (ref, a0, t0)
        check_rows += 1
    rows.append(dict(key=keys_arr[s], cls=CLASSES[c_arr[s]], months=e - s, alpha0=a0, t0=t0, adj0=adj0, k0=k0,
                     alpha1=a1, t1=t1, adj1=adj1, k1=k1, mean_G=y.mean()))
PA = pd.DataFrame(rows)
say(f'M0 alphas match pricing.hac_fit on {check_rows} paths (assert passed).')
PA = PA[PA.alpha0.notna() & PA.alpha1.notna()]
for m_ in ('0', '1'):
    PA['p' + m_] = 2 * sps.t.sf(PA['t' + m_].abs(), (PA.months - PA['k' + m_]).clip(lower=1))
    PA.loc[PA['t' + m_].isna(), 'p' + m_] = np.nan
PA.to_csv(WORK / 'F_path_alphas.csv', index=False)
rows = []
for label, g in [('Pooled', PA)] + [(c, PA[PA.cls == c]) for c in CLASSES]:
    row = dict(group=label, paths=len(g), mean_abs_alpha_M0=g.alpha0.abs().mean(), mean_abs_alpha_M1=g.alpha1.abs().mean())
    row['mean_abs_alpha_change'] = row['mean_abs_alpha_M1'] / row['mean_abs_alpha_M0'] - 1
    row['median_abs_alpha_M0'], row['median_abs_alpha_M1'] = g.alpha0.abs().median(), g.alpha1.abs().median()
    for m_ in ('0', '1'):
        row[f'share_abs_t_gt2_M{m_}'] = (g['t' + m_].abs() > 2).mean()
        row[f'share_BH10_M{m_}'] = (bh(g['p' + m_].to_numpy()) <= BH_LEVEL).mean()
    row['median_adjR2_M0'], row['median_adjR2_M1'] = g.adj0.median(), g.adj1.median()
    row['median_adjR2_gain'] = (g.adj1 - g.adj0).median()
    row['pass_mean_abs_alpha_falls_10pct'] = bool(row['mean_abs_alpha_change'] <= -PASS_ALPHA_FALL)
    rows.append(row)
F = pd.DataFrame(rows)
say(F.T.to_string())
say('(parameters: M0 has 2 incl. intercept; M1 has 1 + 8 effective factor columns because MKT = sum of the 8 components; '
    'because MKT = sum of the components, M1 spans the same space as the 7 group factors + F_M, so including the plug F_M '
    'is not what drives the alpha change: dropping MKT or F_M gives the identical alpha)')
say(f'Selection note: keeping paths present in >= {MIN_PATH_MONTHS} months uses future path presence (spec-mandated) and keeps only '
    f'{sub.MW.sum() / PF.MW.sum():.1%} of MW-months. The factors are contemporaneous realized payoffs, so this test is not out-of-sample pricing evidence.')
save(F, 'F_alpha_summary.csv')
RESULT['tables']['F'] = ['tables/F_alpha_summary.csv']
RESULT['headline']['F_pooled'] = {k: (float(v) if not isinstance(v, (bool, str)) else v) for k, v in F.iloc[0].items()} | dict(table='tables/F_alpha_summary.csv')
RESULT['headline']['F_pass'] = bool(F.iloc[0].pass_mean_abs_alpha_falls_10pct)

# ----------------------------------------------------------------------------------------------------------------
# (G) Figures
# ----------------------------------------------------------------------------------------------------------------
hline('(G) FIGURES')
import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, GRID = '#191919', '#666666', '#e7e7e7'
COL = {'L-pers': '#1757ac', 'L-reg': '#257de0', 'L-spor': '#84b9f3', 'L-new': '#6a4ce2', 'U-seen': '#f47230',
       'N-fam': '#f2a600', 'N-dev': '#ee7fac', 'M': '#8a8a8a'}
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': '#c2c2c2', 'axes.labelcolor': MUTED, 'xtick.color': MUTED,
                     'ytick.color': MUTED, 'text.color': INK, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6, 'axes.axisbelow': True,
                     'figure.facecolor': 'white', 'axes.facecolor': 'white'})
MINUS = '\u2212'
fmt = lambda v, d=1: f'{v:,.{d}f}'.replace('-', MINUS)

# G1: stacked bar, $M by group, per year and total
fig, ax = plt.subplots(figsize=(10.5, 4.8))
bars = list(real_year.index) + ['2021-2024' if TAG != 'final' else 'total']
tab = pd.concat([real_year[COMPONENTS], real_year[COMPONENTS].sum().to_frame().T.set_axis(['total'])])
tab.index = bars
pos_base, neg_base = np.zeros(len(tab)), np.zeros(len(tab))
for comp in COMPONENTS:
    v = tab[comp].to_numpy()
    base = np.where(v >= 0, pos_base, neg_base)
    ax.bar(range(len(tab)), v, bottom=base, width=0.62, color=COL[comp], edgecolor='white', linewidth=1.2,
           label={'M': 'F_M unexplained residual (no-exposure constraints, B error)'}.get(comp, comp))
    pos_base += np.where(v >= 0, v, 0)
    neg_base += np.where(v < 0, v, 0)
for i, tot in enumerate(tab.sum(axis=1)):
    ax.plot([i - 0.36, i + 0.36], [tot, tot], color=INK, lw=1.6)
    ax.text(i, pos_base[i] + 0.02 * pos_base.max(), f'net {fmt(tot)}', ha='center', va='bottom', fontsize=8.5)
ax.axhline(0, color='#c2c2c2', lw=0.8)
ax.set_xticks(range(len(tab)))
ax.set_xticklabels(tab.index)
ax.set_ylabel('FTR target profit, $M (real listing)')
ax.set_title('Retrospective accounting of realized FTR profit by constraint group (black tick = net total, kept paths)', loc='left', fontsize=10)
ax.legend(frameon=False, fontsize=8, loc='upper left', bbox_to_anchor=(1.01, 1.0))
fig.tight_layout()
fig.savefig(FIGS / 'G1_profit_by_group.png', dpi=150)
plt.close(fig)

# G2: binding-frequency quintile vs realized share of price
fig, axs = plt.subplots(1, 2, figsize=(10.2, 4.2))
x = B2.quintile.to_numpy()
YMAX = 2.0
ax = axs[0]
for label, vals, color in (('auction price lam^A', B2.auction_pooled_ratio, COL['L-reg']),
                           ('history price lam^H (rows with lam^H != 0)', B2.hist_pooled_ratio_nonzero, COL['U-seen'])):
    clipped = vals.clip(upper=YMAX)
    ax.plot(x, clipped, '-o', color=color, lw=2, ms=6, mec='white', label=label)
    for xi, v in zip(x, vals):
        if v > YMAX:
            ax.annotate(f'{v:.1f} (off scale)', (xi, YMAX), xytext=(6, -14), textcoords='offset points', fontsize=7.5, color=MUTED)
ax.axhline(1, color='#c2c2c2', lw=0.8)
ax.set_ylim(-0.1, YMAX + 0.1)
ax.set_title('Realized share of price: sum S / sum price (1 = fairly priced)', loc='left', fontsize=9)
ax.set_xlabel('Window binding hours of the constraint (class), bins from pooled quintile cut points')
ax.set_xticks(x, [f"{int(a)}-{int(b)} h" for a, b in zip(B2.window_hours_min, B2.window_hours_max)])
ax.legend(frameon=False, fontsize=8, loc='center left', bbox_to_anchor=(0.0, 0.55))
ax = axs[1]
ax.plot(x, B2.auction_share_S0, '-o', color=COL['L-reg'], lw=2, ms=6, mec='white', label='auction-priced constraint-months')
ax.set_title('Share of auction-priced constraint-months with S = 0', loc='left', fontsize=9)
ax.set_xlabel('Window binding hours of the constraint (class)')
ax.set_xticks(x, [f"{int(a)}-{int(b)} h" for a, b in zip(B2.window_hours_min, B2.window_hours_max)])
ax.set_ylim(0, 1)
ax.legend(frameon=False, fontsize=8, loc='upper right')
fig.tight_layout()
fig.savefig(FIGS / 'G2_quintile_share_of_price.png', dpi=150)
plt.close(fig)

# G3: shares listed
fig, ax = plt.subplots(figsize=(8.2, 4.4))
LCOL = {'real': COL['L-reg'], 'placebo': COL['U-seen'], 'history_topN': '#00b894', 'random': '#9a9a9a'}
LNAME = {'real': 'auction (month m)', 'placebo': 'placebo (month m-6)', 'history_topN': 'top-N history', 'random': 'random window devices'}
cats = ['seen', 'N-fam', 'N-dev']
width = 0.19
for j, lst in enumerate(LCOL):
    vals = [C[(C.category == c) & (C.list == lst)].mean_share.iloc[0] for c in cats]
    xs = np.arange(len(cats)) + (j - 1.5) * width
    ax.bar(xs, vals, width=width * 0.92, color=LCOL[lst], edgecolor='white', linewidth=1, label=LNAME[lst])
    for xx, v in zip(xs, vals):
        ax.text(xx, v + 0.008, f'{v:.2f}', ha='center', fontsize=7.5)
ax.set_xticks(range(len(cats)))
ax.set_xticklabels(['IDs seen in window', 'new ID, known device (N-fam)', 'new device (N-dev)'])
ax.set_ylabel('Share of realized |S| mass on a listed device')
ax.set_title('Does the auction list the constraints that later bind? (mean over months with a placebo)', loc='left', fontsize=10)
ax.legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(FIGS / 'G3_listing_shares.png', dpi=150)
plt.close(fig)

# G4: waterfall for 2024-06 Peak, top 3 paths by MW
wmonth, wcls = pd.Period('2024-06', freq='M'), 'Peak'
wctx = lib.month_context(wmonth, stats, BOOK.asof(wmonth), hier=args.hier)
wcase = lib.class_case(wctx, wcls, lib.auction_listing(wmonth, wcls, BOOK.asof(wmonth), CODES.asof(wmonth), wctx['rep']), stats)
wd, wp = wcase['df'], wcase['paths']
top3 = wp.sort_values('MW', ascending=False).head(3)
fig, axs = plt.subplots(3, 1, figsize=(9.2, 11.5))
wrows = []
for ax, (pi, pr) in zip(axs, top3.iterrows()):
    exposed = wd[wd.exposed]
    brow = exposed.brow.to_numpy()
    e = wctx['B'][brow][:, int(pr.di)] - wctx['B'][brow][:, int(pr.si)]
    contrib = e * exposed.c.to_numpy()
    order = np.argsort(-np.abs(contrib))[:6]
    items = [(f"{wctx['names'].name.get(exposed.index[i], exposed.index[i])[:40]}  [{exposed.group.iloc[i]}]", contrib[i]) for i in order]
    items.append(('all other exposed constraints', contrib.sum() - contrib[order].sum()))
    resid = float(wcase['resid'][pi])
    items.append(('mismatch M (see notes.md)', resid))
    total = pr.Y - pr.P
    assert abs(sum(v for _, v in items) - total) < 1e-6
    cum = 0.0
    for yi, (lab, v) in enumerate(items):
        ax.barh(yi, v, left=cum, color=COL['M'] if lab.startswith('mismatch') else (COL['L-reg'] if v >= 0 else COL['U-seen']),
                height=0.62, edgecolor='white', linewidth=1)
        ax.text(max(cum, cum + v) + 0.01 * abs(total + 1), yi, fmt(v, 0), va='center', fontsize=7.5)
        wrows.append(dict(source=pr.Source, sink=pr.Sink, MW=pr.MW, item=lab, value=v, cumulative_after=cum + v))
        cum += v
    yi = len(items)
    ax.barh(yi, total, color=INK, height=0.62)
    ax.text(max(0, total) + 0.01 * abs(total + 1), yi, f'profit Y {MINUS} P = {fmt(total, 0)}', va='center', fontsize=7.5)
    ax.axvline(0, color='#c2c2c2', lw=0.8)
    ax.set_yticks(range(len(items) + 1))
    ax.set_yticklabels([l for l, _ in items] + [f'target profit Y {MINUS} P'], fontsize=7.5)
    ax.invert_yaxis()
    ax.set_title(f'{pr.Source} to {pr.Sink}  ({pr.MW:,.0f} MW)   Y = {fmt(pr.Y, 0)}, P = {fmt(pr.P, 0)}', loc='left', fontsize=8.5)
    ax.set_xlabel('$/MW over the month\'s Peak hours')
    lo, hi = ax.get_xlim()
    ax.set_xlim(lo - 0.12 * (hi - lo), hi + 0.12 * (hi - lo))
fig.suptitle(f'Constraint excess returns e (S {MINUS} lam^A) for {wmonth} {wcls}: top 3 paths by MW', x=0.01, ha='left', fontsize=10)
fig.tight_layout(rect=(0, 0, 1, 0.98))
fig.savefig(FIGS / 'G4_waterfall_2024-06_peak.png', dpi=150)
plt.close(fig)
save(pd.DataFrame(wrows), 'G4_waterfall_data.csv')
RESULT['figures'] = {k: f'figures/{k}' for k in ['G1_profit_by_group.png', 'G2_quintile_share_of_price.png',
                                                 'G3_listing_shares.png', 'G4_waterfall_2024-06_peak.png']}
say('figures written:', sorted(p.name for p in FIGS.glob('*.png')))

# ----------------------------------------------------------------------------------------------------------------
# result.json
# ----------------------------------------------------------------------------------------------------------------
RESULT['runtime_minutes'] = (time.time() - T0) / 60
RESULT['spec'] = 'agents/experiments/E1-constraint-excess/spec.md'
H_ = RESULT['headline']
GLOSSARY = {
    'FTR': 'financial transmission right, a bet on the day-ahead (DA) congestion price difference between a source and a sink node',
    'target profit': 'contractual congestion target minus the auction clearing price (Y - P); not cash profit, not net of fees or collateral',
    'F_g': 'market group factor: MW-weighted target profit per MWh earned by FTR holders from constraints of group g',
    'S': 'realized DA congestion payment of a constraint over the class hours (sum of shadow prices mu); negative when binding (DA sign)',
    'lam^A': 'auction price of a constraint in DA sign = minus the published marginal cost of the Tier-1 auction rows; 0 if not Tier-1',
    'lam^H': 'history price = trailing 12-month mean of S scaled to the delivery month hours (uses no auction information)',
    'Tier-1': 'auction constraint rows whose DeviceName starts with a DA constraint ID ("<id>:"), so they carry a price for that DA constraint',
    'listed': 'a DA constraint is listed if its branch family matches ANY auction row of the month (any tier) or it is Tier-1; a listed '
              'constraint that is not Tier-1 has lam^A = 0, i.e. it is priced at zero although listed',
    'L-pers / L-reg / L-spor': 'listed constraints in the trailing window that were active (>= 10 binding class hours) in >= 8 / 4-7 / <= 3 window months',
    'U-seen': 'in the trailing window but not listed by the auction',
    'N-fam': 'not in the window, but a new constraint ID on a branch family that is in the window (new contingency on a known line)',
    'N-dev': 'not in the window and a new branch family (new device); it has no exposure, so its payoff sits in F_M',
    'L-new': 'listed by the auction but not in the window',
    'F_M': 'unexplained residual of path profit after the constraint terms: B error, constraints with no exposure (N-dev, some L-new)',
    'S/price': 'realized S divided by the auction (or history) price of the same constraint-month; 1 means fairly priced',
    'BH': 'Benjamini-Hochberg false discovery rate adjustment (q-values); NW t: Newey-West t-statistic with 3 lags',
    'M0 / M1': 'path alpha models: G = alpha + beta MKT; M1 adds the 7 group factors and F_M (MKT is their exact sum, so M1 spans the same space as the 8 components)',
}
SOFTWARE_CHECKS = dict(
    note='Bookkeeping and software checks, not findings. The identity holds by construction (F_M is the per-path residual).',
    identity_check_max_error=RESULT.pop('identity_check_max_error'),
    lock_check='load_awards(2025-01) raised HoldoutLocked in this run' if not args.final else '--final',
    holdout_locked_run=(not args.final), coverage=RESULT.pop('coverage'), coverage_dollars=RESULT.pop('coverage_dollars'))
PAYOFF = {k: H_.pop(k) for k in list(H_) if k.startswith('A_')}
# plain-words summary of the headline numbers (units: $/MWh of target profit unless stated)
pf = lambda g: PAYOFF[f'A_pooled_F_{g}']
OUT_JSON = dict(
    mode=RESULT['mode'], months=RESULT['months'], runtime_minutes=RESULT['runtime_minutes'], spec=RESULT['spec'],
    plain_words=dict(
        what_it_is='Decomposes MISO FTR target profit into the congestion on constraints the auction priced, constraints it listed '
                   'but did not price, and constraints it did not list, using the DA sign convention (S negative when binding, '
                   'lam^A = -marginal cost).',
        units='F_g in $/MWh of target profit on kept paths (MW-weighted, both classes pooled unless stated); dollars in $M of '
              'target profit on kept paths (not the market total); S and lam in $/MW over the month; shares are fractions.',
        retrospective_accounting=f"Payoff accounting, not pricing evidence: kept-path target profit ${PAYOFF['A_total_profit_M']:,.1f}M "
                                 f"(${SOFTWARE_CHECKS['coverage_dollars']['all_awards_M']:,.1f}M over all awards). Unlisted in-window "
                                 f"constraints (U-seen) carry {pf('U-seen')['mean']:+.4f} $/MWh because their auction price is zero "
                                 'by definition, so their contribution is the realized DA payment on constraints the auction did not '
                                 'price. It says where the money was, not that the auction mispriced it.',
        selection_caveat='Listed constraints earn less than they cost (L-spor negative), but a stale placebo list from month m-6 is at least '
                         'as negative and real minus placebo is not significant for L-spor; this is a selection pattern of any list '
                         'built on past binding, not evidence that the auction over-prices.',
        scope_of_D='The Fama-MacBeth comparison (D) covers Tier-1 (auction-priced) constraint-months with exposure only. U-seen, N-fam and '
                   'N-dev, about half of realized |S| mass (tables/coverage_group_mass.csv), are outside it, so its conclusion applies '
                   'to priced constraints only.',
        mechanical_comparison='In (C) the N-dev "real beats history/random" comparison is mechanical: history and random lists contain '
                              'window families only and cannot list a new device.',
        F_test='The path alpha test (F) uses contemporaneous realized payoff factors, selects paths on future presence (>= half of '
               'months), and is not out-of-sample pricing evidence.'),
    glossary=GLOSSARY, software_checks=SOFTWARE_CHECKS,
    retrospective_payoff_accounting=PAYOFF,
    findings=H_, tables=RESULT['tables'], figures=RESULT['figures'])
json.dump(OUT_JSON, open(OUT / 'result.json', 'w'), indent=1, default=float)
hline(f'DONE in {RESULT["runtime_minutes"]:.1f} min; result.json written to {OUT / "result.json"}')
