# PI review 2: revisions and checker reports (2026-12-04)

Workflow `ftr-revision-1`: 3 Sonnet revisers and 3 Haiku checkers, about 600k subagent tokens, 17 minutes. The checkers found real errors in all three revisions. Verdicts: P1 minor fixes, P2 not ready, P3 minor fixes.

## Decisions
1. **Core model: P3, a network factor model of path payoffs.**
   - Loadings are the path's shift factors e_ik, estimated from the window before the auction.
   - Factor returns are the realized constraint shadow prices.
   - Report it as attribution and risk, not as a forecast.
   - Evidence: R² 0.57 across paths, compared with −0.06 for the trailing average and 0.12 for the trailing average scaled by the month's congestion level.
2. **Same-information benchmark (checkers on P1 and P3).** The checkers are right that "trailing average × one scalar" is not the same information.
   - The node-shuffled-B placebo is the cleanest same-information control. It uses the same realized constraint prices and the same B values with the network mapping broken. Its R² is about 0, so the information is in the network mapping.
   - Promote it to the main benchmark row. Keep the scaled trailing average as a secondary row.
3. **P1 branch families become a physics validation and a robustness result, not a second model.**
   - Same-monitored-line IDs have near-identical shift factors (cosine 0.85 vs 0.02). Fallback cuts unseen mass from 25% to 15%. The R² gain is small (+0.014, t 0.91) and changes sign at λ = 1e3.
   - Fix the coverage claim: the ≤ 0.67 ratio held in 37 of 48 months (77%), so the frozen coverage rule FAILS.
4. **P2 pricing test, reset to avoid moving the goalposts.**
   - The t gate goes back to the Rev-0 value of −2.5. The change to −2.0 was made after the power check, which is not allowed.
   - Drop criterion 5 as a gate. Report the time split side by side instead.
   - Centre the placebo.
   - Expected result: inconclusive. Power is about 15–30%.
   - Keep it only if the user wants a pricing component.
5. **Reconcile the slope of payoff on auction price.** Estimates disagree: 0.78 (P2 probe), 0.88 (checker pooled), 0.97 (P3 mean of monthly slopes). The implementer computes one canonical definition and reports it.
6. **Fixes for implementation.**
   - Waterfall price labels lost their minus sign.
   - Owner-area labels are ranked on full-sample mass (look-ahead for labels only). Rank on 2020 plus the window, or disclose it.
   - Define H as hours per class-month.
   - State the sign convention MCC_node ≈ Σ_k B[k,node] μ_k.
   - Use the matplotlib in the venv (install `requirements-figures.txt`).
