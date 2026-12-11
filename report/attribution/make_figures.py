"""Figures and supporting numbers for the standalone attribution paper (report/attribution/attribution.tex).

    OMP_NUM_THREADS=4 .venv/bin/python report/attribution/make_figures.py

Reads saved tables only: research/experiments/E1v2-linked-auction/tables/ (heldout_points_2022-06_Peak.csv comes
from heldout_points.py there) and, if present, the cached window exposures in work/experiments/exposures/ (shapes
only; without the cache the saved tables/window_sizes.csv is reused). 2021-2024 only.
Writes figures/*.pdf and tables/*.csv next to this file.
"""
import glob
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
T = ROOT / 'research/experiments/E1v2-linked-auction/tables'
FIG, TAB = HERE / 'figures', HERE / 'tables'
FIG.mkdir(exist_ok=True)
TAB.mkdir(exist_ok=True)
BLUE, ORANGE, AQUA, YELLOW, GRAY, INK, INK2 = '#2b6cb0', '#dd6b20', '#2c9c84', '#e0a526', '#9a9a9a', '#1a1a1a', '#555555'
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': '#999999', 'axes.labelcolor': INK, 'xtick.color': INK2,
                     'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
                     'grid.color': '#e8e8e8', 'grid.linewidth': 0.6, 'axes.axisbelow': True,
                     'font.family': 'DejaVu Sans', 'pdf.fonttype': 42})


def save(fig, name):
    fig.savefig(FIG / f'{name}.pdf', bbox_inches='tight')
    plt.close(fig)


# 0. Sample facts used in the text: window sizes (from cached B), kept MW share
rows = []
for f in sorted(glob.glob(str(ROOT / 'work/experiments/exposures/20*-a10000.npz'))):
    m = re.search(r'(\d{4}-\d{2})-a', f).group(1)
    if '2021-01' <= m <= '2024-12':
        z = np.load(f)
        rows.append(dict(month=m, constraint_ids=len(z['ids']), nodes=len(z['nodes'])))
if rows:
    W = pd.DataFrame(rows)
    W.to_csv(TAB / 'window_sizes.csv', index=False)
else:
    W = pd.read_csv(TAB / 'window_sizes.csv')
assert len(W) == 48
C = pd.read_csv(T / 'coverage_by_month.csv')
sample = dict(windows=len(W), ids_min=W.constraint_ids.min(), ids_max=W.constraint_ids.max(),
              nodes_min=W.nodes.min(), nodes_max=W.nodes.max(), kept_mw_share_mean=C.kept_mw_share.mean(),
              auction_rows_per_class_month=C.rows.mean(), tier1_rows_per_class_month=C.tier1_rows.mean())
pd.Series(sample).to_csv(TAB / 'sample_facts.csv', header=['value'])
print(pd.Series(sample).round(4).to_string())

# 1. Link status by year
L = pd.read_csv(T / 'L1_link_status_mc_share_by_year.csv').set_index('year')
parts = [('tier1_mc_share', 'DA ID printed in the auction name', BLUE),
         ('exact_mc_share', 'Line + outage-code dictionary', AQUA),
         ('branch_mc_share', 'Line only', YELLOW), ('none_mc_share', 'Not linked', '#d4d4d4')]
fig, ax = plt.subplots(figsize=(6.0, 2.1))
ys = list(L.index)[::-1]
left = np.zeros(len(ys))
for col, lab, c in parts:
    v = L.loc[ys, col].to_numpy() * 100
    ax.barh(ys, v, left=left, color=c, edgecolor='white', linewidth=1.2, height=0.7, label=lab)
    for y, l, w in zip(ys, left, v):
        if w > 5:
            ax.text(l + w / 2, y, f'{w:.0f}', ha='center', va='center', color=INK, fontsize=8)
    left += v
