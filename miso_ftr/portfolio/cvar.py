"""Mean-CVaR FTR portfolio LP with a retrospective rolling allocation.

Each delivery month t and class, an investor buys prompt obligations at the auction clearing
price. Scenarios are the days of the trailing estimation window (months t-13 .. t-2, as in
rolling_factors.training_data): scenario profit per MWh on day s is the class-hour average of
observed sink-minus-source congestion that day minus the path's clearing price per MWh.

    max   sum_i mu_i x_i
    s.t.  eta + 1/((1-a) S) sum_s z_s <= L                      (CVaR_a of daily loss)
          z_s >= -sum_i r_is x_i - eta,  z_s >= 0                 (Rockafellar-Uryasev)
          sum_i x_i = B,  0 <= x_i <= u                            (budget, diversification)

Two return models:
  naive   mu_i = historical mean scenario profit; scenarios are raw historical days.
  premium mu_i = lagged Fama-MacBeth prediction from observed downside, mean, volatility and
          price (coefficients averaged over months <= t-2); scenarios are mu_i plus the
          path's demeaned historical daily congestion, so the forecast shifts the loss distribution.

L sweeps from the minimum attainable CVaR (theta = 0) to the CVaR of the unconstrained
mean-maximizing portfolio (theta = 1). Realized performance uses the delivery month's
contractual target profit. Universe: the N most-awarded paths of each month and class, which
is known only after the auction (retrospective, price-taking assumption).
Run after miso_ftr.portfolio.downside:  python -m miso_ftr.portfolio.cvar
"""
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import linprog

from miso_ftr.data.panel import ROOT, TABLES
from miso_ftr.pricing.factors import MONTHS, infer
from miso_ftr.portfolio.downside import OUT as RISK, mcc, window
from run_analysis import peak_mask

ALPHA = 0.95          # CVaR level: mean of the worst 5% of scenario days
BUDGET = 100.0        # MW held each month and class
CAP = 5.0             # MW per path, so at least 20 paths
UNIVERSE = 400        # most-awarded paths per month and class
THETAS = (0.0, 0.25, 0.5, 0.75, 1.0)
FEATURES = ['obs_downside', 'obs_mean', 'obs_volatility', 'price_mwh']
FIRST_PREDICTION = 12  # January 2022 start, 11 coefficients available through t-2
OUT = ROOT / 'work/cvar'


def standardize(frame):
    """Winsorized z-scores computed within one month and class."""
    out = {}
    for c in FEATURES:
        lo, hi = np.nanpercentile(frame[c], [1, 99])
        x = frame[c].clip(lo, hi)
        out[c] = (x - x.mean()) / x.std()
    return pd.DataFrame(out, index=frame.index)


def coefficients():
    """Cross-sectional regression of target profit on characteristics, per month and class."""
    rows = []
    for month in MONTHS:
        paths = pd.read_pickle(RISK / f'{month}.pkl')
        for label, g in paths.groupby('Class'):
            x = np.column_stack([np.ones(len(g)), standardize(g)])
            y = g.profit.clip(*np.nanpercentile(g.profit, [1, 99])).to_numpy()
            beta = np.linalg.lstsq(x, y, rcond=None)[0]
            rows.append(dict(month=month, Class=label, **dict(zip(['const'] + FEATURES, beta))))
    return pd.DataFrame(rows)


def daily(prices, label, source, sink):
    """Day x path matrix of class-hour average sink-minus-source congestion."""
    hours = prices.loc[peak_mask(prices.index) if label == 'Peak' else ~peak_mask(prices.index)]
    gap = hours[sink].to_numpy() - hours[source].to_numpy()
    days = hours.index.normalize()
    frame = pd.DataFrame(gap).groupby(np.asarray(days)).mean()
    return frame.to_numpy()


