# Round 2 report: literature skeptic

Scope: prior work and known pitfalls for the "constraint excess return" model (r_k = S_k − λ^A_k). Light data glances only (4 months: 2021-06, 2022-03, 2023-07, 2024-10; no 2025). Scripts and outputs are in `work/agents/round2/skeptic/` (`glance.py`, `match.py`, `nomo.py`, `coverage.py`, `match_out.txt`, `nomogram_bridge.csv`, `bridge_coverage.csv`).

## 1. Bottom line for the team

1. **The auction's constraint list is mostly DA constraints in disguise.** In the auction's `BindingConstraint` file, 63–86% of the total marginal cost sits on rows with `DeviceType = Nomogram`. Their `DeviceName` is `"<DA Constraint_ID>:<DA constraint name>"`, for example `342618:FORMAN TR12 FLO WAHPETON-HANKINSON`, which is exactly the DA constraint ID 342618 in `constraint_names()`. MISO's own workshop slides say DA and RT constraints are added to the auction model as nomograms, chosen by total shadow price, binding hours and days bound. So route (b), matching names, has an exact key bridge for 76–86% of nomogram rows. It also means the auction is not a second, independent opinion on constraints (see I4 below).
2. **Bridge coverage (measured).** Combining the nomogram ID prefix with a crude branch-name match on `Line` rows covers 68–85% of auction marginal cost (40–50% of rows) in the four months (`bridge_coverage.csv`). Transformers and flowgates (numeric IDs like `6818`) did not match with my crude key. The residual 15–32% of marginal cost is unbridged, and that unbridged part is exactly where "auction knows something" could live.
3. **Most constraints the auction prices never realise.** Only 24–31% of nomogram rows (35–59% by marginal cost) also bind in the DA delivery month, while 62–77% of rows (73–89% by marginal cost) were seen in the 12-month window (`nomogram_bridge.csv`). So for many k, S_k = 0 and λ^A_k > 0. A constraint-by-constraint mean of S_k − λ^A_k will mostly be negative and carries a selection effect, because constraints enter the auction model because they bound before.
4. **The literature says the auction is mispriced in broad terms; nobody has done the constraint-level decomposition for MISO.** I found no paper that prices FTRs constraint-by-constraint against the auction's published binding-constraint marginal costs. The closest are Trieschman and Amin (2026, theory, toy network) and the MISO market monitor's own constraint-concentration remarks. This is novel ground, which also means no benchmark to calibrate against.

## 2. What the literature says (verified from abstracts or excerpts I fetched)

**Auction price vs realised value (over-dispersion and biases)**
- Bartholomew, Siddiqui, Marnay, Oren (2003, Electricity Journal 16(9), NYISO TCCs): TCCs "may sometimes be greatly over- or under-priced". Follow-up in Managerial Finance (2005) blames low liquidity and the mismatch between simultaneous-feasibility limits and actual flows. The HICSS 2005 paper on NY TCC auctions finds persistent inefficiency even allowing for risk aversion, and deliberately uses one-month, non-overlapping TCCs to avoid overlapping-observation problems.
- Adamson, Noe, Parker (2010, Energy Economics 32(4):771–778): NYISO, over 9,000 contracts from 2000. Early inefficiency that shrank as participants learned, except in the NYC/Long Island sub-region.
- Deng, Oren, Meliopoulos (2010, Energy Economics 32(4):779–785): even with perfect foresight of average rents, clearing prices depend on bid quantity caps, so prices can differ from realised value. Price discovery alone will not close the gap; reconfiguration auctions or secondary markets are needed. Relevance: the auction's marginal costs are LP duals of a bid-limited problem, not expectations.
- Olmstead (2018, Energy Journal 39(1)): Ontario. Clearing prices well below realised payouts, systematically; some evidence of better efficiency with three or more bidders.
- Leslie (2021, Energy Economics 93:105025): NYISO, 17 years. Financial traders earn profit mainly on less-liquid nodal TCCs, and prices converge across auction rounds.
- Opgrand, Preckel, Gotham, Liu (2022, Energy Journal 43(3):33–57): PJM. More FTR supply through the ARR process lowers auction prices; differences in ARR management help explain the gap between auction price and ex post value. Their explanation is a supply-side one, which is different from "the auction misprices constraints". Note: I could not confirm the paper uses the word "over-dispersion". Its stated result is the average gap (prices too low), not slope below one.
- Baltaduonis et al. (2017, J. Energy Markets 10(3)): persistent abnormal returns on CAISO CRRs (cited in Gauthier, Godin, Trudeau 2023; I did not open it).
- Gauthier, Godin, Trudeau (2023, Energy Economics 126:106945): FTR and futures prices are inconsistent in NYISO, PJM and ISO-NE. Implied loss prices are more volatile than realised ones.
- Parsons (2020, PJM CAPS memo): auction price too low is the main cause of the PJM congestion-revenue shortfall, documented across ISOs and time.
- Birge, Hortaçsu, Mercadal, Pavlin (2018, Energy Economics 75:518–533): this is about **virtual trading in MISO DA vs RT** and limits to arbitrage (capital, regulation). It is not an FTR-auction paper, so it is background for "premia persist in MISO", not for FTR dispersion. The insight file I7 cites it for FTR over-dispersion; I recommend correcting that.
- Not found: Opgrand or the others use a payoff-slope below 1 ("over-dispersion") as a stated finding. The abstracts I saw say prices are on average below payoffs. Our slope-of-Y-on-P below 1 is an empirical regularity of ours; treat it as our result, not a replicated literature result, until someone confirms it in the full text.

