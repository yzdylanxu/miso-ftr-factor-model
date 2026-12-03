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
