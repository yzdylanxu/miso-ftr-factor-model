"""Direct physical path risks and a matched rank-three compression ablation."""
import numpy as np
import pandas as pd
from scipy import sparse

from miso_ftr.data.panel import peak_mask
from miso_ftr.network.rank import OUT, identities, metadata, prior_for
from miso_ftr.pricing.factors import CACHE, MONTHS
from miso_ftr.network.rolling import load_month, align, fit_exposures, training_data

TRIO = ['mean','volatility','downside']
EXTRA = ['concentration','instability']


def moments(hourly, source, sink):
    # Path-major blocks make the tail calculation contiguous and bound memory.
    gap = hourly[sink] - hourly[source]
    mean = gap.mean(axis=1)
    vol = gap.std(axis=1)
    count = int(np.ceil(.05 * gap.shape[1]))
    gap.partition(count-1, axis=1)
    downside = -gap[:, :count].mean(axis=1)
    return np.column_stack([mean, vol, downside])


def risks(frame, x, coefficients, change, vectors):
    fitted = x @ coefficients
    compressed = (fitted @ vectors) @ vectors.T
    full = np.ascontiguousarray(fitted.T)
    reduced = np.ascontiguousarray(compressed.T)
    scale = np.sqrt(np.asarray(x.power(2).mean(axis=0)).ravel())
    exposure = np.ascontiguousarray(coefficients.T*scale)
    drift = np.ascontiguousarray(change.T*scale)
    blocks = []
    for offset in range(0, len(frame), 512):
        batch = frame.iloc[offset:offset+512]
        s, d = batch.src.to_numpy(), batch.dst.to_numpy()
        weight = (exposure[d]-exposure[s])**2
        total = weight.sum(axis=1)
        hhi = np.divide((weight**2).sum(axis=1), total**2,
                        out=np.zeros_like(total), where=total>0)
        instability = np.linalg.norm(drift[d]-drift[s], axis=1)
        blocks.append(np.column_stack([moments(full,s,d), hhi, instability, moments(reduced,s,d)]))
    return np.vstack(blocks)


def main():
    history = metadata()
    dates, nodes, ids, x, y = training_data(pd.Period('2020-12'))
    first = fit_exposures(x,y)[1]
    previous = (pd.DataFrame(first,index=ids,columns=nodes), identities(history,dates))
    del x,y
    for month in MONTHS:
        period = pd.Period(month)
        dates = pd.period_range(max(pd.Period('2020-01'),period-13),period-2,freq='M')
        with np.load(OUT / f'{month}.npz') as saved:
            nodes, ids = pd.Index(saved['nodes']), pd.Index(saved['ids'])
            coefficients, vectors = saved['coefficients'], saved['physical'][:, :3]
        signatures = identities(history, dates)
        prior = prior_for(previous, signatures, ids, nodes)
        change = np.nan_to_num(coefficients-prior)
        previous = (pd.DataFrame(coefficients,index=ids,columns=nodes), signatures)
        chunks = [load_month(m) for m in dates]
        x = sparse.vstack([align(mu, labels, ids) for _,mu,labels in chunks], format='csr')
        peak = peak_mask(pd.date_range(dates[0].start_time, periods=x.shape[0], freq='h'))
        paths = pd.read_pickle(CACHE / f'{month}.pkl')
        paths['src'] = nodes.get_indexer(paths.Source)
        paths['dst'] = nodes.get_indexer(paths.Sink)
        paths = paths.loc[(paths.src>=0)&(paths.dst>=0)].copy()
        fields = TRIO + EXTRA + ['svd_'+name for name in TRIO]
        for label, group in paths.groupby('Class'):
            mask = peak if label == 'Peak' else ~peak
            paths.loc[group.index,fields] = risks(group,x[mask],coefficients,change,vectors)
        if not np.isfinite(paths[fields].to_numpy()).all():
            raise ValueError(month)
        paths.to_pickle(OUT / f'{month}-paths.pkl')
        print(month, len(paths), flush=True)


if __name__ == '__main__':
    main()
