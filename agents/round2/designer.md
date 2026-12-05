# Round 2, Pricing designer: constraint excess-return factor model, spec and prototype

All code and outputs: `work/agents/round2/designer/` (called `D/` below). Run with `OMP_NUM_THREADS=4 .venv/bin/python`.
Data: delivery months 2021-01..2024-12 via `agents/data_access.py` only. No 2025, no existing file modified.
No lambda^A from other agents was used. I built my own from a new bridge (finding 1).

## 0. Headline findings (all from saved output)

1. **The auction names its constraints with the DA constraint ID.** About 25% of `BindingConstraint` rows (about 146 per class-month) have `DeviceName` of the form `"<Constraint_ID>:<DA constraint name>"`, e.g. `285892:FARGO-SHEYNNE FLO BISON-BUFFALO-JAMESTWN`. This is an exact key to `mu`/`window_exposures` IDs. Naive device-name matching to DA `Branch` strings is much worse: only about 17% of auction devices match any DA name (`D/proto_match.csv`), and the top auction marginal-cost constraints almost never match.
   - 85% of ID-matched auction constraints are in the 12-month window ID list (`D/proto_idmatch.csv`, `id_in_window`).
   - They carry 34% of the month's DA |S| mass, 45% of the window-ID |S| mass, and 44% of |X·S| mass.
   - Sign: auction MarginalCost is positive where DA S is negative. Define `lambda^A_k = -MarginalCost_k` (0 if absent), the same sign as S. Cross-sectional Spearman(MC, -S) = 0.57 on average (`D/proto_idmatch.csv`).
   - The other 75% of auction rows (`BWEC_CKT_PUTGT 1`, `FG1357 ...`, other flowgate-style names) have no known DA counterpart. This is the open mapping problem.
2. **Market net position X_k is diffuse, but the payoff is concentrated.** Over 96 class-months (`D/proto_x.csv`):
   - About 2,055 constraints have nonzero X. The effective number (participation ratio) is about 730.
   - The top 10 constraints hold only 4.9% of |X| mass and the top 50 hold 16%.
   - Yet the top 10 hold 64% of |X_k S_k| mass.
   - Across constraints, corr(X, S) is only 0.04, while corr(trailing-mean S, S) is 0.35. Position size says little about which constraints bind.
   - X is persistent month to month: corr(X_t, X_{t-1}) is about 0.51 (`D/proto_x_persist.csv`).
   - The market is net long congestion in the sense X_k·S̄_k > 0, which accounts for 90-91% of |X·S̄| mass (63-74% of |X| mass).
3. **Exact accounting of the market's profit** (sum over 96 class-months, $M, covered paths; `D/proto_x.csv`, `proto_lambda.csv`, `proto_oracle.csv`):
   - Total Y = 736.0, total price P = 536.4, profit Y-P = 199.6 (covered share of MW is 96.3%).
   - Network reconstruction with the window B: sum X_k S_k = 535.1, which is 73% of Y. That is almost exactly the total price paid, P = 536.4.
   - So **the aggregate profit equals the part of Y the window network cannot see**: Y - sum X S = 200.9.
   - The oracle split (B refitted on the delivery month itself, hindsight, accounting only) divides that 200.9 into:
     - unseen constraints, 181.8 (90%);
     - stale shift factors on seen constraints, 18.3 (9%);
     - oracle misfit, 0.8.
   - The unseen term is positive in 96 of 96 class-months. The unseen |S| share is 24.8%, matching I5.
   - Against the history price: sum X(S - S̄) = -186.5, sum X S̄ - P = +185.2 (the auction priced at 74% of the trailing-mean fair value; I1 says this is the trailing payoff average), and unseen+drift+misfit = +200.9. These sum to 199.6.
   - With the partial ID-matched lambda^A (lambda = 0 off the matched set):
     - sum X lambda = 402.3, which is 75% of P (monthly corr with P is 0.69);
     - sum X(S - lambda) = 132.8;
     - P - sum X lambda = 134.1 is the auction-side unmapped part.
     - Result: 199.6 = 132.8 (constraint premia, partial) + 200.9 (DA-side unseen/drift) - 134.1 (auction-side unmapped).
   - Within the constraint premia, on the matched set the realized payment is 247.8 against 402.3 priced (excess -154.5, so overpriced), while unmatched window constraints paid 287.2 against 0 priced. The unmatched half is not a mispricing. It is partly the missing mapping (the auction does price them through its other rows).
   - Month by month, profit tracks the seen-constraint surprise (corr(profit, sum X S - P) = 0.82) more than the unseen term (corr 0.62, sd 1.1M against 2.4M). The unseen term is a steady positive drift and the seen-constraint surprise is the volatile part. Profit is positive in 75% of class-months.
