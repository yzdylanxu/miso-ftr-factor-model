# P3-desk (Revision 1): Why did this path pay? A constraint-by-constraint attribution of MISO FTR payoffs

**New title:** *Why did this path pay? A network attribution and risk map for MISO FTR payoffs, and how much a trailing average and the auction price already explain.*

# Revision 1 (2026-12-04, answers PI-review-1)

Status in one line: P3 is now an attribution and risk model (Part 1), not a pricing test. Over 48 months x 2 classes, window-B exposures times the month's realized constraint prices explain 57% of the cross-section of path payoffs (MW-weighted R^2), against -6% for the trailing path average, 12% for that average rescaled by realized market-wide congestion, and 27% for the auction price. This is **reconstruction, not forecast**. The network's weak spot is also quantified: 25% of shadow-price mass sits on constraint IDs the window never saw, and B explains only 16% of payoff in hours dominated by them.

## (a) Point-by-point response to the PI

**G1. What does the network do that a trailing nodal average cannot?** One sentence: given which constraints actually bound, the network turns a constraint outcome into a payoff for every path and names the constraints that produced it, while a trailing average returns one fixed number per path whatever happens. Numbers (all 48 months, 96 month-classes; `monthly_class.csv`, `summary_stats.csv`): trailing average R^2 = -0.057; trailing average scaled by the month's realized total-|shadow price| intensity (same market-wide information as b, no network) = 0.119; (b) = 0.572. Adding (b) to the trailing average in a free-slope regression lifts R^2 from 0.18 to 0.60 (+0.42, `inc_over_trail`). **Agreed, with a limit I state openly:** (b) uses realized prices and a trailing average does not, so (a) vs (b) is not a horse race between forecasts. The fair no-network benchmark with the same information set is (a1), and the network placebo below uses exactly the same realized prices with the network scrambled. Neither is a forecast claim.

**G2. Control for the auction price.** Agreed in the form that fits an attribution model: the auction price P is added as an ex-ante explainer of Y and as a control. R^2 of Y on P is 0.266 raw (0.37 with free slope and intercept); adding (b) to P lifts the free-slope R^2 to 0.636 (+0.266, `inc_over_price`, NW t = 13.4). Slope of Y on P (MW-weighted cross-section per month-class, intercept included): mean 0.966, median 0.931 (`monthly_class.csv`, `slope_Y_on_P`), not the 0.78 the PI quoted; that figure probably comes from a different pooling (Y/H on P/H across months, or different weights). I report ours and flag the difference for the PI to reconcile. P3 makes no mispricing claim, so no P-controlled pricing test is needed here; the pricing tests live in P2.

**G3. One primary hypothesis, frozen.** Agreed. The primary statistic and thresholds are in the FROZEN SPEC and were written to `PREFREEZE.txt` before the 48-month run (placebo thresholds in `PREFREEZE2.txt`, written after the main table but before the placebo ran). Reported on all 48 months and on the 42 non-probe months. **Candid caveat:** the primary comparison is nearly guaranteed to pass, because (b) sees realized prices. It works as a sanity gate for the pipeline, not as a discovery. The informative results are the descriptive ones (size of the gap, where the misses are).

**G4. Accessibility.** One headline table (R^2 ladder plus owner-area split) and one figure (waterfall) below. No statistics beyond R^2 and a mean difference.

