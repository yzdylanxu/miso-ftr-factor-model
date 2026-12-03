"""Quantify the pilot's constraint, evaluation, and reporting assumptions."""
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_analysis import peak_mask


def main():
    inputs = ROOT / "work/v0.1-inputs"
    rerun = ROOT / "work/v0.1-reproduction"
    frames = [pd.read_csv(p, skiprows=2, dtype=str) for p in sorted(inputs.glob("*_da_bc_HIST.csv"))]
    constraints = pd.concat(frames, ignore_index=True)
    constraints["date"] = pd.to_datetime(constraints["Market Date"], format="%m/%d/%Y", errors="coerce")
    constraints = constraints[constraints.date.between("2024-01-01", "2025-03-31")].copy()
    dates = pd.date_range("2024-01-01", "2025-03-31")
    keys = ["date", "Hour of Occurrence", "Constraint_ID"]
    dup = constraints[constraints.duplicated(keys, keep=False)]
    dup_groups = dup.groupby(keys)
    metadata = ["Constraint Name", "Branch Name ( Branch Type / From CA / To CA )", "Contingency Description"]
    names = constraints[["Constraint_ID", *metadata]].drop_duplicates()
    changed = names.groupby("Constraint_ID").size().loc[lambda s: s > 1]
    constraints["mu"] = pd.to_numeric(constraints["Shadow Price"].str.replace(r"[\$,)]", "", regex=True)
                                       .str.replace("(", "-", regex=False))
    nodal = pd.read_csv(rerun / "holdout_nodal.csv")
    paths = pd.read_csv(rerun / "holdout_paths.csv")
    coverage = pd.read_csv(rerun / "panel_coverage.csv", parse_dates=["auction", "start", "end"])
    domain = coverage[coverage.auction.eq(coverage.start) & ~coverage["product"].str.contains("Annual")]
    prompt = domain[domain.end.eq(domain.start + pd.offsets.MonthEnd(0))]
    contracts = pd.read_pickle(rerun / "buy_panel.pkl", compression=None)
    contracts = contracts[contracts.prompt]
    # Check accounting in float64 using the frozen pilot's endpoint sums.
    expected = (contracts.target_per_mw.astype("float64") - contracts.ClearingPrice) * contracts.MW
    hours = pd.date_range("2024-06-01", "2024-06-30 23:00", freq="h")
    details = {
        "days_without_reported_constraint_rows": dates.difference(constraints.date.unique()).strftime("%Y-%m-%d").tolist(),
        "constraint_ids_with_multiple_metadata_tuples": int(len(changed)),
        "constraint_ids_in_sample": int(names.Constraint_ID.nunique()),
        "duplicate_key_groups": int(len(dup_groups)),
        "duplicate_key_groups_with_multiple_metadata_tuples": int(
            (dup[[*keys, *metadata]].drop_duplicates().groupby(keys).size() > 1).sum()),
        "duplicate_key_groups_with_multiple_reported_price_strings": int(
            (dup_groups["Shadow Price"].nunique() > 1).sum()),
        "negative_shadow_price_rows": int(constraints.mu.lt(0).sum()),
        "positive_shadow_price_rows": int(constraints.mu.gt(0).sum()),
        "ridge_beats_mean_nodal_slices": int(nodal.ridge.lt(nodal["mean"]).sum()),
        "ridge_beats_mean_path_class_slices": int(paths.ridge.lt(paths["mean"]).sum()),
        "monthly_unseen_constraints_min": int(nodal.unseen_constraints.min()),
        "monthly_unseen_constraints_max": int(nodal.unseen_constraints.max()),
        "summary_prompt_denominator_extra_rows": int(domain.awards.sum() - prompt.awards.sum()),
        "prompt_profit_accounting_max_abs_error_dollars": float((expected - contracts.target_profit_dollars).abs().max()),
        "june_2024_peak_hours": int(peak_mask(hours).sum()),
    }
    out = ROOT / "research/v0.1-assumption-audit.json"
    out.write_text(json.dumps(details, indent=2) + "\n")
    print(out.read_text())


if __name__ == "__main__":
    main()
