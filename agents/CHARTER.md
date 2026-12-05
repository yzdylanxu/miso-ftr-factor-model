> December 5 update. The authorized E1/E2 final evaluation is complete. The development lock below still applies to ordinary runs. See AGENTS.md and README.md for reproduction.

# Research charter: a network-based factor model for MISO FTR payoffs

Read this before doing anything. The parent agent owns it; children do not edit it.

## The goal in one paragraph
We want a factor model that explains why some MISO FTR paths earn more than their auction price and others less, and the model must say something about the transmission network. MISO FTRs pay the day-ahead congestion difference (MCC_sink − MCC_source) summed over the delivery hours. In a DC-OPF, a node's MCC equals −Σ_k PTDF_{k,node} × μ_k, a sum over binding constraints k of shift factor times shadow price. We do not have MISO's PTDFs, so we estimate *effective shift factors* B from public data by regressing hub-relative nodal MCC on the binding-constraint shadow prices of the same hour (ridge regression, rolling 12-month window). A path's exposure to constraint k is then B[k, sink] − B[k, source]. The project is about turning those exposures into a simple factor model that a practitioner can follow.

## Standing rules (repeat them to yourself)
1. **Small project, accessible.** The audience is industry people with college STEM, financial engineering and power-system background (LMP, DC-OPF, PTDF). No specialist math. If a method needs more than one paragraph to explain to a practitioner, simplify it. Clear and correct beats clever.
2. **The network must be in the model.** Use B or the binding constraints. Gas, load or weather can only be add-ons.
3. **Honesty.** Every number comes from a file your code saved. Report negative results plainly. Reconstructing a month's payoff with that month's realized shadow prices is *not* a forecast; say "reconstruction". Only predictions built from information before the auction count as forecasts.
4. **Holdout.** 2025 delivery months are locked. Use `agents/data_access.py` for every input. Never set `FINAL_HOLDOUT`. Do not read 2025 rows from `research/` CSVs (use `data_access.research_table`).
5. **Repo rules** (CLAUDE.md): never modify `data/`, `data_acquired/`, the frozen v0.1 scripts, `results/`, or the existing `*.py` pipeline. Write new code only in your experiment folder.

## Current direction (2026-12-04, after Gate 1 discussion with the user)
Read `agents/INSIGHTS.md` first. The user wants a real step forward, not the simplest possible test. Methods may be richer, but each result must still be *explainable* to practitioners in plain words.

The model under construction is a **constraint excess-return factor model**:
- FTR profit ≈ Σ_k e_ik (S_k − λ^A_k), where e_ik are the path's DA shift factors from the window B.
- S_k is the realized DA constraint payment.
- λ^A_k is the auction's price for constraint k.

The questions are:
1. Which constraints, or kinds of constraint, does the auction under- or over-price?
2. Do traded constraint-group factors explain path alphas beyond the MW-weighted market factor? (Reuse `pricing.py` machinery.)
3. How does total FTR profit split into constraint premia, auction-vs-DA network mismatch, and unseen constraints?
4. Does the auction anticipate constraints that DA history never saw (I4, I5)?

`data_access.load_auction(m)` gives the prompt auction's nodal prices φ and its published binding constraints with marginal costs.

## Definitions and conventions
- Path i = (Class ∈ {Peak, Off-peak}, Source s, Sink d), one-month prompt products bought in the monthly auction.
- Target payoff Y_i = Σ_h (MCC_d,h − MCC_s,h) in $/MW over the class's hours H. Auction price P_i in $/MW for the whole month.
- **Profit per MWh: G_i = (Y_i − P_i)/H** (column `profit_per_mwh` in awards). This is the main outcome. Contractual target, not cash settlement.
- Peak = HE7–HE22 EST weekdays excluding MISO holidays (`data_access.peak_mask`).
- Hub-relative: node MCC minus INDIANA.HUB MCC. B is relative to the hub (hub column is 0).
- Shadow prices μ are signed DA values per constraint-hour; constraint-hours not reported are zero.
- Window for delivery month m: months m−13 … m−2 (one-month buffer before delivery, roughly the auction timing).

## Data (via `agents/data_access.py`; read its docstring)
- 2021-01 … 2024-12 delivery months available (48); 2020 is warmup for windows only.
- Per month: hourly MCC for ~2,400 nodes, sparse shadow prices for ~1,000–2,000 constraint IDs, prompt-month awards (~10k–60k rows), nodal leg profits.
- `window_exposures(m)` gives the ridge B (constraints × nodes) for delivery month m. First call per month takes ~10–60 s, then it is cached.
- `constraint_names()` gives the name, branch and contingency of each constraint ID (pre-2025 records).
- Node names start with a utility or load-balancing-area prefix (e.g. `AMIL.`, `NSP.`, `EES.`), usable to label regions.

## What we already know (do not rediscover; build on it)
- Ridge B, with λ = 1e4, applied to the delivery month's *realized* shadow prices, cuts hourly nodal congestion MSE by about 51% versus the window-mean benchmark. It beats the benchmark in all 60 months. This is reconstruction.
- The old approach (SVD "modes" of fitted congestion, Fama–MacBeth premia on 3 modes) found no priced mode beyond a MW-weighted market factor. The market factor's mean is positive: about $0.08/MWh, t ≈ 4–5. Physical and statistical SVD bases were nearly identical. The user found SVD modes hard to justify and wants direct, interpretable network exposures instead.
- Many constraint IDs that bind in a delivery month were never seen in its window. That part of congestion is not captured by B.
- Only nodes priced in every window hour are estimated, so some paths (new or renamed nodes) drop out.

## Where to write
- Proposals: `agents/proposals/P<n>-<slug>.md`.
- Experiments: `agents/experiments/E<n>-<slug>/` containing `spec.md`, which is written BEFORE running and fixes the hypothesis, test and pass/fail threshold; `run.py`; `result.json`; and a short `notes.md`.
- Large outputs go in `work/agents/E<n>-<slug>/` (git-ignored). Small CSV/JSON results go in the experiment folder.
- Run Python with `.venv/bin/python` from the repo root. Use `OMP_NUM_THREADS=4`.

## Report format
Return the JSON your workflow schema asks for. Always include the claim in plain words, the key numbers with the file each came from, caveats, and whether you followed every standing rule.
