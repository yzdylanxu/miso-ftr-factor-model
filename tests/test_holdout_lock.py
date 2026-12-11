import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import data_access as da


class HoldoutLock(unittest.TestCase):
    def setUp(self):
        self.saved = os.environ.pop(da.CONFIG['holdout_flag'], None)

    def tearDown(self):
        os.environ.pop(da.CONFIG['holdout_flag'], None)
        if self.saved is not None:
            os.environ[da.CONFIG['holdout_flag']] = self.saved

    def test_holdout_month_refused(self):
        for loader in (da.load_month, da.load_awards, da.load_nodal, da.window_exposures, da.window, da.load_auction):
            with self.assertRaises(da.HoldoutLocked):
                loader('2025-03')

    def test_training_months_exclude_holdout(self):
        months = da.delivery_months()
        self.assertEqual(str(months[0]), '2021-01')
        self.assertEqual(str(months[-1]), '2024-12')

    def test_final_periods_are_disjoint(self):
        os.environ[da.CONFIG['holdout_flag']] = '1'
        months = da.delivery_months()
        self.assertEqual((len(da.TRAIN), len(da.HOLDOUT), len(months)), (48, 12, 60))
        self.assertTrue(months.is_unique and months.is_monotonic_increasing)
        self.assertTrue(da.TRAIN.intersection(da.HOLDOUT).empty)

    def test_window_ends_two_months_before_delivery(self):
        w = da.window('2024-06')
        self.assertEqual((str(w[0]), str(w[-1]), len(w)), ('2023-05', '2024-04', 12))


if __name__ == '__main__':
    unittest.main()
