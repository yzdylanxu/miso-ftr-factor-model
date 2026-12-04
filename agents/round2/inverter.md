# Round 2, auction inverter (route a): backing out lambda^A in DA constraint space

All code and outputs: `work/agents/round2/inverter/` (git-ignored). Run order: `precompute.py`, `select_k.py`, `select_k_block.py`, `invert.py 200 0.01 ""`, `invert.py 400 0.1 _K400`, `calib.py`, `analyze.py`, `analyze2.py`. Only `agents/data_access.py` inputs; 2021-01..2024-12; 96 month-class cases. Logs cited per number below.

## Method (plain words)
For each delivery month and class, take the auction's nodal price field y_n = -(phi_n - phi_hub) and regress it on the DA effective shift factors B[k,n] of the K constraints with the largest window |mu| mass (no intercept, small ridge rho x mean diag(X'X)). The coefficients are lambda^A_k, the auction's implied price for each constraint, in the same $/MW-per-class-month units as S_k. Everything uses only the window B, so lambda^A uses no delivery-month DA data.

## 1. How well does the DA network describe the auction's prices? (very well, but this is not the same as identifying lambda)
Out-of-node R^2 of auction nodal prices, hash fold 0 (20% of nodes held out), mean of 96 cases, ridge rho=0.01 (`select_k_grid.csv`, summarized by `summ_select.py`):
| K | in-sample R^2 | out-of-node R^2 (fold 0) | folds 1-4 |
|---|---|---|---|
| 25 | 0.839 | 0.799 | 0.818 |
| 50 | 0.926 | 0.905 | 0.914 |
| 100 | 0.969 | 0.950 | 0.950 |
| 200 | 0.987 | 0.971 | 0.973 |
| 400 | 0.996 | 0.979 | 0.983 |
| all (~2,100) | 1.000 | 0.986 | n/a |
Fold-0 out-of-node R^2 is positive in every one of the 96 cases at every K and rho (frac_pos = 1.0).
- Overfitting: in-sample minus out-of-node gap is 0.016 at K=200, 0.017 at K=400 (the saturated all-constraint model has gap 0.014, so nodal R^2 alone cannot detect weak identification).
- Harder test, holding out whole utility prefixes (`select_k_block.log`): mean R^2 0.445 (K=25), 0.698 (50), 0.765 (100), 0.865 (200), 0.894 (400) at rho=0.01; pooled 0.595 / 0.752 / 0.810 / 0.902 / 0.926. Block holdout favours larger K more strongly.
- **Chosen K**: rule "smallest K within 0.01 of best grid out-of-node R^2" gives K=200, rho=0.01 (best is K=400 at 0.979). K=400, rho=0.1 is run as robustness (`excess_returns_K400.csv`). Results that differ between K=200 and K=400 are flagged below.
- Honest caveat: neighbouring nodes have near-identical B columns, so out-of-node R^2 mostly tests smooth interpolation of the price field, not whether each lambda_k is individually identified. Treat lambda_k for collinear constraints as a ridge-regularized attribution.
- Context (`analyze_K200.log`, `select_k_grid.csv`): the unfitted history value B x (window-mean S) explains the auction nodal field with R^2 0.42 (median 0.60); B x (realized S of the delivery month, top 200) gives -0.24 (median -0.06). The auction's nodal prices look like history, not like what DA later realizes.

## 2. Path-level residual (auction-vs-DA network mismatch), MW-weighted, 2.04M awarded paths (`analyze_K200.log`, `analyze_K400.log`)
- P (from phi) equals ClearingPrice (corr 1.0, max diff 0.005).
- Share of path price P explained by sum_k e_ik lambda^A_k: K=200 in-sample 0.856, 5-fold node cross-fitted 0.700; K=400 0.882 / 0.789. Residual is 14% of Var(P) (K=200 in-sample); mean abs residual $166/MW vs mean abs P $345/MW.
- So roughly 70-80% of path price variance (out-of-node) is a DA-network object; the rest is auction-vs-DA mismatch (or unidentified lambda).
- Comparison: B x window-mean S explains P with R^2 0.467; top-K realized sum e S explains Y with R^2 0.441; P explains Y with R^2 0.264 (`analyze_K200.log`).

