"""Independently recompute a small set of pilot awards from the raw hourly CSVs."""
from collections import defaultdict
import csv
from datetime import date
from decimal import Decimal
import io
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HOLIDAYS_2024 = {date(2024, month, day) for month, day in
                 [(1, 1), (5, 27), (7, 4), (9, 2), (11, 28), (12, 25)]}


def main():
    panel = pd.read_pickle(ROOT / "work/v0.1-reproduction/buy_panel.pkl")
    panel = panel[panel.prompt].copy()
    panel["negative_price"] = panel.ClearingPrice.lt(0)
    chosen = panel.groupby(["StartDate", "Class", "negative_price"], sort=True).head(1).copy()
    del panel
    needed = defaultdict(set)
    for row in chosen.itertuples():
        needed[row.StartDate.month].update([row.Source, row.Sink])
    totals = defaultdict(Decimal)
    hours = defaultdict(int)
    for archive in sorted((ROOT / "work/v0.1-inputs").glob("2024*DA_LMP*.zip")):
        with ZipFile(archive) as z, z.open("DA.csv") as stream:
            records = csv.DictReader(line for line in io.TextIOWrapper(stream, encoding="utf-8-sig") if line.strip())
            for record in records:
                if record["VALUE"] != "MCC":
                    continue
                month, day, year = map(int, record["MARKET_DAY"].split("/"))
                node = record["NODE"]
                if node not in needed[month]:
                    continue
                market_date = date(year, month, day)
                for he in range(1, 25):
                    raw = record["HE" + str(he)]
                    if not raw:
                        continue
                    is_peak = market_date.weekday() < 5 and market_date not in HOLIDAYS_2024 and 7 <= he <= 22
                    key = month, node, "Peak" if is_peak else "Off-peak"
                    totals[key] += Decimal(raw)
                    hours[key] += 1
    checks = []
    for row in chosen.itertuples():
        source = row.StartDate.month, row.Source, row.Class
        sink = row.StartDate.month, row.Sink, row.Class
        target = totals[sink] - totals[source]
        profit = (target - Decimal(str(row.ClearingPrice))) * Decimal(str(row.MW))
        checks.append({"month": row.StartDate.strftime("%Y-%m"), "class": row.Class,
                       "ftr_id": row.FTRID, "negative_price": row.negative_price,
                       "hours": hours[source], "same_hours": hours[source] == hours[sink] == row.hours,
                       "target_per_mw": float(target), "pilot_target_per_mw": row.target_per_mw,
                       "abs_target_difference": abs(float(target) - row.target_per_mw),
                       "profit_dollars": float(profit), "pilot_profit_dollars": row.target_profit_dollars})
    checks = pd.DataFrame(checks)
    checks.to_csv(ROOT / "research/v0.1-payoff-checks.csv", index=False)
    print(f"Checked {len(checks)} awards. Maximum absolute target difference: {checks.abs_target_difference.max():.8f} $/MW.")
    print(f"Maximum absolute profit difference: {(checks.profit_dollars - checks.pilot_profit_dollars).abs().max():.8f} dollars.")
    assert checks.same_hours.all() and checks.abs_target_difference.max() < 0.01


if __name__ == "__main__":
    main()
