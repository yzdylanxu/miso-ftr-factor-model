"""Run from repo root with PYTHONPATH=. .venv/bin/python report/Submission/audit.py"""
from pathlib import Path
from time import perf_counter
import numpy as np,pandas as pd,scipy,platform
from scipy.optimize import linprog
from miso_ftr.portfolio import cvar as cp
from miso_ftr.network.rolling import training_data,fit_exposures
D=Path(__file__).resolve().parent
print(platform.machine(),platform.python_version(),np.__version__,scipy.__version__,flush=True)
def dispatch(mesh,cap):
    # A,B,C. B is angle reference. Positive flows AB, CB, AC.
    K=np.array([[1,-1,0],[0,-1,1],[1,0,-1]],float)[:2+mesh]
    H=1000*K[:,[0,2]]
    G=np.eye(3)[:,[0,2]]
    F=np.array([cap,120,120])[:len(K)]
    start=perf_counter()
    sol=linprog([20,70,0,0],A_ub=np.c_[np.zeros((2*len(K),2)),np.vstack([H,-H])],b_ub=np.r_[F,F],A_eq=np.c_[G,-K.T@H],b_eq=[0,100,0],bounds=[(0,120)]*2+[(None,None)]*2,method='highs')
    assert sol.success
    return [mesh,cap,*sol.x[:2],*(H@sol.x[2:])[:2],sol.fun,*sol.eqlin.marginals,-sol.ineqlin.marginals[0],perf_counter()-start]
rows=[dispatch(m,b) for m in [0,1] for b in [50,51,70]]
a=pd.DataFrame(rows,columns='mesh limit gA gC fAB fCB cost pA pB pC relief seconds'.split())
for m in [0,1]:
    q=a[a.mesh==m];assert abs(q.iloc[0].cost-q.iloc[1].cost-q.iloc[0].relief)<1e-6
a.to_csv(D/'dispatch.csv',index=False);print(a.to_string(),flush=True)
ref=pd.read_csv('research/rolling-fit.csv').set_index('month')
rows=[]
for mo in ['2021-01','2023-06','2025-12']:
    _,nodes,ids,X,Y=training_data(pd.Period(mo,'M'))
    t=perf_counter();r,b,e=fit_exposures(X,Y);dt=perf_counter()-t
    assert np.max(abs(b))<=1+1e-8 and np.sum(abs(b)==1)==ref.loc[mo,'bound_active']
    rows.append([mo,len(nodes),len(ids),X.shape[0],np.sum(abs(b)==1),e,dt]);print(rows[-1],flush=True)
    del r,b,X,Y
pd.DataFrame(rows,columns='month nodes ids hours active kkt seconds'.split()).to_csv(D/'qp_times.csv',index=False)
from miso_ftr.network.rolling import load_month
load_month.cache_clear()
betas=pd.read_csv('research/cvar-coefficients.csv');target=pd.read_csv('research/cvar-monthly.csv')
old=cp.solve;rows=[]
def timed(mu,r,limit=None):
    t=perf_counter();x,risk=old(mu,r,limit);elapsed=perf_counter()-t
    assert abs(x.sum()-100)<1e-5 and min(x)>=-1e-6 and max(x)<=5.000001
    if isinstance(limit,(int,float)):assert risk<=limit+1e-5
    rows.append([mo,len(rows)%28,len(mu),len(r),str(limit),risk,elapsed]);return x,risk
cp.solve=timed
for mo in ['2022-01','2023-06','2024-06','2025-12']:
    frame,_=cp.run_month(mo,betas)
    ix=['Class','portfolio'];cols=['realized_profit','realized_cvar']
    delta=(frame.set_index(ix)[cols]-target[target.month==mo].set_index(ix)[cols]).abs().max().max()
    print(mo,delta,flush=True);assert delta<1e-4
z=pd.DataFrame(rows,columns='month run paths days budget risk seconds'.split());z.to_csv(D/'lp_times.csv',index=False);print(z.describe())