## 3. KEY QUESTION I4: does the auction's constraint-level view beat history? Answer: it adds information but does not clearly beat history.
Pooled over 19,200 constraint-months (K=200), corr with realized S_k (`analyze_K200.log`): lambda^A 0.292 vs window-mean S 0.279; per-month-class mean corr 0.342 vs 0.325. Corr between the two forecasts is only 0.293, so they carry different information.
- Encompassing regression S = a + b1 lambda^A + b2 windowmeanS, month-class clustered SE: b1 = 0.405 (0.051), b2 = 0.366 (0.032); R^2 0.085 (lambda only), 0.078 (history only), 0.126 (both). Both coefficients are far below 1, so both forecasts are over-dispersed.
- K=400 (`analyze_K400.log`): corr 0.236 (lambda) vs 0.294 (history); b1 = 0.612 (0.062), b2 = 0.426 (0.032); R^2 0.056 / 0.086 / 0.116. At K=400 history is better alone, so the "auction ties history" result is K-dependent; the incremental information of lambda^A (b1 t about 8-10) is robust.
- By persistence (K=200): persistent constraints: corr 0.496 (lambda) vs 0.373 (history), R^2 0.246 vs 0.139, b1 = 1.00 (0.195). Regular: 0.271 vs 0.176. Sporadic: 0.131 vs 0.089, but b2 > b1 (0.32 vs 0.19). K=400 persistent: 0.410 vs 0.407, a tie. The auction helps most on persistent-and-regular constraints; neither is good on sporadic ones.
- MAE (raw lambda, K=200): lambda 3,058; history 2,487; zero forecast 1,341. Both over-dispersed forecasts lose to forecasting 0 in MAE. Scale-calibrated lambda/c (c is the B scale factor below): 2,645 vs history 2,487; 50/50 blend 2,364 (`analyze2_K200.log`). At K=400 lambda/c 1,278 vs history 1,426, blend 1,272 (`analyze2_K400.log`). The auction beats history by MAE on persistent constraints (4,198 vs 5,351 at K=200) and loses on sporadic ones (2,141 vs 1,461).
- Trimming the top 1% |S| leaves the conclusion unchanged (corr 0.256 vs 0.228).
- Calibration note: the realized nodal sums are about 1.27x (median) what B x S gives, because ridge shrinks B (`calib.log`: c mean 1.278, median 1.268, range -0.13..2.18; r2 with c=1 mean 0.554). So lambda fitted through B is inflated about 1.27x relative to S. Raw r = S - lambda is therefore biased; the calibrated r uses lambda/c. The calibration uses delivery-month realized data (scale only, retrospective).

## 4. First look at premia (all retrospective, exploratory, no forecasting claim)
Raw sign of S_k and lambda_k depends on the mu/B sign convention (mean S is negative), so pooled mean(S - lambda) is not interpretable alone. Use the orientation-free version r_or = sign(lambda_k) x (S_k - lambda_k/c): positive means realized congestion in the auction's priced direction exceeded the price (auction under-priced), negative means over-priced. 
K=200, scale-calibrated (`analyze2_K200.log`), $/MW per class-month, clustered t:
- All: -1,091 (t -11.6); MW|E|-weighted -1,035. Median -1,093.
- Persistent: +523 (t 2.18), |E|-weighted -137. Regular: -1,006 (t -7.7). Sporadic: -1,500 (t -19.6), |E|-weighted -1,342.
- Magnitude ratio mean|S| / mean|lambda/c|: persistent 1.34, regular 0.73, sporadic 0.29.
- By year: 2021 -357 (t -2.2), 2022 -1,820, 2023 -952, 2024 -1,235 (t -6.7 to -9.9).
- Market exposure aligned with auction-priced direction: -835 (t -7.8); against: -1,598 (t -15.2).
K=400 (`analyze2_K400.log`): all -127 (t -3.5, |E|-weighted -292); persistent +1,548 (t 10.1); sporadic -455 (t -16.4); ratios 2.66 / 1.33 / 0.44.
- Robust pattern (sign holds at both K, and uncalibrated): the auction over-prices sporadic, short-lived constraints (realized |S| about 30-45% of the implied price) and under-prices (K=400, strongly; K=200, mildly) persistent ones. The overall pooled premium is not robust (-1,091 at K=200, -127 at K=400), and depends on the calibration and on K.
- Uncalibrated, non-oriented raw mean r = S - lambda (`analyze_K200.log`): +551 (t 7.4) at K=200 but -29 (t -0.8) at K=400. Do not quote this raw number.
- Selection caveat: top-K is chosen by window |mu| mass, so the sporadic group is "large in the past but intermittent" and reverts; this is not a pure auction effect. A premium on persistent constraints would likely also look like momentum in history.

