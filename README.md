# MISO FTR research pilot v0.1

This is a reproducible empirical research pilot for the proposal *A Power System Factor Model for Financial Transmission Rights* (November 2026). It is not an investment strategy or a simulation of executable returns. The dependent variable is contractual target profit, not actual settlement cash flows.

## Setup

Place the scripts and requirements in `/project/` and all original uploaded ZIP/CSV files (still zipped) in `/project/data/`. A relative directory named `project` works equally well on any OS. From the project root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4 python run_analysis.py
python summarize.py
```

Tested with Python 3.13.5 and the pinned packages. On Windows, activate with `.venv\Scripts\activate` and run `python run_analysis.py` normally. You can specify other folders with `python run_analysis.py --data /path/to/data --out /path/to/results` and `python summarize.py --out /path/to/results`. The pipeline is deliberately fixed to the current 2024–Q1 2025 sample; change chronological splits deliberately for future samples. Allow several GB RAM and at least 300 MB free disk for generated results, in addition to the raw data.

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
