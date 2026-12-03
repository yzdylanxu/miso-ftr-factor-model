"""Stage the frozen v0.1 inputs, or compare a rerun with the supplied tables."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def stage():
    target = ROOT / "work/v0.1-inputs"
    entries = [line.split(" ", 1) for line in (ROOT / "research/v0.1-inputs.sha256").read_text().splitlines()]
    if target.exists() and set(p.name for p in target.iterdir()) - {name for _, name in entries}:
        raise ValueError(f"Unexpected files in {target}")
    target.mkdir(parents=True, exist_ok=True)
    for expected, name in entries:
        source = ROOT / "data" / name
        with source.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if expected != actual:
            raise ValueError(f"Input checksum mismatch for {name}")
        link = target / name
        if not link.is_symlink() and not link.exists():
            link.symlink_to(Path("../..") / "data" / name)
        if not link.is_symlink() or link.resolve() != source.resolve():
            raise ValueError(f"Unexpected staged input {link}")


def flatten(obj, parent=""):
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield from flatten(value, f"{parent}.{key}" if parent else key)
    else:
        yield parent, obj


def compare():
    original = ROOT / "results"
    rerun = ROOT / "work/v0.1-reproduction"
    rows = []
    for path in sorted(original.glob("*.csv")):
        a = pd.read_csv(path)
        b = pd.read_csv(rerun / path.name)
        try:
            pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-8, atol=1e-9)
            status = "pass"
        except AssertionError as exc:
            status = str(exc)
        rows.append({"file": path.name, "rows": len(a), "status": status})
    a = dict(flatten(json.loads((original / "summary.json").read_text())))
    b = dict(flatten(json.loads((rerun / "summary.json").read_text())))
    assert a.keys() == b.keys()
    pd.DataFrame([{"metric": key, "original": value, "rerun": b[key], "difference": b[key] - value,
                   "pass": value == b[key] if isinstance(value, int)
                   else math.isclose(value, b[key], rel_tol=1e-8, abs_tol=1e-9)}
                  for key, value in a.items()]).to_csv(ROOT / "research/v0.1-metric-comparison.csv", index=False)
    json_ok = all(math.isclose(value, b[key], rel_tol=1e-8, abs_tol=1e-9) for key, value in a.items())
    rows.append({"file": "summary.json", "rows": len(a), "status": "pass" if json_ok else "mismatch"})
    table = pd.DataFrame(rows)
    table.to_csv(ROOT / "research/v0.1-table-comparison.csv", index=False)
    print(table.to_string(index=False))
    if not table.status.eq("pass").all():
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["stage", "compare"])
    {"stage": stage, "compare": compare}[parser.parse_args().action]()
