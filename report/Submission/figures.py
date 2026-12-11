from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent;T=Path('poster/data');E=D/'evidence'
N='black';A='0.12';O='0.38';G='0.70';BL='#2b6cb0';OR='#dd6b20';GR='0.72'
mpl.rcParams.update({'font.family':'DejaVu Serif','mathtext.fontset':'cm','font.size':8.7,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.titlecolor':N,'axes.titleweight':'bold','axes.titlesize':9.3,'text.color':N,'axes.labelcolor':N,'xtick.color':N,'ytick.color':N,'xtick.major.size':0,'ytick.major.size':0,'pdf.fonttype':42,'text.parse_math':False})
def save(f,name):
 for ext in ['pdf']:f.savefig(D.parent/'Final'/'figures'/(name+'.'+ext),dpi=320,facecolor='white')
 plt.close(f)
r=pd.read_csv(E/'E_benchmark.csv').set_index('kind')
f,(a,b)=plt.subplots(1,2,figsize=(6.48,2.04),gridspec_kw={'width_ratios':[1,1.08]})
f.subplots_adjust(left=.075,right=.975,bottom=.19,top=.75,wspace=.43)
a.set_title('A   Auction price reconstruction',loc='left',pad=18)
for k,c,shift,n in [('real',BL,-.18,'Grid map'),('shuffle_area',GR,.18,'Shuffled')]:
 v=r.loc[k,['r2_node_mean','r2_area_mean']].values
 a.bar(np.arange(2)+shift,v,.32,color=c,label=n)
 for i,z in enumerate(v):a.text(i+shift,z+.036 if z>0 else .035,f'{z:.3f}',ha='center',size=7.9)
a.axhline(0,lw=.7,color=N);a.set(xticks=[0,1],xticklabels=['Locations','Whole areas'],ylim=(-.12,1.18),yticks=[0,.5,1],ylabel='Held-out R²');a.legend(ncol=2,loc='lower left',bbox_to_anchor=(-.02,1.005),frameon=False,borderaxespad=0,fontsize=7.7,handlelength=1)
g=pd.read_csv(E/'A2_group_dollars_with_U_split.csv').set_index('group').dollars_M
v=[g.filter(regex='^(U-|L-(?!new))').sum(),g['L-new'],g['N-fam'],g.M]
assert abs(sum(v)-g.Total)<1e-6
b.set_title('B   Target profit ($ millions)',loc='left',pad=18)
b.barh([3,2,1,0],v,color=[BL,OR,OR,OR],height=.59);b.axvline(0,color=N,lw=.65);b.set(yticks=[3,2,1,0],yticklabels=['Seen¹','New IDs','New contingency','Not reached (M)'],xticks=[0,50,100],xlim=(0,150))
for y,z in zip([3,2,1,0],v):b.text(z+3,y,f'{z:+.1f}',va='center',ha='left',fontsize=8)
b.text(0,1.038,'¹ Bound in the estimation window',transform=b.transAxes,fontsize=7.8)
save(f,'map')
v=pd.read_csv(T/'cvar-frontier.csv').query("sample=='2022-2025'").set_index('portfolio')
d=pd.read_csv(D/'dependence.csv')
m=d.groupby(['month',d.draw.gt(0)]).realized_tail.mean().unstack();m.columns=['joint','shuffled'];m['difference']=m.shuffled-m.joint
yr=m.groupby(m.index.str[:4]).mean();np.testing.assert_allclose(yr.to_numpy(),pd.read_csv(D/'annual_stress.csv',index_col=0).to_numpy())
print(yr,m.difference.gt(0).sum())
f,(a,b)=plt.subplots(1,2,figsize=(6.48,2.26),gridspec_kw={'width_ratios':[1.25,1]})
f.subplots_adjust(left=.077,right=.982,bottom=.245,top=.77,wspace=.31)
a.set_title('A   Realized profit and daily tail loss',loc='left',pad=18)
for k,c,n in [('premium',BL,'Characteristics'),('naive',OR,'Historical mean')]:
 p=v[v.index.str.startswith(k)]
 a.plot(p.realized_cvar,p.mean_profit,'o-' if k=='premium' else '^--',ms=4,color=c,lw=1.6,label=n)
 for i,t in [(0,'0'),(-1,'1')]:
  a.annotate(t,(p.realized_cvar.iloc[i],p.mean_profit.iloc[i]),xytext=((6 if i<0 else -10),3 if i<0 or k=='naive' else -7),textcoords='offset points',color=c,fontsize=8,weight='bold')
q=v.loc['equal_weight'];a.scatter(q.realized_cvar,q.mean_profit,marker='s',s=20,color=N);a.text(.04,.205,'Equal',size=7.7)
a.set(xlim=(0,4.95),ylim=(-.01,.71),xlabel='Realized CVaR ($/MWh)',ylabel='Profit ($/MWh)',yticks=[0,.2,.4,.6])
a.legend(ncol=2,loc='lower left',bbox_to_anchor=(-.03,1.00),frameon=False,borderaxespad=0,fontsize=7.4,handlelength=1.2,columnspacing=1)
b.set_title('B   Loss added by shuffling days',loc='left',pad=18)
b.text(0,1.04,'Change in realized CVaR ($/MWh)',transform=b.transAxes,size=7.9)
b.bar(yr.index,yr.difference,color=[OR,BL,BL,BL],width=.6);b.set(ylim=(0,.42),yticks=[0,.2,.4],xlabel='Delivery year')
for i,z in enumerate(yr.difference):b.text(i,z+.012,f'{z:.3f}',ha='center',size=8)
for ax in (a,b):ax.set_axisbelow(True);ax.grid(axis='y',lw=.5,color='0.85')
save(f,'risk')
R=Path('report/attribution/tables');mo=pd.read_csv(R/'monthly_seen_unseen_M.csv',parse_dates=['month']).set_index('month')
V=pd.read_csv('research/experiments/E1v2-linked-auction/tables/S_coverage.csv').set_index('year').drop('Total')
assert abs(mo.sum().sum()-g.Total)<1e-6
f,(a,b)=plt.subplots(1,2,figsize=(6.48,2.2),gridspec_kw={'width_ratios':[1.25,1]})
f.subplots_adjust(left=.077,right=.982,bottom=.16,top=.77,wspace=.3)
a.set_title('A   Cumulative target profit ($ millions)',loc='left',pad=18)
c=mo.cumsum()
for k,col,ls,n in [('unseen',OR,'-','Unseen'),('seen',BL,'--','Seen')]:
 a.plot(c.index,c[k],ls,color=col,lw=1.6,label=n);a.text(c.index[-1],c[k].iloc[-1]+(8 if k=='unseen' else -17),f'{c[k].iloc[-1]:.1f}',ha='right',size=7.9,color=col)
a.axhline(0,lw=.6,color=N);a.set(ylim=(-5,180),yticks=[0,50,100,150])
a.set_xticks(pd.to_datetime([f'{y}-01-01' for y in range(2021,2025)]),[str(y) for y in range(2021,2025)])
a.legend(ncol=2,loc='lower left',bbox_to_anchor=(-.02,1.005),frameon=False,borderaxespad=0,fontsize=7.7,handlelength=1.6)
b.set_title('B   Share reproduced (%)',loc='left',pad=18)
x=np.arange(len(V))
for j,(k,col,n) in enumerate([('charge_attributed_share',BL,'Auction charge'),('payoff_reproduced_share',OR,'DA payment')]):
 bb=b.bar(x+(j-.5)*.36,V[k]*100,.34,color=col,label=n)
 for r_,z in zip(bb,V[k]):b.text(r_.get_x()+r_.get_width()/2,z*100+2,f'{z*100:.0f}',ha='center',size=7.6)
b.set(xticks=x,xticklabels=V.index.astype(str),ylim=(0,120),yticks=[0,50,100])
b.legend(ncol=2,loc='lower left',bbox_to_anchor=(-.02,1.005),frameon=False,borderaxespad=0,fontsize=7.7,handlelength=1)
for ax in (a,b):ax.set_axisbelow(True);ax.grid(axis='y',lw=.5,color='0.85')
save(f,'attribution')
