import unittest

import numpy as np
from scipy import sparse
from scipy.optimize import lsq_linear

from miso_ftr.network.rolling import fit_exposures


class ExposureTest(unittest.TestCase):
    def test_box_qp_matches_independent_bounded_least_squares(self):
        rng = np.random.default_rng(2026)
        design = rng.normal(size=(120, 20))
        targets = design @ rng.normal(size=(20, 30)) * 2
        targets[:, 0] = 0
        ridge, bounded, residual = fit_exposures(sparse.csr_matrix(design), targets, alpha=1)
        augmented = np.vstack([design, np.eye(20)])
        exact = np.column_stack([
            lsq_linear(augmented, np.r_[y, np.zeros(20)], bounds=(-1, 1), method='bvls').x
            for y in targets.T
        ])
        self.assertGreater(np.abs(ridge).max(), 1)
        np.testing.assert_allclose(bounded, exact, atol=1e-9)
        np.testing.assert_array_equal(bounded[:, 0], 0)
        self.assertLess(residual, 1e-7)
