> **Development snapshot, December 4, 2026.** The subsequent 2025 evaluation and five-year results are in the [current walkthrough](WALKTHROUGH.md). Holdout statements below describe the earlier run.

# Where do MISO FTR profits come from? A network view of the monthly auction, 2021-2024

*A small research project run by AI agents. Branch `agent-factor-model`. Every research number below comes from a file saved in the repository (Appendix B lists the file for each headline number). The process costs in Section 9 come from the workflow harness and are recorded in `agents/decisions.md`. Profits are contractual target profits, not cash.*

---

## 1. Executive summary

> **Bottom line.** In 2021-2024 the money in MISO monthly FTRs came from congestion on constraints the auction's model did not price, not from the constraints it did. But a path's pre-auction exposure to recently omitted constraints did not predict which paths would earn that money, so we found no tradable premium from public data. At the path level the result is consistent with a competitive auction, with profit coming from network events that are hard to foresee.

- **How much, and where.** Over the 48 delivery months 2021-01 to 2024-12, MISO monthly-auction FTR holders earned a target profit of **$199.6M on the paths we can model** ($208.9M on all awards). Constraints that had bound during the previous year but were not on the auction's list earned **+$213.5M** (positive in each of the 48 months), and new contingencies on known lines earned **+$34.1M**. The constraints the auction did list lost **-$67.4M** in total (the three persistence groups -$80.7M, a small new-listing group +$13.3M). The unlisted result is true by definition, because we price unlisted constraints at zero. It says where the money was, not that the auction mispriced anything.
- **A warning about the shift-factor estimate.** The unexplained mismatch row was +$19.6M over the four years and grows: +$16.3M of the $36.5M total in 2024 (about 45%). This is a warning about our estimated shift factors, not a result.
- **Listed constraints lost money, and we cannot say why.** A stale list from six months earlier loses at least as much, which is consistent with a selection effect that any price built from past binding would show. We did not estimate how much of the loss is selection, so some real over-pricing is not ruled out. A path-level alpha test failed (alphas got larger).
- **The auction price carries some information beyond history, in-sample.** On the constraints the auction priced directly (about half of realized congestion lies outside this set), the auction price, a history price and the last realized payment each get a similar weight (about 0.28). This is in-sample and not timing-matched: the history window ends two months before delivery, while the auction may use the month before.
- **A pre-auction network factor model (experiment E2) did not find a predictable premium.** Every path got three loadings (income from constraints on the previous auction's list, from recently binding constraints not on it, and from older ones). The pre-specified test **failed** (t = 1.09 against a bar of 2.5). The "omitted recent" premium is -0.005 (t = -0.08, 95% interval -0.138 to 0.127): no premium shown, with low power to detect a modest one in 48 months. Out-of-sample R^2 (2022-24) is slightly negative for each of the three models tested (-0.014 to -0.023); negative means worse than the expanding average of past profit. The joint model was not tested out of sample.
- **2025 is untouched.** The 2025 holdout was not run. It remains locked and available for a clean out-of-sample check, and no 2025 number appears here.

---

## 2. The question, and why the network

A monthly FTR pays its holder the day-ahead (DA) congestion price difference between sink and source, summed over the hours of its class. The holder paid the auction price up front. So the question is where the gap between payoff and price comes from. The report has two experiments: **E1** is a profit accounting (where did the money come from, by constraint group), and **E2** is a factor-model test (can a path's pre-auction exposure predict that profit).

The power-system answer is the DC-OPF one. In textbook form a node's congestion component (MCC) is minus the sum over binding constraints $k$ of that node's shift factor times the constraint's shadow price, with shadow prices that are positive when binding. MISO reports the shadow price with the opposite sign (negative when binding), so in MISO's reported units the minus sign disappears and MCC is the plain sum of shift factor times reported shadow price. We keep MISO's reported sign throughout. For a path from source to sink, define its **exposure** to constraint $k$ as the difference of the two nodes' shift factors, $e_{ik} = B[k,\text{sink}] - B[k,\text{source}]$. If $S_k$ is the month's summed (reported-sign) shadow price of constraint $k$ over the class hours, then

$$Y_i = \sum_k e_{ik}\, S_k .$$

The payoff of a path is its exposures times what each constraint paid that month.

The auction has its own network model and publishes, for each constraint it treats as binding, a marginal cost. Call the auction's price for constraint $k$ $\lambda^A_k$. If the auction and DA models agreed, the auction price of a path would be $\sum_k e_{ik}\lambda^A_k$, and profit would be

$$Y_i - P_i \;=\; \sum_k e_{ik}\,(S_k - \lambda^A_k) \;+\; M_i .$$

Each constraint contributes its exposure times its *excess return* (realized payment minus the price the auction charged). $M_i$ is a mismatch term: constraints the auction model has and DA does not (or the reverse), new devices without an exposure estimate, and error in our estimated shift factors.

**Conventions.**
- **Profit per MWh:** $G_i = (Y_i - P_i)/H$, where $H$ is the number of hours in the path's class in that month. $Y_i$ and $P_i$ are in $/MW for the whole month, so $G$ is in $/MWh.
- **Classes:** Peak is hours ending 7 to 22, weekdays, excluding MISO holidays, in fixed EST. Off-peak is everything else.
- **Sign:** MISO reports DA shadow prices as negative when a constraint binds. We keep the DA sign for $S_k$ and write $\lambda^A_k = -MC_k$, because the auction publishes marginal cost $MC_k$ as a positive $/MW number. A path's payoff from constraint $k$ is positive when the product $e_{ik} S_k$ is positive (a payoff, before paying the auction price).
- **Profit is a contractual target**: payoff minus auction price. It is not cash settlement, and it ignores fees, collateral and funding.

---

## 3. Data and effective shift factors

**Data (MISO public reports, 2021-2024; 2020 is used only as warm-up).**
- DA nodal congestion prices (about 2,400 nodes, hourly).
- DA binding constraints with their shadow prices (roughly 1,000 to 2,000 constraint IDs a month).
- Monthly auction results: awards, nodal clearing prices, and the auction's published binding constraints with marginal costs.

**Effective shift factors.** MISO does not publish PTDFs, so we estimate them. For each delivery month we regress the hourly, hub-relative nodal congestion price on the shadow prices of the constraints that were binding in the same hour. This is a ridge regression (a least-squares fit with a small penalty that keeps coefficients stable) over a **12-month window ending two months before delivery**, chosen to be roughly the information available when the auction runs. The coefficients form a matrix $B$ with one row per constraint and one column per node. We keep only nodes that were priced in every hour of the window, which drops new or renamed nodes (we keep 96.3% of awarded MW).

**Linking the auction to the DA constraints.** The auction's binding-constraint file names its devices. For many rows, `DeviceName` begins with the DA constraint ID, which gives an exact link (we call these Tier-1 rows). Tier-1 rows hold 68.0% of the auction's marginal cost. Matching device names for lines and transformers raises the share of marginal cost sitting on a device we can identify to 79.5%. Flowgates do not match. A constraint that is listed but not Tier-1 gets $\lambda^A = 0$. That makes its profit look higher than it is, so any listed over-pricing is understated here.

**Fit check.** Using the window shift factors:
- They predict the auction's own nodal prices for held-out nodes with R^2 = 0.973 (cross-validated mean; 0.87 on a harder test that holds out a whole utility block).
- They explain auction path prices with cross-fitted R^2 = 0.704.

This shows the estimated exposures reproduce the auction's own nodal and path prices well. It does not validate them against a physical network model, and it does not show anything is forecastable.

---

## 4. Two traps that shaped the design

> **Trap 1: a "fair value" from past DA shadow prices times exposures is the path's trailing average payoff.** The shift factors are fitted to reproduce the window's nodal prices from the window's average constraint prices. Multiplying them by those same averages therefore returns the window's average path payoff (correlation 0.9995). It is a re-labelled payoff history and adds nothing.
>
> **Trap 2: reproducing payoffs with *realized* shadow prices is an identity check, not a model.** With true PTDFs and realized shadow prices, FTR payoffs are replicated exactly. With our estimated shift factors the reproduction is only partial (R^2 about 0.57 across paths; about 0 with node-shuffled factors), which is a test of the PTDF estimate and nothing more. It is reconstruction, not forecasting.

The project owner (the human who steered the work) rejected both as tests. What is genuinely new information is **the auction's own constraint prices**, which are set before delivery and which we can observe. That is the basis of both experiments.

---

## 5. Result 1 (experiment E1, a profit accounting): where the profit comes from

**Method in a paragraph.** For every month and class we sort the constraints that either paid out or were priced by the auction into groups, using the auction for month $m$ and the history window ending two months before delivery. We then add up each group's contribution $\sum_k e_{ik}(S_k - \lambda^A_k)$ over the market's paths, weighted by awarded MW. The groups sum exactly to total profit, by construction, so this is accounting. It says where the money was. It is not evidence by itself about mispricing. The history window stops at $m-2$, but the auction may also use month $m-1$, so comparisons of the auction against history below are not timing-matched.

**The groups.** "Active" means the constraint bound in at least 10 class hours in a window month.

| Group | Plain meaning |
|---|---|
| L-pers | Listed by the auction; in the window, active in 8 or more of the 12 window months |
| L-reg | Listed; active in 4 to 7 window months |
| L-spor | Listed; active in at most 3 window months ("sporadic") |
| U-seen | Not listed; but did bind in the window ("unlisted, seen") |
| N-fam | Not in the window; a new constraint ID on a line already seen ("new contingency on a known line") |
| L-new | Listed, but not in the window |
| N-dev | Not in the window; a wholly new device (no exposure estimate, so its income sits in the mismatch row) |
| M | Mismatch: whatever the other groups do not explain |

**Profit by group, 2021-2024.** Dollar totals are summed over the 96 class-months for kept paths. The $/MWh mean, the t-statistic and the share of months above zero use the 48 monthly series (Peak and Off-peak pooled). The t-statistic is Newey-West, which allows for correlation between neighbouring months. The q column is a Benjamini-Hochberg adjustment, which corrects p-values for looking at several groups at once (here an extra, less strict version over the 7 pooled groups).

| Group | Target profit, $M | Mean, $/MWh | t | q | Share of months > 0 |
|---|---:|---:|---:|---:|---:|
| U-seen | +213.5 | +0.0957 | 5.9 | <0.001 | 100% |
| N-fam | +34.1 | +0.0161 | 4.3 | <0.001 | 92% |
| L-new | +13.3 | +0.0063 | 2.5 | 0.025 | 63% |
| L-pers | -10.8 | -0.0052 | -0.8 | 0.51 | 42% |
| L-reg | -13.6 | -0.0058 | -1.3 | 0.30 | 38% |
| L-spor | -56.3 | -0.0235 | -3.2 | 0.006 | 23% |
| M (mismatch) | +19.6 | +0.0069 | 0.7 | not tested | 52% |
| **Total** | **+199.6** | **+0.0906** | **4.4** | | 77% |

Under the stricter family the specification froze (7 groups times 2 classes), L-new has q = 0.055 (Peak) and 0.050 (Off-peak), so it is the least secure of the significant rows. L-spor has q = 0.036 and 0.007.

![Profit by constraint group](figures/E1_G1_profit_by_group.png)

*Figure G1. Target profit by constraint group, per year and in total ($M). The grey bar is the mismatch row (the legend calls it "unexplained residual"; it includes new devices with no exposure estimate). N-dev is in the legend but has no bar, because its income is folded into the mismatch bar.*

**Reading it.**
- U-seen constraints carry an auction price of zero by definition, so their profit is simply what DA paid on them. Across all groups, net target profit fell from $75.2M (2021) to $50.7M, $37.3M and $36.5M (2024).
- N-dev (wholly new devices) carries 13.4% of realized congestion (absolute payment) but has no exposure estimate, so we cannot say how much of it was earned. The mismatch row absorbs it. The mismatch is a plug: it was -$0.5M, -$2.3M, +$6.0M and +$16.3M in 2021 to 2024. By 2024 it is about 45% of that year's profit and still growing. We do not interpret it as a finding.
- Listed groups lose money in total (-$67.4M with L-new, -$80.7M without), led by L-spor (-$56.3M). This is where the selection question matters.

### Is "listed constraints lose" selection or over-pricing?

The auction tends to list constraints because they bound recently. Many of them then do not bind again. Any price built on past binding will look "too high" on a list chosen that way. We ran two checks.

**Check 1: a stale placebo list.** We rebuilt the groups using the auction from six months earlier (past information only, 42 months). The stale list loses at least as much on its listed groups: L-spor -0.034 $/MWh against -0.023 for the real list. Real minus placebo for L-spor is +0.011 (t = 1.2, not significant). The current list does recover part of the money a stale list leaves out: U-seen is 0.099 under the real list against 0.141 under the stale one (difference t = -3.5).

**Check 2: binding frequency.** We split Tier-1 constraint-months into five groups by how many hours the constraint bound in the window. The table shows the pooled ratio (total realized payment divided by total auction price). The mean of the per-constraint ratios, which is dominated by a few large cases and not monotone (0.37, 0.55, 1.63, 1.46, 1.06), is in `B_quintiles.csv`.

| Window binding-hours quintile | 1 (rarest) | 2 | 3 | 4 | 5 (most frequent) |
|---|---:|---:|---:|---:|---:|
| Realized payment as a share of the auction price (pooled) | 0.04 | 0.17 | 0.24 | 0.43 | 0.64 |
| Share of Tier-1 constraint-months with zero payment | 94% | 86% | 77% | 63% | 37% |

![Quintiles](figures/E1_G2_quintile_share_of_price.png)

*Figure G2. Left: realized payment divided by price, by binding-frequency quintile, for the auction price (blue) and a history price (orange; the legend's "lam^A" and "lam^H" mean the auction price and the history price, and the history line uses only constraint-months with a non-zero history price). The orange points for the two rarest quintiles are off the scale (59.5 and 3.4). Right: share of Tier-1 constraint-months with zero payment.*

For the rarely binding constraints the auction charges a lot and most months pay nothing. The share paid out rises steeply with binding frequency. A history price (window average payment) behaves differently in level: its ratio is above 1 for rare constraints, where the history price is tiny and one large payment dominates, and falls to 0.87 in the top quintile. On the 11,461 constraint-months where history gives a non-zero price, realized payment is 0.47 of the auction price against 0.99 of the history price. Read this as direction only: the median is zero in four of the five quintiles. The pattern is consistent with selection, since the share paid out depends heavily on how often the constraint bound before, whichever price is used. This check cannot separate selection from over-pricing, and neither check estimates how much of the loss is selection. Some real over-pricing on the listed constraints is not ruled out.

### Does the auction list the constraints that later bind?

For each month we asked what share of the month's realized absolute payment ($|S|$ summed over constraints) sits on a device that the list names.

| Type of constraint | Auction (month m) | Placebo (m-6 list) | Top-N history | Random window devices |
|---|---:|---:|---:|---:|
| Seen in the window | 0.58 | 0.44 | 0.87 | 0.21 |
| New ID on a known line (N-fam) | 0.40 | 0.30 | 0.53 (0.41 with matched list size) | 0.24 |
| New device (N-dev) | 0.12 | 0.05 | 0 (cannot list it) | 0 |

![Listing shares](figures/E1_G3_listing_shares.png)

*Figure G3. Share of realized absolute payment on a listed device, by list type. The matched-size top-N bar (0.41 for N-fam) is not drawn; it is in the table.*

- **The auction beats the placebo list on every category** (differences +0.14, +0.10, +0.07; t = 5.6, 3.1, 3.1). It updates familiar devices more than an old list does.
- **It does not beat a simple top-N recent-history list on constraints already seen** (0.58 against 0.87). For new contingencies on known lines it ties history once the list sizes are matched (0.40 against 0.41).
- **It lists little of the genuinely new devices**: about an eighth of their absolute payment. It beats the placebo list there by seven points (t = 3.1), but the absolute coverage is small.
- **Recency, not foresight.** The window ends at $m-2$, so a "new" device or ID may have bound in month $m-1$, which the auction for $m$ can legitimately know. We did not split N-dev and N-fam by whether they bound in $m-1$. Until that is done, these results show the auction lists recently binding constraints better than a stale list, not that it anticipates events.
- The history and random lists draw only from window devices, so they list zero new devices by construction. That row compares nothing. (An earlier exploratory claim that the auction beat a top-N history list came from a bug in that benchmark; E1 fixed it and the claim was withdrawn.)

### Does the auction price carry information beyond history?

Within the constraints the auction priced directly (Tier-1, with exposures), we regressed each month's realized payment $S$ on three things known before delivery: the auction price, a history price (the window mean payment scaled to the month), and the realized payment in the latest window month ($m-2$). About half of the realized absolute payment lies outside this set (the unlisted-seen, new-ID and new-device groups), so this speaks only to priced constraints. We ran the regression separately in each of the 48 months and averaged the slopes (a Fama-MacBeth estimate, weighted by the market's net position on each constraint).

| | Alone | All three together |
|---|---:|---:|
| Auction price | 0.54 (t 8.5) | 0.28 (t 5.7) |
| History price | 0.80 (t 5.1) | 0.28 (t 3.7) |
| Latest realized payment | 0.50 (t 6.6) | 0.28 (t 4.3) |

When the three compete, each gets a slope of about 0.28. The three are correlated (0.5 to 0.6 pairwise), so the slopes are not separately well identified. What the table shows is that the auction price carries some incremental information in-sample. It does not show that the auction knows more than history out of sample, and it is not timing-matched. A slope below 1 can come from shrinkage, from selection, or from noise in the regressors, and we do not separate these.

### Path-level alpha test: failed

We also asked whether adding the group payoffs as factors shrinks each path's unexplained average profit (alpha) compared with a market factor alone. It did not. Mean absolute alpha went **up**, from 0.370 to 0.528 $/MWh (+43%), against a pass rule of a fall of at least 10%. The factors are same-month realized payoffs. The test uses 5,499 paths that were kept only if they are present in later months, so the sample depends on future information and the test cannot be read as evidence either way.

### One path as an illustration

![Waterfall for 2024-06 Peak](figures/E1_G4_waterfall_2024-06_peak.png)

*Figure G4. Waterfall for the three largest paths by MW in 2024-06 Peak. Each bar is one constraint's contribution $e_{ik}(S_k - \lambda^A_k)$ to the path's profit, in $ per MW of the path over the month's Peak hours. The bars add to the target profit. Blue adds, orange subtracts, grey is the mismatch term, black is realized target profit. Some constraint names on the left axis are clipped at the figure edge; the full names are in `G4_waterfall_data.csv`.*

The first panel is AMIL.CCG_2.AZ to AMIL.CIPS.AZ (218 MW), with payoff $87/MW, price $7/MW (both as printed in the panel title) and profit $80/MW. One listed-sporadic constraint, Palmyra transformer for Maywood-Herleman, supplies $79 of the $80, while two others take back $28. Such large contributions from constraints that mostly lose are why the L-spor total is negative with a few big winners. The second panel (ALTW.MRES_1.AZ to ALTW.MRES, 192 MW) shows the limit of the method: its constraint terms add up to about $118/MW against a realized profit of $2, so the mismatch is -$116. Paths between near-identical nodes are sensitive to small differences in the estimated shift factors. The third panel (EES.ETEC_1.AZ to EES.ETEC, 165 MW) has a profit of about $12/MW and a mismatch of +$22; the text does not discuss it further.

---

## 6. Result 2 (experiment E2, a factor-model test): is the unpriced congestion a predictable premium?

E1 says the profit sits in constraints the auction omitted. The natural trading question is whether you can know ahead of time which paths hold that exposure. E2 builds a factor model in the equity-risk sense: each path gets pre-auction exposures to three groups of constraints, a monthly price per unit of exposure is estimated, and the test is whether those prices are predictable.

**Method in a paragraph.** Each month, each path gets three pre-auction loadings. Each is the path's expected congestion income per MWh from one group of constraints, computed from the window's average payments times the path's exposures:

$$x_{ig} = \sum_{k\in g} e_{ik}\,\lambda^H_k / H .$$

Here $\lambda^H_k$ is constraint $k$'s average window payment, scaled to the month's hours. The three groups are fixed by public information: **LISTED** (the monitored line was on the previous month's published auction list), **OMIT-RECENT** (not on that list, but binding in at least one class hour in the last three months of the window, months m-4 to m-2), and **OMIT-OLD** (not on the list, not recently binding, but in the window). They carry 49%, 26% and 24% of the summed absolute loadings. Then, every month, we regress path profit on the loadings, with the auction price as a control:

$$G_i = a + c\,p_i + f_L x_{i,L} + f_R x_{i,R} + f_O x_{i,O} + \varepsilon_i .$$

The slopes $f$ are the **factor returns** for that month. Each is the profit of a zero-cost portfolio with one unit of that exposure and none of the others. A **premium** is the average of a factor return over the 48 months. A value of 0.1 means that every extra $1/MWh of historical income from that group went with 10 cents/MWh of extra profit beyond what price explains. Negative values mean the exposure earned less than its history suggested. We call this network model **M1**; **M0** uses the auction price only. As a control we also ran a no-network time split of the plain nodal price history into recent and older stretches (**T**), and a joint model with both (**J**). Profits and loadings are winsorized (clipped at the 1st and 99th percentile) within each month; those thresholds use the evaluated month's realized cross-section, which is a look-ahead for the out-of-sample and alpha tests. The raw-profit version gives the same conclusion (sorted portfolio +0.146 $/MWh, t = 1.47; out-of-sample R^2 -0.012, -0.014, -0.008).

**Hypothesis (frozen before running).** H1: the auction under-prices recently binding constraints that its latest model omitted, relative to the ones it listed. The primary statistic is $d = f_R - f_L > 0$.

**Pass rule (all four required).** (1) mean $d>0$ with t at least 2.5; (2) $d>0$ in at least 55% of months; (3) the same sign with t at least 1.0 in each half, 2021-22 and 2023-24; (4) the same contrast in the joint model has t at least 2.0.

**Primary result: FAIL.**

| Criterion | Needed | Result | Met? |
|---|---|---:|:---:|
| (1) Mean $d$ (t) | t at least 2.5 | 0.095 (t 1.09) | No |
| (2) Months with $d>0$ | at least 55% | 62.5% | Yes |
| (3) 2021-22 / 2023-24 (t) | each t at least 1.0 | 0.189 (1.66) / 0.002 (0.01) | No |
| (4) Joint-model contrast (t) | t at least 2.0 | 0.065 (0.66) | No |

Only the sign criterion passes, and the auditor noted that shared mean reversion alone could produce a positive sign without any network information.

![Monthly d](figures/E2_F2_d_monthly.png)

*Figure F2. Monthly contrast $d_t = f_R - f_L$ (average of Peak and Off-peak). The mean is 0.095, but months of either sign are common.*

**The premia.** The q column adjusts for testing several premia at once (the "both classes" rows form an extra Benjamini-Hochberg family). Per class, f_L in Peak has q = 0.060 in the frozen family.

| Loading | Premium (both classes) | t | q |
|---|---:|---:|---:|
| $f_L$ listed | -0.101 | -2.5 | 0.044 |
| $f_R$ omitted, recent | -0.005 | -0.08 | 0.94 |
| $f_O$ omitted, old | -0.130 | -2.2 | 0.055 |
| $h_R$ time split, recent | +0.002 | 0.1 | 0.95 |
| $h_O$ time split, old | -0.084 | -3.4 | 0.003 |

![Premia](figures/E2_F1_premia.png)

*Figure F1. Premia with 95% intervals by class and combined.*

The contrast $d$ is positive because the listed exposure earned *less* than its history, not because the omitted-recent exposure earned more. A plausible reason, consistent with the time-split result, is the selection effect from Section 5: the list is drawn from recently binding constraints, many stop binding, and trailing payments then overstate later profit. We did not test this mechanism directly. The old-history time split is also negative (-0.084, t = -3.4), which suggests trailing payments overstate later profit. The recent-history split is flat (+0.002), so the evidence is mixed. Part of the negative pattern is therefore generic to trailing payments, but this does not isolate the auction's contribution. A cleaner contrast, comparing recently binding constraints that were listed with those that were not, gives +0.106 (t = 1.23): same sign, not significant, and mostly in the first half (+0.185 in 2021-22, +0.026 in 2023-24).

**How well do the models explain and predict?**

| | Price only (M0) | Network (M1) | Time split (T) | Joint (J) |
|---|---:|---:|---:|---:|
| Mean cross-sectional R^2 | 0.107 | 0.140 | 0.134 | 0.155 |
| Out-of-sample R^2, 2022-2024 | -0.018 | -0.023 | -0.014 | not run |
| Mean abs. alpha, $/MWh (5,499 paths) | 0.279 | 0.293 (+5.2%) | 0.295 (+6.0%) | not run |

- **In-sample** the network split fits about as well as the no-network time split (0.140 against 0.134), so the extra network detail adds almost nothing.
- **Out of sample** we predict each month's profit using coefficients averaged through two months earlier, and compare to the expanding historical mean profit. All three models tested are slightly negative, and the network model is no better than price alone.
- **Alphas** did not shrink (the pass rule needed a fall of 10%). They rose by 5.2%. The failure holds when the paths are chosen using 2021-22 information only (+2.1%).
- **A sorted portfolio** that goes long the quintile of paths whose network-implied extra profit (M1 minus M0) is highest and short the lowest earned +0.052 $/MWh per month (t = 0.52). Over the 36 out-of-sample months it was -0.033 in the first 18 (2022-01 to 2023-06) and +0.137 in the last 18 (2023-07 to 2024-12), with the sign changing by year (2022 -0.194, 2023 +0.282, 2024 +0.067).

![Sorted portfolio](figures/E2_F3_sorted_cumulative.png)

*Figure F3. Cumulative top-minus-bottom quintile profit of the network-extra prediction (M1 minus M0), 2022-2024, in $/MWh. The line falls to about -3 by mid-2022 and rises through 2023 and 2024 to about +2. The rise is not statistically significant (t = 0.5 over the full sample).*

**Catch-up.** Each month's auction picks up about 27% of the omitted-recent mass it had omitted the month before (26.9% of the payment mass, 14.2% of the constraint IDs). Most of the omitted mass is still omitted. This is descriptive: it uses the month-$m$ auction, which is published after clearing, so it is not a tradable signal and does not show whether the blind spot is persistent.

**Verdict: the pre-specified test is not passed** (t 1.09 against 2.5). The data do not show a predictable premium for a path's pre-auction exposure to recently omitted constraints, and the power to detect a modest premium is low.

---

## 7. What it means for practitioners

- **Where the profit was.** Most of the target profit in this sample comes from constraints the auction did not list, where the auction price is zero by definition. The listed constraints lost money in total (-$67.4M). We cannot say whether that reflects over-pricing or selection: a stale list loses at least as much, which fits selection, but the split was not estimated. The mismatch plug (+$19.6M, about 45% of 2024 profit) is unexplained.
- **Recently omitted exposure: no premium found.** The estimate is -0.005 (t = -0.08, 95% interval -0.138 to 0.127). Power is low with 48 months, so this does not show the premium is absent. It is consistent with the exposure being priced at the path level, but the test cannot rule out a smaller premium.
- **Listed constraints are not shown to be fairly priced.** E1 finds no significant loss for the persistent and regular listed groups (t -0.8 and -1.3), and the sporadic loss appears under a stale list too. E2 finds a significant negative listed premium (f_L -0.101, t -2.5) that the selection pattern may explain. The evidence is mixed.
- **Sizing and risk.** The omitted-constraint income behaves like an event payoff that is large in total but not forecastable by path in this test. The monthly factor returns are volatile (the standard deviation of $f_R$ is about 0.50 against a mean of -0.005), so a book built on exposure to it would be risk rather than a demonstrated edge. Dollar figures are kept-path totals (96.3% of awarded MW) and assume those paths are held in full, with no capacity limits or collateral.
- **What would be needed to find an edge.** Information that is forward-looking and not in the payment history: planned outages, topology changes, new devices and projected flows. This project used only past DA data and the auction's own published list. A possible lead is that the auction's new-device listings reflect information after $m-2$; this is untested.

---

## 8. Limitations

- **Contractual target profit.** No cash settlement, funding, fees or collateral; no executable performance.
- **Prompt monthly products only** (Peak and Off-peak). Seasonal, annual and longer products are out of scope.
- **Sample.** 48 months (2021-2024). Statistical power is low: a half-sample has 24 months. The three E2 loadings are strongly correlated across paths (variance-inflation factors of 7 to 34 for the joint model's five regressors; above 10 is usually called severe), so the joint test cannot separate them. Failing to reject is not evidence of no effect.
- **2025 holdout not run.** It is locked in code and untouched. The E2 specification was written after E1 on the same 2021-2024 data, so the E2 result is not a fresh test.
- **Estimated shift factors cover only nodes priced in every window hour** (96.3% of awarded MW) and only constraints that bound in the window. The 13.4% of realized congestion on wholly new devices has no exposure estimate, and the mismatch row reached about 45% of profit in 2024.
- **Name matching.** Tier-1 rows (exact ID link) hold 68.0% of auction marginal cost and 79.5% sits on identifiable devices. Listing by line family (all constraints on the same named line) can over-match; an ID-level check gives similar E2 results (d = 0.089, t = 1.02).
- **Timing.** The history window ends two months before delivery; the auction may use the month before. Auction-versus-history comparisons are not timing-matched.
- **E1 is accounting.** Group profits are retrospective payoffs of groups defined before the auction. They are not pricing evidence by themselves, and the mismatch row is a plug.
- **What a fuller factor model would add** (the auditor's list, not built): time-series betas, a joint alpha test across all paths (GRS), a correction for noise in the estimated loadings, and explicit portfolio weights with capacity and trading costs. An unconstrained version of the factor-mimicking portfolios has gross weight of 0.68 to 1.37 per unit of exposure, with no capacity or cost limits.

---

## 9. How this was done: an AI-agent research pipeline

This section is about the process and can be skipped by readers who only want the FTR results. The project owner wanted to see how well agents do research, so here is what was done and what went wrong.

**Roles.** "Project owner" below is the human; "project lead" is the main agent.
- The **project lead** (a Claude Opus agent, called the "parent" in the repository) owned the charter (`agents/CHARTER.md`), the decision log, the insights log and the holdout lock.
- **Child agents** on Claude Sonnet acted as proposers, implementers, verifiers, auditors and the writer. Claude Haiku (a smaller, cheaper model) agents acted as checkers and readers.
- **Rules.** Frozen specifications were written before any run. An independent verifier re-ran the code. A separate leakage auditor read the code and outputs. Each experiment had one fix round. The data loader raises an error on any 2025 month unless the project lead sets an environment flag; the experiment scripts refuse to run otherwise (unit test `tests/test_holdout_lock.py`).

**Stages, with approximate subagent token use.** Counts are subagent tokens reported by the workflow harness and recorded in `agents/decisions.md` (token use table).

| Stage | What happened | Tokens |
|---|---|---:|
| Setup and reproduction | Pilot v0.1 rerun reproduces all 11 result tables (differences at most 1e-11); five-year rolling and pricing outputs reproduce to 1e-10 | not recorded |
| Ideation | Three proposers: engineer (areas), quant (persistence), desk (attribution) | ~199k |
| Lead's pushback and revision | Review, then revisions with Haiku checkers | ~600k |
| Round 2 (second exploratory round) | Inverter, matcher, designer and skeptic agents discussed; found the exact ID bridge | ~779k |
| E1 | Build, independent verification, audit, fixes | ~611k |
| E2 | Build, independent verification, audit, fixes | ~509k |
| Report | Writer, three reviewers (industry reader, numbers checker, skeptic), one revision | ~515k |

**Errors the checkers caught.**
- A coverage rule claimed to pass but failed (77% of months against a 90% requirement).
- A proposer loosened its t-threshold from -2.5 to -2.0 after a power check. The project lead reverted it.
- A waterfall chart dropped minus signs.
- Two analyses used delivery-month data in a calibration or an "oracle" split. Both were look-ahead and were removed.
- A bug in a top-N history list (missing values turned most entries arbitrary) had made the auction appear to beat history. Fixed in E1; the claim was withdrawn.
- The E2 out-of-sample benchmark used a pooled future mean. It now uses an expanding mean through two months earlier (effect on R^2 about 0.0005).
- E1's constraint names were taken from the full 2020-2024 record, which leaks future renames. They are now point-in-time.
- A literature claim (a price-to-payoff slope below 1) was attributed to papers that do not report it. The skeptic agent caught it.

**Human steering that changed direction.** The project owner rejected "fair value from history" and "reconstruction as a test" as tautologies, and asked "is this still a factor model?" after E1. That question led to E2. Neither came from an agent.

**Lessons, in our reading.** Agents were reliable at executing a precisely specified test, reproducing each other's numbers and finding implementation errors; a second agent found real problems in every round, including errors in work the author had reported as done. They were weaker at framing: several first proposals were tautologies that a human spotted. Freezing specifications stopped threshold shopping but did not make the problem easier, and the main result is negative. All agents come from one model family and may share blind spots, and no one has read all the code line by line. Treat the report as a careful pilot, not a settled finding.

---

## Appendix A: glossary

- **FTR.** Financial transmission right. Here, a monthly obligation that pays the DA congestion price difference, sink minus source, over a class's hours.
- **MCC.** Marginal congestion component of a nodal price: the part due to binding transmission constraints.
- **Shift factor / exposure $e_{ik}$.** How much a 1 MW transfer loads constraint $k$. For a path, the sink value minus the source value (estimated here from data, hub-relative).
- **Shadow price.** The cost of one more MW of limit on a binding constraint. MISO reports it negative when binding; we keep that sign.
- **$S_k$.** The sum of constraint $k$'s DA shadow prices over the class hours of a month ($/MW).
- **$\lambda^A_k$.** The auction's price for constraint $k$: minus the published marginal cost.
- **$\lambda^H_k$.** A history price: the window's average payment of constraint $k$, scaled to the delivery month's hours.
- **Peak / Off-peak.** Peak: hours ending 7 to 22 on weekdays, excluding MISO holidays, in fixed EST. Off-peak: all other hours.
- **t-statistic (Newey-West).** The mean divided by its standard error, with the standard error adjusted for correlation between consecutive months (3 lags).
- **Factor return.** In one month, the slope of path profit on one loading in the cross-section; equivalently the profit of a zero-cost portfolio with one unit of that exposure.
- **Premium.** The average factor return over the months.
- **Alpha.** A path's average profit left unexplained by the model. In E2 it is estimated by cross-fitting: the model is fitted on paths that do not share an endpoint region with the tested path.
- **Placebo.** The same procedure with a deliberately stale or random input (here, the auction list from six months earlier), to see how much of a result is just selection.
- **Winsorizing.** Clipping the top and bottom 1% of values so a few outliers do not dominate. Used in E2 within each month; the thresholds use the evaluated month's realized profits (see Section 6 for the raw-profit check).
- **Fama-MacBeth.** Run one cross-sectional regression per month, then average the monthly slopes. Used in E1 part D and in E2.
- **Benjamini-Hochberg q.** A p-value adjusted for looking at several tests at once.

## Appendix B: headline numbers and their sources

All paths are relative to the repository root. "E1" is `agents/experiments/E1-constraint-excess/`, "E2" is `agents/experiments/E2-network-factor-model/`. "I1", "I2" and so on are entries in `agents/INSIGHTS.md`.

| Number | Value | Source |
|---|---|---|
| Kept-path target profit; all awards | $199.6M; $208.9M | E1/result.json (`coverage_dollars`); E1/tables/A_group_dollars_M.csv |
| U-seen; N-fam; L-new; L-spor; L-reg; L-pers; M | +213.5; +34.1; +13.3; -56.3; -13.6; -10.8; +19.6 ($M) | E1/tables/A_group_dollars_M.csv |
| Unlisted +247.6; listed -67.4; persistence groups -80.7 | sums of the rows above | computed from A_group_dollars_M.csv |
| Group means ($/MWh), t, share of months > 0 (48 months, pooled) | Section 5 table | E1/tables/A_group_factors.csv (Pooled rows) |
| BH q: pooled-7 (extra) and spec-family per class | Section 5 table and note | E1/tables/A_group_factors.csv (`bh_q_pooled7`, `bh_q`); E1/notes.md (BH) |
| Totals by year | 75.2; 50.7; 37.3; 36.5 ($M) | E1/tables/A_group_dollars_by_year_M.csv |
| Mismatch by year; 2024 share (16.3 / 36.5, about 45%) | -0.5; -2.3; +6.0; +16.3 ($M) | E1/tables/A_group_dollars_by_year_M.csv |
| Shares of realized absolute payment by group (N-dev 13.4%); "about half outside the regression" | | E1/tables/coverage_group_mass.csv (U-seen 0.306 + N-fam 0.064 + N-dev 0.134 = 0.50); E1/notes.md item D |
| Kept-MW share; Tier-1 MC share; listed MC share | 0.963; 0.680; 0.795 | E1/result.json (`software_checks.coverage`) |
| Placebo (m-6) comparison, 42 months | L-spor -0.034 vs -0.023; U-seen 0.141 vs 0.099 | E1/tables/B_placebo_groups.csv |
| Binding-frequency quintiles (pooled ratio; zero-payment share) | Section 5 table | E1/tables/B_quintiles.csv (`auction_pooled_ratio`, `auction_share_S0`, `hist_pooled_ratio_nonzero`) |
| 0.47 vs 0.99 (rows with non-zero history price) | | E1/notes.md (item B2 results) |
| Listing shares and t-stats (including new-device comparison) | Section 5 table | E1/tables/C_listing_shares.csv; E1/notes.md (C) |
| Constraint-level slopes | 0.54 / 0.80 / 0.50 alone; 0.28 each together | E1/tables/D_fama_macbeth.csv |
| Out-of-node R^2 0.973 (fold 0: 0.971); path R^2 0.704 | | E1/tables/E_summary.csv |
| Harder utility-block fit 0.87; reconstruction R^2 about 0.57; correlation 0.9995 | | agents/INSIGHTS.md I10, I2, I1 |
| Alpha test (+43%; 0.370 to 0.528) | | E1/tables/F_alpha_summary.csv |
| Waterfall contributions and mismatch | | E1/tables/G4_waterfall_data.csv; payoff $87 and price $7 only in the panel title of figure G4 |
| Primary d, halves, joint contrast | 0.095 (1.09); 0.189 (1.66) / 0.002 (0.01); 0.065 (0.66) | E2/tables/primary_test.csv |
| Premia f_L, f_R, f_O, h_R, h_O; t; q; 95% interval of f_R | Section 6 table; -0.138 to 0.127 | E2/tables/premia.csv (Both rows; `bh_q_both_extra`) |
| Cleaner contrast f_R - f_LR | 0.106 (t 1.23); halves 0.185, 0.026 | E2/tables/D6_listed_split_recent.csv |
| Cross-sectional R^2 | 0.107 / 0.140 / 0.134 / 0.155 | E2/tables/cross_section_r2.csv |
| Out-of-sample R^2 (winsorized; raw-profit version) | -0.018 / -0.023 / -0.014; -0.012 / -0.014 / -0.008 | E2/tables/B_oos_r2.csv |
| Sorted portfolio, halves (18 months each), years; raw version | +0.052 (t 0.52); -0.033, +0.137; +0.146 (t 1.47) | E2/tables/B_sort_summary.csv |
| Mean abs. alpha | 0.279 / 0.293 / 0.295 | E2/tables/A_alpha_summary.csv |
| Ex-ante alpha sample (+2.1%) | | E2/notes.md (Round 2 additions) |
| Loading shares 49 / 26 / 24% | 0.494 / 0.263 / 0.243 | E2/tables/D1_loading_shares.csv |
| Catch-up 26.9% of mass, 14.2% of IDs | | E2/tables/C_catch_up.csv |
| Monthly sd of f_R (0.50) | | E2/tables/premia.csv (`sd_monthly`) |
| Variance-inflation factors in J (7 to 34) | | E2/tables/J_collinearity.csv |
| ID-level list sensitivity (d 0.089, t 1.02) | | E2/notes.md (D7) |
| Factor-mimicking gross weight 0.68 / 1.17 / 1.37 | | E2/notes.md (Round 2 additions); tables/E_factor_portfolios.csv |
| Pilot 11/11 tables, 1e-10 reproduction; stage descriptions; errors caught | | agents/decisions.md; agents/reviews/PI-review-2.md |
| Tokens per stage | | agents/decisions.md (token use table, from the workflow harness) |
| Effect of the OOS benchmark fix (about 0.0005) | | E2/notes.md; E2/tables/B_oos_r2.csv (winsorized expanding vs oracle) |
| 2025 holdout not run | | agents/decisions.md; E2/result.json (`holdout_locked_run`) |
