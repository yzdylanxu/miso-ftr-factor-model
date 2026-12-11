# A Power System Factor Model for Financial Transmission Rights

**A guided tour of the MISO study | December 5, 2026**

Imagine two towns connected by a transmission line. One has cheap generation. The other needs electricity. When the line fills up, the second town must turn on a more expensive local generator. The cost of serving one extra unit of demand now differs between the towns. A financial transmission right lets a utility hedge the congestion part of that difference.

Our question is what a buyer earns for accepting the risk that the difference will turn out very differently from what the auction anticipated. The most useful distinction in this study is between **explaining the payment after delivery**, **explaining differences in average profits**, and **predicting next month's profit**. Each requires a different test.

## 1. What buyers own

A **financial transmission right (FTR)** is a financial contract between two grid locations, called nodes. The source is where the path starts and the sink is where it ends. A contract conveys no right to physically route power. The point-to-point obligations we study can generate a payment in either direction. When the congestion difference reverses, the holder may owe money.

**MW** means megawatt, a rate of power flow. **MWh** means megawatt-hour, the energy corresponding to one MW for one hour. The contract specifies a number of MW and a set of covered hours. A **prompt** contract here means the nearest full delivery month sold in the monthly auction. Peak and off-peak are separate products even with identical endpoints.

The system operator publishes a **locational marginal price (LMP)**, the cost of meeting one more unit of demand at a node. Its components are energy, congestion and electrical losses. Only the **marginal congestion component (MCC)** of the **day-ahead (DA)** market enters our target. The DA market schedules electricity before the operating day.

Let C be hourly MCC, H the count of covered hours, q the awarded MW and P the clearing price in dollars per MW for the entire product. For a path from s to d,

- Target payoff per MW is Y = Σₕ(C_d,h − C_s,h).
- Target profit in dollars is q(Y − P).
- Our outcome is G = (Y − P)/H, in dollars per MWh.

For intuition, suppose a hypothetical one-MW obligation covers 100 hours, the congestion difference averages $3/MWh, and the auction charges $250/MW. The target is $300, leaving $50, or $0.50/MWh. If the difference averages −$1, the target is −$100 and the loss is $350. A negative auction price gives a credit up front but can come with substantial payment obligations later. Dividing profit by price would be unstable near zero and reverse signs for negative prices.

These are **contractual targets**. Underfunding, settlement adjustments, fees, collateral, financing and executable bid quantities can all change cash results. We cannot infer an investment return on capital from G.

## 2. The proposal and its implementation

The [original proposal](../15_S09_Proposal.pdf) asks whether risks derived from power-system optimization explain average FTR profits better than a single market factor. It proposed Southwest Power Pool (SPP), where these contracts are called transmission congestion rights. The implemented sample uses Midcontinent Independent System Operator (MISO) public reports. The comparison is within MISO.

A **factor** is a common source of variation. A **loading** measures how much a path responds to it. A **factor return** is its realized payoff or estimated price of exposure in one period. A **premium** is an average compensation for exposure. A positive average alone cannot distinguish risk compensation from selection, forecasting errors or unusually favorable events.

The market benchmark is a megawatt-weighted average of path profits in the same month and class. A large award has more influence. The earlier paper by Baltaduonis and coauthors studied a different market and different return conventions. Its much-quoted 49.4% significant-alpha share fell to 20.0% under prompt-price substitution in the working paper. See the [paper verification and definitions](../RESEARCH_LOG.md). The appropriate comparison here uses identical paths, dates, units and exclusion rules across models.

## 3. From market files to observations

Three sources connect the economics to the engineering.

| MISO report | What we extract | What it tells us |
|---|---|---|
| Day-ahead nodal prices | Hourly MCC | Realized congestion by location |
| Day-ahead binding constraints | Constraint ID, name, monitored facility, contingency and signed shadow price | Which transmission limits were costly |
| Monthly FTR auction | Awarded MW, endpoints, hours class, path and nodal prices, binding list and marginal costs | What buyers acquired and what the auction valued |

