"""E1v2 follow-up: where does M come from? Oracle-B attribution of the payoff residual, and a ridge-lambda sweep.

    OMP_NUM_THREADS=4 .venv/bin/python research/experiments/E1v2-linked-auction/m_oracle.py

M = payoff residual - unattributed charge, with
    payoff residual_i = Y_i - sum_k e^W_ik S_k          (e^W: window B, months m-13..m-2)
For each delivery month m we also fit an "oracle" B^O by the same ridge on month m's OWN DA hours (attribution only;
it uses the delivery month, so it is not a forecast). Then, per path and exactly,
    payoff residual = (Y - Ymcc)                                  data gap: award target vs DA MCC prices
                    + (Ymcc - sum_k e^O_ik S_k)                     oracle residual: what a fixed-in-month B cannot fit
                    + sum_g sum_{k in g} (e^O_ik - e^W_ik) S_k      exposure change by constraint group g
where e^W_ik = 0 for constraints with no window row (N-dev, unmatched L-new). For N-dev the group term is the full
congestion the oracle assigns to devices with no window history.
The in-month oracle is an in-sample fit (about 400 constraints on 720 hours), so its residual is near zero by
construction. A cross-fitted oracle (B fitted on even days applied to odd-day S, and the reverse) gives the same
identity without the in-sample fit: columns dB_* (in-sample) and dBcf_* / oracle_resid_cf (cross-fitted).
Groups follow u_split.py (U-seen split into U-pers / U-reg / U-spor by window activity).
Paths need both nodes in the window and in the oracle node set ("matched"); the rest is reported as "unmatched".

The lambda sweep repeats the whole run with lambda in LAMBDAS for both B^W and B^O (same lambda), so the effect of
shrinkage shows in the group dollars, the payoff residual, the charge attribution and the nodal fit check.
Window B at lambda = config value is checked against the cached data_access.window_exposures.
2021-2024 only. Outputs: tables/M_oracle_*.csv, logs/m_oracle.log.
"""
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.linalg import cho_factor, cho_solve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib  # noqa: E402
from lib import CLASSES, da  # noqa: E402

if da.unlocked():
    sys.exit('FINAL_HOLDOUT is set: this follow-up runs on 2021-2024 only.')
try:
    da.load_awards('2025-01')
    sys.exit('LOCK CHECK FAILED')
except da.HoldoutLocked:
    pass

LAMBDAS = [1e1, 1e2, 1e3, 1e4, 1e5]
BASE = da.LAMBDA
G2 = ['L-pers', 'L-reg', 'L-spor', 'L-new', 'U-pers', 'U-reg', 'U-spor', 'N-fam', 'N-dev']
T0 = time.time()
MONTHS = list(da.delivery_months())
if len(sys.argv) > 1:                       # smoke test: m_oracle.py 2022-06
    MONTHS = [pd.Period(a, freq='M') for a in sys.argv[1:]]
BOOK = lib.NameBook(final=False, frozen_dir=da.ROOT / 'work/experiments/E1v2', hash_file=HERE / 'tables' / 'frozen_name_table.sha256')
BOOK.freeze_dev()
CODES = lib.CodeBook(list(pd.period_range('2020-12', MONTHS[-1], freq='M')), BOOK)
stats = pickle.load(open(da.ROOT / 'work/experiments/E1/month_stats.pkl', 'rb'))


def g2(df):
    u = np.where(df.active >= 8, 'U-pers', np.where(df.active >= 4, 'U-reg', 'U-spor'))
    return np.where(df.group == 'U-seen', u, df.group)


def ridge_all(x, y, lambdas):
    """Ridge (no intercept) of y on sparse x for each lambda, from one Gram matrix."""
    gram = (x.T @ x).toarray()
    xty = np.asarray(x.T @ y)
    out = {}
    for a in lambdas:
        g = gram.copy()
        g.flat[::len(g) + 1] += a
        out[a] = cho_solve(cho_factor(g, check_finite=False), xty, check_finite=False)
    return out