## 5. Decomposition of FTR profit, MW-weighted mean $/MW (`analyze2_K200.log`, `analyze2_K400.log`)
Y - P = [Y - c sum e S] (DA-side error: unseen constraints, non-top-K, B error) + [c sum e S - sum e lambda^A] (constraint premium) + [sum e lambda^A - P] (auction mismatch).
- K=200: 30.09 = 31.29 + (-14.41) + 13.22. K=400: 30.09 = 16.97 + 0.82 + 12.30.
- The premium term's mean is not robust (-14 vs +0.8). The mismatch term is a stable +12 to +13 $/MW; I suspect it is largely a ridge/truncation artifact (sum e lambda is shrunk toward zero while P has a mean), not mispricing; unverified.
- Cross-sectional: the premium term (K=200, cross-fitted lambda, calibrated) explains R^2 0.355 of profit Y-P; the DA-side term 0.25; mismatch corr 0.04. So the constraint view explains meaningful dispersion in path profit (this is retrospective, uses realized S), but it is mostly the S side of S - lambda.
- Share of realized |S| mass (`analyze_K200.log`): top-200 window constraints 53.8%, other window constraints 20.7%, constraints unseen in the window 25.5%.

## 6. Cross-check with the auction's published constraints (partial route b)
Auction `DeviceName` begins with the DA constraint ID (e.g. "342618:FORMAN TR12 FLO ..."), so the ID prefix joins the two spaces exactly. Of the top-200 rows, 25.3% match (K=400: 18.9%) but they cover 55.8% of top-200 |S| mass and 31.8% of |lambda| mass. For matched rows corr(|lambda^A|, |MarginalCost|) = 0.431, Spearman 0.615 (K=400: 0.328 / 0.547). Signed correlation is meaningless here (MarginalCost is published unsigned; sign agreement only 16%). This is genuine corroboration that the inverted lambda tracks the auction's own constraint prices, but also shows most of my top-200 are not auction-binding constraints, so those lambdas are attributions, not auction facts. Source: `analyze_K200.log`, `analyze_K400.log`. `excess_returns.csv` carries `auction_marginal_cost` for matched rows. An unexploited next step is to use the matched marginal costs directly as lambda for matched constraints and to invert only the remainder.

## Outputs
- `work/agents/round2/inverter/excess_returns.csv` (19,200 rows: month, class, constraint_id, S_k, lambda_A, window_mean_S, window_hours [class hours in the window], class_hours, window_bind_hours, window_months_bound, window_months, mkt_exposure_MW [sum over awards of MW x e_ik], auction_marginal_cost, persistence, excess_r). Persistence: share of window months with any binding hour of that class: >=75% persistent, 1/3-75% regular, <1/3 sporadic.
- `excess_returns_K400.csv`, `excess_returns_calibrated.csv` (+_K400: c, lam_true=lambda/c, r_cal, r_or), `calibration_c.csv`, `nodal_fit.csv`, `select_k_grid.csv`, `select_k_block_grid.csv`, `paths.pkl`.

