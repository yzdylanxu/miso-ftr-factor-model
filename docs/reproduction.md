# Reproducing the MISO study

Run all commands from the repository root. For the final report, also follow the [report audit and linked-auction steps](../report/FinalEvidence/README.md).

## Reproduce the preserved v0.1 pilot

Put the original ZIP and CSV files in `data/`. Use Python 3.13 and run from the project root. The staging command checks the original input hashes and gives v0.1 the exact subset it expects through symlinks. Use this subset because the pilot globs also match files added after v0.1.

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-acquisition.txt
.venv/bin/python scripts/check_baseline.py stage
mkdir -p work/v0.1-reproduction
VECLIB_MAXIMUM_THREADS=4 OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4 \
  .venv/bin/python -u run_analysis.py --data work/v0.1-inputs --out work/v0.1-reproduction \
  > work/v0.1-reproduction/run.log 2>&1
.venv/bin/python summarize.py --out work/v0.1-reproduction
.venv/bin/python scripts/check_baseline.py compare
.venv/bin/python scripts/audit_baseline.py
.venv/bin/python scripts/check_payoffs.py
.venv/bin/python -m unittest discover -s tests -v
```

The supplied scripts and checkpoint are in local Git commit `a18dda7`. The rerun used arm64 macOS and Python 3.13.7. Supplied tables are in `results/`, and regenerated outputs, including the full panel and model, go in `work/v0.1-reproduction/`. Allow several GB RAM and at least 300 MB of free disk in addition to the data.

## Audit and acquire MISO reports

The [data manifest](../DATA_MANIFEST.csv) covers 2021–2025 prompt-month inputs, the 2020 day-ahead warmup, and the December 2020 monthly auction with early-2021 delivery. [Raw inventory](../research/raw-inventory.csv) also lists the supplied annual-auction supplement, daily sample, and 2026 files outside the primary sample.

```bash
# Offline audit and manifest. The first run streams report contents.
.venv/bin/python scripts/acquire_miso.py
.venv/bin/python scripts/inventory_raw.py

# After approval for network access, fetch a bounded sample of missing files.
.venv/bin/python scripts/acquire_miso.py --fetch --only bc-2020 lmp-2020 --limit 2

