# Round 2 report: constraint matcher (route b)

Code and outputs: `work/agents/round2/matcher/` (run order: `build_match.py`, `analysis.py`, `paired.py`, `excess.py`, `contingency.py`; helpers in `common.py`; diagnostics in `diag_sign*.py`). All inputs through `agents/data_access.py`, delivery months 2021-01..2024-12, window months back to 2020-01, no 2025 data.

Definitions used below. S = signed sum of DA shadow price mu over the class hours of month m, $/MW. Mass M = sum of |mu| over those hours. T = -S (see sign finding). MC = auction MarginalCost. Constraint congestion excess X = T - MC (positive: DA congestion exceeded what the auction charged). In the task's convention r = S - lambda^A with lambda^A = -MC, so r = -X.

## (1) Units and sign of MarginalCost

- **Units: $/MW for the whole month and class, the same unit as S.** For auction-listed devices that bind in DA, the median of MC/T is 0.99 (`units_sign_evidence.json`, `median_MC_over_T_binding_cells`). The per-hour reading (MC against S/H, H = 368 or 376) gives a median ratio of about 577 for exact-ID rows (`diag_sign.py`, printed in session; not saved to JSON). Total matched MC is 45.36M against total DA T of 45.44M, a ratio of 0.998 (`contingency.py` output; `excess_groups.csv` sums). The per-class check is not diagnostic: Peak MC correlates 0.356 with Peak-hours T and 0.358 with Off-peak-hours T, because the two classes' congestion is almost the same (`units_sign_evidence.json`).
- **Sign: MC is always positive (min 0.09). DA mu is negative when a constraint binds.** 96.5% of the Peak |mu| mass over 2021-2024 is on negative values (`da_share_of_abs_mu_mass_negative_peak`). So lambda^A in the DA mu convention is -MC.
- **Direction does not flip the sign.** The 13,678 exact-ID rows are all "From-To"; 89% of those with nonzero S have S<0 (`diag_sign.py`). For device-matched rows, negative mu carries 99.0% of mass for From-To rows and 90.4% for To-From rows (`diag_sign2.py`). Direction is therefore an orientation label, not a sign switch. I could not confirm a sign for the 3.5% positive-mu mass. Treat that as unresolved (reverse flow or relief). An independent check of the sign through the phi-versus-B fit belongs to route (a).
- **Auction MC resembles the window-mean more than realized.** On cells where the device binds in DA, corr(MC, T realized) = 0.50 and corr(MC, window-mean T) = 0.72. Over all listed cells the figures are 0.36 and 0.50 (`units_sign_evidence.json`). In an OLS of T on MC and window-mean T over listed cells, b_MC = 0.20, b_window = 0.47, R2 = 0.182. R2 is 0.129 with MC alone and 0.144 with the window mean alone. MC therefore adds 3.8 R2 points beyond history, and history adds 5.3 beyond MC.

## (2) Matching and coverage

Three levels, because the auction and DA name the same thing differently:
- **ID level (exact).** 14,033 Nomogram rows start with `NNN:` and that number is the DA Constraint_ID. 13,678 of them are found in the DA name table (355 are not). This gives the exact constraint including its contingency.
- **Device level.** Normalized auction DeviceName equals a key built from the DA Branch (`station device ckt` without the station; `station+device` for transformers). It is applied to Line and Transformer rows. 14,332 rows matched.
- **Device + contingency level: not achievable.** Auction contingencies are utility codes such as EE23369; DA gives words. The code appears inside a matched DA constraint name for only 6.6% of non-base rows (`contingency.json`). The base-case flag does not discriminate either. Auction BASE CASE rows correlate 0.14 with DA base-case IDs and 0.43 with DA contingent IDs (`contingency.py`). Contingency identity is available only through the Nomogram IDs.

Coverage of 57,207 auction rows (48 months, both classes), from `coverage.json` and `auction_match_coverage_by_type.csv`:

| | rows | share of rows matched | share of MC mass matched |
|---|---|---|---|
| All | 57,207 | 49.0% | 78.7% |
| Nomogram (ID level) | 17,007 | 80.4% | 85.7% |
| Line (device level) | 21,854 | 52.3% | 65.5% |
| Transformer (device level) | 17,668 | 16.4% | 38.4% |
| Flowgate (numeric IDs, e.g. 1063) | 678 | 0% | 0% |