## Caveats and unresolved
- Window-mean S is scaled per class hour: (sum of window S / window class hours) x delivery-month class hours.
- The lambda ridge shrinks toward 0, not toward history, so lambda cannot be called an independent measurement for collinear constraints. A variant shrinking toward the matched auction marginal costs was not run.
- Scale factor c is estimated from realized data; the premium numbers are retrospective, not forecasts or priced risk.
- Constraints unseen in the window (25% of |S| mass) are outside this table by construction, so I5 (does the auction anticipate new constraints) is not addressed here; the matched marginal-cost route could.
- Rules followed: data_access only, no 2025, no existing files modified, outputs in work/agents/round2/inverter and this report.

## Discussion (after reading the matcher, designer and skeptic reports)

### Small checks run in this step (inputs: `work/agents/round2/inverter/excess_returns.csv`, `calibration_c.csv`; no new files)
- On my 4,849 top-200 rows with a published marginal cost: 83.7% have lambda<0, i.e. the same sign as DA S, which supports lambda^A = -MC (matcher, designer). Sum S = -14.30M, sum(-MC) = -26.56M, sum lambda = -14.18M. So on listed rows realized |S| is 0.54 of the auction's own MC. This agrees with the designer's "matched set overpriced (247.8 vs 402.3)" and the matcher's "listed devices X = -22.4M, negative in 47 of 48 months".
- My inverted lambda is NOT close to -MC in level on those rows: the slope of lambda on -MC is 0.155, and sum lambda is about equal to sum S rather than sum(-MC). The ridge inversion therefore redistributes the auction's price across collinear constraints and lowers the level for listed ones. Published MC is the better level anchor for listed rows; my inversion is only useful where MC is missing.
- The calibration scale c is not a single constant: monthly c averages 1.30 / 1.41 / 1.18 / 1.21 for 2021-2024, range -0.13 to 2.18. It is therefore not a pure ridge-shrinkage constant. The coincidence with the matcher's 1.27 (total MC if unmatched rows are scaled up) is probably accidental; I could not link them in the time available.

### What I agree with
- Nomogram/ID bridge (designer, matcher, skeptic, and my section 6) is the single most useful new fact. Four independent counts agree: about 25% of rows carry a DA ID, 85% of those are in the window, and they hold 45-56% of window |S| mass.
- Seen-constraint payoff is roughly the price paid. Designer: sum X S = 535.1M against P = 536.4M. My path result is consistent: the constraint-premium term is not robust in sign, while the DA-side term (unseen/drift) is large and positive. My K=200 DA-side term 31.29 of 30.09 $/MW is the same story as the designer's 181.8M unseen term.
- Listed constraints are overpriced and unlisted ones underpriced, and the two offset (matcher -22.43M / +22.51M; designer group A -25.5 vs groups B/C +17.7 to +28.6). My persistent-vs-sporadic split is the same pattern in a different slicing (selection on past size, then reversion).
- Over-dispersion is a shrinkage toward zero shared by the history price (designer 0.54 vs 0.5; mine 0.4-0.6 in the encompassing regression). It does not need a special auction error.
- Skeptic: selection threat (non-binding nomograms give S - lambda < 0 mechanically) and 'seen in window' split are right, and agree with my regression-to-the-mean doubt.
- Sign check on 18 To-From/From-To anomalies and a direct sign dictionary are still open; all four reports use statistical sign evidence.

