# Running record of important insights

The parent agent maintains this file. Every insight carries its evidence: a file path, or the reasoning behind it. Newest entries are at the bottom. Children: read it before you start, and do not rediscover these.

## I1. The network "fair value" built from past DA data is the trailing payoff average (identity)
Ridge B is fitted so that B·μ reproduces the window's hub-relative nodal MCC. So B·(window-mean μ) is the window-mean MCC, and a path's ex-ante network fair value equals its trailing average payoff.
- Evidence: correlation 0.9995; price-controlled slopes −0.102 vs −0.103 (`work/agents/scratch/p2-quant/rev1/primary_cm.csv`).
- Consequence: any ex-ante quantity built only from past DA data, with or without the network, carries the same information as the path's payoff history. Bucketing it by constraint type (persistence, area) is a time-series split in disguise. The time split fit as well (P2 rev1).

## I2. Reconstruction with realized shadow prices is a PTDF-accuracy check, not an economic finding (user, 2026-12-04)
With exact PTDFs and realized μ, FTR payoffs are replicated exactly; this is the DC-OPF identity.
- Window-B reconstruction R² ≈ 0.57 across paths, and ≈ 0 with node-shuffled B (`work/agents/scratch/p3-desk/rev1/`). This only says the estimated shift factors are informative.
- Use it as a one-line validation of B̂, never as the headline.

## I3. The object with economic content is the constraint excess return S_k − λ^A_k
- S_k is the realized DA congestion payment on constraint k over the class hours.
- λ^A_k is the price the monthly auction charged for exposure to k.
- If the auction and DA network models coincide, G_i·H = Σ_k e_ik (S_k − λ^A_k) + residual: an FTR is a portfolio of constraint bets with physical loadings.
- λ^A is set before delivery, so the mean of S_k − λ^A_k is a constraint-level premium or mispricing, and the factors are traded payoffs. Alpha tests are valid; see the user's screenshot discussion.
- The residual measures auction-vs-DA network-model mismatch, plus constraints unseen in the window.

## I4. The auction knows something the payoff history does not
Across paths, the auction price explains R² ≈ 0.27 of the realized payoff Y, while the trailing average explains ≈ −0.06 (`work/agents/scratch/p3-desk/rev1/monthly_class.csv`).
- Hypothesis: the auction's network model anticipates which constraints bind (planned outages, topology, new constraints).
- The auction publishes its binding constraints and marginal costs (`BindingConstraint_*.csv`, about 550–650 per class per month), now readable via `data_access.load_auction`.

## I5. Congestion churns; history cannot see new constraints
- About 25% of a month's |μ| mass sits on constraint IDs unseen in the 12-month window (11–43%).
- Only 37% of the top-20 constraints persist month to month.
- The top 20 carry 63% of the mass.
- A 12-month-stale B gives R² 0.25 against 0.55 for a fresh one.
- Sources: `work/agents/scratch/p1-engineer/concentration.csv`, `work/agents/scratch/p3-desk/rev1/placebo.csv`.

## I6. Same monitored line, same shift factors (physics validation)
- DA constraint IDs sharing a monitored branch have ridge B rows with median cosine 0.85, against 0.02 for different branches.
- A branch-family fallback cuts unseen mass from 25% to 15%. The R² gain is small: +0.014, t 0.91.
- Source: `work/agents/scratch/p1-engineer/rev1/cosine.csv`, `unseen_share.csv`.
- Monitored-device names also appear in the auction's BindingConstraint `DeviceName`. This is a possible bridge between the auction and DA constraint spaces.

## I7. Auction prices are over-dispersed relative to payoffs
- The slope of Y on P is below 1, so expensive paths lose and cheap paths win.
- Estimates disagree by definition: 0.78 (P2 probe), 0.88 (pooled), 0.97 (mean of monthly slopes). Reconcile before reporting.
- **Correction (round 2 skeptic):** Birge et al. (2018) is about virtual trading (DA vs RT), and Opgrand et al. (2022) is about PJM ARR supply and price levels. Neither reports a slope below 1. Treat the slope as our own estimate, not a literature result.

## I8. Earlier repo result to build on
- Fama–MacBeth premia on 3 SVD modes: none significant.
- MW-weighted market factor: mean ≈ $0.08/MWh, t ≈ 4–5 (`research/pricing-premia.csv`).
- Endpoint-excluded cross-fitting, Newey–West, and BH machinery already exist in `pricing.py`. Reuse them.

