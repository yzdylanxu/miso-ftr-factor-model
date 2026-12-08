import unittest

import numpy as np
from scipy import sparse, stats
from scipy.optimize import lsq_linear

from miso_ftr.network.characteristics import moments
from miso_ftr.pricing.comparison import batch_fit
from miso_ftr.pricing.factors import hac_fit
from miso_ftr.network.rolling import fit_exposures


class GridExperimentTests(unittest.TestCase):
    def test_stability_penalty_applies_only_to_matched_constraints(self):
        rng = np.random.default_rng(7)
        x = rng.normal(size=(50, 6))
        y = x @ rng.normal(size=(6, 4))*2
        prior = rng.uniform(-1, 1, size=(6, 4))
        prior[[0, 4], :] = np.nan
        _, bounded, _ = fit_exposures(sparse.csr_matrix(x), y, alpha=2, prior=prior, gamma=9)
        common = np.isfinite(prior[:, 0])
        design = np.vstack([x, np.sqrt(2)*np.eye(6), 3*np.eye(6)[common]])
        targets = np.vstack([y, np.zeros((6, 4)), 3*prior[common]])
        expected = np.column_stack([lsq_linear(design, t, bounds=(-1, 1), method='bvls').x
                                    for t in targets.T])
        np.testing.assert_allclose(bounded, expected, atol=1e-9)

    def test_directed_tail_and_sign(self):
        data = np.array([np.zeros(20), np.arange(-5., 15.)])
        result = moments(data, np.array([0, 1]), np.array([1, 0]))
        np.testing.assert_allclose(result[:, 0], [4.5, -4.5])
        np.testing.assert_allclose(result[:, 2], [5, 14])

    def test_calendar_hac_matches_prior_implementation(self):
        rng = np.random.default_rng(12)
        x = rng.normal(size=(60, 10))
        y = rng.normal(size=(30, 60))
        y[rng.random(y.shape)<.25] = np.nan
        expected = []
        for row in y:
            ok = np.isfinite(row)
            alpha, t, r2 = hac_fit(row[ok], x[ok], np.flatnonzero(ok))
            expected.append([abs(alpha), 2*stats.t.sf(abs(t), ok.sum()-11), r2])
        np.testing.assert_allclose(batch_fit(y,x), expected, atol=1e-9)
