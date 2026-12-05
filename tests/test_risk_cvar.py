import numpy as np

import cvar_portfolio as cp
from risk_checks import spread


def test_lp_cvar_matches_brute_force_tail_mean():
    loss = np.arange(1.0, 101.0)            # 5% tail of 100 equally likely losses = 96..100
    assert np.isclose(cp.lp_cvar(loss), 98.0)
    assert np.isclose(cp.cvar(loss), 98.0)


def test_lp_respects_budget_cap_and_cvar_limit():
    rng = np.random.default_rng(0)
    r = rng.normal(0.1, 1.0, size=(200, 30))
    mu = r.mean(axis=0)
    _, low = cp.solve(mu, r, 'min')
    _, high = cp.solve(mu, r, None)
    x, achieved = cp.solve(mu, r, (low + high) / 2)
    assert np.isclose(x.sum(), cp.BUDGET) and x.max() <= cp.CAP + 1e-9
    assert low - 1e-6 <= achieved <= (low + high) / 2 + 1e-6


def test_spread_sign_and_weights():
    profit = np.array([0., 0., 1., 1., 1.])
    score = np.arange(5.)
    assert spread(profit, score) == 1.0
    assert spread(profit, score, np.ones(5)) == 1.0