ax.set_xlim(0, 100)
ax.set_xlabel('Share of auction marginal cost (%)')
ax.grid(axis='y', visible=False)
ax.legend(ncol=2, loc='upper center', bbox_to_anchor=(0.5, -0.32), frameon=False, fontsize=8, handlelength=1.2)
save(fig, 'fig_links')

# 2. Held-out auction fit: one class-month scatter + mean R^2 over 96 class-months
P = pd.read_csv(T / 'heldout_points_2022-06_Peak.csv')
E = pd.read_csv(T / 'E_benchmark.csv').set_index('kind')
fig = plt.figure(figsize=(6.4, 2.5))
gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.35], wspace=0.42)
for i, (col, ttl, c) in enumerate((('pred_real', 'Estimated map', BLUE), ('pred_shuffle_area', 'Shuffled within area', GRAY))):
    ax = fig.add_subplot(gs[0, i])
    r2 = 1 - ((P.actual - P[col]) ** 2).sum() / ((P.actual - P.actual.mean()) ** 2).sum()
    ax.scatter(P.actual, P[col], s=3, color=c, alpha=0.5, linewidths=0)
    lo, hi = np.percentile(P.actual, [0.2, 99.8])
    pad = 0.08 * (hi - lo)
    ax.plot([lo - pad, hi + pad], [lo - pad, hi + pad], color=INK, lw=0.8, ls='--')
    ax.set_xlim(lo - pad, hi + pad)
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_title(f'{ttl}\n$R^2$ = {r2:.3f}', fontsize=9, color=INK)
    ax.set_xlabel('Actual ($/MWh)')
    if i == 0:
        ax.set_ylabel('Predicted, held out ($/MWh)')
ax = fig.add_subplot(gs[0, 2])
tests = [('r2_node_mean', 'Nodes'), ('r2_area_mean', 'Whole\nareas'), ('r2_path_mean', 'Awarded\npaths')]
kinds = [('real', 'Estimated map', BLUE), ('shuffle_area', 'Shuffled in area', GRAY), ('shuffle_all', 'Shuffled, all', '#cccccc')]
x = np.arange(len(tests))
w = 0.27
for j, (k, lab, c) in enumerate(kinds):
    v = [max(E.loc[k, t], -0.5) for t, _ in tests]
    bars = ax.bar(x + (j - 1) * w, v, w - 0.03, color=c, label=lab)
    if k == 'real':
        for b, (t, _) in zip(bars, tests):
            ax.text(b.get_x() + b.get_width() / 2, E.loc[k, t] + 0.03, f'{E.loc[k, t]:.2f}', ha='center', fontsize=7)
ax.axhline(0, color=INK2, lw=0.7)
ax.set_xticks(x, [l for _, l in tests], fontsize=8)
ax.set_ylim(-0.55, 1.12)
ax.set_title('Mean of 96 class-months\n(axis cut at $-0.5$)', fontsize=9, color=INK)
ax.grid(axis='x', visible=False)
ax.legend(frameon=False, fontsize=7, loc='lower left', bbox_to_anchor=(0, -0.02), handlelength=1)
save(fig, 'fig_fit')

# 3. Attribution by group: seen (by history) vs unseen
S = pd.read_csv(T / 'S_pooled_seen.csv').set_index('item')
A = pd.read_csv(T / 'A2_group_dollars_with_U_split.csv').set_index('group')
grp = [('Seen, persistent (8+ active months)', S.loc['Persistent (L+U)', 'dollars_M'], S.loc['Persistent (L+U)', 'nw_t'], BLUE),
       ('Seen, regular (4-7 active months)', S.loc['Regular (L+U)', 'dollars_M'], S.loc['Regular (L+U)', 'nw_t'], BLUE),
       ('Seen, sporadic (under 4 active months)', S.loc['Sporadic (L+U)', 'dollars_M'], S.loc['Sporadic (L+U)', 'nw_t'], BLUE),
       ('New constraint ID, priced by auction', A.loc['L-new', 'dollars_M'], A.loc['L-new', 'nw_t'], ORANGE),
       ('New contingency on a known line', A.loc['N-fam', 'dollars_M'], A.loc['N-fam', 'nw_t'], ORANGE),
       ('Not reached by the map (M)', A.loc['M', 'dollars_M'], A.loc['M', 'nw_t'], ORANGE)]
