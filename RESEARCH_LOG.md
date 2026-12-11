# Research log

## 2026-12-02 · Local setup and v0.1 reproduction

Read the original proposal, handoff, pilot code, original results, and raw inventory. The proposal's SPP-specific constraint mapping and return framework remain research questions. This session implements the MISO handoff's contractual target-profit approach.

Initialized local Git and committed the original code, proposal, handoff, supplied output tables, and input fingerprints as `a18dda7`. Reused the local Python 3.13.7 virtual environment with the four original pinned research dependencies. Installed the separately pinned workbook reader for acquisition. The environment snapshot is in [research/environment-macos-arm64.txt](research/environment-macos-arm64.txt).

The [README](README.md#reproduce-the-preserved-v01-pilot) gives the exact run commands. Staged 20 checksum-verified inputs through symlinks and ran the original scripts into `work/v0.1-reproduction/`. Compared all 10 supplied CSVs and 31 JSON summary fields with relative tolerance `1e-8` and absolute tolerance `1e-9`. Every comparison passed. The input subset is necessary because the original broad globs can pull in additional years, interpret monthly wrapper filenames as eight-digit dates, and silently skip the 2021 Q2 workbook.

- Auction prices reconciled to the source-minus-sink auction shadow-price identity on all 2,773,599 award rows, with a $0.002349/MW mean absolute rounding difference and a $0.005/MW maximum at the reported precision.
- The 635,582 matched prompt buy awards produced $35.72 million in gross contractual target profit, or $0.046405 per applicable MW-hour when weighted by awarded MW and product hours. Seven of 12 months had positive weighted target profit.
- Ridge reduced nodal RMSE from the historical-mean benchmark's $10.7199/MWh to $7.8409/MWh across 10 conditional holdout months, and reduced prompt path-class RMSE from $7.4061/MWh to $6.1864/MWh. The number of unseen active constraints varied from 160 to 279 per holdout month. OLS pooled nodal RMSE was $818.8354/MWh. The training design had 954 effective dimensions across 960 active constraints and the ratio of the largest to smallest retained singular value was about 21.7 million. These results describe fit and conditioning with observed factor realizations.
- The 20-mode physical basis lost all 46 contemporaneous held-out auction comparisons to uncentered statistical SVD. Pooled reconstruction RMSE was $750.39/MW for the physical basis and $736.05/MW for statistical SVD. Product duration and node geography remain relevant to evaluation.
- An independent Decimal recomputation of 48 sampled prompt awards from the original hourly CSVs matched all product hour counts. Max target difference was $0.000186/MW and max award profit difference was $0.000376, consistent with float32 pilot aggregation on those rows. Use float64 aggregation in the next implementation.

The constraint audit found 69 rows in 32 duplicate ID-hour groups. Thirty groups have multiple monitored-name, branch, or contingency tuples, and 26 contain different price strings. Across the pilot sample, 506 of 2,525 IDs have more than one distinct tuple. Some changes may be metadata revisions, so these are flags for identity adjudication. The baseline sums duplicate prices. It also fills all absent cells with zero, even though the report cannot by itself distinguish silence from a zero-binding state. Every pilot date has at least one reported binding row. The positive and negative shadow-price records both occur in the data and their signs were preserved.

The summary's prompt coverage denominator uses a product-name heuristic and omits the full-calendar-month end-date predicate. The denominator agrees with the pilot's exact prompt definition on this sample. Use a shared explicit prompt flag for subsequent runs. The pilot also infers full delivery coverage from the reindexed time axis. The endpoint completeness check prevents an inserted all-missing price day from creating a matched award, though coverage flags can still overstate source availability. Use a report-level coverage mask and separate expected and observed counts. Daily shadow prices used for validation and holdout are reported realizations, and the final historical reports are revised snapshots. The auction node split may put closely related locations on both sides. None of these experiments estimates risk premia or settlement cash flows.

The 2023 MISO draft's settlement section 2.9.2 confirms fixed EST, HE7–HE22, six listed holidays, and Monday observation for Sunday holidays. The 2024 workshop labels auction bids in dollars/MW. Verify effective tariff and BPM revisions before using the rule series for publication. [MISO settlement draft](https://cdn.misoenergy.org/20230919%20SUG%20Item%2002b%20BPM-005-r25_Market_Settlements_BPM_DRAFT_SUG630216.pdf#page=82) · [MISO 2024 auction workshop](https://cdn.misoenergy.org/20240401%20Annual%20FTR%20Auction%20Workshop%20Presentation632347.pdf)

## 2026-12-02 · Acquisition and coverage

The offline audit found all 85 required reports on disk. The initial inventory is in `work/acquisition/pre-download-manifest.csv`. The supplied 91 raw files total 1,150,887,174 bytes, including six files outside the required prompt monthly sample. The 20 quarterly LMP reports contain MCC records on all 1,826 target dates, the five annual binding reports contain rows on all target dates, and each of 60 monthly FTR archives has awards with the exact prompt-month delivery window. The 2021 Q2 workbook has 91 MCC dates. The 2021–2022 auction archives contain an inner ZIP. The audit validates file and calendar coverage, rather than all node-hour keys, revised timestamps, or signed auction economics across the full five years.

After the offline audit, two initial direct probes failed. Further quarterly-name, annual-name, and daily-name variants also returned 404s. An archive index search then located the 2020 annual reports as ZIP wrappers. Download validation succeeded for all three supplemental needs.

| Report | Verified contents |
|---|---|
| `202001_DA_LMPs_zip.zip` | Four nested quarterly ZIPs. The MCC records cover all 366 days of 2020. |
| `202001_da_bc_HIST_csv.zip` | Annual binding-constraint CSV with 143,785 rows on all 366 dates. It has 626 blank constraint IDs. The initial validator rejected the bundle and was revised to count blank IDs explicitly while still validating the date, hour, and price. Leave row identity unresolved until the ingestion audit. |
| `202012_ftr_mpma_results_zip.zip` | December 2020 prompt product plus January and February 2021 delivery windows. Keep these awards separate from the later prompt vintage. |

The [manifest](DATA_MANIFEST.csv) contains file sizes, hashes, date coverage, and source URLs. Local filenames supply candidate provenance for files that were already present. The [archive search results](research/archive-index-2020.csv) and [HTTP probe log](research/acquisition-probes.csv) preserve the distinction between indexed and tested URLs. No manual downloads are needed for the defined prompt-month and 2020 warmup scope. Annual auction results for each planning year and exact bid/clearing timestamps would be separate acquisitions for a broader design.

Replay the final acquisition and inventory with the following commands. Omit `--fetch` for offline verification. The exact historical search query is below it.

```bash
.venv/bin/python scripts/acquire_miso.py --fetch --only ftr-2020-12 bc-2020 lmp-2020 --limit 3
.venv/bin/python scripts/acquire_miso.py
.venv/bin/python scripts/inventory_raw.py

mkdir -p work/sources
curl -fsS --max-time 25 -o work/sources/miso-archive-2020-search.json \
  -H 'Content-Type: text/plain;charset=UTF-8' \
  --data-binary '{"size":50,"query":{"filtered":{"filter":{"and":[{"query":{"term":{"Properties.MarketReportKind":"Archived"}}}]},"query":{"query_string":{"query":"2020*DA*LMP* OR 2020*da_bc*"}}}}}' \
  'https://www.misoenergy.org/api/find/Optics_Models_Find_MarketReportItem/_search'
```

Source conventions were checked against the official [archive](https://www.misoenergy.org/markets-and-operations/real-time--market-data/market-report-archives/), [active reports](https://www.misoenergy.org/markets-and-operations/real-time--market-data/market-reports/), and [ARR/FTR page](https://www.misoenergy.org/markets-and-operations/arr-ftr-market/). The [MISOReports naming examples](https://github.com/BrianWeiHaoMa/MISOReports/blob/main/DOCUMENTATION.md) provided candidate filename conventions.

## 2026-12-02 · Five-year design and next experiment

The [design note](research/FIVE_YEAR_DESIGN.md) specifies partitioned ingestion, coverage masks, sparse constraints, bounded estimation blocks, and paired holdouts. This session implements acquisition and audits. The next experiment is to build and reconcile a single year of normalized storage against the independent payoff checks, then audit constraint identities and estimate the effect of alternative duplicate policies before running five-year rolling reconstructions.

## 2026-12-02 · Five-year prompt panel and rolling optimization

For the Sunday poster deadline, implemented a year-by-year pandas loader and sparse SciPy constraint matrices. Deferred Parquet migration and detailed constraint identity adjudication. The original v0.1 run remains the reconciliation target. Commands appear under “Rolling experiment for the poster” in the README.

### Panel and data corrections

- Parse thousands separators before numeric conversion. On April 6, 2024 the pilot lost four quoted MCC values at NSP.CEDARFAL in HE15, HE16, HE18 and HE19. The corrected panel recovers 26 off-peak awards and $27,130.76 of target profit. Matched all 635,582 original prompt FTRIDs and checked direction, class, MW, price, and hours on each. Float64 arithmetic changes their combined profit by −$0.19. The corrected 2024 total is $35,746,360.94 on 635,608 awards.
- The 2023 Q2 archive had MCC on every calendar date but lacked 1,305 nodes on April 24 and 25. The initial April match was 10,342 of 42,806. Both [daily reports](research/april-sources.csv) had complete coverage and agreed exactly on 51,696 overlapping node-hours. Fill only missing cells in the derived panel. The [cross-check](research/april-gap-checks.csv) records 62,640 filled node-hours. All 42,806 April awards now match. Refit the affected delivery and training windows with `rolling_factors.py --start 2023-04 --end 2024-05`.
- Final coverage is 2,811,142 of 2,819,354 awards, 99.71% by record and 99.71% by MW. Summed gross contractual profit is $262.62 million, $0.07433 per applicable MW-hour, positive in 46 of 60 months. These are gross award targets subject to funding and portfolio limitations. The market series in the panel uses MW-weighted dollar profits. A percentage-return benchmark requires a distinct economic denominator.
- Summed same-ID/hour prices provisionally, with 371 rows involved across 2020–2025. Excluded the 626 blank-ID rows in 2020 from exposure estimation. See [annual diagnostics](research/constraint-years.csv). Record counts alone do not bound the impact of a few high-price observations.

### Optimization experiment

For each delivery month, freeze a trailing 12-month estimation window ending two calendar months before delivery. January 2021 has 11 months because the warmup starts in January 2020. The omitted intervening month is a timing buffer. Exact bid cutoffs and historical data vintages remain unverified. Use the pilot's λ = 10,000 and K = 20 as fixed exploratory settings. The earlier pilot selected λ using May 2024, so the retrospective exercise includes parameter-selection overlap.

Ridge and a uniform ±1 box-constrained ridge QP use the same signed prices and complete estimation nodes. Treat the bounds as regularization of effective sensitivities, including composite constraints. The QP was active in 46 of 60 windows. The largest projected-gradient residual on adjusted columns was 2.69e-7 or smaller. Pooled conditional nodal RMSE was $14.8039/MWh for the historical mean, $10.3497 for ridge and $10.3464 for the QP. The QP improved on ridge in 15 months. Excluding February 2021, the largest ridge-error month, the pooled errors were $9.1736 and $9.1725. The improvement is economically small.

### Factor payoffs and remaining pricing question

Form uncentered rank-20 nodal bases from the two fitted MCC matrices and directly from observed reference-adjusted MCC. Align each rolling basis to its own January 2021 anchor by orthogonal Procrustes on common training nodes. Alignments preserve the fit within a subspace. The median bounded-basis overlap with its anchor was 0.515, measured by the sum of singular values of the common-node cross-product divided by rank. Individual mode interpretations can drift substantially.

Fit peak and off-peak separately because their delivery hours and auction prices differ. The 360 sets of contemporaneous slopes span 60 months, two classes and three bases. The [pooled comparison](research/rolling-summary.json) uses identical held-out nodes for each specification and separate training-only slope estimates. Statistical SVD has the lowest nodal target-profit RMSE at $3.0713/MWh, versus $3.0887 for ridge and $3.0888 for the QP. Bounded physical wins 33 of 120 class-month comparisons. This outcome differs from the pilot's auction-price-only reconstruction target.

The next pricing experiment should use a common set of test portfolios, with factor construction and evaluation on disjoint nodes or paths to reduce mechanical fit. Report the MW-weighted dollar-profit benchmark on the same sample. Assess alphas, factor uncertainty, and sensitivity to portfolio formation with dependence across classes and months. Alignment makes slope averages computable, while changing economic exposures and the arbitrary choice of anchor limit a direct premium interpretation. With 60 time observations, rank 20 is costly for time-series inference. Preselect a parsimonious specification before evaluating alphas.

## 2026-12-03 · Do physical congestion factors explain FTR target profits?

### Literature check and estimand

Checked the April 5, 2017 Baltaduonis, Bonar, Carnes and Mastrangelo working paper, especially equations 2, 4, 6 and 8, footnotes 6–7, Finding 3 and Table 4. In CAISO, 1,398 of 2,829 analyzed actual-cost regressions had significant intercepts at 10% (49.4%). Prompt-month price substitution reduced that to 530 of 2,648 (20.0%). Their nonzero-cost treatment reported 7%. The variation across treatments makes it difficult to attribute their results to MW weighting alone. [Working paper text](https://www.academia.edu/34665772/Risk_and_Abnormal_Returns_in_Markets_for_Congestion_Revenue_Rights) · [SSRN record](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2946987)

The paper uses percentage excess returns, an absolute cost denominator with a one-cent substitution for zero cost, a Treasury rate, a 30-month path threshold, market returns for absent holdings, and GARCH/BDS screening. We adapt its MW weighting to gross MISO prompt target profit per MW-hour, retain zero-price awards, and use only observed months. Our alpha is an unexplained dollar profit per MW-hour. The prior percentages provide context only. Cash settlement, investable capital, net portfolios and opportunity costs require additional assumptions.

### Design

- Collapse repeated awards to a directed source, sink and class, checking price consistency and summing MW. Exclude self paths. Require both nodes in the historical estimation basis. The main sample contains 124,339 observed path-months on 2,943 path-class pairs with at least 36 observations during 2021–2025. The recurring-path screen uses the full sample and selects relatively active contracts.
- Use the first three coordinates of the existing 20-dimensional bases aligned to January 2021. These are anchor directions after rotation. Rank three limits the number of time-series coefficients. Every month and class, estimate the three slope payoffs with an intercept from nodal target profits. The rolling reference price and arbitrary nodal level cancel in a directed path difference.
- Hash node names into five fixed groups. For each of 15 unordered endpoint-group pairs exclude both groups from the nodal payoff regressions and from paths entering the class-specific MW-weighted market. This limits direct overlap between a target and its explanatory factors. Related nodes can still have correlated shocks. A full-class market including the target is an additional sensitivity. Estimate path-specific time-series intercepts and constant betas from observed months. These betas are distinct from the evolving grid exposures used in the sorting experiment.
- Use three-lag Bartlett Newey–West errors, calendar distances across gaps, n/(n−k) covariance correction, and two-sided Student t reference with n−k degrees of freedom. Report raw 10% and 5% rejection rates and Benjamini–Hochberg discovery counts within each model/sample. Cross-path dependence and estimated regressors limit inference. Average absolute alpha and adjusted R² count each path once. Changes in rejection shares alone can reflect precision.
- For factor-mean tests, average each month's coefficients equally over the 15 overlapping exclusion sets before time-series inference. Apply BH to the 20 class-by-factor tests. Slopes are basis-dependent payoffs with arbitrary normalization. No physical mean survives 10% BH adjustment. The first peak bounded direction has raw p = 0.0646 and adjusted q = 0.2614.
- For January 2023 through December 2025, rank each month's observed matched paths using the current historical sink-minus-source loading times the expanding average of corresponding factor payoffs through delivery month t−2. Use all eligible non-self paths with historical loadings, including infrequent paths. Within each class and endpoint group pair, compare the top and bottom fifths with equal path weights, then weight pair spreads by portfolio count and pool the classes equally by month. Test the physical minus statistical spread as a paired monthly series. The awarded universe is known after auction, revised historical inputs lack exact vintages, and the pilot penalty was selected using 2024 data. This is a retrospective sorting exercise.

### Results and interpretation

The bounded QP model reduces mean absolute path alpha by 10.2% relative to the endpoint-excluded MW market ($0.275 versus $0.306/MWh). Statistical SVD yields $0.272. Physical factors raise average adjusted R² from 1.95% to 8.33%. Raw significant-alpha counts fall from 611 to 527 of 2,943 at 10%, with 49 BH discoveries for each model. The ordinary full-class market has 709 rejections (24.1%). Restricting to 519 paths observed in at least 48 months and omitting each year in turn preserves the mean absolute alpha ranking. The omission exercise holds the original path universe and factor histories fixed and refits the path regressions.

Adding physical factors to the market raises mean absolute alpha to $0.328 while lowering the nominal rejection share to 16.5%. Adding physical factors to market plus statistical factors increases mean adjusted R² from 9.07% to 10.31% and mean absolute alpha from $0.327 to $0.330. The grid variables capture common variation. Evidence for distinctive compensation for physical risk remains weak.

High minus low physical score portfolios earn $0.341/MWh (HAC t = 1.59, p = 0.121). The statistical spread is $0.343. Their paired difference is −$0.0019 (p = 0.944). Peak-only physical exposure gives $0.497 (p = 0.096), an exploratory subgroup finding. With only 36 months of sorts and closely related factors, uncertainty remains large. Results and commands are in the README's asset pricing section.

## 2026-12-04 · Does SVD discard economically relevant grid information?

Branch `research/physical-risk-and-rank`. Run the physical-risk sequence in README after the existing pricing study. The new routines keep their own intermediates under `work/grid/`. The unchanged benchmark uses matched gross prompt buy target profit in dollars per applicable MW-hour.

### Three distinct comparisons

1. Project conditional hourly physical predictions onto the training SVD basis. The full model has $10.3464/MWh RMSE, versus $12.2937 at rank 3 and $11.5795 at rank 10. Compression loses hourly detail. The entire uncompressed RMSE series reproduces the previous bounded QP to floating-point precision.
2. Construct equal-weight top-minus-bottom fifth portfolio payoffs from historical fitted mean, volatility and downside. Compare the same sorts with and without projecting the training fit to three dimensions. Cross-fitted three-portfolio mean absolute alpha moves from $0.30094 with full exposures to $0.30157 with compressed exposures on 2,943 paths. In 2024–2025 the corresponding estimates are $0.39916 and $0.38520. The monthly unadjusted downside spread difference is $0.00896 (paired HAC p = 0.880 pooled). There is little consistent benefit from dispensing with SVD in these sorts.
3. The SVD score model fits contemporaneous cross-sectional slopes on nodes outside both test endpoint groups. The direct risk models build cross-fitted path portfolios. Comparing these two approaches changes factor construction as well as compression. Rank-k SVD now uses the leading k vectors before alignment, which differs from retaining k coordinates after a 20-dimensional rotation. Consequently the three-factor estimates differ from December 3.

### Pricing results and sensitivity

The pooled MW market has mean absolute alpha of $0.30591, compared with $0.26810 for one physical SVD factor, $0.25897 for three, and $0.25816 for three statistical factors. Shares of nominally significant alphas at 10% are 20.76%, 16.00%, 17.30%, and 17.94% respectively. Five physical directions give the smallest pooled mean absolute alpha among the tested physical SVD ranks ($0.25607). Retain rank 3 under the chronological selection rule. Each SVD family selected three factors on the 2,044 validation paths.

The 2024–2025 evaluation uses 3,986 paths with at least 16 observations, fitting path coefficients on those observations. Physical rank 3 produces $0.34980 versus market $0.35155 and statistical $0.36035, with 23.98% significant alphas for physical versus 22.50% for market. The pooled advantage is substantially weaker in these later years. Samples differ across time periods, and all years were explored previously. High-rank evaluation regressions have few residual degrees of freedom. Path-specific p-values use three-lag calendar HAC with Student t reference. The fraction rejected is descriptive.

The five direct characteristics together give $0.30027 pooled mean absolute alpha. Among the individual characteristics, concentration gives $0.25654 pooled. Its matched high-minus-low spread is −$0.12718 pooled and −$0.00612 in 2024–2025 (p = 0.918 in the latter period). Selection among many single-characteristic variants is exploratory.

### Downside risk and controls

Define downside as the negative mean of the worst 5% of fitted historical hourly path congestion in the applicable class. High-minus-low target profits are $0.50922 (HAC t = 3.41, p = 0.00117, BH q = 0.00352 across 24 original sort tests). The comparable rank-3 compressed spread is $0.50026. Full-portfolio sorts use all available awarded paths with loadings in each month and weight peak and off-peak equally. They differ from the recurring-path alpha tests and the prior factor-premium forecast sorts.

As a follow-up, form ten historical mean bins within each month and class and five volatility bins within each mean bin. Compare equal counts from the highest and lowest fifths of downside inside each cell. The spread is $0.20096 over 60 months (HAC t = 3.55) and $0.17121 over the last 24 (t = 4.97). These post hoc controls reduce confounding from general volatility and direction. Residual price, location, selection and skewness effects remain possible. The result is an association with target profit and requires further evidence to attribute it specifically to compensation for risk. [Paired and matched checks](research/grid-sensitivity.csv)

### Temporal stability

A fixed stability penalty with γ = λ reduces the root aggregate squared change on comparable coefficients by 23.4%. Pooled conditional RMSE moves from $10.3464 to $10.3484 and three-factor mean absolute alpha moves from $0.25897 to $0.25897 at displayed precision. Keep the simpler QP for the main presentation. The penalty uses only matching node and unique ID/metadata histories. The maximum projected gradient residual was below 3e-7. Tests compare the penalty with independent bounded least squares and the batched regressions with the previous HAC implementation.

## 2026-12-04 · Is the downside premium a grid effect, a price effect, or neither? And a mean-CVaR LP

Scripts `risk_checks.py` and `cvar_portfolio.py`, tests in `tests/test_risk_cvar.py`. Both run after `grid_characteristics.py` and keep intermediates in `work/riskcheck/` and `work/cvar/`. These runs were executed in a separate Linux environment with pandas 3.0.5, NumPy 2.5.3 and SciPy 1.18.1, not the pinned macOS venv. The recomputed fitted-downside quintile spread matches `grid-sort-months.csv` to within $0.00012/MWh in every month and class. **Superseded by the December 5 pinned-environment rerun and corrected CVaR values below.**

### Observed baseline and price controls

For each path, recompute mean, volatility and 5% downside from observed hourly sink-minus-source MCC over the same trailing window and class hours as the fitted measures. Join the prompt clearing price per MWh from the award panel.

- The average within-month Spearman correlation between fitted and observed downside is 0.998 across 120 month-class cross-sections. Quintile spreads are $0.509/MWh (fitted, HAC t = 3.41) and $0.512 (observed, t = 3.39). Their paired difference is −$0.0025 (p = 0.71). In 2024–2025 the spreads are $0.321 and $0.320. The downside ranking does not need the grid model; it is a property of each path's own congestion history.
- With the two measures 0.998 correlated, the Fama–MacBeth regression containing both cannot separate them (coefficients 1.67 and −1.35 per SD, neither significant). Each alone, with observed mean, volatility and clearing price per MWh as controls, gives +$0.335 per SD (t = 4.17) for fitted and +$0.311 (t = 4.07) for observed. In 2024–2025 these are +$0.432 (t = 4.53) and +$0.400 (t = 5.52). Volatility enters negatively once downside is included (−$0.160, t = −2.34): the premium is associated with the loss tail, not with dispersion in general.
- Downside and clearing price per MWh have an average Spearman correlation of −0.32, and 48% of awarded paths clear at negative prices. Within clearing-price quintiles the downside spread is $0.402 (t = 4.28) over 60 months and $0.316 (t = 2.39) over 2024–2025. By sign, the spread is $0.713 (t = 2.22) among counterflow paths (price < 0) and $0.210 (t = 1.27, p = 0.21) among prevailing-flow paths (price > 0). Neither subsample is significant alone in 2024–2025. A direct test of the sign-group difference is reported on December 5.
- MW-weighted quintile spreads are $0.448 (t = 4.03) and $0.291 in 2024–2025 (t = 3.42).
- The historical mean of observed congestion still predicts lower profit (spread −$0.687, t = −1.93).

Interpretation: paths with larger historical loss tails earn higher subsequent target profit, robustly to price, sign, weighting and mean/volatility controls. The measure built from fitted exposures carries the same information as the observed history, so the evidence is for a priced tail risk in FTRs rather than for a distinctively physical factor. The selection of downside followed exploratory tests (December 3–4) and the controls are post hoc.

### Mean-CVaR portfolio LP

For each delivery month and class, take the 400 most-awarded paths (known only after the auction), price-taking at the clearing price. Scenarios are the days of the trailing window. Maximize expected profit per MWh subject to CVaR95 of daily loss ≤ L, a 100 MW budget and 5 MW per path (Rockafellar–Uryasev LP, HiGHS through SciPy). L sweeps from the minimum attainable CVaR (θ = 0) to the CVaR of the unconstrained mean-maximizer (θ = 1). Two return models:

- `naive`: expected profit and scenarios are raw historical congestion minus the current price.
- `premium`: expected profit is a lagged cross-sectional prediction from observed downside, mean, volatility and price, with coefficients averaged over months up to t−2 and a January 2022 start with 11 coefficient months initially available (2022–2025). Scenarios are the prediction plus each path's demeaned historical daily congestion.

Results over 48 months (2022–2025), per MWh of the 100 MW portfolio:

| Portfolio | Mean profit | HAC t | Mean / monthly SD | Worst month | Realized CVaR | Ex-ante CVaR |
|---|---|---|---|---|---|---|
| Equal weight, 400 paths | 0.093 | 3.79 | 0.57 | −0.16 | 0.33 | 0.40 |
| Premium θ = 0 (min CVaR) | 0.057 | 2.46 | 0.34 | −0.54 | 0.38 | −0.09 |
| Premium θ = 0.5 | 0.451 | 2.30 | 0.30 | −2.62 | 3.36 | 4.03 |
| Premium θ = 1 (max mean) | 0.487 | 2.03 | 0.27 | −3.19 | 4.06 | 8.13 |
| Naive θ = 0 | 0.599 | 3.67 | 0.61 | −3.15 | 1.70 | −1.02 |
| Naive θ = 1 | 0.379 | 1.87 | 0.31 | −3.64 | 2.95 | 1.33 |

- The premium-model frontier turns down at the final point as realized tail loss rises. Holdings move from the 63rd to the 93rd percentile of downside and from 53% to 70% counterflow. Differences from equal weight are $0.27–0.40/MWh with p between 0.06 and 0.09. In 2024–2025, θ = 0.5 earns $0.284 (t = 2.73) against $0.086 for equal weight (difference p = 0.070).
- No premium-model portfolio improves on the equal-weight ratio of mean to monthly SD. Higher profit comes with proportionally more risk, consistent with compensation for bearing tail risk rather than an exploitable mispricing.
- The naive model finds paths that never lost in the window (negative ex-ante CVaR), but realized daily CVaR is 1.7–3.0 and worst months reach −$4.5/MWh. Its 2022–2025 profit is concentrated in 2022–2023; in 2024–2025 no naive portfolio is significant (largest $0.229, t = 1.23). Historical scenarios understate the future tail when the level of past congestion is used as the forecast.

Limitations: the universe is selected from realized awards, the investor is a price-taker, profits are contractual targets, CVaR is on daily average profit within the month, and θ, the budget, the cap and the 400-path universe were fixed without tuning. The premium regression uses the same characteristics found in exploratory sorts.

## 2026-12-04 — Constraint factor model, M0 setup
- Fetched `lmp-2020`, `bc-2020`, `ftr-2020-12` and the two April 2023 daily reports into `data_acquired/` (SHA-256 match). Created `.venv` (Python 3.13, pinned requirements).
- Commands: `scripts/check_baseline.py stage`, `run_analysis.py --data work/v0.1-inputs --out work/v0.1-reproduction`, `summarize.py`, `scripts/check_baseline.py compare` (11/11 pass); `build_panel.py` (70 s); `rolling_factors.py`; `summarize_rolling.py`; `pricing.py`. All committed research tables reproduced to ≤1e-10 relative (QP `kkt_residual` diagnostic ≈1e-7).

## 2026-12-04 — Constraint factor model, M1–M3

- The dispatch identity links realized shadow prices to congestion. The historical benchmark is the trailing payoff. We therefore compare realized and auction constraint prices using the signed difference S_k − λ^A_k, where λ^A_k is the negative of matched auction marginal cost.
- **E1** (`research/experiments/E1-constraint-excess/`, commit 7312f61) is an accounting decomposition of 2021–24 target profit by constraint group. It was verified and audited. Kept paths earned $199.6M. Unlisted seen constraints (U-seen) contributed +$213.5M (t 5.9). Listed sporadic constraints contributed −$56.3M, and the m−6 placebo shows that loss is selection. The price shrinkage with binding frequency is the same for auction and history prices. The alpha test fails.
- **E2** (`research/experiments/E2-network-factor-model/`, commit 810850a) is a BARRA-style fundamental model with ex-ante loadings by group from the previous published list. The primary test (omitted-recent minus listed premium) gives d = 0.0955 $/MWh, t = 1.09, so it **FAILS**. The joint test gives t = 0.66. Out-of-sample R² ≈ −0.02 for all models, and the quintile sort is insignificant. Alphas rise by 5%. Interpretation: unpriced-congestion income is real but not predictable ex ante at the path level.
- The 2025 evaluation was deferred at this stage. The December 5 entry records its completion.

## 2026-12-05: Network mapping (E3) and E1 rerun (E1v2)
**E3, exploratory** (`research/experiments/E3-network-map/`):
- An auction contingency-code dictionary learned from Tier-1 rows: 916 codes, 99% purity.
- Exact auction-to-DA ID links for 80% of auction marginal cost.
- Station-to-pricing-node name matching covers only 18% of branches.
- Physical validation of B: extreme nodes sit in the constraint's own areas at 7–10 times chance, and the two ends of a line sit on opposite sides (median 99.7th percentile, 28 lines).
- Contingency text maps to known branches for only 30% of mass.

**E1v2** (`research/experiments/E1v2-linked-auction/`):
- E1 rerun with the new linking (86% of marginal cost linked; 95% of the actual auction charge attributed), plus the mismatch split, a utility-area fit holdout (R² 0.884) and a hierarchical-ridge sensitivity.
- Listed losses go from −$67.4M to −$146.0M, U-seen is +$196.1M, and M is +$117.5M (payoff residual +$141.9M). The selection reading is unchanged.
- Commands:
  - `OMP_NUM_THREADS=4 .venv/bin/python research/experiments/E1v2-linked-auction/run.py`
  - `... run.py --hier`
  - `... extra_figures.py`
- The 2025 holdout is still locked.

## 2026-12-05 — Integration and frozen evaluation

Combined the physical-risk branch and the linked-auction development work. Retained the frozen pilot, the original development results and the earlier Linux snapshot (7dc2daa). Commands are in the README under Final evaluation. No raw data changed.

- The reserved-year evaluation was completed. The original E2 final path counted 2025 twice because the permission-aware month accessor already included it. Interrupted the invalid schedule during 2021 delivery processing, isolated the interrupted cache, switched to fixed TRAIN and HOLDOUT ranges, and made exposure writes atomic. The corrected run has 60 distinct months. Both scripts verified the frozen name hashes. The poster builder compares all original 48 monthly contrast rows with their replay and independently checks the final t statistics. No thresholds, factor definitions or cut points were tuned. The 2025 data were previously used elsewhere in this project.
- E1 in 2025 assigns $50.54M to previously seen but unlisted constraints, against $51.01M total on modeled paths. The residual is −$14.30M following +$16.29M in 2024. Across five years the group is positive every month, with $264.01M against $250.65M modeled total. Use the annual CSV for these numbers. The automated E1 2025-only alpha diagnostic has very few residual degrees of freedom and is unsuitable for inference. Its June 2024 worked example remains a development illustration.
- E2 omitted-recent minus listed equals 0.26355 in 2025 (t 2.004, two-sided p 0.0703, 10 positive months), and 0.12908 overall (t 1.726, p 0.0896). The frozen development test failed. See poster/data/network_test.csv. The 2025 network forecast beats price alone but trails the expanding class mean. Current clearing price and awards condition this exercise.
- Replayed observed risk from the monthly and grid caches with the pinned Python environment and reran risk_checks.py and cvar_portfolio.py. The spread estimates agree with the Linux results at poster precision. The fitted minus observed spread is −$0.00255/MWh (p 0.706). Within-price spread excluding 2022 is +$0.309 (t 3.76). The difference between the negative- and positive-price spreads is imprecise (p 0.289). See poster/data/risk_spreads.csv.
- Corrected reporting CVaR to use the same fractional boundary observation as the LP. This supersedes December 4 tail values. No budget, scenario or allocation objective changed. January 2022 uses 11 available coefficient months through November 2021. Equal-weight and θ = 0.50 realized CVaRs are $0.347 and $3.636/MWh. At θ = 1 realized profit falls from $0.495 to $0.487 versus θ = 0.75. The naive minimum-CVaR mean/SD exceeds equal weight (0.608 vs 0.571) in 2022–25 but trails it in 2024–25 (0.216 vs 0.664).
- Generated and visually checked five PNG/SVG pairs with supporting data. Next research priority is matching sensitivity, then a genuinely fresh sample with point-in-time bids and funded settlement data.

## 2026-12-06 — Combined class poster

Used the teammate’s 2021–24 E1v2 accounting and validation tables and recalculated the pricing comparison through December 2024. Kept the 2022–24 risk exercise separate. No new holdout or bidding claim. The grid and statistical models have nearly identical mean absolute alphas ($0.314 and $0.315/MWh, versus $0.371 for the MW market). Of $199.6M in modeled profit, $117.5M remains unallocated. The cross-fit device estimate concerns the gross payment gap only.

See poster/Final/README.md for source mapping, commands and scope, Data/checks.txt for executed checks, and Source/check.py for the dispatch LP and sample restrictions. Verified the one-slide PowerPoint using LibreOffice and compiled an unpacked copy of the Overleaf bundle using pdfLaTeX. Both PDFs measure 1728 × 2592 points. Original poster assets and the separate 2025 evaluation remain unchanged.

## 2026-12-06 — Combined poster alternative

Preserved all five teammate figure PDFs byte for byte in poster/Balanced/Overleaf/figures. Retained the three-node dispatch illustration, ridge formulation, bounded grid-factor discussion and pricing comparison. Omitted the separate portfolio exercise for space. The refit table uses cross-fitting. Ran python3 poster/Balanced/verify.py and checked the fresh pdfLaTeX ZIP compile and LibreOffice proof at 24 × 36 inches. The 48-month orange series is positive in 42 months and contains the accounting residual. Neither pricing nor data inputs were changed.

## 2026-12-06 — Optimization poster

Reflowed the balanced poster to retain five original plots, add the 2022–24 CVaR formulation and risk curve, and replace the QR and footer with the supplied MIT header logo. Used the earlier portfolio estimates without model changes. Checked the five PowerPoint chart coordinates against poster/Final/Data/portfolio.csv and verified 24 × 36 inch proofs via LibreOffice and a clean pdfLaTeX build. Rebuild the print proof from poster/Optimization/Overleaf with pdflatex -halt-on-error main.tex.

## 2026-12-06 — Coverage and penalty sensitivity poster

Replaced the delivery-day refit with charge and payment coverage and the ridge ranges reported on page 2 of Shuchen He’s main_contributions.pdf. The sweep tables were unavailable locally. Verified coverage with A_mismatch_split_by_year_M and A2_group_dollars_with_U_split. All five original graph PDFs are unchanged. The accounting sample still ends in 2024.

Ran PYTHONPATH=. .venv/bin/python poster/Accounting/check_2025.py > poster/Accounting/checks.txt using the existing grid cache. Holding the 5,496 eligible path–class pairs fixed, 5,318 add observations in 2025. Mean absolute alpha through 2025 is 0.32574 market, 0.28196 physical, 0.28197 statistical. The 2022–25 middle-risk portfolio gain has p = 0.0603 versus 0.1026 through 2024. This is a pooled sensitivity check, not a fresh holdout. See same_paths.csv and portfolio_windows.csv. Both one-page proofs and the clean Overleaf build measured 24 × 36 inches.

## 2026-12-07 — Final 15.S09 report

Read the course guide, original proposal and walkthrough. Reviewed the pipeline and checked revised E1v2 code and aggregate outputs at linked-auction revision 0cf7bef815b0122a0aaf49db779ca690a80dd590. The ridge sensitivity in the poster is supported by the historical-fit columns of M_oracle_summary.csv. The revised 2021–24 mapping is not extended with earlier-method 2025 dollars. Kept delivery-month refit claims out.

Ran six three-bus DC dispatch LPs with and without the tie. At a 50 MW A–B rating, both topologies dispatch 50 MW at each generator. A 1 MW relaxation saves $50 versus $150, verified by finite differences. Timed three rolling box fits and 112 LP calls on Apple M1 Pro. Replayed the 5,496-path comparison, then reoptimized the minimum-risk characteristic portfolio in all 96 class-months, preserving day alignment or independently permuting each path three times. Average realized CVaR rises by $0.155/MWh with permutations (paired t 3.149). After excluding 2022, both realized losses and profit rise. The two designs set their own minimum limits. This is an exploratory test of dependence, not proof of implementable gains.

Commands, timing outputs, report evidence and sample definitions are in report/Submission/README.md. The existing 20 tests passed. GitHub was private at the permission check. No upload, visibility change, or course submission was made.

## 2026-12-08 · Public release preparation

Integrated Shuchen He's linked-auction through 0cf7bef. All eight linked-auction evidence files match the report snapshots byte for byte. The separate alpha.csv is a poster reference. E3 remains exploratory. The report's samples, division of labor and 2025 lock are unchanged.

Moved twelve active modules into miso_ftr by research stage. Kept the v0.1 scripts and results in place. See docs/reproduction.md for the new commands. Release checks use make check, Python module report.Submission.figures and scripts/build_poster.py in a clean export, followed by latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex in report/Submission. These checks exercise saved estimates without refitting the raw market data.

## 2026-12-08 · Final full-width report and synthetic validation

The full-width manuscript is in report/Final. Its supplemental instructions in report/FinalEvidence/README.md document the exact commands and inputs. The original report and all frozen market outputs remain intact. Rechecked make check, the paired monthly contrasts and dispatch figure against the stored results. The 60-month counterflow contrast has p = 0.289. The 48-month historical-minimum versus characteristic-midpoint contrast has p = 0.510. These do not establish subgroup or portfolio superiority.

Re-solved 351 lossless dispatch LPs on the course Texas2k series25 input (SHA-256 in texas/input.sha256) with SciPy HiGHS in 290 seconds. All solved, 96 had nonzero line duals and none shed load. Training rank was 29, with two additional active lines in the test period. Six hours differed in active counts versus the supplied run. The local strong-ridge test R² was 0.925699 versus 0.926676 supplied, and the bounded solver returned the same solution as local ridge. The discrepancy is recorded without assigning a cause. Test scores condition on contemporaneous shadow prices. No MISO holdout was reopened. The local companion ZIP includes compressed dual arrays for a standalone recovery replay, excluding the course inputs.

## 2026-12-10 · Publication layout and reproducibility

Moved configuration and linked-auction experiments to research/. Existing local caches under work/experiments use the same data layout. Updated the final manuscript to Computer Modern and monochrome graphics. The course guide specifies a ten-page body, 11-point type, single spacing, one-inch margins and a disclosure at the end. The final source is report/Final/main.tex. Run make check and follow report/FinalEvidence/README.md for supplemental comparisons and synthetic validation.
