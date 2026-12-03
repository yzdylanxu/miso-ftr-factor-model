"""MISO research pilot; run from project root: python run_analysis.py."""
import argparse, zipfile, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.linalg import solve, lstsq, svdvals
from sklearn.utils.extmath import randomized_svd
from pandas.tseries.holiday import AbstractHolidayCalendar, Holiday, USMemorialDay, USLaborDay, USThanksgivingDay, sunday_to_monday

class Calendar(AbstractHolidayCalendar):
    rules=[Holiday('New Year',month=1,day=1,observance=sunday_to_monday), USMemorialDay, Holiday('July 4',month=7,day=4,observance=sunday_to_monday), USLaborDay, USThanksgivingDay, Holiday('Christmas',month=12,day=25,observance=sunday_to_monday)]

def peak_mask(idx):
    holidays=Calendar().holidays(idx.min().normalize(),idx.max().normalize())
    return (idx.dayofweek<5)&(~idx.normalize().isin(holidays))&(idx.hour>=6)&(idx.hour<=21)

def load_mcc(data):
    frames=[]; hours=[f'HE{i}' for i in range(1,25)]
    for f in sorted(data.glob('*DA_LMP*.zip')):
        with zipfile.ZipFile(f) as z:
            for n in z.namelist():
                if not n.lower().endswith('.csv'): continue
                x=pd.read_csv(z.open(n),usecols=['MARKET_DAY','NODE','VALUE']+hours,low_memory=False)
                x=x.loc[x.VALUE.eq('MCC')].drop(columns='VALUE')
                x['MARKET_DAY']=pd.to_datetime(x.MARKET_DAY); x[hours]=x[hours].apply(pd.to_numeric,errors='coerce')
                if x.duplicated(['MARKET_DAY','NODE']).any(): raise ValueError(f'Duplicate MCC in {f}')
                q=x.set_index(['MARKET_DAY','NODE'])[hours].unstack('NODE').sort_index(axis=1,level=1)
                # Explicit HE-major order; reshape days x hours x nodes to hours x nodes.
                nodes=sorted(x.NODE.unique()); q=q.reindex(columns=pd.MultiIndex.from_product([hours,nodes]))
                idx=pd.DatetimeIndex(q.index.repeat(24))+pd.to_timedelta(np.tile(np.arange(24),len(q)),unit='h')
                frames.append(pd.DataFrame(q.to_numpy(dtype='float32').reshape(-1,len(nodes)),index=idx,columns=nodes))
                print('MCC',f.name,frames[-1].shape,flush=True)
    c=pd.concat(frames).sort_index(); assert c.index.is_unique
    return c.reindex(pd.date_range(c.index.min(),c.index.max(),freq='h'))

def load_constraints(data,idx,out):
    fs=[]
    for f in sorted(data.glob('*_da_bc_HIST.csv')):
        x=pd.read_csv(f,skiprows=2,low_memory=False); x=x.loc[x['Market Date'].astype(str).str.fullmatch(r'\d{1,2}/\d{1,2}/\d{4}')].copy(); x['time']=pd.to_datetime(x['Market Date'])+pd.to_timedelta(pd.to_numeric(x['Hour of Occurrence'])-1,unit='h')
        x['mu']=pd.to_numeric(x['Shadow Price'].astype(str).str.replace(r'[\$,)]','',regex=True).str.replace('(','-',regex=False),errors='raise'); fs.append(x)
    b=pd.concat(fs,ignore_index=True); b=b[b.time.isin(idx)].copy(); dup=b.duplicated(['time','Constraint_ID'],keep=False)
    pd.DataFrame([{'records':len(b),'ids':b.Constraint_ID.nunique(),'duplicate_key_rows':int(dup.sum()),'observed_days':b.time.dt.normalize().nunique()}]).to_csv(out/'constraint_audit.csv',index=False)
    b.loc[dup].to_csv(out/'duplicate_constraints.csv',index=False)
    return b.pivot_table(index='time',columns='Constraint_ID',values='mu',aggfunc='sum',fill_value=0).reindex(idx,fill_value=0).astype('float32')

def auctions(data,out):
    allrows=[]; audits=[]; shadows={}
    for f in sorted(data.glob('*ftr*results*.zip')):
        with zipfile.ZipFile(f) as z:
            names={Path(n).name:n for n in z.namelist() if n.endswith('.csv')}
            for base,n in names.items():
                if not base.startswith('MarketResults_'): continue
                key=base.removeprefix('MarketResults_'); a=pd.read_csv(z.open(n),dtype={'FTRID':str,'MarketParticipant':str}); p=pd.read_csv(z.open(names['SourceSinkShadowPrices_'+key])); b=pd.read_csv(z.open(names['BindingConstraint_'+key]));
                phi=p.set_index(['SourceSink','Class']).ShadowPrice; assert phi.index.is_unique
                s=phi.reindex(pd.MultiIndex.from_frame(a[['Source','Class']])).to_numpy(); d=phi.reindex(pd.MultiIndex.from_frame(a[['Sink','Class']])).to_numpy(); err=s-d-a.ClearingPrice
                a['auction']=pd.Timestamp(f.name[:8]); a['product']=key.removesuffix('.csv'); a['kind']='monthly' if 'mpma' in f.name else 'annual'; a['StartDate']=pd.to_datetime(a.StartDate); a['EndDate']=pd.to_datetime(a.EndDate)
                audits.append(dict(archive=f.name,product=a['product'].iloc[0],awards=len(a),matched=int(np.isfinite(err).sum()),abs_error_sum=float(np.nansum(abs(err))),max_error=float(np.nanmax(abs(err))),constraints=len(b),nodes=p.SourceSink.nunique()))
                allrows.append(a); shadows[(a['auction'].iloc[0],a['product'].iloc[0])]=p
    pd.DataFrame(audits).to_csv(out/'auction_audit.csv',index=False)
    return pd.concat(allrows,ignore_index=True),shadows