A **contingency** is a possible equipment outage for which the operator protects the system. One monitored line may have several constraint IDs for different contingencies. A new ID need not mean a new line. A missing match between reports need not mean the auction ignored a physical device.

[The manifest](../DATA_MANIFEST.csv) records provenance. [The panel builder](../miso_ftr/data/panel.py) reads nested archives and spreadsheets year by year, uses double-precision prices and stores the mostly zero shadow-price array sparsely. It checks the published auction convention of source shadow price minus sink shadow price against the clearing price. We change the nodal auction sign before using sink minus source. A uniform change of reference cancels on a path.

We select positive-MW point-to-point obligation purchases and require complete applicable delivery hours at both endpoints. Peak covers hours ending 7–22 on weekdays excluding the specified MISO holidays in fixed Eastern Standard Time. Off-peak covers the rest. The [five-year summary](../poster/data/rolling-summary.json) records 2,811,142 matched award rows from 2,819,354 eligible rows, or 99.71%. A path can have many awards and recur in many months. These rows are not independent monthly observations.

The 60 delivery months cover January 2021 through December 2025. The 2020 data supply history. To estimate exposures for month m, use m−13 through m−2. For example, June 2024 uses May 2023 through April 2024. January 2021 has only 11 available months. The gap reduces look-ahead. Exact publication vintages and all historical revisions remain unverified.

**Track the denominator.** All matched awards produced $262.6 million in target profit, or $0.0743/MWh with MW-hour weights. The network decomposition needs complete historical node exposures as well, leaving $199.6 million on modeled paths in 2021–24. The repeated-path alpha test has another sample. The portfolio exercise limits itself further. None of those totals is industry-wide cash profit.

## 4. Where optimization enters

### Dispatch and auction clearing explain why prices exist

A **linear program (LP)** chooses quantities to optimize a linear objective under linear constraints. In a simplified direct-current optimal power flow (DC-OPF), the operator minimizes generation cost subject to energy balance, generator bounds and transmission limits. If g is generation, D demand, T a mapping from net injections to flows and F the line limits, a simplified model is

    minimize     costᵀ g
    subject to   sum(g) = sum(D)
                 g_min ≤ g ≤ g_max
                 −F ≤ T(g − D) ≤ F

A **binding** limit has no spare capacity. Its shadow price measures the marginal value of relaxing that limit. A **power transfer distribution factor (PTDF)** approximates how a transfer changes flow on a facility. A high shadow price has little effect on a path that barely loads the constrained facility.

In the simplified auction LP, the operator maximizes accepted bid value subject to bid limits and simultaneous feasibility. If x is accepted MW, A maps rights to flows and F_available accounts for prior commitments, the constraint is −F_available ≤ Ax ≤ F_available. The shadow prices of those limits help determine path prices. The DA and auction systems can use different outage assumptions, capacities and topologies. These LPs motivate our model. We do not reconstruct MISO's proprietary clearing engines.

### Estimating the network is an inverse optimization problem

We see congestion prices and shadow prices but lack the full operational network. Let X be hours by constraints of signed DA shadow prices and Y be hours by nodes of MCC relative to INDIANA.HUB. We recover a matrix B of **effective sensitivities**. Each column represents a location. The exposure of a path to constraint k is eᵢₖ = Bₖ,d − Bₖ,s.

    minimize over B    ½ ‖Y − XB‖²_F + ½ λ ‖B‖²_F
    bounded version    −1 ≤ Bₖ,n ≤ 1

The squared norm adds squared errors across entries. The penalty shrinks unstable coefficients when constraints move together. The reference column is zero by construction. The unrestricted solution is ridge regression. The bounded version is a **quadratic program (QP)** solved using a shared matrix and an active-set method that enforces bounds where needed. The ±1 limit is a modeling regularizer. Composite constraints, contingencies and changing network conditions make it an imperfect universal physical rule. The accounting and omitted-exposure tests use ridge. The physical compression and downside exercises use the bounded QP.

