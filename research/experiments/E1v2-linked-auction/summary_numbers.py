"""Numbers for the two-page summary that were not yet saved. Reads saved tables only (no market data).

    .venv/bin/python research/experiments/E1v2-linked-auction/summary_numbers.py

1. tables/S_pooled_seen.csv: each listed group pooled with its unlisted twin (same window-activity bucket), all seen,
   and N-fam + M; $M 2021-2024, pooled monthly $/MWh, NW(3) t (lib.hac_mean), share of months > 0.
   Input: tables/A2_group_monthly_with_U_split.csv.
2. tables/S_coverage.csv: dollar coverage of the window B at the base ridge lambda, by year and total. Auction side:
   attributed / actual charge. DA side: (payoff - payoff residual) / payoff, payoff = profit + actual charge.
   Input: tables/M_oracle_monthly.csv.
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib  # noqa: E402

T = HERE / 'tables'
R = pd.read_csv(T / 'A2_group_monthly_with_U_split.csv')
mwh = R.drop_duplicates(['month', 'cls']).groupby('month').mwh.sum()
sets = {'Persistent (L+U)': ['L-pers', 'U-pers'], 'Regular (L+U)': ['L-reg', 'U-reg'],
        'Sporadic (L+U)': ['L-spor', 'U-spor'],
        'All seen (L+U)': ['L-pers', 'L-reg', 'L-spor', 'U-pers', 'U-reg', 'U-spor'],
        'Listed seen (L-pers, L-reg, L-spor)': ['L-pers', 'L-reg', 'L-spor'],
        'Unlisted seen (U-pers, U-reg, U-spor)': ['U-pers', 'U-reg', 'U-spor'],
        'N-fam + M': ['N-fam', 'M'], 'Total': sorted(R.group.unique())}
out = []
for k, g in sets.items():
    d = R[R.group.isin(g)].groupby('month').dollars.sum().reindex(mwh.index).fillna(0.0)
    s = d / mwh
    mean, t, _ = lib.hac_mean(s.to_numpy(), s.index)
    out.append(dict(item=k, dollars_M=d.sum() / 1e6, mean_per_mwh=mean, nw_t=t, share_months_pos=float((s > 0).mean())))
P = pd.DataFrame(out)
P.to_csv(T / 'S_pooled_seen.csv', index=False)

M = pd.read_csv(T / 'M_oracle_monthly.csv')
M = M[M.lam == 1e4].assign(year=lambda d: d.month.str[:4])
cov = M.groupby('year')[['profit', 'actual_charge', 'attributed_charge', 'M_payoff']].sum()
cov.loc['Total'] = cov.sum()
cov['payoff'] = cov.profit + cov.actual_charge
cov['charge_attributed_share'] = cov.attributed_charge / cov.actual_charge
cov['payoff_reproduced_share'] = (cov.payoff - cov.M_payoff) / cov.payoff
cov[['profit', 'actual_charge', 'attributed_charge', 'payoff', 'M_payoff']] /= 1e6
cov.to_csv(T / 'S_coverage.csv')
pd.set_option('display.width', 200)
print(P.round(4).to_string())
print(cov.round(3).to_string())
