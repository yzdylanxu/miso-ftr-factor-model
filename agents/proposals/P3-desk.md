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
