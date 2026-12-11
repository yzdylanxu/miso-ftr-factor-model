# E3: mapping auction constraints, DA constraints, lines and pricing nodes (exploratory, 2026-12-05)

This experiment is exploratory and has no frozen spec. Steps `step01..step10.py` run in order. Logs are in `logs/` and small tables in `tables/`; caches go to `work/experiments/E3/`. Inputs are pre-2025 only: auctions 2020-12..2024-12 via `data_access.load_auction`, and the DA bc reports for 2020–2024.

## Steps
1–2. Load all auction BindingConstraint rows (58,142) and the DA bc records (7,085 IDs; 2,932 monitored branches).
3. **Auction contingency dictionary.** Tier-1 rows carry both the DA ID and the auction contingency code. This gives 916 codes mapped to a DA contingency description (median purity 1.0; 99% of codes ≥0.8). `BASE CASE` corresponds to DA `ACTUAL`. Output: `tables/auction_contingency_code_to_DA.csv`.
4. **Resolve non-Tier-1 auction rows** by device key (the E1 helper) plus the learned contingency. Shares of auction marginal cost (`tables/auction_mc_share_by_link_status.csv`):
   - Tier-1: 68.4%
   - **exact branch + contingency: 11.9%** (so 80.3% is linked to a DA ID)
   - branch only: 8.0%
   - no match: 11.7%
5. Of the no-match MC, about 9.4 points are devices that never appear in any 2020–24 DA name: auction charges with no DA payout. About 2.3 points are DA devices named differently, mostly transformers.
6–7. **Station → pricing-node name matching** within the branch's control areas. 18% of branches have ≥1 station matched (14% of DA |μ| mass) and 7% have ≥2. Most substations have no pricing node.
8–9. **Physical validation of the ridge B**, on windows for 2021-06, 2022-06, 2023-06 and 2024-06:
   - The 10 most positive plus 10 most negative nodes of a constraint's B row sit in that constraint's own control areas 29–41% of the time, against 4–6% by chance.
   - Nodes named after the constraint's stations sit at the 91st percentile of |B| (98th mass-weighted).
   - For 28 lines with two distinct, mapped end stations (114 constraint-months), the end-to-end transfer exposure is at the median 99.7th percentile of random same-area pairs. The ends have opposite signs in 81% of cases, and that exposure is 89% of the row's range.
   - Step 8's "both ends" test (18th percentile) is superseded. It often matched both "ends" to the same station spelled two ways; step 9 fixes this.
10. **Contingency text → monitored branch.** 30% of DA |μ| mass maps, 4% is base case, and 67% is unmapped. Unmapped cases are mostly outaged 345 kV lines that never bind themselves, abbreviation mismatches, and generator outages.

## Implications
- E1 can price name-matched auction rows exactly for a further 11.9% of MC, instead of λ^A = 0.
- The U-seen inflation from unmatched rows is at most a few percent of MC. Most unmatched MC is on devices DA never binds, which shows up as a negative in E1's mismatch row.
- B is physically located on the right lines. This is independent evidence beyond the auction-price fit.
- A physics-structured B (monitored-line PTDF + LODF × outaged-line PTDF) is not feasible on public data, because outaged lines lack B rows. A hierarchical line + contingency ridge is the practical improvement.

## Caveats
- Names use the full 2020–24 record and are not point-in-time. That is fine for a mapping table, but a backtest must use as-of names.
- Station matching is a heuristic: 5-character prefixes within the same area.
- The two-end validation sample is small (28 lines).
