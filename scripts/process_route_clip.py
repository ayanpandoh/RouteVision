"""CV run plus quality-gated route inference; no pixel-to-yard shortcut."""
import argparse,json
from pathlib import Path
from fastapi.testclient import TestClient
from api.main import create_app
from routevision.tracking import run_tracking
from routevision.presets import PRESETS
TRACKERS={cfg.name:cfg for cfg in PRESETS.values()}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--video',required=True);p.add_argument('--weights',default='models/player_best.pt');p.add_argument('--tracker',default='bot_gmc_sparse_buf90',choices=list(TRACKERS));p.add_argument('--imgsz',type=int,default=640);p.add_argument('--track',type=int);p.add_argument('--snap',type=int,default=0);p.add_argument('--end',type=int);p.add_argument('--direction',type=int,choices=[-1,1],default=1);p.add_argument('--out',default='results/research/clip_analysis.json');a=p.parse_args()
 csv=run_tracking(a.video,a.weights,imgsz=a.imgsz,cfg=TRACKERS[a.tracker]);result={'tracking_csv':str(csv),'route':None}
 if a.track is not None and a.end is not None:
  c=TestClient(create_app(dist=None));r=c.post('/api/routes/infer',json={'analysis':csv.stem,'track':a.track,'snap_frame':a.snap,'endpoint_frame':a.end,'direction':a.direction,'partial':True});r.raise_for_status();result['route']=r.json()
 Path(a.out).parent.mkdir(parents=True,exist_ok=True);Path(a.out).write_text(json.dumps(result,indent=2,allow_nan=False));print(json.dumps(result,indent=2))
