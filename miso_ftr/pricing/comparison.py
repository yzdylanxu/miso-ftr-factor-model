"""Paired path regressions, matching endpoint exclusions in miso_ftr.pricing.factors."""
import numpy as np
import pandas as pd
from scipy.linalg import orthogonal_procrustes
from scipy import stats

from miso_ftr.data.panel import TABLES, WORK
from miso_ftr.pricing.factors import CACHE, MONTHS, PAIRS, KEY, fold, infer
from miso_ftr.network.rank import OUT, RANKS
from miso_ftr.network.characteristics import TRIO, EXTRA

BASES = ['physical','stable','statistical']
COMPRESSED = ['svd_'+n for n in TRIO]
CHAR = TRIO + EXTRA + COMPRESSED
SPECS = {'market':['market'], 'direct3':TRIO, 'compressed3':COMPRESSED,
         'direct5':TRIO+EXTRA, 'market_direct3':['market',*TRIO]}
for name in CHAR:
    SPECS[name] = [name]
for name in BASES:
    for k in RANKS:
        SPECS[f'{name}_{k}'] = [f'{name}_{k}_{i}' for i in range(k)]


def aligned(month):
    with np.load(OUT / '2021-01.npz') as first, np.load(OUT / f'{month}.npz') as current:
        nodes = pd.Index(current['nodes'])
        common = nodes.intersection(first['nodes'])
        now = nodes.get_indexer(common)
        then = pd.Index(first['nodes']).get_indexer(common)
        bases = {}
        for model in BASES:
            basis, anchor = current[model], first[model]
            for k in RANKS:
                # Preserve the actual leading k-dimensional subspace at each rank.
                rotation, _ = orthogonal_procrustes(basis[now,:k], anchor[then,:k])
                bases[f'{model}_{k}'] = basis[:,:k] @ rotation
        return nodes, bases


def spread(frame):
    scores = frame[CHAR].to_numpy()
    profit = frame.profit.to_numpy()
    n = len(frame)//5
    order = np.argpartition(scores, (n-1, len(frame)-n), axis=0)
    high = profit[order[-n:]].mean(axis=0)
    low = profit[order[:n]].mean(axis=0)
    return dict(zip(CHAR, high-low))


def construct():
    rows, returns = [], []
    for month in MONTHS:
        paths = pd.read_pickle(OUT / f'{month}-paths.pkl')
        nodes, bases = aligned(month)
        nodal = pd.read_pickle(WORK / f'{month}-nodal.pkl')
        buckets = np.array([fold(n) for n in nodes])
        for label, group in paths.groupby('Class'):
            y = nodal[label].reindex(nodes).to_numpy()
            returns.append(dict(month=month, Class=label, **spread(group)))
            for left,right in PAIRS:
                excluded = [left,right]
                train = np.isfinite(y) & ~np.isin(buckets,excluded)
                valid = ~group.left.isin(excluded) & ~group.right.isin(excluded)
                row = dict(month=month, Class=label, pair=10*left+right, **spread(group[valid]))
                for spec,v in bases.items():
                    design = np.column_stack([np.ones(train.sum()),v[train]])
                    beta, _, rank, _ = np.linalg.lstsq(design,y[train],rcond=None)
                    if rank != design.shape[1]:
                        raise ValueError((month,label,spec))
                    row.update(zip(SPECS[spec], beta[1:]))
                rows.append(row)
    factors = pd.DataFrame(rows).merge(pd.read_pickle(CACHE/'factors.pkl')[
        ['month','Class','pair','market']], on=['month','Class','pair'], validate='one_to_one')
    factors.to_pickle(OUT / 'factors.pkl')
    monthly = pd.DataFrame(returns)
    monthly.to_csv(TABLES / 'grid-sort-months.csv',index=False)
    pooled = monthly.groupby('month')[CHAR].mean().reset_index()
    pooled['Class'] = 'pooled'
    all_returns = pd.concat([monthly,pooled]).melt(id_vars=['month','Class'])
    tests = infer(all_returns, ['Class','variable'], 'value')
    tests['bh_q'] = stats.false_discovery_control(tests.p)
    tests.to_csv(TABLES / 'grid-sorts.csv',index=False)