### What I disagree with, and why
1. Designer, 'unseen constraints = 181.8M of the profit' should not be quoted as a decomposition without sensitivity. My own number for the same term moves from 31.29 to 16.97 $/MW when K goes from 200 to 400, and c varies by month from -0.13 to 2.18. Part of 'unseen' is stale B and ridge shrinkage. Their oracle misfit of 0.8M is in-sample with about 400 constraints against 2,300 nodes, so it is flattering.
2. Designer, lambda = 0 on unlisted rows: groups B and C means (+17.7 to +28.6) are raw payoff, not excess returns. They are labelled as such, but the headline 'listed negative, unlisted positive' is partly a mechanical result of setting the price to zero for the 75% of rows that have no ID. My inversion shows that the auction does price much of that mass through other constraints (R^2 0.70 cross-fitted for path price using lambda over 200 constraints, 0.79 at K=400). So the correct claim is 'total price is about right, and the allocation by device is off', not 'unlisted constraints are underpriced'.
3. Matcher, 'X = T - MC' sums with 'unlisted +22.5M' offset the listed term almost exactly. That is the same accounting identity as the designer's sum X S = P at the market level. It is a consistency check, not an independent finding of fair pricing, because X is a device-level congestion total, not weighted by the FTR market's actual net positions e_ik. The path-level profit is Y - P = 30 $/MW, so the offset says nothing about FTR profit until weighted by e.
4. Skeptic, 'the constraint test partly compares DA history with itself' is right in 55-70% of the weight, but the conclusion that this removes the test is too strong. My encompassing regression shows the inverted lambda keeps b1 = 0.41 (t about 8) beyond history, and the designer's FM regression keeps 0.10-0.17 (t 2.4-3.7) after S, S-lag1. The extra information is small but present.
5. Matcher, 'the auction anticipates almost nothing about wholly new devices' (10.3% vs 7.8% placebo, t = 1.3). That test uses listing frequency by mass, which is a hit-rate on the unseen set only. It does not exclude price information carried through nodal prices on other constraints (my route a). I have not tested this either, so the claim stays open (I5).
6. My own K=200 pooled premium of -1,091 (t -11.6) should be retracted as a headline. The designer's group-level means and the matcher's listed-device sums agree on the direction for listed constraints, but my calibrated K=400 number is -127 (t -3.5). Only the sign pattern by persistence replicates.

### How the four pieces combine into one model and one test
1. Price layer (matcher + designer): for ID-matched constraints use lambda^A = -MC directly (about 25% of rows, 45-56% of window |S| mass). Do not invert these.
2. Fill layer (mine): invert the remaining part of the auction nodal price phi, subtract sum_k B[k,n] (-MC_k) over matched rows, and solve ridge for the residual on the remaining constraints, shrinking toward the window mean (not toward 0) with a cross-fitted hash-fold choice of K. Report the nodal R^2 of the residual as the measure of how much of the price is explained by constraints the auction does not name.
3. Group layer (skeptic + designer): pre-registered groups, fixed ex-ante: (i) ID-listed, (ii) ID-unlisted but in window, (iii) device-listed but new ID (matcher's seen-device unseen-ID class), (iv) unseen in window. Within each, split by persistence (mine). Factor return f_g = sum_{k in g} X_k (S_k - lambda_k)/MW with X_k the market's net exposure (designer), HAC by month. This ties the premium to the actual position.
4. Test (all): (a) group factor means with block bootstrap by month and leave-top-5-out; (b) the encompassing regression S_k on lambda, S-bar, S-lag1 by group (designer); (c) path alpha regression of G on MKT + the factors, cross-fitted by month and endpoint; (d) the profit decomposition into listed premium, unlisted premium, unseen drift, and auction mismatch, reported with K/c sensitivity.

### Recommended final design
Combine the above, with these rules: published MC for listed rows; ridge fill-in only on the residual; calibration c estimated from window-only data (not delivery-month realized) and shown as a sensitivity band, not a point; report the persistent-vs-sporadic and listed-vs-unlisted splits as the candidate headline, each with regression-to-the-mean control (permuting persistence labels, or placing the same selection on S-bar-based pseudo-prices); retain the K=200/400 and ID-only fits as three versions of lambda and quote only results that survive all three. Add the nomogram bridge and the sign/unit result as INSIGHTS items (the matcher's units: MC is $/MW for the month-class; the sign: lambda = -MC). Correct I7 citation (skeptic).

### Biggest risk
That the headline is an accounting identity plus selection: seen-constraint price equals seen payoff on average, and the remaining profit sits on constraints that the auction cannot name, so the measured 'premium' is driven by how lambda is defined for unlisted rows (zero, ridge, or scaled) rather than by an auction pricing error. Without an information-clean lambda for the unlisted 75% of rows, the factor means and the alpha test are not identified.