def panel(a,c,out):
    peak=peak_mask(c.index); rows=[]; coverage=[]
    a=a[(a.HedgeType=='OBL')&(a.Category=='PTP')&(a.Type=='BUY')&(a.MW>0)].copy()
    for (auction,prod,st,en,cl),g in a.groupby(['auction','product','StartDate','EndDate','Class']):
        if cl not in ('Peak','Off-peak'): raise ValueError(cl)
        nhrs=int((en-st).days+1)*24; mask=(c.index>=st)&(c.index<en+pd.Timedelta(days=1)); full=int(mask.sum())==nhrs
        mask &= peak if cl=='Peak' else ~peak; h=int(mask.sum());
        if not full or h==0:
            coverage.append(dict(auction=auction,product=prod,start=st,end=en,peak_class=cl,awards=len(g),matched=0,mw=g.MW.sum(),matched_mw=0,full_calendar=False)); continue
        p=c.loc[mask].sum(axis=0,min_count=h); s=g.Source.map(p); d=g.Sink.map(p); ok=s.notna()&d.notna();
        coverage.append(dict(auction=auction,product=prod,start=st,end=en,peak_class=cl,awards=len(g),matched=int(ok.sum()),mw=g.MW.sum(),matched_mw=g.loc[ok,'MW'].sum(),full_calendar=True));
        g=g.loc[ok].copy(); g['hours']=h; g['target_per_mw']=d[ok]-s[ok]; g['profit_per_mwh']=(g.target_per_mw-g.ClearingPrice)/h; g['target_profit_dollars']=(g.target_per_mw-g.ClearingPrice)*g.MW; g['prompt']=(g.kind=='monthly')&(g.StartDate==g.auction)&(g.EndDate==g.StartDate+pd.offsets.MonthEnd(0)); rows.append(g)
    p=pd.concat(rows,ignore_index=True); p.to_pickle(out/'buy_panel.pkl'); pd.DataFrame(coverage).to_csv(out/'panel_coverage.csv',index=False)
    g=p[p.prompt].copy(); g['negative_price']=g.ClearingPrice<0; g['zero_price']=g.ClearingPrice==0; g['positive_profit']=g.profit_per_mwh>0
    summ=[]
    for t,x in g.groupby('auction'):
        summ.append(dict(month=t,awards=len(x),paths=x.groupby(['Source','Sink','Class']).ngroups,mw=x.MW.sum(),hours_weighted=(x.MW*x.hours).sum(),mean_profit=x.profit_per_mwh.mean(),mw_hour_profit=x.target_profit_dollars.sum()/(x.MW*x.hours).sum(),positive_profit=x.positive_profit.mean(),negative_price=x.negative_price.mean(),zero_price=x.zero_price.mean(),target_profit=x.target_profit_dollars.sum()))
    pd.DataFrame(summ).to_csv(out/'prompt_summary.csv',index=False)
    return p

def rmse(x,y):return float(np.sqrt(np.mean((x-y)**2)))
def fit_ridge(x,y,alpha):
    xx=x.T@x; xx.flat[::len(xx)+1]+=alpha
    return solve(xx,x.T@y,assume_a='pos')

