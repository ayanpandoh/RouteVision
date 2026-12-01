"""Evaluate a frozen selected route model on an additional, disjoint dataset."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from routevision.routes.experiment import records_from_frame,metrics
from routevision.routes.inference import classify
from routevision.routes.models import calibrated,build_gru,gru_proba
import joblib

def evaluate(data,model,out,require_season=False):
 root=Path(model);report=json.loads((root/'evaluation.json').read_text());p=joblib.load(root/'models.joblib')
 records=records_from_frame(pd.read_parquet(data));dev_games={g for v in report['games'].values() for g in v}
 if any(r['gameId'] in dev_games for r in records):raise ValueError('External games overlap development split')
 if require_season and any(r['season']==int(str(g)[:4]) for r in records for g in dev_games):raise ValueError('External season overlaps development season')
 labels=p['classes'];usable=[r for r in records if r['label'] in labels]
 if not usable:raise ValueError('No shared source-labeled trajectories')
 if p['selected']=='gru':
  import torch
  gm=build_gru(7,len(labels));gm.load_state_dict(torch.load(root/'gru.pt',weights_only=True,map_location='cpu'))
  proba=gru_proba(gm,[r['trajectory'].sequence().astype(np.float32) for r in usable],p['gru_mean'],p['gru_std'],'cpu')
 elif p['selected']=='dtw':proba=p['models']['dtw'].predict_proba([r['trajectory'].xy[r['trajectory'].mask] for r in usable])
 else:proba=p['models'][p['selected']].predict_proba([[r['features'][f] for f in p['features']] for r in usable])
 y=np.array([labels.index(r['label']) for r in usable]);score=metrics(y,calibrated(proba,p['temperature']),labels,p['threshold'])
 result={'selected':p['selected'],'dataset':str(data),'games':len({r['gameId'] for r in usable}),'seasons':sorted({r['season'] for r in usable}),'separate_season':require_season,'excluded_unseen_labels':len(records)-len(usable),'metrics':score,'limitations':'Frozen checkpoint and calibration. Additional-week evaluation is not a separate-season or video-domain test.'}
 Path(out).parent.mkdir(parents=True,exist_ok=True);Path(out).write_text(json.dumps(result,indent=2,allow_nan=False));return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--model',default='models/routes');p.add_argument('--out',default='results/research/routes/external.json');p.add_argument('--require-separate-season',action='store_true');a=p.parse_args()
 r=evaluate(a.data,a.model,a.out,a.require_separate_season);print(json.dumps({k:r[k] for k in ['selected','games','seasons','excluded_unseen_labels']}|{'accuracy':r['metrics']['accuracy'],'macro_f1':r['metrics']['macro_f1']},indent=2))