def window_Bs(month):
    """Same construction as data_access.window_exposures, all lambdas at once."""
    chunks = [da.load_month(m) for m in da.window(month)]
    ids = pd.Index(np.unique(np.concatenate([labels for _, _, labels in chunks])))
    x = sparse.vstack([da.align(mu, labels, ids) for _, mu, labels in chunks], format='csr')
    nodes = chunks[0][0].columns
    for prices, _, _ in chunks:
        nodes = nodes.intersection(prices.columns[prices.notna().all()])
    y = np.vstack([prices[nodes].to_numpy() for prices, _, _ in chunks])
    y -= y[:, [nodes.get_loc(da.REFERENCE)]]
    return ridge_all(x, y, LAMBDAS), ids.astype(str), nodes.astype(str)


def oracle_Bs(month):
    """Same ridge on the delivery month's own hours (all hours; class split happens through S)."""
    prices, mu, labels = da.load_month(month)
    ids = pd.Index(np.unique(labels))
    x = da.align(mu, labels, ids)
    nodes = prices.columns[prices.notna().all()]
    y = prices[nodes].to_numpy() - prices[[da.REFERENCE]].to_numpy()
    odd = (prices.index.day % 2).to_numpy() == 1
    cf = {h: ridge_all(x[sel], y[sel], LAMBDAS) for h, sel in (('odd', odd), ('even', ~odd))}
    return ridge_all(x, y, LAMBDAS), ids.astype(str), nodes.astype(str), prices, x, odd, cf


def pathval(v, si, di):
    return v[di] - v[si]