## I9. The auction's binding constraints bridge exactly to DA constraint IDs (round 2)
- MISO's auction `BindingConstraint` rows of type Nomogram have `DeviceName = '<DA Constraint_ID>:<name>'`. They carry 63–86% of auction marginal cost. Adding device-key matches for lines and transformers brings matched coverage to about 79% of auction MC mass (49% of rows). Flowgates do not match.
- Units and sign: `MarginalCost` is $/MW for the whole month and class product, always ≥ 0. DA μ is negative when a constraint binds (96.5% of |μ| mass), so the auction price in DA convention is **λ^A_k = −MC_k**.
- Sources: `work/agents/round2/skeptic/nomogram_bridge.csv`, `work/agents/round2/matcher/{coverage,units_sign_evidence}.json`.
- Consequence: λ^A can be **observed** rather than inferred. Inverting the auction nodal prices through ridge B attenuates λ to about 0.46–0.57 of the published MC, and premium signs flip with K and with the scale. Use the inversion only as a network-fit diagnostic.

## I10. The DA network describes the auction's prices, with a measurable mismatch (round 2 inverter)
- Regressing auction nodal prices on window DA exposures (top 200 constraints) fits held-out nodes with R² 0.97. The harder utility-block holdout gives 0.87.
- Path prices: e·λ̂ explains P with R² 0.70 cross-fitted. The rest is auction-vs-DA network-model mismatch.
- Source: `work/agents/round2/inverter/summ_select.log`, `select_k_block.log`, `analyze_K200.log`.

## I11. Where the auction's information beyond history comes from (answers I4)
**The auction's constraint list is mostly selected from DA history.**
- 62–77% of listed rows were seen in the window.
- Only 24–31% of nomogram rows bind in the delivery month (`work/agents/round2/skeptic/nomogram_bridge.csv`).

**It updates *which familiar devices* matter.** (Amended after E1: the round-2 top-N history benchmark had a bug. A correct top-N history list covers more realized mass on seen constraints than the auction does, 0.87 vs 0.58. On new IDs on known lines it ties history once list size is matched. The auction still beats the stale m−6 list on every category.)
- For new IDs on devices seen in the window, the auction lists the device for 38.5% of DA mass. Benchmarks: 28.6% for another month's list (placebo), 23.5% for a top-N history list, 7.7% for a random list. The auction beats the placebo with t = 3.1.

**It barely anticipates *wholly new devices*.**
- New devices carry 15% of DA mass. The auction lists 10.3% of it, against 7.8% for the placebo (t = 1.3).
- Source: `work/agents/round2/matcher/unseen_paired.csv`.
- Caveat: the placebo uses m+6 for early months, so it should be rerun past-only.

**At the constraint level, the auction adds a little beyond history.**
- In the encompassing regression, λ^A keeps a slope of 0.10–0.17 (t 2.4–3.7) beyond the window mean and last month (`work/agents/round2/designer/proto_fm_slopes.csv`).
- The auction under-weights last month: its loading on S_lag1 is 0.26, while realized S loads 0.45–0.50 on S_lag1.

## I12. Over-dispersion is constraint-level shrinkage plus selection (round 2)
**The price-to-payoff slope is the same for the auction and for history.**
- Realized S on λ^A has slope 0.54 (t 8). The history price has 0.48–0.52.

**On listed constraints, the realized share of price rises with how often the constraint bound in the window.**
- S/(−MC) goes 0.34 → 0.47 → 0.67.
- The share of rows with S = 0 falls 80% → 62% → 34%.
- Source: `work/agents/round2/skeptic/disc_sign.log`.

**So a negative "listed excess return" is largely selection.** The auction lists constraints because they bound recently, and many then don't bind. Any premium claim needs a placebo-listing control and conditioning on window binding frequency.

## I13. Market accounting: FTR profit comes from congestion the auction does not price (round 2, provisional)
- Totals over 2021–2024, 96 class-months: payoff Y = $736.0M, auction price P = $536.4M, target profit = $199.6M.
- Window-B payoff on window-seen constraints Σ X·S = $535.1M, about equal to P. This is a pooled coincidence, not an identity.
- So the market's profit roughly equals income from constraints outside the window/listed set, plus B drift.
- The point split ($181.8M "unseen", $18.3M drift) uses a delivery-month oracle B and is scale-dependent (c = 1 vs 1.27). Quote it only as a band.
- Consistent with the MISO IMM: FTR over- and under-funding come from constraint and outage modelling discrepancies between the auction and DA (Potomac SOM 2024; monthly FTR profit $0.20/MWh in 2023 and $0.16/MWh in 2024).
- Source: `work/agents/round2/designer/proto_x.csv`, `proto_lambda.csv`, `agents/round2/skeptic.md`.
- **Do not use:** a delivery-month calibration c (look-ahead), or "groups explain 67% of market profit variance" (an identity).