**P3 specifics.**
- *(a), (b), (c) across 48 months, MW-weighted R^2:* done; table below. (c) is reported by shadow-price mass and by payoff.
- *Drop the in-month oracle B:* done. The unseen payoff share is no longer estimated from an overfit B. Instead I split each delivery hour by the share of its shadow-price mass that sits on unseen IDs, and compare how well window B explains the true realized payoff in each hour group (no second B).
- *Waterfall for 2-3 large paths in one month:* done (`waterfall.png`). Month rule fixed before looking: the Peak month with the median R^2(b) (25th of 48 ascending), which turned out to be 2024-06, a probe month; the three paths are the largest by MW x |Y|. A figure is illustration, so the overlap with the probe set does not matter.
- *Owner-area split from P1:* brought in (Panel C). I changed one P1 rule and say so: the 12-area list fixed from 2020 mass covers only 47% of 2021-24 mass (OTP, 13.9% of mass, is not in it), so for this descriptive table the list is the 15 largest owner tags by 2021-24 mass; this is not a forecast input. Constraints with no owner tag (transformer or base-case names) are labelled UNTAGGED (2.2% of mass); I did not use the node-prefix fallback because unseen IDs have no B and so no nodes to read a prefix from.
- *Bucket regression (rare-costly):* removed from P3 and handed to P2 as a robustness variant, as instructed. The six-month probe numbers stay in the history section below for P2 to use.
- *Pushback / extra evidence.* The PI's framing treats the unseen IDs as the model's main weakness. The hour-split evidence says they are only part of the story: even in hours where unseen IDs carry under 10% of the mass, B explains 68% of payoff, not 90-100%. About a third of payoff stays unexplained there, which is error in B for constraints it has seen (ridge shrinkage, B drift). A stale B (12 months old) explains 25% against 55% for the fresh B on the same paths, so B drifts quickly. P1's branch-family fix for unseen IDs will help, but it is not the only gap.

## (b) New probe numbers (all from `work/agents/scratch/p3-desk/rev1/`)

| Claim | Number | Source file |
|---|---|---|
| R^2 of Y, trailing path average (a), mean of 96 month-classes (Peak / Off-peak) | -0.057 (-0.008 / -0.106); negative in 29% of month-classes | `monthly_class.csv`, `summary_stats.csv`, `summarize.log` |
| (a1) trailing avg x realized market-wide congestion scale | 0.119 (0.112 / 0.126) | same |
| Auction price P as the explainer | 0.266 (0.266 / 0.266) | same |
| (b) window B x realized constraint prices | 0.572 (0.554 / 0.589); range 0.128-0.880 across month-classes | same |
| Primary: dR^2 = R^2(b) - R^2(a1), monthly mean | 0.453, NW t 14.2, (b) beats (a1) in 100% of months (95 of 96 month-classes); 42 non-probe months 0.455, t 13.6; halves 0.471 (t 12.7) and 0.434 (t 9.1) | `summary_stats.csv` |
| Incremental R^2 of (b) over trailing avg / over P (free-slope fits) | +0.417 (t 17.0) / +0.266 (t 13.4); with both b and P, R^2 = 0.636 | same |
| Free-slope fit: P alone / (b) alone / P + (b) | 0.370 / 0.584 / 0.636 | `monthly_class.csv` |
| Per-path top-10 constraint terms vs all | 97.2% of R^2(b) (0.556 vs 0.572) | `summary_stats.csv` (`path_top10_share`) |
| Unseen IDs: share of abs shadow-price mass (Peak / Off-peak) | 25.0% (27.4% / 22.6%) | `monthly_class.csv`, `summarize.log` |
| Thin IDs (in window, 1-23 binding hours): mass / share of path abs reconstruction | 7.5% / 17.8% | same |
| Hours with unseen mass >= 50% of the hour's abs mu: share of hours / share of payoff | 11.5% / 11.6% (equal: unseen-heavy hours are not unusually valuable) | same |
| R^2(b) in unseen-heavy hours vs other hours | 0.16 vs 0.61 | same |
| R^2(b) by hour bin of unseen mass share: 0-10% / 10-30% / 30-50% / 50-100% | 0.68 / 0.59 / 0.42 / 0.21 (hours 24% / 42% / 23% / 12%) | `hourbins.csv`, `placebo_summary.log` |
| Network placebo: same B marginals and realized prices, node labels of B shuffled (5 seeds) | raw R^2 -4.4 (never above -0.31); free-slope 0.001 (max 0.007) vs 0.584 real | `placebo.csv`, `placebo_summary.log` |
| Stale B: B from the window 12 months earlier, same paths (72 month-classes, 2022-2024) | R^2 0.252 vs 0.549 fresh; stale worse in 94% | `placebo.csv`, `placebo_summary.log` |
| Owner areas: share of mass / share of that mass unseen / share of path abs reconstruction | OTP 13.3% / 20% / 10.6%; WAUE 11.9% / 16% / 9.7%; ALTW 6.7% / 22% / 9.5%; EES 2.7% / 48% / 2.7%; OTHER 20.2% / 34% / 16.4% | `area_table.csv` |
| The old 2020-fixed 12-area list covers | 47% of 2021-24 mass | `other_areas.log`, `area_table_2020list.csv` |