rows, grp_rows, fit_rows = [], [], []
for month in MONTHS:
    tm = time.time()
    names = BOOK.asof(month)
    ctx0 = lib.month_context(month, stats, names)
    BW, wids, wnodes = window_Bs(month)
    assert wids.equals(ctx0['ids']) and wnodes.equals(ctx0['nodes'])
    dev = np.abs(BW[BASE] - ctx0['B']).max()
    assert dev < 1e-6 * max(1.0, np.abs(ctx0['B']).max()), ('window B differs from the cache', month, dev)
    BO, oids, onodes, prices, xo, odd, CF = oracle_Bs(month)
    peak = np.asarray(da.peak_mask(prices.index))
    for cls in CLASSES:
        listing = lib.auction_listing(month, cls, names, CODES.asof(month), ctx0['rep'])
        mask = peak if cls == 'Peak' else ~peak
        csum = prices.loc[mask, onodes].sum().to_numpy()          # class-hour sum of MCC (not hub-relative)
        S_half = {h: np.asarray(xo[mask & sel].sum(axis=0)).ravel() for h, sel in (('odd', odd), ('even', ~odd))}
        for lam in LAMBDAS:
            ctx = dict(ctx0, B=BW[lam])
            case = lib.class_case(ctx, cls, listing, stats)
            df, paths = case['df'].copy(), case['paths']
            df['g2'] = g2(df)
            B, Bo, mw = BW[lam], BO[lam], paths.MW.to_numpy()
            si, di = paths.si.to_numpy(), paths.di.to_numpy()
            osi = onodes.get_indexer(wnodes[si])
            odi = onodes.get_indexer(wnodes[di])
            mt = (osi >= 0) & (odi >= 0)
            S = df.S.to_numpy()
            ok = df.exposed.to_numpy()
            orow = oids.get_indexer(df.index)
            assert (orow[S != 0] >= 0).all(), 'a binding constraint is missing from the oracle B'
            Y = paths.Y.to_numpy()
            vS = S[ok] @ B[df.brow[ok]]
            resid_pay = Y - pathval(vS, si, di)
            assert np.isclose(resid_pay @ mw, case['M_payoff'])
            # oracle pieces on matched paths
            nz = S != 0
            vO = S[nz] @ Bo[orow[nz]]
            Ymcc = csum[odi[mt]] - csum[osi[mt]]
            data_gap = Y[mt] - Ymcc
            o_resid = Ymcc - pathval(vO, osi[mt], odi[mt])
            # cross-fitted oracle: B fitted on even days applied to odd-day S, and the reverse (no in-sample fit)
            So, Se = S_half['odd'][orow[nz]], S_half['even'][orow[nz]]
            assert np.allclose(So + Se, S[nz], atol=1e-6 * max(1.0, np.abs(S).max()))
            Bcf_e, Bcf_o = CF['even'][lam][orow[nz]], CF['odd'][lam][orow[nz]]
            terms, terms_cf = {}, {}
            for g in G2:
                sel = df.g2.to_numpy() == g
                vw = (S[sel & ok] @ B[df.brow[sel & ok]]) if (sel & ok).any() else np.zeros(len(wnodes))
                vo = (S[sel & nz] @ Bo[orow[sel & nz]]) if (sel & nz).any() else np.zeros(len(onodes))
                terms[g] = pathval(vo, osi[mt], odi[mt]) - pathval(vw, si[mt], di[mt])
                sg = sel[nz]
                vcf = So[sg] @ Bcf_e[sg] + Se[sg] @ Bcf_o[sg] if sg.any() else np.zeros(len(onodes))
                terms_cf[g] = pathval(vcf, osi[mt], odi[mt]) - pathval(vw, si[mt], di[mt])
            vOcf = So @ Bcf_e + Se @ Bcf_o
            o_resid_cf = Ymcc - pathval(vOcf, osi[mt], odi[mt])
            assert np.allclose(data_gap + o_resid_cf + sum(terms_cf.values()), resid_pay[mt],
                               atol=1e-6 * max(1.0, np.abs(Y).max())), 'cross-fit identity fails'
            recon = data_gap + o_resid + sum(terms.values())
            assert np.allclose(recon, resid_pay[mt], atol=1e-6 * max(1.0, np.abs(Y).max())), 'oracle identity fails'
            mwm = mw[mt]
            # MW-weighted path payoff R^2: window B x S and oracle B x S against the award payoff Y
            wr2 = lambda y, f, w: 1 - ((y - f) ** 2 @ w) / ((y - (y @ w) / w.sum()) ** 2 @ w)
            r = dict(month=str(month), cls=cls, lam=lam, mwh=case['mwh'], mw_kept=mw.sum(), mw_matched=mwm.sum(),
                     M=case['num'][-1], M_payoff=case['M_payoff'], M_charge=case['M_charge'],
                     attributed_charge=case['attributed_charge'], actual_charge=case['actual_charge'],
                     profit=(Y - paths.P.to_numpy()) @ mw,
                     payoff_resid_matched=resid_pay[mt] @ mwm, payoff_resid_unmatched=resid_pay[~mt] @ mw[~mt],
                     data_gap=data_gap @ mwm, oracle_resid=o_resid @ mwm, oracle_resid_cf=o_resid_cf @ mwm,
                     r2_payoff_oracle_cf=wr2(Y[mt], pathval(vOcf, osi[mt], odi[mt]), mwm),
                     r2_payoff_window=wr2(Y[mt], pathval(vS, si[mt], di[mt]), mwm),
                     r2_payoff_oracle=wr2(Y[mt], pathval(vO, osi[mt], odi[mt]), mwm),
                     r2_ymcc_vs_award=wr2(Y[mt], Ymcc, mwm), path_r2_profit=case['path_r2'])
            for g in G2:
                r['dB_' + g] = terms[g] @ mwm
                r['dBcf_' + g] = terms_cf[g] @ mwm
            rows.append(r)
            # group dollars (constraint route X_k c_k) with the U split
            dd = df[df.exposed].assign(d=lambda t: t.X * t.c).groupby('g2').d.sum()
            for g in G2:
                grp_rows.append(dict(month=str(month), cls=cls, lam=lam, group=g, dollars=dd.get(g, 0.0)))
            grp_rows.append(dict(month=str(month), cls=cls, lam=lam, group='M', dollars=case['num'][-1]))
            fit = lib.nodal_fit(ctx, cls, paths, K=200, rho=0.01)
            fit_rows.append(dict(month=str(month), cls=cls, lam=lam, **fit))
    print(month, f'{time.time() - tm:.0f}s', flush=True)

