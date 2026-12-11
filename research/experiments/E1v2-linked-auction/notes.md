# E1v2: E1 rerun with the new auction–DA linking (2026-12-05)

E1v2 reruns E1 (`../E1-constraint-excess/`, frozen spec `../E1-constraint-excess/spec.md`, verified 2026-12-04) on 2021-01..2024-12.

**What is unchanged from E1:**
- groups;
- the 2025 lock;
- the frozen thresholds;
- the window ridge B (λ = 1e4, window m−13..m−2).

**What changes:** only how auction rows are linked to DA constraints, plus two additions (a split of the mismatch row, and a block-holdout fit check), plus one sensitivity (a hierarchical ridge B). E1 is kept as is for comparison.

**Commands** (logs in `logs/`):
- `OMP_NUM_THREADS=4 .venv/bin/python research/experiments/E1v2-linked-auction/run.py`: primary, ridge B.
- `... run.py --hier`: sensitivity, hierarchical B; outputs in `hier/`.
- `... extra_figures.py`: figures L1 and L2.

## 1. The two datasets, and what has to be linked

**DA binding constraints** (`data/<year>_da_bc_HIST.csv`, 2020–2024):
- One row per constraint-hour: Market Date, Hour, Constraint_ID, Constraint Name, Branch Name (Type / From CA / To CA), Contingency Description, Shadow Price (negative when binding).
- A constraint is a monitored element plus a contingency. Example: ID 396264, "PRES - TIBB 138 FLO ASTER - COMMODORE 345", branch `PRES PRES_TIBB_1558 A (LN/AMIL/AMIL)`, contingency "ASTER - COMMODORE 345".
- The same line under different contingencies has different IDs, and IDs are sometimes renumbered (396264 → 4871933632).

**Auction binding constraints** (MarketResults, BindingConstraint table, monthly prompt auction, by class):
- One row per constraint binding in the auction's simultaneous feasibility test. Columns: DeviceName, DeviceType (Line / Transformer / Nomogram / Flowgate), ControlArea, Direction, Limit, Flow, Contingency (an auction code such as `MEC34112`, or `BASE CASE`), MarginalCost ($/MW for the month, ≥ 0).
- 58,142 rows over 2020-12..2024-12 (`work/experiments/E3/auction_rows.pkl`; E3 step01 log).
- About 596 rows per auction class-month on average (`tables/coverage_by_month.csv`).
- For a binding row Flow = Limit. A constraint below its limit has a zero shadow price and is not published.
- The auction prices a path as Σ_k SF_k(path) × MC_k. In DA sign, λ^A_k = −MC_k.

## 2. Linking procedure (lib.auction_listing, lib.CodeBook)

Each auction row of class c in auction month m is linked in this order.

1. **Tier 1.** DeviceName is `<digits>:<name>` and the digits are the DA Constraint_ID: an exact link. Example: `334112:RAUN-FT_CAL FLO BEAVERCRFBC-GIMES`, contingency `MEC34112`, MC $3,475.78.

2. **Exact (new in E1v2).** The device matches a DA branch, and the row's contingency code maps to the DA contingency description of an ID on that branch.
   - **The code dictionary (CodeBook)** is learned from Tier-1 rows, which carry both the DA ID and the auction code. Each code is mapped to the modal DA contingency text of the linked IDs.
   - **Over the full 2020-12..2024-12 sample** (E3 step03): 916 codes, median purity 1.0, 99% of codes with purity ≥ 0.8. `BASE CASE` ↔ DA `ACTUAL`. Table: `../E3-network-map/tables/auction_contingency_code_to_DA.csv`.
   - **In E1v2 the dictionary is point in time:** auction files of months ≤ m only, with the DA names known at m. That is why the exact share grows over time.
   - **Device matching** uses the E1 device keys (normalised DeviceName against DA branch/name keys, point-in-time names). For Nomogram/Flowgate rows such as `FG1973 RUSL_E_RUSL_S5 A EAOKE001` it also uses the element code (+ circuit).
   - **If several DA IDs match** (renumbered duplicates), the most recently seen ID is used.
   - Example: `PRES_TIBB_1558 A` (Line, AMIL→AMIL) under code `AMI34108` resolves to the PRES–TIBB ID with the matching contingency.

