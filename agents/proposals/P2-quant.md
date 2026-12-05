# P2-quant: Network fair value, split by how persistent each constraint is

# Revision 1 (2026-12-04, answers PI-review-1)

**New title:** *Does the auction over-pay for congestion that sits on short-lived constraints? A price-controlled, network-split test.*

Status in one line: the spec is rewritten as one price-controlled regression per month and class, with one primary statistic (d = b_trans - b_pers). On the six seen probe months d is negative (-0.14) but noisy, and 48 months give only about 50% power at the probe mean, so the most likely honest outcome is "inconclusive". The spec says so up front.

## (a) Point-by-point response to the PI

**G1. What can the network do that a trailing nodal average cannot?**
One sentence: a trailing nodal average gives one number per path, while the network tells us *which constraints produced that number*, so it can separate two paths with the same trailing average, one earned on constraints that bound all year and one earned on constraints that bound only recently.
Agreed and evidenced: the unsplit network fair value is the trailing average. In the price-controlled regression the slope on total network fair value is -0.102 and on the trailing nodal average is -0.103, and R2 is 0.3154 for both (primary_cm.csv, columns b_tot, b_trail, R2_tot, R2_trail). So the only thing the network can add is the split.
No-network benchmark with exactly the same information set: the time split, i.e. the path's trailing nodal average over the last 3 window months vs the older 9 (same window, same hours, no constraint identity). The same-information regression that asks "does the network split matter beyond the time split" is the joint regression (robustness R1).
Plain finding from the probe: the time split explains slightly more cross-sectional variance than the network split (R2 gain over the unsplit model +0.0138 vs +0.0101, primary_cm.csv). The network split is therefore not a better fit; its case rests only on the interpretable test, not on predictive power. Nothing in the probe shows a network advantage yet.

**G2. Control for the auction price.**
Done. Outcome is y = Y/H, regressor p = P/H in every regression. Slope on P is reported every month. Probe: slope of y on p alone 0.776; with the network buckets in the model 0.838 (primary_cm.csv, slope_p_only, c_net). Price alone gives R2 0.309; adding total fair value adds only 0.007. The literature (Opgrand et al. 2022; Birge et al. 2018) already documents price/payoff divergence; we cite it and do not claim it. A bucket result counts only through b terms that are net of the price term.

**G3. One primary hypothesis, frozen.**
One primary statistic (d, below), 48 months. 42 non-probe months are robustness R5. All thresholds are named in the FROZEN SPEC. Robustness variants are listed in advance. I ran no month except the six probe months, so the 42 other months are untouched and the spec is frozen blind to them.

**G4. Accessibility.** One table and one figure, section (d). The regression is one line a desk analyst can read: "realized profit per MWh = price term + one term for each of three groups of constraints."

**P2-specific points.**
1. One regression per month and class, MW-weighted: adopted exactly as the PI wrote it (with the three buckets).
2. Pass rule now tests d, not b_trans alone: adopted. d_m is the average of the Peak and Off-peak d for month m.
3. Benchmarks (a) time split and (b) random-bucket placebo, both controlling for P: adopted. Two changes, with evidence:
   - The plain placebo (random buckets with the same counts as persistent/transient/other) is too wild to be a fair comparison. Random assignment spreads the few heavy constraints across buckets, so the placebo d has a monthly sd of 2.43 against 0.48 for the actual monthly d (primary_cm.csv, placebo_plain_sd; probe_power.log). I keep it as reported, and I gate on a mass-matched placebo: constraints are ranked by window |shadow price| mass and cut into 20 strata, and bucket labels are shuffled only within a stratum so each bucket keeps the same count and a similar mass profile. Its monthly sd is 0.66, and the sd of the 6-month mean is 0.29 against 1.13 for the plain placebo (probe_power.log). Gating on the plain placebo would need d of about -0.66 at 48 months (rev1/probe_power2.log), far above the probe effect. The mass-matched line is about -0.17, which the probe mean (-0.136) does not yet reach; criterion 4 is therefore the binding one.
   - The original benchmark rule ("network |t| exceeds time-split |t|") is replaced. The time-split slope difference d_time = b_recent3 - b_older9 has the opposite sign in the probe (mean +0.153, positive in 4 of 6 months; NW t 2.81 on 6 months), so comparing |t| would be meaningless. The replacement is the series e_m = d_net,m - d_time,m (criterion 5 below), the same information set, a direct "network split vs time split" test.
