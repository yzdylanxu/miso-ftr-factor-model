"""Summarize rolling stability and show compression and matched rank results."""
from miso_ftr.figures.pricing import plt, save, TEAL, GRAY, INK, ORANGE
import numpy as np
import pandas as pd
from miso_ftr.data.panel import TABLES
from miso_ftr.network.rank import RANKS


def summarize():
    scores = pd.read_csv(TABLES/'grid-fit.csv')
    baseline = pd.read_csv(TABLES/'rolling-fit.csv')
    np.testing.assert_allclose(np.sqrt(scores.physical), baseline.bounded_rmse, atol=1e-8)
    rows = []
    for name, window in [('validation',scores.iloc[:36]), ('evaluation',scores.iloc[36:]), ('pooled',scores)]:
        row = dict(sample=name, months=len(window), stable_wins=(window.stable<window.physical).sum(),
                   change_ratio=np.sqrt(window.stable_change.sum()/window.physical_change.sum()),
                   max_kkt=window.kkt.max())
        for model in ['physical','stable']:
            for suffix in ['']+[f'_{k}' for k in RANKS]:
                col = model+suffix
                row[col] = np.sqrt(np.average(window[col],weights=window.observations))
        rows.append(row)
    data = pd.DataFrame(rows)
    data.to_csv(TABLES/'grid-reconstruction.csv',index=False)
    return data.set_index('sample').loc['pooled']


def main():
    reconstruction = summarize()
    pricing = pd.read_csv(TABLES/'grid-pricing.csv')
    pooled = pricing[pricing['sample']=='pooled'].set_index('model')
    fig, axes = plt.subplots(1,2,figsize=(13,4.2),layout='constrained')
    for ax in axes:
        ax.set_xticks(RANKS)
        ax.set_xlabel('Number of SVD factors')
        ax.spines[['right','top','left']].set_visible(False)
        ax.grid(axis='y',alpha=.22)
        ax.set_axisbelow(True)
        ax.tick_params(axis='y',length=0)
    left,right = axes
    left.set_title('Hourly congestion RMSE ($/MWh)',loc='left',color=INK,fontweight='bold',pad=15)
    left.plot(RANKS,[reconstruction[f'physical_{k}'] for k in RANKS],marker='o',lw=2.6,
              color=TEAL,label='Physical QP, compressed')
    left.axhline(reconstruction.physical,ls='--',color=INK,lw=2,label='Full physical QP')
    left.set_ylim(bottom=10)
    left.legend(frameon=False,fontsize=11,loc='upper right')
    right.set_title('Mean absolute alpha ($/MWh)',loc='left',color=INK,fontweight='bold',pad=15)
    for model,label,color in [('physical','Physical QP',TEAL),('statistical','Statistical',ORANGE)]:
        values = pooled.loc[[f'{model}_{k}' for k in RANKS],'mean_abs_alpha']
        right.plot(RANKS,values,marker='o',lw=2.6,label=label,color=color)
    right.axhline(pooled.loc['market','mean_abs_alpha'],ls='--',color=GRAY,label='MW market',lw=2)
    right.legend(frameon=False,fontsize=11,loc='best')
    save(fig, 'grid-rank')


if __name__ == '__main__':
    main()
