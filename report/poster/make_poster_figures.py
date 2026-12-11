"""Figures for the 24x36 in poster. Reads saved tables in research/experiments/E1v2-linked-auction/tables/; the
held-out scatter (fig_heldout.pdf) recomputes one class-month exactly as fit_errors.py does and saves its points.

    OMP_NUM_THREADS=4 .venv/bin/python report/poster/make_poster_figures.py
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / 'research/experiments/E1v2-linked-auction'
T = EXP / 'tables'
OUT = Path(__file__).resolve().parent / 'figures'
OUT.mkdir(exist_ok=True)
BLUE, ORANGE, AQUA, YELLOW, GRAY, INK, INK2 = '#257de0', '#f47230', '#00b894', '#f2a600', '#9a9a9a', '#191919', '#666666'
plt.rcParams.update({'font.size': 14, 'axes.edgecolor': '#bbbbbb', 'axes.labelcolor': INK, 'xtick.color': INK2,
                     'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.8, 'axes.axisbelow': True,
                     'font.family': 'DejaVu Sans', 'pdf.fonttype': 42})


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches='tight')
    fig.savefig(OUT / name.replace('.pdf', '.png'), bbox_inches='tight', dpi=200)
    plt.close(fig)


# 1. Link status by year (share of auction marginal cost)
L = pd.read_csv(T / 'L1_link_status_mc_share_by_year.csv').set_index('year')
parts = [('tier1_mc_share', 'DA ID printed in name', BLUE),
         ('exact_mc_share', 'Line + code dictionary', AQUA),
         ('branch_mc_share', 'Line only', YELLOW), ('none_mc_share', 'Not linked', '#d0d0d0')]
fig, ax = plt.subplots(figsize=(7.2, 3.0))
ys = list(L.index)[::-1]
left = np.zeros(len(ys))
for col, lab, c in parts:
    v = L.loc[ys, col].to_numpy() * 100
    ax.barh(ys, v, left=left, color=c, edgecolor='white', linewidth=2, height=0.7, label=lab)
    for y, l, w in zip(ys, left, v):
        if w > 6:
            ax.text(l + w / 2, y, f'{w:.0f}', ha='center', va='center', color=INK, fontsize=12)
    left += v
ax.set_xlim(0, 100)
ax.set_xlabel('Share of auction marginal cost (%)')
ax.grid(axis='y', visible=False)
ax.legend(ncol=2, loc='upper center', bbox_to_anchor=(0.5, -0.3), frameon=False, fontsize=12, columnspacing=1.0, handlelength=1.2)
save(fig, 'fig_links.pdf')

# 2. Held-out nodal fit, one class-month: real map vs map shuffled within area
pts = OUT / 'heldout_points_2022-06_Peak.csv'
if not pts.exists():
    sys.path.insert(0, str(EXP))
    import pickle
    import lib
    from lib import da, HUB
    assert not da.unlocked()
    m = [x for x in da.delivery_months() if str(x) == '2022-06'][0]
    stats = pickle.load(open(da.ROOT / 'work/experiments/E1/month_stats.pkl', 'rb'))
    ctx = lib.month_context(m, stats, lib.NameBook().asof(m))
    allnodes = np.asarray(ctx['nodes'])
    area = np.array([n.split('.')[0] for n in allnodes])
    rng = np.random.default_rng(202206)
    rng.permutation(len(allnodes))                     # keep the seed sequence of fit_benchmark.py / fit_errors.py
    perm_area = np.arange(len(allnodes))
    for a in np.unique(area):
        idx = np.where(area == a)[0]
        perm_area[idx] = idx[rng.permutation(len(idx))]
    cls = 'Peak'
    H = lib.calendar_hours(m)[cls]
    phi = da.load_auction(m)['nodal'].xs(cls, level=1)
    phi = phi[~phi.index.duplicated()]
    nodes = ctx['nodes'].intersection(phi.index)
    pos = ctx['nodes'].get_indexer(nodes)
    y = -(phi[nodes].to_numpy() - phi[HUB])
    top = np.argsort(-ctx['table'].reindex(ctx['ids'])['mass_' + cls].fillna(0.0).to_numpy())[:200]
    fold = np.array([lib._fold_of(n) for n in nodes])

    def cv(X):
        f = np.zeros_like(y)
        for k in np.unique(fold):
            tr = fold != k
            f[~tr] = X[~tr] @ lib._ridge(X[tr], y[tr], 0.01)
        return f
    pd.DataFrame({'node': nodes, 'actual': y / H, 'pred_real': cv(ctx['B'][top][:, pos].T) / H,
                  'pred_shuffle_area': cv(ctx['B'][:, perm_area][top][:, pos].T) / H}).to_csv(pts, index=False)
P = pd.read_csv(pts)
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.9), sharex=True, sharey=True)
for ax, col, ttl, c in ((axs[0], 'pred_real', 'Estimated map', BLUE),
                        (axs[1], 'pred_shuffle_area', 'Shuffled within area', GRAY)):
    r2 = 1 - ((P.actual - P[col]) ** 2).sum() / ((P.actual - P.actual.mean()) ** 2).sum()
    ax.scatter(P.actual, P[col], s=6, color=c, alpha=0.55, linewidths=0)
    lo, hi = np.percentile(P.actual, [0.2, 99.8])
    pad = 0.08 * (hi - lo)
    ax.plot([lo - pad, hi + pad], [lo - pad, hi + pad], color=INK, lw=1.2, ls='--')
    ax.set_xlim(lo - pad, hi + pad)
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_title(f'{ttl}\nheld-out $R^2$ = {r2:.3f}', fontsize=14, color=INK)
    ax.set_xlabel('Actual ($/MWh)')
axs[0].set_ylabel('Predicted, held out ($/MWh)')
save(fig, 'fig_heldout.pdf')

# 3. Held-out R^2, mean of 96 class-months
E = pd.read_csv(T / 'E_benchmark.csv').set_index('kind')
tests = [('r2_node_mean', 'Nodes'), ('r2_area_mean', 'Utility areas'),
         ('r2_path_mean', 'Awarded paths')]
kinds = [('real', 'Estimated map', BLUE), ('shuffle_area', 'Shuffled in area', GRAY),
         ('shuffle_all', 'Shuffled, all nodes', '#cfcfcf')]
fig, ax = plt.subplots(figsize=(7.2, 3.7))
x = np.arange(len(tests))
w = 0.26
for j, (k, lab, c) in enumerate(kinds):
    v = [max(E.loc[k, t], -0.5) for t, _ in tests]
    bars = ax.bar(x + (j - 1) * w, v, w - 0.03, color=c, label=lab)
    for xi, (t, _), b in zip(x, tests, bars):
        val = E.loc[k, t]
        ax.text(b.get_x() + b.get_width() / 2, (max(val, -0.5) + 0.03) if val >= 0 else -0.47,
                f'{val:.2f}', ha='center', va='bottom', fontsize=11, color=INK)
ax.axhline(0, color=INK2, lw=1)
ax.set_xticks(x, [l for _, l in tests])
ax.set_ylim(-0.55, 1.12)
ax.set_ylabel('Held-out $R^2$\n(axis cut at $-0.5$)')
ax.grid(axis='x', visible=False)
ax.legend(frameon=False, fontsize=12, ncol=3, loc='upper center', bbox_to_anchor=(0.5, -0.13), columnspacing=1.0, handlelength=1.2)
save(fig, 'fig_r2.pdf')

# 4. Seen vs unseen: where the $199.6M comes from (net $M, share, NW t, share of months > 0)
sys.path.insert(0, str(EXP))
import lib  # noqa: E402
R = pd.read_csv(T / 'A2_group_monthly_with_U_split.csv')
mwh = R.drop_duplicates(['month', 'cls']).groupby('month').mwh.sum()
SEEN = ['L-pers', 'L-reg', 'L-spor', 'U-pers', 'U-reg', 'U-spor']
UNSEEN = ['L-new', 'N-fam', 'M']
st = []
for name, g in (('seen', SEEN), ('unseen', UNSEEN)):
    d = R[R.group.isin(g)].groupby('month').dollars.sum().reindex(mwh.index).fillna(0.0)
    s = d / mwh
    _, t, _ = lib.hac_mean(s.to_numpy(), s.index)
    st.append(dict(item=name, dollars_M=d.sum() / 1e6, nw_t=t, share_months_pos=float((s > 0).mean())))
ST = pd.DataFrame(st).set_index('item')
ST['share_of_total'] = ST.dollars_M / ST.dollars_M.sum()
ST.to_csv(OUT / 'seen_vs_unseen_stats.csv')
A = pd.read_csv(T / 'A2_group_dollars_with_U_split.csv').set_index('group').dollars_M
listed, unlisted = A[['L-pers', 'L-reg', 'L-spor']].sum(), A[['U-pers', 'U-reg', 'U-spor']].sum()
fig, ax = plt.subplots(figsize=(7.2, 3.3))
bars = [(1, 'seen', 'Seen in the\npast year', BLUE,
         f'listed by auction {listed:+.1f}, not listed {unlisted:+.1f}'),
        (0, 'unseen', 'Unseen:\nnetwork surprises', ORANGE,
         f'missed by map {A["M"]:+.1f}, new contingency {A["N-fam"]:+.1f}, new listed {A["L-new"]:+.1f}')]
for y, k, lab, c, comp in bars:
    v = ST.loc[k]
    ax.barh(y, v.dollars_M, color=c, height=0.5)
    ax.text(v.dollars_M + 4, y + 0.04, f'\\${v.dollars_M:.1f}M  ({v.share_of_total:.0%})', va='center', fontsize=16,
            fontweight='bold', color=INK)
    ax.text(v.dollars_M + 4, y - 0.17, f't = {v.nw_t:.1f},  positive in {v.share_months_pos:.0%} of months',
            va='center', fontsize=12, color=INK2)
    ax.text(0, y - 0.38, comp, va='center', fontsize=11.5, color=INK2)
ax.set_yticks([1, 0], [b[2] for b in bars], fontsize=14)
ax.set_xlim(0, 300)
ax.set_ylim(-0.6, 1.4)
ax.axvline(0, color=INK2, lw=1)
ax.set_xlabel('Buyer profit, 2021-2024 ($M)')
ax.grid(axis='y', visible=False)
save(fig, 'fig_seen_unseen.pdf')
print(ST.round(3).to_string())

# 5. Cumulative profit: seen constraints vs network surprises
R = pd.read_csv(T / 'A2_group_monthly_with_U_split.csv')
seen = ['L-pers', 'L-reg', 'L-spor', 'U-pers', 'U-reg', 'U-spor']
surp = ['L-new', 'N-fam', 'M']
mon = R.groupby(['month', R.group.isin(surp).map({True: 'surp', False: 'seen'})]).dollars.sum().unstack().fillna(0) / 1e6
mon = mon.join(R[R.group.isin(['L-pers', 'L-reg', 'L-spor'])].groupby('month').dollars.sum().rename('listed') / 1e6)
mon.index = pd.to_datetime(mon.index)
cum = mon.cumsum()
fig, ax = plt.subplots(figsize=(7.2, 3.6))
for col, lab, c in (('surp', 'Network surprises (new constraints + missed by map)', ORANGE),
                    ('seen', 'Constraints seen in past year, pooled', BLUE)):
    ax.plot(cum.index, cum[col], color=c, lw=3)
    ax.text(cum.index[-1] + pd.Timedelta(days=20), cum[col].iloc[-1], f'{cum[col].iloc[-1]:.0f}', va='center',
            fontsize=13, color=INK)
ax.plot([], [], color=ORANGE, lw=3, label='Network surprises (new + missed by map)')
ax.plot([], [], color=BLUE, lw=3, label='Constraints seen in past year (pooled)')
ax.axhline(0, color=INK2, lw=1)
ax.set_ylabel('Cumulative buyer profit ($M)')
import matplotlib.dates as mdates
ax.xaxis.set_major_locator(mdates.YearLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
ax.legend(frameon=False, loc='upper left', fontsize=12)
ax.grid(axis='x', visible=False)
save(fig, 'fig_cumulative.pdf')
mon.to_csv(OUT / 'monthly_seen_vs_surprise_M.csv')
print('positive months: seen', (mon.seen > 0).mean().round(3), 'surprise', (mon.surp > 0).mean().round(3))
print(cum.tail(1).round(1).to_string())