4. Freeze thresholds: done in the FROZEN SPEC.
5. Power check: done, details in (b). With the probe mean as truth, 48 months give an expected NW t of -1.98 if months are independent and -1.45 if monthly AR(1) is 0.3. The original -2.5 bar would be met only about 30% of the time even if the probe mean were exactly right. I therefore changed the pass threshold on the single primary test from t <= -2.5 to t <= -2.0 (one-sided; the stricter 2.5 was justified by three buckets examined, and the PI's re-scoping leaves one hypothesis). Power at -2.0 is about 49% (rho 0) or 29% (rho 0.3). I do not hide that: the write-up must say "an inconclusive result is the likely one; a negative result rules out only |d| above about 0.25".

**Where I push back:** (i) the plain placebo as a gate (above); (ii) I do not agree that a bigger t bar fixes low power; the honest fix is to state the minimum detectable effect (0.23 to 0.31 at 80% power for t of 2.5) and to report the interval for d, which the spec now requires.

## (b) New probe numbers (probe months only: 2021-06, 2022-03, 2022-10, 2023-06, 2024-06, 2024-10; paths with both nodes in B; BUY awards pooled by class/source/sink; 12 class-months)

Code: work/agents/scratch/p2-quant/rev1/probe_primary.py, probe_power.py, probe_diff.py; logs and CSV in the same folder.

| Finding | Number | Source file |
|---|---|---|
| Price slope, y on p alone (MW-weighted) | 0.776 | rev1/primary_cm.csv (slope_p_only), probe_primary.log |
| Price slope with the three buckets in the model | 0.838 | same (c_net) |
| R2: price only / + total fair value / + 3 network buckets / + time split / + joint | 0.309 / 0.315 / 0.326 / 0.329 / 0.343 | rev1/probe_power.log |
| Slope on total network fair value given price vs on trailing nodal average given price | -0.102 vs -0.103 (identical R2 0.3154) | primary_cm.csv (b_tot, b_trail) |
| b_persistent / b_transient / b_other (given price; mean over 12 class-months) | -0.042 / -0.178 / -0.130 | primary_cm.csv |
| Primary d = b_trans - b_pers, monthly series mean (n = 6) | -0.136, monthly sd 0.478, negative in 4 of 6; NW(3) t -0.80, plain t -0.70 | rev1/probe_power.log |
| d by month | -0.35, -0.66, -0.55, +0.61, +0.16, -0.03 | probe_power.log |
| d by class | Off-peak -0.269, Peak -0.003 | probe_power.log |
| Time-split benchmark d_time = b_last3 - b_older9 | +0.153 (opposite sign), sd 0.251, positive in 4 of 6 | probe_power.log |
| Difference series d_net - d_time | mean -0.289, sd 0.456 | rev1/probe_diff.log |
| Joint regression d_joint (buckets plus recency term) | -0.207, sd 0.870 (very noisy) | probe_power.log |
| P3 rare-costly variant d = b_rare - b_chronic | -0.173, sd 0.408, NW t -1.56 | probe_power.log |
| Equal-weight / winsorized (1%,99%) d | -0.226 (mean of 6 months) / -0.126 | primary_cm.csv (d_eqw, d_wins) |
| Threshold variants: active hours 5 / 20; persistent >=6 / >=10; transient <=2 / <=4 | -0.135 / -0.123; -0.073 / +0.067; -0.101 / -0.061 | primary_cm.csv (d_thr5 ... d_lo4) |
| Placebo, plain random buckets: sd of one monthly d; sd of 6-month mean | 2.43; 1.13; observed mean -0.136 gives one-sided p = 0.44 | probe_power.log |
| Placebo, mass-matched: sd of monthly d; sd of 6-month mean | 0.66; 0.29; one-sided p = 0.27; 5%/95% band of monthly d: -1.12 / +1.17 | probe_power.log, probe_diff.log |
| Bucket sizes per window (persistent / transient / other) | 40.5 / 284 / 1,764 | primary_cm.csv |
| Power, d: probe mean -0.136 as truth, 48 months, expected t | -1.98 (rho 0), -1.45 (rho 0.3), -1.14 (rho 0.5) | probe_power.log |
| Power, d: chance of t <= -2.5 / <= -2.0 given probe mean is truth | rho 0: 30% / 49%; rho 0.3: 15% / 29% | rev1/probe_power2.log |
| Placebo 5% line for the 48-month mean (scaled from 6 months) | plain -0.66; mass-matched -0.17 (probe mean is -0.136, so criterion 4 is demanding) | rev1/probe_power2.log |
| Minimum detectable d (80% power, |t| >= 2.5) | 0.23 (rho 0), 0.31 (rho 0.3), 0.40 (rho 0.5) | probe_power.log |
| Power, difference series d_net - d_time: expected t at 48 months | -4.39 (rho 0), -3.22 (rho 0.3) | probe_diff.log |

Reading the probe plainly: after controlling for price, the direction supports the hypothesis (d < 0) but it is weak, flips sign in 2 of 6 months, and is not distinguishable from the mass-matched placebo. The time split has the opposite sign, so "recent congestion is over-extrapolated" is not what the time split shows. The probe cannot confirm the story and the 48-month test may not either. Everything is reconstruction-free (all inputs predate the auction); the outcome is the contractual target profit, not cash.

## (c) FROZEN SPEC (implement exactly; no further decisions)

**Question.** After controlling for the auction price, do paths whose trailing congestion comes from short-lived (transient) constraints earn less per MWh than paths whose trailing congestion comes from persistent constraints?

**Sample.** Delivery months 2021-01 through 2024-12 (48), all via agents/data_access.py. Never 2025. 2020 months are used only as window history. The six probe months (2021-06, 2022-03, 2022-10, 2023-06, 2024-06, 2024-10) are included in the primary test; the 42 others are robustness R5.

**Inputs per delivery month m.**
1. Awards: `load_awards(m)`, rows with Type == 'BUY'. Keep rows whose Source and Sink are both in `window_exposures(m)['nodes']`. Collapse to one row per (Class, Source, Sink): MW = sum of MW; P = sum(ClearingPrice*MW)/MW; Y = sum(target_per_mw*MW)/MW; H = hours. Drop MW <= 0. Then p = P/H, y = Y/H (both $/MWh).
2. B, ids, nodes = `window_exposures(m)` (lambda 1e4, window m-13..m-2 clipped at 2020-01, so 11 months for 2021-01 and 12 months after). Exposure e_ik = B[k, sink] - B[k, source].
3. For each window month and class (Peak by `peak_mask`, Off-peak = the rest; fixed EST): aligned constraint prices (`data_access.align`), hours H_c, and hub-relative nodal MCC (node minus INDIANA.HUB) over the same hours.

**Constraint prices and buckets (frozen).**
- mubar_k(class) = sum of mu over the class hours of the whole window / number of class hours in the window (missing = 0, as stored).
- A constraint is ACTIVE in a window month if it has at least 10 hours with mu != 0 in that month (all hours).
- nact_k = number of active window months. recent_k = active in at least one of the last 3 window months (m-4, m-3, m-2).
- Persistent: nact >= 8. Transient: recent and nact <= 3 and not persistent. Other: everything else.
- Fair-value pieces: f_i,g = sum over k in g of e_ik * mubar_k(class of i), for g in {pers, trans, other}.

**Regression (one per month m and class c; weights = MW; WLS; intercept included).**

    y_i = a + c * p_i + b_pers * f_i,pers + b_trans * f_i,trans + b_other * f_i,other + error

In words: realized profit-target per MWh = intercept + (price term) + (credit for exposure through persistent constraints) + (credit for transient) + (credit for other).

**Primary statistic.** d_m,c = b_trans - b_pers. d_m = average of d_m,Peak and d_m,Off-peak (equal weight). Primary statistic = Fama-MacBeth mean of d_m over the 48 months, with Newey-West t (Bartlett kernel, 3 lags, t = mean / sqrt(long-run variance / 48)). Hypothesis (one-sided, stated ex ante): d < 0. Also report the 95% interval of the mean (mean +/- 1.96 se).

**Benchmark (a) time split (no network, same information).** For each month and class compute the trailing nodal hub-relative average over the last 3 window months, A3, and over the older window months (9; 8 for 2021-01), A9. Path trailing pieces t3_i = A3[sink] - A3[source], t9_i similarly. Regression y = a + c p + b_t3 t3 + b_t9 t9, d_time = b_t3 - b_t9; same monthly averaging, FM mean, NW t.

**Benchmark (b) placebo.** For each month and class, 200 random relabelings of constraint IDs into three groups (named pers/trans/other) with the same group sizes as the real buckets. Two variants: PLAIN (uniform shuffle over all IDs in B) and MASS-MATCHED (rank IDs by window sum of |mu| over all hours; 20 equal-count strata; shuffle only within stratum, keeping each stratum's real bucket counts). For each draw r and month, the same label vector is used for both classes; re-estimate the regression, take d_m^r (class average), then the series mean d^r over the 48 months. Use numpy default_rng(20261204), drawing in the order: for month in chronological order, for draw 0..199: PLAIN then MASS-MATCHED labels (one label vector used for both classes in that month and draw). The 200 series means give the placebo distribution (and the placebo NW t if wanted). Both controlling for P through the regression above.

**Pass/fail (all of 1 to 4 for PASS; 5 additionally for the claim "the network adds beyond the trailing average").**
1. Mean d < 0 with NW t <= -2.0.
2. d_m < 0 in at least 29 of 48 months (60%).
3. Same sign (d < 0) and NW t <= -1.0 in each half (2021-2022 and 2023-2024; 24 months each).
4. Observed mean d is at or below the 5th percentile of the MASS-MATCHED placebo series means (one-sided, 5%). The PLAIN placebo is reported but not gated.
5. (network-specific criterion) The series e_m = d_m - d_time,m has mean < 0 with NW t <= -2.0.
Outcomes: PASS (1-4) and criterion 5 met: "network split adds information beyond the trailing average". PASS without 5: "persistence split shows a premium but the time split explains as much". Fail on any of 1-4: "no evidence the auction misprices transient congestion beyond price dispersion; the network adds nothing beyond trailing averages" (reported plainly). If the 95% interval of d contains 0 and its lower end is below -0.25, the label is INCONCLUSIVE rather than FAIL. This is the likely outcome.

**Reported always (also with every output table).** Slope c on price (FM mean, NW t, and share of months below 1); mean MW-weighted profit G; mean b_pers, b_trans, b_other and their NW t; R2 of price-only, + total fair value, + network buckets, + time split, + joint; number of paths, MW and constraint counts per month; paths dropped for nodes not in B (count and MW share).

**Outputs.** `result.json` (primary statistic, pass flags, placebo percentiles); `monthly.csv` (month, class, n, MW, c, a, b_pers, b_trans, b_other, d, d_time, d_joint, R2s, bucket sizes); `placebo_series.csv` (draw, variant, series mean d, NW t); `headline_table.csv`; `headline_figure.png`; `notes.md` with the plain-language verdict; `spec.md` copied from this block before running.

**Robustness list (secondary, all declared now; none can change the verdict).**
- R1 Joint regression: add the recency term (t3 - trailing full-window nodal average) to the primary regression; report d_joint = b_trans - b_pers, NW t.
- R2 Bucket thresholds: active-hours 5 or 20; persistent >= 6 or >= 10; transient nact <= 2 or <= 4.
- R3 Equal weights instead of MW.
- R4 Winsorize y at the 1st and 99th percentile within each month and class.
- R5 Non-probe 42 months only (all of criteria 1-5 recomputed; halves become 2021-22 and 2023-24 minus probe months).
- R6 Peak and Off-peak separately.
- R7 P3's chronic / rare-costly / other buckets (chronic = top 20 window IDs by sum |mu|; rare-costly = not chronic, at least 20 binding hours, at most 3% of window hours binding, mean |mu| when binding >= the median across IDs with at least 20 binding hours; d = b_rare - b_chronic).
- R8 Same-calendar-month-last-year prices in place of the window mean (seasonal mubar) for the fair-value pieces.
- R9 Large paths only: drop paths below the 25th percentile of MW within month and class.
- R10 By region: repeat for paths whose sink node prefix (text before the first '.') is in the 5 largest MW prefixes.

**Cautions the implementer must keep.** Use contractual target profit and call it so. Fair value is formed with prices before the delivery month (window ends m-2): it is an ex-ante construct, but it is not a trading strategy and no fees or cash are modeled. Constraint identity across renamed IDs is unresolved; bucket membership is by ID.

## (d) Headline table and figure

**Table (one, for FTR desk readers): "What each kind of recent congestion is worth, beyond the auction price."**
Rows (public wording): Persistent constraints (bound in 8+ of last 12 months); Transient constraints (new, bound in 3 or fewer months); All other constraints; no-network comparison: congestion from last 3 months; congestion from older 9 months; price slope. Columns: extra realized profit per MWh per $1/MWh of trailing congestion from that source, given the auction price (FM mean over 48 months); NW t; share of months negative. Bottom line: the gap d (transient minus persistent), its 95% interval, placebo 5% line, and pass flags 1 to 5. Illustration from the 6 probe months only (not evidence): persistent -0.04, transient -0.18, other -0.13, gap -0.14.

**Figure (one): "Transient minus persistent, month by month."** Bars: monthly d_m for the 48 delivery months (Peak/Off-peak average), with a grey band for the 5th-95th percentile of the mass-matched placebo for a single month, a horizontal line at the 48-month mean with its 95% interval, and a second thin line for the time-split benchmark d_time. Annotated with the NW t and the number of negative months. An analyst reads it as: "is the bar usually below zero, and by more than random labels would give?"

**Time estimate:** about 3.5 agent-hours (probe_primary.py already runs the whole pipeline at about 2 seconds per month; remaining work is 48-month runs, half splits, robustness R1 to R10, table, figure, write-up).

## What the network adds beyond a trailing average (honest statement)
The network does not forecast better than a trailing nodal average; total fair value and trailing average are the same number (correlation 0.9995, same R2). Its added value is attribution: it separates a path's trailing congestion into the part carried by long-lived constraints and the part carried by short-lived or one-off constraints, and it is the only way to say which constraints a mispricing, if any, sits on. If criterion 5 fails, the correct summary is that the time split does the same job.

## Remaining risks
- Power: about 49% at the probe mean (rho 0), lower if monthly d is serially correlated. INCONCLUSIVE is the likeliest result.
- The primary direction was chosen after seeing six months; R5 repeats on the 42 untouched months, but windows overlap.
- Placebo, bucket thresholds and constraint-ID identity (renamed IDs) are open; R2 and R7 address thresholds, not identity.
- Criterion 5 used probe information to choose the form of the comparison (d_time has opposite sign); it is declared now, before any other month is run.
- Cross-sectional overlap among paths (same node in many paths) makes the within-month SE unreliable; the test uses the monthly series only.

---
# History (original proposal, unchanged; original title: "P2-quant: Network fair value, split by how persistent each constraint is")

## Three-sentence summary
Each path's "network fair value" is its exposure to every constraint times that constraint's recent average shadow price; summed up it says what the path would have earned had last year's congestion repeated. The probe shows this fair value is, by construction, the same number as the path's trailing average congestion (correlation 0.999+), so the network adds nothing as a single forecast number. Its value is in the decomposition: we test whether the auction over-pays for congestion carried by short-lived constraints versus long-lived ones, which only a constraint-level view can separate.

## The model
Plain words: for month m, take the 12-month window, average each constraint's DA shadow price (peak and off-peak hours separately), and multiply by the path's exposure e_ik = B[k,sink] - B[k,source]. Group constraints into three buckets by how many window months they were active (at least 10 binding hours): persistent (active in 8 or more of 12), transient (active in the last 3 months and at most 3 of 12 overall), other. Each month, regress realized profit on the three bucket contributions across paths, weighting by awarded MW; average the monthly slopes with Newey-West (3 lags) t-stats.

    f_i = sum_k e_ik * mubar_k = f_i(persist) + f_i(transient) + f_i(other)
    G_i = a + b1*f_i(persist) + b2*f_i(transient) + b3*f_i(other) + noise     (one regression per month)

A desk analyst can rebuild this in a spreadsheet from B, a constraint-by-month activity table and the window mean prices.

## Where the network enters
Directly: the exposures e_ik and the constraint buckets. The test is impossible without constraint identity. The bucket contributions are also three simple "network factors": loadings are the f_i pieces, and factor returns are the realized average price of each bucket's constraints.

## Pre-registered test (fixed now)
- Hypothesis: the auction extrapolates recent, short-lived congestion too far, so paths whose fair value comes from transient constraints earn less per MWh than their price implies (b2 < 0, and b2 below b1).
- Metric: Fama-MacBeth mean of monthly b2, Newey-West t, over the 48 delivery months 2021-01 to 2024-12 (no 2025).
- Benchmark (no network): same regression with the fair value split by time instead (path congestion from the last 3 window months vs the older 9), using trailing nodal prices only.
- Pass, all required: (1) mean b2 < 0 with NW t <= -2.5 (stricter than 2 because three buckets are examined); (2) b2 < 0 in at least 60% of months; (3) same sign and t <= -1.5 in each half (2021-22, 2023-24); (4) network-split |t| exceeds the time-split benchmark's |t|. Fail on (4) means "the network adds nothing beyond trailing path averages"; we report that plainly.
- Reported regardless: slope of realized payoff on auction price (is price too dispersed?), and the mean market-wide profit.

## Probe results (6 months: 2021-06, 2022-03, 2022-10, 2023-06, 2024-06, 2024-10; paths with both nodes in B, BUY awards pooled by class/source/sink)
- Fair value is the trailing path average: corr(f, trailing mean path congestion) = 1.000 / 0.999 in all months. Source: work/agents/scratch/p2-quant/probe_fairvalue.csv. So idea (a) as stated cannot add information.
- f tracks the auction price: mean corr(f, P/H) = 0.78 (0.72-0.84); corr(f, realized Y/H) = 0.41 (0.20-0.58); corr(P/H, Y/H) = 0.57. Same file.
- (f - P) does not predict profit G: mean corr -0.006 (range -0.16 to +0.23). Same file.
- Same-month-last-year prices as an alternative mubar do no better: corr(f_seasonal - P, G) = -0.017; given P, the slope of Y on f is -0.09. Source: probe_variants.csv.
- Price is too dispersed: MW-weighted slope of Y/H on P/H averages 0.78 (0.39-1.18); mean MW-weighted G = $0.038/MWh. Same file.
- Bucket regression (probe_buckets.csv): about 40 persistent, 284 transient, 1,764 other constraints per window. Mean slopes: persistent -0.15, transient -0.39, other -0.23. Transient slope negative in 4 of 6 months (-1.03 to +0.28). Suggestive only; six months cannot support a t-test.
- All logs: work/agents/scratch/p2-quant/*.log; code: probe_fairvalue.py, probe_variants.py, probe_buckets.py there.

## Effort estimate
About 5 agent-hours: build all 48 windows and buckets (1.5), monthly regressions and NW (1), time-split benchmark (1), robustness (equal weights, other thresholds, region cuts by node prefix; 1), write-up and spreadsheet recipe (0.5).

## Risks
- Fair value equals trailing path averages, so the story must be "decomposition", not "network forecast". Said plainly in the write-up.
- Bucket thresholds are arbitrary; vary them as robustness, but the pass test uses the fixed ones above.
- Overlapping, correlated paths mean cross-sectional standard errors are unreliable; we rely on the time series of monthly slopes (48 points, serial correlation handled by Newey-West).
- The contractual target profit is not cash profit; only about 2,100 constraints in a window and renamed or new constraints are invisible to B.
- Mean market profit is small and positive; a negative-slope result might just restate that high-priced paths lose money. Benchmark (4) guards against this partly.
