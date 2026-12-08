# MISO FTR research instructions

- Continue the MISO pilot described in the handoff. The proposal documents the original SPP design. Use the MISO sign, units, and market rules explicitly.
- Treat `data/` as read-only. Keep downloaded reports intact in `data_acquired/`, caches and reruns in `work/`, and data, environments, credentials, and large outputs out of Git. Ask before destructive operations, network access, or external uploads.
- Preserve v0.1 scripts and supplied `results/` as a frozen benchmark. Audit or refactor through separate scripts. Stage the hashed pilot inputs and compare a fresh rerun before attributing changes to a modeling decision.
- Keep acquisition provenance and SHA-256 in `DATA_MANIFEST.csv`. Document assumptions, changes, commands, results, and unresolved issues in `RESEARCH_LOG.md`. Back reported numbers with saved program output and retain negative findings.
- Work in fixed EST market hours, retain the original report fields, and distinguish missing values from reported zeros. Keep source, sink, class, auction vintage, and delivery dates in contract keys. Track report and auction availability separately from delivery labels.
- Use contractual congestion targets and target profit. Cash funding, fees, collateral, positions, and executable performance require different data. Realized DA-price reconstruction and contemporaneous auction-node reconstruction do not establish forecasting or risk pricing.
- Freeze chronological information cutoffs and final holdouts in configuration. Resolve report coverage, constraint identity/sign conventions, and calendar rules before scaling up or estimating asset-pricing regressions.
- For the poster schedule, use the monthly pandas/sparse workflow in the README. The user authorized provisional duplicate summation, deferral of full identity cleanup, and exploratory rolling estimation. Retain the April daily supplement and distinguish retrospective factor payoffs from pricing evidence.

## Final research snapshot, 2026-12-05

- Read report/WALKTHROUGH.md and poster/README.md for the reconciled samples. The December 4 agent report describes development only.
- Keep E1/E2 development tables separate from their final/ folders. The authorized 2025 evaluation is complete. Reproducing it does not create a new holdout. Preserve the default lock and do not tune against its results.
- Rebuild poster assets using scripts/build_poster.py. Do not manually replace data labels or mix the price-controlled E2 test with the MW-market time-series tests.

## Public code layout

- Run research stages as Python modules from the repository root. See docs/reproduction.md for current names and report/Submission/README.md for the exhibit audit. Keep only the frozen pilot scripts at the root.
- Run make check before release. Preserve the distinction between revised 2021–24 accounting and the already evaluated five-year pricing pipeline.