With the delivery month's **realized** shadow prices supplied, root mean squared error (RMSE) falls from $14.804/MWh for the historical mean to $10.350 for ridge and $10.346 for the QP. The gap between the two fits is tiny. The bounds improve interpretability more than accuracy. A stability penalty reduced coefficient movement but barely changed error. See [reconstruction](../poster/data/grid-reconstruction.csv) and [rolling results](../poster/data/rolling-summary.json). This checks how well the estimated mapping works given the event. Forecasting would also require anticipating the event.

## 5. Did the original factor model improve pricing?

**Singular value decomposition (SVD)** finds a small set of spatial patterns that summarize a large hourly price matrix. For physical factors, compress the QP-fitted congestion matrix. For statistical factors, compress observed congestion directly. Keep the leading three directions and align them with the initial basis so that arbitrary sign flips and rotations are less disruptive. A path's loading is the sink row minus the source row. SVD is optional for the later named constraint groups.

Each month and class, regress the vector of realized nodal target profits on an intercept and those three node patterns. The slopes are that month's factor returns. The intercept absorbs a common reference difference. This step uses delivery outcomes. To reduce mechanical fitting, we withhold the groups containing the tested path's endpoints from factor estimation, including the corresponding market portfolio.

For each recurring path-class i, estimate across months

    Gᵢₜ = αᵢ + βᵢ₁ F₁ₜ + … + βᵢₖ Fₖₜ + errorᵢₜ

Beta measures co-movement with realized factors. **Alpha** is average profit left unexplained after accounting for those exposures. We compare mean absolute alpha so opposite signs cannot cancel, and the fraction whose intercept differs significantly from zero at a nominal 10% level.

![Pricing comparison](../poster/figures/04_pricing.png)

| Model | 2021–25 mean absolute alpha | Significant share | 2024–25 mean absolute alpha | Significant share |
|---|---:|---:|---:|---:|
| MW market | $0.306 | 20.76% | $0.352 | 22.50% |
| Physical, three factors | $0.259 | 17.30% | $0.350 | 23.98% |
| Statistical, three factors | $0.258 | 17.94% | $0.360 | 24.49% |

[Underlying table](../poster/data/pricing.csv). The pooled comparison requires at least 36 months of observations. The later check requires 16 of 24 months. It fixes rank using 2021–23 and re-estimates path regressions in 2024–25. These periods overlap the pooled sample. Earlier exploration saw these dates. Differences in path composition and precision also matter.

The physical model improves both pooled metrics versus the market. Its performance is close to statistical SVD. The later advantage is negligible and the significance-share ranking reverses. Counting many individual tests introduces false positives. A lower share alone can also reflect noisier estimates. The results do not support a durable advantage unique to network information.

## 6. Which constraints contributed the money?

Experiment E1 uses the auction **for the delivery product itself**. Sum each constraint's signed DA shadow prices over covered hours to get Sₖ. Map its auction marginal cost to the DA sign to get λᴬₖ. Then

    Yᵢ − Pᵢ = Σₖ eᵢₖ (Sₖ − λᴬₖ) + Mᵢ

Multiply by awarded MW and aggregate by group. A known constraint uses its estimated exposure. An unseen ID on a known line can use a representative exposure. Wholly new devices lack a reliable exposure. Their effects enter the residual along with estimation error and differences between networks.

Mᵢ is the payment the map does not reach. A constraint the auction does not list is not missing from its model: the auction expected it not to bind and priced it at zero, so λᴬₖ = 0.

We group constraints by their history in the estimation window. A constraint is **seen** if it bound there. Everything else is **unseen**: new IDs and new contingencies on known lines, which borrow the exposure of their line's most active constraint, and M. In 2021–24:

| Group | $M | t |
|---|---:|---:|
| Seen, persistent | 15.8 | 0.84 |
| Seen, regular | 18.9 | 1.49 |
| Seen, sporadic | 8.0 | 0.61 |
| New constraint ID | 7.3 | 1.24 |
| New contingency on a known line | 32.2 | 4.29 |
| Not reached by the map (M) | 117.5 | 5.42 |
| **Total** | **199.6** | 4.35 |