4. **Constraint-level over-dispersion is real and is a shrinkage, not an overreaction to the recent past.** Exposure-weighted Fama-MacBeth slopes (weights w_k = sum_i MW_i e_ik^2; Newey-West HAC with 3 lags, `pricing.hac_fit`; `D/proto_fm_slopes.csv`, `proto_recent.csv`; the weights make this a path-relevant average):

   | Regression | Slope on lambda^A | Slope on S̄ (12-month mean) | Slope on S_lag1 |
   |---|---|---|---|
   | S on lambda^A | 0.54 (t 8.1) | | |
   | S on S̄ | | 0.48-0.52 (t 8) | |
   | S on lambda^A + S̄ | 0.41-0.43 (t 6-7) | 0.25-0.32 | |
   | S on lambda^A + S̄ + S_lag1 | 0.10-0.17 (t 2.4-3.7) | 0.15-0.20 | 0.45-0.50 (t 10-12) |

   - Last month's congestion is the best predictor of S.
   - lambda^A loads on S̄ at 0.35-0.39 and on S_lag1 at only 0.26 (t about 14), so the auction under-weights last month relative to what predicts S. This is not overreaction. Caveat: the prompt auction closes before month m-1 ends, so it sees only part of S_lag1.
   - The auction keeps small but significant information beyond history (0.10-0.17, t 2.4-3.7). This is consistent with I4.
   - Expensive constraints are overpriced by about 1/0.54. This is a constraint-level shrinkage of lambda^A toward zero. It is partly regression to the mean, because lambda^A is selected as the auction's binding set. The history price S̄ has the same slope, 0.5.
   - Over-dispersion is therefore generic to churn (I5: only 37% of the top 20 persist). It does not require a special auction error.
   - Offset: the unlisted/unseen constraints pay more than priced (finding 3).
5. **Group factors are distinct and priced differently** (Layer A below; `D/proto_group_factor_means.csv`, $/MW-month, HAC t):

   | Group | Peak | Off-peak |
   |---|---|---|
   | A: constraints the auction lists (ID-matched) | -25.5 (t -4.4) | -23.3 (t -4.4) |
   | B: unlisted, top-50 by \|X S̄\| | +17.7 (t 7.0) | +23.4 (t 6.8) |
   | C: unlisted, rest | +28.6 (t 5.3) | +23.9 (t 5.3) |
   | Market per-MW profit (Y-P)/MW | +29.4 (t 3.5) | +36.6 (t 4.8) |

   - The groups are nearly uncorrelated with one another (|rho| ≤ 0.28).
   - The three groups explain 67% of the monthly market profit variance.
   - Caveat: B and C use lambda = 0, so their means are raw payoff, not excess, until the mapping is complete.

## 1. Notation and units (MISO, sign explicit)

