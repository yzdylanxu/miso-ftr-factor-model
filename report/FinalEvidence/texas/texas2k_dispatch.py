"""Python replica of the notebook's B-theta DCOPF (HiGHS), to measure congestion on sample hours."""
import sys, re, numpy as np, pandas as pd, scipy.sparse as sp
from scipy.optimize import linprog
D = sys.argv[1]; HOURS = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv)>2 else None

def block(txt, name):
    m = re.search(r'mpc\.%s\s*=\s*\[(.*?)\];' % name, txt, re.S)
    rows = [r.split('%')[0].strip().rstrip(';') for r in m.group(1).strip().split('\n')]
    return np.array([[float(v) for v in r.split()] for r in rows if r])
txt = open(f'{D}/Texas2k_series25_2025.m').read()
bus, gen, gc, br = block(txt,'bus'), block(txt,'gen'), block(txt,'gencost'), block(txt,'branch')
base = 100.0
bid = {int(b): i for i, b in enumerate(bus[:,0])}
on = br[:,10] > 0
print('branches', len(br), 'in service', on.sum(), 'rate_a==0', (br[on,5]==0).sum(), 'gen status off', (gen[:,7]==0).sum())
br = br[on]
f = np.array([bid[int(x)] for x in br[:,0]]); t = np.array([bid[int(x)] for x in br[:,1]])
x = br[:,3]; r = br[:,2]
b = -(-x/(r**2+x**2)) * base   # notebook: B = -b, b = -x/(r^2+x^2) (pu) * base -> MW/rad
rate = br[:,5].copy()
gidx = pd.read_csv(f'{D}/gen_index.csv'); lidx = pd.read_csv(f'{D}/load_index.csv')
gbus = np.array([bid[int(x)] for x in gen[:,0]]); pmax0 = gen[:,8].copy(); typ = gidx['type'].values
cost = gc[:,5]  # model 2 n=3: c2 c1 c0 -> col 4,5,6
assert (gc[:,3]==3).all()
lbus = np.array([bid[int(x)] for x in lidx['bus_id']])
dem = pd.read_csv(f'{D}/Texas2k_nodal_demand_hourly.csv').values*1000
pv = pd.read_csv(f'{D}/Texas2k_nodal_pv_cap_hourly.csv').values
wd = pd.read_csv(f'{D}/Texas2k_nodal_wd_cap_hourly.csv').values
hy = pd.read_csv(f'{D}/Texas2k_nodal_hy_cap_hourly.csv').values
nb, ng, nl, nL = len(bus), len(gen), len(br), len(lbus)
VOLL = 1e4
# vars: PG(ng), f(nl), theta(nb), LS(nL)
nv = ng+nl+nb+nL
c = np.r_[cost, np.zeros(nl+nb), VOLL*np.ones(nL)]
# balance rows: gen - (d - LS) + inflow - outflow = 0
Ag = sp.csr_matrix((np.ones(ng),(gbus,np.arange(ng))),shape=(nb,ng))
Af = sp.csr_matrix((np.r_[np.ones(nl),-np.ones(nl)],(np.r_[t,f],np.r_[np.arange(nl),np.arange(nl)])),shape=(nb,nl))
Al = sp.csr_matrix((np.ones(nL),(lbus,np.arange(nL))),shape=(nb,nL))
Abal = sp.hstack([Ag,Af,sp.csr_matrix((nb,nb)),Al])
# flow def: f - b*(th_f - th_t) = 0 ; notebook B=-branch.b where branch.b=-x/(r2+x2)*base -> B = x/(r2+x2)*base
B = x/(r**2+x**2)*base
Ath = sp.csr_matrix((np.r_[-B,B],(np.r_[np.arange(nl),np.arange(nl)],np.r_[f,t])),shape=(nl,nb))
Aflow = sp.hstack([sp.csr_matrix((nl,ng)),sp.eye(nl),Ath,sp.csr_matrix((nl,nL))])
Aref = sp.csr_matrix(([1.0],([0],[ng+nl+0])),shape=(1,nv))
Aeq = sp.vstack([Abal,Aflow,Aref]).tocsr()
H = HOURS or list(range(0,8760,25))
out=[]; LMP=[]; MU=[]
for h in H:
    fac = np.ones(ng)
    m = typ=='pv'; fac[m]=pv[h,gbus[m]]
    m = typ=='wd'; fac[m]=wd[h,gbus[m]]
    m = typ=='hy'; fac[m]=np.minimum(1,hy[h,gbus[m]])
    fac[typ=='es']=0
    pmax = pmax0*fac
    d = dem[h]
    beq = np.r_[np.bincount(lbus,weights=d,minlength=nb), np.zeros(nl), 0]
    bounds = [(0,p) for p in pmax]+[(-s,s) for s in rate]+[(None,None)]*nb+[(0,dd) for dd in d]
    res = linprog(c, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
    if not res.success: raise RuntimeError((h, res.message))
    lmp = res.eqlin.marginals[:nb]
    fl = res.x[ng:ng+nl]
    mu = res.upper.marginals[ng:ng+nl] + res.lower.marginals[ng:ng+nl]  # sign: nonzero when binding
    LMP.append(lmp); MU.append(mu)
    bind = np.where(np.abs(mu)>1e-6)[0]
    rent = float(np.sum(np.abs(mu)*rate))  # congestion rent = sum |mu| F
    out.append(dict(h=h, load=d.sum(), lmp_min=lmp.min(), lmp_max=lmp.max(), lmp_med=np.median(lmp),
                    n_bind=len(bind), rent=rent, shed=res.x[-nL:].sum(), binds=';'.join(map(str,bind))))
    print(out[-1]['h'], round(out[-1]['load']), round(lmp.min(),2), round(np.median(lmp),2), round(lmp.max(),2), len(bind), round(rent), flush=True)
pd.DataFrame(out).to_csv('sample_hours.csv', index=False)

np.savez('duals.npz', LMP=np.array(LMP), MU=np.array(MU), H=np.array(H), f=f, t=t, B=B, rate=rate)
