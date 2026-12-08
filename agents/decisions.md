# Parent decision log

## 2026-12-04 — Setup (M0)
- Branch `agent-factor-model`; AGENTS.md renamed to CLAUDE.md, standing rules appended.
- Holdout: 2025 delivery months locked in `agents/data_access.py` (unit test `tests/test_holdout_lock.py`). Earlier repo results already used 2025; the lock covers choices made by agents from here on.
- Downloaded the missing 2020 warmup reports, the Dec 2020 auction and the April 2023 daily supplements into `data_acquired/`; all SHA-256 hashes match DATA_MANIFEST/april-sources.
- Pilot v0.1 rerun matches `results/` on all 11 tables (differences ≤ 1e-11). Five-year panel rebuilt: `prompt-60.csv`, `prompt-reconciliation.csv`, `constraint-years.csv` unchanged.
- Model tiers: parent Opus; proposers, implementers and verifiers Sonnet; critic, reader and numbers checks Haiku.
- Five-year rolling + pricing rerun (`rolling_factors.py`, `summarize_rolling.py`, `pricing.py`) reproduces committed `research/` outputs: max relative difference ≤ 1e-10 in every reported number; only the QP diagnostic `kkt_residual` moves (≈1e-7 absolute, solver tolerance). Committed files kept unchanged.

## 2026-12-04 — Ideation round 1 (M1)
- Workflow `ftr-ideation` (3 Sonnet proposers + 1 Haiku critic, ~199k subagent tokens, ~5 min). Proposals P1 engineer (owner-area split), P2 quant (persistence buckets), P3 desk (attribution + rare-costly bucket).
- Key probe facts: network fair value ≡ trailing path average (corr ≈ 0.9995); (fair value − price) does not predict profit (corr −0.006); price over-dispersed (slope of Y/H on P/H ≈ 0.78); window-B reconstruction of monthly path payoff R² ≈ 0.50; ~25% of monthly |μ| mass on constraint IDs unseen in the window.
- User asked the PI to push back before deciding. PI review: `agents/reviews/PI-review-1.md`. Points: network must beat a same-information trailing benchmark; control for auction price; one frozen primary hypothesis; accessibility. Reassignments: P1 → monitored-branch families for unseen constraints; P2 → primary price-controlled pricing test; P3 → network risk/attribution model (Part 1).

## 2026-12-04 — Revision round 1
- Workflow `ftr-revision-1` (3 Sonnet revisers, 3 Haiku checkers). Haiku checkers found substantive errors: P1 coverage pass claimed but rule fails (77% < 90% of months); P2 gate loosened after seeing power (−2.5 → −2.0) and placebo lines quoted uncentred; P3 waterfall dropped minus signs and Y-on-P slope unreconciled.
- PI decisions in `agents/reviews/PI-review-2.md`. Core model = P3 network factor model (attribution/risk); P1 → physics validation + robustness; P2 → optional pricing test with Rev-0 gate restored. Awaiting user Gate 1.

## 2026-12-04 — User feedback after Gate 1; round 2 launched
- User: reconstruction with realized μ is the DC-OPF identity, so it only checks PTDF accuracy (INSIGHTS I2). Pointed to traded constraint returns S_k − λ^A_k and alpha tests. Asked for a more ambitious design, agent discussion, and an insights file.
- PI: created `agents/INSIGHTS.md` (I1–I8); charter "Current direction" = constraint excess-return factor model; added holdout-locked `load_auction(m)` (prompt product nodal φ and BindingConstraint rows).
- Workflow `ftr-round2-auction-constraints`: 4 Sonnet explorers (inverter: λ^A via nodal regression; matcher: auction BindingConstraint ↔ DA device matching; designer: traded factors, alpha tests, X_k decomposition; skeptic: literature), a discussion round, and a Haiku checker.