**Network-model mismatch and underfunding**
- Trieschman and Amin (2026, arXiv 2604.17586, PowerUp 2026): underfunding can arise structurally from auction vs DA network model differences even with no strategic bidding. They give a dual attribution to "transmission element-contingency constraints": constraints with a DA shadow price above zero and an FTR (auction) shadow price of zero are the underfunding sources. They also show that dual degeneracy makes shadow prices non-unique, so they use LP-based multiplier ranges. Toy network only; no real ISO decomposition. They report SPP 2024 TCR funding of 83% against a 90–100% target, and ERCOT fully funded with a uniform derate.
- MISO market monitor (Potomac Economics) 2024 State of the Market: FTR over- and underfunding "are caused by discrepancies between the modeling of transmission constraints and outages in the FTR auctions and the day-ahead market"; annual-auction topology is poor because TOs report outages late; MISO assumes an outage lasting over five days covers the whole season; monthly auctions have better topology but still price poorly because they are illiquid. IMM FTR profitability table (SOM 2024, Fig. 28): Monthly $0.20/MWh (2023) and $0.16/MWh (2024), total $154M and $133M; Annual −$0.03/MWh; MPMA $0.22 and $0.17. These are MISO-wide MW-weighted numbers, comparable in sign and order of magnitude to our market-factor premium (about $0.08/MWh, I8), but not the same weighting.
- Spring 2026 IMM quarterly report (outside our 2021–2024 sample): FTR shortfalls over $60M on $460M net obligations, more than half from 5 constraints, 3 of them hit by late-reported PJM outages. Illustrates the concentration and "bound in DA, absent in auction" mechanism, but it is not our data.
- MISO Knowledge Base KA-01198 (FTR funding): funding failures come from loopflow assumption changes, outages submitted too late for the FTR model or assumed in the auction but not implemented in DA, and model-update timing. Auction capability is reduced for loopflow.
- MISO Market Subcommittee (May 2026): fewer than 10% of TOs submit 90% or more of outages on time; about 40% submit fewer than 30% on time.
- MISO annual FTR workshop slides: the ARR/FTR model is a **bus-branch** model derived from the EMS node-breaker model, breakers at nominal status; flowgates enforced at or above 90% of TTC; external flowgates and M2M modelled as nomograms; DA and RT constraints are added as nomograms using shadow price, binding hours and binding days.

**Flowgate-level pricing**
- Flowgate rights (Chao and Peck) and constraint-by-constraint hedges are discussed in Kristiansen (2004 survey), which notes Hogan's argument that point-to-point obligation FTRs are the feasible instrument. This is a theoretical, not empirical, route: payoff = shadow price × shift factor × volume (his Eq. 5 for ERCOT TCRs). It matches our Y = Σ_k e_ik S_k structure.