def solve(mu, r, limit=None):
    """Mean-CVaR LP. limit=None maximizes the mean; limit='min' minimizes CVaR."""
    s, n = r.shape
    k = 1.0 / ((1 - ALPHA) * s)
    # Variables: x (n), eta (1), z (s)
    rows = sparse.hstack([sparse.csr_matrix(-r), -np.ones((s, 1)), -sparse.eye(s)], format='csr')
    a_ub, b_ub = [rows], [np.zeros(s)]
    cvar_row = sparse.csr_matrix(np.r_[np.zeros(n), 1.0, np.full(s, k)])
    if limit == 'min':
        c = np.r_[np.zeros(n), 1.0, np.full(s, k)]
    else:
        c = np.r_[-mu, 0.0, np.zeros(s)]
        if limit is not None:
            a_ub.append(cvar_row)
            b_ub.append([limit])
    a_eq = sparse.csr_matrix(np.r_[np.ones(n), 0.0, np.zeros(s)])
    bounds = [(0, CAP)] * n + [(None, None)] + [(0, None)] * s
    res = linprog(c, A_ub=sparse.vstack(a_ub, format='csr'), b_ub=np.concatenate(b_ub),
                  A_eq=a_eq, b_eq=[BUDGET], bounds=bounds, method='highs')
    if res.status != 0:
        raise RuntimeError(res.message)
    x = res.x[:n]
    return x, lp_cvar(-(r @ x))


def lp_cvar(loss):
    """Rockafellar-Uryasev CVaR exactly as the LP constraint defines it (in input loss units)."""
    k = 1.0 / ((1 - ALPHA) * len(loss))
    return min(eta + k * np.maximum(loss - eta, 0).sum() for eta in np.unique(loss))


def cvar(loss):
    """Mean of the worst (1 - ALPHA) share of losses (per MW of portfolio, $/MWh)."""
    # Use the fractional boundary day, just as in the LP objective.
    return lp_cvar(loss)


def run_month(month, betas):
    paths = pd.read_pickle(RISK / f'{month}.pkl')
    t = MONTHS.index(month)
    history = pd.concat([mcc(m) for m in window(month)])
    current = mcc(month)
    rows, holdings = [], []
    for label, full in paths.groupby('Class'):
        z = standardize(full)
        group = full.nlargest(UNIVERSE, 'mw')
        z = z.loc[group.index].to_numpy()
        group = group.reset_index(drop=True)
        price = group.price_mwh.to_numpy()
        gaps = daily(history, label, group.Source, group.Sink)
        realized = daily(current, label, group.Source, group.Sink) - price
        profit = group.profit.to_numpy()
        models = {'naive': (gaps - price).mean(axis=0)}
        past = betas[(betas.Class == label) & betas.month.isin(MONTHS[:max(0, t - 1)])]
        if t >= FIRST_PREDICTION:
            mean = past[['const'] + FEATURES].mean().to_numpy()
            models['premium'] = mean[0] + z @ mean[1:]
        portfolios = {}
        for model, mu in models.items():
            r = gaps - price if model == 'naive' else mu + (gaps - gaps.mean(axis=0))
            _, low = solve(mu, r, 'min')
            _, high = solve(mu, r, None)
            for theta in THETAS:
                limit = low + theta * (high - low) + 1e-6 * (1 + abs(low))
                portfolios[f'{model}_theta_{theta:.2f}'] = (solve(mu, r, limit)[0], mu, r)
        n = len(group)
        base = (models['naive'], gaps - price)
        portfolios['equal_weight'] = (np.full(n, BUDGET / n), *base)
        portfolios['mw_weight'] = (BUDGET * group.mw.to_numpy() / group.mw.sum(), *base)
        for name, (x, mu, r) in portfolios.items():
            w = x / BUDGET
            rows.append(dict(month=month, Class=label, portfolio=name, paths=int((x > 1e-6).sum()),
                             ex_ante_mean=mu @ w, ex_ante_cvar=cvar(-(r @ w)),
                             realized_profit=profit @ w, realized_cvar=cvar(-(realized @ w)),
                             downside_rank=np.average(group.obs_downside.rank(pct=True), weights=w),
                             counterflow_share=w[price < 0].sum()))
            holdings.append(pd.DataFrame(dict(month=month, Class=label, portfolio=name,
                                              Source=group.Source, Sink=group.Sink, mw=x))
                            .query('mw > 1e-6'))
    return pd.DataFrame(rows), pd.concat(holdings)


