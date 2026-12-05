# E2: a fundamental (BARRA-style) network factor model of FTR profits (FROZEN SPEC, PI, 2026-12-04)

Written before any E2 run. Implementer: code exactly this. Record ambiguities and choices in `notes.md`. Do not change thresholds after seeing results. Read `agents/INSIGHTS.md` (I1–I14) and E1's code first. Reuse E1's `lib.py` helpers by copying them into `E2/lib.py`, not by importing from E1.

## Plain-words model
Each month, each FTR path has a few **exposures (loadings)** known before the auction. Each loading is the path's *historical expected congestion income per MWh* from one group of constraints:

    x_ig = Σ_{k ∈ g} e_ik · λ^H_k / H        [$/MWh]

- e_ik = B[k,sink] − B[k,source] is the path's DA shift factor (window B).
- λ^H_k is constraint k's historical average payment over the window, scaled to month m's class hours.
- Groups are defined with information public **before** the auction for m. The key piece is whether the constraint's monitored line was in the **previous month's published auction binding list**: the auction for delivery m−1, published before the m auction.

The **factor returns** f_g,t are the slopes of a monthly cross-sectional regression of path profit on these loadings, with the auction price controlled. Each slope is the return of a zero-cost path portfolio with unit exposure to group g. A **premium** is the time-series mean of f_g,t.

Σ_g x_ig is the path's trailing average payoff per MWh (INSIGHTS I1). Only the split, which uses the auction's list, can carry information beyond history. The time-split benchmark below is mandatory.

## Sample and inputs (via `agents/data_access.py`)
- **Months and classes:**
  - Dev months m = 2021-01 … 2024-12; classes Peak and Off-peak.
  - H = class hours of m, from the calendar (as in E1).
  - `--final` requires `FINAL_HOLDOUT=1` and runs 2025-01 … 2025-12. Premia and predictions use 2021–2024 plus expanding 2025 months, and the frozen name table and cut points from dev. Only the parent runs `--final`.
- **Paths:** prompt awards of class c aggregated by (Source, Sink), as in `pricing.month_inputs`. MW = Σ MW; G_i = profit_per_mwh, identical within a path (assert this); p_i = ClearingPrice / H. Keep paths with both endpoints in the window `nodes`, and report the kept MW share.
- **Window, m−13 … m−2:**
  - B and ids come from `window_exposures(m)`.
  - Per (ID k, class c):
    - window class payment total Σ S_k;
    - window class hours;
    - active months (≥ 10 binding class hours in a window month);
    - recent activity (any binding class hour in m−4 … m−2).
  - λ^H_k = (Σ_window S_k / Σ_window H) × H_m.
- **Previous published list:** `load_auction(m−1)` rows of class c. For m = 2021-01 this uses the 2020-12 auction, which is allowed.
  - A DA ID is **listed** if its branch family matches any listed row, using E1's matching and the point-in-time NameBook as of m−1. Tier-1 IDs are listed.
  - Also record **listed-now**, using the m auction itself. It is published after clearing, so it is *not* ex ante; it is used only in diagnostic (D3).

## Groups (window IDs with λ^H_k ≠ 0)
| Group | Definition |
|---|---|
| LISTED | Family in the m−1 published auction list |
| OMIT-RECENT | Not listed, but binding in at least one class hour in m−4 … m−2 |
| OMIT-OLD | Not listed, not binding recently, but in the window |

Loadings: x_LISTED, x_OMITREC, x_OMITOLD. Report the cross-sectional correlations of the loadings and their share of Σ|x|.

## Regressions, per (m, c), weighted least squares with weights = MW
- **Price only (M0):** G = a + c·p + ε.
- **Network factor model (M1, primary):** G = a + c·p + f_L·x_LISTED + f_R·x_OMITREC + f_O·x_OMITOLD + ε.
- **Time-split benchmark (T, no network, no auction):** G = a + c·p + h_R·x_RECENT + h_O·x_OLD + ε.
  - x_RECENT = the path's average class MCC difference (sink − source, hub-relative) over m−4 … m−2, per hour.
  - x_OLD = the same over m−13 … m−5.
  - Built from nodal MCC only.
