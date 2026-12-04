# P2-quant: Network fair value, split by how persistent each constraint is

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
