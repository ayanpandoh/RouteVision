"""Render dataset and model research figures from actual prepared data/results."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from routevision.routes.experiment import records_from_frame

def report(data,out,model=None):
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 df=pd.read_parquet(data);routes=df.drop_duplicates('route_id');q=json.loads(Path(data).with_name('quality.json').read_text())
 (out/'dataset_quality.json').write_text(json.dumps(q,indent=2))
 plt.style.use('default')
 counts=routes.route_label.fillna('UNLABELED').value_counts()
 fig,ax=plt.subplots(figsize=(10,4));counts.plot.bar(ax=ax,color='#42694c')
 ax.set_ylabel('Trajectories');ax.set_title(f'Observed source labels, {q["dataset"]}');fig.tight_layout();fig.savefig(out/'class_distribution.png',dpi=160);plt.close(fig)
 rec=records_from_frame(df,labeled=False)
 labels=sorted({r['label'] or 'UNLABELED' for r in rec});cols=4;fig,axs=plt.subplots(int(np.ceil(len(labels)/cols)),cols,figsize=(12,3*int(np.ceil(len(labels)/cols))),squeeze=False)
 for label,ax in zip(labels,axs.flat):
  for r in [r for r in rec if (r['label'] or 'UNLABELED')==label][:60]:
   tr=r['trajectory'];ax.plot(tr.xy[:,1],tr.xy[:,0],color='#42694c',alpha=.15,linewidth=.8)
  ax.set_title(label);ax.set_xlabel('Inward yards');ax.set_ylabel('Upfield yards');ax.set_aspect('equal',adjustable='datalim')
 for ax in list(axs.flat)[len(labels):]:ax.set_visible(False)
 fig.suptitle('Actual trajectories; origin at first post-snap observation');fig.tight_layout();fig.savefig(out/'route_shapes.png',dpi=160);plt.close(fig)
 if model and Path(model).exists():
  m=json.loads(Path(model).read_text());names=list(m['test']);vals=[m['test'][n]['macro_f1'] for n in names]
  fig,ax=plt.subplots(figsize=(9,4));ax.bar(names,vals,color='#42694c');ax.set_ylim(0,1);ax.set_ylabel('Held-out macro F1');ax.tick_params(axis='x',rotation=20);fig.tight_layout();fig.savefig(out/'model_comparison.png',dpi=160);plt.close(fig)
  for n,r in m['test'].items():
   fig,ax=plt.subplots(figsize=(9,8));im=ax.imshow(r['confusion_matrix'],cmap='Greens');fig.colorbar(im,ax=ax);ax.set_xticks(range(len(m['classes'])),m['classes'],rotation=70);ax.set_yticks(range(len(m['classes'])),m['classes']);ax.set_xlabel('Predicted');ax.set_ylabel('Source label');ax.set_title(n);fig.tight_layout();fig.savefig(out/f'confusion_{n}.png',dpi=150);plt.close(fig)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--out',default='results/research/routes');p.add_argument('--model',default='models/routes/evaluation.json');a=p.parse_args();report(a.data,a.out,a.model)
