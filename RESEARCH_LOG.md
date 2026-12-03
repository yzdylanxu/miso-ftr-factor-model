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
