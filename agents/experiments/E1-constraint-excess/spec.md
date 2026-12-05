# E1: constraint excess-return factor model of MISO FTR profits (FROZEN SPEC, PI, 2026-12-04)

Written before any E1 run. Implementer: code exactly this. Where something is ambiguous, choose the simplest reading and record it in `notes.md`. Do not change thresholds after seeing results. Read `agents/INSIGHTS.md` (I1–I13) first.

## Plain-words model
- An FTR is a bundle of bets on transmission constraints. Path i's exposure to constraint k is its DA shift factor e_ik = B[k,sink] − B[k,source], taken from the pre-auction window.
- The auction charges for constraint k at its published marginal cost, λ^A_k = −MC_k in DA sign. A constraint the auction did not list is priced at zero.
- DA pays S_k = Σ_class hours μ_k,h.

So, per MW:

    Y_i − P_i  =  Σ_k e_ik (S_k − λ^A_k)   +   M_i
                  └ constraint excess returns ┘   └ network-model mismatch + new devices + B error

The constraint terms are grouped by kinds a practitioner understands. The results answer three questions:
- Which kinds of constraints earn money for FTR holders?
- Is that selection, or mispricing?
- Does the auction see new constraints coming?

## Sample and inputs (all via `agents/data_access.py`)
- **Months:** delivery months m = 2021-01 … 2024-12. Classes c ∈ {Peak, Off-peak}. Peak hours are `peak_mask` and Off-peak is the complement. H = number of class hours in m.
- **`run.py --final`** must refuse to run unless `FINAL_HOLDOUT=1`. With it, the run uses 2025-01 … 2025-12 instead. Only the parent runs `--final`.
- **Exposures:** `window_exposures(m)` gives B (ID × node), ids and nodes. Window binding stats per (window ID, class) come from the window months' μ: hours with μ ≠ 0 in that class, and active months (≥ 10 binding class hours in a window month).
- **Realized:** S_k,m,c for every DA constraint ID with μ ≠ 0 in month m and class c.
- **Auction:** `load_auction(m)`; use rows with Class == c.
  - **Tier 1 (priced):** `DeviceName` matches `^(\d+):`, the captured DA Constraint_ID. λ^A_k = −Σ MarginalCost over Tier-1 rows mapping to k.
  - **Listed device:** any row, of any tier, whose monitored device matches a DA constraint's branch family. Reuse the device-key function in `work/agents/round2/matcher/common.py` and `build_match.py`. Tier-1 IDs are listed by definition.
- **Branch family of a DA ID:** the key from `constraint_names()`'s `Branch` field, as in P1 rev1 (`work/agents/scratch/p1-engineer/rev1/`). Reuse that code.
- **Paths:** `load_awards(m)` rows of class c, aggregated by (Source, Sink): MW = Σ MW, and Y, P per MW. P = ClearingPrice (identical within a path) and Y = target_per_mw. Keep only paths with both endpoints in `nodes`. Report the share of MW kept.

## Constraint groups (ex ante: auction for m plus window ending m−2)
For each DA constraint ID k with S_k ≠ 0 in (m, c), or with λ^A_k ≠ 0:

| Group | Definition |
|---|---|
| L-pers | Listed, in window, active in ≥ 8 window months |
| L-reg | Listed, in window, active in 4–7 window months |
| L-spor | Listed, in window, active in ≤ 3 window months |
| U-seen | Not listed, in window |
| N-fam | Not in window, but its branch family has an ID in window ("new contingency on a known line") |
| N-dev | Not in window, family not in window ("new device") |
| L-new | Listed but not in window. Kept separate. |

**Exposure e_ik:**
- In-window IDs: the window B row.
- N-fam (and L-new with a known family): the B row of the family's in-window ID with the largest window |μ| mass. This is the same-line physics fallback, validated by I6.
- N-dev, and L-new without a known family: no exposure. Their payoff falls into M_i.