Unmatched rows sit on devices whose station name appears in none of the DA constraint names for 2020-2024. In a check of the top 300 unmatched Line/Transformer devices by MC, only 4 had a loose substring hit in DA, and the station name was found for 15% (`ex7.py`). So the match rate mostly reflects devices that never bind in DA, not a failure of the key. Some of the shortfall may still be naming mismatch, which I cannot tell apart.

Coverage of realized DA mass (sum |mu|, 96 month-class cells, `coverage.json`):
- Constraint ID listed exactly by the auction: **34.1%**.
- Device (branch family) listed by the auction: **49.4%**.
- Device listed in the auction of another month (placebo, m-6): 37.3%.
- Top-N history devices by window mass (N equal to the auction list size): 24.8%.

Only 26% of auction-listed device cells (6,996 of 27,208) bind in DA that month (`units_sign_evidence.json`).

## (3) KEY QUESTION: does the auction anticipate constraints that history cannot see?

Partition of DA |mu| mass by the 12-month window (months m-13..m-2): A = ID seen; B = ID unseen but its device seen; C = device unseen. Shares of mass in A/B/C are 74.4%, 10.4%, 15.2% (`unseen_summary.csv`). The table shows the share of each partition's DA mass whose device the auction listed (`unseen_paired.csv`; 48 months; t-statistics use Newey-West lag 3 on the monthly difference).

| Partition | Auction list | Placebo list (other month) | Top-N history | Random list (same size) | Auction minus placebo (t) | Auction minus random (t) |
|---|---|---|---|---|---|---|
| A: ID seen | 58.9% | 44.6% | 30.1% | 7.7% | +13.2 pp (5.5) | +50.7 pp (23) |
| B: ID unseen, device seen | 38.5% | 28.6% | 23.5% | 7.7% | +9.3 pp (3.1) | +31.9 pp (14) |
| C: device unseen | 10.3% | 7.8% | 0 by construction | 7.7% | +3.6 pp (1.3) | +4.0 pp (2.3) |
| All ID-unseen (B+C) | 21.8% | 16.3% | 9.5% | 7.7% | +6.5 pp (3.5) | +16.1 pp (11) |

Counting IDs instead of mass: 20.0% of ID-unseen binding IDs sit on an auction-listed device, against 13.9% for the placebo list (`unseen_paired.csv`).

Answer in plain words:
- **For constraint IDs new to history but on a familiar device, the auction does carry information.** It lists the device for 38.5% of that mass. That beats a random list (7.7%), the stale-list placebo (28.6%) and the top-N history list (23.5%). The device-level fallback (I6) is therefore a real route to coverage.
- **For genuinely new devices (15% of DA mass), the auction anticipates close to nothing.** It lists 10.3% of that mass against 7.8% for the placebo and 7.7% for random. The gain over the placebo is not significant (t = 1.3).
- The pattern holds by class and by year (`unseen_summary_by_class_year.csv`). The auction-listed share of partition C mass by year is 6% (2021), 15% (2022), 13% (2023) and 8% (2024).
- Listing is a lower bound, because unmatched auction rows (21% of MC mass, about half of the rows) cannot be assigned to a DA device. The auction's list is also dominated by devices already known from history: 58.9% of seen mass is listed against 38.5% for B, so it is mostly a persistence list plus partial updating.

## (4) Device-level excess return, first look

Cells are (month, class, device family). A cell is included if the auction listed the device (matched rows) or the device bound in DA. 43,044 cells, of which 27,208 are listed. For unlisted cells MC = 0. Table from `excess_groups.csv`; t-statistics use Newey-West lag 3 on 48 monthly sums of X ($/MW). **X is a pure reconstruction of realized DA congestion against the auction's published price; it is not a forecast or a premium estimate**, and listed devices are selected by the auction's own model.

| Group | cells | sum T ($M) | sum MC ($M) | mean X per cell | months with X>0 (of 48) | t |
|---|---|---|---|---|---|---|
| Listed | 27,208 | 22.93 | 45.36 | -824 | 1 | -5.4 |
| Not listed, DA-binding | 15,836 | 22.51 | 0 | +1,422 | 48 | +10.6 |
| Listed, new device (0/12 months) | 8,899 | 0.83 | 5.79 | -557 | 0 | -8.6 |
| Listed, occasional (1-5/12) | 12,785 | 7.30 | 18.84 | -903 | 2 | -4.9 |
| Listed, persistent (>=6/12) | 5,524 | 14.79 | 20.72 | -1,074 | 8 | -3.0 |
| Not listed, new | 6,065 | 6.42 | 0 | +1,058 | 48 | +8.2 |
| Not listed, occasional | 7,056 | 10.70 | 0 | +1,516 | 48 | +9.5 |
| Not listed, persistent | 2,715 | 5.40 | 0 | +1,987 | 48 | +8.5 |