## 3. MISO BindingConstraint definitions (manual plus checks on our data)

Source: MISO FTR MUI User Manual (v6.0, 2025) and the BPM 004 workshop slides; checks in `match_out.txt`, `glance.py` output.

| Field | Manual says | What our data shows (2022-03, 1,128 rows) |
|---|---|---|
| `MarginalCost` | "The clearing or shadow price of the binding constraint in $/MW" (round-level auction output) | Always ≥ 0 (min 0.09 in 2022-03; a few exact zeros in 2023-07). Median 191, max 98,520 $/MW. Per MW of the month-class product, not per MWh. Divide by class hours to compare with DA μ in $/MWh. Plausibility: 98,520 $/MW over about 350 peak hours is about $280/MWh. |
| `Direction` | Direction of flow on the component device, "FROM-TO" or "TO-FROM" | Flow sign agrees with it: To-From rows have Flow = −Limit (369 of 369); From-To rows have Flow = +Limit (741 of 759, 18 rows negative; unexplained). So Direction is the sign of the binding flow, and MarginalCost is the positive price on that directed limit. A branch can bind in both directions as two rows. |
| `Limit`, `Flow` | MW limit on the device | Flow = ±Limit in every row, so every published row is binding. |
| `Contingency` | Contingency case of the binding constraint | `BASE CASE` on 29% of rows but only 8% of marginal cost. Codes like `EE23369`, `OTP23100` for others. DA `Contingency Description` in `constraint_names()` is free text, so contingency codes cannot be matched by name. |
| `Class` | Peak or Off-peak where the constraint binds | Peak 582, Off-peak 546 rows. 44% of devices appear in both classes. |
| `DeviceType` | Line, Transformer, Flowgate, Nomogram | Nomogram 29% of rows but 76% of marginal cost in 2022-03; Line 18%; Transformer 4%; Flowgate 2%. |
| `Round`, `Violation`, `Description` | Round of the auction; "Softness allowed" in Description if soft | All `Round 1`; `Violation` all 0; `Description` empty. So no soft constraints or violations recorded in the sampled months. |

Caveats: I did not find the manual text on whether the DA side `μ` is also non-negative per directed constraint. Check the DA sign convention before differencing S_k and λ^A_k. If DA μ is signed per constraint ID and direction is encoded by the sign, auction rows need the same orientation.

## 4. The five most serious threats and how a careful study handles them

**T1. Identification of λ^A (what the auction price of a constraint is).**
- Problem: φ_n is a dual of a bid-limited SFT LP, so it reflects marginal bidders (Deng et al.), degenerate duals are non-unique (Trieschman and Amin), and the auction's shift factors are not our B̂. Regressing −(φ_n − φ_hub) on B̂ treats B̂ as the auction's PTDF. B̂ has errors (R² about 0.57 in reconstruction, I2), so the regression suffers attenuation and omitted constraints. About 2,100 constraints for 2,300 nodes is nearly exactly identified, so λ^A from route (a) is noise unless restricted or heavily regularised.
- Handling: prefer route (b): λ^A_k is the published MarginalCost (zero for non-binding rows), with no regression. Then test the bridge by comparing φ_n with Σ_k B̂[k,n] λ^A_k on the matched set; the R² of that check is a direct measure of network-model mismatch, not a nuisance. Report the share of auction marginal cost that is bridged (68–85% in my four months, per `bridge_coverage.csv`). Convert units carefully: λ^A in $/MW for the month-class, S_k = Σ hours μ_k in $/MW. Treat the 18 anomalous Flow signs and the "both directions" rows explicitly. Use an out-of-sample split for any regularisation choice.

**T2. Network-model mismatch (bus-branch, outages, nomograms, loopflow reductions).**
- Problem: the auction uses a bus-branch model with nominal breakers, outages known at auction time only, a reduced-capability rule for loopflow, and nomograms built from history; the DA uses a node-breaker model with actual outages. A gap Σ e_ik (S_k − λ^A_k) ≠ G·H is expected from model difference alone, so "excess return" and "model mismatch" cannot be separated by theory.
- Handling: define the residual as the mismatch term and report it. Separate three buckets with measured shares: bridged and bound in both; bound in DA only (S_k > 0, λ^A_k = 0); priced in auction only (λ^A_k > 0, S_k = 0). The middle bucket is Trieschman-Amin's underfunding signature. Add a covariate for planned-outage content if the outage reports in `data_acquired/` allow it (not checked). State plainly that no price premium can be claimed without the outage control.

