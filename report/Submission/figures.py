from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent;T=Path('poster/data');E=D/'evidence'
N='#15344a';A='#006d69';O='#bb4c19';G='#718493'
mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':8.7,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.titlecolor':N,'axes.titleweight':'bold','axes.titlesize':9.3,'text.color':N,'axes.labelcolor':N,'xtick.color':N,'ytick.color':N,'xtick.major.size':0,'ytick.major.size':0,'pdf.fonttype':42,'text.parse_math':False})
def save(f,name):
 for ext in ['pdf','png']:f.savefig(D/'figures'/(name+'.'+ext),dpi=320,facecolor='white')
 plt.close(f)
r=pd.read_csv(E/'E_benchmark.csv').set_index('kind')
f,(a,b)=plt.subplots(1,2,figsize=(6.48,2.04),gridspec_kw={'width_ratios':[1,1.08]})
f.subplots_adjust(left=.075,right=.975,bottom=.19,top=.75,wspace=.43)
a.set_title('A   Auction price reconstruction',loc='left',pad=18)
for k,c,shift,n in [('real',A,-.18,'Grid map'),('shuffle_area',G,.18,'Shuffled')]:
 v=r.loc[k,['r2_node_mean','r2_area_mean']].values
 a.bar(np.arange(2)+shift,v,.32,color=c,label=n)
 for i,z in enumerate(v):a.text(i+shift,z+.036 if z>0 else .035,f'{z:.3f}',ha='center',size=7.9)
a.axhline(0,lw=.7,color=N);a.set(xticks=[0,1],xticklabels=['Locations','Whole areas'],ylim=(-.12,1.18),yticks=[0,.5,1],ylabel='Held-out R²');a.legend(ncol=2,loc='lower left',bbox_to_anchor=(-.02,1.005),frameon=False,borderaxespad=0,fontsize=7.7,handlelength=1)
g=pd.read_csv(E/'A2_group_dollars_with_U_split.csv').set_index('group').dollars_M
st=pd.read_csv(E/'seen_vs_unseen_stats.csv').set_index('item')
seen=g.filter(regex='^[LU]-(?!new)').sum();new_ids=g['L-new']+g['N-fam'];outside=g.M
assert abs(seen+new_ids+outside-g.Total)<1e-6 and abs(seen-st.loc['seen','dollars_M'])<1e-6 and abs(new_ids+outside-st.loc['unseen','dollars_M'])<1e-6
b.set_title('B   Target profit, 2021–24 ($M)',loc='left',pad=18)
b.barh(1,seen,color=G,height=.55)
b.barh(0,new_ids,color='#e3a37f',height=.55);b.barh(0,outside,left=new_ids,color=O,height=.55)
b.text(new_ids/2,0,'New\nIDs',ha='center',va='center',fontsize=6.4,linespacing=.9,color=N)
b.text(new_ids+outside/2,0,'Outside the map',ha='center',va='center',fontsize=7.2,color='white')
for y,k in [(1,'seen'),(0,'unseen')]:
 z=st.loc[k];b.text(z.dollars_M+6,y,f"{z.dollars_M:.1f}  ({z.share_of_total:.0%}, t={z.nw_t:.1f})",va='center',ha='left',fontsize=7.8)
b.axvline(0,color=N,lw=.65);b.set(yticks=[1,0],yticklabels=['Seen¹','Unseen'],xticks=[0,100,200],xlim=(0,285),ylim=(-.6,1.6))
b.text(0,1.038,'¹ Bound in DA in the trailing 12-month window',transform=b.transAxes,fontsize=7.8)
save(f,'map')
v=pd.read_csv(T/'cvar-frontier.csv').query("sample=='2022-2025'").set_index('portfolio')
d=pd.read_csv(D/'dependence.csv')
m=d.groupby(['month',d.draw.gt(0)]).realized_tail.mean().unstack();m.columns=['joint','shuffled'];m['difference']=m.shuffled-m.joint
yr=m.groupby(m.index.str[:4]).mean();yr.to_csv(D/'annual_stress.csv')
print(yr,m.difference.gt(0).sum())
f,(a,b)=plt.subplots(1,2,figsize=(6.48,2.26),gridspec_kw={'width_ratios':[1.25,1]})
f.subplots_adjust(left=.077,right=.982,bottom=.245,top=.77,wspace=.31)
a.set_title('A   Realized profit and daily tail loss',loc='left',pad=18)
for k,c,n in [('premium',A,'Characteristics'),('naive',O,'Historical mean')]:
 p=v[v.index.str.startswith(k)]
 a.plot(p.realized_cvar,p.mean_profit,'o-',ms=4,color=c,lw=1.6,label=n)
 for i,t in [(0,'0'),(-1,'1')]:
  a.annotate(t,(p.realized_cvar.iloc[i],p.mean_profit.iloc[i]),xytext=((6 if i<0 else -10),3 if i<0 or k=='naive' else -7),textcoords='offset points',color=c,fontsize=8,weight='bold')
q=v.loc['equal_weight'];a.scatter(q.realized_cvar,q.mean_profit,marker='s',s=20,color=N);a.text(.04,.205,'Equal',size=7.7)
a.set(xlim=(0,4.95),ylim=(-.01,.71),xlabel='Realized CVaR ($/MWh)',ylabel='Profit ($/MWh)',yticks=[0,.2,.4,.6])
a.legend(ncol=2,loc='lower left',bbox_to_anchor=(-.03,1.00),frameon=False,borderaxespad=0,fontsize=7.4,handlelength=1.2,columnspacing=1)
b.set_title('B   Loss added by shuffling days',loc='left',pad=18)
b.text(0,1.04,'Change in realized CVaR ($/MWh)',transform=b.transAxes,size=7.9)
b.bar(yr.index,yr.difference,color=[O,A,A,A],width=.6);b.set(ylim=(0,.42),yticks=[0,.2,.4],xlabel='Delivery year')
for i,z in enumerate(yr.difference):b.text(i,z+.012,f'{z:.3f}',ha='center',size=8)
for ax in (a,b):ax.set_axisbelow(True);ax.grid(axis='y',lw=.5,color='#d3dde1')
save(f,'risk')
