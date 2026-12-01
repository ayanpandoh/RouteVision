"""Rebuild the NFL in-game welcome demo from exact cached detections and tracks.
No calibration or yard metrics are generated: this handheld pan is unsuitable.
Source: Ryan Dickey via Flickr/Commons, CC BY 2.0 (see data/videos/ATTRIBUTION.md).
Run after scripts/prepare_nfl_starter.py or the registered tracking run exists.
"""
import json
import shutil
from pathlib import Path
import cv2
import pandas as pd
from api.workspace import Workspace
from routevision.tracking import detect_video

CLIP = 'NFL_Bills_Bears_Singletary_Touchdown_2021.mp4'
OUT = Path('frontend/public/demo')
ws = Workspace()
a = ws.analyses(CLIP)[0]
tracks = ws.tracks(a['id'])
info = ws.info(CLIP)
features, auto, _, teams = ws.team_state(a['id'])
detfile, _ = detect_video(str(ws.clip_path(CLIP)), 'models/player_best.pt', 'data/cache', imgsz=1280)
dets = pd.read_csv(detfile)
OUT.mkdir(exist_ok=True, parents=True)
shutil.copy2(ws.clip_path(CLIP), OUT/'play.mp4')
cap = cv2.VideoCapture(str(ws.clip_path(CLIP)))
cap.set(cv2.CAP_PROP_POS_FRAMES, 80)
ok, fr = cap.read()
assert ok
cv2.imwrite(str(OUT/'still.jpg'), fr)
cap.release()
frames=[]
detections=[]
for f in range(info['n_frames']):
    frames.append([[int(r.track_id), *[round(float(getattr(r,k)),2) for k in ('x1','y1','x2','y2')], int(teams.get(r.track_id,-1)), None,None,round(float(r.conf),3)] for r in tracks[tracks.frame==f].itertuples()])
    detections.append([[round(float(getattr(r,k)),3) for k in ('x1','y1','x2','y2','conf')] for r in dets[(dets.frame==f)&(dets.conf>=.25)].itertuples()])
source={'clip':CLIP,'title':'Bills–Bears · Singletary touchdown, 2021','attribution':'Ryan Dickey, Devin Singletary touchdown, Bills–Bears preseason (2021), CC BY 2.0',
'url':'https://www.flickr.com/photos/meesterdickey/51394753691/',
'license_url':'https://creativecommons.org/licenses/by/2.0/', 'kind':'NFL preseason game; spectator camera, not All-22',
'changes':'First 285 frames (9.5 seconds), H264 transcode, audio removed; model overlays added in the browser.',
'analysis_id':a['id'], 'detections_csv':str(detfile), 'tracks_csv':a['tracks_csv']}
out={**{k:info[k] for k in ('fps','width','height')},'f0':0,'f1':info['n_frames']-1,'n':info['n_frames'],
'frames':frames,'detections':detections,'calibration':None,'player':None,
'compare':{'frame':80,'pretrained':[],'finetuned':detections[80]},
 'teams':[{'id':i,'L':round(float(v[0]),1),'a':round(float(v[1])-128,1),'b':round(float(v[2])-128,1),'team':teams.get(i,-1),'auto':auto.get(i,-1)} for i,v in features.items()], 'source':source}
(OUT/'demo.json').write_text(json.dumps(out,allow_nan=False,separators=(',',':')))
print(json.dumps({'analysis':a['id'],'frames':info['n_frames'],'tracks':int(tracks.track_id.nunique()),'rows':len(tracks),'source':source},indent=2))
