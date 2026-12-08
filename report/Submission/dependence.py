"""Stress test the historical joint distribution. Run from repository root."""
from pathlib import Path
from miso_ftr.portfolio import cvar as cp
from miso_ftr.pricing.factors import infer
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
rng=np.random.default_rng(1509)
betas=pd.read_csv('research/cvar-coefficients.csv')
reference=pd.read_csv('research/cvar-monthly.csv').query("portfolio=='premium_theta_0.00'").set_index(['month','Class'])
rows=[]
for t,mo in enumerate(cp.MONTHS):
    if t<12:continue
    paths=pd.read_pickle(cp.RISK/f'{mo}.pkl')
    history=pd.concat([cp.mcc(m) for m in cp.window(mo)])
    current=cp.mcc(mo)
    for label,g in paths.groupby('Class'):
        a=g.nlargest(cp.UNIVERSE,'mw')
        z=cp.standardize(g).loc[a.index].to_numpy()
        b=betas[(betas.Class==label)&betas.month.isin(cp.MONTHS[:t-1])][['const']+cp.FEATURES].mean().to_numpy()
        mu=b[0]+z@b[1:]
        h=cp.daily(history,label,a.Source,a.Sink)
        r=mu+(h-h.mean(axis=0))
        actual=cp.daily(current,label,a.Source,a.Sink)-a.price_mwh.to_numpy()
        for k in range(4):
            mat=r if k==0 else rng.permuted(r,axis=0)
            assert np.allclose(mat.mean(axis=0),mu)
            _,floor=cp.solve(mu,mat,'min');x,low=cp.solve(mu,mat,floor+1e-6*(1+abs(floor)));w=x/cp.BUDGET
            risk=cp.cvar(-(actual@w));gain=a.profit.to_numpy()@w
            if k==0:
                ref=reference.loc[(mo,label)]
                assert abs(risk-ref.realized_cvar)<1e-4 and abs(gain-ref.realized_profit)<1e-4
            rows.append([mo,label,k,low/cp.BUDGET,cp.cvar(-(r@w)),risk,gain])
    print(mo,flush=True)
p=pd.DataFrame(rows,columns=['month','class','draw','model_tail','joint_tail','realized_tail','profit'])
p.to_csv(D/'dependence.csv',index=False)
p['shuffled']=p.draw>0
cols=['model_tail','joint_tail','realized_tail','profit']
m=p.groupby(['month','shuffled'])[cols].mean()
print(m.groupby('shuffled').mean().to_string())
d=m.xs(True,level=1)-m.xs(False,level=1)
t=infer(d.reset_index().melt(id_vars='month'),['variable'],'value')
print(t.to_string());t.to_csv(D/'paired.csv',index=False)