Seen congestion earns $42.7M (t = 1.21), so familiar constraints are priced about right. Unseen congestion earns $157.0M (t = 6.36), positive in 88% of months and $28–48M in every year. The map is not noise: with the auction's own marginal costs it reproduces 95.4% of what buyers paid, against 21% for a shuffled map. M is not a linking failure either, because only $24.5M of charge is unassigned against $141.9M of missed DA payments. In the [final report](MISO_FTR_Final_Report.pdf) this is Section 5.1, the first results section; Appendix A gives the linking rules with a worked example, the fit and coverage figures, and the group, refit, ridge-weight and shuffled-map tables. See also the [attribution paper](attribution/attribution.pdf) and its [tables](attribution/tables/attribution_groups.csv).

## 7. Could a buyer identify the profitable exposure ahead of delivery?

Experiment E2 moves back to the **previous published auction list**. For each path, multiply its estimated sensitivities by the corresponding historical average hourly shadow payments and sum within three groups.

- **Listed** includes monitored families on that previous list.
- **Recently omitted** includes unlisted constraints that bound in the last three months of the estimation window.
- **Older omitted** includes the remaining unlisted constraints in the window.

We regress path target profit each month and class on a constant, current clearing price per hour and these three loadings, weighting by awarded MW. Extreme observations are capped at the 1st and 99th percentiles. This is a monthly cross-sectional, or Fama–MacBeth-style, calculation. The slopes f are realized factor returns in dollars of profit per dollar of historical exposure. The primary contrast is d = f_recent − f_listed. It is a relative slope, not a portfolio return in $/MWh.

![Relative premium](../poster/figures/03_network_test.png)

| Period | Average d | Newey–West t | Two-sided p |
|---|---:|---:|---:|
| Development, 2021–24 | 0.095 | 1.09 | 0.281 |
| Reserved year, 2025 | 0.264 | 2.00 | 0.070 |
| Combined, 2021–25 | 0.129 | 1.73 | 0.090 |

[Monthly slopes](../poster/data/network_months.csv) and [test results](../poster/data/network_test.csv). A t-statistic expresses an estimate in estimated standard errors. Newey–West adjusts for varying volatility and correlation across nearby months, here using three lags. A two-sided p-value asks how unusual an estimate at least this far from zero would be under the null and the test assumptions. It is not the probability the hypothesis is false. Twelve months make the uncertainty calculation especially fragile.

The [frozen development test](../research/experiments/E2-network-factor-model/spec.md) required several conditions including t ≥ 2.5. It failed. The 2025 direction is encouraging, with ten positive months. The [2025 slopes](../poster/data/annual_network_slopes.csv) were +0.085 for recently omitted and −0.179 for listed. Much of the difference comes from weak listed exposure. The 95% interval still includes zero. Other parts of the project had already used 2025, so this was a reserved year only for these experiments.

**Forecast check.** Estimate coefficients through m−2 and apply them to the current cross-section. Compare squared errors with a class-specific expanding historical mean. Across 2022–25, [out-of-sample R²](../poster/data/B_oos_r2.csv) is −0.0166 for the network, −0.0146 for price alone and −0.0113 for a recent/older history split. Negative means the simple mean had smaller squared error. In 2025 alone the network improved on price alone (−0.0010 versus −0.0056) while remaining below zero. Current prices, award weights and the available path universe are known after clearing, so this is a conditional forecast exercise.

The [separate E2 pricing check](../poster/data/A_alpha_summary.csv) averages residuals on paths excluded from the cross-sectional fit. Adding the network increases mean absolute residual from $0.261 to $0.273/MWh. This uses a price-only benchmark and different paths. It does not contradict the earlier time-series comparison with the MW market.

## 8. A simpler signal and a harder test

What if people require compensation for the possibility of particularly bad congestion outcomes? For each path, take the worst 5% of historical hourly sink-minus-source congestion differences and negate their average. A larger score means worse historical downside. Sort paths within each month and class. Compare subsequent average target profit in the top fifth with the bottom fifth, then average the two classes equally.

