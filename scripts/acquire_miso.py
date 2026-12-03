"""Audit and download public MISO inputs for the 2021–2025 prompt-month study."""
import argparse
import calendar
import csv
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from zipfile import BadZipFile

from miso_reports import inspect

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://docs.misoenergy.org/marketreports/"
READ_ERRORS = (ValueError, KeyError, IndexError, UnicodeError, csv.Error, BadZipFile, OSError, ImportError)
CACHE_SCHEMA = 1


@dataclass(frozen=True)
class Report:
    key: str
    family: str
    role: str
    start: date
    end: date
    filenames: tuple[str, ...]


def month_end(year, month):
    return date(year, month, calendar.monthrange(year, month)[1])


def monthly(year, month, role="required"):
    normal = f"{year}{month:02d}01_ftr_mpma_results.zip"
    wrapped = f"{year}{month:02d}_ftr_mpma_results_zip.zip"
    names = (wrapped, normal) if year <= 2022 else (normal, wrapped)
    return Report(f"ftr-{year}-{month:02d}", "ftr_monthly", role, date(year, month, 1),
                  month_end(year, month), names)


def reports():
    yield monthly(2020, 12, "boundary")
    yield Report("bc-2020", "da_constraints", "warmup", date(2020, 1, 1), date(2020, 12, 31),
                 ("202001_da_bc_HIST_csv.zip", "2020_da_bc_HIST.csv"))
    yield Report("lmp-2020", "da_lmp", "warmup", date(2020, 1, 1), date(2020, 12, 31),
                 ("202001_DA_LMPs_zip.zip", "2020_DA_LMPs.zip"))
    for year in range(2021, 2026):
        role = "required"
        yield Report(f"bc-{year}", "da_constraints", role, date(year, 1, 1), date(year, 12, 31),
                     (f"{year}_da_bc_HIST.csv",))
        for quarter in range(1, 5):
            start, end = quarter * 3 - 2, quarter * 3
            period = f"{calendar.month_abbr[start]}-{calendar.month_abbr[end]}"
            names = tuple(f"{year}{sep}{period}_DA_LMP{s}.{ext}"
                          for ext in ("zip", "csv") for sep in ("_", "-") for s in ("s", "", "'s"))
            yield Report(f"lmp-{year}-Q{quarter}", "da_lmp", role, date(year, start, 1),
                         month_end(year, end), names)
        for month in range(1, 13):
            yield monthly(year, month)


def daily(day, role):
    name = day.strftime("%Y%m%d") + "_da_expost_lmp.csv"
    return Report(f"daily-{day.isoformat()}", "da_daily", role, day, day, (name,))


def days_between(start, end):
    return {start + timedelta(days=offset) for offset in range((end - start).days + 1)}


def source(filename):
    return BASE + quote(filename)


def row_for(report):
    return {"key": report.key, "dataset": report.family, "role": report.role,
            "expected_start": report.start.isoformat(), "expected_end": report.end.isoformat(),
            "filename": report.filenames[0], "local_path": "", "source_url": source(report.filenames[0]),
            "source_evidence": "candidate", "status": "missing", "bytes": "", "sha256": "",
            "observed_start": "", "observed_end": "", "observed_days": "", "missing_dates": "",
            "delivery_periods": "", "notes": ""}


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, report, cache, digest=None):
    digest = digest or checksum(path)
    schema = CACHE_SCHEMA + (report.family == "da_constraints")
    key = f"{schema}:{report.key}:{digest}"
    if key not in cache:
        days, periods, notes = inspect(path, report.family, report.start)
        if not days:
            raise ValueError("No observed data")
        expected = days_between(report.start, report.end)
        missing = expected - days
        end = max(end for _, end in periods) if periods else max(days)
        if report.family == "ftr_monthly":
            covered = (report.start, report.end) in periods
            missing = set() if covered else expected
        elif report.family == "da_constraints":
            outside = days - expected
            if outside:
                raise ValueError(f"Constraint dates outside report year: {sorted(outside)[:3]}")
            # A silent date can be a missing report segment or a zero-binding day.
            covered = min(days) <= report.start + timedelta(days=7) and end >= report.end - timedelta(days=7)
        else:
            if days - expected:
                raise ValueError("MCC dates outside expected interval")
            covered = not missing
        cache[key] = {
            "observed_start": min(days).isoformat(), "observed_end": end.isoformat(),
            "observed_days": len(days) if not periods else "",
            "missing_dates": ";".join(d.isoformat() for d in sorted(missing)),
            "delivery_periods": ";".join(f"{start}/{end}" for start, end in sorted(periods)),
            "notes": notes,
            "covered": covered,
        }
    return {"sha256": digest, "bytes": path.stat().st_size, **cache[key]}