## 2026-12-04 — Round 2 outcome and E1 decision
- Workflow `ftr-round2-auction-constraints`: 4 explorers + 3 of 4 discussion responses (inverter's response failed its schema) + Haiku checker (11/14 numbers verified; flagged delivery-month calibration c and oracle B as look-ahead, and several identity-like claims).
- New insights I9–I13 recorded (ID bridge λ^A = −MC; network fit 0.97/0.87; auction updates familiar devices but not new ones; over-dispersion = shrinkage + selection; market profit ≈ income from congestion the auction does not price). I7 citation corrected.
- Decision: E1 frozen spec `agents/experiments/E1-constraint-excess/spec.md`. Observed λ^A (Tier-1 −MC) only; inversion used only as a network-fit diagnostic; no delivery-month calibration; placebo listing past-only (m−6); binding-frequency-matched comparison against a history price to separate mispricing from selection; group factors are exact market profit accounting; alpha test secondary.

## 2026-12-04 — E1 verified (Gate 2 pending)
- Workflow `ftr-E1-build-verify`: Sonnet implementer → Sonnet independent verifier (accept; all headline numbers reproduced with own code) + Haiku auditor (fix_needed: point-in-time names, calendar hours, wording/tautology labels, --final config freeze) → Sonnet fixer (all fixed; numbers barely moved). Commit 7312f61.
- Recorded I14; amended I11 (round-2 history benchmark bug; history list covers seen mass better than the auction).
- Holdout `--final` run blocked by the permission classifier (unlocking FINAL_HOLDOUT). Escalated to user at Gate 2 together with the E2 (ex-ante unlisted-constraint exposure) proposal.

## 2026-12-04 — Gate 2: user chose E2
- User asked whether E1 is still a factor model. PI answer: E1 is a fundamental-model accounting decomposition (known loadings × realized constraint excess returns); a factor model needs ex-ante loadings, estimated factor returns, premia and a pricing restriction. User: "move to E2 to make it more like a factor model."
- E2 frozen spec `agents/experiments/E2-network-factor-model/spec.md`: BARRA-style monthly cross-sections of path profit on ex-ante loadings x_ig = Σ_{k∈g} e_ik λ^H_k / H for groups LISTED / OMIT-RECENT / OMIT-OLD, defined by the previous month's published auction list; price control; time-split (no-network) benchmark and joint model; primary d = f_R − f_L; cross-fitted alphas; out-of-sample expected-profit test and network-sorted quintile portfolio. Holdout still pending user permission.

## 2026-12-04 — E2 verified: primary test fails
- Workflow `ftr-E2-build-verify`: verifier accept (13/13 reproduced, 1,728 slopes to 3e-5); auditor fix_needed (OOS R² benchmark used pooled future mean; alpha sample selected on future presence; family-level listing breadth) → fixer changed only the R² benchmark to an expanding t−2 mean and added labelled diagnostics; primary unchanged (d 0.0955, t 1.09, FAIL).
- Recorded I15. Next: user decision on the 2025 holdout (E1 + E2, once) and the report.

## 2026-12-04 — Report (Gate 3)
- **Holdout:** the user chose to go straight to the report. The 2025 holdout was **not run** and stays locked.
- **Workflow `ftr-report`:** a Sonnet writer, then three reviewers (Haiku industry reader; Sonnet numbers checker, which verified about 157 of 165 numbers and flagged 8 issues, none affecting a headline; Haiku skeptic, which flagged overclaiming), then a Sonnet reviser.
- **PI edits:** added a bottom-line box; moved token sourcing to this file.
- **Output:** `report/ftr_factor_model_agents.md`, with figures in `report/figures/`. There is no PDF because no TeX or pandoc is installed.

### Token use table
Subagent tokens per workflow, as reported by the workflow harness:

| Workflow | Tokens |
|---|---|
| Ideation | ~199k |
| Revision 1 | ~600k |
| Round 2 | ~779k |
| E1 | ~611k |
| E2 | ~509k |
| Report | ~515k |

The parent (Opus) session is not included.

## 2026-12-05: E1v2 and the E1-only report
**User requests.**
- Explain the matching and the fit check, then regenerate E1.
- Write an E1-only report in LaTeX, commit it, and push it to the branch.

**PI choices.**
- E1 is kept frozen. The rerun is a new experiment, `E1v2-linked-auction`, with the same spec, thresholds and B.
- The new linking is: Tier-1 → exact (point-in-time codebook) → branch-level → none.
- Two additions: the mismatch split (A2) and a utility-area block holdout in the fit check.
- One sensitivity: the hierarchical ridge, with penalties 1e4 / 1e5, which are a choice, not tuned.

**Diagnostic.** M rose by $98M. I checked whether this is over-attribution and found it is not: the relinked charges fit path prices better (R² 0.665 vs 0.632 on 14 sample class-months) and total 95% of actual charges.

**Report workflow `e1v2-report`.** A Sonnet writer, then a Sonnet numbers checker and a Haiku industry reader, then a Sonnet reviser. Output: `report/e1_constraint_accounting.tex`.