assert abs(sum(g[1] for g in grp) - A.loc['Total', 'dollars_M']) < 1e-6
fig, ax = plt.subplots(figsize=(6.2, 2.6))
yy = np.arange(len(grp))[::-1]
for y, (lab, v, t, c) in zip(yy, grp):
    ax.barh(y, v, color=c, height=0.62)
    ax.text(v + 2, y, f'{v:.1f}  (t = {t:.1f})', va='center', fontsize=8, color=INK)
ax.set_yticks(yy, [g[0] for g in grp], fontsize=8)
ax.set_xlim(0, 150)
ax.axvline(0, color=INK2, lw=0.7)
ax.set_xlabel('Buyer profit, 2021-2024 ($M)')
ax.grid(axis='y', visible=False)
save(fig, 'fig_attribution')
pd.DataFrame(grp, columns=['group', 'dollars_M', 'nw_t', 'color']).drop(columns='color').to_csv(TAB / 'attribution_groups.csv', index=False)

# 4. Cumulative profit: seen vs unseen
R = pd.read_csv(T / 'A2_group_monthly_with_U_split.csv')
unseen = ['L-new', 'N-fam', 'M']
mon = R.groupby(['month', R.group.isin(unseen).map({True: 'unseen', False: 'seen'})]).dollars.sum().unstack().fillna(0) / 1e6
mon.index = pd.to_datetime(mon.index)
cum = mon.cumsum()
fig, ax = plt.subplots(figsize=(6.0, 2.4))
for col, lab, c in (('unseen', 'Unseen congestion', ORANGE), ('seen', 'Constraints seen in the past year', BLUE)):
    ax.plot(cum.index, cum[col], color=c, lw=2, label=lab)
    ax.text(cum.index[-1] + pd.Timedelta(days=25), cum[col].iloc[-1], f'{cum[col].iloc[-1]:.0f}', va='center', fontsize=8)
ax.axhline(0, color=INK2, lw=0.7)
ax.set_ylabel('Cumulative profit ($M)')
ax.xaxis.set_major_locator(mdates.YearLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
ax.legend(frameon=False, loc='upper left', fontsize=8)
ax.grid(axis='x', visible=False)
save(fig, 'fig_cumulative')
mon.to_csv(TAB / 'monthly_seen_unseen_M.csv')

# 5. Coverage by year: auction charge vs DA payoff reproduced by the map
V = pd.read_csv(T / 'S_coverage.csv').set_index('year')
fig, ax = plt.subplots(figsize=(6.0, 2.2))
x = np.arange(len(V))
for j, (col, lab, c) in enumerate((('charge_attributed_share', 'Auction charge explained', BLUE),
                                  ('payoff_reproduced_share', 'DA payoff explained', ORANGE))):
    bars = ax.bar(x + (j - 0.5) * 0.36, V[col] * 100, 0.34, color=c, label=lab)
    for b, val in zip(bars, V[col]):
        ax.text(b.get_x() + b.get_width() / 2, val * 100 + 1.5, f'{val * 100:.0f}', ha='center', fontsize=7)
ax.set_xticks(x, V.index.astype(str))
ax.set_ylim(0, 118)
ax.set_ylabel('Share explained (%)')
ax.legend(frameon=False, fontsize=8, ncol=2, loc='upper center', bbox_to_anchor=(0.5, 1.2))
ax.grid(axis='x', visible=False)
save(fig, 'fig_coverage')
print('done')

# 6. Seen vs unseen by year (for the text)
yr = mon.groupby(mon.index.year).sum()
yr.index.name = 'year'
yr.to_csv(TAB / 'yearly_seen_unseen_M.csv')
print(yr.round(1).to_string())