def rerun_summary():
    summarize(pd.read_csv(TABLES / 'cvar-monthly.csv'))
    figure()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    betas = coefficients()
    betas.to_csv(TABLES / 'cvar-coefficients.csv', index=False)
    results, holdings = [], []
    for month in MONTHS:
        frame, held = run_month(month, betas)
        results.append(frame)
        holdings.append(held)
        print(month, flush=True)
    monthly = pd.concat(results, ignore_index=True)
    monthly.to_csv(TABLES / 'cvar-monthly.csv', index=False)
    pd.concat(holdings).to_pickle(OUT / 'holdings.pkl')
    summarize(monthly)


def summarize(monthly):
    pooled = monthly.groupby(['month', 'portfolio'], as_index=False).mean(numeric_only=True)
    rows = []
    for sample, months in [('2022-2025', MONTHS[FIRST_PREDICTION:]), ('2024-2025', MONTHS[36:])]:
        sub = pooled[pooled.month.isin(months)]
        base = sub[sub.portfolio == 'equal_weight'].set_index('month').realized_profit
        for name, g in sub.groupby('portfolio'):
            g = g.set_index('month')
            diff = (g.realized_profit - base).reset_index()
            diff.columns = ['month', 'value']
            diff['variable'] = 'x'
            test = infer(diff, ['variable'], 'value').iloc[0]
            own = g.realized_profit.reset_index().rename(columns={'realized_profit': 'value'})
            own['variable'] = 'x'
            level = infer(own, ['variable'], 'value').iloc[0]
            rows.append(dict(sample=sample, portfolio=name, months=len(g),
                             mean_profit=g.realized_profit.mean(), profit_t=level.hac_t,
                             monthly_sd=g.realized_profit.std(),
                             sharpe=g.realized_profit.mean() / g.realized_profit.std(), worst_month=g.realized_profit.min(),
                             realized_cvar=g.realized_cvar.mean(), ex_ante_cvar=g.ex_ante_cvar.mean(),
                             ex_ante_mean=g.ex_ante_mean.mean(), downside_rank=g.downside_rank.mean(),
                             counterflow_share=g.counterflow_share.mean(), paths=g.paths.mean(),
                             minus_equal=test['mean'], minus_equal_p=test.p))
    table = pd.DataFrame(rows)
    table.to_csv(TABLES / 'cvar-frontier.csv', index=False)
    print(table.round(4).to_string(index=False))


def figure():
    from miso_ftr.figures.pricing import plt, save, TEAL, GRAY, INK, ORANGE
    table = pd.read_csv(TABLES / 'cvar-frontier.csv').query("sample == '2022-2025'").set_index('portfolio')
    fig, ax = plt.subplots(figsize=(8.6, 5.2), layout='constrained')
    for model, label, color in [('premium', 'Premium model', TEAL), ('naive', 'Historical mean', ORANGE)]:
        rows = table.loc[[f'{model}_theta_{t:.2f}' for t in THETAS]]
        ax.plot(rows.realized_cvar, rows.mean_profit, marker='o', lw=2.6, color=color, label=label)
        for theta, row in zip(THETAS, rows.itertuples()):
            if theta in (0.0, 1.0):
                ax.annotate(f'θ={theta:g}', (row.realized_cvar, row.mean_profit), textcoords='offset points',
                            xytext=(9, 6), fontsize=11, color=color)
    for name, label, marker in [('equal_weight', 'Equal weight', 's'), ('mw_weight', 'MW weight', 'D')]:
        row = table.loc[name]
        ax.scatter(row.realized_cvar, row.mean_profit, color=GRAY, marker=marker, s=60, zorder=3, label=label)
    ax.set_xlabel('Realized daily CVaR 95% in delivery month ($/MWh)')
    ax.set_ylabel('Mean monthly target profit ($/MWh)')
    ax.set_title('Retrospective portfolio outcomes, 2022-2025', loc='left', color=INK, fontweight='bold', pad=14)
    ax.spines[['right', 'top']].set_visible(False)
    ax.grid(alpha=.22)
    ax.legend(frameon=False, fontsize=11, loc='lower right')
    save(fig, 'cvar-frontier')


if __name__ == '__main__':
    main()
    figure()