## I14. E1 results, 2021–2024, verified independently (`agents/experiments/E1-constraint-excess/`)

**Profit decomposition.** Kept-path target profit is $199.6M (all awards: $208.9M), split by constraint group:

| Constraint group | Target profit | t | Note |
|---|---|---|---|
| Seen in the window but not listed by the auction (λ = 0) | +$213.5M | 5.9 | Positive in 48/48 months. Payoff accounting: these are DA rents on constraints the auction priced at zero. |
| New contingency on a known line | +$34.1M | 4.3 | |
| Listed, sporadic | −$56.3M | −3.2 | A stale m−6 list loses as much, so this is a selection pattern, not proof of over-pricing. |
| Listed, regular | about −$14M | not significant | |
| Listed, persistent | about −$11M | not significant | |
| Residual (plug) | +$19.6M | | Grows in 2024. |

**Constraint-level forecasting.** Realized S regressed on the auction price, the history price and last month together gives slopes of 0.28 each, all significant. The auction adds information beyond history on the constraints it prices, but it is not dominant.

**Path alphas.** Adding the group factors raises mean |α| by 43%, so the alpha test fails. The factors are contemporaneous and noisy, so this is not pricing evidence either way.

**Open, potentially breakthrough question.** History (the window) already flags many of the unlisted-seen constraints. Is a path's ex-ante exposure to "historically binding but not in the latest published auction list" constraints a predictor of its profit? That would be tradable information and a real constraint-level mispricing. It is not tested yet. It must use the m−1 auction list, which is published before the auction for m, to stay ex ante.

## I15. E2: the ex-ante network factor model does not price FTR profits beyond price and history (verified; primary test FAILS)
This is a BARRA-style monthly cross-section of path profit on ex-ante loadings x_ig = Σ_{k∈g} e_ik λ^H_k / H. The groups come from the previous month's published auction list: LISTED, OMIT-RECENT, OMIT-OLD. The auction price is controlled. Source: `agents/experiments/E2-network-factor-model/tables/`.

**Primary test.** d = f_R − f_L = 0.096, t = 1.09 (needed 2.5).
- By half: 2021–22 t = 1.66; 2023–24 t = 0.01.
- In the joint model with a no-network time split: t = 0.66.
- What there is of d comes from f_L < 0 (−0.10, t −2.5): the selection pattern (I12), not omitted constraints earning a premium (f_R ≈ 0).

**Benchmarks.**
- The time split does about as well: mean cross-sectional R² is 0.134 vs 0.140 for the network model.
- Old-history loadings carry a negative premium: h_O −0.084, t −3.4; f_O −0.13, t −2.2.

**Out of sample.**
- R² ≈ −0.02 for every model.
- The network-extra quintile spread is +0.05 $/MWh/month, t 0.5, with an unstable sign.
- Cross-fitted mean |α| *rises* 5% (M0 → M1).

**Interpretation.** Combined with I13/I14: FTR holders earn their profit on congestion the auction leaves unpriced, but path exposure to recently omitted constraints, measurable before the auction, does not predict which paths earn it. The omitted-constraint income behaves like an unpredictable network-event payoff, not a stable premium. That is consistent with a market that is competitive at the path level.

**Missing pieces, per the auditor:**
- time-series betas;
- a GRS joint test;
- an errors-in-variables treatment;
- explicit portfolio weights and capacity;
- the 2025 holdout.

## Amendments from the final E1 tables (report stage, 2026-12-04)

**I12, binding-frequency part.**
- E1 `B_quintiles.csv` confirms that the auction-price ratio rises with binding frequency: pooled 0.04 → 0.17 → 0.24 → 0.43 → 0.64.
- The *history*-price ratio does **not** rise the same way: 59.5 → 3.4 → 1.6 → 1.2 → 0.87, on rows with a nonzero history price. For rarely binding constraints the history price is tiny, so a single payment dominates the ratio.
- So "both prices shrink alike" holds only for the regression slopes, and only roughly: E1 D gives auction 0.54 and history 0.80 alone, and about 0.28 each when entered jointly.
- The quintile check does not by itself separate auction over-pricing from regression to the mean. The selection argument rests on the m−6 placebo.

**I11, new devices.**
- The final E1 run gives N-dev listed share 0.12 (real) vs 0.05 (m−6 placebo), t 3.1. Round 2 gave 10.3% vs 7.8%, t 1.3.
- Absolute coverage is still small.
- The window ends at m−2, so this may be recency (a device that bound in m−1) rather than foresight. It is untested.

