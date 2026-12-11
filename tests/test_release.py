"""Cross-check the report snapshots against the integrated auction experiment."""
from pathlib import Path
import unittest

import pandas as pd

from miso_ftr.data.panel import ROOT


class ReleaseTests(unittest.TestCase):
    def test_panel_root(self):
        self.assertEqual(ROOT, Path(__file__).resolve().parents[1])

    def test_linked_auction_evidence(self):
        tables = ROOT / "research/experiments/E1v2-linked-auction/tables"
        evidence = ROOT / "report/Submission/evidence"
        # alpha.csv comes from the earlier poster regressions.
        snapshots = sorted(p for p in evidence.glob("*.csv") if p.name != "alpha.csv")
        self.assertEqual(len(snapshots), 8)
        for snapshot in snapshots:
            with self.subTest(table=snapshot.name):
                pd.testing.assert_frame_equal(
                    pd.read_csv(snapshot), pd.read_csv(tables / snapshot.name),
                    check_exact=False, rtol=1e-8, atol=1e-10,
                )