**T3. Constraint identity churn.**
- Problem: only 29% of (Device, Direction, Contingency, Class) keys in a month appeared the previous month, and 49% of devices (2022 monthly means, `match_out.txt`). DA constraint IDs change too (I5). Transformers and flowgates did not match with my branch key. A constraint-level mean over 48 months is therefore an average over mostly different objects.
- Handling: define factors on stable groups chosen before looking at returns: owner area (`ControlArea`, node prefix), device type (Line, Transformer, Nomogram, Flowgate), persistence bucket from prior-window binding hours, and nomogram vs non-nomogram. Use the ID-prefix bridge for nomograms (exact) and branch-family grouping (I6) for lines. Keep the unbridged residual as its own factor. Freeze the key rules in configuration before estimating.

**T4. Multiple testing and heavy tails.**
- Problem: 1,000-plus constraints per month over 48 months, with a few giant values. Max marginal cost is 98,520 against a median of 191; the single largest row was 5% to 11% of a month's total marginal cost, and the top five were 11–28%. One constraint can create a "significant alpha". The IMM's 2026 example (over half of the shortfall from 5 constraints) shows the same concentration.
- Handling: pre-register a small family of group factors (single digits) and apply BH across that family only (`pricing.py` has BH and Newey-West). Leave-one-constraint-out and leave-top-5-out robustness. Winsorise at the constraint-month level only as a sensitivity check, since winsorising changes the payoff. Report the effective number of independent bets as months times groups, not constraints. Do not run per-constraint t-tests as a headline.

**T5. Overlapping paths and dependence.**
- Problem: tens of thousands of paths per month share a few dozen constraint exposures, so the cross-section has rank at most the number of active constraints. Peak and Off-peak legs share devices (44%). The 12-month windows for B̂ overlap in 11 of 12 months, so rolling estimates are serially dependent. One-month prompt products themselves do not overlap in delivery (as the NY TCC literature exploits).
- Handling: aggregate to constraint-group factor returns per month first, then run time-series tests with Newey-West or a block bootstrap by month (cluster by month, not by path). Use MW-weighted portfolios, as the repo already does for the market factor. Exclude endpoints when cross-fitting (existing `pricing.py` machinery). Note that rolling B̂ windows induce dependence in λ-independent quantities as well.

**Extra threat worth naming: look-ahead in the grouping.** Any group defined using realised S_k (such as "constraints that bound") is a post-selection factor. The nomogram-selection mechanism (T3, point 3 above) means auction constraints are partly chosen from past DA outcomes, so S_k − λ^A_k has a mechanical negative drift for non-binding nomograms. Report the factor returns split by whether the constraint was in the prior-window DA set.

## 5. How this changes the earlier insights

- I4 ("the auction knows something history does not") needs qualifying. At least 63–86% of auction marginal cost is on nomograms, and 73–89% of that nomogram cost is on constraints already seen in the 12-month window. The auction's R² of 0.27 for Y may largely be recent DA history plus outage knowledge, not a separate information source. Test by regressing Y on the nomogram-implied part of P and the non-nomogram part separately (not done here).
- I6 (monitored device in auction `DeviceName`) holds only for `Line` rows (46–55% matched with a crude key). Transformers and flowgates need other keys. The nomogram ID prefix is the stronger bridge.
- I7: the Birge et al. citation is about virtual trading, not FTR over-dispersion. Cite Bartholomew et al., Deng et al. and Olmstead for FTR price bias, and say the slope-below-one finding is ours.

## 6. Annotated bibliography

