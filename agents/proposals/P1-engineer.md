# P1-engineer (Revision 1): Branch-family shift factors, closing the unseen-constraint gap

## Revision 1 (2026-12-04), responds to PI-review-1

**One-paragraph result.** A MISO constraint is a monitored branch under a contingency. About 25% of a month's shadow-price mass sits on constraint IDs the 12-month window never saw. 41% of that unseen mass (10 points of the 25) sits on a monitored branch that the window did see, so a branch-family fallback can price it, and the unseen share falls from 25.1% to 15.0% of mass (it falls in all 48 months). The physical premise holds: IDs on the same branch have ridge shift-factor vectors with median cosine similarity 0.85, against 0.02 for IDs on different branches. But the accuracy gain is small. Reconstruction R2 of monthly path payoffs rises from 0.567 to 0.581 (+0.014, Newey-West t = 0.91, better in 79% of months). So the honest summary is: the family fallback is a valid and useful piece of bookkeeping that halves the blind spot, not a step change in explanatory power. The remaining 15% is new branches (new equipment or topology), which no shift-factor transfer can fix.

### (a) Point-by-point response to the PI

| PI point | Response | Agree? |
|---|---|---|
| Remove "compression is lossy" (0.74 to 0.41) | Removed. It tested a rank-one L x F approximation, not the exact split. Nothing in this revision depends on it. | Yes |
| Drop the 12-slope area regression | Dropped. The expanding-window area-slope forecast test is withdrawn. | Yes |
| Keep owner-area table as exact descriptive split | Kept. Table below: share of shadow-price mass by owner area, with the unseen share and the part a branch family can cover (`owner_area_summary.csv`, `owner_area_month.csv`). It is an accounting split of |mu| mass, not a pricing result. | Yes |
| Probe (i): share of unseen-ID mass on a seen monitored branch | Done, 48 months. Key A (Branch field, else the monitored part of the constraint name before " FLO ", " BASE" stripped): 41.2% of unseen mass (range 16 to 77%) has a seen family, which is 10.1% of total mass. Requiring the family to have at least 24 binding hours in the window: 29.1% of unseen mass. Key B (constraint-name prefix only) is worse, 20.0%, because names are written in either direction (A-B vs B-A) and abbreviated differently; I rejected it. Non-probe 42 months: 40.6%. | Yes |
| Probe (ii): branch-family ridge, does reconstruction improve and does the unseen share fall? | Unseen share falls from 25.1% to 15.0% of mass (ratio 0.59, lower in 48 of 48 months). Path-payoff reconstruction improves slightly at the pre-declared lambda = 1e4: hybrid (ID-level B where the ID was seen, family B for unseen IDs on a seen branch) R2 0.581 vs 0.567, t = 0.91. Family-only B: 0.575 (t = 0.37). With the auction price as a control the gain is +0.015 (t = 2.09). Hourly nodal MSE falls 47.5% below the window-mean benchmark for hybrid vs 45.7% for ID-level, but the hybrid is better than ID-level in only 27% of months (a few months with large gains, most with small losses). | Yes, with the caveat that the gain is modest |
| G1: what can the network do that a trailing average cannot? | See the sentence below. I also added two no-network benchmarks. | Yes |
| G2: control for auction price, report slope on P | Added as a secondary statistic. MW-weighted month-by-month OLS of Y/H on P/H alone: slope 0.96, R2 0.363 (the PI's 0.78 is probably a different weighting or sample; I did not reconcile it). Adding the network reconstruction cuts the slope on P to 0.37 and lifts R2 to 0.645 (coefficient on the reconstruction 0.80). The primary stat for this spec is a reconstruction R2 comparison, not a pricing test, so I keep the raw R2 as primary and report the P-controlled version next to it. | Partly: primary stays raw R2 because this is reconstruction, not pricing |
| G3: one primary hypothesis, 48 months and 42 non-probe, thresholds named | Frozen below. Single primary: monthly gain in R2 of hybrid over ID-level B, lambda = 1e4. Honest disclosure: this probe already ran the primary on all 48 months, so the numbers below are the result, not a prediction. At the declared primary, the t-statistic threshold would fail. I did not change the primary after seeing the output. | Yes |
| G4: one table and one figure | Below. | Yes |

**Sentence for G1.** Given which constraints bound in a month (or which a desk expects to bind, including a new contingency on a known branch), the network converts those prices into path payoffs, which a trailing nodal average cannot: reconstruction R2 is 0.58 with the network against 0.12 for the best no-network benchmark that sees the same month's congestion level. Ex ante, with only trailing information, the network adds nothing over the trailing average (the PI's identity point), and this spec does not claim it does.