3. **Branch only (new in E1v2).** The device matches a DA branch but the contingency is not resolved. The MC is assigned to the branch family's representative ID: the in-window ID on that line with the largest window |μ| mass, the same ID E1 uses as the exposure fallback. If the family has no in-window ID, the most recently seen matched ID is used. This is a line-level price. It relies on same-line rows being similar (cosine ≈ 0.85, INSIGHTS I6).

4. **Not linked.** No device match.
   - E3 step05 finds that about 9.4 points of total MC are on devices that never appear in any 2020–24 DA name: auction charges with no DA payout.
   - About 1.5 points are numbered flowgates.
   - About 2.3 points are DA devices named differently, mostly transformers.

λ^A_k = −Σ MC over the rows linked to k. As in E1, every branch family touched by a linked row is "listed".

### Link status as share of auction marginal cost
Mean over the 96 class-months; `tables/L1_link_status_mc_share_by_year.csv`, figure `figures/L1_link_status.png`.

| | 2021 | 2022 | 2023 | 2024 | All |
|---|---:|---:|---:|---:|---:|
| Tier 1 | 0.714 | 0.701 | 0.681 | 0.624 | 0.680 |
| Exact (branch + contingency) | 0.037 | 0.064 | 0.104 | 0.146 | 0.088 |
| Branch only | 0.107 | 0.099 | 0.070 | 0.101 | 0.094 |
| Not linked | 0.142 | 0.136 | 0.144 | 0.128 | 0.138 |

- The linked share is 0.862, against 0.795 "listed" and 0.680 priced in E1.
- Rows per class-month: 146 Tier-1, 63 exact, 85 branch-only, of 596.
- The full-sample (not point-in-time) dictionary in E3 gives 11.9% exact.

### Does the linking attribute the right charge?
`tables/A_mismatch_split_by_year_M.csv`.

Over kept paths, 2021–24: **attributed auction charge Σ_i MW_i Σ_k e_ik λ^A_k = $511.9M, against the actual auction price paid, Σ MW·P = $536.4M (95.4%).**

| Year | Attributed charge ($M) | Actual charge ($M) | Share |
|---|---:|---:|---:|
| 2021 | 91.0 | 104.4 | 87.1% |
| 2022 | 187.9 | 197.2 | 95.2% |
| 2023 | 121.2 | 114.8 | 105.6% |
| 2024 | 111.8 | 119.9 | 93.2% |

PI diagnostic on 7 sample months × 2 classes (scratch, not saved as a table; reported only qualitatively): a path-level regression of P on Σ_k e_ik λ^A_k has R² 0.665 with E1v2 links against 0.632 with Tier-1 only.

## 3. Results, 2021–2024, kept paths (96.3% of awarded MW)

### (A) Profit by constraint group
$M from `tables/A_group_dollars_M.csv`; mean, t and share of months from `tables/A_group_factors.csv`, Pooled rows (NW 3 lags).

| Group | E1 v1 $M | **E1v2 $M** | E1v2 mean $/MWh | t | Months > 0 |
|---|---:|---:|---:|---:|---:|
| L-pers | −10.8 | **−16.1** | −0.0077 | −1.13 | 37.5% |
| L-reg | −13.6 | **−29.0** | −0.0127 | −2.47 | 25.0% |
| L-spor | −56.3 | **−108.2** | −0.0448 | −5.03 | 12.5% |
| U-seen | +213.5 | **+196.1** | +0.0873 | 5.76 | 100% |
| N-fam | +34.1 | **+32.2** | +0.0153 | 4.29 | 91.7% |
| L-new | +13.3 | **+7.3** | +0.0040 | 1.24 | 56.3% |
| M (mismatch) | +19.6 | **+117.5** | +0.0490 | 5.42 | 83.3% |
| Total | 199.6 | 199.6 | 0.0906 | 4.35 | 77.1% |

