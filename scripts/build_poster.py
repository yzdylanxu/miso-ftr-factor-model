"""Build self-contained poster assets from the saved research outputs."""
from pathlib import Path
import json
import shutil
import sys

import numpy as np
import pandas as pd
from scipy.stats import t

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from miso_ftr.pricing.factors import infer
from miso_ftr.figures.pricing import plt, INK, GRAY, TEAL, ORANGE

DATA = ROOT / 'poster/data'
FIG = ROOT / 'poster/figures'
R = ROOT / 'research'
E1 = ROOT / 'research/experiments/E1-constraint-excess'
E2 = ROOT / 'research/experiments/E2-network-factor-model'
BLUE = '#46769e'
plt.rcParams.update({'font.size': 13, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.spines.left': False, 'axes.spines.bottom': False,
                     'axes.axisbelow': True, 'axes.grid': False, 'text.parse_math': False})


def canvas(title, subtitle, grid='y'):
    fig, ax = plt.subplots(figsize=(9.5, 5.35))
    fig.subplots_adjust(top=.78, bottom=.17, left=.12, right=.965)
    fig.text(.04, .91, title, fontsize=19, weight='bold', color=INK)
    fig.text(.04, .84, subtitle, fontsize=12, color=GRAY)
    ax.grid(axis=grid, color='#d9e3e8', lw=.8)
    ax.tick_params(length=0, pad=7)
    return fig, ax


def save(fig, name):
    fig.savefig(FIG / (name + '.png'), dpi=300, facecolor='white')
    svg = FIG / (name + '.svg')
    fig.savefig(svg, metadata={'Date': None}, facecolor='white')
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines()) + '\n')
    plt.close(fig)


def accounting():
    yearly, factors = [], []
    for root in (E1, E1 / 'final'):
        yearly.append(pd.read_csv(root / 'tables/A_group_dollars_by_year_M.csv'))
        factors.append(pd.read_csv(root / 'tables/A_group_factors_monthly.csv'))
    y = pd.concat(yearly, ignore_index=True)
    f = pd.concat(factors)
    f = f[f['class'] == 'Pooled'].sort_values('month')
    assert f.month.nunique() == len(f) == 60 and y.year.tolist() == list(range(2021, 2026))
    f.to_csv(DATA / 'monthly_accounting_per_mwh.csv', index=False)
    assert np.allclose(y.iloc[:, 1:-1].sum(axis=1), y.Total, atol=.001)
    y.to_csv(DATA / 'annual_accounting_millions.csv', index=False)
    vals = y.sum()
    amounts = [vals['U-seen'], vals['N-fam'], vals.filter(like='L-').sum(), vals.M, vals.Total]
    labels = ['Previously seen,\nunlisted', 'New ID on\nknown line', 'Listed', 'Unexplained', 'Net target\nprofit']
    pd.DataFrame({'component': [x.replace('\n',' ') for x in labels], 'usd_millions': amounts}).to_csv(
        DATA / 'waterfall.csv', index=False)
    fig, ax = canvas('Where did target profit come from?', 'MISO prompt FTRs  •  Modeled paths, 2021–2025  •  Retrospective attribution')
    base = np.r_[0., np.cumsum(amounts)[:3], 0.]
    for i, (start, amt) in enumerate(zip(base, amounts)):
        color = INK if i == 4 else GRAY if i == 3 else TEAL if amt >= 0 else ORANGE
        ax.bar(i, amt, bottom=start, width=.69, color=color)
        if i < 4:
            ax.plot([i+.345, i+.655], [start+amt]*2, color=GRAY, ls=':', lw=1)
        ax.text(i, max(start, start+amt)+9, f'{amt:+.1f}' if i < 4 else f'{amt:.1f}',
                ha='center', color=color, weight='bold')
    ax.set(xticks=range(5), xticklabels=labels, ylabel='Target profit ($ millions)', ylim=(0, 352))
    save(fig, '01_attribution')
    print('Waterfall and positive months:', amounts, (f['U-seen'] > 0).sum())