# After sample validation, retrieve remaining missing report keys.
.venv/bin/python scripts/acquire_miso.py --fetch
```

Downloads go to `data_acquired/`, using validated temporary files and a publish operation that preserves any existing file. The script checkpoints after each report and skips verified files on retry. It caches content checks by SHA-256 under `work/acquisition/` and records network outcomes in `work/acquisition/attempts.jsonl`. Use one acquisition process per destination and state directory. Add `--daily-fallback` to enumerate missing LMP dates as daily report candidates, optionally with `--only daily-YYYY-MM-DD` for bounded requests.

The manifest distinguishes URLs verified by download from URLs inferred from local filenames. Its coverage checks confirm report schemas, MCC dates, days with reported constraint records, and the actual delivery windows of monthly auction products. Blank-ID rows and missing day evidence remain explicit. Individual node-hour completeness, constraint identity, point-in-time publication, and funding eligibility require downstream checks. The [MISO Archive](https://www.misoenergy.org/markets-and-operations/real-time--market-data/market-report-archives/) lists the 2020 MCC and constraint bundles under monthly wrapper names even though their coverage is annual.

## Data and code

- `*DA_LMP*.zip`: five quarter archives, each containing DA.csv. Only MCC rows are used. Market day and HE1–HE24 are parsed into fixed Eastern Standard Time hourly labels (hour starting = HE minus one). Missing node-hours stay missing.
- `*_da_bc_HIST.csv`: 2024 and 2025 reports. Currency strings are parsed as signed shadow prices, non-date footers removed, and 2025 records restricted to observed MCC dates. Non-reported constraint-hour observations are assumed zero; duplicate ID-hour rows are summed and exported separately for audit.
- `*ftr*results*.zip`: 12 monthly archives and 2024 annual round 1. Each product has market results, binding constraints and nodal auction shadow prices. The sign of nodal auction prices is checked against all award rows. The archive filename supplies the auction label, not the exact clearing date.
- `2023_ftr_annual_bids_offers.zip` and `20241026_da_expost_lmp.csv` are retained as optional raw data but not used in this run. The daily sample falls within a bulk quarter, so ingesting it would duplicate observations.

The peak convention is HE7–HE22 EST on weekdays except the six MISO holidays (Sunday holiday moves to Monday, no Saturday-to-Friday substitution). Reference: MISO Market Settlements BPM-005-r22, section 2.9.2, p.82, as reproduced in the public draft: https://cdn.misoenergy.org/20230919%20SUG%20Item%2002b%20BPM-005-r25_Market_Settlements_BPM_DRAFT_SUG630216.pdf#page=82 . Settlement target may differ from cash funding; see section 2.9.3. Clearing prices are treated as dollars per MW for the entire delivery product (2024 auction workshop: https://cdn.misoenergy.org/20240401%20Annual%20FTR%20Auction%20Workshop%20Presentation632347.pdf ).

## Stages in run_analysis.py

1. `load_mcc`: build time x node matrix.
2. `load_constraints`: build time x constraint ID matrix and audit duplicate keys.
3. `auctions`: validate source minus sink auction shadow price identity; inventory every archive product.
4. `panel`: keep positive-MW BUY, PTP, OBL records; match complete delivery periods by exact node; compute target = sum(MCC_sink - MCC_source), and target profit = target - clearing price. Divide by applicable hours for dollars/MWh. For descriptive monthly statistics, restrict to prompt-month contracts to avoid overlapping auction vintages. These are gross buy awards, not net portfolio positions, and no fees, collateral, funding shortfalls or sales are included.
5. `physical`: regress reference-adjusted MCC against signed day-ahead shadow prices without intercept, using INDIANA.HUB as reference. Train Jan–Apr 2024, tune ridge penalty in May, refit Jan–May, and freeze the model. Evaluate June 2024–March 2025 using same-month observed shadow prices (conditional reconstruction, NOT forecasts). Nodes selected using complete Jan–May data; monthly RMSE evaluated only on nodes with complete observations in the relevant month. Unseen constraints excluded. For prompt paths, evaluate actual contract class hours; unique directed path-class combinations per month. Same fixed basis used for all evaluations.
6. `physical` also creates two equal-rank (20) uncentered SVD bases: ridge-fitted MCC (physical) and raw reference-adjusted MCC (statistical). For auction products July–December, fit an intercept and factor coefficients on ~80% of matched nodes and evaluate on a stable SHA-256-based held-out node partition. Scores are fit contemporaneously from auction nodal prices, so this is cross-sectional reconstruction, NOT advance auction price prediction. Number of modes chosen for pilot, not tuned or validated.
7. `summarize.py`: aggregate reported errors by observation count (squared RMSE weighted by hours x nodes/paths or held-out nodes). It also summarizes the gross prompt buy panel.

## Output files

| File | Description |
|---|---|
| auction_audit.csv | Award counts, constraint counts, auction price errors by product |
| constraint_audit.csv / duplicate_constraints.csv | Constraint coverage and duplicate rows |
| panel_coverage.csv | Complete-calendar and endpoint matching counts and MW |
| prompt_summary.csv | Monthly descriptive target profit statistics |
| matrix_audit.csv / ridge_tuning.csv | Rank, conditioning, validation results |
| holdout_nodal.csv / holdout_paths.csv | Conditional congestion reconstruction metrics |
| auction_projection.csv | Held-out node auction price reconstruction results |
| summary.json | Pooled metrics produced by summarize.py |
| buy_panel.pkl | Generated full matched buy-level dataset (not bundled due to size) |
| physical_model.npz | Generated ridge coefficients, node/constraint labels and two factor bases (not bundled; regenerate) |

Only load pickle files you generated yourself. The included small CSV and JSON outputs were generated by the actual run. The raw data and large generated files are excluded from the distribution.

## Limitations / next research stage

- A full calendar is necessary but not sufficient: endpoint prices must be complete, and missing constraint records may be indistinguishable from zero values. Duplicate shadow-price summation is a provisional convention. Validate constraint ID stability across years and alternative treatments of duplicate rows before publication.
- The auction and operational grid need not share identical PTDFs. This run does not establish a constraint-level mapping or estimate auction constraint prices. The cross-market comparison deliberately works in nodal space.
- Physical reconstruction is conditional on realized shadow prices. Large OLS errors are numerical/statistical evidence of instability, not proof that the true PTDF is unstable. Ridge coefficients are effective exposures, not verified engineering shift factors.
- Historical annual binding constraint files are final revised snapshots; the training timestamps are chronological but this is not a vintage-controlled point-in-time test. July auction and later are used for projection with basis fixed before June; exact auction bid/clearing dates and report availability must be verified for future predictive tests.
- `pca` column is an uncentered SVD baseline (not conventional mean-centered PCA). Auction projection pools products with different durations; compare paired errors or normalize by delivery hours in a follow-up. Closely related pricing nodes can land on opposite sides of the held-out split; grouped geographic tests are needed.
- Twelve prompt months (only seven with June–December physical holdout) are insufficient for robust CAPM alpha comparisons or Fama–MacBeth inference. No risk premium, investment profitability, or CAPM superiority is claimed. Extend history and construct comparable market and risk-factor benchmarks before inference.

## Rolling experiment for the poster

Run the pilot reproduction above first. The five-year panel reconciliation reads its regenerated award panel. Supply the two additional daily reports listed in [the supplemental manifest](../research/april-sources.csv), or retrieve them with the first command after network approval. Run the remaining commands offline.

```bash
.venv/bin/python scripts/april_reports.py --fetch
.venv/bin/python -m miso_ftr.data.panel
VECLIB_MAXIMUM_THREADS=4 OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4 .venv/bin/python -m miso_ftr.network.rolling
.venv/bin/python -m miso_ftr.network.summary
.venv/bin/python -m unittest discover -s tests
```

The loader processes a year at a time, reads nested ZIPs and the 2021 Q2 workbook, and stores float64 MCC, sparse signed constraint prices, prompt awards, and nodal target profit by month under `work/monthly/`. Keep these local pickles trusted and machine-generated. Each award retains its dates, auction label, class and endpoints. The prompt sample requires exact full-month start and end dates. The script verifies the auction price identity before selecting positive-MW PTP obligation buys. An endpoint must have every applicable class hour. Monthly MW-weighted profit and MW-hour-weighted profit correspond to different weightings.

The rolling script stores monthly node loadings and diagnostics in `work/rolling/`. Use `--start YYYY-MM --end YYYY-MM` to recompute a contiguous subset after an initial run. Refit all windows affected by any data revision, including the first window and every alignment if the January 2021 anchor changes. Use a full run after changing model settings. The aggregate tables use all available monthly caches.

For the exposure QP, let M contain signed hourly shadow prices, C contain MCC relative to INDIANA.HUB, and B contain constraint-by-node coefficients. Minimize

```text
0.5 ||C - M B||²_F + 0.5 λ ||B||²_F
subject to -1 ≤ B[k,n] ≤ 1 and B[:,reference] = 0.
```

The reference column has a zero target, so positive ridge regularization fixes its unique optimum at zero. All nodes share the same positive-definite Hessian. The active-set solver starts at ridge and solves for the active bounds with the correct multipliers, adjusting correlated free coefficients. The solver checks the projected gradient. Unit tests compare the result to independent bounded least squares. Use the common box as a sensitivity assumption on effective exposures. Combined constraints and network changes complicate a literal engineering interpretation.

For each month and class, the dependent variable is the sum of applicable MCC **plus** MISO's published auction nodal shadow price, divided by class hours. Auction clearing price equals source shadow price minus sink shadow price. A sink-minus-source difference of the dependent variable therefore gives path profit up to auction rounding. Each cross-sectional regression includes an intercept to absorb reference shifts. Slopes in [rolling-scores.csv](../research/rolling-scores.csv) use all matched nodes. A separate fit with about 20% of nodes withheld provides the reported spatial RMSE. Apply each slope to the corresponding sink-minus-source loading. These slopes use unit-norm nodal patterns and can change scale with node availability.

See [the research log](../RESEARCH_LOG.md) for the window, alignment, limitations, and results. The [monthly panel summary](../research/prompt-60.csv), [2024 reconciliation](../research/prompt-reconciliation.csv), [QP diagnostics](../research/rolling-fit.csv), and [pooled results](../research/rolling-summary.json) are small tracked files.

## Asset pricing and poster figures

Run after the complete monthly panel and rolling bases. The pricing script uses the original analysis dependencies. The figures require Matplotlib.

```bash
.venv/bin/python -m miso_ftr.pricing.factors
.venv/bin/python -m pip install -r requirements-figures.txt
.venv/bin/python -m miso_ftr.figures.pricing
.venv/bin/python -m unittest discover -s tests
```

[Path pricing errors](../research/pricing-alphas.csv) and [year omissions](../research/pricing-omit-year.csv) summarize the time-series tests. The full per-path results and intermediate inputs are in `work/pricing/`. [Monthly factor payoffs](../research/pricing-factors.csv) feed the [premium diagnostics](../research/pricing-premia.csv). [Exposure sorts](../research/pricing-sorts.csv) and [spread tests](../research/pricing-spreads.csv) assess whether previously observed exposures and payoffs distinguish subsequent average profits. Use [the alpha chart](../research/pricing-comparison.svg) and [the spread chart](../research/pricing-spread.svg) for the earlier specification. The December 3 research log describes the design and interpretation.

The pricing specification uses three aligned directions and excludes the endpoint groups of each tested path when constructing factor payoffs. The 20-direction full-node reconstruction tables measure a different quantity. To replicate a path regression, use the corresponding month, class, and endpoint group pair in `work/pricing/factors.pkl`. The published monthly averages across exclusion groups are for summary inference.

## Physical risk, rank sensitivity and temporal stability

The experimental branch reuses the monthly caches, the pricing path files and the original market factor. Run the following from the project root after the rolling and pricing experiments above. The intermediate exposure matrices and path characteristics are local to `work/grid/`.

```bash
VECLIB_MAXIMUM_THREADS=4 OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4 .venv/bin/python -m miso_ftr.network.rank
VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 .venv/bin/python -m miso_ftr.network.characteristics
VECLIB_MAXIMUM_THREADS=4 OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4 .venv/bin/python -m miso_ftr.pricing.comparison
.venv/bin/python -m miso_ftr.pricing.sensitivity
.venv/bin/python -m miso_ftr.figures.rank
.venv/bin/python -m unittest discover -s tests
```

1. Fit the original QP and a recursive stability QP. Add γ/2 times the sum of squared changes from last month's stabilized exposures on the intersection of available nodes and unambiguous constraint IDs. Each eligible ID must have one identical name/branch/contingency tuple across both estimation windows. Use γ = λ = 10,000, a fixed sensitivity setting. An eligible row receives γ on its Hessian diagonal and γ times the prior coefficient on the right-hand side. Estimate new nodes using the original QP. Compare conditional hourly MCC reconstruction both at full dimension and after projecting predictions onto the training basis. [Optimization diagnostics](../research/grid-fit.csv) · [Pooled errors](../research/grid-reconstruction.csv)
2. For each path, use historical class hours to form the sequence of fitted sink-minus-source congestion. Measure its mean, population standard deviation, and downside (negative mean of the lowest 5% of observations, rounding the count up). Repeat those three measurements after projecting the fitted hourly matrix onto its first three SVD directions. The physical calculations use the full exposure matrix before projection for the direct specification.
3. Also measure concentration and instability. Weight each path coefficient by that constraint's historical class-hour RMS shadow price. Concentration is the Herfindahl index of squared weighted coefficients, with zero assigned to zero total exposure. Instability is the Euclidean norm of the weighted coefficient change from the preceding unpenalized-in-time QP on comparable IDs and nodes. An additional December 2020 fit initializes that measure. Missing matches contribute zero. These proxies omit cross-constraint covariance and can reflect estimation error.
4. Sort observed paths within month and class by each characteristic and subtract equal-weight bottom-fifth profit from top-fifth profit. Report full-sample sorts separately from the endpoint-excluded factor portfolios used for pricing. [Monthly spreads](../research/grid-sort-months.csv) · [HAC tests](../research/grid-sorts.csv)
5. Fit the same path regressions as in the December 3 study on each model's cross-fitted factor series. For SVD, truncate to each leading rank *before* rotating that subspace toward its January 2021 anchor. This preserves the true rank-k span, whereas the earlier first three aligned coordinates could mix all 20 directions. For direct factors, repeat each sort after removing both endpoint buckets. All models share the same test paths and observed dates within each sample. [Pricing comparison](../research/grid-pricing.csv) · [Rank figure](../research/grid-rank.svg)

Rank selection minimizes 2021–2023 mean absolute alpha separately for each basis family. Evaluation re-estimates the path intercepts and betas in 2024–2025 with those ranks fixed. The recurring-path thresholds are 24 of 36 months for validation, 16 of 24 for evaluation, and 36 of 60 for the original pooled comparison. Short evaluation histories make large-rank coefficients imprecise. This chronological check is exploratory because previous analyses used the same years. The original pooled results and proposed pricing tests are described in the research log.


## Downside robustness checks and mean-CVaR portfolio

Run after the physical-risk sequence. Outputs: `research/risk-checks*.csv`, `research/cvar-*.csv`, `research/cvar-frontier.{png,svg}`. Details and results are in RESEARCH_LOG.md (2026-12-04, second entry).

```bash
.venv/bin/python -m miso_ftr.portfolio.downside
.venv/bin/python -m miso_ftr.portfolio.cvar
.venv/bin/python -m unittest discover -s tests -p 'test_risk_cvar.py'
```

## Final evaluation and poster reproduction

Use Python 3.13 with all three pinned requirements files. First run the monthly panel, rolling, pricing and physical-risk steps above, followed by the downside and portfolio scripts. The development tables, name hashes and E1 cut points are versioned. The two optional development commands below regenerate those outputs from trusted local monthly caches. Leave FINAL_HOLDOUT unset for development. Use a fresh work directory when inputs or model definitions change.

```bash
export VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2
export MPLCONFIGDIR="$PWD/work/mpl"
.venv/bin/python research/experiments/E1-constraint-excess/run.py
.venv/bin/python research/experiments/E2-network-factor-model/run.py
FINAL_HOLDOUT=1 .venv/bin/python research/experiments/E1-constraint-excess/run.py --final
FINAL_HOLDOUT=1 .venv/bin/python research/experiments/E2-network-factor-model/run.py --final
.venv/bin/python scripts/build_poster.py
.venv/bin/python -m unittest discover -s tests -v
```

The final commands intentionally enable 2025 for one process each. E1 writes the 2025 decomposition. E2 replays 2021–24 and adds the reserved year once. See `findings.primary.holdout_2025_only` in [the final E2 result](../research/experiments/E2-network-factor-model/final/result.json). Its primary_test.csv describes the original development thresholds. Secondary outputs have different samples and some illustrative figures retain development dates. Use [the poster tables](../poster/data/) for reconciled comparisons. The five-year grid studies already used 2025, so it is no longer a fresh test set.

## Profit attribution paper (report/attribution)

The standalone attribution paper, [report/attribution/attribution.tex](../report/attribution/attribution.tex), uses 2021–2024 only. Every number in it comes from saved tables in [research/experiments/E1v2-linked-auction/tables](../research/experiments/E1v2-linked-auction/tables) or from [report/attribution/tables](../report/attribution/tables). To rebuild the figures from the saved tables, run the last command alone. To regenerate the tables, first run the E1 development step above, because it writes `work/experiments/E1/month_stats.pkl`. Then run the following in order. Leave FINAL_HOLDOUT unset.

```bash
export OMP_NUM_THREADS=4 MPLCONFIGDIR="$PWD/work/mpl"
D=research/experiments/E1v2-linked-auction
.venv/bin/python "$D/run.py"              # map, linking, identity, coverage_by_month, L1 link shares, A tables
.venv/bin/python "$D/fit_benchmark.py"    # held-out auction R2, real and shuffled maps (E_benchmark)
.venv/bin/python "$D/fit_errors.py"       # MAE and RMSE (E_errors_summary)
.venv/bin/python "$D/u_split.py"          # group dollars by history bucket (A2_group_*_with_U_split)
.venv/bin/python "$D/m_oracle.py"         # delivery-month refit and ridge-penalty sweep (M_oracle_*)
.venv/bin/python "$D/shuffle_placebo.py"  # full attribution with shuffled maps (P_shuffle_*)
.venv/bin/python "$D/summary_numbers.py"  # seen totals and dollar coverage (S_pooled_seen, S_coverage)
.venv/bin/python "$D/heldout_points.py"   # June 2022 peak scatter data
.venv/bin/python report/attribution/make_figures.py
```
