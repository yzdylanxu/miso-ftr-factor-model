# Final report and evidence

The editable report uses pdfLaTeX with main.tex as root. The body is ten letter pages. References and two technical appendices follow it. The standalone Overleaf ZIP contains all the required TeX and vector figure files.

## Reproduce from saved tables

Run commands from the repository root. Use the project Python 3.13 environment with the three requirement files in the root README. No network or raw reports are needed for this check. Figures are built from the saved estimates. The tables in the manuscript are typeset in LaTeX.

~~~bash
export PYTHONPATH=.
export MPLCONFIGDIR="$PWD/work/mpl"
.venv/bin/python report/Submission/verify.py
.venv/bin/python report/Submission/figures.py
(cd report/Submission && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)
~~~

The numerical audit, coefficient and aggregation outputs are retained here. All times are measured samples and will vary. The figure builder also writes reusable PNG versions.

## Refit from market inputs

Use the [pipeline guide](../../docs/reproduction.md), in order, for acquisition, pilot verification, monthly caches, rolling factors, pricing, grid characteristics, portfolio and final evaluation. The raw archives and pickle caches are excluded from this distribution. Restore original inputs at the manifest paths or use the acquisition downloader and the April supplement. Some URLs for initially supplied archives were inferred, as recorded in DATA_MANIFEST.csv. Compare checksums before attributing changes in results to code. The held-out-year run has already been evaluated.

After generating the caches, run these from the same root. The paired experiment makes 768 optimization calls on 96 month-by-class samples using four scenario designs and two LPs per design. It fails if the synchronous control differs from the stored minimum-risk allocation outcomes by more than 0.0001.

~~~bash
export PYTHONPATH=.
export MPLCONFIGDIR="$PWD/work/mpl"
.venv/bin/python report/Submission/audit.py
.venv/bin/python report/Submission/check_2025.py
.venv/bin/python report/Submission/dependence.py
.venv/bin/python report/Submission/figures.py
.venv/bin/python report/Submission/verify.py
.venv/bin/python -m unittest discover -s tests
~~~

## Revised constraint linking

The accounting tables in evidence come from Shuchen He's agent-factor-model revision 0cf7bef815b0122a0aaf49db779ca690a80dd590, folder agents/experiments/E1v2-linked-auction/tables. The exception is alpha.csv, a frozen four-year regression reference from the poster. The report uses only the historical-window columns of M_oracle_summary.csv. No odd/even result is used. The money section also cites the delivery-month refit (M_oracle_base_tstats.csv, M_oracle_base_by_year.csv), the shuffle placebo (P_shuffle_means.csv, mean of five draws) and seen_vs_unseen_stats.csv from report/poster. This repository incorporates the revised scripts in their original relative folder so that a main checkout does not have to change branches. Run in a fresh copy with the earlier E1 development cache present. run.py and its follow-ups write results into that experiment's tables directory. The evidence directory preserves the input snapshots used for the report. Review differences before refreshing it.

~~~bash
export OMP_NUM_THREADS=4
D=agents/experiments/E1v2-linked-auction
.venv/bin/python "$D/run.py"
.venv/bin/python "$D/extra_figures.py"
.venv/bin/python "$D/fit_benchmark.py"
.venv/bin/python "$D/u_split.py"
.venv/bin/python "$D/m_oracle.py"
.venv/bin/python "$D/summary_numbers.py"
~~~

## Evidence map

- Section 4 uses DATA_MANIFEST.csv, research/april-gap-checks.csv, research/rolling-fit.csv, poster/data/prompt-60.csv, and the solver timing files in this folder.
- Section 5.1 uses dispatch.csv. Mesh 0 means radial and mesh 1 includes the tie. Columns pA through pC are demand duals and relief is the positive value of relaxing the upper A–B constraint.
- Section 5.2 and Figure 1 use poster/data/rolling-summary.json, grid-reconstruction.csv and the revised linked-auction tables E_benchmark.csv and A2_group_dollars_with_U_split.csv in evidence.
- Section 5.3 uses S_coverage.csv, S_pooled_seen.csv, L1_link_status_mc_share_by_year.csv and M_oracle_summary.csv. Section 6's earlier residual sums 2021–24 from poster/data/annual_accounting_millions.csv. That earlier linkage cannot extend the revised estimates.
- Table 1 uses same_paths.csv for the fixed cohort, poster/data/pricing.csv for the original pooled and later comparisons, and research/grid-pricing.csv for validation. Counts refer to path-class pairs.
- Sections 5.5–5.6 and Figure 2 use poster/data/risk_spreads.csv, cvar-frontier.csv and cvar-monthly.csv, plus this folder's portfolio_windows.csv, dependence.csv, paired.csv and annual_stress.csv. The three shuffled draws are averaged before monthly inference. The exclusion of 2022 is an exploratory check. The placebo compares the minimum attainable risk of each design, not portfolios at an identical absolute risk limit.
- Appendix B uses poster/data/network_test.csv and B_oos_r2.csv. The slope contrast is a separate test from Table 1.

The root project has a separate, older agent development report. Use the present report for the final conclusions.