1. Opgrand, Preckel, Gotham, Liu (2022), Price Formation in Auctions for Financial Transmission Rights, Energy Journal 43(3):33–57. https://journals.sagepub.com/doi/abs/10.5547/01956574.43.3.jopg and https://ideas.repec.org/a/sae/enejou/v43y2022i3p33-57.html. PJM; supply via ARR drives auction price vs ex post value.
2. Birge, Hortaçsu, Mercadal, Pavlin (2018), Limits to arbitrage in electricity markets: a case study of MISO, Energy Economics 75:518–533. https://ideas.repec.org/a/eee/eneeco/v75y2018icp518-533.html. Virtual trading in MISO; not FTR.
3. Adamson, Noe, Parker (2010), Efficiency of FTR markets in centrally coordinated periodic auctions, Energy Economics 32(4):771–778. https://econpapers.repec.org/RePEc:eee:eneeco:v:32:y:2010:i:4:p:771-778. NYISO learning.
4. Deng, Oren, Meliopoulos (2010), The inherent inefficiency of simultaneously feasible FTR auctions, Energy Economics 32(4):779–785. https://www.sciencedirect.com/science/article/pii/S0140988310000216. Bid-quantity caps distort clearing prices.
5. Bartholomew, Siddiqui, Marnay, Oren (2003), The New York TCC market: is it truly working efficiently?, Electricity Journal 16(9):14–24. https://www.sciencedirect.com/science/article/abs/pii/S1040619003001398 (LBNL copy: https://eta-publications.lbl.gov/sites/default/files/lbnl-53220.pdf). Related: Siddiqui et al. (2005) Managerial Finance, https://oren.ieor.berkeley.edu/pubs/MF31-6-2005-SIDDIQUE1%20%2881%29.pdf.
6. Olmstead (2018), Ontario FTR auctions, Energy Journal 39(1):235–252. https://ideas.repec.org/a/aen/journl/ej39-1-olmstea.html.
7. Leslie (2021), Who benefits from ratepayer-funded auctions of transmission congestion contracts? Evidence from New York, Energy Economics 93:105025. https://www.sciencedirect.com/science/article/abs/pii/S0140988320303650.
8. Trieschman and Amin (2026), Structural Misalignment in Financial Transmission Rights, arXiv 2604.17586. https://arxiv.org/abs/2604.17586. Constraint-level attribution of underfunding by dual multipliers; toy network.
9. Gauthier, Godin, Trudeau (2023), Pricing inconsistency between futures and FTR markets in North America, Energy Economics 126:106945. https://www.sciencedirect.com/science/article/abs/pii/S0140988323004437.
10. Parsons (2020), Analysis of PJM ARR/FTR market design and reform options (PJM CAPS memo). https://www.pjm.com/-/media/DotCom/committees-groups/task-forces/afmtf/2020/20200429/20200429-item-08-analysis-of-pjm-arr-ftr-market-design-and-reform-options.ashx.
11. Potomac Economics, MISO 2024 State of the Market Report (FTR funding, outage reporting, profitability). https://potomaceconomics.com/wp-content/uploads/2025/06/2024-MISO-SOM_Report_Body_Final.pdf. 2025 report: https://cdn.misoenergy.org/20260701%20Markets%20Committee%20of%20the%20BOD%20Item%2004%20State%20of%20the%20Market%20Report765607.pdf. IMM Spring 2026 quarterly: https://www.potomaceconomics.com/wp-content/uploads/2026/07/2026-IMM-Quarterly-Report-Spring.pdf.
12. MISO Knowledge Base KA-01198, FTR Funding and Revenue Adequacy in MISO. https://help.misoenergy.org/knowledgebase/article/KA-01198/en-us.
13. MISO FTR Market Participant User's Manual v6.0 (report field definitions, including Marginal Cost in $/MW and Direction). https://cdn.misoenergy.org/MISO%20FTR_MUI_UserManual717821.pdf.
14. MISO annual FTR auction workshops (network model, nomograms from DA/RT constraints, flowgates at 90% of TTC). https://cdn.misoenergy.org/20230404%202023%20-%202024%20Annual%20FTR%20Workshop%20Presentation628378.pdf; ARR workshop (bus-branch model): https://cdn.misoenergy.org/20240304%20Annual%20ARR%20Allocation%20Workshop631926.pdf.
15. MISO Market Subcommittee, FTR-ARR Market Enhancements (MSC-2025-5), May 2026 (outage-reporting statistics). https://cdn.misoenergy.org/20260521%20MSC%20Item%2016%20FTR-ARR%20Market%20Enhancements%20(MSC-2025-5)758873.pdf.
16. Kristiansen (2004), Markets for Financial Transmission Rights (survey including flowgate rights). https://energystudiesreview.ca/article/download/467/447.
17. HICSS 2005, Efficiency of New York TCC auctions (uses one-month, non-overlapping TCCs). https://www.computer.org/csdl/proceedings-article/hicss/2005/22680059a/12OmNzXnNE0.

