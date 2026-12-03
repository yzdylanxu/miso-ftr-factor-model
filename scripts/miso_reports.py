"""Inspect public MISO report containers without extracting into the raw-data tree."""
import csv
import datetime as dt
import io
import math
from functools import cache
from pathlib import Path
from tempfile import SpooledTemporaryFile
import shutil
import zipfile


@cache
def date(value):
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    value = str(value).strip().split(" ")[0]
    return (dt.date.fromisoformat(value) if "-" in value
            else dt.datetime.strptime(value, "%m/%d/%Y").date())


def text_rows(stream):
    return csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))


def header(rows, required):
    for _ in range(12):
        row = next(rows, [])
        names = [str(name).strip().replace("HE ", "HE") for name in row]
        if required <= set(names):
            return {name: names.index(name) for name in required}
    raise ValueError("Missing fields: " + ", ".join(sorted(required)))


def mcc_days(rows, daily=None):
    fields = {"VALUE" if daily is None else "Value", "NODE" if daily is None else "Node"}
    fields.update(f"HE{i}" for i in range(1, 25))
    if daily is None:
        fields.add("MARKET_DAY")
    columns = header(rows, fields)
    value = columns["VALUE" if daily is None else "Value"]
    days = set()
    partial = 0
    count = 0
    for row in rows:
        if len(row) <= value or row[value] != "MCC":
            continue
        day = daily if daily is not None else date(row[columns["MARKET_DAY"]])
        hours = [row[columns[f"HE{i}"]] if columns[f"HE{i}"] < len(row) else None
                 for i in range(1, 25)]
        if all(hour is None or hour == "" for hour in hours):
            continue
        partial += any(hour is None or hour == "" for hour in hours)
        days.add(day)
        count += 1
    return days, count, partial


def lmp_archive(z, depth=0):
    days = set()
    count = partial = 0
    for name in z.namelist():
        if name.startswith("__MACOSX/") or Path(name).name.startswith("._"):
            continue
        suffix = Path(name).suffix.lower()
        if suffix == ".csv":
            with z.open(name) as stream:
                observed, rows, incomplete = mcc_days(text_rows(stream))
        elif suffix == ".zip" and depth < 2:
            with z.open(name) as stream, SpooledTemporaryFile(max_size=8 << 20) as inner:
                shutil.copyfileobj(stream, inner)
                with zipfile.ZipFile(inner) as sub:
                    observed, rows, incomplete = lmp_archive(sub, depth + 1)
        elif suffix == ".xlsx":
            from openpyxl import load_workbook
            with z.open(name) as stream, SpooledTemporaryFile(max_size=8 << 20) as xlsx:
                shutil.copyfileobj(stream, xlsx)
                xlsx.seek(0)
                book = load_workbook(xlsx, read_only=True, data_only=True)
                try:
                    sheet = book["DA"] if "DA" in book.sheetnames else book.worksheets[0]
                    observed, rows, incomplete = mcc_days(sheet.values)
                finally:
                    book.close()
        else:
            continue
        days.update(observed)
        count += rows
        partial += incomplete
    return days, count, partial


def auction_periods(z, depth=0):
    members = [n for n in z.namelist() if not n.endswith("/")
               and not n.startswith("__MACOSX/") and not Path(n).name.startswith("._")]
    nested = [n for n in members if n.lower().endswith(".zip")]
    if nested:
        if depth or len(nested) != len(members):
            raise ValueError("Unexpected mixed or multiply nested auction archive")
        for name in nested:
            with z.open(name) as stream, SpooledTemporaryFile(max_size=8 << 20) as inner:
                shutil.copyfileobj(stream, inner)
                with zipfile.ZipFile(inner) as sub:
                    yield from auction_periods(sub, depth + 1)
        return

    names = {Path(n).name: n for n in members if n.lower().endswith(".csv")}
    if len(names) != sum(n.lower().endswith(".csv") for n in members):
        raise ValueError("Duplicate CSV basenames")
    for base, name in names.items():
        if not base.startswith("MarketResults_"):
            continue
        key = base.removeprefix("MarketResults_")
        for prefix, expected in (("BindingConstraint_", {"Contingency", "Class", "MarginalCost"}),
                                 ("SourceSinkShadowPrices_", {"SourceSink", "Class", "ShadowPrice"})):
            with z.open(names[prefix + key]) as stream:
                rows = text_rows(stream)
                header(rows, expected)
                for _ in rows:
                    pass  # Read to EOF to verify ZIP CRC.
        fields = {"Source", "Sink", "StartDate", "EndDate", "Class", "MW",
                  "ClearingPrice", "Category", "Type", "HedgeType"}
        periods = set()
        with z.open(name) as stream:
            rows = text_rows(stream)
            cols = header(rows, fields)
            for row in rows:
                if row:
                    periods.add((date(row[cols["StartDate"]]), date(row[cols["EndDate"]])))
        yield from periods


def constraint_days(stream):
    rows = text_rows(stream)
    cols = header(rows, {"Market Date", "Constraint_ID", "Hour of Occurrence", "Shadow Price"})
    days = set()
    count = missing_ids = 0
    for row in rows:
        if not row:
            continue
        try:
            day = date(row[cols["Market Date"]])
        except ValueError:
            continue  # Report footer.
        if not 1 <= int(row[cols["Hour of Occurrence"]]) <= 24:
            raise ValueError(f"Invalid constraint hour on {day}")
        price = float(row[cols["Shadow Price"]].replace("$", "").replace(",", "")
                      .replace("(", "-").replace(")", ""))
        if not math.isfinite(price):
            raise ValueError(f"Invalid constraint price on {day}")
        count += 1
        missing_ids += not row[cols["Constraint_ID"]].strip()
        days.add(day)
    return days, f"rows={count}; blank Constraint_ID rows={missing_ids}"


def inspect(path, family, expected_start):
    if family == "ftr_monthly":
        with zipfile.ZipFile(path) as z:
            periods = set(auction_periods(z))
        if not periods or any(start > end for start, end in periods):
            raise ValueError("Missing or invalid auction delivery periods")
        return ({start for start, _ in periods}, periods, "")
    if family == "da_constraints":
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as z:
                tables = [name for name in z.namelist() if name.lower().endswith("_da_bc_hist.csv")
                          and not name.startswith("__MACOSX/") and not Path(name).name.startswith("._")]
                if len(tables) != 1:
                    raise ValueError("Expected one annual constraint CSV in archive")
                with z.open(tables[0]) as stream:
                    days, notes = constraint_days(stream)
        else:
            with path.open("rb") as stream:
                days, notes = constraint_days(stream)
        return days, set(), notes
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            days, count, partial = lmp_archive(z)
    else:
        with path.open("rb") as stream:
            rows = text_rows(stream)
            if family == "da_daily":
                if next(rows, [""])[0] != "Day Ahead Market ExPost LMPs":
                    raise ValueError("Unexpected daily DA LMP preamble")
                if date(next(rows)[0]) != expected_start:
                    raise ValueError("Daily report date does not match filename")
            days, count, partial = mcc_days(rows, expected_start if family == "da_daily" else None)
    return days, set(), f"MCC rows={count}; rows with blank hour fields={partial}"