![Downside spreads](../poster/figures/02_downside.png)

The [grid-based spread](../poster/data/risk_spreads.csv) is $0.509/MWh. Computing the score directly from observed price history gives $0.512. The two rankings correlate at 0.998 and the paired spread difference has p = 0.706. Almost the same paths end up in the extremes.

Within five groups of similar clearing prices, the spread is $0.402/MWh (t = 4.28). Dropping 2022 leaves $0.309 (t = 3.76). Each [annual price-conditioned spread](../poster/data/annual_spreads.csv) is positive. The negative-price versus positive-price spread difference is itself imprecise (p = 0.289). Downside is a promising **exploratory association**. We tried multiple characteristics, and price bins do not remove every confounder. The evidence cannot establish why buyers earn it.

## 9. How the portfolio optimizer uses the evidence

**Conditional value at risk (CVaR)** at 95% measures average loss in the worst 5% of scenarios, allowing fractional weight at the boundary. A higher value means worse losses. This differs from the individual path score above. Here the optimizer considers how paths move together on the same historical days.

For each class, take the 400 largest awarded paths by MW. Construct one scenario per historical day with relevant hours. The historical model uses daily congestion less the clearing price per hour. The characteristic model forecasts the mean using lagged coefficients on observed downside, mean, volatility and price, then adds historical daily deviations from their means. It uses observed history because the grid delivered nearly identical downside ranks.

Let x be MW allocations, μ expected path profits, rₛ scenario profits, η a loss threshold, zₛ the excess over that threshold and S the number of days. The LP is

    maximize     μᵀx
    subject to   sum(x) = 100 MW,    0 ≤ xᵢ ≤ 5 MW
                 zₛ ≥ −rₛᵀx − η,    zₛ ≥ 0
                 η + Σₛ zₛ / (0.05 S) ≤ L

The 5 MW cap forces at least 20 paths. The solver first finds the smallest feasible risk limit, then the risk of the maximum-mean allocation. θ moves L between those endpoints. A value of 0.5 means halfway between the two risk limits. It does not mean a 50% loss probability.

![Retrospective allocation](../poster/figures/05_portfolio.png)

[2022–25 outcomes](../poster/data/cvar-frontier.csv), in $/MWh, average the two classes and then the months. Tail loss is the average of within-month daily CVaRs.

| Allocation | Mean target profit | Realized tail loss |
|---|---:|---:|
| Equal weight | 0.093 | 0.347 |
| Characteristic model, θ = 0 | 0.057 | 0.415 |
| θ = 0.50 | 0.451 | 3.636 |
| θ = 0.75 | 0.495 | 4.002 |
| θ = 1 | 0.487 | 4.336 |

At θ = 0.50 the profit improvement over equal weighting has p = 0.060, with much larger losses on bad days. At θ = 1, realized profit falls slightly while risk increases further. Optimization guarantees properties under the input scenarios. Future congestion can differ sharply. The historical minimum-CVaR portfolio even beats equal weight on mean divided by monthly standard deviation over the full window, but loses that advantage in 2024–25. There is no stable dominance here.

## 10. What to defend and what to investigate next

**The strongest conclusion** is that the network helps explain the origin of congestion payments. Its additional value for predicting which paths earn a premium is uncertain. Downside exposure is the most consistent characteristic in the current sample, and straightforward price history captures nearly all of that signal.

For a stronger follow-up, prioritize three tasks.

1. Match the largest unseen payments to dated outage records, to confirm that they come from network changes the auction did not model.
2. Freeze the downside specification and test fresh delivery months with actual publication timestamps, a pre-auction eligible set and bid-price uncertainty. Preserve the same-history comparison.
3. Replace target payouts with funded settlements and model bid acceptance, collateral, transaction costs and stress scenarios. Only then evaluate whether the portfolio is implementable.

For figures and source tables see the [poster kit](../poster/README.md). The [reproduction guide](../README.md) and [dated log](../RESEARCH_LOG.md) identify code, inputs and prior results.