- Listed groups (L-pers + L-reg + L-spor + L-new) total −$146.0M in E1v2, against −$67.4M in E1.
- Peak/Off-peak (E1v2 $M): U-seen 96.5 / 99.6; L-spor −57.9 / −50.4; M 53.9 / 63.6.
- By year (E1v2, `tables/A_group_dollars_by_year_M.csv`):

| Year | L-pers | L-reg | L-spor | U-seen | N-fam | L-new | M | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2021 | 6.6 | 3.0 | −10.2 | 48.0 | 7.4 | 5.9 | 14.5 | 75.2 |
| 2022 | −15.1 | −16.4 | −38.3 | 72.7 | 12.4 | 1.2 | 34.1 | 50.7 |
| 2023 | −3.9 | −7.9 | −25.2 | 38.4 | 8.6 | 1.1 | 26.2 | 37.3 |
| 2024 | −3.8 | −7.7 | −34.6 | 37.1 | 3.8 | −1.0 | 42.7 | 36.5 |

### (A2) Mismatch split (new)
For each path, M_i = (Y_i − Σ_k e_ik S_k) − (P_i − Σ_k e_ik λ^A_k), summed over constraints with an exposure:
- **payoff residual:** DA congestion payoff not explained by B × S, e.g. new devices with no B row (N-dev, 13.2% of realized |S|) and B error;
- **minus the unattributed charge:** auction price not explained by the linked constraints.

`tables/A_mismatch_split_by_year_M.csv`, figure `figures/L2_mismatch_split.png`:

| Year | M | Payoff residual | Unattributed charge |
|---|---:|---:|---:|
| 2021 | 14.5 | 28.0 | 13.4 |
| 2022 | 34.1 | 43.5 | 9.4 |
| 2023 | 26.2 | 19.7 | −6.5 |
| 2024 | 42.7 | 50.8 | 8.1 |
| Total | 117.5 | 141.9 | 24.5 |

Interpretation:
- In E1 about a quarter of the auction charge was not attributed and sat inside M as a negative. It offset the positive payoff residual, which made M look small (+$19.6M).
- With 95% of the charge attributed, M (+$117.5M) mostly reflects DA congestion income that the window B × S does not reproduce.
- **The listed-group losses roughly doubled because the charges previously missing are now attributed to listed constraints.**

### (B1) Placebo list (m−6 auction, past only, 42 months)
`tables/B_placebo_groups.csv`, Pooled.

| Group | Real mean (t) | Placebo mean (t) | Real − placebo (t) |
|---|---|---|---|
| L-spor | −0.0467 (−4.68) | −0.0498 (−3.63) | +0.0032 (0.32) |
| L-reg | −0.0141 (−2.46) | −0.0282 (−2.32) | +0.0141 (1.38) |
| L-pers | −0.0098 (−1.40) | −0.0268 (−2.35) | +0.0169 (1.78) |
| U-seen | 0.0919 (5.55) | 0.1354 (5.15) | −0.0436 (−3.50) |
| L-new | | | +0.0066 (2.46) |

### (B2) Binding frequency
`tables/B_quintiles.csv`. These are auction-priced constraint-months (λ^A ≠ 0): 27,918 with E1v2 links, against 14,032 Tier-1 in E1. The pooled-quintile cut points [0, 4, 28, 113] hours collapse the bottom two quintiles, so there are 4 bins.

