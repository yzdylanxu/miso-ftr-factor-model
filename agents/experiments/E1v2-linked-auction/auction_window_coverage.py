"""E1v2 follow-up: auction-charge coverage when B is fit on the window ending at the auction month.

    OMP_NUM_THREADS=4 .venv/bin/python agents/experiments/E1v2-linked-auction/auction_window_coverage.py

Baseline: B from DA months m-13..m-2 (one-month buffer, as everywhere else).
Auction-month: B from DA months m-12..m-1, so the last in-sample month is the month the auction for m is held.
Everything else (linking, names, codes, awards, ridge lambda 1e4) is unchanged; the window table, in-window sets and
representative IDs follow the window. The baseline must reproduce tables/S_coverage.csv. 2021-2024 only.
Output: tables/AW_auction_window_coverage.csv (by year and total), tables/AW_auction_window_monthly.csv,
logs/auction_window_coverage.log. Shifted-window B are cached under work/agents/E1_auction_window/exposures.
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

BASE_WINDOW, BASE_OUT, BASE_EXPO = da.window, da.OUT, da.window_exposures
ALT_OUT = da.ROOT / 'work/agents/E1_auction_window'


def auction_window(month):
    """Up to 12 months ending at m-1 (the auction month)."""
    month = da.check(month)
    return pd.period_range(max(da.FIRST_DATA, month - 12), month - 1, freq='M')


def alt_exposures(month, alpha=da.LAMBDA):
    da.OUT = ALT_OUT            # separate cache: the baseline cache is keyed by delivery month only
    try:
        return BASE_EXPO(month, alpha)
    finally:
        da.OUT = BASE_OUT


def set_mode(mode):
    da.window = auction_window if mode == 'auction_month' else BASE_WINDOW
    da.window_exposures = alt_exposures if mode == 'auction_month' else BASE_EXPO


MONTHS = list(da.delivery_months())
BOOK = lib.NameBook(final=False, frozen_dir=da.ROOT / 'work/agents/E1v2', hash_file=HERE / 'tables' / 'frozen_name_table.sha256')
BOOK.freeze_dev()
CODES = lib.CodeBook(list(pd.period_range('2020-12', MONTHS[-1], freq='M')), BOOK)
stats = pickle.load(open(da.ROOT / 'work/agents/E1/month_stats.pkl', 'rb'))

rows = []
for month in MONTHS:
    for mode in ('baseline', 'auction_month'):
        set_mode(mode)
        ctx = lib.month_context(month, stats, BOOK.asof(month))
        for cls in CLASSES:
            listing = lib.auction_listing(month, cls, BOOK.asof(month), CODES.asof(month), ctx['rep'])
            case = lib.class_case(ctx, cls, listing, stats)
            mw = case['paths'].MW.to_numpy()
            rows.append(dict(month=str(month), cls=cls, mode=mode, actual_charge=case['actual_charge'],
                             attributed_charge=case['attributed_charge'], payoff=case['paths'].Y.to_numpy() @ mw,
                             M_payoff=case['M_payoff'], M_charge=case['M_charge'], mw_kept=case['mw_kept']))
    set_mode('baseline')
    print(month, flush=True)

R = pd.DataFrame(rows)
R.to_csv(HERE / 'tables' / 'AW_auction_window_monthly.csv', index=False, float_format='%.6g')
R['year'] = R.month.str[:4]
cols = ['actual_charge', 'attributed_charge', 'payoff', 'M_payoff', 'M_charge', 'mw_kept']
Y = R.groupby(['mode', 'year'])[cols].sum() / 1e6
T = R.groupby('mode')[cols].sum() / 1e6
T['year'] = 'Total'
Y = pd.concat([Y.reset_index(), T.reset_index()])
Y['mw_kept'] *= 1e6
Y['charge_attributed_share'] = Y.attributed_charge / Y.actual_charge
Y['payoff_reproduced_share'] = 1 - Y.M_payoff / Y.payoff
Y['M'] = Y.M_payoff - Y.M_charge

# the baseline must reproduce the saved coverage table
S = pd.read_csv(HERE / 'tables' / 'S_coverage.csv').set_index('year')
b = Y[Y['mode'] == 'baseline'].set_index('year')
for y in S.index.astype(str):
    for c in ['actual_charge', 'attributed_charge', 'M_payoff', 'payoff']:
        assert np.isclose(b.loc[y, c], S.loc[y, c], rtol=1e-6), (y, c)
Y.to_csv(HERE / 'tables' / 'AW_auction_window_coverage.csv', index=False, float_format='%.6g')
pd.set_option('display.width', 200)
print('Baseline reproduces tables/S_coverage.csv.')
print(Y[['mode', 'year', 'actual_charge', 'attributed_charge', 'charge_attributed_share', 'payoff_reproduced_share', 'M']]
      .round(4).to_string(index=False))