def risk():
    r = pd.read_csv(R / 'risk-checks-monthly.csv').groupby('month', as_index=False).mean(numeric_only=True)
    r['sign_difference'] = r.fitted_counterflow - r.fitted_prevailing
    cols = ['sort_downside', 'sort_obs_downside', 'fitted_given_price', 'sort_downside_mw',
            'fitted_minus_observed', 'sign_difference']
    rows = []
    for period, frame in [('2021–25', r), ('Excluding 2022', r[~r.month.str.startswith('2022')])]:
        rows.append(infer(frame.melt(id_vars='month', value_vars=cols), ['variable'], 'value').assign(period=period))
    tests = pd.concat(rows, ignore_index=True)
    tests['half_width_95'] = t.ppf(.975, tests.months - 1) * abs(tests['mean'] / tests.hac_t)
    tests.to_csv(DATA / 'risk_spreads.csv', index=False)
    r.groupby(r.month.str[:4])[cols].mean().to_csv(DATA / 'annual_spreads.csv')
    a = tests.set_index(['period','variable'])
    vals = a.loc[[('2021–25', c) for c in cols[:4]] + [('Excluding 2022', cols[2])]]
    fig, ax = canvas('Higher downside exposure went with higher profit',
                     'Top minus bottom fifth  •  Monthly path sorts, 2021–2025  •  95% Newey–West intervals', 'x')
    fig.subplots_adjust(left=.35)
    names = ['Grid downside', 'Observed downside', 'Within price groups', 'MW weighted', 'Price groups, excl. 2022']
    for i, row in enumerate(vals.itertuples()):
        color = BLUE if i == 1 else TEAL
        ax.errorbar(row.mean, 4-i, xerr=row.half_width_95, fmt='o', ms=9, color=color, capsize=5, lw=2)
        ax.text(.985, 4-i, f'{row.mean:.3f}', ha='right', va='center', color=INK, weight='bold')
    ax.axvline(0, color=GRAY, lw=1)
    ax.set(yticks=range(5), yticklabels=names[::-1], xlabel='Difference in target profit ($/MWh)',
           ylim=(-.6,4.6), xlim=(-.04,1.02))
    save(fig, '02_downside')


def network():
    d = pd.read_csv(E2 / 'final/tables/primary_d_monthly.csv')
    old = pd.read_csv(E2 / 'tables/primary_d_monthly.csv')
    assert d.month.tolist() == list(pd.period_range('2021-01', '2025-12', freq='M').astype(str))
    pd.testing.assert_frame_equal(d.iloc[:48], old, atol=3e-5, rtol=1e-5)
    d.to_csv(DATA / 'network_months.csv', index=False)
    for key in 'LRO':
        d[key] = (d['f_'+key+'_Peak'] + d['f_'+key+'_Off-peak']) / 2
    d.groupby(d.month.str[:4])[['L','R','O','d_t','d_J']].mean().to_csv(DATA / 'annual_network_slopes.csv')
    x = d.assign(period=np.where(d.month < '2025', '2021–24','2025'))
    a = pd.concat([infer(x, ['period'], 'd_t'), infer(x.assign(period='2021–25'), ['period'], 'd_t')])
    a = a.reset_index(drop=True)
    a['half_width_95'] = t.ppf(.975, a.months - 1) * abs(a['mean'] / a.hac_t)
    primary = json.loads((E2 / 'final/result.json').read_text())['findings']['primary']
    for i, key in [(1, 'holdout_2025_only'), (2, 'dev_plus_2025')]:
        assert abs(a.hac_t[i] - primary[key]['hac_t']) < 1e-4
    a.to_csv(DATA / 'network_test.csv', index=False)
    print(a)
    fig, ax = canvas('Did recently omitted exposure earn more?',
                     'Omitted minus listed slope  •  Prior auction list  •  95% Newey–West intervals', 'x')
    fig.subplots_adjust(left=.255, right=.80)
    for i, row in enumerate(a.itertuples()):
        ax.errorbar(row.mean, 2-i, xerr=row.half_width_95, fmt='o', ms=10,
                    color=TEAL if i==1 else BLUE, capsize=6, lw=2.5)
        ax.text(1.04, 2-i, f't = {row.hac_t:.2f}', transform=ax.get_yaxis_transform(), va='center', weight='bold')
    ax.axvline(0, ls='--', lw=1.4, color=INK)
    ax.set(yticks=[2,1,0], yticklabels=['2021–24 design', '2025 test', '2021–25 pooled'],
           ylim=(-.55,2.55), xlabel='Extra target profit per dollar of historical exposure')
    save(fig, '03_network_test')


