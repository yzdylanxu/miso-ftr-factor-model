"""Rebuild the line-level figure from the matching validation script's output."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'DejaVu Serif', 'mathtext.fontset':'cm'})
import pandas as pd
import numpy as np

d = pd.read_csv('line_errors.csv')
fig, ax = plt.subplots(figsize=(6.5,1.85))
fig.subplots_adjust(left=.114, bottom=.29, top=.94, right=.978)
ax.set_axisbelow(True)
ax.grid(axis='y',color='0.85',linewidth=.6)
ax.scatter(d.hours,d.bounded_10000,s=24,alpha=.78,color='#2b6cb0',label='Bounded ridge, κ = 10,000',linewidths=.3,edgecolor='white')
ax.scatter(d.hours,d.ols,marker='_',s=45,color='#dd6b20',label='Least squares')
ax.spines[:].set_visible(False)
ax.set_xlabel('Training hours with a nonzero shadow price',fontsize=9)
ax.set_ylabel('Largest absolute\nsensitivity error',fontsize=9)
ax.set_ylim(-.035,.62)
ax.set_yticks([0,.2,.4,.6])
ax.tick_params(length=0,labelsize=8.5)
ax.legend(loc='upper right',frameon=False,fontsize=8.5)
for ext in ['pdf','png']:
    fig.savefig('recovery.'+ext,dpi=320)
