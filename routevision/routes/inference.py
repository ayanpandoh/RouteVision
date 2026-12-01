"""Production recognition uses the same normalization and features as training."""
from pathlib import Path
import joblib
from functools import lru_cache
import numpy as np
from .models import build_gru,gru_proba,calibrated
from .trajectory import feature_dict

@lru_cache(maxsize=4)
def _package(path,stamp):
 return joblib.load(path)

def classify(tr,artifact_dir='models/routes'):
 root=Path(artifact_dir)
 if not (root/'evaluation.json').exists() or not (root/'models.joblib').exists():
  return {'available':False,'label':'UNKNOWN','reason':'No trained route classifier is installed. Authorized source-labeled tracking data is required.'}
 # Local administrator-generated artifacts only. Never load an uploaded pickle.
 package=_package(str(root/'models.joblib'),(root/'models.joblib').stat().st_mtime_ns)
 f,cuts=feature_dict(tr);selected=package['selected'];classes=package['classes']
 if tr.mask.mean()<.8 or tr.time[-1]<.5:return {'available':False,'label':'UNCERTAIN','reason':'Trajectory coverage or duration is insufficient.'}
 if selected=='gru':
  import torch
  gm=build_gru(tr.sequence().shape[1],len(classes));gm.load_state_dict(torch.load(root/'gru.pt',weights_only=True,map_location='cpu'))
  prob=gru_proba(gm,[tr.sequence().astype(np.float32)],package['gru_mean'],package['gru_std'],'cpu')
 elif selected=='dtw':prob=package['models'][selected].predict_proba([tr.xy[tr.mask]])
 else:prob=package['models'][selected].predict_proba([[f[n] for n in package['features']]])
 p=calibrated(prob,package['temperature'])[0];order=np.argsort(p)[::-1][:3]
 return {'available':True,'model':selected,'label':classes[int(order[0])] if p[order[0]]>=package['threshold'] else 'UNCERTAIN','confidence':float(p[order[0]]),'threshold':package['threshold'],'predictions':[{'label':classes[int(i)],'confidence':float(p[i])} for i in order],'breaks':cuts,'warning':'Observed trajectory only. Camera-derived confidence is not validated until a video-domain test is available.'}
