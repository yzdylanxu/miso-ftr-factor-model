"""Aggregate saved output tables without re-estimating the models."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd

def summarize(r):
    a=pd.read_csv(r/'auction_audit.csv'); c=pd.read_csv(r/'panel_coverage.csv'); g=pd.read_csv(r/'prompt_summary.csv')
    prompt=c[(c.auction==c.start)&~c['product'].str.contains('Annual')]
    out={'auction_products':len(a),'auction_awards':int(a.awards.sum()),'auction_price_matches':int(a.matched.sum()),'auction_price_mae':float(a.abs_error_sum.sum()/a.matched.sum()),'auction_price_max_abs_error':float(a.max_error.max()),'prompt_awards':int(g.awards.sum()),'prompt_eligible_awards':int(prompt.awards.sum()),'prompt_match_rate':float(prompt.matched.sum()/prompt.awards.sum()),'prompt_mw_match_rate':float(prompt.matched_mw.sum()/prompt.mw.sum()),'all_matched_buy_awards':int(c.matched.sum()),'prompt_target_profit_dollars':float(g.target_profit.sum()),'prompt_profit_per_mwh_mw_hour_weighted':float(g.target_profit.sum()/g.hours_weighted.sum()),'positive_months':int((g.mw_hour_profit>0).sum())}
    for col in ['mean_profit','positive_profit','negative_price','zero_price']:
        out['award_weighted_'+col]=float(np.average(g[col],weights=g.awards))
    for f,w in [('holdout_nodal','nodes'),('holdout_paths','paths'),('auction_projection','test_nodes')]:
        x=pd.read_csv(r/f'{f}.csv'); weights=x[w]*(x.hours if 'hours' in x else 1); cols=[k for k in ['zero','mean','ols','ridge','baseline','physical','pca'] if k in x]
        out[f]={'slices':len(x),'pooled_rmse':{k:float(np.sqrt(np.average(x[k]**2,weights=weights))) for k in cols}}
        if f=='auction_projection': out[f]['physical_wins_vs_statistical']=int((x.physical<x.pca).sum())
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--out',type=Path,default=Path(__file__).parent/'results'); args=parser.parse_args(); result=summarize(args.out); s=json.dumps(result,indent=2); (args.out/'summary.json').write_text(s+'\n'); print(s)
