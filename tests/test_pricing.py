import unittest
import numpy as np
from miso_ftr.pricing.factors import hac_fit


class CalendarInference(unittest.TestCase):
    def test_hac_preserves_gaps(self):
        months = np.array([0, 1, 4, 15, 16, 21])
        y = np.array([3., 0., 5., 2., 1., 6.])
        x = np.array([2., 1., 4., 0., 2., 5.])[:, None]
        alpha, statistic, _ = hac_fit(y, x, months)
        design = np.column_stack([np.ones(len(y)), x])
        inverse = np.linalg.inv(design.T @ design)
        beta = inverse @ design.T @ y
        scores = design * (y-design@beta)[:, None]
        kernel = np.maximum(0, 1 - np.abs(months[:, None]-months[None, :])/4)
        covariance = inverse @ scores.T @ kernel @ scores @ inverse * 6/4
        self.assertAlmostEqual(alpha, beta[0])
        self.assertAlmostEqual(statistic, beta[0]/np.sqrt(covariance[0, 0]))