| Window binding hours | 0–3 | 4–27 | 28–112 | 113+ |
|---|---:|---:|---:|---:|
| n | 10,974 | 5,619 | 5,727 | 5,598 |
| Realized payment / auction price (pooled) | 0.098 | 0.184 | 0.279 | 0.604 |
| Share with zero payment | 91.2% | 87.0% | 76.6% | 48.4% |
| History-price pooled ratio (rows with λ^H ≠ 0) | 55.1 | 3.65 | 1.52 | 0.90 |

### (C) Share of realized |S| on a listed device
`tables/C_listing_shares.csv`, 42 months.

| | Real | Placebo m−6 | Top-N history | Top-N history, matched N | Random |
|---|---:|---:|---:|---:|---:|
| Seen in window | 0.612 | 0.463 | 0.876 | 0.827 | 0.231 |
| N-fam | 0.437 | 0.321 | 0.543 | 0.433 | 0.244 |
| N-dev | 0.149 | 0.052 | 0 | 0 | 0 |

Real minus placebo: seen +0.150 (t 6.04), N-fam +0.116 (t 4.38), N-dev +0.097 (t 3.80).

### (D) Constraint-level Fama–MacBeth
`tables/D_fama_macbeth.csv`, Pooled; auction-priced constraint-months with exposure, weights |X_k|.

| | Alone | All three |
|---|---|---|
| Auction price | 0.532 (t 8.69) | 0.294 (t 6.49) |
| History price | 0.798 (t 5.31) | 0.266 (t 4.03) |
| S(m−2) | 0.492 (t 6.75) | 0.258 (t 4.31) |

### (F) Path alpha test (exploratory)
`tables/F_alpha_summary.csv`. 5,499 paths; mean |α| goes from 0.370 to 0.558 (+51%). **Fail**; the selection-on-future-presence caveat from E1 applies.

### Waterfall, 2024-06 Peak
`tables/G4_waterfall_data.csv`, figure G4. Top path AMIL.CCG_2.AZ → AMIL.CIPS.AZ (218 MW):
- Palmyra XFMR_1 FLO Maywood–Herleman (L-spor) contributes +$78.8/MW.
- Other listed constraints take back about $64/MW.
- The mismatch is +$34.1/MW; profit is $80.2/MW.

The second path (ALTW.MRES_1.AZ → ALTW.MRES): constraint terms sum to +$141.4/MW against a profit of $2.1/MW, so the mismatch is −$139.3/MW. Near-identical nodes make it sensitive to B error.

## 4. Fit check (E): what it is and how

The question is whether the window B looks like the network the auction priced with. B is estimated only from DA data in m−13..m−2. The auction publishes a clearing price φ_n for every node (by class). In a DC-OPF the hub-relative nodal price (DA sign) should equal Σ_k SF_k(n) × (auction shadow price of k). If B has the right geometry, some vector of constraint prices λ̂ should reproduce φ from B.

Procedure (`lib.nodal_fit`), for each (m, c), 96 cases:
1. Take y_n = −(φ_n − φ_hub) for the nodes in B (about 2,000).
2. Take X = the B rows of the 200 constraints with the most window |μ| mass, transposed to nodes × 200.
3. Fit a ridge regression of y on X across nodes, with penalty 0.01 × mean diagonal of XᵀX and no intercept. The coefficients λ̂ are implied auction constraint prices.
4. **Hold out nodes.** In 5 folds by a hash of the node name, fit on 4/5 of nodes and predict the rest. Out-of-node R² = **0.973** (mean; fold 0 alone 0.971, median 0.976).
5. **Harder: hold out whole utility areas.** In 5 folds by a hash of the name prefix (e.g. `AMIL.`), all nodes of an area are predicted from other areas. R² = **0.884** (mean; median 0.893). This is new in E1v2 and replaces the round-2 figure of 0.87.
6. **Path prices.** Predicted path price = predicted sink − source (cross-fitted). MW-weighted R² against the actual award clearing price = **0.704** (mean over class-months; median 0.723). Auction nodal prices reproduce award prices to $0.005.