Not opened in full (only abstract or excerpt seen): Opgrand 2022, Olmstead, Leslie, Adamson et al., Baltaduonis et al. 2017 (J. Energy Markets 10(3), doi 10.21314/JEM.2017.163, cited via Opgrand's reference list). Birge et al. restricted full text.

## 7. Evidence table (source files)

| Number | Value | File |
|---|---|---|
| Nomogram share of auction marginal cost, 2021-06 / 2022-03 / 2023-07 / 2024-10 | 0.826 / 0.758 / 0.855 / 0.625 | `work/agents/round2/skeptic/nomogram_bridge.csv` |
| Nomogram rows whose ID parses and is found in `constraint_names()` | 0.800 / 0.746 / 0.860 / 0.757 | same |
| Nomogram rows bound in DA delivery month | 0.266 / 0.260 / 0.239 / 0.309 | same |
| Nomogram rows seen in 12-month window (months m−13..m−2) | 0.744 / 0.616 / 0.766 / 0.712 | same |
| Marginal-cost-weighted bridge coverage (ID prefix plus Line branch key) | 0.852 / 0.681 / 0.832 / 0.765 | `bridge_coverage.csv` |
| Top-1 / top-5 marginal-cost share | 0.112 / 0.278 (2021-06); 0.026 / 0.105 (2024-10) | `bridge_coverage.csv` |
| Month-to-month persistence of (Device, Direction, Contingency, Class), 2022 mean | 0.291 (devices 0.487) | `match_out.txt` |
| Line-row branch match share | 0.464–0.547; marginal-cost-weighted 0.48–0.70 | `match_out.txt` |
| Direction vs Flow sign (2022-03) | To-From 369/369 negative; From-To 741 of 759 positive | `match_out.txt` |

All paths relative to `/Users/shuchenhe/Desktop/MIT_Class/Power_System_S09/factor_model/`.

## 8. Standing-rule compliance and limits

- Used only `agents/data_access.py` (`load_auction`, `constraint_names`, `load_month`), months 2021-06 to 2024-10, nothing from 2025, no existing file modified. Marginal-cost shares above sum Peak and Off-peak rows together.
- The branch-name key was a quick heuristic (one normalisation); coverage is a lower bound. The "seen in window" test uses `load_month` IDs for m−13..m−2 (months before 2021-01 exist as warm-up).
- Four sampled months only; do not generalise the percentages to all 48 months without rerunning `nomo.py` and `coverage.py` over the full range.
- Literature claims come from abstracts, excerpts and one arXiv HTML page; I could not extract text from the PDFs (no PDF tool in the venv).

## 9. Discussion (after reading designer.md, inverter.md, matcher.md)

Two small checks were run, code and logs in `work/agents/round2/skeptic/`: `disc_check.py` / `disc_check.log` (oracle split vs the inverter's scale c) and `disc_sign.py` / `disc_sign.log` (sign of lambda^A = -MarginalCost, and the selection gradient).

### 9.1 What I agree with
- The DeviceName ID bridge is now established three times (designer, inverter, my nomogram table): about 25% of rows, 56-79% of MC mass depending on the denominator, the same exact key. Rows are not mass. My "63-86% of MC on nomogram rows" and the designer's "25% of rows" are the same fact.
- The auction's constraint set is selected from past DA outcomes (matcher: listed-but-new devices bind in DA only 7.8% of cells, 86% of their MC mass is on non-binding cells; my nomogram table: 24-31% bind in DA, 62-77% were in the window).
- Over-dispersion is a constraint-level shrinkage, shared with the trailing mean (designer 0.54 vs 0.5; inverter 0.4-0.6). The auction adds a small amount beyond history (designer 0.10-0.17, t 2.4-3.7; inverter b1 0.41). Three independent estimates agree.
- Persistent-vs-sporadic is the only pattern that replicates (inverter at K=200 and K=400; matcher 62.7% vs 7.8% hit rates).
- The raw pooled premium is not robust (inverter: +551 to -29 across K) and must not be quoted.

### 9.2 Sign check (resolves my open doubt and the matcher's open item)
On the 4,849 ID-matched rows of the inverter's table, the nodal-price-inverted lambda (which never sees MC) is negative in 83.7% of rows, i.e. agrees in sign with -MC. Signed Pearson 0.41, Spearman 0.56; Spearman with S is 0.32 for -MC and 0.33 for the inverted lambda (`disc_sign.log`). So lambda^A = -MC is the right orientation in the DA convention. The slope of inverted lambda on -MC is only 0.22, so the two are not the same scale; only the sign and rank are validated, not the level. The 3.5% positive-mu mass and my 18 anomalous From-To rows stay unexplained.

### 9.3 Selection gradient (new, supports my threat 5 with numbers)
On the same matched rows, aggregate realized S over -MC rises monotonically with how often the constraint bound in the 12-month window: window binding frequency in (0, .25]: S/(-MC) = 0.34 and S = 0 in 80% of rows; (.25, .5]: 0.47 and 62%; (.5, 1]: 0.67 and 34% (`disc_sign.log`; no matched row has zero window binding, so the top-200 filter already conditions on history). Listed-but-rarely-bound constraints are overpriced about 3x, frequently bound ones about 1.5x. A level of "listed constraints have negative excess return" is therefore partly a mechanical consequence of a selection rule, and the headline must be the gradient or a placebo-controlled spread, not the level.

### 9.4 Disagreements
1. **Designer, I10 "profit = unseen-constraint income" is not identified.** (a) The oracle B is fitted on the delivery month's own hours, so XS_O / Y = 0.999 pooled by construction (`disc_check.log`); the "oracle misfit 0.8M" is not evidence of anything. (b) Pooled XS_W / Y = 0.727, and Y - XS_W = 200.9M is what gets split into unseen 181.8 and drift 18.3. But if the window sum is rescaled by the inverter's c = 1.27, XS_W*1.27 - P = +143M, against -1.3M at c = 1 (`disc_check.log`). So whether the profit is "unseen income" or "scale error in B" depends on a number nobody has pinned down. (c) The matcher shows only 15.2 of the 25.6 points of ID-unseen mass are on genuinely new devices; 10.4 points are new IDs on familiar devices, which I6 says share shift factors. Calling all of it "unseen" overstates. Quote 181.8M only as an upper bound.
2. **Inverter, c = 1.27 is "ridge shrinkage" is confounded.** `calib.py` regresses realized delivery-month nodal MCC on B'S over window constraints only. Realized nodal MCC also contains the unseen constraints (median unseen share of |S| 0.24, i.e. 1/(1-0.24) = 1.32, close to 1.27) and stale B. Across the 96 cases the correlation of c with the unseen share is only 0.21 and with drift/Y -0.12, so the confound is real but not clean. c is retrospective, so a premium built on lambda/c inherits delivery-month information. Prefer lambda in MC units on the matched rows (no c at all) and a window-only calibration if c is needed.
3. **Matcher, "listed -22.43M and unlisted +22.51M offset almost exactly" is not the same as the designer's group result.** The matcher's X is an unweighted device-level sum of T - MC. The designer's groups are X-weighted ($M, market position): listed -154.5, unlisted-with-lambda-0 +287.2, net +132.8, which does not offset. Both can be true, but "the two offset" should not be read as "no net premium" for the FTR market. The unlisted side is also raw payoff, not excess, so its positive sign says nothing about mispricing until the mapping is complete.
4. **Constraint-level lambda is not identified under dual degeneracy.** Only the path sum e'lambda is guaranteed unique when several constraints are collinear or the SFT problem is degenerate (Trieschman-Amin warn of this). MC is the dual of the auction's simultaneous-feasibility constraint, which is not the expected DA payment per unit of exposure even in an efficient auction (bid caps, loop-flow derates, nomograms enter as constraints). So S_k - lambda_k per constraint is a descriptive quantity. Tests should be at the group or path-portfolio level, where sum_k e_ik lambda_k is invariant (designer's Layer A already is). I see this as a limit on the inverter's per-constraint t-statistics (19,200 rows, clustered by month) more than a fatal flaw.
5. **My own report overreaches in two places.** My headline "constraint test partly compares DA history with itself" is supported only partly: the designer's 0.10-0.17 and the inverter's b1 = 0.41 show the auction has some content beyond history. And the I7 correction stands, but I could not confirm any paper reports slope < 1, so I7 should say "our own estimate".

### 9.5 How the four pieces combine
One model, three layers, one identity:
- **Identity (designer).** sum_i MW_i (Y_i - P_i) = sum_k X_k (S_k - lambda_k) + DA-side residual - auction-side residual, exact to 4.7e-9. Every dollar is assigned to premium, DA network mismatch or auction mismatch.
- **Measurement of lambda^A (matcher + designer + inverter), in tiers with different confidence.** Tier 1: ID-matched rows, lambda = -MC (exact key, validated sign, Spearman 0.56-0.62). Tier 2: device-family matches (matcher), flagged as lower confidence, no contingency. Tier 3: the remainder of P recovered by the nodal inversion (inverter), cross-fitted, ridge toward Tier 1 values rather than toward zero, and used only for the leftover path price. The inversion R^2 (0.97 out-of-node, 0.70 cross-fitted on P) is the reported quality of the auction-vs-DA network link. This replaces the single scale c.
- **Groups chosen ex ante (skeptic + matcher + designer).** Listed-ID (Tier 1), listed-device-only (Tier 2), unlisted-but-seen, unseen-in-window (DA side), crossed with window binding frequency (persistent / intermittent / rare). At most 6 cells, written into config before the alpha test.
- **Test.** Layer A group factors f_g = sum_{k in g} X_k r_k / M, then (i) premium per cell with months as the unit (Newey-West, block bootstrap, leave-top-5-constraints-out); (ii) the persistence gradient and listed-minus-unlisted spread as headline, because levels are confounded by selection; (iii) the S on lambda, S-bar, S_lag1 encompassing regression for the information claim; (iv) the pre-registered alpha test M0 (MKT) vs M1 (+ groups) vs M3 (SVD) with pair-excluded cross-fitting from `pricing.py`.

### 9.6 Recommended final design
1. Fix the key objects: lambda_k = -MC_k on ID-matched rows; no calibration constant; other rows get Tier 2/3 labels. Record the 25% of rows and the 56-79% of MC mass as coverage headline for all 48 months (rerun `nomo.py` / `coverage.py`).
2. **Placebo-controlled selection design.** Build the same groups from a placebo listing (the matcher's m-6 list, plus a trailing-top-N list) and test whether the real listing has excess return different from the placebo, conditional on window binding frequency. The selection gradient in 9.3 is the null to beat. This is the one control missing from all four reports, and it is cheap.
3. **Three-bucket reporting.** Bound in both, bound only in DA, listed only in the auction (matcher found 86% of MC mass for new listed devices is on non-binding cells). Add an outage control if `data_acquired/` has outage reports.
4. **Profit split with an uncertainty band, not a point.** Report the profit split under c = 1 and under window-only calibrated B, and branch-family-collapsed unseen (I6). Do not state "unseen income = 181.8M" until the c ambiguity is closed.
5. **Level of inference:** group and path-portfolio factors, 48 months, 2 classes, effective sample counted by months; BH over the pre-registered cells; leave-top-5 and halves (2021-22 vs 2023-24) as stability screens.
6. Pre-register in config: groups, windows, K (if Tier 3 is used), halves, BH family.
7. Expected result to state in advance: the SVD version found no improvement, and I1 says S-bar-based splits are a time split. The alpha test may fail again; a fail with the placebo control is still a publishable negative result.

### 9.7 Biggest risk
Mechanical selection and object mismatch. The auction lists constraints because they bound recently, and its duals are not payments per unit of exposure. A negative "premium" on listed constraints and a positive one on unlisted constraints will appear even if the auction were efficient (9.3). If the group results are read as mispricing without the placebo listing, the headline would be an artifact. A second risk, tied to the first, is that the profit decomposition depends on an unpinned scale of B (9.4 item 1).