def physical(c,m,p,shadows,out):
    tr=c.index<'2024-05-01'; va=(c.index>='2024-05-01')&(c.index<'2024-06-01'); test=c.index>='2024-06-01'
    ref='INDIANA.HUB'; assert ref in c and c[ref].notna().all()
    nodes=c.columns[c.loc[tr|va].notna().all()]; c=c[nodes]; y=c.sub(c[ref],axis=0).to_numpy(dtype='float64');
    ids=m.columns[m.loc[tr].ne(0).sum()>0]; x=m[ids].to_numpy(dtype='float64')
    ss=svdvals(x[tr]); tol=ss[0]*max(x[tr].shape)*np.finfo(float).eps; rank=int((ss>tol).sum())
    pd.DataFrame([dict(train_hours=int(tr.sum()),nodes=len(nodes),train_constraints=len(ids),rank=rank,condition=float(ss[0]/ss[rank-1]),validation_hours=int(va.sum()))]).to_csv(out/'matrix_audit.csv',index=False)
    tuning=[]
    for alpha in [100,10000,100000,1000000,10000000]:
        b=fit_ridge(x[tr],y[tr],alpha); tuning.append(dict(alpha=alpha,train_rmse=rmse(y[tr],x[tr]@b),validation_rmse=rmse(y[va],x[va]@b)))
    tune=pd.DataFrame(tuning); tune.to_csv(out/'ridge_tuning.csv',index=False); alpha=float(tune.loc[tune.validation_rmse.idxmin(),'alpha']); print('tuning',tune,flush=True)
    tv=tr|va; ids=m.columns[m.loc[tv].ne(0).sum()>0]; x=m[ids].to_numpy(dtype='float64'); b=fit_ridge(x[tv],y[tv],alpha); mean=y[tv].mean(axis=0); ols=lstsq(x[tv],y[tv],lapack_driver='gelsy')[0]
    K=20; fit=x[tv]@b; _,_,vp=randomized_svd(fit,n_components=K,n_iter=5,random_state=42); _,_,vs=randomized_svd(y[tv],n_components=K,n_iter=5,random_state=42)
    np.savez_compressed(out/'physical_model.npz',nodes=np.array(nodes,dtype=str),constraint_ids=np.array(ids),B=b,physical_basis=vp.T,pca_basis=vs.T,alpha=alpha)
    metrics=[]; ap=[]; pathmetrics=[]
    for month in pd.PeriodIndex(c.index[test],freq='M').unique():
        sel=(c.index.to_period('M')==month); good=np.isfinite(y[sel]).all(axis=0); obs=y[sel][:,good]; pred=x[sel]@b; predols=x[sel]@ols
        metrics.append(dict(month=str(month),hours=int(sel.sum()),nodes=int(good.sum()),zero=rmse(obs,0),mean=rmse(obs,mean[good]),ols=rmse(obs,predols[:,good]),ridge=rmse(obs,pred[:,good]),unseen_constraints=int((m.loc[sel,m.columns.difference(ids)].ne(0).sum()>0).sum())))
        g=p[p.prompt & (p.StartDate.dt.to_period('M')==month)].drop_duplicates(['Source','Sink','Class']); pm=peak_mask(c.index[sel]);
        for cl,gg in g.groupby('Class'):
            si=nodes.get_indexer(gg.Source); di=nodes.get_indexer(gg.Sink); valid=(si>=0)&(di>=0); si=si[valid]; di=di[valid]; valid=good[si]&good[di]; si=si[valid]; di=di[valid]; hh=pm if cl=='Peak' else ~pm
            if not len(si):continue
            # Batch paths to bound memory.
            errors=np.zeros(3); count=0
            for j in range(0,len(si),2000):
                s=si[j:j+2000]; d=di[j:j+2000]; actual=y[sel][hh][:,d]-y[sel][hh][:,s]; fitted=pred[hh][:,d]-pred[hh][:,s]; errors+=np.array([(actual**2).sum(),((actual-(mean[d]-mean[s]))**2).sum(),((actual-fitted)**2).sum()]); count+=actual.size
            pathmetrics.append(dict(month=str(month),peak_class=cl,paths=len(si),hours=int(hh.sum()),**dict(zip(['zero','mean','ridge'],np.sqrt(errors/count)))))
    pd.DataFrame(metrics).to_csv(out/'holdout_nodal.csv',index=False); pd.DataFrame(pathmetrics).to_csv(out/'holdout_paths.csv',index=False)
    for (date,prod),v in shadows.items():
        if date<pd.Timestamp('2024-07-01'): continue
        for cl,g in v.groupby('Class'):
            q=-g.set_index('SourceSink').ShadowPrice.reindex(nodes); ix=np.flatnonzero(q.notna()); train=np.array([int(hashlib.sha256(str(nodes[i]).encode()).hexdigest(),16)%5!=0 for i in ix]); it=ix[train]; ie=ix[~train]; target=q.to_numpy();
            if len(ie)<K or len(it)<K:continue
            row=dict(auction=date,product=prod,peak_class=cl,fit_nodes=len(it),test_nodes=len(ie),baseline=rmse(target[ie],target[it].mean()))
            for label,vv in [('physical',vp.T),('pca',vs.T)]:
                design=np.column_stack([np.ones(len(nodes)),vv]); coef=np.linalg.lstsq(design[it],target[it],rcond=None)[0]; row[label]=rmse(target[ie],design[ie]@coef)
            ap.append(row)
    pd.DataFrame(ap).to_csv(out/'auction_projection.csv',index=False)
    print('physical finished',flush=True)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--data',type=Path,default=Path(__file__).parent/'data'); parser.add_argument('--out',type=Path,default=Path(__file__).parent/'results'); args=parser.parse_args(); args.out.mkdir(parents=True,exist_ok=True)
    c=load_mcc(args.data); m=load_constraints(args.data,c.index,args.out); a,shadows=auctions(args.data,args.out); p=panel(a,c,args.out); physical(c,m,p,shadows,args.out)
if __name__=='__main__':main()
