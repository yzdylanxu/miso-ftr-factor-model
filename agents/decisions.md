# Parent decision log

## 2026-12-04 — Setup (M0)
- Branch `agent-factor-model`; AGENTS.md renamed to CLAUDE.md, standing rules appended.
- Holdout: 2025 delivery months locked in `agents/data_access.py` (unit test `tests/test_holdout_lock.py`). Earlier repo results already used 2025; the lock covers choices made by agents from here on.
- Downloaded the missing 2020 warmup reports, the Dec 2020 auction and the April 2023 daily supplements into `data_acquired/`; all SHA-256 hashes match DATA_MANIFEST/april-sources.
- Pilot v0.1 rerun matches `results/` on all 11 tables (differences ≤ 1e-11). Five-year panel rebuilt: `prompt-60.csv`, `prompt-reconciliation.csv`, `constraint-years.csv` unchanged.
- Model tiers: parent Opus; proposers, implementers and verifiers Sonnet; critic, reader and numbers checks Haiku.
- Five-year rolling + pricing rerun (`rolling_factors.py`, `summarize_rolling.py`, `pricing.py`) reproduces committed `research/` outputs: max relative difference ≤ 1e-10 in every reported number; only the QP diagnostic `kkt_residual` moves (≈1e-7 absolute, solver tolerance). Committed files kept unchanged.
