"""Pool out-of-sample errors over the same observations for each specification."""
import json
import numpy as np
import pandas as pd
from miso_ftr.data.panel import TABLES


def pooled(data, metric, weight):
    return float(np.sqrt(np.average(data[metric]**2, weights=data[weight])))


def main():
    panel = pd.read_csv(TABLES / 'prompt-60.csv')
    fit = pd.read_csv(TABLES / 'rolling-fit.csv')
    scores = pd.read_csv(TABLES / 'rolling-scores.csv')
    months = pd.period_range('2021-01', '2025-12', freq='M').astype(str).tolist()
    if panel.month.tolist() != months or fit.month.tolist() != months:
        raise ValueError('Incomplete or unordered month set')
    groups = scores.groupby(['month', 'peak_class'])
    if (len(groups) != 120 or not groups.model.nunique().eq(3).all()
            or len(scores) != 360 or not groups.held_nodes.nunique().eq(1).all()):
        raise ValueError('Unpaired scores')
    paired = scores.pivot(index=['month','peak_class'], columns='model', values='held_rmse')
    sensitivity = fit[fit.month.ne('2021-02')]
    summary = {
        'eligible': int(panel.eligible.sum()), 'matched': int(panel.awards.sum()),
        'match_rate': panel.awards.sum()/panel.eligible.sum(),
        'mw_match_rate': panel.mw.sum()/panel.eligible_mw.sum(),
        'profit_dollars': panel.target_profit.sum(),
        'profit_per_mwh': panel.target_profit.sum()/panel.hours_weighted.sum(),
        'positive_months': int(panel.target_profit.gt(0).sum()),
        'max_price_error': panel.max_price_error.max(),
        'max_projected_gradient': fit.kkt_residual.max(),
        'windows_with_active_bounds': int(fit.bound_active.gt(0).sum()),
        'bounded_beats_ridge_months': int(fit.bounded_rmse.lt(fit.ridge_rmse).sum()),
        'conditional_rmse': {m: pooled(fit, m+'_rmse', 'held_observations')
                             for m in ('mean','ridge','bounded')},
        'conditional_rmse_excluding_feb_2021': {
            m: pooled(sensitivity, m+'_rmse', 'held_observations') for m in ('ridge','bounded')},
        'held_nodal_profit_rmse': {m: pooled(group, 'held_rmse', 'held_nodes')
                                   for m, group in scores.groupby('model')},
        'bounded_beats_statistical_slices': int((paired.bounded < paired.statistical).sum()),
        'ridge_beats_statistical_slices': int((paired.ridge < paired.statistical).sum()),
        'median_bounded_anchor_overlap': fit.bounded_overlap.median(),
    }
    output = json.dumps(summary, indent=2, allow_nan=False)
    (TABLES / 'rolling-summary.json').write_text(output + '\n')
    print(output)


if __name__ == '__main__':
    main()
