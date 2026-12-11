# Evidence for the full-width final report

Run commands from the repository root. The [manuscript](../Final/main.tex) uses the [MISO estimates](../Submission/) and the additional diagnostics here. The original MISO estimates are archived at commit 245f4b631cd48079b72625aac38473a214de8fa7.

## Verify without downloading market data

Install Python 3.13 and the pinned packages described below. The separate replication ZIP includes the dispatch arrays for the Texas2k inverse problem. In a Git checkout, run the dispatch step below to obtain the arrays. The rebuilt tables and figure go into work/texas. All paths assume a POSIX shell.

~~~sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-acquisition.txt -r requirements-figures.txt
make check
.venv/bin/python -m report.FinalEvidence.check
export PYTHONPATH="$PWD"
export MPLCONFIGDIR="$PWD/work/mpl"
mkdir -p work/texas
(
  cd work/texas
  "$PYTHONPATH/.venv/bin/python" ../../report/FinalEvidence/texas/texas2k_validation.py ../../report/FinalEvidence/texas/duals.npz
  "$PYTHONPATH/.venv/bin/python" ../../report/FinalEvidence/texas/recovery_plot.py
)
~~~

The companion ZIP includes the compressed dispatch outputs in texas/duals.npz. In a source checkout without that file, use the full dispatch step below first and pass the resulting duals.npz to the validation script. For the MISO refit, use docs/reproduction.md and report/Submission/README.md. The existing 2025 evaluation is a replay.

## Re-solve the 351 synthetic dispatch cases

Obtain the course archive ercot2025_matpower_data.zip and verify the digest in texas/input.sha256. The file is the 15.S09 course version with hourly inputs and cost assumptions. It is not interchangeable with a generic Texas test case. Extract under work/texas, then run the following commands after setting the environment above.

~~~sh
(
  cd work/texas
  "$PYTHONPATH/.venv/bin/python" ../../report/FinalEvidence/texas/texas2k_dispatch.py ercot2025_matpower_data >dispatch.log
  "$PYTHONPATH/.venv/bin/python" ../../report/FinalEvidence/texas/texas2k_validation.py duals.npz
  "$PYTHONPATH/.venv/bin/python" ../../report/FinalEvidence/texas/recovery_plot.py
)
~~~

The signed line dual stored by SciPy is the sum of lower and upper bound marginals, the negative of the upper-minus-lower multiplier in the manuscript. The matching coefficient reverses sign. Score denominators use squared hub-relative prices around zero. Binding counts use nonzero duals above 1e-6 in magnitude. Solver versions can change duals at degenerate solutions.

## Exhibit sources

- Figure 1 diagrams the model inputs. Figure 2 uses report/Submission/dispatch.csv and the three-bus solver in audit.py. Both drawings are editable TikZ.
- Table 1 records the experimental design. Table 2 uses report/Submission/same_paths.csv and poster/data/pricing.csv.
- Figure 3 uses poster/data/cvar-frontier.csv and report/Submission/annual_stress.csv, dependence.csv and paired.csv.
- Appendix A (where the money comes from) holds Figures 4–5 and Tables 3–7. Figure 4 uses E_benchmark.csv and A2_group_dollars_with_U_split.csv in report/Submission/evidence. Figure 5 uses report/attribution/tables/monthly_seen_unseen_M.csv and S_coverage.csv. Tables 3–7 use L1_link_status_mc_share_by_year.csv, M_oracle_base_tstats.csv, A2_group_dollars_with_U_split.csv with report/attribution/tables/attribution_groups.csv, M_oracle_summary.csv with M_oracle_groups_by_lambda.csv, and P_shuffle_summary.csv. Files without a folder are in research/experiments/E1v2-linked-auction/tables.
- Rebuild Figures 3–5 with the module report.Submission.figures from the repository root. Its PDFs go into report/Final/figures.
- Table 8 (Appendix C) uses report/FinalEvidence/paired_comparisons.csv, which check.py builds from research/risk-checks-monthly.csv and research/cvar-monthly.csv. Figure 6 and Table 9 (Appendix D) use the Texas scripts and outputs in this supplement; copy the regenerated recovery.pdf from work/texas to report/Final/figures.
- Compile report/Final/main.tex with pdfLaTeX using latexmk -pdf -halt-on-error main.tex in report/Final. The Overleaf ZIP contains only manuscript sources and vector plots.
