# Poster kit | A Power System Factor Model for Financial Transmission Rights

**Main takeaway.** The network helps trace congestion payments. Historical downside identifies paths that subsequently earned more, but the estimated network adds little to the same signal measured directly from price history.

Use the SVG for scaling or the corresponding 300 dpi PNG for a fixed rendering. Each uses a white background. The figures are independent, so they can be placed in any poster template. See the [walkthrough](../report/WALKTHROUGH.md) for notation, formulas and a presentation script in plain language.

## Suggested reading order

| Figure | What to say | Source |
|---|---|---|
| [01 · Attribution](figures/01_attribution.svg) | +$264.0M from previously seen unlisted constraints exceeds $250.6M of net modeled target profit. Unmatched auction prices are assigned zero. This is retrospective. | [Waterfall](data/waterfall.csv), [years](data/annual_accounting_millions.csv), [monthly contributions](data/monthly_accounting_per_mwh.csv) |
| [03 · Relative premium](figures/03_network_test.svg) | Can we identify who earns it using the previous auction list? The 2025 estimate is positive but its 95% interval includes zero. | [Tests](data/network_test.csv), [slopes](data/network_months.csv), [forecast errors](data/B_oos_r2.csv) |
| [02 · Downside](figures/02_downside.svg) | The $0.402/MWh spread within clearing-price groups survives excluding 2022. The observed-history sort nearly replicates the grid sort. | [Tests](data/risk_spreads.csv), [annual spreads](data/annual_spreads.csv) |
| [05 · Portfolio LP](figures/05_portfolio.svg) | θ relaxes the daily tail-loss budget from its minimum to the risk of the maximum-mean solution. The line joins outcomes for the characteristic model. Awards and prices are already known. | [All portfolios](data/cvar-frontier.csv), [by month and class](data/cvar-monthly.csv) |
| [04 · Original pricing benchmark](figures/04_pricing.svg) | Smaller pooled absolute alphas versus the market, little advantage later. Physical and statistical models both use three directions. | [Alphas and significance shares](data/pricing.csv) |

For a small poster, use 01, 03 and 05, state the downside result in text and use one row per model from 04. Put the bounded exposure QP next to 01 and the portfolio LP next to 05. The accounting experiment uses the unrestricted ridge version. The pricing and risk studies use the bounded version.

## Caption and data conventions

- Source credit for the figures and data is MISO public day-ahead prices, binding constraints and monthly FTR auctions, authors' calculations. [Manifest](../DATA_MANIFEST.csv).
- Prompt point-to-point obligation buys, Peak and Off-peak, 2021–25. Portfolio evaluation starts in 2022. Contractual target profit excludes funding, fees and collateral. The [overall panel](data/prompt-60.csv) includes additional paths beyond the waterfall sample.
- E1 dollar values multiply path target profit by awarded MW. The separate monthly factors are normalized per MWh. The residual changes sign across years. Minor addition differences come from rounding.
- E2 uses M0 for price alone, M1 for price plus network exposures and T for price plus recent and older history. Its [alpha table](data/A_alpha_summary.csv) uses cross-sectional residuals. Figure 04 uses time-series intercepts, a separate benchmark and different sample.
- Confidence bars use two-sided 95% Student-t intervals with three-lag Newey–West standard errors, treating a month as the time unit. No correction for exploratory specification searches. The 2025 reservation applies to E1/E2 only.
- Rebuild with `.venv/bin/python scripts/build_poster.py` after the [research pipeline](../README.md). Published data are aggregated. No raw reports or participant records are needed to place the figures.