## Outputs
**(A) Market group factors** (traded: the MW-weighted market's profit from each group) per (m, c):

    F_g = Σ_i MW_i Σ_{k∈g} e_ik (S_k − λ^A_k)  /  (Σ_i MW_i · H)     [$/MWh]

plus F_M = the mismatch term, and the total, which must equal the MW-weighted mean of (Y − P)/H. Assert this to 1e-6.
- Report the mean over 48 months for each class and pooled, with Newey–West (3 lags) t-stats. Use `pricing.hac_fit` with a constant only. Also the share of months > 0.
- Apply BH across the 7 groups × 2 classes.
- Report the same table as dollar totals.

**(B) Selection control (key for the listed groups).**
- Rebuild the listing from a **placebo**: the auction for month m−6, past only, so m ≥ 2021-07 (42 months). Use its rows of class c to define "listed" and λ^A. Recompute F_g.
- Report real − placebo for each listed group, with HAC t-stats.
- Then a **binding-frequency-matched comparison.** On Tier-1 constraint-months, bin by window binding class-hours into quintiles, with cut points from the pooled 2021–2024 distribution of window hours. Report the following, all exposure-free and per constraint:
  - mean S/λ^A (realized share of price);
  - the share with S = 0;
  - the same ratio for a **history price** λ^H_k = window-mean S_k × (H_m / mean window H), which uses no auction information.

  This distinguishes "auction over-prices" from "any price based on past binding regresses to the mean".

**(C) Does the auction see constraints coming?** Shares of realized |S| mass in (m, c) that sit on a listed device, for:
- seen IDs;
- N-fam;
- N-dev.

Compare four lists: real; placebo (m−6, past only); top-N history (window top-N devices by |μ| mass, N = the number of distinct listed devices in m); random (the same number of devices drawn uniformly from all window devices, seed = int(YYYYMM)). Report means and paired HAC t-stats of real − placebo.

**(D) Constraint-level forecast comparison**, on Tier-1 constraint-months:

    S = a + b1·λ^A + b2·λ^H + b3·S_{m−2} + error

Run it as Fama–MacBeth monthly cross-sections, weighted by |X_k|, where X_k = Σ_i MW_i e_ik is the market's net position on k. Report slopes with NW t-stats. Also report univariate slopes and R².

**(E) Network fit diagnostic (I10).**
- Out-of-node R² of the auction's nodal prices on window B, with the top 200 constraints by window mass and ridge 0.01. Reuse `work/agents/round2/inverter/invert.py`, hash fold 0, mean over (m, c).
- Report only the R² and the path-price R² of e·λ̂. **Never use λ̂ for premia.**

**(F) Path alpha test (secondary, labelled exploratory).**
- Paths (class, source, sink) present in ≥ 24 of the 48 months.
- Endpoint buckets as in `pricing.fold`. For each path, compute factors excluding paths that share either endpoint bucket. Use the 15 bucket pairs, as in `pricing.factor_panel`.
- Model M0: G = α + β·MKT. Model M1: add the 7 F_g plus F_M. MKT = the endpoint-excluded MW-weighted mean of G.
- Report mean |α| for M0 and M1, the share of |α| t > 2 under BH 10%, and the median adjusted R² gain. Pass if mean |α| falls by ≥ 10%. A negative result is allowed and must be reported.

**(G) Figures**, saved as PNG with matplotlib in the venv:
1. A stacked bar of total 2021–2024 FTR profit ($M) by group, mismatch included, real listing.
2. Binding-frequency quintile vs S/price for the auction and history prices.
3. Shares listed for seen / N-fam / N-dev constraints under the real, placebo, history and random lists.
4. One waterfall (reuse `work/agents/scratch/p3-desk/rev1/waterfall.py`, with the minus signs fixed) showing a path's constraint excess returns e·(S − λ^A) for 2024-06 Peak, with the top 3 paths by MW.

## Files
- `agents/experiments/E1-constraint-excess/run.py`, a single entry point. It may import helpers from a sibling `lib.py`. Copy any needed round-2 code there; do not import from `work/`.
- Small tables go in `agents/experiments/E1-constraint-excess/tables/`, figures in `figures/`, and `result.json` holds the headline numbers with their table paths. `notes.md` records choices and deviations.
- Caches and large files go in `work/agents/E1/`.
- Runtime target: under 20 minutes. Run with `OMP_NUM_THREADS=4`.

## Honesty checks run.py must print and save
- The total identity: Σ_g F_g + F_M equals the MW-weighted mean profit, to 1e-6.
- Coverage: Tier-1 share of auction MC; listed share of auction MC; kept-MW share; share of S mass in each group.
- The 2025 lock is respected without `--final`.
