"""Shuffled-B placebo for the group dollars: does the seen/unseen and listed/unlisted pattern need the real map?

    OMP_NUM_THREADS=4 .venv/bin/python research/experiments/E1v2-linked-auction/shuffle_placebo.py

Same pipeline as u_split.py (lib.class_case, same listing, groups, months). The only change: B's node columns are
permuted, either within utility area (node-name prefix) or across all nodes. Draw 0 uses the fit_benchmark.py seed
sequence (seed YYYYMM); draws 1..4 use seed (YYYYMM, d). Groups, S, auction prices and awards are unchanged, so
total profit is unchanged; only its split moves. The real-B run must reproduce tables/A2_group_monthly_with_U_split.csv.
Outputs: tables/P_shuffle_monthly.csv, tables/P_shuffle_summary.csv, logs/shuffle_placebo.log. 2021-2024 only.
"""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib  # noqa: E402
from lib import CLASSES, da  # noqa: E402

if da.unlocked():
    sys.exit('FINAL_HOLDOUT is set: 2021-2024 only.')
DRAWS = 5
MONTHS = list(da.delivery_months())
BOOK = lib.NameBook(final=False, frozen_dir=da.ROOT / 'work/experiments/E1v2', hash_file=HERE / 'tables' / 'frozen_name_table.sha256')
BOOK.freeze_dev()
CODES = lib.CodeBook(list(pd.period_range('2020-12', MONTHS[-1], freq='M')), BOOK)
stats = pickle.load(open(da.ROOT / 'work/experiments/E1/month_stats.pkl', 'rb'))
SETS = {'listed_seen': ['L-pers', 'L-reg', 'L-spor'], 'unlisted_seen': ['U-pers', 'U-reg', 'U-spor'],
        'unseen': ['L-new', 'N-fam', 'M']}


def sub(row):
    g = row.group
    if g != 'U-seen':
        return g
    return 'U-pers' if row.active >= 8 else ('U-reg' if row.active >= 4 else 'U-spor')


def perms(month, nodes):
    area = np.array([n.split('.')[0] for n in nodes])
    out = []
    for d in range(DRAWS):
        rng = np.random.default_rng(int(str(month).replace('-', '')) if d == 0
                                    else [int(str(month).replace('-', '')), d])
        p_all = rng.permutation(len(nodes))
        p_area = np.arange(len(nodes))
        for a in np.unique(area):
            idx = np.where(area == a)[0]
            p_area[idx] = idx[rng.permutation(len(idx))]
        out += [('shuffle_area', d, p_area), ('shuffle_all', d, p_all)]
    return out


rows = []
for month in MONTHS:
    ctx = lib.month_context(month, stats, BOOK.asof(month))
    B0 = ctx['B']
    runs = [('real', 0, None)] + perms(month, np.asarray(ctx['nodes']))
    for cls in CLASSES:
        listing = lib.auction_listing(month, cls, BOOK.asof(month), CODES.asof(month), ctx['rep'])
        for kind, d, p in runs:
            ctx['B'] = B0 if p is None else B0[:, p]
            case = lib.class_case(ctx, cls, listing, stats)
            df = case['df'][case['df'].exposed].copy()
            df['grp'] = [sub(r) for r in df.itertuples()]
            dol = (df.X * df.c).groupby(df.grp).sum()
            rec = dict(month=str(month), cls=cls, kind=kind, draw=d, mwh=case['mwh'], M=case['num'][-1],
                       M_payoff=case['M_payoff'], M_charge=case['M_charge'],
                       attributed_charge=case['attributed_charge'], actual_charge=case['actual_charge'],
                       path_r2=case['path_r2'])
            for g in ['L-pers', 'L-reg', 'L-spor', 'L-new', 'U-pers', 'U-reg', 'U-spor', 'N-fam']:
                rec[g] = dol.get(g, 0.0)
            rows.append(rec)
    ctx['B'] = B0
    print(month, flush=True)

R = pd.DataFrame(rows)
R.to_csv(HERE / 'tables/P_shuffle_monthly.csv', index=False, float_format='%.6g')

# the real-B run must reproduce the published group dollars
A2 = pd.read_csv(HERE / 'tables/A2_group_monthly_with_U_split.csv')
pub = A2.pivot_table(index=['month', 'cls'], columns='group', values='dollars', aggfunc='sum').fillna(0.0)
real = R[R.kind == 'real'].set_index(['month', 'cls'])
for g in pub.columns:
    assert np.allclose(real[g].reindex(pub.index).to_numpy(), pub[g].to_numpy(), rtol=1e-6, atol=1.0), g

out = []
mwh = R[R.kind == 'real'].groupby('month').mwh.sum()
for (kind, d), G in R.groupby(['kind', 'draw']):
    m = G.groupby('month').sum(numeric_only=True)
    rec = dict(kind=kind, draw=d)
    for name, gs in SETS.items():
        s = m[gs].sum(axis=1)
        _, t, _ = lib.hac_mean((s / mwh).to_numpy(), s.index)
        rec[name + '_M'], rec[name + '_t'], rec[name + '_pos'] = s.sum() / 1e6, t, float((s > 0).mean())
    seen = m[SETS['listed_seen'] + SETS['unlisted_seen']].sum(axis=1)
    _, t, _ = lib.hac_mean((seen / mwh).to_numpy(), seen.index)
    rec.update(all_seen_M=seen.sum() / 1e6, all_seen_t=t, all_seen_pos=float((seen > 0).mean()),
               M_M=m.M.sum() / 1e6, M_payoff_M=m.M_payoff.sum() / 1e6, M_charge_M=m.M_charge.sum() / 1e6,
               total_M=(m[SETS['listed_seen'] + SETS['unlisted_seen'] + ['L-new', 'N-fam', 'M']].sum(axis=1)).sum() / 1e6,
               charge_attributed_share=m.attributed_charge.sum() / m.actual_charge.sum(),
               payoff_reproduced_share=1 - m.M_payoff.sum() / (m.actual_charge.sum() + (seen + m[['L-new', 'N-fam', 'M']].sum(axis=1)).sum()),
               path_r2_mean=G.path_r2.mean())
    out.append(rec)
S = pd.DataFrame(out)
S.to_csv(HERE / 'tables/P_shuffle_summary.csv', index=False, float_format='%.6g')
pd.set_option('display.width', 250)
cols = ['kind', 'draw', 'listed_seen_M', 'unlisted_seen_M', 'all_seen_M', 'all_seen_t', 'unseen_M', 'unseen_t',
        'M_payoff_M', 'M_charge_M', 'total_M', 'charge_attributed_share', 'payoff_reproduced_share']
print(S[cols].round(3).to_string(index=False))