def pricing():
    p = pd.read_csv(R / 'grid-pricing.csv')
    models = ['market','physical_3','statistical_3']
    p = p[p.model.isin(models) & p['sample'].isin(['pooled','evaluation'])]
    p.to_csv(DATA / 'pricing.csv', index=False)
    fig, ax = canvas('The pricing advantage narrowed in later years',
                     'Mean absolute path alpha  •  Same paths within each comparison  •  Lower is better')
    counts = p.groupby('sample').paths
    assert (counts.nunique() == 1).all()
    n = counts.first()
    for i, (model, label, color) in enumerate(zip(models, ['MW market','Physical (3)','Statistical (3)'], [GRAY,TEAL,BLUE])):
        v = p[p.model == model].set_index('sample').loc[['pooled','evaluation']]
        bars = ax.bar(np.arange(2) + (i-1)*.235, v.mean_abs_alpha, .21, color=color, label=label)
        ax.bar_label(bars, fmt='%.3f', padding=4, fontsize=12, color=INK)
    ax.set(xticks=[0,1], xticklabels=[f"2021–25  •  {n.pooled:,} path-classes", f"2024–25  •  {n.evaluation:,} path-classes" ],
           ylabel='Mean |alpha| ($/MWh)', ylim=(0,.48))
    ax.legend(ncol=3, frameon=False, loc='upper center', fontsize=12)
    save(fig, '04_pricing')


def allocation():
    c = pd.read_csv(R / 'cvar-frontier.csv')
    c = c[c['sample']=='2022-2025'].set_index('portfolio')
    fig, ax = canvas('Looser risk limits exposed the portfolio to larger losses',
                     'Retrospective allocation, 2022–2025  •  100 MW per class  •  5 MW cap per path')
    g = c[c.index.str.startswith('premium')].sort_index()
    ax.plot(g.realized_cvar, g.mean_profit, 'o-', color=TEAL, ms=9, lw=2.2)
    for i, row in enumerate(g.itertuples()):
        ax.annotate('θ = '+row.Index[-4:], (row.realized_cvar, row.mean_profit), xytext=[(48,-8),(-10,14),(-56,13),(-45,14),(6,-18)][i],
                    textcoords='offset points', fontsize=11, color=TEAL)
    for key, label, dy in [('equal_weight','Equal weight',21),('mw_weight','MW weight',-37)]:
        row = c.loc[key]
        ax.scatter(row.realized_cvar, row.mean_profit, marker='s', s=65, color=INK)
        ax.annotate(label, (row.realized_cvar, row.mean_profit), xytext=(7,dy), textcoords='offset points', fontsize=11)
    ax.set(xlabel='Average realized daily loss in the worst 5% ($/MWh)', ylabel='Mean target profit ($/MWh)',
           ylim=(-.095,.61), xlim=(0, g.realized_cvar.max()*1.19))
    save(fig,'05_portfolio')


if __name__ == '__main__':
    for folder in (DATA, FIG):
        folder.mkdir(parents=True, exist_ok=True)
    for name in ['risk-checks.csv','risk-checks-monthly.csv','cvar-frontier.csv','cvar-monthly.csv',
                 'rolling-summary.json','prompt-60.csv','grid-reconstruction.csv']:
        shutil.copyfile(R / name, DATA / name)
    for name in ['B_oos_r2.csv','A_alpha_summary.csv']:
        shutil.copyfile(E2 / 'final/tables' / name, DATA / name)
    accounting()
    risk()
    network()
    pricing()
    allocation()