Observations:
- **Overpriced where the auction names a constraint, underpriced where it does not, and the two net to zero.** Total X is +22.51M for unlisted devices and -22.43M for listed ones. Matched MC (45.36M) equals total DA T (45.44M). The sign is stable: X<0 on listed devices in 47 of 48 months and X>0 on unlisted devices in 48 of 48. If matched MC is scaled up for the 21% unmatched mass, the auction's total MC is about 1.27 times DA T (`contingency.py`).
- **The auction's total is right; its allocation across devices is not.** A constraint-factor model that treats lambda^A as the price of each listed constraint will see large negative r on listed names and large positive r on unlisted names. The unlisted positive part is only partly real. It includes congestion that the auction prices through other constraints on the same network (the allocation problem route (a) addresses), plus any matching failures.
- **Listed-but-new devices are mostly false alarms.** Only 7.8% of listed new-device cells bind in DA; 86.4% of their MC mass sits on cells with no DA binding. The persistent devices bind 62.7% of the time (`listed_hit_rates_by_persistence.csv`). The ratio MC/T is 7.0 for new devices, 2.6 for occasional and 1.4 for persistent ones, so the over-pricing falls with persistence.
- **Area (ControlArea / Branch owner).** Listed X is negative in every area. It is strongest for MEC (t -6.2), ALTW (-5.8) and CONS (-6.4), and weak for WAUE (-1.6) and AMIL (-1.8). Unlisted X is positive in every area, led by WAUE, OTP and the "other" group. The ControlArea label of the auction agrees with the DA Branch owner area in 87.9% of listed non-tie cells. Heavy tails dominate: for unlisted devices the top 20 families carry 26% of X (named: John Junction-Grace, FORMAN TR12, TEKAMAH, OVERX 345 XFMR).
- Device type: Line -278, Nomogram -1,405, Transformer -280 per cell. This simply follows the size of the constraint.

## Files

- `work/agents/round2/matcher/matched.csv`: the matched device-family table (27,208 listed cells with S, M, window mean, MC, X, persistence, area).
- `work/agents/round2/matcher/matched_rows.csv`: the 57,207 auction rows with match level, DA IDs and device family.
- Summaries: `unseen_summary.csv`, `unseen_paired.csv`, `unseen_summary_by_class_year.csv`, `excess_groups.csv`, `units_sign_evidence.json`, `coverage.json`, `contingency.json`, `listed_hit_rates_by_persistence.csv`.

## Caveats and open issues

- Matching coverage is limited: 49% of rows and 79% of MC mass. Unlisted DA mass is a ceiling on the auction's miss, not a measurement of it.
- The sign convention rests on the DA reporting negative mu when binding (96.5% of mass). The 3.5% positive mass is not explained.
- Distinct DA constraint IDs on one device are summed in the device-level S. This bundles contingencies; it is not the constraint-level object I3 describes.
- The unseen-share baselines are not forecasts: DA mass is realized, and the auction list is the one visible before delivery. The comparison is valid as an information test, but its placebo (m-6 or m+6 for early months) may be a weak control for slowly varying devices.
- Flowgates (678 rows, 1.2% of rows but 100% unmatched) and the "SO_MW_Transfer" interface rows could not be matched.
- Standing rules: followed (holdout untouched, only `data_access.py` used, no existing files modified).

## Discussion (after reading the inverter, designer and skeptic reports)

