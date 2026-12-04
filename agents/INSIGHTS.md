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
- This is a known pattern in the FTR literature (Opgrand et al. 2022; Birge, Hortaçsu, Mercadal & Pavlin 2018). It is not our contribution.

## I8. Earlier repo result to build on
- Fama–MacBeth premia on 3 SVD modes: none significant.
- MW-weighted market factor: mean ≈ $0.08/MWh, t ≈ 4–5 (`research/pricing-premia.csv`).
- Endpoint-excluded cross-fitting, Newey–West, and BH machinery already exist in `pricing.py`. Reuse them.
