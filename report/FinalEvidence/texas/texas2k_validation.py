"""Validate the inverse estimator Y = X B on a grid whose network is known.

Inputs: duals.npz from texas2k_dispatch.py (hourly DC-OPF on the Texas2k series25 case,
351 sampled hours of 2025). True hub-relative sensitivities follow from the network:
B_true[k, n] = T[k, n] - T[k, hub] with this script's sign convention for signed duals.
Train on January-September hours, test on October-December hours.
"""
import json
import sys
import numpy as np
import pandas as pd
import scipy.sparse as sp
import scipy.sparse.linalg as spl

path = sys.argv[1]
z = np.load(path)
LMP, MU, H, f, t, B, rate = (z[k] for k in ['LMP', 'MU', 'H', 'f', 't', 'B', 'rate'])
nb, nl = LMP.shape[1], len(f)
HUB = 0  # LP reference bus (theta fixed to zero)

ok = np.abs(LMP).max(axis=1) < 1000          # drop hours with load shedding at VOLL
shed_hours = int((~ok).sum())
LMP, MU, H = LMP[ok], MU[ok], H[ok]
Y = LMP - LMP[:, [HUB]]                       # hub-relative congestion ($/MWh)
active = np.abs(MU) > 1e-6
train = H < 6552                              # hours before October 1 (hour index of Oct 1, 2025)
test = ~train

bound_any = np.flatnonzero(active.any(axis=0))
bound_train = np.flatnonzero(active[train].any(axis=0))
unseen = np.setdiff1d(np.flatnonzero(active[test].any(axis=0)), bound_train)

# True transfer sensitivities for every line that ever binds
A = sp.csr_matrix((np.r_[np.ones(nl), -np.ones(nl)], (np.r_[np.arange(nl), np.arange(nl)], np.r_[f, t])), shape=(nl, nb))
Bf = sp.diags(B) @ A
lu = spl.splu((A.T @ sp.diags(B) @ A).tocsc()[1:, 1:])
truth = np.zeros((nl, nb))
for k in bound_any:
    truth[k, 1:] = lu.solve(Bf[k, 1:].toarray().ravel(), trans='T')
truth -= truth[:, [HUB]]
max_true = float(np.abs(truth[bound_any]).max())
share_above_one = float((np.abs(truth[bound_any]) > 1).mean())

X = MU[:, bound_train]
counts = active[train][:, bound_train].sum(axis=0)
rank = int(np.linalg.matrix_rank(X[train]))
fits = {'ols': np.linalg.lstsq(X[train], Y[train], rcond=None)[0]}
for kappa in [1e2, 1e4]:
    gram = X[train].T @ X[train] + kappa * np.eye(X.shape[1])
    fits[f'ridge_{int(kappa)}'] = np.linalg.solve(gram, X[train].T @ Y[train])

from miso_ftr.network.rolling import fit_exposures
ridge, bounded, kkt = fit_exposures(sp.csr_matrix(X[train]), Y[train], alpha=1e4)
np.testing.assert_allclose(ridge, fits['ridge_10000'], atol=1e-8)
fits['bounded_10000'] = bounded
print('active', (np.abs(bounded)==1).sum(), 'kkt', kkt)
errors = pd.DataFrame({'branch_index':bound_train, 'hours':counts})
rows = []
for name, est in fits.items():
    error = np.abs(est - truth[bound_train])
    per_line = error.max(axis=1)
    errors[name] = per_line
    pred = MU[test][:, bound_train] @ est
    resid = Y[test] - pred
    rows.append(dict(estimator=name,
                     train_r2=1 - ((Y[train] - X[train] @ est) ** 2).sum() / (Y[train] ** 2).sum(),
                     max_abs_error=float(per_line.max()), median_abs_error=float(np.median(error)),
                     lines_recovered_1e3=int((per_line < 1e-3).sum()),
                     lines_bound_once=int((counts == 1).sum()),
                     test_rmse=float(np.sqrt((resid ** 2).mean())),
                     test_r2=float(1 - (resid ** 2).sum() / (Y[test] ** 2).sum())))
errors.to_csv('line_errors.csv',index=False)
table = pd.DataFrame(rows)

# Test congestion attributable to constraints never seen in training (using the true map)
true_test = MU[test] @ truth
unseen_part = MU[test][:, unseen] @ truth[unseen]
summary = dict(hours=int(len(H) + shed_hours), shed_hours_dropped=shed_hours,
               train_hours=int(train.sum()), test_hours=int(test.sum()),
               congested_share=float(active.any(axis=1).mean()),
               lines_ever_binding=int(len(bound_any)), lines_binding_in_train=int(len(bound_train)),
               design_rank=rank, unseen_in_test=int(len(unseen)),
               identity_max_error=float(np.abs(MU @ truth - Y).max()),
               unseen_share_of_test_congestion=float((unseen_part ** 2).sum() / (true_test ** 2).sum()),
               max_abs_true_sensitivity=max_true, share_true_above_one=share_above_one)
table.to_csv('texas2k-validation.csv', index=False)
json.dump(summary, open('texas2k-validation.json', 'w'), indent=2)
print(json.dumps(summary, indent=2))
print(table.round(6).to_string(index=False))
