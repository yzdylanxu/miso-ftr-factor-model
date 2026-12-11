"""Figures for report/e1_constraint_accounting.tex, drawn only from saved E1v2 tables.
Run from anywhere: .venv/bin/python report/make_figures_e1.py (L2 is copied from the E1v2 figures folder)."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
R=str(Path(__file__).resolve().parents[1])+'/'
T=R+'research/experiments/E1v2-linked-auction/tables/'
O=R+'report/figures_e1/'
INK, MUTED, GRID = '#191919', '#666666', '#e7e7e7'
COL = {'L-pers': '#1757ac', 'L-reg': '#257de0', 'L-spor': '#84b9f3', 'L-new': '#6a4ce2', 'U-seen': '#f47230',
       'N-fam': '#f2a600', 'N-dev': '#ee7fac', 'M': '#8a8a8a'}
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': '#c2c2c2', 'axes.labelcolor': MUTED, 'xtick.color': MUTED,
  'ytick.color': MUTED, 'text.color': INK, 'axes.spines.top': False, 'axes.spines.right': False,
  'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6, 'axes.axisbelow': True,
  'figure.facecolor': 'white', 'axes.facecolor': 'white'})
MINUS='-'
fmt=lambda v,d=1: f'{v:,.{d}f}'

# G1
yr=pd.read_csv(T+'A_group_dollars_by_year_M.csv').set_index('year')
comps=['L-pers','L-reg','L-spor','U-seen','N-fam','N-dev','L-new','M']
tab=yr[comps].copy(); tab.index=tab.index.astype(str)
tab.loc['2021-2024']=tab.sum()
LAB={'M':'M: mismatch (new devices, shift-factor error,\nunattributed auction charge)',
     'L-pers':'L-pers','L-reg':'L-reg','L-spor':'L-spor','L-new':'L-new','U-seen':'U-seen','N-fam':'N-fam','N-dev':'N-dev (no exposure estimate; zero)'}
fig,ax=plt.subplots(figsize=(10.5,4.8))
pb,nb=np.zeros(len(tab)),np.zeros(len(tab))
for c in comps:
    v=tab[c].to_numpy(); base=np.where(v>=0,pb,nb)
    ax.bar(range(len(tab)),v,bottom=base,width=0.62,color=COL[c],edgecolor='white',linewidth=1.2,label=LAB[c])
    pb+=np.where(v>=0,v,0); nb+=np.where(v<0,v,0)
for i,tot in enumerate(tab.sum(axis=1)):
    ax.plot([i-0.36,i+0.36],[tot,tot],color=INK,lw=1.6)
    ax.text(i,pb[i]+0.02*pb.max(),f'net {fmt(tot)}',ha='center',va='bottom',fontsize=8.5)
ax.axhline(0,color='#c2c2c2',lw=0.8)
ax.set_xticks(range(len(tab))); ax.set_xticklabels(tab.index)
ax.set_ylabel('FTR target profit, $M')
ax.set_title('Realized FTR target profit by constraint group (black tick = net total, kept paths)',loc='left',fontsize=10)
ax.legend(frameon=False,fontsize=8,loc='upper left',bbox_to_anchor=(1.01,1.0))
fig.tight_layout(); fig.savefig(O+'G1_profit_by_group.png',dpi=150); plt.close(fig)

# G2 (renamed)
B2=pd.read_csv(T+'B_quintiles.csv')
x=B2.quintile.to_numpy()
labs=[f"{int(a)}-{int(b)} h" if i<3 else f"{int(a)} h and above" for i,(a,b) in enumerate(zip(B2.window_hours_min,B2.window_hours_max))]
fig,axs=plt.subplots(1,2,figsize=(10.2,4.2))
ax=axs[0]
ax.plot(x,B2.auction_pooled_ratio,'-o',color=COL['L-reg'],lw=2,ms=6,mec='white',label='auction price (lambda-A)')
ax.plot(x,B2.hist_pooled_ratio_nonzero.clip(upper=2.0),'-o',color=COL['U-seen'],lw=2,ms=6,mec='white',label='history price (lambda-H), rows where it is nonzero*')
ax.axhline(1,color='#c2c2c2',lw=0.8); ax.set_ylim(-0.1,2.1)
ax.set_title('Ratio of realized payment to price (1 = realized equals price)',loc='left',fontsize=9)
ax.set_xlabel('Window binding hours of the constraint (class)')
ax.set_xticks(x,labs); ax.legend(frameon=False,fontsize=8,loc='center left',bbox_to_anchor=(0.0,0.55))
ax=axs[1]
ax.plot(x,B2.auction_share_S0,'-o',color=COL['L-reg'],lw=2,ms=6,mec='white')
ax.set_title('Share of auction-priced constraint-months with zero payment',loc='left',fontsize=9)
ax.set_xlabel('Window binding hours of the constraint (class)'); ax.set_xticks(x,labs); ax.set_ylim(0,1)
fig.text(0.01,0.005,'* The history-price ratio is 55.1 and 3.6 in the two lowest bins and is clipped at 2.0 in the plot.',fontsize=7.5,color=MUTED)
fig.tight_layout(rect=(0,0.03,1,1)); fig.savefig(O+'G2_binding_frequency_bins.png',dpi=150); plt.close(fig)

# G3
C=pd.read_csv(T+'C_listing_shares.csv')
lists=[('real','Auction (month m)',COL['L-reg']),('placebo','Placebo (month m-6)',COL['U-seen']),
       ('history_topN','Top-N history (N = lines the auction listed)','#00b894'),
       ('history_topN_matchedN','Top-N history, N matched to listed lines in window','#007a63'),
       ('random','Random window lines','#9a9a9a')]
cats=['seen','N-fam','N-dev']
fig,ax=plt.subplots(figsize=(9.2,4.6)); w=0.16
for j,(l,nm,cc) in enumerate(lists):
    vals=[C[(C.category==c)&(C.list==l)].mean_share.iloc[0] for c in cats]
    xs=np.arange(3)+(j-2)*w
    ax.bar(xs,vals,width=w*0.92,color=cc,edgecolor='white',linewidth=1,label=nm)
    for xx,v,c in zip(xs,vals,cats):
        ax.text(xx,v+0.008,('0*' if (v==0 and c=='N-dev') else f'{v:.2f}'),ha='center',fontsize=7.5)
ax.set_xticks(range(3)); ax.set_xticklabels(['IDs seen in the window','New ID on a known line (N-fam)','New device (N-dev)'])
ax.set_ylabel('Share of realized |S| mass on a listed line')
ax.set_title('Share of realized |S| on lines each list contains (mean over 42 months)',loc='left',fontsize=10)
ax.legend(frameon=False,fontsize=7.5,loc='upper right')
fig.text(0.01,0.005,'* Zero by construction: lists built from the window cannot contain a new device.',fontsize=7.5,color=MUTED)
fig.tight_layout(rect=(0,0.03,1,1)); fig.savefig(O+'G3_listing_shares.png',dpi=150); plt.close(fig)

# L1
c=pd.read_csv(T+'L1_link_status_mc_share_by_year.csv').set_index('year')
cols=['tier1_mc_share','exact_mc_share','branch_mc_share','none_mc_share']
lab=['Tier 1 (DA ID in name)','Contingency link (device + code)','Line-level link (device only)','Not linked']
col=['#2a6f97','#61a5c2','#a9d6e5','#bdbdbd']
fig,ax=plt.subplots(figsize=(7,3.4)); left=0
for k,l,cc in zip(cols,lab,col):
    ax.barh(c.index,c[k],left=left,color=cc,label=l); left=left+c[k]
ax.invert_yaxis(); ax.set_xlim(0,1)
ax.set_xlabel('Share of auction marginal cost (mean over class-months; 24 per year, 96 in All)')
ax.legend(frameon=False,fontsize=7.5,ncol=2,loc='upper center',bbox_to_anchor=(0.5,-0.22))
for sp in ('top','right'): ax.spines[sp].set_visible(False)
fig.tight_layout(); fig.savefig(O+'L1_link_status.png',dpi=150); plt.close(fig)

# G4
W=pd.read_csv(T+'G4_waterfall_data.csv')
fig,axs=plt.subplots(3,1,figsize=(9.2,11.5))
for ax,((s,d,mw),g) in zip(axs,W.groupby(['source','sink','MW'],sort=False)):
    items=list(zip(g['item'],g['value'])); total=g['value'].sum(); cum=0
    for yi,(lab_,v) in enumerate(items):
        lab_=lab_.replace('mismatch M (see notes.md)','mismatch M')
        ax.barh(yi,v,left=cum,color=COL['M'] if lab_.startswith('mismatch') else (COL['L-reg'] if v>=0 else COL['U-seen']),height=0.62,edgecolor='white',linewidth=1)
        ax.text(max(cum,cum+v)+0.01*abs(total+1),yi,fmt(v,0),va='center',fontsize=7.5)
        cum+=v
    yi=len(items); ax.barh(yi,total,color=INK,height=0.62)
    ax.text(max(0,total)+0.01*abs(total+1),yi,f'target profit = {fmt(total,0)}',va='center',fontsize=7.5)
    ax.axvline(0,color='#c2c2c2',lw=0.8); ax.set_yticks(range(len(items)+1))
    ax.set_yticklabels([l.replace('mismatch M (see notes.md)','mismatch M') for l,_ in items]+['target profit (Y - P)'],fontsize=7.5)
    ax.invert_yaxis(); ax.set_title(f'{s} to {d}  ({mw:,.0f} MW)',loc='left',fontsize=8.5)
    ax.set_xlabel("$/MW over the month's Peak hours")
    lo,hi=ax.get_xlim(); ax.set_xlim(lo-0.12*(hi-lo),hi+0.12*(hi-lo))
fig.suptitle('Constraint terms and mismatch, 2024-06 Peak: top 3 paths by MW',x=0.01,ha='left',fontsize=10)
fig.tight_layout(rect=(0,0,1,0.98)); fig.savefig(O+'G4_waterfall_2024-06_peak.png',dpi=150); plt.close(fig)

import shutil
shutil.copy(R+'research/experiments/E1v2-linked-auction/figures/L2_mismatch_split.png', O+'L2_mismatch_split.png')