def batch_fit(y, factors):
    """Compute calendar-HAC alphas on many unbalanced paths sharing one factor panel."""
    mask = np.isfinite(y)
    values = np.nan_to_num(y)
    x = np.column_stack([np.ones(len(factors)), factors])
    x[:,1:] /= x[:,1:].std(axis=0)
    n = mask.sum(axis=1)
    df = n-x.shape[1]
    gram = (mask @ (x[:,:,None]*x[:,None,:]).reshape(len(x),-1)).reshape(len(y),x.shape[1],x.shape[1])
    inv = np.linalg.inv(gram)
    beta = np.einsum('nij,nj->ni', inv, values @ x)
    residual = (values - beta @ x.T) * mask
    influence = (inv[:,0,:] @ x.T) * residual
    variance = (influence**2).sum(axis=1)
    for lag in range(1,4):
        variance += 2*(1-lag/4)*(influence[:,lag:]*influence[:,:-lag]).sum(axis=1)
    se = np.sqrt(variance*n/df)
    alpha = beta[:,0]
    p = 2*stats.t.sf(np.abs(alpha)/se, df)
    total = ((values-values.sum(axis=1)[:,None]/n[:,None])**2 * mask).sum(axis=1)
    adjusted = 1-(residual**2).sum(axis=1)/total*(n-1)/df
    return np.column_stack([np.abs(alpha),p,adjusted])


def evaluate():
    factors = pd.read_pickle(OUT/'factors.pkl')
    obs = pd.concat(pd.read_pickle(OUT/f'{m}-paths.pkl')[KEY+['month','pair','profit']] for m in MONTHS)
    results = []
    for sample, months, minimum in [('validation',MONTHS[:36],24),('evaluation',MONTHS[36:],16),
                                    ('pooled',MONTHS,36)]:
        by_model = {name:[] for name in SPECS}
        subset = obs[obs.month.isin(months)]
        counts = subset.groupby(KEY).size()
        active = subset[pd.MultiIndex.from_frame(subset[KEY]).isin(counts.index[counts.ge(minimum)])]
        for (label,pair),group in active.groupby(['Class','pair']):
            y = group.pivot(index=KEY,columns='month',values='profit').reindex(columns=months).to_numpy()
            y = y[np.nanmax(y,axis=1)-np.nanmin(y,axis=1)>1e-10]
            f = factors[(factors.Class==label)&(factors.pair==pair)].set_index('month').loc[months]
            for name,cols in SPECS.items():
                by_model[name].append(batch_fit(y,f[cols].to_numpy()))
        for name, pieces in by_model.items():
            estimates = np.vstack(pieces)
            if not np.isfinite(estimates).all():
                raise ValueError((sample, name))
            absolute,p,adj = estimates.T
            results.append(dict(sample=sample,model=name,k=len(SPECS[name]),paths=len(p),
                                mean_abs_alpha=absolute.mean(),median_abs_alpha=np.median(absolute),
                                sig_10=(p<=.1).mean(),mean_adj_r2=adj.mean()))
    table = pd.DataFrame(results)
    table['chosen_on_validation'] = False
    for model in BASES:
        group = table[table.model.str.startswith(model+'_') & table['sample'].eq('validation')]
        chosen = group.loc[group.mean_abs_alpha.idxmin(),'model']
        table.loc[table.model.eq(chosen),'chosen_on_validation'] = True
    table.to_csv(TABLES / 'grid-pricing.csv', index=False)
    print(table[table.chosen_on_validation | table.model.isin(['direct3','compressed3','market','direct5'])].to_string(index=False))


if __name__ == '__main__':
    construct()
    evaluate()