R = pd.DataFrame(rows)
G = pd.DataFrame(grp_rows)
F = pd.DataFrame(fit_rows)
tag = '' if len(sys.argv) == 1 else '_smoke'
T = HERE / 'tables'
R.to_csv(T / f'M_oracle_monthly{tag}.csv', index=False)
G.to_csv(T / f'M_oracle_groups_monthly{tag}.csv', index=False)
F.to_csv(T / f'M_oracle_nodalfit_monthly{tag}.csv', index=False)

# ---- summaries ($M over 2021-2024, per lambda) ----
money = ['profit', 'M', 'M_payoff', 'M_charge', 'payoff_resid_matched', 'payoff_resid_unmatched', 'data_gap',
         'oracle_resid', 'oracle_resid_cf'] + ['dB_' + g for g in G2] + ['dBcf_' + g for g in G2]
S1 = R.groupby('lam')[money].sum() / 1e6
S1['attributed_share'] = R.groupby('lam').attributed_charge.sum() / R.groupby('lam').actual_charge.sum()
S1['mw_matched_share'] = R.groupby('lam').mw_matched.sum() / R.groupby('lam').mw_kept.sum()
for c in ['r2_payoff_window', 'r2_payoff_oracle', 'r2_payoff_oracle_cf', 'r2_ymcc_vs_award', 'path_r2_profit']:
    S1[c + '_mean'] = R.groupby('lam')[c].mean()
S1 = S1.join(F.groupby('lam')[['r2_cv', 'r2_block_cv', 'path_r2_cv_mw']].mean().add_suffix('_mean'))
S1.to_csv(T / f'M_oracle_summary{tag}.csv')
S2 = (G.groupby(['lam', 'group']).dollars.sum() / 1e6).unstack('group')[G2 + ['M']]
S2['Total'] = S2.sum(axis=1)
S2.to_csv(T / f'M_oracle_groups_by_lambda{tag}.csv')

# monthly $/MWh series and NW(3) t at the base lambda
base = R[R.lam == BASE]
mwh = base.groupby('month').mwh.sum()
seen = ['dB_L-pers', 'dB_L-reg', 'dB_L-spor', 'dB_U-pers', 'dB_U-reg', 'dB_U-spor']
series = {'M': ['M'], 'payoff residual': ['M_payoff'], 'unattributed charge': ['M_charge'],
          'unmatched paths': ['payoff_resid_unmatched'], 'data gap': ['data_gap'], 'oracle residual': ['oracle_resid'],
          'dB seen (L+U)': seen, 'dB L-new': ['dB_L-new'], 'dB N-fam': ['dB_N-fam'], 'dB N-dev': ['dB_N-dev'],
          'cross-fit oracle residual': ['oracle_resid_cf'], 'dBcf seen (L+U)': ['dBcf_' + c[3:] for c in seen],
          'dBcf L-new': ['dBcf_L-new'], 'dBcf N-fam': ['dBcf_N-fam'], 'dBcf N-dev': ['dBcf_N-dev']}
tt = []
if len(mwh) > 6:
    for k, cols in series.items():
        s = base.groupby('month')[cols].sum().sum(axis=1) / mwh
        mean, t, _ = lib.hac_mean(s.to_numpy(), s.index)
        tt.append(dict(item=k, dollars_M=base[cols].sum().sum() / 1e6, mean_per_mwh=mean, nw_t=t,
                       share_months_pos=float((s > 0).mean())))
    pd.DataFrame(tt).to_csv(T / 'M_oracle_base_tstats.csv', index=False)
    yr = base.assign(year=base.month.str[:4]).groupby('year')[money].sum() / 1e6
    yr.to_csv(T / 'M_oracle_base_by_year.csv')

pd.set_option('display.width', 250)
pd.set_option('display.max_columns', 40)
print(S1.round(3).T.to_string())
print(S2.round(2).to_string())
if tt:
    print(pd.DataFrame(tt).round(4).to_string())
print(f'done {time.time() - T0:.0f}s')