**Pushback with evidence (limited).**
1. The PI calls the unseen mass "the largest physical blind spot" and expects a family transfer to fix it. The data say the transfer covers 4 in 10 dollars of unseen mass, and the net accuracy gain is about 1.4 R2 points. The rest of the blind spot is new branches (15% of mass), and families cannot reach them.
2. The matched-lambda check matters. At lambda = 1e5, hybrid beats ID-level by +0.031 (t = 4.45), which looks like a win, but ID-level B itself is worse at 1e5 (0.537 vs 0.567 at 1e4). The extra gain comes from family aggregation acting as shrinkage when ID-level B is over-shrunk, not from beating the best ID-level model. I do not use 1e5 as the headline, and a reader should not take the t = 4.45 as the result. Best-vs-best (hybrid at 1e4, 0.581 vs ID at 1e4, 0.567) is the fair comparison.
3. Lambda is tied to the config value (1e4). I did not tune it per model.

### (b) New probe numbers (all delivery months 2021-01 to 2024-12; no 2025 data read)

Code: `work/agents/scratch/p1-engineer/rev1/probe_family.py` (log `probe_family.log`), `summarize.py` (log `summarize.log`), `owner_table.py` (log `owner_table.log`), headline numbers in `headline_numbers.log`. Run with `OMP_NUM_THREADS=4 .venv/bin/python`. ID-level B was re-solved inside the probe and checked equal to `da.window_exposures` at lambda = 1e4 (assert in the script).

