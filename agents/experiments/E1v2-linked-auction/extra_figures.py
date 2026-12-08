"""E1v2 report figures: L1 auction marginal cost by link status per year; L2 mismatch split per year."""
from pathlib import Path
import pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE = Path(__file__).resolve().parent
T, F = HERE / 'tables', HERE / 'figures'
c = pd.read_csv(T / 'coverage_by_month.csv')
c['year'] = c.month.str[:4]
cols = ['tier1_mc_share', 'exact_mc_share', 'branch_mc_share', 'none_mc_share']
lab = ['Tier-1: DA ID in DeviceName', 'Exact: branch + contingency code', 'Branch only (line-level price)', 'Not linked']
col = ['#2a6f97', '#61a5c2', '#a9d6e5', '#bdbdbd']
y = c.groupby('year')[cols].mean()
y.loc['All'] = c[cols].mean()
y.to_csv(T / 'L1_link_status_mc_share_by_year.csv')
fig, ax = plt.subplots(figsize=(7, 3.4))
left = 0
for k, l, cc in zip(cols, lab, col):
    ax.barh(y.index, y[k], left=left, color=cc, label=l)
    left = left + y[k]
ax.invert_yaxis(); ax.set_xlim(0, 1); ax.set_xlabel('Share of auction marginal cost (mean over class-months)')
ax.legend(frameon=False, fontsize=7.5, ncol=2, loc='upper center', bbox_to_anchor=(0.5, -0.22))
for sp in ('top', 'right'): ax.spines[sp].set_visible(False)
fig.tight_layout(); fig.savefig(F / 'L1_link_status.png', dpi=150); plt.close(fig)
m = pd.read_csv(T / 'A_mismatch_split_by_year_M.csv').set_index('year')
fig, ax = plt.subplots(figsize=(7, 3.2))
yrs = [i for i in m.index if i != 'Total']
x = range(len(yrs))
ax.bar([i - 0.25 for i in x], m.loc[yrs, 'M_payoff'], 0.25, color='#e07a5f', label='Payoff not explained by B x S (new devices, B error)')
ax.bar(x, -m.loc[yrs, 'M_charge'], 0.25, color='#3d405b', label='minus auction charge not attributed')
ax.bar([i + 0.25 for i in x], m.loc[yrs, 'M'], 0.25, color='#bdbdbd', label='Mismatch M (sum)')
ax.axhline(0, color='k', lw=0.6); ax.set_xticks(list(x), yrs); ax.set_ylabel('$M (kept paths)')
ax.legend(frameon=False, fontsize=7.5)
for sp in ('top', 'right'): ax.spines[sp].set_visible(False)
fig.tight_layout(); fig.savefig(F / 'L2_mismatch_split.png', dpi=150); plt.close(fig)
print(y.round(3)); print(m.round(1))