def relative(path):
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path.resolve())


def existing(report, folders, cache, provenance):
    row = row_for(report)
    failures = []
    incomplete = None
    for folder in folders:
        for name in report.filenames:
            path = folder / name
            if not path.is_file():
                continue
            digest = checksum(path)
            location = {"filename": name, "local_path": relative(path),
                        "source_url": provenance.get(digest, source(name)),
                        "source_evidence": "downloaded" if digest in provenance else "inferred from filename",
                        "bytes": path.stat().st_size, "sha256": digest}
            try:
                result = verify(path, report, cache, digest)
            except READ_ERRORS as exc:
                failures.append((location, str(exc)))
                continue
            covered = result.pop("covered")
            candidate = {**row, **location, **result,
                         "status": ("downloaded" if digest in provenance else "local") if covered else "incomplete"}
            if covered:
                return candidate
            incomplete = candidate
    if incomplete:
        return incomplete
    if failures:
        location, _ = failures[0]
        return {**row, **location, "status": "invalid", "notes": "; ".join(
            f"{entry['filename']}: {reason}" for entry, reason in failures)}
    return row


def persist(path, write):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            write(stream)
            stream.flush()
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)


def write_csv(path, rows):
    def write(stream):
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    persist(path, write)


def read_json(path, default):
    return json.loads(path.read_text()) if path.is_file() else default