Checks run for this section (small, ad hoc, read-only on the other agents' outputs; code inline, not saved as scripts):
- Per month-class, designer `proto_oracle.csv` joined with `proto_x.csv`: Y / sum X S_window and the oracle "unseen" share of Y against the unseen |S| share.
- Inverter `calibration_c.csv` joined with designer `proto_oracle.csv`: the ridge scale c against the unseen |S| share.

### What I agree with
- **Aggregate accounting agrees across three independent routes.** My matched MC (45.36M) equals total DA T (45.44M). The designer's sum X S over seen constraints (535.1M) equals the price paid P (536.4M), pooled ratio 0.998 (my join of proto_oracle.csv, XS_W/P). Same finding at two levels: the auction prices the seen set right in total, and profit comes from somewhere else.
- **Listed-overpriced / unlisted-underpriced is the same fact in the designer's and my tables.** Designer: matched set realized 247.8M vs priced 402.3M, unmatched window constraints paid 287.2M against 0 priced. Mine: listed X -22.4M, unlisted DA-binding X +22.5M. Different weights (path exposure vs unweighted device cells) but the same sign and near-offset.
- **Persistence gradient agrees between inverter and me.** Inverter: mean|S| / mean|lambda/c| = 0.29 sporadic, 0.73 regular, 1.34 persistent. Mine: MC/T = 7.0 new, 2.6 occasional, 1.4 persistent. These are the same ratio read from opposite ends. The "sporadic over-priced, persistent under-priced" pattern is therefore replicated by an independent (published MarginalCost, no inversion) route. This is the one finding supported by three methods.
- **The auction's list is mostly a persistence list plus partial updating.** Skeptic: 62-77% of nomogram rows seen in the window. Mine: 58.9% of seen mass listed against 38.5% for the ID-unseen / device-seen group. Designer: the auction under-weights last month (0.26 vs 0.45-0.50).
- **Sign: lambda^A = -MC** (designer Spearman 0.57 with -S; my 96.5% negative mass; skeptic's Direction check). Three weak checks that point the same way; still not a dictionary entry.
- **Skeptic's selection threat is the right framing for my result.** Listed devices are selected by the auction, so X < 0 on listed cells is partly mechanical (a non-binding listed constraint has S = 0 and MC > 0). My 86.4% non-binding MC mass on new listed devices is that effect. Splitting by prior-window membership (which I did via persistence) is the correct control.

### What I disagree with or want qualified
1. **Inverter: "ridge shrinkage makes B about 1.27x too small" is confounded with unseen constraints.** `calib.py` regresses realized nodal class-sums on B'S_all, where realized nodal MCC contains every constraint, including those outside the window. Those unseen constraints carry about 25% of |S| mass (inverter's own 25.5%, designer's 24.8%). The implied scale 1/(1 - unseen share) has mean 1.346 against c mean 1.278 (my join, 96 month-classes), so the level of c is about what unseen mass alone would give. The month-by-month correlation is only 0.22, so it is not a clean identity, but c cannot be read as pure ridge shrinkage. Consequence: the inverter's calibrated premium r_or = sign(lambda)(S - lambda/c) divides lambda by a number that includes unseen income. That is likely why the pooled premium moves from -1,091 (K=200) to -127 (K=400).
2. **Designer's 181.8M "unseen" is probably real, but the oracle split cannot be separated from ridge shrinkage by the evidence given.** Evidence for real: oracle unseen / Y averages 0.254 against unseen |S| share 0.248, correlation 0.77 across 96 month-classes, and Y / sum X S_window is uncorrelated with the unseen share (-0.02) while its median is 1.36. Evidence against a clean split: the ratio Y / sum X S_window has mean 1.63 and a max of 19.3, so a few months are dominated by tiny denominators. The 0.77 correlation is partly mechanical, because the unseen share enters both. Report 181.8M as an upper-bound-style attribution until a held-out-month B calibration is done.
3. **Designer and inverter treat the ID-matched 25% as the anchor; the evidence supports a wider anchor.** The ID-prefix nomograms are 25% of rows but my device-key matching adds Line (65.5% of MC mass) and Transformer (38.4%), reaching 49% of rows and 78.7% of MC mass (`coverage.json`). Skeptic reaches 68-85% of MC with ID plus a Line key, in line with mine. The designer's "75% of P" and my 78.7% of MC mass are close, but the designer's unmatched 287.2M "paid against 0 priced" overstates the miss: 21% of MC mass is still unmatched in my table, and Flowgate (100% unmatched) and transfer interfaces are structurally unmatched. Use nomogram-ID plus Line/Transformer device keys with an explicit `match_level` field.
4. **Matching level matters for the "unseen" test (I5), which the others do not run.** The inverter's table drops unseen constraints; the designer notes their income but does not test whether the auction lists them. My paired test does: for ID-unseen but device-seen mass the auction beats the placebo (38.5% vs 28.6%, t = 3.1); for device-new mass it does not (10.3% vs 7.8%, t = 1.3). This answers I4/I5: the auction does not anticipate truly new constraints. It does refresh among familiar devices. Neither the inverter's nor the designer's tables can show this, so it should be in the final design as the I5 result.
5. **Inverter's persistent premium is +523 (t 2.2) at K=200, but my unweighted persistent-device X is -1,074 (t -3.0).** The sign differs. Reason: different weighting and object. Mine is device-family cells with the auction's own MC, so S minus MC on persistent listed devices (MC/T = 1.4, auction over-prices). The inverter's is inverted lambda through B on top-200 window constraints divided by c, ratio mean|S|/mean|lambda/c| = 1.34 (auction under-prices). Both can hold if the inverted lambda understates the published MC on persistent nomograms (inversion is ridge-shrunk toward zero) or if the families aggregate several IDs. This is a real contradiction that the final design must resolve with the published MC on the ID-matched rows, which is a cleaner price than the inverted one. I could not close it within the time: I did not test on the same constraint set. State it as unresolved.
6. **Skeptic: "constraint excess return test partly compares DA history with itself."** True for nomograms, but my paired result shows the auction contains something history does not for ID-unseen / device-seen mass. Keep the claim as "the list is mostly history plus partial updating", not "nothing beyond history".
7. **Skeptic's key-churn figure (29% of keys, 49% of devices persist) supports using device families, not (device, direction, contingency) keys, as the unit of exposure aggregation.** I would not use constraint-ID level factors for the alpha test.
8. **Designer: Layer B pure-exposure factors with theta_g - 1 regressions are the right richer step, but p_k = S-bar for unlisted constraints re-introduces I1** (the path price becomes trailing average again). Keep listing status and persistence as the grouping variable, but report that Layer B on S-bar-priced groups is a time-split in disguise.

### How the four pieces combine into one model and test
One accounting identity, three data layers.
1. **Price layer (what the auction charged).** For each (month, class): lambda^A_k = -MC on the matched rows (nomogram ID, Line, Transformer; `match_level` recorded). For unmatched rows and for unlisted constraints, an inverted lambda from the nodal phi fit (the inverter's route (a), restricted to the unmatched remainder, with the nomogram/Line rows fixed as anchors). The anchor removes the ridge ambiguity, and the phi fit reports how much of the auction's nodal field the anchored set explains.
2. **Payoff layer (what realized).** Path payoff Y = sum_k e_ik S_k over seen constraints + sum over unseen constraints + stale-B drift (designer's oracle split, qualified by the confound in point 1 above).
3. **Excess return by ex-ante group.** r_g = sum_{k in g} X_k (S_k - lambda^A_k) / M for groups listed (by auction) x persistence (window binding frequency) x nomogram vs other, plus an unlisted group. Persistence and listing are all known at the auction date. This is the designer's Layer A, using the matcher's listing table and the inverter's persistence labels.
4. **Tests.** (i) Group premia with Newey-West across 48 months, BH over the pre-registered 6-9 groups, sign stability across halves (all four agents' pooled tables disagree on level, agree on sign by persistence). (ii) Alpha test M0 (MKT) vs M1 (MKT + group factors), cross-fitted by endpoint exclusion, pass criteria set before the run. (iii) Information test for I5: the paired listed-share test of ID-unseen mass. (iv) Decomposition: seen premium + unlisted/unseen income + mismatch with the c-calibration replaced by a window-only held-out calibration.

### Recommended final design
- Price anchor: published MC with sign -MC on matched rows; match_level in {nomogram_id, line_key, transformer_key, unmatched}; report matched share of MC mass for all 48 months (not only my 4 sample months per skeptic).
- Unit: (month, class, device family), with the ID-level S only for nomograms. Constraint-ID factors are not used because of churn.
- Scale: do not use the inverter's c. Calibrate B scale on a held-out window month (B is fit on the 12 window months, calibrate on the month before the delivery month) so the calibration contains no unseen-delivery information. If a held-out calibration gives c near 1, the 1.27 was the unseen income; if near 1.27, it is ridge shrinkage.
- Groups (pre-registered in config): listed x {persistent, regular, sporadic} plus unlisted-seen, unlisted-new. Maximum 7 groups.
- Primary headline: the persistence gradient of S/MC (3 independent routes agree), and the I5 result (the auction refreshes among familiar devices but not new ones). Secondary: pooled premium, shown only with its dependence on K and c.
- Reports: alpha test as above with a negative result allowed; the I1 prior says S-bar-priced groups add nothing.

### Biggest risk
The matched-price anchor selection bias: listed constraints are chosen by the auction partly from the same DA history the window uses, so S - MC on listed constraints is negative by construction when a listed constraint does not bind, and positive on the unlisted by the symmetry. The offset (-22.4M / +22.5M) can be read as pure selection rather than mispricing. Only the persistence gradient survives that reading if it holds at fixed binding probability, and no agent has run that control (bind-probability-matched comparison). Second risk: the unresolved inverter/matcher sign conflict on persistent devices (point 5).