## I16. Network mapping (E3, exploratory, 2026-12-05)
- **Auction contingency codes are learnable.** Tier-1 rows map 916 codes to DA contingency text, with 99% purity.
- **More auction marginal cost links to exact DA IDs:** 80.3%, up from 68%, by matching branch plus contingency.
- **Most still-unmatched marginal cost is on devices DA never binds** (about 9.4% of MC): auction charges with no DA payout.
- **The ridge B is physically located on the right lines:**
  - Its extreme nodes sit in the constraint's own areas 7–10× more often than chance.
  - Nodes named after the constraint's stations sit at about the 91st–98th percentile of |B|.
  - The two ends of a line sit on opposite sides, with median 99.7th percentile exposure (28 lines).
- **Contingency text maps to known branches for only 30% of mass.** So a hierarchical line + contingency ridge is feasible, while an LODF-structured B is not.
- Details: `agents/experiments/E3-network-map/notes.md`.

## I17. E1 rerun with the new auction–DA linking (E1v2, 2026-12-05)
**Linking coverage.**
- Contingency codes learned point in time, plus line-level pricing for rows where only the branch matches, link **86% of auction marginal cost**, against 68% priced in E1.
- Attributed auction charge is $511.9M of the $536.4M actually paid (95%).
- With the hierarchical ridge B it is 98%.

**Group profits, 2021–24, $M.** Total profit is unchanged at $199.6M.

| Group | E1 | E1v2 |
|---|---:|---:|
| Listed (all four groups) | −67.4 | −146.0 |
| L-spor | −56.3 | −108.2 (t −5.0) |
| U-seen | +213.5 | +196.1 |
| Mismatch M | +19.6 | +117.5 |

**Why M moved.** In E1, about a quarter of the auction charge was unattributed and sat in M as a negative. That hid a large payoff residual: +$141.9M of DA congestion income not reproduced by B × S, such as new devices and B error.

**What did not change.**
- The selection reading holds. The m−6 placebo loses as much on L-spor: real − placebo +0.003, t 0.3.
- The fit check holds. Out-of-node R² 0.973; utility-area holdout 0.884 (new, saved); path R² 0.704.
- The hierarchical ridge barely changes groups (within $5M).

Details: `agents/experiments/E1v2-linked-auction/notes.md`.

## I18. M is mostly congestion on devices with no history (2026-12-06)
**Seen constraints, pooled.** Each listed group pooled with its unlisted twin (same window-activity bucket) nets about zero: +$42.7M, t 1.2, 2021–24. A zero auction price is a price, so L and U should be read together.

**Oracle-B attribution of the payoff residual (+$141.9M).** B is refit on the delivery month itself, cross-fitted across odd and even days:
- **Constraint IDs with no 12-month history:** +$89M (N-dev +63, about $16M every year, t 6.7).
- **Within-month episodes and estimation error:** +$53M.
- **Seen constraints:** −$0.0M.

**Ridge λ.** A 100× lower λ moves the payoff residual by $16M or less, so window shrinkage is not what M is. The base λ (1e4) is near the best path payoff fit.

**Story.** What history shows is priced about right. The money is in network events the past 12 months do not contain.

Details: `agents/experiments/E1v2-linked-auction/notes.md` §8.

## I19. Shuffled-B placebo: the map is needed for the pattern, not for the headline split (2026-12-07)
`shuffle_placebo.py` reruns the group dollars with B's node columns shuffled (within utility area, and across all nodes; 5 draws each). Groups, prices and awards are unchanged, so total profit stays $199.6M and only its split moves. The real run reproduces `A2_group_monthly_with_U_split.csv`. Table: `tables/P_shuffle_summary.csv`.

**What needs the real map.**
- Auction charge attributed: 95.4% with the real map; −11% to +9% shuffled across all nodes; 14% to 30% shuffled within area.
- DA payoff reproduced: 80.7% real; −5% to +27% shuffled.
- The listed/unlisted mirror (−153 / +196): shuffled, listed is −50 to +56 and unlisted −25 to +53, with no consistent pattern.

**What a scrambled map reproduces too (a tautology risk).** Pooled seen dollars land near zero (−48 to +37), and "unseen" (L-new + N-fam + M) takes most of the profit (+162 to +247). With a random map every constraint's attributed dollars are noise, so M absorbs the total. "Seen nets ~0, unseen takes ~80%" is therefore not evidence on its own.

**What carries the claim.** With the real map, seen constraints carry most of the charge and payoff: the residuals are small (payoff 142 against 540–770 shuffled; charge 24 against 380–590). Yet they net only +$42.7M. M is a small residual concentrated on devices with no history, not the large difference of two big numbers that a random map leaves.
