"""E1v2 follow-up: split U-seen (in window, not listed by the month-m auction) by window activity, as the listed groups.

    OMP_NUM_THREADS=4 .venv/bin/python research/experiments/E1v2-linked-auction/u_split.py

U-pers / U-reg / U-spor use the same cut as L-pers / L-reg / L-spor: active window months (>= 10 binding class hours)
>= 8, 4..7, < 4. Dollars per constraint use the constraint route X_k * c_k (lib.class_case asserts it equals the path
route). Output: tables/A2_group_dollars_with_U_split.csv, tables/A2_group_factors_with_U_split.csv. 2021-2024 only.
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
    sys.exit('FINAL_HOLDOUT is set: this follow-up runs on 2021-2024 only.')
try:
    da.load_awards('2025-01')
    sys.exit('LOCK CHECK FAILED')
except da.HoldoutLocked:
    pass

MONTHS = list(da.delivery_months())
BOOK = lib.NameBook(final=False, frozen_dir=da.ROOT / 'work/experiments/E1v2', hash_file=HERE / 'tables' / 'frozen_name_table.sha256')
BOOK.freeze_dev()
CODES = lib.CodeBook(list(pd.period_range('2020-12', MONTHS[-1], freq='M')), BOOK)
stats = pickle.load(open(da.ROOT / 'work/experiments/E1/month_stats.pkl', 'rb'))


def sub(row):
    g = row.group
    if g != 'U-seen':
        return g
    return 'U-pers' if row.active >= 8 else ('U-reg' if row.active >= 4 else 'U-spor')


rows = []
for month in MONTHS:
    ctx = lib.month_context(month, stats, BOOK.asof(month))
    for cls in CLASSES:
        listing = lib.auction_listing(month, cls, BOOK.asof(month), CODES.asof(month), ctx['rep'])
        case = lib.class_case(ctx, cls, listing, stats)
        df = case['df'][case['df'].exposed].copy()
        df['grp'] = [sub(r) for r in df.itertuples()]
        df['dollars'] = df.X * df.c
        g = df.groupby('grp').agg(dollars=('dollars', 'sum'), n=('dollars', 'size'), abs_S=('S', lambda s: s.abs().sum()))
        # check: U sub-groups add back to the original U-seen total
        u_orig = case['num'][lib.GROUPS.index('U-seen')]
        u_sum = g.loc[g.index.str.startswith('U-'), 'dollars'].sum()
        assert abs(u_orig - u_sum) < 1e-6 * max(1.0, abs(u_orig)), (month, cls, u_orig, u_sum)
        for grp, r in g.iterrows():
            rows.append(dict(month=str(month), cls=cls, group=grp, dollars=r.dollars, n=r.n, abs_S=r.abs_S, mwh=case['mwh']))
        rows.append(dict(month=str(month), cls=cls, group='M', dollars=case['num'][-1], n=0, abs_S=0.0, mwh=case['mwh']))
    print(month, flush=True)

R = pd.DataFrame(rows)
order = ['L-pers', 'L-reg', 'L-spor', 'L-new', 'U-pers', 'U-reg', 'U-spor', 'N-fam', 'M']
tot = R.groupby('group').agg(dollars_M=('dollars', lambda x: x.sum() / 1e6), constraint_months=('n', 'sum'),
                             abs_S=('abs_S', 'sum')).reindex(order)
tot.loc['Total'] = [tot.dollars_M.sum(), tot.constraint_months.sum(), tot.abs_S.sum()]
tot['share_abs_S_exposed'] = tot.abs_S / tot.loc[order, 'abs_S'].sum()

# pooled monthly $/MWh (sum over classes of dollars / sum of MWh), NW(3) t, share of months > 0
mwh = R.drop_duplicates(['month', 'cls']).groupby('month').mwh.sum()
fac = []
for grp in order:
    s = R[R.group == grp].groupby('month').dollars.sum().reindex(mwh.index).fillna(0.0) / mwh
    mean, t, _ = lib.hac_mean(s.to_numpy(), s.index)
    fac.append(dict(group=grp, mean_F=mean, nw_t=t, share_months_pos=float((s > 0).mean()), months=len(s)))
F = pd.DataFrame(fac).set_index('group')
out = tot.join(F)
out.to_csv(HERE / 'tables' / 'A2_group_dollars_with_U_split.csv')
R.to_csv(HERE / 'tables' / 'A2_group_monthly_with_U_split.csv', index=False)
pd.set_option('display.width', 200)
print(out.round(4).to_string())