Negative and awkward findings, kept: the trailing average is worse than a constant in 29% of month-classes (raw R^2 below zero); P alone beats (a1) as an explainer; (b) falls to 0.13 in the worst month-class; B halves its explanatory power in a year.

## (c) FROZEN SPEC

**Objective.** For each delivery month and class, measure how well different explainers account for the cross-section of realized path payoffs Y, and show where (which constraints, owner areas, seen or unseen) the explained part comes from. All results are labelled "reconstruction" unless the explainer uses only pre-auction information ((a) and P).

**Inputs (only via `agents/data_access.py`; delivery months 2021-01..2024-12; never 2025).**
- `load_month(m)`: `prices` (hours x nodes), `mu` (sparse hours x constraints), `ids`. `window_exposures(m)`: B (constraints x nodes, hub-relative, lambda 1e4), `ids` (window ID list), `nodes`. `window(m)`: months m-13..m-2 (shorter early in 2021). `load_awards(m)`; `constraint_names()`; `peak_mask`.
- Paths: awards with Type = BUY and HedgeType = OBL, pooled by (Class, Source, Sink); MW = sum of MW; Y = MW-weighted mean of `target_per_mw`; P = MW-weighted mean of `ClearingPrice`; H = `hours`. Keep paths whose Source and Sink are both in B's `nodes`. Skip a month-class with fewer than 50 paths (none occurred).
- Class hours: Peak = `peak_mask` hours (HE7-HE22 EST weekdays excluding MISO holidays); Off-peak = all other hours of the month.

