# A Power System Factor Model for Financial Transmission Rights

**Shuchen He and Dylan Xu**

Massachusetts Institute of Technology · 15.S09 Optimization of Energy Systems · Fall 2026

[Paper](report/MISO_FTR_Final_Report.pdf) · [LaTeX source](report/Final/main.tex) · [Replication guide](docs/reproduction.md) · [Exhibit sources](report/FinalEvidence/README.md)

## Research question

How much of the profit on financial transmission rights (FTRs) can buyers explain using public information about transmission constraints? We study monthly auctions in the Midcontinent Independent System Operator (MISO) market. For each right, we subtract the auction charge from the contractual day-ahead congestion payment and divide by the number of covered hours. This measure excludes funding adjustments, transaction costs and collateral..

## Findings

- **Attribution.** In the 2021–2024 linked sample, the estimated network map accounts for 95.4% of aggregate auction charges and 80.7% of contractual payments. The $117.5 million residual includes potential matching and estimation errors.
- **Pricing.** Over 2021–2025, three grid factors reduce mean absolute pricing errors by 15.3% relative to an awarded-MW-weighted market benchmark. Three statistical factors achieve a 15.6% reduction. The evidence for a distinct physical risk premium remains inconclusive.
- **Portfolio choice.** In 2022–2025, preserving historical days across paths yields a realized average tail loss of $0.415/MWh versus $0.570/MWh for independently shuffled scenarios. Each design minimizes its own estimated conditional value at risk. The exercise conditions on observed awards and prices.

## Verify the results

Run these commands from the repository root with Python 3.13. After installing the dependencies, the checks use the included estimates and require no market downloads.

~~~sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-acquisition.txt -r requirements-figures.txt
make check
.venv/bin/python -m report.FinalEvidence.check
~~~

The [replication guide](docs/reproduction.md) covers acquisition, historical input checks, estimation and evaluation. The [data manifest](DATA_MANIFEST.csv) records coverage, source URLs and checksums. Raw archives and intermediate caches are stored locally. The 2025 evaluation has already been conducted. Its original access controls support a deliberate replay.

## Repository structure

| Directory | Contents |
| --- | --- |
| [miso_ftr](miso_ftr) | Monthly panel construction, network recovery, asset pricing, portfolio optimization and visualization |
| [research/experiments](research/experiments) | Constraint linkage, attribution, exposure tests and network diagnostics |
| [research](research) | Configuration and saved estimates |
| [scripts](scripts) and [tests](tests) | Acquisition, reconciliation, figure builds and validation |
| [report/Submission](report/Submission) | MISO audit scripts and reference estimates |
| [report/attribution](report/attribution) | Standalone paper on where FTR profit comes from, with figure script and supporting tables |
| [report/FinalEvidence](report/FinalEvidence) | Paired inference, Texas2k dispatch and sensitivity recovery |
| [poster](poster) | Presentation data and exhibits |
| [results](results) | Frozen v0.1 benchmark for the two original top-level scripts |

The [research log](RESEARCH_LOG.md) records methodological decisions, changes in coverage and negative results. For the synthetic validation, use the course version of Texas2k specified in the [replication instructions](report/FinalEvidence/README.md).
