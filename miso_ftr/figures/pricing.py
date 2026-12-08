"""Poster figures from the frozen pricing tables."""
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR', str(Path('work/mpl').resolve()))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import t
from miso_ftr.data.panel import TABLES

INK = '#142F46'
TEAL = '#007D74'
ORANGE = '#AC4B17'
GRAY = '#607384'
plt.rcParams.update({'text.color':INK, 'font.size':14, 'axes.labelcolor':INK,
                     'xtick.color':INK, 'ytick.color':INK, 'svg.fonttype':'none', 'svg.hashsalt':'miso'})


def save(fig, name):
    svg = TABLES / f'{name}.svg'
    fig.savefig(svg, bbox_inches='tight', pad_inches=.22, metadata={'Date': None})
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines()) + '\n')
    fig.savefig(TABLES / f'{name}.png', dpi=210, bbox_inches='tight', pad_inches=.22)
    plt.close(fig)


def alphas():
    data = pd.read_csv(TABLES / 'pricing-alphas.csv')
    data = data.query("min_months == 36 and peak_class == 'pooled'").set_index('model')
    selected = data.loc[['market','bounded','statistical','market+bounded','market+statistical']]
    labels = ['MW market','Physical QP','Statistical','Market + physical','Market + statistical']
    fig, axes = plt.subplots(1,2,figsize=(12,4.3),sharey=True)
    for ax, col, title in zip(axes, ['mean_abs_alpha','sig_10'],
                               ['Mean absolute alpha ($/MWh)', 'Significant alphas at 10%']):
        vals = selected[col].to_numpy()
        ys = np.arange(5)[::-1]
        ax.barh(ys, vals, height=.58, color=[GRAY,TEAL,ORANGE,TEAL,ORANGE])
        ax.set_title(title, loc='left', fontsize=16, fontweight='bold', pad=16, color=INK)
        ax.set_xlim(0,vals.max()*1.29)
        ax.set_yticks(ys,labels)
        ax.set_xticks([])
        ax.tick_params(axis='y',length=0,pad=10)
        ax.spines[:].set_visible(False)
        for y,val in zip(ys,vals):
            label = f'{val:.3f}' if col=='mean_abs_alpha' else f'{val:.1%}'
            ax.text(val+vals.max()*.025,y,label,va='center',fontweight='bold')
    fig.text(.125,-.01,f"{int(selected.paths.iloc[0]):,} directed path–class pairs  •  36+ months  •  2021–2025  •  Calendar-month HAC, 3 lags",fontsize=12)
    save(fig,'pricing-comparison')


def spreads():
    tests = pd.read_csv(TABLES / 'pricing-spreads.csv')
    fig, ax = plt.subplots(figsize=(10.4,4.4))
    for model,delta,color,label in [('bounded',.12,TEAL,'Physical QP'),('statistical',-.12,ORANGE,'Statistical')]:
        data = tests[tests.variable.eq(model)].set_index('Class').loc[['pooled','Peak','Off-peak']]
        error = t.ppf(.975, data.months-1) * abs(data['mean']/data.hac_t)
        ax.errorbar(data['mean'], np.arange(3)[::-1]+delta, xerr=error, color=color,
                    fmt='o', markersize=9, linewidth=2.4, capsize=5, label=label)
    ax.set_yticks([2,1,0], ['Both classes','Peak','Off-peak'])
    ax.set_ylim(-.45,2.45)
    ax.axvline(0,color=INK,lw=1,ls='--')
    ax.spines[['top','left','right']].set_visible(False)
    ax.tick_params(axis='y',length=0)
    ax.set_xlabel('High minus low target profit ($/MWh)',labelpad=10)
    ax.legend(loc='lower right',frameon=False,fontsize=12)
    ax.set_title('Profit spread by prior exposure score',loc='left',fontweight='bold',color=INK,pad=16)
    fig.text(.125,-.11,'Top vs. bottom fifth  •  36 months, 2023–2025  •  95% HAC intervals',fontsize=12)
    save(fig,'pricing-spread')


if __name__ == '__main__':
    alphas()
    spreads()