**Quantities, per month m and class c, over paths i (weights w_i = MW_i).**
- Exposure e_ik = B[k, sink_i] - B[k, source_i] for k in the window IDs.
- Realized class price sum S_k = sum over hours in class c of mu_{k,h}, window IDs only (IDs absent from the window drop out; that is what "unseen" means).
- (b) reconstruction: f_b,i = sum_k e_ik S_k. **Equation: Y_i = f_b,i + r_i**; r_i is the part not explained (unseen IDs, errors in B, anything else). The contribution of constraint k to path i is e_ik S_k (the waterfall bars).
- (a) trailing path average: f_a,i = H x (mean over window class-c hours of node price at sink minus same at source), window = months m-13..m-2.
- (a1) no-network benchmark with the realized market-wide scale: f_a1,i = f_a,i x k, where k = (mean over delivery-month class-c hours of the hourly sum over all constraints of |mu|) / (same mean over the window's class-c hours). No capping.
- P: the auction price P_i.
- R^2 (raw, no refit): 1 - sum w (Y - f)^2 / sum w (Y - Ybar_w)^2, Ybar_w the MW-weighted mean. Fitted version (secondary): weighted OLS of Y on an intercept and the explainers, weighted R^2.
- Seen / unseen / thin (per delivery-month ID): unseen = ID not in the window's ID list; thin = in the list but binding in fewer than 24 window hours (all window hours, any class); seen otherwise. Mass share = sum of |mu| over class hours for the group / total |mu| over class hours.
- Unseen share of hour h: u_h = (sum over unseen IDs of |mu_{k,h}|) / (sum over all IDs of |mu_{k,h}|), 0 if nothing binds. Unseen-heavy hours: u_h >= 0.5. Hour bins: [0,0.1), [0.1,0.3), [0.3,0.5), [0.5,1]. For a bin, Y_bin,i = (sum of node price at sink over bin hours) minus (same at source), f_b,bin,i = e_i . (S over bin hours); R^2 across paths as above; skip bins with fewer than 5 class hours.
- Owner area of a constraint: the first tag in the `Branch` field of the form `(TYPE/OWNER/OWNER2)`, i.e. OWNER; no tag = UNTAGGED. Area list = the 15 largest OWNER tags by total |mu| mass over delivery months 2021-24 (OTP, WAUE, AMIL, NSP, ALTW, CIN, MPS, AMMO, MEC, NIPS, EES, EAI, WR, ALTE, DPC; saved in `areas12.csv`, file name historic); all other tags = OTHER. Area contribution A_ia = sum over k in the area of e_ik S_k. Per area report: mass share, unseen share of the area's mass, and E_w|A_ia| as a share of the sum over areas of E_w|A_ia|, averaged over month-classes.
- Placebo: for each month-class, 5 random permutations of the node labels of B's columns (numpy `default_rng(month ordinal)`), recompute f_b with the same S; report the mean raw R^2 and the mean free-slope R^2.
- Stale B (descriptive): for m >= 2022-01 use `window_exposures(m-12)`, rows aligned by constraint ID (IDs absent = 0), paths restricted to nodes in both Bs; compare R^2 with the fresh B on the same paths.

**Primary statistic.** dR2_m = mean over the two classes of [R^2(f_b) - R^2(f_a1)], m = 2021-01..2024-12 (48 values). Report mean, median, share of months positive, and the Newey-West t (Bartlett weights, 3 lags: variance = (e'e/n + 2 sum_{l=1..3} (1 - l/4) e_t e_{t-l}/n)/n on demeaned e; t = mean / sqrt(variance)).

**Pass / fail (all required).**
1. Mean dR2 >= 0.10 and NW t >= 3.
2. R^2(f_b) > R^2(f_a1) in at least 75% of months.
3. Same sign with NW t >= 2 in each half (2021-22, 2023-24).
4. Network placebo: median over 96 month-classes of raw R^2(shuffled B) <= 0.05, and R^2(f_b) > R^2(shuffled) in at least 95% of month-classes.
5. Attribution check: per-path top-10 constraint terms (largest |e_ik S_k|) give >= 90% of the all-constraint R^2(f_b), mean over month-classes.

Observed in the probe (all 48 months): 1 pass (0.453, t 14.2); 2 pass (100%); 3 pass (t 12.7 and 9.1); 4 pass (median -3.7; 100%); 5 pass (97.2%). Because (b) uses realized prices, criteria 1-3 are a sanity gate. Interpretation rule: a pass means "the effective-shift-factor network translates realized constraint prices into path payoffs far better than the same market information without the network". It does not mean forecasting or mispricing.

**Benchmarks.** (a) trailing path average, ex ante; (a1) trailing average x realized market scale, no network; P; node-shuffled B placebo; stale B (12 months). Not included: in-month oracle B.

**Robustness list (secondary, fixed in advance).** (i) the 42 non-probe months; (ii) Peak and Off-peak separately; (iii) by year; (iv) equal path weights instead of MW; (v) thin cutoff 12 and 48 hours; (vi) unseen-heavy cutoff 0.3 and 0.7; (vii) free-slope R^2 alongside raw.

**Outputs.** `monthly_class.csv` (one row per month-class, all R^2 and shares), `monthly_means.csv`, `summary_stats.csv` (mean, median, NW t, share positive by subset), `placebo.csv`, `hourbins.csv`, `area_monthly.csv`, `area_table.csv`, `waterfall_data.csv`, `waterfall.png`, and a run log. Waterfall rule: the Peak month with median R^2(b) (rank 25 of 48 ascending); the three paths with the largest MW x |Y|; bars = six largest |e_ik S_k| for the path, then "all other seen", total = reconstruction, "not explained" = Y minus reconstruction, total = Y; dashed line = auction price. Labels from `constraint_names()`. Reference code: `rev1/run48.py`, `summarize.py`, `placebo.py`, `waterfall.py`, `plot_waterfall.py` (the plot uses the system `python3` because the project venv has no matplotlib).

**Implementation hours.** About 3 (the probe code in `rev1/` runs all of it in under 15 minutes; port into `agents/experiments/E3-desk/run.py`, add the run log and headline table, tidy the figure).

## (d) Headline table and figure for an industry audience

**Table. "What explains a month's FTR payoffs?"** (R^2 across paths, MW-weighted, mean of 96 month-classes, Jan 2021 - Dec 2024; Peak / Off-peak in brackets)

Panel A (before vs after the fact):

| Explainer | Known before the auction? | R^2 |
|---|---|---|
| Path's trailing average congestion (no network) | yes | -0.06 (-0.01 / -0.11) |
| Auction price | yes | 0.27 (0.27 / 0.27) |
| Trailing average x month's market-wide congestion scale (no network) | no | 0.12 (0.11 / 0.13) |
| Network: exposures x realized constraint prices (seen constraints only) | no | 0.57 (0.55 / 0.59) |
| Same, with node labels scrambled | no | about 0 (0.001 free-slope) |
| Same, 10 constraint terms per path | no | 0.55 (97% of the full network) |

Panel B (where the network cannot see): unseen constraints are 25% of shadow-price mass; network R^2 is 0.68 in hours with under 10% unseen mass and 0.21 in hours where unseen constraints carry at least half.

Panel C (owner areas, ranked by 2021-24 mass; share of constraint mass / share of that mass on constraints the window never saw): OTP 13% / 20%; WAUE 12% / 16%; ALTW 7% / 22%; NSP 7% / 31%; AMIL 6% / 20%; AMMO 5% / 26%; MPS 5% / 12%; CIN 5% / 24%; EES 3% / 48%; EAI 2% / 48%; other areas 20% / 34%. (Source: `area_table.csv`. Caption must say the area list was ranked on the full 2021-24 sample.)

**Figure.** `work/agents/scratch/p3-desk/rev1/waterfall.png` (data `waterfall_data.csv`): for the three largest Peak paths of 2024-06, one bar per top constraint (for example PALMYRA XFMR_1 FLO MAYWOOD-HERLEMAN alone is -2,736 of AMMO.CC.KEOKUK -> AMIL.MERDS.MVP's -3,057 $/MW), then "all other seen constraints", the reconstruction, the part not explained, realized payoff, and the auction price as a dashed line. The second path (NSP.LYONC.MVP -> NSP.MINVLY.MVP) shows the weakness honestly: reconstruction 637 of 2,202 realized, the rest not explained.

## Remaining risks
- The primary pass is nearly guaranteed because (b) uses realized prices. It is a reconstruction. No forecasting, risk-premium or mispricing claim follows, and the report must say so.
- Constraint identity (renamed or re-numbered IDs, the same monitored branch under different contingencies) is unresolved; the unseen and thin shares depend on it, and P1's branch-family work could move them.
- The error left in hours with little unseen mass (R^2 about 0.7) is not diagnosed here; it could be ridge shrinkage, B drift, or non-linear effects.
- Raw R^2 with MW weights can be dominated by a few very large paths; the robustness list includes equal weights.
- The owner list uses the full 2021-24 mass ranking (look-ahead for labels only), stated in the table caption.
- The Y-on-P slope here (0.97) differs from the PI's 0.78; the pooling needs reconciling.
- Contractual target payoffs, not cash. All 48 months were run before the thresholds were finalised in the written spec, so criteria 1-5 are not out-of-sample; the six probe months are flagged only in the 42-month robustness.

# History: original proposal (before Revision 1)

# P3-desk: Constraint attribution and the "rare but costly" constraint test

## Three-sentence summary
A desk wants to know which handful of constraints drive a path's monthly payoff and whether the auction over- or under-pays for exposure to particular kinds of constraints. We split each path's network fair value (exposure to each constraint times its recent average shadow price) into three buckets known before the auction: the 20 chronic constraints, the rare-but-costly constraints, and everything else. The test asks whether paths whose fair value rests on rare-but-costly constraints earn less profit per MWh than chronic-constraint paths of equal fair value, i.e. whether the auction pays a lottery premium for tail congestion.

## The model
Plain words. Part A (attribution, descriptive): for each path, list e_ik * S_k over constraints k, where S_k is the delivery month's realized shadow-price sum over the class hours; keep the 10 largest terms per path. Part B (pricing test): for month m use the 12-month window; chronic = top 20 window constraints by sum of |shadow price|; rare-costly = not chronic, at least 20 but at most 3% of window hours binding, and mean |price| when binding at or above the window median; other = the rest. Each month and class, regress realized profit G_i on the three bucket fair values, MW-weighted.

    f_ig = sum_{k in g} e_ik * mubar_k   (mubar = window mean class-hour shadow price; e_ik = B[k,sink] - B[k,source])
    G_i = a + b_chronic f_i,chronic + b_rare f_i,rare + b_other f_i,other + noise

A desk analyst can rebuild this in a spreadsheet from B, the window price table and three constraint lists.

## Where the network enters
Everywhere: the exposures e_ik, the constraint identities, and the grouping by binding frequency and cost. Part A is a pure constraint-attribution tool. Part B has bucket fair values as three network factors whose loadings are f_ig.

## Pre-registered test (fixed now)
- Hypothesis: the auction overpays for rare-costly exposure, so b_rare < b_chronic (and b_rare < 0).
- Metric: d_m = b_rare - b_chronic per delivery month (average of Peak and Off-peak slopes); mean d_m, Newey-West (3 lags) t.
- Sample: confirmatory months are the 42 of 2021-01..2024-12 excluding the 6 probe months (2021-06, 2022-03, 2022-10, 2023-06, 2024-06, 2024-10), because the probe suggested the direction. No 2025.
- Benchmark (no network identity): placebo buckets. Each month draw 200 random "rare" sets of the same size from the same eligible pool (active at least 20 hours, not chronic), ignoring cost and frequency; compute the mean d_m for each draw. Also report the unsplit slope of G on total f.
- Pass, all required: (1) mean d_m < 0 with NW t <= -2.5; (2) d_m < 0 in at least 60% of months; (3) same sign with t <= -1.5 in each half (2021-22, 2023-24); (4) observed mean d_m is below the 2.5th percentile of the placebo means. Failing (4) means "any grouping gives this; it is the generic price-dispersion effect".
- Part A pass (descriptive, 48 months): per-path top-10 constraints give R^2 at least 90% of the all-constraint reconstruction R^2 (label: reconstruction). Reported regardless: R^2 using the window's top-20 constraints, and the unseen-ID share.

## Probe results (6 months x 2 classes; BUY OBL awards pooled by class/source/sink; paths with both nodes in B)
- Reconstruction, all constraints, window B with realized prices: R^2 of Y mean 0.50 (0.26-0.77), corr mean 0.78 (0.67-0.92). Source: work/agents/scratch/p3-desk/probe_recon.csv (probe_recon.py, .log).
- Attribution is concentrated per path: each path's own top-10 terms give R^2 0.488 vs 0.496 for all (98%); top-20 give 0.494. Same file.
- Not concentrated across paths: the window's top-10 / top-20 constraints give R^2 0.075 (-0.007 to 0.16) and 0.148 (0.004 to 0.54); the delivery month's own top-20 (oracle) give 0.435. So "watch the usual suspects" fails; the drivers change month to month. Same file.
- Unseen IDs: 15-37% of |shadow-price| mass (mean 27%) belongs to constraint IDs absent from the window (149-223 IDs per month). Using an in-month ridge B (overfit, an upper bound; its all-constraint R^2 is about 1.00), unseen IDs carry 20-51% of paths' absolute reconstructed payoff (mean 36%) and about 25% of mean payoff; seen-only R^2 under that B is 0.79 (0.52-0.94). Same file.
- Bucket regression (probe_groups.csv): about 20 chronic, 340-370 rare-costly per window. b_rare mean -0.45 (-0.73 to -0.04), negative in 12 of 12 class-months, below b_chronic in 10 of 12 and below b_other in 10 of 12; b_chronic -0.15, b_other -0.16. Group sizes: probe_groupsizes.csv. Six months cannot support a t-test; and negative slopes on every bucket echo the generic price-dispersion result seen in P2.

## Effort estimate
About 6 agent-hours: windows and group lists for 48 months (1.5), monthly regressions and Newey-West (1), placebo draws (1), Part A over 48 months with figures (1.5), robustness (K, frequency and cost cutoffs, equal weights, region cuts by node prefix; 0.5), write-up and spreadsheet recipe (0.5).

## Risks
- Direction chosen after seeing six months; mitigated by excluding them but window overlap means the 42 months are not independent of the probe.
- Rare-costly slopes may only restate "high-fair-value paths lose money"; placebo test (4) guards against that.
- The in-month oracle B is overfit, so the unseen share is a rough upper bound; the unseen part cannot be priced with B at all.
- Constraint identity across renamed or rebuilt IDs is unresolved; bucket membership depends on IDs. Contractual target profit, not cash.
