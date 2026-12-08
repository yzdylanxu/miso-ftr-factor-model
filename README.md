# A Power System Factor Model for Financial Transmission Rights

**Shuchen He and Dylan Xu · Massachusetts Institute of Technology**

[Final report (PDF)](report/MISO_FTR_Final_Report.pdf) · [LaTeX source](report/Submission/main.tex) · [Illustrated walkthrough](report/WALKTHROUGH.md) · [Poster figures and data](poster/README.md)

A financial transmission right (FTR) pays the difference in congestion prices between two locations. Can public information about transmission constraints explain which rights earn more after auction costs?

In the Midcontinent Independent System Operator (MISO) market, grid factors improve on a single volume-weighted market factor. An equally sized statistical model achieves a similar improvement. The portfolio experiments show why it matters to preserve simultaneous losses across paths when optimizing tail risk. The outcome is contractual target profit. Actual cash funding, collateral and trading costs are outside the study.

The five-year analysis covers 2021–2025 with 2020 history. The revised auction accounting covers **2021–2024**. The 2025 evaluation is complete and its original access guard remains in place.

## Verify the saved evidence

From the repository root with Python 3.13, install the pinned dependencies and run the offline checks. No raw market files are needed after installation.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-acquisition.txt -r requirements-figures.txt
make check
```

To run without Make, use `.venv/bin/python -m unittest discover -s tests -v` followed by `.venv/bin/python -m report.Submission.verify`.

## Reproduce the study

The [pipeline guide](docs/reproduction.md) gives the data acquisition, baseline and estimation commands in order. The [report guide](report/Submission/README.md) maps exhibits to source tables and explains the revised accounting, optimization experiments and PDF build. Raw archives and caches stay local. Check the [manifest](DATA_MANIFEST.csv) and original pilot hashes before refitting.

| Location | Purpose |
| --- | --- |
| [miso_ftr/data](miso_ftr/data) | Monthly auction, congestion and constraint panels |
| [miso_ftr/network](miso_ftr/network) | Rolling exposure estimation, rank selection and path characteristics |
| [miso_ftr/pricing](miso_ftr/pricing) | Factor payoffs, matched regressions and sensitivity tests |
| [miso_ftr/portfolio](miso_ftr/portfolio) | Downside risk and conditional value-at-risk optimization |
| [miso_ftr/figures](miso_ftr/figures) | Plots from saved estimates |
| [agents/experiments](agents/experiments) | Linked auctions, network experiments and exploratory diagnostics |
| [scripts](scripts) · [tests](tests) | Acquisition, audits, poster builds and regression checks |
| [research](research) · [research log](RESEARCH_LOG.md) | Estimates, design choices and dated findings |

Run modules from the repository root, for example `.venv/bin/python -m miso_ftr.data.panel` once inputs are in place. The two top-level Python scripts and [supplied results](results) preserve the original v0.1 benchmark. Earlier log entries use the filenames current at the time.