Source: `tables/E_summary.csv`, `tables/E_nodal_fit.csv`. The hierarchical B gives 0.973 / 0.886 / 0.703 (`hier/tables/E_summary.csv`).

What it shows, and what it does not:
- B is estimated from DA data and φ comes from the auction, so this is an independent check of B's geometry.
- It is contemporaneous: φ is the auction outcome. It is not a forecast. λ̂ is never used for premia.
- Path R² is lower than node R² because traded paths mostly connect nearby nodes. Their common price cancels, leaving a small, noisy difference.

### Physical cross-check (E3)
`../E3-network-map/notes.md`, `logs/step08.log`, `logs/step09.log`; windows 2021-06, 2022-06, 2023-06, 2024-06.
- **Area check.** The 10 most positive and 10 most negative nodes of a constraint's B row lie in that constraint's own control areas (from the DA Branch field) 29% (internal lines) / 35% (tie lines) of the time, against 4.8% / 6.4% by chance. Mass-weighted: 41% / 39%, against 3.9% / 3.7%.
- **Station check.** Pricing nodes whose names match the constraint's station names sit at the 91st percentile of |B| (98th mass-weighted; 1,467 constraint-months).
- **Two-end check.** For 28 lines with two distinct mapped end stations (114 constraint-months), the exposure of a transfer from one end to the other is at the median 99.7th percentile of random same-area node pairs. The two ends have opposite signs in 81% of cases, and that exposure is 89% of the B row's range.

## 5. Sensitivity: hierarchical ridge B (`--hier`)
B_k = F_line(k) + D_k: a shared line row F (penalty 1e4) plus a contingency deviation D (penalty 1e5); families are point-in-time branch families. New IDs on a known line use F directly.

Results are almost unchanged (`hier/tables/A_group_dollars_M.csv`, $M):

| | L-pers | L-reg | L-spor | U-seen | N-fam | L-new | M |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hierarchical | −15.9 | −28.5 | −112.4 | +199.6 | +31.9 | +4.4 | +120.6 |

- Path reconstruction R² 0.367 vs 0.340.
- Attributed charge 98.3% vs 95.4%.

The penalties are a choice, not tuned.

## 6. Caveats
- The decomposition is accounting: it shows where profit came from, not what was predictable.
- Branch-only links price a line-level row, not the exact contingency.
- The mismatch is large: payoff residual +$141.9M. B × S does not reproduce new-device congestion or all of the existing congestion.
- B2 now pools exact and branch-linked prices with Tier-1; 4 bins, not 5.
- The alpha test selects paths on future presence.
- The 2025 holdout was not run.

## 7. Fit-check benchmark (added at report stage)
`fit_benchmark.py` reruns the fit with deliberately wrong B. Seeds are fixed by month. Output: `tables/E_benchmark.csv` and `tables/E_benchmark_monthly.csv`. Values are means over the 96 class-months.

| B used | Node R² | Area R² | Path R² |
|---|---:|---:|---:|
| Real B | 0.973 | 0.884 | 0.704 |
| Node columns shuffled within each utility area | 0.403 | −0.059 | −2.108 |
| Node columns shuffled across all nodes | −0.138 | −0.215 | −1.851 |

So the high fit needs the within-area geography that B estimates from DA data.

Figures for the attribution paper come from `report/attribution/make_figures.py`, which reads only saved tables.

## 8. Where M comes from: oracle-B attribution and ridge-λ sweep (follow-up, 2026-12-06)
Script `m_oracle.py`, log `logs/m_oracle.log`, 2021–24 only (lock verified). Tables:
- `tables/M_oracle_summary.csv`, by λ
- `tables/M_oracle_groups_by_lambda.csv`
- `tables/M_oracle_base_tstats.csv`
- `tables/M_oracle_base_by_year.csv`
- the three `*_monthly.csv` files

**Method.** For each delivery month, an "oracle" B is fitted by the same ridge on the month's own DA hours. This is attribution only, not a forecast. Per path, exactly:

