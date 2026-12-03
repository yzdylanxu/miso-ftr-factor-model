import csv
from datetime import date
from io import BytesIO, StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from acquire_miso import Downloader, daily, existing, monthly, verify
from miso_reports import constraint_days, mcc_days


def daily_csv(day):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerows([["Day Ahead Market ExPost LMPs"], [day.strftime("%m/%d/%Y")], [],
                      ["Node", "Type", "Value", *[f"HE {h}" for h in range(1, 25)]],
                      ["HUB", "Hub", "MCC", *([0] * 24)]])
    return stream.getvalue().encode()


class ReportTests(TestCase):
    def test_missing_hour_is_reported(self):
        header = ["MARKET_DAY", "NODE", "VALUE", *[f"HE{h}" for h in range(1, 25)]]
        day = date(2021, 1, 1)
        rows = iter([[], header, ["01/01/2021", "A", "LMP", *([1] * 24)],
                     ["01/01/2021", "A", "MCC", *([0] * 23), ""]])
        self.assertEqual(mcc_days(rows), ({day}, 1, 1))

    def test_nested_auction_validates_delivery_dates(self):
        inner = BytesIO()
        with ZipFile(inner, "w") as z:
            z.writestr("MarketResults_test.csv",
                       "Source,Sink,StartDate,EndDate,Class,MW,ClearingPrice,Category,Type,HedgeType\n"
                       "A,B,01/01/2021,01/31/2021,Peak,1,-10,PTP,BUY,OBL\n")
            z.writestr("BindingConstraint_test.csv", "Contingency,Class,MarginalCost\n")
            z.writestr("SourceSinkShadowPrices_test.csv", "SourceSink,Class,ShadowPrice\n")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "wrapped.zip"
            with ZipFile(path, "w") as z:
                z.writestr("auction.zip", inner.getvalue())
            self.assertTrue(verify(path, monthly(2021, 1), {})["covered"])
            self.assertFalse(verify(path, monthly(2021, 2), {})["covered"])

    def test_blank_constraint_id_is_audited_without_losing_date(self):
        raw = BytesIO(b"Day-Ahead\nPublish date\nMarket Date,Constraint_ID,Hour of Occurrence,Shadow Price\n"
                      b"01/01/2020,, 01,($5.00)\n")
        dates, notes = constraint_days(raw)
        self.assertEqual(dates, {date(2020, 1, 1)})
        self.assertEqual(notes, "rows=1; blank Constraint_ID rows=1")

    def test_successful_publish_and_resume_do_not_overwrite(self):
        day = date(2020, 1, 1)
        report = daily(day, "warmup")
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            downloader = Downloader(1, 5, 1, folder / "attempts.jsonl")

            def payload(url, path):
                path.write_bytes(daily_csv(day))
                return url

            cache, provenance = {}, {}
            with patch.object(downloader, "fetch", side_effect=payload) as fetch:
                self.assertEqual(downloader.download(report, folder, cache, provenance), "downloaded")
                self.assertEqual(existing(report, (folder,), cache, provenance)["status"], "downloaded")
                downloader.download(report, folder, cache, provenance)
                self.assertEqual(fetch.call_count, 1)
            self.assertEqual((folder / report.filenames[0]).read_bytes(), daily_csv(day))
            self.assertFalse(list(folder.glob(".pending-*")))

    def test_wrong_report_is_never_published(self):
        report = daily(date(2020, 1, 1), "warmup")
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            downloader = Downloader(1, 5, 1, folder / "attempts.jsonl")

            def payload(url, path):
                path.write_bytes(daily_csv(date(2020, 1, 2)))
                return url

            with patch.object(downloader, "fetch", side_effect=payload):
                self.assertEqual(downloader.download(report, folder, {}, {}), "unresolved")
            self.assertFalse(list(folder.glob("*.csv")))
            self.assertFalse(list(folder.glob(".pending-*")))

    def test_access_denial_stops_filename_fallback(self):
        report = monthly(2020, 12)
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            downloader = Downloader(1, 5, 1, folder / "attempts.jsonl")
            denied = HTTPError("https://docs.misoenergy.org/test", 403, "Forbidden", {}, None)
            with patch.object(downloader, "fetch", side_effect=denied) as fetch:
                self.assertEqual(downloader.download(report, folder, {}, {}), "access_denied")
                self.assertEqual(fetch.call_count, 1)


class PilotCalendarTests(TestCase):
    def test_fixed_est_and_weekend_holidays(self):
        import pandas as pd
        from run_analysis import peak_mask
        hourly = pd.DatetimeIndex(["2020-07-03 06:00", "2020-07-04 06:00", "2021-07-05 06:00",
                                   "2024-11-04 05:00", "2024-11-04 06:00", "2024-11-04 21:00",
                                   "2024-11-04 22:00"])
        self.assertEqual(list(peak_mask(hourly)), [True, False, False, False, True, True, False])
