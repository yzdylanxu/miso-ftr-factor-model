> December 5 update. The authorized E1/E2 final evaluation is complete. The development lock below still applies to ordinary runs. See AGENTS.md and README.md for reproduction.

# MISO FTR research instructions

- Continue the MISO pilot described in the handoff. The proposal documents the original SPP design. Use the MISO sign, units, and market rules explicitly.
- Treat `data/` as read-only. Keep downloaded reports intact in `data_acquired/`, caches and reruns in `work/`, and data, environments, credentials, and large outputs out of Git. Ask before destructive operations, network access, or external uploads.
- Preserve v0.1 scripts and supplied `results/` as a frozen benchmark. Audit or refactor through separate scripts. Stage the hashed pilot inputs and compare a fresh rerun before attributing changes to a modeling decision.
- Keep acquisition provenance and SHA-256 in `DATA_MANIFEST.csv`. Document assumptions, changes, commands, results, and unresolved issues in `RESEARCH_LOG.md`. Back reported numbers with saved program output and retain negative findings.
- Work in fixed EST market hours, retain the original report fields, and distinguish missing values from reported zeros. Keep source, sink, class, auction vintage, and delivery dates in contract keys. Track report and auction availability separately from delivery labels.
- Use contractual congestion targets and target profit. Cash funding, fees, collateral, positions, and executable performance require different data. Realized DA-price reconstruction and contemporaneous auction-node reconstruction do not establish forecasting or risk pricing.
- Freeze chronological information cutoffs and final holdouts in configuration. Resolve report coverage, constraint identity/sign conventions, and calendar rules before scaling up or estimating asset-pricing regressions.
- For the poster schedule, use the monthly pandas/sparse workflow in the README. The user authorized provisional duplicate summation, deferral of full identity cleanup, and exploratory rolling estimation. Retain the April daily supplement and distinguish retrospective factor payoffs from pricing evidence.

## Standing rules for the agent-driven factor model (branch `agent-factor-model`)
Every agent, parent or child, reads `agents/CHARTER.md` before working.
1. **Small project, accessible.** The audience is industry people with college-level STEM, financial engineering and power-system background (LMP, DC-OPF, PTDF), not specialist math. Any method must be explainable to a practitioner in one paragraph. Prefer the simple version that works.
2. **The network must be in the model.** Use the estimated exposure matrix (effective shift factors) or binding constraints. Fuel, load or weather variables are add-ons, never the core.
3. **Honesty.** Every reported number comes from a saved output file. Keep negative results. Do not call realized-price reconstruction a forecast.
4. **Holdout.** 2025 delivery months are locked. Read model inputs only through `agents/data_access.py`. Only the parent agent sets `FINAL_HOLDOUT=1`, once, for the final model.