| Quantity | Value | Source |
|---|---|---|
| Unseen-ID share of monthly |mu| mass (48 mo) | 25.1% (range 11.3 to 42.5) | `unseen_share.csv` (col `unseen_share`) |
| Of unseen mass: monitored branch seen in window (Key A) | 41.2% (16.2 to 77.1); 10.1% of all mass | `unseen_share.csv` (`A_famseen_of_unseen`, `A_famseen_of_unseen_overall`) |
| Same, family needs at least 24 binding hours | 29.1% of unseen mass | `unseen_share.csv` (`A_famseen24_of_unseen`) |
| Key B (name prefix only) | 20.0% of unseen mass | `unseen_share.csv` (`B_famseen_of_unseen`) |
| Unseen share after family fallback | 15.0% of mass (4.0 to 32.5); lower than before in 48 of 48 months, mean ratio 0.59 | `unseen_share.csv` (`A_unseen_after_family`), `headline_numbers.log` |
| Non-probe 42 months, family-seen share of unseen | 40.6% | `summarize.log` |
| Unseen mass with Branch field missing (base-case or interface IDs) | 3.1% of unseen mass | `unseen_share.csv` |
| Shift-factor similarity of IDs on the same branch (top 300 IDs by window mass, cosine of ridge B rows) | median 0.85 (mean 0.73); 94.5% of pairs positive, 86.7% above 0.5. Different-branch pairs: median 0.02, 3.5% above 0.5. About 71 same-branch pairs per month. | `cosine.csv`, `summarize.log` |
| Seen IDs per family | 1.5 on average; 27% of families have more than one ID | `ids_per_family.csv` |
| Reconstruction R2, path payoff Y/H, MW-weighted, lambda = 1e4, ~32,600 paths per month | trailing path average -0.02; trailing average scaled by realized congestion level 0.12; ID-level B 0.567; family-only B 0.575; hybrid 0.581 | `recon_lam10000.csv`, `headline_numbers.log` |
| Hybrid minus ID-level R2 | +0.0144, NW(3) t = 0.91, hybrid better in 79% of months; non-probe 42 months +0.0102 (t = 0.56, 79%); 2021-22 -0.0035, 2023-24 +0.0323; Peak +0.0098, Off-peak +0.0203 | `summarize.log` |
| Family-only minus ID-level | +0.0076, t = 0.37, wins 58% | `summarize.log` |
| ID-level minus scaled no-network benchmark | +0.436, t = 13.2, wins 98% (the scale of the network's contribution) | `summarize.log` |
| Hybrid minus ID-level, P-controlled R2 | +0.0150, t = 2.09, wins 79% | `summarize.log` |
| Price alone: slope on P, R2 | 0.964, 0.363. Price plus trailing average: R2 0.371. Price plus ID-level reconstruction: 0.630 (P slope 0.41). Price plus hybrid: 0.645 (P slope 0.37, reconstruction coefficient 0.80) | `recon_lam10000.csv`, `summarize.log` |
| What the family part adds | Its path signal has a standard deviation of 22% of Y's; its correlation with the ID-level residual is 0.26; regressing that residual on it gives a coefficient of 0.89 (1.0 would be a perfectly scaled correction) | `recon_lam10000.csv`, `summarize.log` |
| Hourly nodal MSE reduction vs window-mean benchmark | ID-level 45.7%, family-only 41.9%, hybrid 47.5%; hybrid beats ID-level in only 27% of months | `headline_numbers.log`, `summarize.log` |
| Lambda robustness (matched, same lambda for ID-level, family and hybrid) | R2 ID/family/hybrid: lambda 1e3: 0.552 / 0.486 / 0.503; 1e4: 0.567 / 0.575 / 0.581; 1e5: 0.537 / 0.582 / 0.568. Best ID-level is at 1e4. | `summarize.log` |

Owner-area table (descriptive, exact split of |mu| mass; mean of 48 months). Source `owner_area_summary.csv`:

| Owner (from Branch tag) | Share of mass | Unseen share of mass | Of unseen: seen-branch (fallback covers) |
|---|---|---|---|
| (no tag, "UNK") | 19.5% | 4.7% | 31.7% |
| WAUE | 11.0% | 1.6% | 30.7% |
| OTP | 7.3% | 1.3% | 48.7% |
| ALTW | 6.5% | 1.2% | 56.9% |
| MPS | 4.7% | 0.8% | 53.8% |
| AMIL | 4.4% | 0.9% | 60.5% |
| CIN | 4.0% | 0.6% | 26.1% |
| NSP | 4.0% | 1.1% | 40.0% |
| AMMO | 3.4% | 0.9% | 40.1% |
| MEC | 3.1% | 0.8% | 33.9% |

Owner shares move by year (MPS 12.0% of mass in 2021 vs 2.2% in 2024; WAUE 6.9% in 2021 vs 14.3% in 2024; `owner_area_summary.csv` and the log).

**Plain readings.** (1) Branch-family transfer is physically sound (high shift-factor similarity, sign convention consistent for 94.5% of pairs). (2) It reduces the blind spot by 40%, in every month. (3) It improves reconstruction by a small amount that is not statistically distinguishable from zero in the raw R2 and is significant once price is controlled (t = 2.09), and it is not robust across lambda. (4) Nothing here is a forecast.

### (c) FROZEN SPEC

**Name.** Branch-family fallback for unseen constraints (reconstruction and coverage; not a forecast, not a pricing test).

**Inputs (via `agents/data_access.py` only; delivery months 2021-01 to 2024-12, 48 months; never 2025).**
- `load_month(m)` for m and its window `window(m)` (months m-13 to m-2): hourly MCC, sparse signed shadow prices mu, constraint IDs (cast to string).
- `load_awards(m)`: rows with `Type == 'BUY'`, `Source` and `Sink` in the window node set. Aggregate by (Class, Source, Sink): MW = sum of MW; Y/H = MW-weighted mean of `target_per_mw / hours`; P/H = MW-weighted mean of `ClearingPrice / hours`.
- `constraint_names()`: columns `Branch`, `Constraint Name`.
- `window_exposures(m)` is only used to check the ID-level B (lambda = 1e4) against your own solve.
- Peak hours: `peak_mask` (HE7-HE22 EST weekdays excluding MISO holidays). Off-peak is the complement.

**Definitions.**
- Family key (Key A): if `Branch` is non-empty use `'B:' + Branch.strip()`; else `'N:' + ConstraintName.split(' FLO ')[0]` with a trailing " BASE" removed and stripped. An ID with no name record is its own family `'ID:' + id`.
- Seen ID: |mu| is non-zero for at least one hour in the window. Seen family: at least one seen ID in the family.
- Node set: nodes priced in every window hour (as in `window_exposures`); prices are hub-relative to INDIANA.HUB.
- ID-level B: ridge, lambda = 1e4, X = window hours x window IDs, y = hub-relative nodal MCC (same as `window_exposures`).
- Family-level B: same ridge, lambda = 1e4, but X is multiplied by the ID-to-family indicator so each column is the hourly sum of mu over the IDs in one family.

**Models (all give a predicted hub-relative nodal price vector per class, then Yhat_i/H = pred[sink] - pred[source]).** For class c, use the delivery month's class-mean mu per hour.
1. `trail`: window class-mean hub-relative nodal price (no network, ex ante).
2. `trail_scaled`: trail x (delivery-month mean over class hours of sum_k |mu|) / (window mean over class hours of the same quantity). No network; carries the same month's congestion level.
3. `id`: ID-level B applied to the month's mu for seen IDs; unseen IDs are dropped.
4. `fam`: family B applied to the month's family-summed mu (all IDs whose family is in the window).
5. `hyb` (the model): `id` for seen IDs, plus family B applied to the family-summed mu of unseen IDs whose family is seen. IDs on never-seen families are dropped.

**Equations.**
- Reconstruction (no refit): Yhat_i/H = (m_c @ B)[sink] - (m_c @ B)[source], where m_c is the delivery-month class-mean mu vector mapped to the model's columns.
- Primary quantity, one number per month: R2_model = 1 - sum_i w_i (Y_i/H - Yhat_i/H)^2 / sum_i w_i (Y_i/H - Ybar_w)^2, with weights w_i = awarded MW, both classes pooled.
- Secondary (price control), per month, MW-weighted OLS: `Y_i/H = a + c * P_i/H + b * Yhat_i/H + e_i`. Report c, b and R2 of this regression, and R2 of `Y/H = a + c*P/H` alone.

**Outputs.** One row per month with: unseen share of mass before and after the family fallback (Key A, and the 24-hour variant), R2 for the five models, the secondary regression for each, hourly nodal MSE vs the window-mean benchmark, same-branch vs different-branch cosine summary (top 300 IDs by window mass), the owner-area table. CSVs, plus a log.

**Primary statistic.** d_m = R2_hyb - R2_id (lambda = 1e4 for both), m = 2021-01 to 2024-12. Report its mean, Newey-West (3 lags) t-statistic, share of months with d > 0, on all 48 months and on the 42 non-probe months (drop 2021-06, 2022-03, 2022-10, 2023-06, 2024-06, 2024-10).

**Pass rule (all required).**
1. Accuracy: mean d > 0, NW t >= 2.0, d > 0 in at least 60% of months; same three conditions hold on the 42 non-probe months with t >= 2.0.
2. Stability: mean d >= 0 in both 2021-22 and 2023-24.
3. Coverage (accounting): the unseen share of mass with the fallback is at most 0.67 times the unseen share without it in at least 90% of months.
4. Validity: median cosine of same-branch ID pairs >= 0.5 and at least 10 times the median for different-branch pairs, in the pooled 48 months.
5. Beyond price: the P-controlled R2 difference (hyb minus id) has mean > 0 and NW t >= 2.0.

Probe result under this rule (already run, so this is a result, not a prediction): 3, 4 and 5 pass (ratio 0.59, in 48 of 48 months; median cosine 0.85 vs 0.02; t = 2.09). 1 fails on the t-statistic (0.91 on 48 months, 0.56 on 42 months; wins 79%, passes). 2 fails (2021-22 is -0.0035). Overall: FAIL on accuracy, PASS on coverage and validity. A fail on 1 is reported as "the family fallback is correct bookkeeping and gives no reliably measurable accuracy gain at this window length".

**Benchmarks.** `trail` and `trail_scaled` (no network, same information), `id` (network without the fallback). Reported next to the primary: R2 of each, and the P-only regression.

**Robustness (all secondary, pre-listed).** (a) Matched lambda in {1e3, 1e5} for ID-level, family-only and hybrid. (b) Key B (name prefix only). (c) Family seen requires at least 24 binding window hours. (d) Family-only model (`fam`). (e) Peak and off-peak separately. (f) 2021-22 vs 2023-24. (g) Hourly nodal MSE. (h) Drop paths in the largest 1% of |Y/H|. Nothing else is added without a new note in the experiment `spec.md`.

**Do not claim.** That the fallback forecasts anything; that R2 here is a pricing result; that an owner area is a corridor.

**Implementation time.** About 4 agent-hours. The probe scripts above already contain a working version; most time is for cleaning, the experiment folder, the 42-month and sub-period tables, and the figure. (The project `.venv` has no matplotlib; the implementer should ask before installing it, or plot elsewhere from the CSVs.)

### (d) Headline table and figure for an industry audience

**Table (reconstruction given the month's binding constraints; MW-weighted, 48 months, about 32,600 paths per month).**

| Model | What it knows | Share of congestion mass it can price | R2 vs realized path payoff | R2 after controlling for auction price |
|---|---|---|---|---|
| Auction price only | price | n/a | 0.36 | 0.36 |
| Trailing nodal average, scaled by this month's congestion level | no network | n/a | 0.12 | 0.37 |
| Network, constraint-ID shift factors | the network | 74.9% | 0.57 | 0.63 |
| Network plus branch-family fallback | the network, unseen IDs mapped to their branch | 85.0% | 0.58 | 0.65 |

Caption: "Reconstruction, not forecast: uses the month's realized shadow prices." Sources: `recon_lam10000.csv`, `unseen_share.csv`, `headline_numbers.log`.

**Figure (two panels).** Left: for each of the 48 months, a stacked bar of the month's shadow-price mass in three colours: binding IDs the window saw (mean 74.9%); new IDs whose monitored branch the window saw (10.1%, the part the fallback recovers); new IDs on unseen branches (15.0%). Title: "Which binding constraints can the model price?" Right: three bars of R2 (trailing average scaled 0.12; network 0.57; network + fallback 0.58). Data: `unseen_share.csv` (columns `unseen_share`, `A_famseen_of_unseen_overall`, `A_unseen_after_family`) and `recon_lam10000.csv`. I did not render the figure (no plotting library in the venv).

### Remaining risks
- The primary accuracy test fails at the declared lambda; the finding is mostly negative on accuracy and positive on coverage and validity.
- The family key depends on text fields; Key A works, Key B fails, and an operator renaming a branch would break the link. 15.8% of IDs have no Branch field.
- Summing mu across IDs on one branch assumes a common sign convention; 94.5% of same-branch pairs have positive B-row cosine, but the other 5.5% have not been investigated.
- `constraint_names()` uses names from the whole 2020-2024 record, so an ID's label can come from a later month than the delivery month. This is metadata, not price information, but it is not strictly point-in-time.
- The R2 gain is concentrated where the ID-level B is weak (e.g. 2024-12: ID 0.216, hybrid 0.430, family-only 0.619, from `probe_family.log`); a few months drive the mean.
- Contractual target profit, not cash. No forecast value is established.

---

# History: original proposal (pre-review)

# P1-engineer: Congestion-area fair value (the network split by corridor owner)

## Three-sentence summary
Congestion in MISO is concentrated in a few hundred active constraints per month, and their identities churn, but the owner areas they sit in (WAUE, OTP, ALTW, NSP, MEC, ...) are much steadier. For each path we split its pre-auction "network fair value" (exposure to each constraint times that constraint's trailing average shadow price) into a handful of owner-area pieces and ask whether the auction mis-prices some areas more than others. The probe shows that squeezing constraints into area factors with a single loading loses about 40% of the reconstruction correlation, so the areas are used as an exact accounting split of fair value rather than as a compressed factor model.

## The model
Plain words: label every constraint by the owner area written in its branch name, for example "(LN/WAUE/WAUE)" gives WAUE; if the name has no such tag, use the node-prefix region of the nodes with the largest |B| for that constraint. Fix 12 areas using 2020 shadow-price mass only; everything else is OTHER. For delivery month m, path i's contribution from area a is the sum, over constraints k in a, of its exposure e_ik = B[k,sink] - B[k,source] (from the ridge B for m) times the constraint's window-mean shadow price mubar_k (class-specific hours). Each month regress realized profit per MWh on the area contributions across paths (weighted by awarded MW).

    f_ia = sum_{k in a} e_ik * mubar_k ,   f_i = sum_a f_ia   (spreadsheet: SUMIF by area over B x prices)
    G_i = c + sum_a b_a * f_ia + noise     (one regression per month; b_a = 1 would mean fair pricing of area a in this sense, b_a < 0 means over-paying)

## Where the network enters
Directly: e_ik comes from B, mubar_k is the constraint's own trailing price, and the area label comes from the constraint's name. Without B and constraint identity there is nothing to split. The area contribution f_ia is a path's "exposure x recent price" to a recognizable corridor, which a desk can read off.

## Pre-registered test (fixed now)
- Hypothesis: the auction's over-dispersion of congestion value (profit falls as trailing fair value rises) is not uniform; area-specific slopes forecast profit better than one common slope.
- Setup: 12 areas fixed from 2020 data. For each delivery month m from 2022-01 to 2024-12 (36 months), estimate the area slopes b_a on months 2021-01 through m-2 only (expanding, pooled by month averages, slopes missing for an area treated as 0), predict G for month m paths, record MW-weighted MSE.
- Metric: monthly MSE(single-slope model) minus MSE(area-slope model); mean with Newey-West (3 lags) t-stat; share of months the area model wins.
- Benchmarks: (A) one slope on total f_i (no split); (B) same 12-way split by the path's sink node-prefix region (non-network labels). Both are fit the same expanding way.
- Pass, all required: mean gain over A > 0 with NW t >= 2.0; area model wins in at least 60% of months; gain over A is larger than gain of B over A; sign of the gain positive in both 2022-23 and 2024. Failure means a single slope or geography without constraints is as good; reported plainly.
- Reported regardless: mean slope per area with NW t, average MW-weighted profit, reconstruction correlation of the grouped model (labelled reconstruction, not forecast).

## Probe results (2021-2024 only; scratch code in work/agents/scratch/p1-engineer/)
- Concentration (48 months): share of monthly sum |mu| in the top 10 / 20 / 50 constraints averages 46.4% / 62.7% / 82.6% (ranges 30-65 / 46-76 / 69-89). About 365 constraints are active per month (280-499). Source: concentration.csv, conc.log (probe_conc.py).
- Stability: only 37% of a month's top-20 constraints were in the previous month's top-20 (range 10-60%); 25% of a month's |mu| mass (11-43%) comes from IDs not active in the 12-month window at all. Same files.
- Owner tags: parsed for 80.5% of |mu| mass (56-93%); 15 owner areas cover 90% of mass on average; top 5 owners hold 60%. Same files. Unnamed constraints ("UNK") are 19.5% of mass, so a node-prefix fallback is needed (stab.log).
- Areas are steadier than constraints: month-to-month correlation of share vectors is 0.79 for owner areas vs 0.52 for constraints. Source: stability.csv, stab.log (probe_stab.py). Biggest areas shift by year (MPS/DPC in 2021, WAUE 14-16% of mass in 2023-24).
- Compression is lossy (8 months, MW-weighted correlation with realized path congestion, reconstruction): full-B 0.74; 13 owner areas 0.41; 13 node-prefix areas 0.43; 13 single top constraints 0.44. Source: group_recon.csv, group.log (probe_group.py). With K = 12 / 30 / 100 areas (6 months): 0.41 / 0.42 / 0.48 against full 0.72. Source: k_curve.csv, k.log (probe_k.py). So one-loading-per-area is a poor factor model and I do not propose it.
- Pre-auction fair value correlates negatively with profit: mean corr(f_i, G) = -0.19 (range -0.40 to +0.08, 6 months), single-slope b_total averages -0.20. The 12-area regression has R2 = 0.18 (against a single slope not computed here). Source: k_curve.csv. Area slopes are mostly negative but unstable (e.g. WR -0.3 to -3.5, ALTW -1.1 to +1.6); only 6 months, no t-tests. Source: area_slopes.csv.

## Effort estimate
About 5 agent-hours: area labels and 2020-fixed list (1), 48-month contribution tables (1.5), expanding-window forecast and NW tests with both benchmarks (1.5), spreadsheet recipe and write-up (1).

## Risks
- Same information content as P2: the sum of the pieces is the trailing path average, so only the split can add anything. Overlap with P2 buckets should be coordinated by the PI.
- Owner tags are the line owner, not a geographic corridor; the node-prefix fallback splits one company into two labels (OTP and NP_OTP appear separately in the probe). A fixed label mapping must be settled first.
- Areas shift over years (WAUE grows after 2022), so a 2020-fixed list may miss 2023-24 corridors; 25% of congestion mass is on constraints B has never seen.
- Per-area slopes are noisy (6-month probe shows sign flips); expanding estimation may be dominated by a few big areas. Contractual target profit, not cash.