- Hub-relative MCC_n,h = sum_k B[k,n] mu_kh. The reported shadow price mu is negative when binding in the usual direction, so S_k (class-hour sum of mu, $/MW-month) is mostly negative. B carries the compensating sign: e_ik S_k is the FTR payoff in the correct sign, with Y_i = sum_k e_ik S_k + u_i in $/MW for the class's hours.
- e_ik is the MW flow on constraint k per MW of source-to-sink transfer, in the binding-direction convention of S_k. Because B = -SF (hub-relative), e_ik = SF_k,source - SF_k,sink. So **X_k = sum_i MW_i e_ik is the net MW flow the whole cleared FTR portfolio would put on constraint k**, and X_k S_k is that portfolio's congestion revenue from k. All 33,577 prompt awards in a month are BUY obligations (PTP/OBL), so there is no netting of sells.
- Plain words: X_k is the market's net position on constraint k. It is large where more FTR MW push power across k than against it. The auction's own SFT (simultaneous feasibility) limits are constraints on X_k (the auction flow column is its analog).
- lambda^A_k = -MarginalCost_k for ID-matched rows (0 if absent). The ID-unmatched rows (75%) define a second price object v_i below.
- r_k = S_k - lambda^A_k. M_t = sum_i MW_i (class, covered paths). Per-MW market return is MKT_t = sum_i MW_i G_i H / M_t = (Y - P)/M in $/MW-month (not per MWh; divide by H for the repo's G).

## 2. Exact accounting (c)

Define by construction, per class-month:
- u_i = Y_i - sum_k e_ik S_k (DA-side residual).
- v_i = P_i - sum_k e_ik lambda^A_k (auction-side residual).

Then, exactly:

    sum_i MW_i (Y_i - P_i) = sum_k X_k (S_k - lambda^A_k)    [constraint premia]
                           + sum_i MW_i u_i                  [DA network mismatch: unseen + drift + misfit]
                           - sum_i MW_i v_i                  [auction network mismatch / unmapped]

Further split of the DA-side term, using the oracle B^O (ridge on month m's own hours, lambda scaled by hours/(12·730); hindsight, used only for accounting, and in-sample, so the oracle misfit is flattering):
- unseen = sum over k not in the window of X^O_k S_k;
- drift = sum over k in the window of (X^O_k - X^W_k) S_k, which is stale shift factors;
- misfit = sum_i MW_i (Y_i - sum_k e^O_ik S_k).

The three sum to sum_i MW_i u_i. The identity has zero numerical error (max abs 4.7e-9, `proto_oracle.py`).

Implementer notes:
- **Real work:** choose lambda^A to make the auction-side term small. Given E = path exposures (n_paths x K) and P, solve `lambda = argmin sum_i MW_i (P_i - e_i·lambda)^2 + ridge penalty`. Also fit through the auction's nodal phi: `-(phi_n - phi_hub) ≈ sum_k B[k,n] lambda_k` (the Route-A object).
- The ID-matched lambda gives the lower bound (75% of P). A joint solution should use the ID-matched rows as a prior or an anchor (fix lambda on matched rows, fit the rest by ridge on the unmatched).
- Report per class-month and pooled the three terms, their shares, and a decomposition of the premia term by group.
- Interpretation for I7: the average of the slope of S on lambda^A is below 1 (finding 4). Over-dispersion is first a shrinkage of lambda^A toward zero (constraint level). A separate test of overreaction to recent congestion finds the opposite (finding 4).

## 3. Traded constraint-group factors (a)

Groups partition the constraints in the window ID list (ex-ante known at the auction). Weights are written explicitly.

- **Layer A, market-position factors.** f_g,t = (1/M_t) sum_{k in g} X_k r_k,t. They sum to the seen-constraint market excess return. Each is the payoff of the cleared-market portfolio restricted to constraints in g, in $/MW-month. Realizable as a long/short portfolio of existing FTRs (the market's own paths, with the weights above).
- **Layer B, pure-exposure (Barra-style) factors.** For path i and group g define ex-ante exposure E_ig = sum_{k in g} e_ik p_k with p_k = lambda^A_k if k is auction-listed, else S̄_k (the 12-month class mean). Then sum_g E_ig is the network-implied price of the path. If within group S_k ≈ theta_g lambda_k, then Y_i ≈ sum_g E_ig theta_gt and G_i H ≈ sum_g E_ig (theta_gt - 1). Estimate f_gt = theta_gt - 1 each month by cross-sectional WLS of G_i H on {E_ig} (weights MW or sqrt MW), excluding endpoints as in section 4.
  - f_gt is then the return per $1 of auction-priced exposure to group g. This is the traded pure factor, and it captures I7 directly: theta_g < 1 means expensive exposure overpays.
- **Groups (all ex-ante):**
  1. Listed vs unlisted in the auction (`inauc`, built).
  2. Persistent vs transient: window binding frequency terciles (needs the window mu counts; not built), or the top-50 by |X S̄| (built: core50).
  3. Unseen in window: not a group of ex-ante exposures. It is the DA-side term in section 2.
  4. Owner area: parse the owner code from `Branch` `(LN/OWNER/...)` (built: OTP, AMIL, NSP, ALTW lead the realized X·S; `D/proto_group_owner.csv`).
  5. Sign of the market aggregate exposure: the sign of X_k S̄_k (long/short congestion).
  - Keep to 3-5 groups total, otherwise the pure-exposure matrix is poorly conditioned (the weighted constraint-level regressions already show correlated variables).
- Layer A is the one prototyped (finding 5). Layer B needs per-path E_ig: about 21k paths per class-month times 2,000 constraints, chunked at 4,000 paths (done for the weights in `D/proto_groups.py`).

## 4. Time-series alpha tests (b)

Reuse `pricing.py` machinery (`hac_fit`, `alpha_tests`, `premium_tests`, `fold`, `PAIRS`, `RANK`).
- **Cross-fitting.** For test paths in bucket pair (l, r), build every factor only from paths and constraint exposures with endpoints outside buckets {l, r}: X_k^{(-l,r)} = sum over non-excluded paths of MW e_ik in Layer A, and the pure-exposure cross-section fit on non-excluded paths in Layer B. This reproduces `pricing.factor_panel` (15 pair-excluded factor sets per month and class).
  - lambda^A and S are common to all paths, so they carry no endpoint contamination. Check this by omitting any constraint whose |e| is concentrated in the test path's own endpoints (top share), as a robustness variant.
- **Models** (path-class panel with at least 36 months; `profit_per_mwh` G is the dependent variable, factors converted to per MWh by H):
  - M0: MKT only (`market`);
  - M1: MKT + A-group factors (the 3 above);
  - M2: MKT + Layer-B group factors;
  - M3: MKT + the old SVD modes, as a benchmark (the existing `market+bounded` model).
- **Statistics:**
  - Mean |alpha|, median, RMS, share with p ≤ 0.10, and BH count (`alpha_tests` logic).
  - Add a joint test: the Gibbons-Ross-Shanken statistic on the factor-demeaned panel. N (~2,900 paths) greatly exceeds T = 48, so use the pair-bucket aggregation as in the repo or a Pesaran-Yamagata slope-averaged test in the cross-fitted design. State the dimension problem.
  - Premia: the HAC mean of each factor (`infer`), with BH adjustment across groups (done for the means in finding 5).
- **Pass criteria**, written before the run:
  - Group factors have a nonzero HAC mean at the BH 10% level.
  - M1 or M2 cuts mean |alpha| against M0 by at least 10%, and the BH count falls.
  - Sign stability across the 2021-22 and 2023-24 halves.
- **Prior expectation (negative result is possible):** I1 says S̄-based group splits are a time-split in disguise, and the SVD-mode version found no improvement (`research/pricing-alphas.csv`: market+bounded raises mean |alpha| from 0.306 to 0.328). The new element is that Layer A uses the auction's lambda.

## 5. Caveats

- ID-matched lambda is 25% of auction rows (75% of P when mapped through window exposures). Group A's negative excess return and group B/C's positive means mix real mispricing with the mapping gap. Run the same tests after Route A (phi-based lambda) is done.
- Ridge B shrinks exposures. Both X S and X lambda use the same B, so the comparison is like for like, but sum X S understates Y (73%), and some of the "unseen" term in the oracle split is shrinkage. The oracle misfit of 0.8 is in-sample.
- Covered paths are 96.3% of cleared MW. Paths with a node missing in the window or month are dropped (the same as pricing).
- Aggregate numbers are $ target payoffs, not cash. The covered set is the same across all tables.
- HAC t-statistics have only 48 monthly observations (3 lags).
- The sign and scale of lambda = -MC are checked only by rank correlation (0.57). The level relation (slope S on lambda = 0.54) is itself a result and cannot confirm the scale.
- The `proto_oracle.py` lambda scaling and node-intersection choices are my own. The oracle needs a sensitivity check before the 181.8 figure is quoted as final.

## 6. File index

- `D/proto_x.py` -> `proto_x.csv`, `X-<month>-<class>.npz` (the vector X, S, S̄, ids)
- `D/proto_match.py` -> `proto_match.csv` (naive name match, negative)
- `D/proto_idmatch.py` -> `proto_idmatch.csv`, `proto_idmatch_pairs.csv`
- `D/proto_lambda.py` -> `proto_lambda.csv`, `constraint_panel.csv.gz`
- `D/proto_oracle.py` -> `proto_oracle.csv`
- `D/proto_groups.py` -> `proto_fm_slopes.csv`, `proto_group_*.csv`, `constraint_panel_w.csv.gz`
- `D/proto_recent.py` -> `proto_recent.csv`, `proto_x_persist.csv`
- `D/proto_factors.py` -> `proto_group_factors.csv`, `proto_group_factor_means.csv`

## 7. Suggested INSIGHTS entries (parent to add)

- **I9.** The auction's `DeviceName` embeds the DA Constraint_ID for about 25% of rows (about 75% of P through window exposures). This is an exact bridge, replacing name matching (`D/proto_idmatch.csv`).
- **I10.** In aggregate, the sum over window-seen constraints of X S equals the total price paid (535.1 against 536.4 $M). The market profit equals the unseen-constraint income plus stale-B drift (181.8 + 18.3 of 200.9, `D/proto_oracle.csv`).
- **I11.** Constraint-level over-dispersion: S on lambda^A has slope 0.54 (t 8). The auction under-weights last month's congestion, 0.26 against 0.45-0.50 for S (`D/proto_recent.csv`).

## 8. Discussion (after reading the inverter, matcher and skeptic reports)

### 8.1 What I checked
`D/discuss_check.py` -> `D/discuss_check.log` (D = `work/agents/round2/designer`). It uses only existing tables (inverter `excess_returns.csv`, my `constraint_panel_w.csv.gz`).

**Result: the inverter's lambda_A is about 0.55 of the published MarginalCost on the same constraints.** On the 4,849 matched rows of the inverter's 19,200, the regression of lambda_A on -MC has slope 0.155 (heavy tails), Spearman 0.56 (my own 0.57 was the same rank result), and sum(lambda_A)/sum(-MC) is 0.54 / 0.57 / 0.46 for persistent / regular / sporadic. The ridge inversion splits one constraint's price across collinear neighbours and shrinks it, so it carries about half the published level.

**Consequence for the persistent-vs-sporadic story.** S/price on the same persistent matched rows is 1.32 with the inverted lambda (looks under-priced), but 0.72 with the published MC (over-priced). Sporadic is over-priced under both (0.74 and 0.34). The sign of the persistent premium therefore depends on which lambda is used. This is the same reason the inverter's pooled premium flips with K and c. My own ID-matched table agrees with the MC version: for persistent rows (|S̄| above median) sum S / sum lambda = 0.52, low-history rows 0.23, never-seen rows 0.05, with binding rates 43% / 25% / 10%. The matcher's MC/T = 1.4 for persistent devices is the same fact (1/0.72 = 1.39).

### 8.2 Agree
- The DeviceName prefix is an exact DA-ID bridge (designer, inverter, matcher and skeptic found it independently; shares 25% of rows, 45-56% of |S| mass, 63-86% of MC on Nomogram rows). Sign: lambda = -MC (matcher: 96.5% of Peak |mu| mass is negative; my rank check). Units are $/MW per month-class (matcher: median MC/T 0.99, total 45.36M vs 45.44M).
- Unseen income is about 25% of realized congestion by two independent routes: inverter 25.5% of |S| mass unseen in the window, mine 181.8 of 736.0 $M of Y (24.7%). The inverter's shrinkage scale c = 1.27 matches my Y / sum(X S) = 736/535 = 1.375, so part of my "unseen" is B shrinkage. That is the likely cause of the inverter's +12 to +13 "mismatch", but I have not tested it.
- The matcher's device-level result and my group factors point the same way: listed names are over-priced (matcher -22.4M, 47 of 48 months; mine -25.5/-23.3 $/MW-month) and unlisted names pay (matcher +22.5M; mine +17.7 to +28.6).
- Skeptic's selection threat is real and now quantified: matcher finds 86% of MC mass on new listed devices sits on non-binding cells (MC/T = 7), and my panel shows 10% binding for never-seen matched rows. A negative excess on nomograms is partly mechanical, so every factor must be split by prior-window membership and persistence.
- Over-dispersion is a shrinkage, not overreaction: designer slope 0.54 (t 8), inverter encompassing b1 = 0.41 (t 8), both with history slopes about 0.4-0.5. The auction adds a little beyond history (inverter b2/b1 both significant, mine 0.10-0.17, matcher R2 0.129 -> 0.182).
- Skeptic's corrections to the literature (I7 mis-cites Birge et al.; Opgrand is a PJM ARR supply story) should go into INSIGHTS. I treat the "slope below 1" as our own result.

### 8.3 Disagree
1. **Inverter: "persistent constraints are under-priced by the auction, sporadic over-priced" as a candidate headline.** Only the sporadic half survives. With published MC the persistent half flips (S/MC 0.72, see 8.1), because the inverted lambda is about 0.55 of MC. Do not headline the pooled or persistent premium until lambda is anchored to MC for matched rows. The inverter's own doubts list the c-dependence, and this check shows the mechanism.
2. **Inverter: single-scale calibration c.** c = 1.27 is estimated on delivery-month realized data and is retrospective. It cannot repair the attenuation seen above, which differs by persistence group (0.54, 0.57, 0.46) and is not one scale.
3. **Skeptic: "the test partly compares DA history with itself."** True for which constraints are listed (the auction's set is selected from past DA binding), but not for the price level or for the new-ID part: the matcher finds 38.5% listed vs 28.6% placebo for unseen IDs on seen devices (t = 3.1), and my Fama-MacBeth shows lambda keeps 0.10-0.17 (t 2.4-3.7) beyond history and last month. Over-claiming either side is wrong. The right statement is "mostly history, plus a small, significant update, and little anticipation of wholly new devices (10.3% vs 7.8%, t = 1.3)".
4. **Matcher: "listed and unlisted offset almost exactly."** That holds for device-level T in $, not for the traded exposure. Weighted by market exposure, listed is -25.5 and unlisted is +17.7 and +28.6 $/MW-month, so the three do not cancel; the net equals the 199.6M profit. The offset is a coincidence of the unweighted sum and cannot be used as a no-premium result.
5. **Matcher and skeptic: use the matched device table as the pricing anchor.** Device-level S sums contingency IDs and matches only 49% of rows. For the model I keep the constraint-ID level (same level as B). Device matching is useful for the listed/unlisted label only.
6. **Skeptic: bridge coverage as a headline over 4 sample months.** Fine as a coverage statistic, but it measures MC mass, not payoff mass (63-86% of MC vs my 45% of window |S|). Report both.

### 8.4 How the four pieces combine
One model with three price layers and one accounting identity per class-month, all in $/MW with the repo sign (mu < 0 when binding; lambda = -MC).

1. **Exact layer (matcher + skeptic + designer).** For each ID-matched row, lambda^A_k = -MarginalCost_k, in the same constraint space as B. This is observed, not inferred. It covers about 25% of rows, 63-86% of MC mass, about 75% of P through window exposures (designer).
2. **Inferred layer (inverter).** Invert only the remainder: residual price phi_res = phi + B_matched lambda_matched, fit on non-matched window constraints (K about 200-400, ridge toward a history prior). Mark every number from it as "attributed", with the block-holdout R2 (0.87-0.89) as its quality bar. Nodal R2 of 0.97 is interpolation, not identification (inverter's own doubt).
3. **Unseen layer.** Constraints with no window history and no auction listing. This is the residual (about 25% of Y, mostly shrinkage-adjusted) and is reported, not modelled.

Accounting per class-month: Y = sum X S (seen) + unseen + drift; P = sum X lambda (exact) + sum X lambda (inferred) + unmapped. Profit = [constraint premia on exact + inferred] + [unseen] + [mismatch]. Three buckets, as the skeptic asks: bound in both, DA-only (unlisted), auction-only (listed, not binding).

Test: group factors f_g = sum_{k in g} X_k (S_k - lambda_k) / M, with groups fixed ex ante: (listed x persistence: persistent / regular / new-to-window), unlisted core-50, unlisted rest. The inverter's oriented excess and my f_g become the same object once lambda is the MC-anchored one. Then the cross-fitted alpha test (M0 MKT, M1 + groups, M2 + Layer B, M3 SVD benchmark) with the pass rules in section 4.

### 8.5 Recommended final design
1. **Anchor.** lambda = -MC for ID-matched rows; do not use the ridge value on those rows. Re-run my accounting (`proto_lambda.py`) with that lambda only to confirm 402.3 $M, then add the inferred layer on the rest.
2. **Inferred layer** from the inverter's code (`invert.py`, K = 200 and 400 as robustness) on phi_res. Compare, for the matched rows, inferred vs published as a standing validation (slope, Spearman; today 0.155 and 0.56). Where the inferred layer is attenuated by group, report the group ratio rather than one c.
3. **Factors**: the five groups above, plus a split by "in prior-window DA set". Months are the sample (48; HAC 3 lags and a block bootstrap, per skeptic). Leave-top-5-constraint-families-out (FORMAN TR12 and JOHN JCT-GRACE dominate, matcher). BH across a pre-registered family of about 6 factors.
4. **Alpha test** cross-fitted by month block; exclude endpoint-overlapping paths; use pair-bucket aggregation. Pass criteria unchanged: nonzero HAC mean at BH 10%, at least 10% cut in mean |alpha| vs M0, sign stability across 2021-22 and 2023-24. Prior: a negative result is likely (I1 and the SVD-mode result), and it is publishable as such.
5. **Sensitivity items before quoting any dollar split:** the oracle 181.8/18.3 split (lambda scale, node set), c from window-only data, Peak vs Off-peak, and the 3.5% positive-mu mass (matcher) and 18 anomalous Direction rows (skeptic).
6. **Record**: add I9 (DeviceName bridge), I10 (seen payoff = price paid), I11 (shrinkage over-dispersion), I12 (the inverted lambda is about 0.55 of MC, so premium signs depend on the lambda source), and the literature corrections to INSIGHTS.

### 8.6 Biggest risk
The pricing object, lambda^A, is observed for only 25% of rows and inferred for the rest, and the inferred part is attenuated by a group-dependent factor (0.46-0.57 of published MC). Every premium sign (pooled, persistent) can flip with that choice, so group "alpha" or "excess return" results risk being artifacts of the inversion rather than market mispricing. The mitigation is the MC-anchored design above, with the inferred layer always reported separately and validated against the published MC on matched rows.