- **Joint (J):** M1 + x_RECENT + x_OLD.

Winsorize G, p and the x's at the 1st and 99th percentiles of each (m, c) cross-section, with the thresholds computed within that month. Record the count of winsorized values.

## Primary statistic and pass rule
- d_t = f_R,t − f_L,t, averaged over the two classes within a month. 48 months.
- **H1:** the auction under-prices congestion on recently binding constraints that its own latest model omitted, relative to the constraints it listed. So d > 0.

PASS requires all of:
1. mean d > 0 with NW(3) t ≥ 2.5;
2. d_t > 0 in ≥ 55% of months;
3. the same sign with t ≥ 1.0 in each half (2021–22, 2023–24);
4. in the joint model J, the same contrast f_R − f_L has t ≥ 2.0. This shows it is not a recency effect that history alone captures.

Report also, with NW t-stats and BH over the 3 premia × 2 classes: each premium f_L, f_R, f_O, and h_R, h_O.

## Factor-model checks
**(A) Pricing restriction / alphas.**
- Paths present in ≥ 24 of 48 months.
- Cross-fitted: for each month and endpoint-bucket pair (as in `pricing.fold` / `pricing.factor_panel`), estimate M0 or M1 on the paths that touch neither bucket, and predict the held-out paths of that pair.
- Path alpha α_i = mean held-out residual. NW t from the path's monthly residual series.
- Report mean |α| for M0 vs M1, the share of |t| > 2 under BH 10%, and the same for T.
- Pass: mean |α| falls ≥ 10% from M0 to M1.

**(B) Out-of-sample expected profit (tradable test).** For t ≥ 2022-01:
- Predicted G_i,t = â_{t−} + ĉ_{t−}·p + Σ_g f̄_{g,t−}·x_ig.
- Coefficients are expanding means of the monthly slopes through **t−2**, matching the one-month buffer. Same for M0 and T.
- Report the MW-weighted out-of-sample R² of realized G on the predictions, for M1, M0 and T.
- **Sorted portfolio:** each month, quintiles of (M1 prediction − M0 prediction), i.e. the network's extra predicted profit. Report the MW-weighted mean G of the top minus bottom quintile, with NW t, and its sign stability by half.
- This is the headline tradable result. A negative result is allowed and must be reported.

**(C) Interpretation table.**
- The top 15 constraints by mean |Σ_i MW_i e_ik λ^H_k| within OMIT-RECENT, with name, owner area and months omitted.
- The share of OMIT-RECENT λ^H mass that the m auction **did** list (listed-now), i.e. how often the auction catches up.

**(D) Diagnostics.**
1. Monthly loading correlations.
2. Premia using equal weights instead of MW.
3. Premia using the m−7 list (stale placebo) instead of m−1.
4. Groups defined with listed-now (labelled NOT ex ante).
5. The Peak/Off-peak split.

## Figures (PNG, matplotlib)
1. Premia with 95% intervals for f_L, f_R, f_O and h_R, h_O.
2. Monthly d_t bars with the mean line.
3. The cumulative MW-weighted top-minus-bottom quintile profit ($/MWh) over 2022–2024.
4. For one large path in 2024-06 Peak: its three loadings and its realized G.

## Files and checks
- Code: `agents/experiments/E2-network-factor-model/{run.py, lib.py}`.
- Outputs: `tables/`, `figures/`, `result.json` (with a glossary, units and plain-words caveats, keeping software checks separate from findings) and `notes.md`. Caches go in `work/agents/E2/`.
- Assert:
  - Σ_g x_ig equals the window-B trailing payoff per MWh (Σ_k e_ik λ^H_k / H, over window IDs with λ^H_k ≠ 0) to 1e-9;
  - G is identical within a path;
  - no 2025 data is read without `--final` (lock check as in E1).
- Runtime under 20 minutes with E1 caches allowed.
