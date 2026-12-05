# PI review 1 of proposals P1–P3 (2026-12-04)

The proposals are well built, and the critic's checks were useful: all cited numbers matched. But taken as a set, the proposals don't yet earn the network a place in the model. These points apply to everyone.

## General pushback (applies to every revision)
**G1. The network has to do something a trailing average can't.**
Exposure × window-average shadow price is, by construction, the path's trailing average congestion (P2: correlation ≈ 0.9995). Splitting that same number into buckets only moves this identity around. Each revised spec must therefore:
- state in one sentence what its network element can do that a trailing nodal-price average cannot;
- include a no-network benchmark that uses exactly the same information set.

**G2. Control for the auction price.**
The slope of realized payoff on price is about 0.78, so expensive paths lose and cheap paths win. The literature already documents this broadly: auction prices diverge from realized value (Opgrand et al. 2022, *Energy Journal* 43(3); Birge, Hortaçsu, Mercadal & Pavlin 2018, *Energy Economics* 75, limits to arbitrage in MISO). It is not our finding. Any pricing test must:
- use Y/H as the outcome with P/H as a regressor (equivalently, G with a P control);
- report the slope on P.

A network result only counts if it holds *beyond* price dispersion.

**G3. One primary hypothesis per spec, frozen now.**
The six probe months (2021-06, 2022-03, 2022-10, 2023-06, 2024-06, 2024-10) have been seen. Report the primary test on all 48 months, and on the 42 non-probe months as robustness. Name all threshold values now. Robustness variants are secondary and listed in advance.

**G4. Accessibility.**
Each spec gets one headline table and one figure that an FTR desk analyst would understand without the methods section. If a step needs a paragraph of statistics, cut it.

## Specific pushback
**P1 (engineer).**
- The "compression is lossy" result (0.74 → 0.41) tested a rank-one approximation (L × F), not the exact area split, as the critic flagged. Remove it.
- Drop the 12-slope area regression.
- New assignment: the 25% of congestion on constraint IDs the window never saw is the model's largest physical blind spot. A MISO constraint is a *monitored element under a contingency*. IDs that share a monitored branch, but have different contingencies or are re-numbered, should have similar shift factors: the base PTDF of the branch, adjusted through LODFs by the outage.
- Probe:
  - (i) What share of the unseen-ID shadow-price mass sits on a monitored branch (`Branch` field from `constraint_names()`, or the monitored part of `Constraint Name` before " FLO ") that *was* seen in the window?
  - (ii) Estimate B at the branch-family level: sum μ across IDs with the same monitored branch each hour, then fit ridge. Does reconstruction of monthly path payoffs improve over ID-level B, and does the unseen share fall?
- Keep the owner-area table as an exact, descriptive split only.

**P2 (quant).** This is the primary pricing test.
- Rewrite it as one cross-sectional regression per month and class, MW-weighted:
  `Y_i/H = a + c·P_i/H + b_pers·f_pers + b_trans·f_trans + b_other·f_other`.
- Primary statistic: d = b_trans − b_pers. Report its Fama–MacBeth mean with Newey–West (3 lags) t-statistic.
- Fix the inconsistency: the pass rule must test d, not just b_trans.
- Benchmarks, all also controlling for P:
  - (a) time split: the path's trailing nodal average from the last 3 window months vs the older 9;
  - (b) P3's placebo: random constraint buckets of the same size.
- Freeze the bucket thresholds now.
- Add a short power check: given the probe dispersion of d, what |t| would 48 months produce if the probe mean were the truth?

**P3 (desk).** Becomes the network risk and attribution model (Part 1), not a second pricing test. Fold the rare-costly bucket into P2 as a robustness variant.
- For each delivery month and class, measure how well each of the following explains the cross-section of realized monthly path payoffs Y (R² across paths, MW-weighted):
  - (a) trailing path average: ex ante, no network;
  - (b) window B × realized constraint prices: "the network explains the payoff given which constraints bound". This is reconstruction, not a forecast;
  - (c) (b) split into seen-in-window and unseen constraints, by shadow-price mass and by payoff share. Drop the in-month oracle B: it is overfit.
- Add one desk-style figure: a waterfall of the constraint contributions for 2–3 large paths in one month.
- Bring the owner-area split from P1 into this table.

## Output expected from each revision
An updated proposal file (same name, with a "Revision 1" section on top), new probe numbers with their source files, and a frozen spec block that an implementer can code without asking questions.