class Downloader:
    def __init__(self, delay, timeout, attempts, log):
        self.delay = delay
        self.timeout = timeout
        self.attempts = attempts
        self.log = log
        self.last_request = 0.0

    def fetch(self, url, path):
        wait = self.delay - (time.monotonic() - self.last_request)
        if wait > 0:
            time.sleep(wait)
        self.last_request = time.monotonic()
        request = Request(url, headers={"User-Agent": "MISO-FTR-academic-research/1.0", "Accept-Encoding": "identity"})
        with urlopen(request, timeout=self.timeout) as response, path.open("wb") as output:
            resolved = response.geturl()
            parsed = urlsplit(resolved)
            if parsed.scheme != "https" or not (
                    parsed.hostname and (parsed.hostname == "misoenergy.org" or parsed.hostname.endswith(".misoenergy.org"))):
                raise ValueError(f"Unexpected final source URL: {resolved}")
            expected_bytes = response.headers.get("Content-Length")
            content_type = response.headers.get_content_type()
            if content_type in {"text/html", "application/xhtml+xml"}:
                raise ValueError(f"Received {content_type} instead of a market report")
            while block := response.read(1 << 20):
                output.write(block)
            if expected_bytes is not None and int(expected_bytes) != output.tell():
                raise OSError("Response size disagrees with Content-Length")
        return resolved

    def record(self, report, url, outcome):
        with self.log.open("a", encoding="utf-8") as stream:
            print(json.dumps({"utc": datetime.now(UTC).isoformat(), "key": report.key,
                              "url": url, "outcome": outcome}), file=stream)

    def download(self, report, dest, cache, provenance):
        statuses = []
        for name in report.filenames:
            final = dest / name
            if final.exists() or final.is_symlink():
                statuses.append("existing_destination")
                continue
            url = source(name)
            for attempt in range(self.attempts):
                with NamedTemporaryFile(dir=dest, suffix=final.suffix, prefix=".pending-", delete=False) as stream:
                    pending = Path(stream.name)
                retry = None
                try:
                    resolved = self.fetch(url, pending)
                    result = verify(pending, report, cache)
                    if not result["covered"]:
                        raise ValueError("Report fails expected period coverage")
                    os.link(pending, final)  # Publish completed bytes without replacing another file.
                    provenance[result["sha256"]] = resolved
                    self.record(report, url, "downloaded")
                    print(f"{report.key}: {final.name}", flush=True)
                    return "downloaded"
                except HTTPError as exc:
                    status = f"HTTP {exc.code}"
                    if exc.code == 429 or exc.code in (500, 502, 503, 504):
                        try:
                            retry = max(int(exc.headers.get("Retry-After", 0)), 2 ** (attempt + 1))
                        except ValueError:
                            retry = 60
                    if exc.code in (401, 403):
                        self.record(report, url, status)
                        return "access_denied"
                    if exc.code == 429 and (attempt + 1 == self.attempts or retry > 60):
                        self.record(report, url, status)
                        return "rate_limited"
                except (URLError, OSError, HTTPException) as exc:
                    status = f"{type(exc).__name__}: {exc}"
                    retry = 2 ** (attempt + 1)
                except READ_ERRORS as exc:
                    status = f"invalid payload: {exc}"
                finally:
                    pending.unlink(missing_ok=True)
                statuses.append(status)
                self.record(report, url, status)
                if retry is None:
                    break
                if retry > 120 or attempt + 1 == self.attempts:
                    return "retry_later"
                time.sleep(retry)
        return "unavailable" if statuses and set(statuses) <= {"HTTP 404", "HTTP 410"} else "unresolved"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "data")
    parser.add_argument("--dest", type=Path, default=ROOT / "data_acquired")
    parser.add_argument("--manifest", type=Path, default=ROOT / "DATA_MANIFEST.csv")
    parser.add_argument("--state", type=Path, default=ROOT / "work/acquisition")
    parser.add_argument("--fetch", action="store_true", help="Make network requests for missing selected reports.")
    parser.add_argument("--only", nargs="+", help="Fetch these report keys only. The manifest still audits all inputs.")
    parser.add_argument("--limit", type=int, help="Cap the number of new report keys attempted.")
    parser.add_argument("--daily-fallback", action="store_true", help="Include daily ex-post files for MCC dates missing from bulk reports.")
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--timeout", type=float, default=45)
    parser.add_argument("--attempts", type=int, default=3)
    args = parser.parse_args()
    if (args.delay < 1 or args.timeout <= 0 or args.attempts < 1
            or (args.limit is not None and args.limit < 1)):
        parser.error("Use a delay of at least one second and positive timeout, attempts and limit.")
    raw, dest = args.raw.resolve(), args.dest.resolve()
    if not raw.is_dir() or raw == dest or raw in dest.parents or dest in raw.parents:
        parser.error("Raw inputs and download destination must be separate trees.")
    for output in (args.manifest.resolve(), args.state.resolve()):
        if output == raw or raw in output.parents:
            parser.error("Manifest and state must be outside the raw-data directory.")
    args.state.mkdir(parents=True, exist_ok=True)
    state_file = args.state / "checks.json"
    state = read_json(state_file, {"cache": {}, "provenance": {}, "outcomes": {}})
    cache, provenance, outcomes = state["cache"], state["provenance"], state["outcomes"]
    downloader = Downloader(args.delay, args.timeout, args.attempts, args.state / "attempts.jsonl")
    entries = list(reports())
    rows = {}

    def checkpoint():
        persist(state_file, lambda stream: json.dump(state, stream, indent=2))
        write_csv(args.manifest, list(rows.values()))

    budget = args.limit
    network_paused = False
    if args.fetch:
        dest.mkdir(parents=True, exist_ok=True)
    matched = set()
    for report in entries:  # Daily fallback entries are appended from the bulk audit below.
        row = existing(report, (raw, dest), cache, provenance)
        selected = args.only is None or report.key in args.only
        if selected:
            matched.add(report.key)
        if row["status"] not in {"local", "downloaded"}:
            if args.fetch and not network_paused and selected and (budget is None or budget > 0):
                budget = None if budget is None else budget - 1
                result = downloader.download(report, dest, cache, provenance)
                outcomes[report.key] = result
                network_paused = result in {"access_denied", "rate_limited", "retry_later"}
                row = existing(report, (raw, dest), cache, provenance)
                print(f"{report.key}: {result}", flush=True)
            if report.key in outcomes and row["status"] != "downloaded":
                row["notes"] = "; ".join(filter(None, [row["notes"], f"network: {outcomes[report.key]}"]))
                if row["status"] == "missing":
                    row["status"] = outcomes[report.key]
        rows[report.key] = row
        if args.daily_fallback and report.family == "da_lmp":
            missing = row["missing_dates"]
            if not row["local_path"] or row["status"] == "invalid":
                missing = ";".join(d.isoformat() for d in sorted(days_between(report.start, report.end)))
            entries.extend(daily(date.fromisoformat(day), report.role) for day in missing.split(";") if day)
        checkpoint()
    if args.only and set(args.only) - matched:
        parser.error(f"Unknown report keys: {', '.join(sorted(set(args.only) - matched))}")
    counts = {status: sum(row["status"] == status for row in rows.values())
              for status in sorted({row["status"] for row in rows.values()})}
    print(f"{args.manifest}: {counts}")


if __name__ == "__main__":
    main()