payoff residual = (Y − Ymcc) + (Ymcc − e^O·S) + Σ_g Σ_{k∈g} (e^O − e^W)_k S_k

- Y − Ymcc is the data gap. It is 0: the award target equals the DA MCC difference.
- Ymcc − e^O·S is the oracle residual.
- The last term is the exposure change by group g.
- e^W = 0 for constraints with no window row, so the N-dev term is the full congestion the oracle assigns to devices with no window history.

The in-month oracle fits about 400 constraints on 720 hours, so it is an in-sample fit (payoff R² 1.000). A **cross-fitted** oracle avoids this: B is fitted on even days and applied to odd-day S, and the reverse. It is the headline.

**Base λ = 1e4, $M 2021–24:**

| Piece of the payoff residual (+141.9) | Cross-fitted | NW t | Months > 0 | In-sample oracle |
|---|---:|---:|---:|---:|
| N-dev: constraint IDs on lines with no window history | **+63.2** | 6.67 | 92% | +75.7 |
| L-new: new IDs listed by the auction, beyond line-row exposure | +20.6 | 3.79 | 69% | +28.0 |
| N-fam: new IDs on known lines, beyond line-row exposure | +5.6 | 0.81 | 54% | +12.3 |
| Seen constraints (L + U), exposure change window → month | **−0.0** | 0.09 | 54% | +24.0 (t 1.49) |
| Oracle residual (within-month variation and estimation error) | +52.6 | 7.62 | 98% | +2.0 |

M = payoff residual (141.9) − unattributed charge (24.5; t 1.56, not significant).

By year, the cross-fitted N-dev term is 16.5 / 15.9 / 15.2 / 15.6.

**λ sweep.** Values are for λ = 1e1 / 1e2 / 1e3 / 1e4 / 1e5. The same λ is used for the window and oracle B.

| | 1e1 | 1e2 | 1e3 | 1e4 | 1e5 |
|---|---:|---:|---:|---:|---:|
| Payoff residual | 141.2 | 126.1 | 128.9 | 141.9 | 157.2 |
| M | 109.7 | 105.9 | 110.9 | 117.5 | 122.2 |
| Charge attributed | 94% | 96% | 97% | 95% | 94% |
| Window payoff R² (path, MW-weighted, mean) | −1.62 | 0.27 | 0.56 | 0.60 | 0.57 |
| Profit path R² | −3.79 | −0.29 | 0.22 | 0.34 | 0.35 |
| Nodal fit, node / area / path | 0.972 / 0.874 / 0.691 | | | 0.973 / 0.884 / 0.704 | 0.977 / 0.901 / 0.740 |
| Cross-fitted N-dev | 73.5 | 69.2 | 66.5 | 63.2 | 59.0 |
| Cross-fitted oracle residual | 27.3 | 36.8 | 45.6 | 52.6 | 66.1 |
| Seen L+U groups, pooled | 34.1 | 40.9 | 43.9 | 42.7 | 44.9 |

At λ = 1e2 the shift factors are shrunk 100× less, and the payoff residual falls by only $16M. Shrinkage of the window B is therefore a small part of M. Shrinkage of the one-month oracle does matter for the size of the oracle-residual bucket (27–66).

**Reading.**
- On constraints that appear in the window, a B fitted on the delivery month gives the same payoff as the window B (cross-fitted −0.0).
- The payoff that B × S misses sits on constraint IDs without 12-month history (N-dev, L-new, N-fam): +89 cross-fitted, +116 in-sample.
- The rest sits within the month: +53 that a half-month B cannot carry to the other half, out of sample. This includes constraints binding only on a few days, and shrinkage.
- Together with the pooled-seen result (+$42.7M, t 1.2), the profit that is large and has a consistent sign is on devices and episodes that history does not show.
- Caveat: the per-group split of the oracle is unstable across λ for collinear groups (N-fam moves from −5 to +13). The pooled "new" vs "seen" split is stable.
